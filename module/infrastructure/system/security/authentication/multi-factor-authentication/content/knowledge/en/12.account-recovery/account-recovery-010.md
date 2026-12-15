# Waiting Periods, Independent Notifications, and Preventing Unauthorized Changes

When users lose a phone, security key, or all multi-factor authentication (MFA) methods, systems must provide a way to **recover access**. Yet recovery flows can also become dangerous attack paths: adversaries who hijacked email, know passwords, or deceive support staff can request authenticator replacement and then sign in as the account owner using their own devices.

Three control layers give account owners a chance to notice and stop unwanted changes:

1. **Controlled waiting periods (*security hold / cooling-off period*):** delaying when high-risk operations take effect after verifying recovery rights, instead of activating new methods immediately.
2. **Independent-channel notifications:** alerting the account owner through a pre-established trusted channel, not solely the channel just provided or potentially compromised by the requester.
3. **Ability to block unauthorized changes:** letting the owner report “Not me,” pause the request, safeguard sessions/credentials, and pivot to verification or incident response before changes take effect.

These layers **supplement** identity verification; they never replace proving the recovery requester is the account owner. This lesson belongs to the **Access Recovery** chapter of the **multi-factor authentication** security module, applying to services and organizations broadly, **independent of programming languages**.

After this lesson, you can model a recovery request, choose when waiting periods are warranted, design notifications capable of detecting takeovers, build safe reporting/blocking buttons, and test races across **hold expiry – activation – cancellation – revocation**.

## 1. Why Is Recovery a Weak Spot of MFA?

During normal sign-in, verifiers demand proof from a **registered authenticator**. When users lose authenticators, the system can no longer rely fully on that proof. It must invoke **recovery workflows**: backup codes, alternate authenticators, policy-matched identity verification, or controlled support.

If this workflow is weak, attackers need not break login MFA; they simply **replace the victim's MFA itself**.

```mermaid
flowchart LR
    A["Attacker holds password<br/>or recovery-channel access"] --> B["Requests authenticator swap"]
    B --> C{"Recovery workflow<br/>checks strong enough?"}
    C -->|No| D["Adds attacker's method"]
    D --> E["Signs in or makes future security changes"]
    C -->|Yes| F["Verify recovery authority"]
    F --> G["Controlled wait + independent alert"]
    G --> H{"Owner reports anomaly?"}
    H -->|Yes| I["Halt and investigate before activation"]
    H -->|No| J["Re-evaluate before allowing completion"]
```

**Receiving no reply does not imply user consent.** Waiting period expiry is merely one condition letting the system **continue evaluating** the request—never automatically proving identity or granting access.

### Assets at Risk

| Asset | Consequence if workflow is abused |
| --- | --- |
| **Account and identity** | Someone else is treated as the legitimate account owner. |
| **Authenticator list** | Attacker's factors added; owner's factors deleted or disabled. |
| **Recovery channels** | Email/phone altered to seize future recovery control. |
| **Sessions and tokens** | Old or new sessions keep accessing data post-incident. |
| **Critical privileges and data** | Access to personal data, finances, admin rights, or APIs. |
| **Audits and support workflows** | Unable to explain who requested, who approved, and why changes took effect. |

Recovery protection must match **the privileges an account can regain**, especially for administrative accounts or high-risk transactions.

## 2. Three Distinct Defense Mechanisms

| Mechanism | Question answered | What it cannot solve alone |
| --- | --- | --- |
| **Recovery authority verification** | Does the requester have sufficient grounds to recover the account? | Cannot ensure the owner knows a request exists. |
| **Waiting period** | Is there a window to detect, evaluate, and halt changes before taking effect? | Does not prove the requester is the rightful person. |
| **Independent notification** | Does the owner have a chance to spot unusual requests on a non-compromised path? | Cannot guarantee the user read it or will respond. |
| **Change blocking / dispute** | Upon seeing an odd request, can the user effectively halt or secure the account? | Does not automatically confirm every “not me” report is legitimate. |
| **Session/credential controls** | Stops attackers from exploiting privileges during and after recovery? | Does not replace initial identity proofing policies. |

