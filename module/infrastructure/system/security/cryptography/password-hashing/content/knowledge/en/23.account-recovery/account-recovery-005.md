# Social engineering risks in account recovery

**Social engineering** (psychological manipulation, human-targeted deception) is influencing people or workflows so that an individual, support team, or system **grants privileges, discloses information, or bypasses an authentication step** that should not be permitted. In *account recovery*, the risk centers on one question: **who actually holds the right to reclaim an account when the old password, email, device, or MFA can no longer be used?**

For example, an attacker may know the account owner's name, email, phone number, or a few transaction details. They contact support saying they just lost their phone and need MFA turned off immediately. If an agent treats such easily gathered facts as sufficient proof, the adversary can hijack the account **without cracking the password hash**.

In the **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** module, we learn how to store and verify passwords against offline guessing, distinguish password hashing from decryptable encryption, use salts, select work factors for Argon2id, bcrypt, scrypt, and PBKDF2, and protect login flows. This lesson sits in the **Account recovery** chapter, focusing on the other side of credential safety: **the recovery process must be at least trustworthy enough not to nullify the protections on the normal login path**.

> A password KDF can make password guessing very expensive, yet it cannot protect an account if a conversation with a support agent suffices to delete MFA and grant password-reset authority to the wrong person.

## 1. Account recovery is a privileged authorization path

Users may need recovery because they forgot a password, lost an MFA device, lost email access, changed phone numbers, or suspect account takeover. These are all legitimate situations, yet they also create opportunities for adversaries to **impersonate the account owner**.

| Path | What does a normal user prove? | Risk when skipping verification |
|---|---|---|
| Password login | Knows a password matching the stored hash; passes MFA if required | Password guessed, leaked, or reused |
| Email password reset | Controls the channel receiving the reset token and meets policy conditions | Email compromised or link leaked |
| MFA device recovery | Proves account ownership via a registered recovery method | Fraudster asks to drop a protection factor |
| Recovery via support agent | Provides sufficiently trustworthy evidence through an approved workflow | Agent persuaded to use special privileges |
| Changing recovery email or phone | Proves authority to replace a channel capable of resetting the account | Adversary redirects recovery to their own channel |

**Recovery is not a simpler login.** It is a mechanism for restoring access when a routine factor is no longer available. If recovery policy asks only for public or easily purchased details, the system's effective security drops below that of its login flow.

### Distinguishing three types of evidence

- **Identifying information:** name, birth date, email, phone number, address, or order ID. These help locate the right record, yet on their own they usually **do not prove** the requester is the account owner.
- **Proof of factor control:** ability to use a registered passkey, backup recovery code, trusted device, or token sent to a currently verified channel. Strength depends on how that factor was enrolled and protected.
- **Identity verification evidence:** policy- and risk-governed checks that may require anti-spoofing controls and independent approval. Identity documents or photos **do not automatically** constitute unforgeable proof.

Never combine these into a single "trust score" merely because a requester knows many details. Those details may all stem from **the same leaked dataset**, and thus do not necessarily constitute multiple independent factors.

## 2. Threat model: who can influence recovery?

The system must account for external attackers, privileged insiders abusing access, and unintentional errors during support handling.

| Actor / risk source | Possible capabilities | Target to block |
|---|---|---|
| Outsider knowing public victim info | Name, email, social media, phone number, public history | Impersonating owner to request recovery channel swap |
| Adversary holding data from another breach | Personal info, address, old orders, security questions | Using stale data as "proof" |
| Adversary with access to victim's email | Reads reset links, receives notices, and may delete alert emails | Resetting password or swapping login methods |
| Adversary hijacking phone number | Can receive SMS or calls during takeover window | Bypassing SMS-only recovery steps |
| Manipulated support agent | Has permissions to view accounts, open cases, or trigger sensitive actions | Skipping checks and executing overrides |
| Insider abusing privileges | Uses legitimate credentials or support features | Taking over accounts, altering audits, or hiding changes |
| Bots/automated actors | Flood reset requests and support tickets | Enumerating accounts, overwhelming support, harassing users |

**Defending does not require enumerating every deception script.** Identify **authorization decision points**, who can influence those decisions, what evidence is accepted, and which conditions must halt or escalate the workflow.

## 3. Common forms of social engineering affecting recovery

### 3.1. Impersonating staff or the account owner

A requester may claim to be the account owner, an administrator, a colleague, or security staff. They cite titles, ticket numbers, company details, or urgent reasons. **Titles and confidence are not authentication factors**.

To a support agent, an incoming email or caller-ID display is merely **data from a communication channel**. It does not itself prove the sender is authorized to disable MFA, change a recovery email, or transfer administrative control.

