# Medium risk recovery

## 1. What is medium risk account recovery?

**Medium risk recovery** is the recovery branch for requests that show abnormal signs requiring additional verification, but do not yet have sufficient basis to be treated as an account takeover. The system only proceeds when the requester provides evidence appropriate for the operation to be performed.

For example, Linh lost the phone with her TOTP app, still remembers her password, and keeps previously issued recovery codes in a separate place. Linh starts recovery on a new computer, from a hotel network. The new device and network increase uncertainty; the password together with a valid recovery code can form a verification path permitted by policy.

If Linh only has a public email address and says she lost her phone, the system does not yet have a basis to allow deleting MFA. The risk level must be viewed alongside **evidence quality**, **change impact**, and **the assurance level the account must maintain**.

The labels low, medium, and high in this lesson are an internal classification of a hypothetical product. They do not map directly to AAL1, AAL2, or AAL3. NIST describes recovery requirements by assurance level and specific verification methods; implementations with compliance requirements must cross-reference those requirements separately. [NIST SP 800-63B-4, Account Recovery section](https://pages.nist.gov/800-63-4/sp800-63b.html#sec4-2).

The goal of the medium branch is to provide a controlled path: collect sufficient evidence, limit recovery privileges, observe risk changes, and complete only the approved operation.

## 2. When can a request enter the medium branch?

Classification takes place on the server. Values sent by the browser such as `risk=medium`, `trustedDevice=true`, or `mfaLost=false` are merely untrusted inputs.

| Situation | What needs clarification | Potentially appropriate handling |
| --- | --- | --- |
| Forgot password, using new browser, still has registered verification method | Which method does the requester still control, and which operation is it sufficient for? | Verify per policy then grant password-setting permission only |
| Lost TOTP, still has password and previously issued recovery code | Is the code still valid, unused, and independent of the lost device? | Consider medium branch with additional verification |
| Lost one device containing passkey, still has active passkey on another device | Can the user authenticate normally with the remaining passkey? | Prefer the post-authentication authenticator management path if eligible |
| Network changed, new device, multiple wrong entries, yet valid evidence remains | Is this usability difficulty or an automated brute-force sequence? | Limit attempts, re-evaluate before proceeding |
| Recovery email recently changed, alongside stolen-session alert | Are the verification channel and current session controlled by an attacker? | Route to investigation or high-risk workflow |
| No verification methods or established recovery paths remain | Is there an appropriate identity verification method supported by the product? | Route to controlled support; do not auto-grant permission from a medium score |

A new IP address can appear when a user travels. A familiar IP address can also appear when an attacker uses the same network or takes over a device. Therefore, do not use a single network signal to conclude account ownership.

In the model in this lesson, administrative accounts or accounts with special access privileges go through a separate policy. A medium score does not automatically open the general recovery path for every account type.

## 3. Separate verification evidence from contextual signals

The design should keep two datasets separate:

- **Verification evidence:** the verification result of a bound authenticator, a valid recovery code, or an identity verification outcome permitted by the workflow.
- **Contextual signals:** age of contact channel, device, network, request history, recent security changes, automation signs, and freshness of assessment data.

Geolocation and risk signals can support an authentication decision, but do not replace an authentication factor. OWASP also emphasizes that MFA reset mechanisms must avoid creating an MFA bypass path. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html).

Each piece of evidence must be bound to the account, recovery request, evidence type, verification timestamp, and security configuration version. A data field `emailVerified=true` is not enough to know which email was checked, when it was checked, and whether it changed afterward.

### 3.1. Check dependencies between channels

Two pieces of evidence can be compromised together by a single incident:

- Email and SMS are both accessed from the lost phone.
- Recovery codes are stored in the same cloud account currently being taken over.
- An old browser session may have had its cookies copied.
- A new email was added using a suspected session.

In these cases, counting completed steps can create a false sense of certainty. Policy must inspect the provenance and shared-compromise potential of evidence.

A token sent to a mailbox proves the ability to receive mail at the time of inspection. The privilege scope granted afterward still depends on the operation's policy. A password reset token does not automatically grant permission to remove MFA or change the recovery address.

### 3.2. Missing data must be represented explicitly

If the risk service does not respond, keep a state such as `UNKNOWN` or `UNAVAILABLE`. Do not convert a timeout error into `riskScore=0`.

In the illustrative design, insufficiently fresh risk data puts the request into a waiting state or review branch. The user still receives instructions on next steps; the system does not grant permission to change authenticators merely to bypass an infrastructure outage.

## 4. Build operation-specific policies

A recovery request should have a single clear purpose:

| Purpose | Narrow privilege grantable after verification | Changes requiring a separate decision |
| --- | --- | --- |
| `RESET_PASSWORD` | Set a new password for the exact account | Remove MFA, change email, issue API keys |
| `REPLACE_LOST_TOTP` | Register and confirm a replacement TOTP | Change phone number or add privileges |
| `REPLACE_LOST_PASSKEY` | Register a new passkey and handle lost credential | Recover the private key of the old passkey |
| `RESTORE_ACCOUNT_ACCESS` | Execute a recovery plan approved by the workflow | Automatically unlock all sensitive operations |

For passkeys, the new registration process creates a new credential. The service does not regenerate a lost private key from a recovery email. If the user still has an authenticator strong enough to authenticate and manage devices, that capability should be used per policy before choosing an access-loss recovery path.

An illustrative medium policy can consist of concurrent conditions:

1. Operation type belongs to the set supported for the medium branch.
2. Account does not belong to a group requiring special review.
3. No signal forces routing to a takeover handling workflow.
4. Evidence satisfies the exact combination required by the operation policy.
5. Security configuration and recovery channel still match the verified version.
6. Risk data remains sufficiently fresh at the completion step.
7. Delay, notification, and re-confirmation requirements have been completed.

For example, the hypothetical product might require a newly verified password together with a previously issued recovery code for the lost-TOTP replacement branch. This is an example design choice; which combinations are accepted must follow the system's threat model and assurance level.

Risk scores can select the handling branch, but must not replace mandatory conditions via addition and subtraction. A compromised-channel alert does not disappear just because the user has a long usage history.

## 5. Processing flow of a medium request

```mermaid
flowchart TD
    A[Recovery request] --> B[Check abuse and context]
    B --> C{Eligible for medium branch?}
    C -->|Yes| D[Verify evidence per operation]
    C -->|No or unclear| R[Appropriate branch or hold for review]
    D --> E{Valid evidence?}
    E -->|Not enough| F[Limit attempts and guide next steps]
    E -->|Enough| G[Notify and wait period if applicable]
    G --> H[Re-evaluate and fresh confirmation]
    H --> I{All conditions still valid?}
    I -->|No| R
    I -->|Yes| J[Grant narrow privilege and apply change]
    J --> K[Invalidate recovery grant, handle sessions, and notify]
```

### Step 1: Request intake

The server generates an unpredictable `recoveryCaseId`, stores the purpose, and performs the initial assessment. Public responses do not disclose whether the account exists. OWASP recommends consistent responses and controlling automated requests to reduce account enumeration and harassment via email or SMS. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Receiving an unverified request does not change the password, remove MFA, or revoke all sessions. If merely knowing an email can lock an account, attackers can turn the recovery feature into a disruption tool.

### Step 2: Verify evidence

The server checks evidence against the stored purpose. Results from another request are not automatically reused.

If the requester switches from resetting a password to replacing MFA, the server must recompute conditions. Do not keep the approval result of the old operation and grant additional privileges by editing parameters.

### Step 3: Apply waiting period and notification if needed

The hypothetical product might specify a 6-hour waiting period before replacing MFA in a subset of medium requests. This number only illustrates configuration; it is not a standard waiting period for all systems.

A waiting period creates an opportunity to detect and contest the request. It does not add identity evidence merely because enough time has passed.

Short-lived challenge tokens and waiting periods have separate lifecycles. A token might expire after 15 minutes in this example, while the case remains pending. Upon reaching the final step, the system issues a new challenge per policy; do not extend the initial token's validity across the full 6 hours.

Notifications are sent to verified contact points per the account's notification policy, especially those existing prior to the change request. NIST considers notification part of the recovery process to help detect fraud. [NIST SP 800-63B-4, Account Recovery Notification](https://pages.nist.gov/800-63-4/sp800-63b.html#sec4-2).

### Step 4: Re-evaluate before change

Before completion, check at least the relevant changes:

- The user reported not recognizing the request.
- Contact channels or the authenticator list changed.
- Another request already recovered the account successfully.
- A takeover alert appeared or risk data is no longer sufficiently fresh.
- Evidence expired or no longer matches the policy version.

Waiting period expiration only makes the case eligible for further consideration. It does not by itself create a full login session.

### Step 5: Complete only the approved change

The server issues a narrow recovery grant, executes the change, and invalidates that grant. After a password reset, the user goes through normal login per current policy. After replacing an authenticator, the system requires confirming the new authenticator before considering registration complete.

## 6. Manage state and evidence in the case

A case can store the following fields in the database:

```text
RecoveryCase
  id
  accountId
  purpose
  state
  createdAt
  expiresAt
  evidenceVerifiedAt
  evidenceExpiresAt
  eligibleAfter
  policyVersion
  authenticatorVersion
  recoveryChannelVersion
  riskAssessmentId
  riskAssessedAt
  revision
```

Do not store raw tokens, passwords, TOTP seeds, or recovery codes in general tracking cases. Detailed evidence is protected according to data type and appropriate retention limits.

| State | Meaning | Transition condition |
| --- | --- | --- |
| `CHALLENGE_REQUIRED` | Insufficient evidence yet | Complete challenge combination accepted by policy |
| `EVIDENCE_VERIFIED` | Evidence accepted for a purpose | Apply notification and waiting decision |
| `WAITING` | In waiting period | Reach next-review timestamp with no blocking events |
| `READY_FOR_FINAL_CHECK` | Ready for final check | Re-evaluate, fresh confirmation when needed, check versions |
| `COMPLETED` | Change committed successfully | Terminal state |
| `CANCELLED` / `EXPIRED` | Canceled or expired | Do not continue this case |
| `REVIEW_REQUIRED` | Requires another review workflow | Only proceed upon authorized decision |

If no wait is needed, the case can move from `EVIDENCE_VERIFIED` to `READY_FOR_FINAL_CHECK`. Every path into `COMPLETED` must still pass final server-side checks.

Do not rely on UI page order to protect state. Someone can call the completion API directly, replay an old request, or open multiple tabs. APIs must check state and privileges on every operation.

## 7. One-time tokens and narrow recovery grants

Recovery tokens need an explicit purpose, expiration, and usage state. Principles regarding random tokens, secure storage, single-use, and expiration are presented by OWASP in the password reset guide. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

In the illustrative design:

- Tokens bind to `accountId`, `recoveryCaseId`, `purpose`, and approved configuration versions.
- The database stores an appropriate verification value instead of the raw token.
- Password-setting grants are not accepted by MFA management APIs.
- Challenges and grants to execute changes are two objects that may have different expirations.
- All grants are re-checked when the case is canceled, expires, or account configuration changes.

For high-entropy tokens, a hash value can be stored for comparison. For short OTPs, hashing alone does not increase the search space; online attempt limits and appropriate verification-data protection are required. Do not treat a `hash` field as a complete solution for every type of code.

Links in emails may be opened beforehand by security scanners. Therefore, a GET that renders the page should not automatically consume the token and alter security data. The state-changing confirmation step uses an appropriate method such as POST, context checks, and CSRF protection when cookie-based.

Token-handling pages must avoid putting secrets into analytics, referrers, or logs. If exchanging a URL token for a server-side recovery context, the exchange must be controlled and subsequent pages should use a secret-free URL.

## 8. Prevent double completion and data changes between steps

Two concurrent requests can both see an unused token. Handling by reading `used=false`, updating the account, and only then writing `used=true` creates a race window.

An illustrative transactional flow:

```text
BEGIN TRANSACTION

1. Lock account, case, and recovery grant in a consistent order.
2. Check token, expiration, purpose, state, and revision.
3. Cross-check final assessment result:
   account, purpose, policyVersion, authenticatorVersion,
   recoveryChannelVersion, and decision expiration.
4. If mismatched or blocking event exists: reject and do not change credentials.
5. Mark recovery grant as used via conditional update.
6. Apply only the approved credential change.
7. Increment relevant security version; invalidate conflicting recovery grants.
8. Apply session handling plan and write notification event to outbox.
9. Mark case COMPLETED.

COMMIT
```

If the credential-change step fails, the transaction rolls back grant consumption as well. If notifications are sent via external systems, an outbox decouples committing data from sending while still allowing retries.

Do not hold database locks while waiting on a slow remote evaluation service. A decision can be obtained beforehand, bound to data versions, and then versions re-checked inside a short transaction. If data changed, re-evaluate.

Cancel requests and completion requests must contend on the same state or revision. If cancellation has committed, completion must not proceed from stale cached data.

When supporting idempotency, the idempotency key must be bound to the exact case, principal, and operation payload. Repeated requests can receive the old result consistent with their privileges; they must not generate extra credentials or re-issue sessions simply because the client re-sent the request.

## 9. Post-recovery session control

A recovery context should only access functions serving the case, such as viewing progress, submitting evidence, and executing the approved operation.

| Context | Privileges grantable in example | Privileges requiring authentication or separate decision |
| --- | --- | --- |
| No evidence yet | Initiate request, receive generic response | Read account data |
| Pending case | View case progress when authorized | Export data, transfer funds, change email |
| Narrow recovery grant | Complete exact credential change | Create API key, grant admin privileges |
| Post-recovery login | Privileges per current auth level and policy | Sensitive operations requiring extra confirmation |