Good systems combine mechanisms in the right places. For instance, **waiting 24 hours while sending alerts to an already-compromised inbox** creates only an illusion of security; attackers can delete alerts or prevent owners from seeing them.

## 3. When Should Waiting Periods Be Used?

A waiting period is the interval **between a trusted recovery milestone and when a risky operation may take effect**. It is typically considered when users lack a strong remaining authenticator and must use lower-trust recovery methods.

Situations potentially needing waiting periods or extra verification steps:

- Replacing **all** authenticators when no registered methods remain.
- Changing recovery phone/email simultaneously with adding a new MFA method.
- Recovery requested after login from an unfamiliar device/location or signs of credential leaks.
- Recovering **privileged accounts** empowered to create accounts, manage keys, or export sensitive data.
- Helpdesk needing to verify owners via high-risk exception processes.

Uniform waiting periods need not apply everywhere. If users retain a **strong backup authenticator**, they can re-authenticate per policy and swap devices safely without prolonged delays. Conversely, recovery relying solely on weak email may be **too unsafe to permit**, even after a week-long wait.

### No Single Hour Count Applies to Every System

Intervals like **15 minutes, 24 hours, or 48 hours** are strictly **policy examples**, not mandatory universal rules from NIST or every MFA system. Choosing durations requires weighing:

- Consequence if recovery is hijacked.
- Reliability of recovery evidence.
- Likelihood the real owner receives alerts and responds.
- Urgent access needs, service continuity, and risk of adversaries abusing holds for denial of service.
- Existing support, approval, and incident response workflows.

**Waiting periods are supplementary controls, not a third authentication factor.** Requests lacking sufficient identity evidence must be rejected or routed to proper verification, never maturing into valid merely by running out a clock.

## 4. Defining Timestamps to Avoid Gaps

A recovery workflow tracks several distinct clocks:

| Timestamp / deadline | Meaning |
| --- | --- |
| `created_at` | When the recovery request was created. |
| `proof_verified_at` | When recovery authority checks passed per policy. |
| `notification_dispatched_at` | When the system confirmed alerts entered allowed delivery channels. |
| `hold_until` | Earliest time completion may be **considered**. |
| `request_expires_at` | Hard deadline to proceed with the recovery transaction; afterward a new flow is required. |
| `activated_at` | When the new credential actually activates after final checks. |

**Never start the hold clock the moment anyone clicks “Forgot MFA”** if the workflow has not yet verified recovery authority or dispatched policy alerts. Starting too early risks owners receiving warnings right as the hold expires.

### Illustrative Example: High-Risk Device Replacement Request

Suppose an organization decides on a **24-hour** wait after initial verification and dispatching alerts over trusted channels. This is an **example policy**, not a mandatory standard.

| Time | Event | State |
| --- | --- | --- |
| Day 1, 09:00 | User creates recovery request. | `REQUESTED`, no new access yet. |
| Day 1, 09:10 | Recovery authority verification passes. | `PROOF_VERIFIED`. |
| Day 1, 09:12 | Alerts enter independent channels per policy. | `WAITING`, `hold_until` is Day 2 at 09:12. |
| Day 1, 11:00 | Owner spots odd request and reports “Not me.” | `ON_HOLD`, new credential not activated. |
| Day 2, 09:12 | Waiting period ends. | **Still cannot complete** because request is held. |

If no alerts or risk signals occur, reaching `hold_until` only moves the request into **eligible for further evaluation**; the server must still re-verify recovery rights, notifications, status, policy, and new authenticator validity.

### Delivery Does Not Equal User Reading

Notification systems may report `queued`, `sent`, or `delivered`, yet these signals **do not prove the account owner saw the alert**. For high-risk accounts whose flows depend on warning delivery, explicitly define what happens if **delivery fails or independent channels are gone**: try another channel, escalate verification, hold for manual review, or halt—never assuming “nobody objected so proceed.”

## 5. Independent Notification: Independent of What?

**Independent notification (*out-of-band security notification*)** travels via a path **not wholly reliant on the channel used to request/recover access**. Independence must be assessed against the **threat model**, not just tech labels.