**Defense:** verify via a previously registered channel independent of the requesting channel, or route into a controlled recovery workflow. Never call back a brand-new phone number just supplied by the requester and treat that as independent verification.

### 3.2. Creating urgency, fear, or authority pressure

A requester may claim "production is down," "a deal is about to fail," or "executives need this fixed right now." The goal is to push staff into skipping policy checks.

**Defense:** emergencies can warrant **priority intake and faster review**, but **never automatic lowering of authentication assurance**. For privileged accounts, urgency is typically a reason to increase scrutiny or require independent approval, not waive controls.

### 3.3. Using leaked personal info as security answers

Questions like "pet's name," "first school," "birth date," or "old address" can be found online, learned from acquaintances, or pulled from data breaches. Guessable answers may also be memorized or shared.

**Defense:** never use **security questions/KBA** (*knowledge-based authentication*) built on personal data as the sole factor for high-privilege recovery. If legacy systems still use them, evaluate and plan migration toward factors proving stronger control.

### 3.4. Exploiting SIM loss or phone number changes

Phone numbers are managed assets whose control can be transferred. SMS is useful for certain notification/verification flows, yet faces risks from SIM loss, number porting, and carrier compromise.

**Defense:** never treat receiving an SMS on **a new number declared in the same ticket** as sufficient proof to replace all recovery factors. For high risk, require stronger options than standalone SMS, check recent channel changes, and alert the old channel where appropriate.

### 3.5. Compromising email and requesting login-method changes

If email is the sole factor needed to reset the password and wipe MFA, an adversary who controls the mailbox can bypass every other layer. Short reset token TTLs do not help when the adversary still controls the mailbox and can simply request a fresh token.

**Defense:** separate **password reset** from **removing MFA or swapping recovery channels**. The latter actions should require additional evidence, notices to old channels, controlled delays, or independent review proportional to account sensitivity.

### 3.6. Forged documents and synthetic audio/video

Documents, photos, or voices on a call do not automatically prove account ownership. Images can be edited, IDs stolen, and voices cloned with synthetic media.

**Defense:** if policy genuinely requires identity verification, use a reliable workflow with appropriate privacy and independent verification capabilities. Never collect ID documents by default to substitute for good recovery design; the more sensitive data you store, the heavier the protection burden.

## 4. Why strong hashes cannot stop weak recovery

Suppose a system stores passwords with Argon2id, unique random salts, and benchmarked CPU/RAM costs. An adversary stealing the hash table must spend significant resources to guess passwords offline.

Yet if the support team has a function like:

~~~text
helpdesk_override(account_id):
    disable_all_mfa()
    set_recovery_email(requested_email)
    issue_password_reset_link()
~~~

without commensurate approval/identity verification, an attacker merely manipulates the **access-granting process**. The password KDF still works as intended, yet it is never invoked to verify the recipient of the reset authority.

| Defensive layer | What does it defend against? | What does it NOT defend against? |
|---|---|---|
| **Unique salt** | Reduces value of reusing hash computations across records | Staff granting recovery to the wrong person |
| **Argon2id/bcrypt/scrypt/PBKDF2 with proper cost** | Makes each offline password guess costly | Bypassing authentication through customer support |
| **MFA** | Raises difficulty of logging in with a leaked password | Support processes deleting MFA without sufficient proof |
| **High-entropy, TTL, single-use reset tokens** | Blocks token guessing and narrows reuse windows | Compromised delivery channel or support issuing tokens to the wrong actor |
| **Assurance-matched recovery process** | Lowers risk of transferring access when login factors are missing | Cannot fix all leaked-data or off-system fraud risks |

**Design conclusion:** protecting password hashes, login, recovery, and support permissions must be viewed as **one continuous security chain**. The weakest link can be the "lost phone" or "change email" step rather than the hash function.

## 5. Evaluating evidence trustworthiness

Not all evidence carries equal weight. An **illustrative** classification:

| Signal/evidence | What it actually proves | Should it suffice to remove MFA? |
|---|---|---|
| Knowing name, email, address, birth date | May know biographical info about the account | **No** |
| Calling from a phone number matching caller ID on file | Call currently presents that number, relying on telecom infrastructure | **No**, if relying solely on caller ID |
| Answering security questions based on personal info | Knows an answer that may already be leaked | **No** as sole factor |
| Controlling a previously verified email | Can currently receive messages on that email channel | Depends on risk; may be insufficient for removing MFA |
| Pre-issued, safely stored backup recovery code | Possesses a pre-issued recovery secret | Can be an official recovery path if rate-limited and single-use |
| Registered passkey/security key | Capable of using an authenticator bound to the account | Much stronger than personal signals, yet status must still be checked |
| Approved identity verification workflow | Evidence passed checks at defined assurance level | Still depends on account model, privileges, and policy |