The session handling plan must specify clearly:

- Whether lost sessions or devices are revoked.
- Which refresh tokens are invalidated.
- When remaining sessions must re-authenticate.
- Whether other recovery grants are canceled after this change.
- When post-recovery restrictions end and under what conditions.

If using `securityVersion` or `sessionEpoch`, verification points must actually check the version. Merely incrementing a field in the database will not immediately revoke self-contained access tokens if APIs still accept those tokens without checking state. The design must account for revocation mechanisms, caches, and token validity durations.

Session handling begins after verification milestones specified by policy. An anonymous recovery request does not have authority to automatically revoke all of a victim's sessions.

## 10. Anti-abuse and support design

Attempt limits must cover multiple dimensions: account, recovery case, access source, and notification-sending activity. IP-only limits can miss distributed attacks; account-only limits are easily abused to obstruct real users.

The example design uses the following measures:

- Backoff for code attempts and limits on resend counts.
- Coalescing duplicate notifications to reduce harassment.
- Limiting open cases per policy, while avoiding letting anonymous requests repeatedly cancel legitimate cases.
- Attaching CAPTCHA or anti-automation challenges in appropriate situations; this outcome must not count as identity evidence.
- Logging abnormal request sequences without exposing detection rule details to the requester.

An "I did not request recovery" button in an email can generate a contest signal and halt the case per policy. The privileges of this link need to be restricted. It should not automatically grant the clicker permission to change passwords or arbitrarily lock every account.

The support path must have evidence intake criteria, agent permissions, and a decision trail. A customer accurately stating their name, birth date, public transactions, or creating urgent pressure is not by itself sufficient to bypass verification. If no accepted verification path exists, staff explain the status and route to the proper workflow rather than unilaterally unlocking more privileges.

## 11. Example: Linh loses her phone containing TOTP

Suppose the product's policy allows replacing TOTP using a newly verified password together with a previously issued recovery code, with a waiting period for certain medium contexts.

1. Linh opens a `REPLACE_LOST_TOTP` request from a new machine. The system recognizes the unfamiliar context and creates a medium case.
2. Linh verifies her password and a valid recovery code. The server consumes the code per one-time-use rules and records the evidence result on the exact case.
3. The system notifies established channels, records `eligibleAfter`, and displays the next step. The case does not have access to ordinary account data.
4. After the waiting period, Linh performs the final confirmation required by policy. The system re-checks channel version, authenticator version, and risk assessment.
5. Linh registers a new TOTP in the approved context and proves ability to use that TOTP. The authenticator replacement is committed per the defined plan.
6. The system handles the lost authenticator, related sessions, and recovery code set per policy, then sends a completion notification.
7. Linh logs in through the normal flow with the new configuration. The recovery context loses its privileges.

Distinguish between the recovery code consumed in step 2 and the grant to execute the change in step 5. Completing one piece of evidence does not necessarily complete the case. If the case is canceled after using the code, the UI must guide the next path; the system does not automatically make a used code valid again.

Three developments that alter the flow:

| Development | Decision in example | Reason |
| --- | --- | --- |
| Linh only receives email, missing mandatory evidence combination | Do not allow replacing TOTP yet; guide remaining methods or support | Email access does not satisfy MFA replacement policy |
| Compromise report appears during waiting period | Stop self-service path and route to handling workflow | Context of the previous decision has changed |
| Two tabs submit completion simultaneously | Only one transaction modifies credentials | Change-execution grant is single-use |

## 12. Observe to tune policy

The system can log events such as `RECOVERY_REQUESTED`, `EVIDENCE_ACCEPTED`, `WAITING_STARTED`, `FINAL_CHECK_REJECTED`, `RECOVERY_COMPLETED`, and `RECOVERY_CANCELLED`.

An event for investigation should include case ID, internal account identifier, purpose, state, reason codes, policy version, timestamp, and correlation ID. Restrict who can view this data; do not write tokens, OTPs, recovery codes, passwords, or document contents into general logs.

Useful metrics include:

- Completion rate and completion time by evidence type.
- Transition rate from medium to review or high risk.
- Count of unauthorized recovery reports after completion.
- Drop-off rate at waiting period and final challenge.
- Frequency of risk service missing data.
- Notification spikes and support volume caused by attempt limits.

Evaluate simultaneously the ability for real users to regain access and the ability to prevent unauthorized recovery. A high completion rate alone does not prove a policy is safe; a high rejection rate alone also does not prove the system discriminates well.

A well-designed medium branch will answer four questions at the credential-change step: what evidence did the requester provide, what operation does that evidence permit, is the context still valid, and was that grant consumed safely.