| Notification channel | Useful when | Risks to watch |
| --- | --- | --- |
| **Pre-verified secondary email** | Recovery started from another device/app and secondary email is not under the same hijacked account. | Fails independence if sharing password, recovery, or auto-forwarding to the hijacked inbox. |
| **Still-trusted authenticator app/device** | User lost one device yet retains another registered device. | Untrustworthy if all authenticators lost or remaining device compromised. |
| **Alerts inside strongly authenticated session** | Owner holds a trusted session on a still-controlled device. | Session may be stolen or expired; never rely solely on old cookies. |
| **Pre-registered phone number** | Backup channel exists with appropriate protection. | SIM swap, call/SMS forwarding, recycled numbers, device takeover. |
| **Organizational support/in-person channel** | Privileged accounts or no trusted digital channels remain. | Needs contact identity verification, RBAC, and anti-social-engineering. |
| **Email/number newly typed on recovery screen** | Usable to contact the requester. | **Not independent** to alert the owner about that exact request. |

**Example:** if an attacker entered primary email and uses it to reset MFA, alerting **only that same primary email** creates no reliable detection boundary. Pre-established alternate channels or extra checks are needed.

### No “Absolute Independence”

Two emails inside one sync account, two phone numbers on one carrier, or two apps on one compromised device may share **common failure points**. In high-risk designs, map **shared dependencies** before declaring a channel sufficiently independent.

The goal is not “more notifications equal more security,” but at least one **detection path distinct enough from the attack vector under consideration**.

## 6. Notification Content: Actionable Without Leaking Secrets

A helpful alert should answer:

- **What is happening?** An authenticator change or recovery channel update was requested.
- **Which account/service?** Trusted service name and minimized account descriptor.
- **When was the request created?** Clear timestamp and timezone.
- **When is the earliest time changes could take effect?** If a hold applies, show the exact time.
- **If not you, what to do?** Instruct opening the official app/site or contacting security via known channels.
- **Is action required?** Avoid implying users must enter passwords or OTPs to “cancel” a request.

**Sample alert** (illustrative wording):

> We received a request to change authentication methods for your account at 09:12. The change is not active yet. If you did not make this request, open the official app, go to Security, and select “Report unauthorized request,” or contact our published security support channel. Never share passwords, OTPs, or recovery codes.

### What Never to Send

- TOTP seeds, backup codes, private keys, session cookies, or access/refresh tokens.
- Full personal data or unnecessary device details.
- Links demanding users **immediately type passwords/OTPs on an unfamiliar website**.
- Tokens that could directly activate new credentials if messages are forwarded.

A reporting link can point to an **official page**; any capability token inside must be random, expiring, purpose-limited, and server-verified. High-impact actions require verification via **trusted sessions or authenticators** rather than letting a single email click decide account changes.

### Defending Against Spoofed Alerts

Attackers can send **fake alerts** tricking users into sharing codes or clicking links. Official alerts should guide users to **open apps or type known service URLs themselves**, avoiding mandatory clicks on hard-to-verify links. Systems should also maintain a security event history directly inside account settings.

## 7. “Blocking Changes” Is More Than a Cancel Button

Effective dispute rights must **enforce at the server control point**, bind to the exact recovery request, and occur before new credentials become usable.

### Three Response Tiers

| Tier | Scenario | Appropriate action |
| --- | --- | --- |
| **Report suspicion** | Alert recipient says “Not me” without an authenticated session. | Record risk signal, pause high-risk request when appropriate, require extra verification. |
| **Authenticated cancellation** | Owner uses a still-valid trusted authenticator/session. | Cancel the exact request; preserve evidence and confirm result. |
| **Incident response** | Evidence shows account or recovery channel compromised. | Freeze sensitive actions, revoke suspicious sessions/credentials, investigate and assist safe recovery. |

**Never let anyone knowing an email address click “Cancel” infinitely:** that becomes a denial-of-service (DoS) tool against legitimate users. An unauthenticated signal can **trigger a bounded risk hold/review**, whereas lasting edits or indefinite locks require proper verification and support.

### When the Owner Reports “Not Me”