Never add "knows email + knows birth date + knows address" together as **three independent factors**. All three may come from a single data breach. Conversely, **pre-registered recovery methods** stored separately from MFA typically provide a much stronger trust basis than something newly supplied by the requester.

### Evidence provenance must be explicitly separated

- **Pre-incident data:** recovery channels, devices, and registered unrevoked recovery codes.
- **Requester-supplied ticket data:** new email, new phone number, photos, lost-device narrative; treat as **claims to verify**, never self-proving facts.
- **Independent system signals:** security events, factor enrollment history, valid sessions, recent changes, risk alerts.

For administrative accounts or high-value assets, policy must explicitly define **minimum required evidence** and **combinations that are never sufficient** for an override.

## 6. A risk-tiered secure recovery workflow

Every product has distinct requirements, yet a defensive structure can look like this:

~~~mermaid
flowchart TD
    A["Account recovery request"] --> B["Rate limit, input validation, and abuse detection"]
    B --> C["Create scoped, time-bound, audited case"]
    C --> D{"Pre-registered recovery factor available?"}
    D -->|Yes| E["Verify via recovery code / passkey / valid channel"]
    D -->|No| F["Route to enhanced verification workflow"]
    E --> G{"Evidence meets policy?"}
    F --> H["Collect minimum evidence and run independent checks"]
    H --> I{"High-privilege account or elevated risk signals?"}
    I -->|Yes| J["Independent approval / waiting period / review"]
    I -->|No| G
    J --> G
    G -->|No| K["Deny or escalate per policy"]
    G -->|Yes| L["Issue narrow-scope, TTL, single-use recovery grant"]
    L --> M["User sets new password / re-enrolls factor per policy"]
    M --> N["Consistent commit, revoke appropriate sessions/tokens"]
    N --> O["Notify relevant channels and log audit"]
~~~

This diagram is a reference architecture. Not every account needs document checks or two-person approval; apply those controls **commensurately with action/risk**. Conversely, privileged accounts must never offer an automated "fast support" path that strips MFA over an urgent phone call.

### Overarching principles

1. **Start from pre-registered recovery methods** whenever fallback mechanisms are needed.
2. **Never let the requester manufacture their own authentication proof**, such as entering a new email and asking for a code sent there to prove ownership of the old account.
3. **Separate privileges:** a password reset token does not implicitly grant permission to swap email, turn off MFA, or read data.
4. **Enforce lifetimes and usage limits:** all temporary recovery rights need explicit scope, TTL, single-use, or revocation conditions.
5. **Apply delays/extra checks when risk is high:** especially when MFA, email, and password are all requested to change in one round.
6. **Notify pre-existing channels** when feasible and safe, so the owner notices and has a way to contest.
7. **Preserve availability:** overly rigid policies can permanently lock out real users, so maintain a controlled escalation path.

## 7. When the user loses password, email, and MFA

This is the **hardest case for assurance**. With no verifiable evidence left and all old channels lost, a system cannot be certain from spoken claims alone that the requester is the true owner.

Options can include:

- Using backup recovery codes the owner was previously instructed to store safely.
- Verifying with another device/passkey or pre-registered recovery method.
- Enhanced identity verification through an approved workflow, with risk evaluation and independent approval when needed.
- Enforcing controlled waiting periods for high-privilege actions, accompanied by alerts to old channels.
- Refusing to restore access if the **minimum evidence threshold** cannot be met; guiding toward appeals or policy-defined handling of data/entitlements.

**There is no perfectly secure recovery mechanism when all evidence disappears.** A system must explicitly document internally the trade-off between recoverability and takeover risk rather than creating a secret "backdoor" for support staff.

## 8. Sensitive scenarios: changing email or disabling MFA

The two operations below are generally far riskier than merely resending a reset link:

### Changing recovery email

Changing email effectively transfers **future ability to receive reset tokens**. If email can be changed solely by proving receipt at the **new email**, an adversary with their own inbox can hijack the account without ever controlling the old email.

Possible safeguards:

- Reauthenticate using an enrolled factor or a sufficiently trusted recovery workflow.
- Notify the old email/channel, unless doing so introduces a risk requiring special policy.
- Attach a waiting period or restrict sensitive actions after a channel swap depending on risk.
- Block changing email and self-disabling all MFA in the same low-assurance step.
- Record who approved, verification method, and policy version without storing excess sensitive evidence.

### Disabling or re-enrolling MFA

Removing MFA is not a "minor technical support tweak." It lowers protection on all subsequent logins. For accounts requiring strong MFA, MFA recovery should demand **policy-commensurate proof**, such as pre-issued recovery codes or a dedicated verification workflow.

When re-enrollment is necessary:

- Disable the old method **via an explicit decision**, never silently.
- Permit enrolling new factors only inside a **narrowly scoped, short-lived recovery session**.
- Send change notifications to trusted old channels if still reachable.
- Restrict sensitive privileges immediately post-change when risk warrants.
- Evaluate revoking old sessions/tokens, especially if takeover is suspected.

## 9. Designing support workflows: staff must not become the authentication factor

A common organizational failure is giving staff override permissions without mandatory technical guardrails. Security then hinges entirely on whether an agent stays alert during a phone call.

### Least-privilege separation

| Role | Should be permitted | Should NOT be permitted |
|---|---|---|
| Tier-1 support | Create cases, check general status, guide standard self-recovery | View plaintext passwords, read recovery tokens, arbitrarily disable MFA |
| Recovery verifier | Inspect **minimum necessary** evidence, record decisions in workflow | Skip mandatory conditions or alter audits |
| Independent approver | Approve high-privilege actions per policy | Self-create and self-approve cases without constraints |
| Token-issuing service | Mint narrow-scope recovery authority after policy passes | Issue tokens from an unauthorized client command |
| Security team | Review anomalies, incidents, control checks, and audits | Use emergency overrides as routine operational paths |

**Dual control** or two-person approval helps for high-risk actions, yet is no silver bullet: if two people trust the same forged data, evidence quality does not improve. Separate **executor, approver, and verification sources**, backed by tamper-resistant audits.

### Ticket-handling checklist for staff

1. Verify **which action** the request demands: password reset, email swap, MFA removal, admin recovery, or data export.
2. Communicate calmly; never let urgency pressure override policy.
3. Never ask users to share current passwords, OTP/MFA codes, recovery codes, or reset tokens **over chat/email/phone with staff**. Such secrets must be entered in dedicated verification flows when appropriate.
4. Never treat caller ID, sender display name, photos, or easily searchable account details as independent proof.
5. Cross-check pre-registered recovery methods; if insufficient, escalate to the enhanced workflow.
6. Never manually send a reset link to a new address simply because the requester provided that address.
7. Record verification results, policy version, and approvers; **never copy ID documents/passwords into free-form notes**.
8. Pause/escalate if there are signs of rapid multi-factor changes or conflicting claims.

Technical controls must guarantee frontline staff **cannot** disable MFA with an unchecked button. Anti-phishing training helps, yet it never replaces least privilege and enforced workflows.

## 10. Recovery tokens: scope, entropy, TTL, and single-use

Once the requester passes the appropriate policy, the system can issue a **recovery token** or **temporary recovery session**. This is a **limited grant**, not a new password or a full login session.

Minimum attributes:

| Attribute | Example description | Why it is needed |
|---|---|---|
| `purpose` | `password-reset`, `mfa-reenroll` | Prevents token misuse across actions |
| `account_id` | Account owner identifier | Prevents applying account A's token to B |
| `issued_at` and `expires_at` | Server-assigned lifetime | Tokens do not live indefinitely |
| `consumed_at` / `revoked_at` | Used/revoked state | Blocks replay and cancels when risk is detected |
| `assurance_level` / `policy_version` | Proof level achieved under policy | Prevents weak paths from granting high privileges |
| `case_id` and approver if needed | Controlled audit reference | Investigation and process accountability |
| `token_digest` | Digest/HMAC of random token | Avoids storing raw tokens in the database |

For random links, generate tokens with high entropy from a **CSPRNG**, e.g., 32 URL-safe encoded bytes. Never use phone numbers, timestamps, or account IDs as tokens. If using short OTPs, enforce strict attempt caps per flow/account/source.

**Note on hashing:** you can store a digest/HMAC of a high-entropy random token—such as SHA-256(rawToken)—because it differs from a human-chosen password. Never use `SHA256(password)` as a password hash: human passwords are guessable and require a slow password KDF with salt. Tokens must travel over TLS and avoid leaking through URL logs, analytics, referrers, browser history, or email forwarding.

### Non-negotiable rules

- GET requests opening a recovery page must never automatically change credentials; email scanners may visit links before the user.
- Check TTL and unused state **at the moment of execution**, not only when rendering the form.
- Consume the token and swap credentials **in the same atomic transaction** where the data model allows.
- Never allow two concurrent requests to redeem one token and set two passwords.
- After a successful recovery, invalidate old challenges per policy.
- If a recovery factor change exceeds the token's scope, require additional verification; never expand a token's privileges after issuance.