1. **Log the event** against the exact recovery transaction ID.
2. **Prevent new activation** before assessment; move request to `ON_HOLD` or `DISPUTED` if needed.
3. Verify the disputer via **still-trusted channels** or suitable support workflows; avoid leaking sensitive info.
4. Review recent changes: password resets, added devices, email/phone edits, new sessions/tokens, odd permissions.
5. Revoke or limit suspicious sessions/credentials **based on evidence and policy**, not blindly cutting all legitimate owner access.
6. Communicate outcomes and guide safe recovery via verified channels; retain audit logs for investigation.

A “Not me” button must **wire into real handling workflows**, not merely flip a UI badge or drop mail into an unmonitored inbox.

## 8. State Model for a Recovery Request

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: Initiate request
    REQUESTED --> PROOF_VERIFIED: Verify recovery rights
    REQUESTED --> REJECTED: Insufficient proof / limit exceeded
    PROOF_VERIFIED --> WAITING: Notification and hold policies met
    PROOF_VERIFIED --> ON_HOLD: Risk signal present
    WAITING --> ON_HOLD: Reported not me / risk / alert failure
    WAITING --> ELIGIBLE: Hold ended, still valid
    ELIGIBLE --> ON_HOLD: Policy changed / anomaly
    ELIGIBLE --> ACTIVATED: Final checks and atomic commit
    REQUESTED --> EXPIRED: Deadline passed
    WAITING --> EXPIRED: Deadline passed
    ELIGIBLE --> EXPIRED: Deadline passed
    ON_HOLD --> CANCELLED: Dispute confirmed / fraud found
    ON_HOLD --> PROOF_VERIFIED: Review and valid re-approval
    ACTIVATED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    REJECTED --> [*]
```

State names are **reference design models**. What must hold are the **security invariants**:

- New credentials remain **pending** prior to recovery completion; unusable as active factors.
- **Hold expiry ≠ automatic activation:** re-check authority, status, deadline, and policy at decision time.
- **Cancelled, expired, or rejected** requests never resurrect from late callbacks.
- A recovery transaction is **consumed at most once** per policy; concurrent requests never mint extra unintended credentials.
- Authority to flag risk **does not grant authority to change account ownership or add credentials**.
- Recovery sessions are scope-limited, never turning into full-privilege app sessions.

## 9. Separating the Waiting Phase from the Activation Phase

Full factor recovery should separate **proving authority** from **granting future auth power**.

```mermaid
sequenceDiagram
    actor U as Recovery requester
    participant S as Recovery Service
    participant P as Policy / Identity Check
    participant N as Independent Alert Channel
    participant V as MFA Verifier / Credential Registry
    actor O as Account owner (if reachable)
    U->>S: Start authenticator swap request
    S->>P: Verify recovery authority
    P-->>S: Result and assurance level
    S->>S: Create expiring request in pending state
    S->>N: Send alert via pre-registered contact
    N-->>O: Pending change notification
    S-->>U: Display WAITING / hold_until status
    alt Owner reports unauthorized
        O->>S: Report not me via trusted channel
        S->>S: Freeze request and investigate
        S-->>U: Cannot complete change yet
    else Hold ends without objection
        S->>P: Re-evaluate state, risk, and evidence
        P-->>S: Eligible / ineligible
        S->>V: Activate credential only after final check
        V-->>S: Atomic commit result
        S->>N: Send outcome alert via trusted channel
    end