## 11. Password lifecycle after recovery

Once recovery authority is granted and the user sets a new password:

1. Validate the new password against policy, length, byte/Unicode rules, and breached-password checks.
2. Use **Argon2id** if approved by the organization, or bcrypt, scrypt, or PBKDF2-HMAC in applicable environments.
3. Generate a **fresh random salt** every time a hash is created; never reuse the old hash's salt.
4. Apply the **current benchmarked work factor**, never lowering cost under heavy recovery load.
5. Store the hash alongside algorithm, version, cost, and salt; never store plaintext or decryptable representations.
6. Increment the credential version and adjust sessions/refresh tokens per policy, especially when takeover is suspected.
7. Record audits, notify of changes, and revoke outstanding open recovery tokens.

Example:

~~~text
Before recovery:
  stored = bcrypt(cost=10, salt=S_old, password=P_old)

After successful recovery:
  stored = Argon2id(m,t,p, salt=S_new, password=P_new)

S_new is freshly CSPRNG-generated; algorithm and cost
come from approved policy, never from the client.
~~~

There is no `decrypt(oldHash)` operation. Users do not need to know their old password once they pass a sufficiently trusted recovery workflow to set a **new password**. **Never rehash the old hash as if it were a password** and call that a standard upgrade: if an old hash dump leaked, adversaries can still crack against historical data.

### Boundary between recovery and login completion

Immediately after a password change, do not automatically grant a session that bypasses MFA. Depending on your threat model, require a new MFA step, device check, or re-login, especially when the account just reset a second factor. **Authority to set a new password does not implicitly grant authority to read data or execute transactions.**

## 12. Workflow and pseudocode example

### Business flow

~~~mermaid
sequenceDiagram
    actor U as Requester
    participant S as Recovery service
    participant H as Verification unit
    participant DB as Credential/recovery store
    participant K as Password KDF
    participant N as Notification system

    U->>S: Request recovery
    S->>S: Rate limit, validate input, and check risk signals
    S->>DB: Create narrow-scope case
    alt Pre-registered recovery method exists
        S->>U: Request proof via valid method
        U->>S: Complete challenge on dedicated channel
    else No methods remain
        S->>H: Route to risk-tiered verification
        H-->>S: Audited outcome and approval
    end
    S->>S: Verify evidence/policy sufficiency
    S->>DB: Issue narrow-scope, TTL, one-time token
    S-->>U: Flow to set new credential
    U->>S: Submit token and new password over TLS
    S->>K: Hash new password, fresh salt, current cost
    K-->>S: Self-describing hash
    S->>DB: Transaction: check token, consume, update credential
    DB-->>S: Commit or reject
    S->>N: Policy-governed notices and security events
    S-->>U: Safe outcome, no privilege over-grant
~~~

### Recovery decision pseudocode

~~~text
function requestRecovery(identifier, context):
    enforceRequestLimitsAndBotControls(context)
    account = lookupAccountSafely(identifier)
    # Public response does not reveal whether account exists.
    if account exists:
        case = createScopedRecoveryCase(account)
        offerPreRegisteredRecoveryMethod(case)
    return neutralRecoveryRequestResponse()

function authorizeRecovery(caseId, evidence, context):
    enforceAttemptAndWorkflowLimits(caseId, context)
    case = loadCaseWithVersion(caseId)
    requireCaseOpenAndNotExpired(case)
    policy = getApprovedRecoveryPolicy(case.targetAction, case.riskTier)
    result = evaluateIndependentEvidenceUnderPolicy(evidence, case, policy)

    if not result.meetsRequiredAssurance:
        auditDeniedOrEscalatedDecision(case, result.safeReason)
        return denyOrEscalateWithoutGrantingRights()

    if policy.requiresIndependentApproval:
        requireRecordedApprovalFromSeparateAuthorizedReviewer(case)

    return issueRandomSingleUseScopedRecoveryToken(
        case.accountId,
        purpose = case.targetAction,
        assurance = result.assurance,
        expiresAt = approvedServerTimePlusTtl()
    )

function completePasswordRecovery(rawToken, newPassword, context):
    enforceRateLimitAndRequestSize(context)
    challenge = lookupChallengeByTokenDigest(rawToken)
    requireValidPurposeAndInitialExpiry(challenge)
    validateNewPasswordPolicy(newPassword)

    withBoundedPasswordKdfPermit():
        replacementHash = approvedHasher.hash(
            newPassword,
            currentHashPolicy
        )  # Fresh random salt.

    begin short transaction
        requireChallengeStillUnusedUnrevokedAndUnexpired(challenge)
        requireRecoveryApprovalStillValid(challenge)
        atomicallyConsumeChallenge(challenge)
        updateCredentialAndIncrementVersion(
            challenge.accountId, replacementHash
        )
        revokeOtherOutstandingRecoveryChallenges(challenge.accountId)
        recordSecurityOutboxEvent(challenge.accountId, "password-recovered")
    commit

    enforceSessionAndMfaReenrollmentPolicy(challenge.accountId)
    return safeRecoveryCompletionResponse()
~~~

**Pseudocode is a conceptual framework, not a production endpoint.** Always **re-check** TTL, authority, and case state inside the final transaction, as they may change while the KDF runs. Ensure the token is consumed **only if** the credential update commits. If the DB update fails, roll back both; if another request already changed the password, handle the conflict safely instead of overwriting.

## 13. Session management, alerts, and post-recovery privileges

An adversary may already hold a valid session or refresh token even when the owner changes the password. Therefore, updating the password hash is only **part** of the recovery response.

| Post-recovery action | Rationale | Design consideration |
|---|---|---|
| Revoke sessions or refresh tokens | Stop hijacked sessions from continuing | Session store, revocation epoch, and effective timestamps |
| Notify old or trusted channels | Give the owner a chance to spot changes | Do not disclose tokens/passwords; support contesting |
| Temporarily limit sensitive actions | Lower risk right after MFA/email changes | Risk-based waiting period; avoid indefinite false lockouts |
| Review enrolled MFA factors | Avoid silently keeping attacker-controlled factors | Scoped and audited re-enrollment workflow |
| Record events and approvals | Aid investigation and spot anomalous case chains | Limit sensitive data and enforce role permissions |
| Monitor anomalous post-recovery logins | Detect ongoing account takeover | Proportional signals without over-surveillance |

If using self-contained access tokens, **incrementing `credential_version` in the database does not automatically invalidate old tokens** if verifying services never inspect fresh state. Design session validation, token TTLs, revocation lists/epochs, or equivalent mechanisms.

Notifications must state clearly **what request or change occurred**, when, and **how to report if unauthorized**, without disclosing enough secrets for a recipient to trigger unintended actions. A "recovery completed" email sent to the old channel can be vital investigative evidence even if a fraudster swapped the recovery channel.

## 14. Account enumeration and harassment via recovery requests

A `/forgot-password` or `/recover-account` endpoint creates two kinds of risks:

1. Returning different errors for real vs. nonexistent accounts enables **account enumeration**.
2. Allowing unbounded emails/SMS or ticket creation targeting one account enables **harassing victims and overloading support**.

Combined defenses:

- Neutral responses regarding account existence, while recording sufficient state internally for investigation.
- Rate limits by source, target identifier, recovery session, policy-defined network ranges, and global service capacity.
- Resend cooldowns and email/SMS quotas so an attacker cannot flood the account owner with notifications.
- Decouple account lookup from authorization; never expose registered recovery factors to strangers.
- If using challenges/bot detection, evaluate accessibility and false positives; never let CAPTCHA substitute for proof of account ownership.
- Bound case lifetimes and reopen counts so unverified requests do not linger forever as pending grants.
- Evaluate timing disparities between existing and nonexistent accounts without running unbounded expensive KDFs merely to "equalize timings."

**Rate limiting protects online recovery**, not offline guessing against a stolen hash table. Conversely, strong Argon2id cannot stop a bot from flooding thousands of fake support tickets. Both defensive layers complement each other.

## 15. Evidence data, privacy, and auditing

Manual review flows can collect document photos, videos, identity attributes, or transaction histories. These items **carry sensitive value** and can themselves be leaked and reused for social engineering elsewhere.

A data governance policy should define:

- **Minimization:** demand only evidence needed for the risk level; prioritize pre-registered methods before collecting new data.
- **Access separation:** support staff must not automatically view all documents, recovery codes, hashes, or passwords.
- **Retention limits:** specify when to purge raw evidence while keeping necessary audit metadata; never keep copies indefinitely.
- **Purpose limitation:** never reuse recovery evidence for marketing, model training, or out-of-policy secondary purposes.
- **Encryption/authorization:** protect transit, storage, and backups of identity data when collection is unavoidable.
- **Audit tamper-resistance:** protect sensitive-action logs against unauthorized modification/deletion; executing agents must not delete their own trails.
- **Legitimate user recourse:** maintain support procedures when evidence is wrong, rejected, or disputed.

**Never collect passwords, OTPs, recovery codes, or reset tokens over support chat** just for "easier verification." Whenever secrets must be entered, provide protected, bounded verification flows and avoid saving secrets in tickets or screenshots.