```

### During the Waiting Period, What Privileges Does the Requester Have?

Apply **least privilege**:

- View **recovery status** and necessary guidance.
- Optionally continue identity verification, supply extra proof, or cancel their own request per policy.
- **Block pending authenticators from signing into apps** or performing sensitive actions.
- Grant no full admin sessions merely for “having submitted a recovery packet.”
- Block replacing old email/phone with a new contact and treating that new contact as an independent alert channel for the same request.

For suspected compromised accounts, **temporarily freeze credential, permission, and recovery-channel edits**. Restricting active access must weigh risks carefully to avoid wrongfully locking out legitimate owners.

## 10. Order of Factor Replacement and Handling Existing Sessions

Two distinct targets exist: the **pending new authenticator** and **existing authenticators/sessions**.

### If the User Retains One Trusted Factor

The user can complete **step-up** via the remaining factor, add a new credential, test it, and revoke the old device per workflow. Long holds are not always needed, yet factor additions/removals still require audits and alerts.

### If All Factors Are Lost

Verifying identity through recovery may not reach the assurance of old authenticators. **Holds, independent checks, extra approvals, or enrolling new credentials from restricted sessions** may be required depending on account rules.

### If Device or Session Compromise Is Suspected

- Evaluate **revoking suspected exposed authenticators** and cancel suspicious recovery requests.
- Inspect existing **session cookies, refresh tokens, access tokens**; password/factor swaps do not inherently invalidate issued sessions.
- For tokens unrevocable immediately, enforce short lifetimes, resource-side state checks, and designed incident controls.
- Notify the owner regarding **activated new credentials and revoked old credentials** over trusted channels.

**Never automatically wipe all old factors the instant anyone initiates recovery** if outsiders could abuse that for mass account lockouts. Revocation rules depend on evidence, state, and requester verification authority.

## 11. How Can Attackers Bypass These Control Layers?

| Attack vector | Design mistake | Mitigation |
| --- | --- | --- |
| **Primary email takeover** | Email-based recovery alerting only that same email. | Pre-verified independent channels, extra recovery checks. |
| **SIM swap** | SMS as sole recovery path for privileged accounts. | Stronger recovery methods, number-change detection, independent verification. |
| **Swapping contact pre-recovery** | New contact immediately serves as alert channel. | Separate trusted old contacts from pending new ones; delay/verify contact edits. |
| **Helpdesk social engineering** | Staff can bypass MFA/holds without verification. | Least privilege, identity checks, second approver when needed, audit. |
| **Spoofed alerts** | Emails telling users to enter OTPs to “stop a change.” | Guide opening official apps/sites directly, never share codes. |
| **Abusing “Not me” button** | Unauthenticated actor locks every request endlessly. | Rate limits, verified disputes, bounded holds, dispute resolution. |
| **Cancel vs. activate race** | Two nodes accept stale state concurrently. | Atomic transitions, re-check hold/risk/expiry at commit. |
| **Resending expired requests** | Retries auto-extend holds or revive transactions. | Fixed policy TTL, transaction IDs, server state. |
| **Fallback bypass** | Alert delivery failure drops holds or uses weak OTP. | Fail closed on high-risk edits, try alternate channel or review. |
| **Session theft pre-recovery** | Hold applies to new logins while old sessions freely edit credentials. | Step-up and policy enforcement across all security-edit endpoints. |

### When the User Has No Alert Channels Left

This is a difficult operational edge case, never “solved” by alerting an unverified contact. Organizations need **pre-designed alternative recovery paths**: valid backup codes, backup authenticators, risk-aligned identity verification, or approved support workflows. Delays or extra approvals may apply; never assume **unable to alert means go ahead and activate**.

## 12. Technical Design: State and Final Verification Checks

Logical recovery request record example:

| Field | Meaning |
| --- | --- |
| `recovery_id` | Unpredictable ID for a single request. |
| `account_id` | Server-fixed account identifier. |
| `purpose` | E.g., `REPLACE_MFA`; cannot mutate into granting admin access. |
| `requested_credential_id` | New credential in pending state. |
| `proof_context` | Verified recovery authority result, storing no raw secrets. |
| `notice_channels_snapshot` | Channels trusted prior to request, under data-minimization policy. |
| `created_at`, `hold_until`, `expires_at` | Server-controlled timestamps. |
| `notice_status` | Delivery state and failures requiring handling. |
| `status`, `version` | State with concurrency control. |
| `risk_flags`, `dispute_status` | Signals blocking or demanding extra review. |
| `approval_record` | Approval details when policy requires. |

**Never store plaintext recovery codes, passwords, or OTPs** in `proof_context`. Store audit info like “verified via which method, when, by whom, meeting which policy level.”

### Language-Agnostic Pseudocode

```text
request_recovery(account, requester, purpose):
    require authorized_recovery_initiation(requester, account, purpose)
    require rate_limit_and_abuse_checks_pass()

    proof = verify_recovery_eligibility(requester, account)
    if not proof.meets_policy:
        return DENIED

    notice_targets = trusted_contacts_registered_before_request(account)
    require notification_policy_can_be_satisfied(notice_targets)

    recovery = create_pending_recovery(
        account_id = account.id,
        purpose = purpose,
        verified_proof_context = proof.summary,
        pending_credential = provision_unactivated_credential(),
        expires_at = policy_request_deadline(),
        status = WAITING
    )

    ensure_required_notifications_dispatched(recovery, notice_targets)
    set_hold_until_using_policy_and_trusted_timestamps(recovery)
    return WAITING_WITH_LIMITED_RIGHTS