## 16. Metrics and monitoring signals

| Metric/signal | Why it helps | Interpretation caveat |
|---|---|---|
| Daily recovery requests by source | Detects automated campaigns and behavioral shifts | Spikes can also stem from legitimate login outages |
| Case rejection/escalation rate | Shows risk levels and support workload | High rates do not by themselves prove staff are accurate |
| Rate of losing both password and MFA | Measures demand for enhanced verification | Avoid forcing users to submit unnecessary documents |
| MFA removals/email swaps by support | Tracks privileged actions | Audit separately by executor and approver |
| Time from case open to authorization | Spots overly fast overrides or bottlenecks | Never set speed KPIs that pressure skipping checks |
| Multiple tickets targeting one account | May indicate harassment or ownership disputes | Verify before jumping to conclusions |
| Recoveries contested after notification | Signals mistaken authorizations | Never dismiss feedback just because "ID was provided" |
| Unusual logins after credential change | May spot freshly compromised accounts | Combine legitimate signals while preserving privacy |
| TTL, replay, and consumed-token errors | Validates token control correctness | Never log raw tokens |
| Quota hits, KDF latency, queue depth | Prevents DoS on recovery and password hashing | Never lower KDF cost under load |

To measure quality, also track **false positives** (blocking legitimate users), valid recovery duration, token resend counts, and **false negatives** (fraudulent requests accepted) where measurable. Never optimize tickets-closed-per-hour as the sole agent metric.

## 17. Analytical scenarios

### Scenario A — Calling from the "phone number on file" to drop MFA

Caller ID matches the profile and the caller knows name/birth date, claiming the MFA phone is lost. Staff are pressured to disable MFA "in time for a meeting."

**Assessment:** Caller ID and personal data do not prove ownership. Never drop MFA under pressure. Guide toward registered recovery codes/devices or escalate through an approved enhanced workflow per account policy.

### Scenario B — Adversary can read victim's email

An account requires MFA on login, yet the email reset flow allows setting a new password while simultaneously deleting all MFA factors.

**Assessment:** This is an MFA bypass path. Separate password reset and MFA reset privileges; assess email trustworthiness in this context and require extra evidence or dedicated MFA recovery. When email compromise is suspected, notifying only that same email is insufficient.

### Scenario C — Requester swaps email to a new address

User claims the old mailbox is lost and supplies a new email. Staff send a code to the new email; the requester enters it and is allowed to swap the account email.

**Assessment:** That code only proves the requester controls the **new email**, not that they own the **old account**. Require an independent pre-bound evidence source or enhanced verification before switching recovery channels.

### Scenario D — User submits an identity document

An ID photo carries a name matching the account; staff plan to approve immediately without checking provenance, authenticity, or high-privilege conditions.

**Assessment:** Matching photo and name are insufficient on their own. If business logic uses identity proofing, enforce an evaluated workflow, sensitive-data controls, and risk-based approvals. Never treat photos as "secondary passwords."

### Scenario E — Same staff member creates and approves an admin case

A support agent can open a request, mark it verified themselves, and trigger MFA removal for an administrative account.

**Assessment:** Creates insider-abuse and single-point-of-failure risk. Enforce separation between execution and approval, mandatory workflows, independent audits, and higher evidence thresholds for privileged accounts.

### Scenario F — Recovery token unexpired yet already used

The user has set a new password, but the token's TTL has not elapsed and an old browser tab submits another password-change request.

**Assessment:** Tokens must be **single-use**. Consumption and password-hash updates must be atomic, verifying `consumed_at IS NULL` and `expires_at > now` at commit time. Never rely on TTL as proof that a token remains valid.

### Scenario G — Legacy unsalted password hash breach

An app previously used unsalted direct SHA-256. The team migrated to Argon2id, yet still lets support email temporary passwords on caller request.

**Assessment:** Both issues matter. Argon2id protects new hashes from offline guessing, yet emailing temporary passwords or granting recovery to the wrong person still opens account takeover. Eliminate both outdated hashes and weak support procedures.

### Scenario H — Legitimate recovery permanently blocked

A real user loses both device and email, yet the system lacks recovery codes, independent verification paths, or appeals; the account stays locked indefinitely.

**Assessment:** Security does not mean ignoring recoverability. Publish recovery options, encourage enrolling backup methods early, and design an escalation path with suitable assurance. When verification cannot be established safely, refusal may be necessary—accompanied by clear, humane handling.

## 18. Acceptance testing