report_unauthorized_recovery(recovery_id, reporter_context):
    record_security_signal_without_revealing_account_details()
    apply_bounded_hold_or_review_based_on_risk(recovery_id)
    verify_reporter_for_high_impact_actions(reporter_context)
    if confirmed_unauthorized:
        atomically_cancel_recovery_and_block_pending_credential()
        trigger_incident_response()


finalize_recovery(recovery_id, verified_context):
    # Consistent locking/transaction across checks and updates
    begin_consistent_transaction()
    rec = lock_and_read_recovery(recovery_id)
    account = lock_and_read_account(rec.account_id)

    require rec.status == WAITING_OR_ELIGIBLE
    require trusted_server_now() >= rec.hold_until
    require trusted_server_now() < rec.expires_at
    require rec.dispute_status == NONE
    require rec.notice_status_satisfies_policy
    require verified_context_still_authorized_for(rec.account_id, rec.purpose)
    require rec.proof_context_still_acceptable
    require rec.pending_credential_is_valid_and_inactive
    require current_risk_and_approvals_meet_policy(account, rec)

    activate_pending_credential_for_exact_account(account, rec)
    mark_recovery_consumed_once(rec)
    commit()

    emit_security_audit_and_completion_notifications()
    return RECOVERY_COMPLETED_WITHOUT_AUTOMATIC_FULL_SESSION
```

**This is a security model, not implementation code.** Production implementations must solve data transactions, consistency between recovery store and credential registry, network errors, queued alerts, manual approvals, and separate session issuance. `ensure_required_notifications_dispatched` needs explicit error rules: if policy-level dispatch cannot be confirmed, **never silently skip the protection**.

### Concurrency: Cancel and Activate Arrive Simultaneously

Suppose one node receives “Not me” and shifts the request to `ON_HOLD`, while another node tries activating the credential post-hold.

```text
Before operation:
  recovery.status = WAITING
  recovery.version = 8

Node A: unauthorized report
  CAS WAITING/version=8 -> ON_HOLD/version=9

Node B: post-hold activation
  Only commits if still WAITING/version=8 and all policies pass