| Test case | Expected outcome |
|---|---|
| Requester knows only email/birth date/address | Insufficient to disable MFA or swap recovery email |
| Caller ID or email name matches profile | Never treated on its own as proof of ownership |
| Valid registered recovery code | Accepted for exact purpose and single-use per policy |
| Wrong/reused recovery code | Rejected, rate-limited, no account details leaked |
| User controls new email but lacks old evidence | Cannot unilaterally change account email |
| User knows right password yet lost MFA | Does not drop MFA just for knowing password; uses approved recovery path |
| Regular vs. administrative account | Risk-appropriate assurance/approval and post-checks |
| Sensitive case missing mandatory independent approval | Cannot issue token/remove factor |
| Case creator tries self-approval when policy forbids | Blocked by authorization controls and audited |
| Recovery token wrong purpose/account | Cannot change password or other factors |
| Token past TTL or already consumed | Holds no authority even if link remains in email |
| Two requests redeem same token concurrently | At most one commits successfully |
| Case revoked while KDF runs | Rechecked prior to commit; credentials unchanged |
| Successful password reset | New hash with fresh CSPRNG salt and current cost |
| KMS/pepper unavailable if used | Fail closed; never drop pepper or lower KDF cost |
| Account locked/disabled for security | Recovery does not automatically bypass status restrictions |
| Existing vs. nonexistent email | Responses resist easy account enumeration; rate-limited |
| Bulk recovery requests against one account | Cooldowns/quotas and anti-harassment controls activate |
| Simulated phishing/support override | Staff cannot skip verification via manual actions |
| Email/MFA change sends alert to old channel where appropriate | Account owner has means to detect and contest |
| Post-recovery while old access tokens remain alive | Matches revocation/credential-epoch policy |
| Support stores ID photos in free-text notes | Blocked or governed by minimization/retention policy |
| Enrolling new factor post-recovery | Recovery session holds narrow scope, no full access |
| Legitimate user has no remaining factors | Appropriate escalation/support path without promising unverified access |
| Inspect audits/logs/backups | Zero plaintext passwords, OTPs, recovery codes, raw tokens, or peppers |

Test both **technical paths** and **human workflows**: tabletop exercises for support, real permission audits, anomaly scenarios, transactional correctness, and false-positive rates. A test checking "token expires on time" does not prove recovery resists social engineering if staff can still mint tokens arbitrarily.

## 19. Pre-production checklist

- [ ] Modeled all recovery paths: forgotten password, lost MFA, lost email/phone, channel changes, and privileged accounts.
- [ ] Never use name, birth date, address, caller ID, or guessable security questions as sole proof.
- [ ] Prioritize methods registered **before** account loss, such as recovery codes and backup passkeys/devices per policy.
- [ ] All-factors-lost path has enhanced verification, privilege limits, and clear handling when evidence is insufficient.
- [ ] Email swaps and MFA resets are distinct sensitive actions, not automatically bundled with password resets.
- [ ] Support holds least privilege, mandatory workflows, independent approval for high-risk actions, and tamper-resistant audits.
- [ ] Staff never ask users to read OTPs, passwords, recovery codes, or tokens over tickets/calls.
- [ ] Recovery tokens have high CSPRNG entropy, account/purpose scoping, TTL, and one-time use; never store raw tokens in DB/logs.
- [ ] Recheck case/token conditions at commit and guarantee atomic token consumption + credential update.
- [ ] New password hashes use fresh salts, approved Argon2id/bcrypt/scrypt/PBKDF2, and benchmarked work factors.
- [ ] Prevent bots/abuse from forcing unbounded KDF runs; never lower hash cost under load.
- [ ] Enforce rate limits/cooldowns, neutral responses, and account enumeration assessments on recovery endpoints.
- [ ] Post-recovery, handle sessions/refresh tokens, factor re-enrollment, and temporary session permissions per threat model.
- [ ] Notify old trusted channels where appropriate, enabling disputes and investigation of anomalous activity.
- [ ] User evidence is minimized, privacy-protected, retention-bounded, and access-controlled.
- [ ] Test fraud/abuse, races, support overrides, privileged account conditions, false positives, and legitimate recoverability.

**Conclusion:** Social engineering risks in account recovery emerge when systems **confuse claims, personal info, or urgency with proof of ownership**. A secure workflow treats recovery as a **privileged authorization path**, separates password resets from email swaps/MFA removal, relies on pre-registered recovery methods, enforces controlled approvals for high-risk cases, and records sufficient audits for investigation. Once recovery authority is genuinely established, new passwords must still be stored using a **password KDF with fresh salts and suitable work factors**, backed by token TTL/single-use and session management. **Strong hashes protect leaked passwords; strong recovery policies protect accounts when people or workflows are manipulated.**