Result: at most one state operation wins.
If A wins, B cannot activate the credential.
If B committed before A, trigger post-incident handling and revoke
appropriate credentials/sessions; never pretend Cancel rolled it back.
```

Crucial is **atomicity between state checking and credential activation**. If the recovery service flips to `COMPLETED` while the credential registry lets another thread activate using a stale transaction, the race persists.

## 13. Protecting Legitimate Users and Accessibility

Waiting periods help catch fraud yet delay users needing access. Overly rigid rules trap real owners in long lockouts, while attackers abuse recovery requests for **DoS**.

Balancing measures:

- **Tier by risk:** replacing one device while holding a strong backup key differs from losing all admin factors.
- **Strong backup paths:** single-use recovery codes, backup authenticators, or suitable identity verification curb dependence on one device.
- **Transparent info:** display status, policy-expected timelines, remaining checks, and official support paths.
- **Accessibility support:** avoid mandating smartphones/SMS/biometrics alone when secure, user-compatible options exist.
- **Prevent endless holds via duplicate requests:** rate limit, stop enumeration, and keep at most one active request per scope.
- **Governed exceptions:** urgent overrides require accountable approval, adequate proof, restricted rights, and audit—never “temporarily turn off MFA” globally.

**Right to support does not mean lowering verification standards.** Aim for feasible recovery paths with commensurate protections, prepared before incidents.

## 14. Three Case Studies

### Case A — Primary Email Hijacked, Attacker Demands Passkey Swap

**Context:** Attacker accesses primary email and submits an MFA reset. Account holds a passkey phone and a pre-verified secondary security alert channel.

**Required design:**

1. Recovery cannot succeed merely because the requester reads primary email.
2. Alert the **prior independent channel** while still trusted.
3. Place the request in pending/hold per risk, keeping the new passkey inactive.
4. When the owner reports unauthorized activity, halt the request and inspect sessions, contacts, and credentials.
5. Without verifying the requester's identity, **refuse MFA swap** even after hold expiry.

**Lesson:** holds and alerts work when **independent of the risk source**; they cannot fix an inherently broken recovery verification path.

### Case B — User Lost All Devices, Cannot Receive Old Alerts

**Context:** User genuinely lost their phone, lacks backups, and old secondary email is inaccessible.

**Handling:** Do not send alerts to a newly entered contact from the same recovery form and treat it as independent. Route to an approved recovery process: commensurate identity proofing, potential extra approvals/holds per policy; audit and restrict privileges until the new authenticator safely enrolls.

**Lesson:** missing alert channels must not cause **fail-open** behavior, yet services need responsible support paths so legitimate users are not locked out forever.

### Case C — Owner Clicks “Not Me” Right Near Activation

**Context:** Hold ends at 10:00; at 09:59:59, user submits a block request. Concurrently, a worker runs finalization.

**Technical requirement:** both must meet at an **authoritative state store** with atomic updates. If the objection records before commit, **do not activate**. If the credential already activated prior to processing the objection, shift to **incident response**, evaluate credential/session revocation, and protect the owner; never claim “successfully cancelled” after activation took effect.

**Lesson:** blocking capability only matters if wired to the **final decision gate** and paired with post-activation incident response.

## 15. Test Matrix

| Scenario | Expected result |
| --- | --- |
| Requester lacks sufficiently strong recovery proof | Cannot proceed merely by waiting out the hold. |
| Newly created request without verified rights | Cannot activate or use pending credentials. |
| Owner holds strong backup authenticator | Can use safe policy replacement path without necessarily waiting long. |
| All factors lost on privileged account | Applies high-tier recovery, approvals/holds per policy. |
| Mandatory alert fails to send | Never assumes alert criteria met, never fails open. |
| Alert goes only to contact typed during recovery | Not treated as an independent channel. |
| Primary alert address sits in suspected hijacked email | Channel not trusted as sufficient independent control for scenario. |
| User never received or read alert | Never infers consent; full policy still required. |
| Hold ended, recovery lacks evidence | Does not activate. |
| Hold ended, request is `ON_HOLD` | Does not activate. |
| Request expires before hold finishes | Refuses completion and enforces new request flow. |
| Page refresh / retry recovery request | Does not auto-extend holds or spawn endless new transactions. |
| Cancelled request receives stale callback | Never resurrects or activates credential. |
| Two workers finalize same request | At most one consumption and one active credential per policy. |
| Concurrent cancel and activate | One state transition wins; state and credential stay consistent. |
| Repeated unauthenticated “Not me” clicks | Rate limited with risk handling, no permanent DoS lockout. |
| Owner authenticates with trusted device to cancel | Request cancelled and cannot complete afterward. |
| Attacker swaps email then requests recovery | Checks old contacts and contact-swap risk, not trusting new contact alone. |
| Recovery succeeds while suspicious old session lives | Applies revocation/review policy to related sessions and tokens. |
| New credential activated yet later reported fraudulent | Supports revoking credential, restricting sessions, investigating, and assisting owner. |
| Alert email holds seed/OTP/recovery token | Treated as data-protection bug; content minimized. |
| Account never registered secondary alert channel | Controlled alternate recovery exists without faking independence. |
| Recovery request from one account targets another | Account binding blocks altering another user's credentials. |
| Changing purpose `REPLACE_MFA` to `GRANT_ADMIN` | Rejects purpose mismatch. |
| Client clock tampered | Does not alter server-managed holds/deadlines. |
| Credential active while status is `WAITING` | Flagged as critical bug; verifier blocks pending credentials. |

Execute tests in **test environments with authorized accounts/devices**. Inspect not just alert screens, but also **recovery state, credential registry, sessions, and audit logs** after each run.

## 16. Audits and Operational Metrics

### Events to Log

- Recovery request creation: account, purpose, timestamp, transaction ID, and minimal context source.
- Recovery authority check outcome: method/assurance used, actor or approver if present.
- Notification channel selection: channel type, delivery status; avoid storing full contacts unnecessarily.
- Hold start/end, hold reason, “Not me” events.
- Recovery state transitions, authenticator activation/revocation, and related sessions.
- Alert delivery errors, commit failures, or race conflicts needing investigation.

**Never log** passwords, OTPs, TOTP seeds, private keys, recovery codes, session tokens, live bearer links, or raw biometrics.

### Useful Metrics

| Metric | Question answered |
| --- | --- |
| Recovery requests by method and risk tier | Which recovery paths see highest use? |
| Rate of recovery blocked for lacking proof | Is verification policy working? |
| Rate of alerts delivered via independent channels | Do owners have a fair chance to detect? |
| Requests flagged “Not me” | Signs of abuse or user workflow confusion? |
| Time from alert to dispute | Is the current hold window long enough for users to react? |
| Rate of held and reviewed recoveries | Excessive false positives or support bottlenecks? |
| Unauthorized changes detected post-completion | What are controls missing? |
| Rate of wrongful lockouts of legitimate accounts | Are holds/disputes abused for DoS? |

Measure effectiveness by **prevented takeovers, response speed, and legitimate user impact**, not just emails sent or hours waited.

## 17. Secure Recovery Design Checklist

- [ ] Defined **which privileges and assets** a recovery request can restore.
- [ ] Verifying recovery rights is **mandatory**, never replaced by waiting out a clock.
- [ ] Risk tiering exists: swapping one factor with backup differs from losing all factors.
- [ ] Waiting periods rely on **trusted server clocks** and policy, never client clocks.
- [ ] `hold_until` and `expires_at` separated; hold expiry never auto-activates credentials.
- [ ] Alert channels were **verified pre-request** and evaluated independently of suspected hijacked recovery paths.
- [ ] Fallbacks exist when old email/phone is unreachable or alert delivery fails.
- [ ] Notifications specify action, account/service, timestamp, and official reporting path.
- [ ] Never place secrets, OTPs, session tokens, or high-privilege bearer recovery links in alerts/logs.
- [ ] Users can report “Not me” via a clear server-enforced path.
- [ ] Hold actions are rate-limited against DoS; cancellations/major impacts appropriately verified.
- [ ] New credentials stay **pending** during holds and activate only after final checks.
- [ ] Re-verify account, purpose, policy, verification level, dispute state, and alerts at commit time.
- [ ] State transitions/credential activations are consistent and **replay/race-safe**.
- [ ] Cancelled, expired, or rejected requests cannot resurrect via retries or late callbacks.
- [ ] Response workflow handles cases where owners detect changes **post-activation**.
- [ ] Authenticator registration/replacement/revocation emits audits and independent alerts.
- [ ] Recovery sessions hold restricted privileges, never full login sessions.
- [ ] Existing sessions/tokens reviewed post-credential change.
- [ ] Support staff hold least privilege, clear approvals, and anti-social-engineering training.
- [ ] Accessible backup recovery exists without forcing smartphones/biometrics.
- [ ] Tested loss of all factors, compromised email, contact swaps, alert failures, near-activation cancels, and concurrent requests.
- [ ] Track metrics on fraud, wrongful lockouts, resolution times, and alert reachability.

**Conclusion:** In MFA recovery, **waiting periods buy reaction time**, **independent notifications help owners spot strange requests**, and **blocking capability forces halting or reviewing before issuing new auth rights**. All three work only when bound to a recovery transaction enforcing identity checks, server state, expirations, anti-race protections, and audits. An unverified request never becomes safe simply by running out a timer; an alert sent into a hijacked channel is not independent; and a “Not me” button detached from credential activation is pure theater. Strong recovery protects both **accounts against impersonators** and **legitimate users' ability to regain access**.

### References

- [NIST SP 800-63B-4 – Authentication and Authenticator Management (Account Recovery)](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP – Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
