# Account recovery

## 1. Account recovery is an authentication path

Account recovery is the workflow enabling a legitimate subject to regain access when they can no longer use one or more enrolled authentication methods. Situations include forgotten passwords, lost phones containing TOTP, broken security keys, lost email access, or suspected account compromise.

In the **Authentication requirements** chapter, recovery must be specified as a path that re-issues authentication capability and can restore access. If the sign-in flow requires MFA yet support staff can disable MFA from a single phone call, the effective protection level is dictated by that support flow.

This lesson aims to turn those risks into concrete, measurable, and verifiable security requirements, while linking requirements to architecture, logging, authorization, and test criteria across the development lifecycle.

A requirement like "users can recover accounts via email" fails to answer:

- When was the email verified, and was it recently changed?
- Is that channel sufficient to reset a password or also replace MFA?
- Post-recovery, do the attacker's old sessions remain valid?
- Should the user regain administrative privileges immediately?
- When even email is lost, what is the fallback evidence?
- How is it proved a token is single-use, even under concurrent submissions?

The specification must cover these questions before choosing a UI or code-delivery provider.

## 2. Distinguishing operations often conflated

| Operation | Purpose | Typical usable evidence | What must not be inferred automatically |
|---|---|---|---|
| Password change | Change password while still controlling the account | Valid session and appropriate reauthentication | Having a session does not allow changing every factor |
| Password reset | Set a new password when forgetting the old one | Accepted recovery evidence | Password reset does not authorize removing MFA |
| MFA factor recovery | Replace a lost or broken factor | Backup factor, recovery code, or approved workflow | Email alone is not implicitly sufficient for accounts requiring strong MFA |
| Contact channel recovery | Replace an unusable email or phone number | Evidence independent of the lost channel itself | Knowing the old email address does not prove account ownership |
| Post-incident privilege restoration | Re-enable privileges after isolating an account | Identity evidence, incident remediation, and proper approval | Successfully changing a password does not prove all unauthorized access is gone |
| Account unlock | Lift restrictions from failed attempts or operational holds | Unlock policy and necessary verification | A locked account does not always require replacing credentials |

Separating operations prevents granting excessive rights. A password reset token should not work for endpoints that change emails, delete MFA, or grant admin roles.

Account recovery also differs from data recovery. Regaining sign-in access does not automatically recover end-to-end decryption keys or data encrypted with a lost secret. If the design holds no key-recovery mechanism, the product must express that limitation clearly.

## 3. Starting from threat model and assets

### 3.1. Assets to protect

Beyond passwords and authentication factors, consider:

- Sign-in sessions, refresh tokens, and device-remembering states.
- Emails, phone numbers, recovery codes, and recovery routing metadata.
- Admin privileges, data-export permissions, and payout-beneficiary modification rights.
- API keys, authorized applications, and external account links.
- Verification evidence and personal information collected during support.
- Decision audit logs, notifications, and contact-channel change histories.

An account whose password was reset while the attacker still holds a refresh token can remain under attacker control. An account that changed its email yet keeps an API key created during compromise is likewise still unsafe.

### 3.2. Typical attack paths

| Risk | Exploitation vector | Consequence to prevent |
|---|---|---|
| R-01: Account enumeration | Comparing messages, response codes, or processing times | Leaking user lists and aiding targeted attacks |
| R-02: Recovery channel takeover | Controlling email, phone number, or sync account | Replacing credentials and taking over the account |
| R-03: Token guessing or theft | Trying short codes, reading logs, grabbing tokens from leaked URLs | Unauthorized recovery completion |
| R-04: Replay and concurrency races | Resubmitting used tokens or sending concurrently across nodes | Unexpected multiple credential changes |
| R-05: Social engineering support | Using public info, impersonating managers, fabricating emergencies | Bypassing MFA and approval workflows |
| R-06: Hijacking session then changing channel | Adding a new email and using it immediately to recover | Turning temporary access into long-term control |
| R-07: Old sessions staying alive | Continuing token usage after owner recovers account | Maintaining unauthorized access |
| R-08: Abuse to cause disruption | Flooding requests or intentionally exhausting retry budgets | Notification spam, locking out legitimate users |
| R-09: Account or tenant confusion | Mismapping email, tenant, or federated identity | Recovering into another subject's account |
| R-10: Support record exposure | Collecting and keeping excessive documents or sensitive data | Creating additional data-breach points |

From each risk, derive protective conditions and test evidence. Do not check merely whether legitimate users receive the email.

## 4. Defining assurance levels and accepted evidence

### 4.1. Do not equate "knowing info" with "controlling the account"

Name, date of birth, address, post history, or employee ID can help locate a profile, yet do not inherently prove the requester controls the account. Security questions based on public facts should never be the sole evidence to replace MFA.

Evidence types must be assessed by purpose:

| Evidence | What can it support? | Dependencies and limitations |
|---|---|---|
| Functional enrolled factor | Proves control of an existing factor | Must check freshness, method, and revocation status |
| Pre-issued recovery code | Proves possession of a recovery secret | Can be copied; needs strong entropy and single-use enforcement |
| Pre-verified email channel | Proves mailbox control at challenge time | May be compromised; does not itself satisfy every MFA requirement |
| Previously trusted device | Adds context or evidence if backed by suitable cryptography | Cookies or device fingerprints can be stolen or spoofed |
| HR records and org approval | Supports internal workflows with defined authoritative sources | Must prevent approver impersonation and collusion |
| Identity documents | Can assist matching if the account was bound to that identity | Increases privacy risk; forged or stolen documents can appear |

Do not default to demanding identity documents as the best solution. For a pseudonymous account never tied to real-world identity, a document bearing a sender's name does not prove ownership of that account.

Two channels do not automatically create two independent factors. If recovery email and phone number can both be reset via a single compromised account, they share a common point of failure that must enter the risk model.

### 4.2. Policy matrix by scenario

Example for a hypothetical application:

| Scenario | Sample handling path | Post-verification rights |
|---|---|---|
| User forgot password, still has MFA | Verify registered recovery channel and continue requiring MFA | Allowed to set new password; usage rights follow session policy |
| User lost one factor, has suitable backup factor | Reauthenticate with backup factor, replace lost factor | May issue session per actual authentication level |
| User lost factor, has recovery code | Check single-use code and supplemental conditions per risk level | Restricted session to re-enroll factor when policy requires |
| User lost all registered channels | Manual handling with independent evidence, or deny if insufficient | Do not grant access solely because requester knows profile info |
| Admin lost strong factor | Verify via org workflow, separation-of-duties approval, re-enroll strong factor | Restore admin privileges only once all conditions complete |
| Signs of account compromise | Incident workflow combining recovery, revocation, and review | Restrict risky operations until safety conditions are met |

Not every system can recover every account. Without sufficiently trustworthy evidence, denying recovery can be the right outcome by design. This decision must be finalized upfront and communicated clearly in the product.

## 5. Specifying recovery flows and states

### 5.1. Security-meaningful states

A sample state model:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> ProofVerified: Valid evidence
    Requested --> Expired: Expired
    Requested --> Rejected: Transaction exceeded limits
    ProofVerified --> RestrictedRecovery: Grant restricted recovery rights
    RestrictedRecovery --> WaitingApproval: Approval or waiting period needed
    WaitingApproval --> RestrictedRecovery: Conditions met
    RestrictedRecovery --> Completed: Replace credentials and apply revocation
    RestrictedRecovery --> Cancelled: Cancelled per policy
    Completed --> [*]
    Expired --> [*]
    Rejected --> [*]
    Cancelled --> [*]
```

This is a conceptual model; implementations may add states for approval, factor re-enrollment, or incident handling. Crucially, each state must define permitted actions and transition conditions.

- **Requested:** request just received; no right yet to alter credentials.
- **ProofVerified:** evidence verified for exact account and purpose; does not automatically create a full session.
- **RestrictedRecovery:** holds only permissions required to complete the permitted workflow.
- **WaitingApproval:** cannot complete changes until conditions are met.
- **Completed:** changes recorded transactionally, single-use evidence consumed, revocation states applied per policy.
- **Expired, Rejected, Cancelled:** cannot continue modifying credentials via that transaction.

An unverified recovery request must never auto-lock the account, delete factors, or revoke all sessions. If anyone can trigger those effects, the recovery endpoint becomes a denial-of-service tool.

### 5.2. Separating recovery sessions from normal sessions

After verifying a token, the system can issue a short-lived, narrowly scoped recovery session, for example:

```text
subject: account-123
purpose: replace-lost-factor
allowed_actions:
  - enroll-approved-factor
  - confirm-recovery
expires_at: server-determined timestamp
recovery_transaction: corresponding transaction
```

This illustrates server-managed data only. Never accept such a structure self-declared by a browser without protection and trust verification.

Recovery sessions must not call APIs to read customer data, create API keys, or grant admin privileges. If sign-in is needed post-recovery, issue a new policy-compliant session; never upgrade a restricted session merely by flipping a client-side flag.

## 6. Requirements for tokens, OTPs, and recovery codes

### 6.1. Mandatory token properties

Recovery tokens must:

1. Be generated via a cryptographically suitable random number generator.
2. Have unpredictability commensurate with lifetime, attempt counts, and impact.
3. Bind to the internal account and specific purpose.
4. Have issuance time, expiration time, and usage state controlled server-side.
5. Be usable only once for the permitted effect.
6. Be invalidated after relevant changes per policy, such as completed recovery.
7. Never appear in usable form in logs, analytics, or error messages.
8. Be stored in suitable verifier form rather than unnecessary plaintext.

For example, a 128-bit random token can be encoded as 22 unpadded Base64url characters. This is an illustrative choice for high-entropy tokens, not a formula for every product.

For sufficiently strong random tokens, store a hash or keyed verifier for comparison. For short OTPs, address database exposure separately: a small code space permits offline guessing even when hashed. Online throttling does not cover full verifier-store exposure.

If using signed self-contained tokens, signatures protect integrity and issuer only. Tokens still need server-side enforcement of purpose, audience, lifetime, and consumption/revocation status when single-use is required. Signatures do not encrypt contents.

### 6.2. Lifetimes and attempt limits

Policy example for regular-user password reset:

- Link tokens valid for at most 15 minutes.
- Post-verification recovery sessions valid for at most 10 minutes.
- If using short OTPs, one transaction allows at most 5 failures.
- Apply additional limits per account, access source, and aggregate load to prevent creating new transactions to keep guessing.
- When server time equals expiration time, evidence is treated as expired.

These numbers are hypothetical parameters. Real specifications must align code length, lifetime, attempt limits, delivery channel delays, and risk level.

Every resend request needs explicit rules regarding old codes, expiration, and counters. Never let resending inadvertently reset all anti-guessing limits. At the same time, avoid letting every new anonymous request cancel prior valid requests, since attackers could continuously disrupt the user's flow.

One option is allowing a bounded number of pending transactions and invalidating all related transactions once one recovery actually completes. The exact choice must balance anti-guessing and anti-disruption.

### 6.3. Delivering tokens via links

Links containing tokens can traverse browser history, email providers, gateways, and link scanners. Therefore:

- Links must target a pre-configured trusted origin; never build from untrusted Host headers.
- Redirect parameters must be controlled, preventing open redirects from leaking tokens.
- Receiving pages should not load third-party resources that might receive sensitive data.
- Set appropriate referrer policies and strip tokens from logging, tracing, and analytics.
- After valid exchange, remove secrets from the URL and use a restricted recovery session where appropriate.
- Never use GET requests opening a link to change passwords, delete factors, or complete recovery.
- Design deliberate confirmation steps so email previewers do not consume evidence or cause unintended changes.

Exchanging a URL token for a recovery session remains a security operation. Define consumption timing, replay protection, and behavior when link scanners or users reopen the page. Never merely move a secret into a cookie and ignore these requirements.

## 7. Executing changes and revocations consistently

### 7.1. Final decision point

Before completing recovery, the server must re-verify:

- The transaction is unexpired and not consumed, cancelled, or revoked.
- Evidence suffices for the type of change being made.
- Account, tenant, and purpose match the transaction.
- Required approvals, waiting periods, or new factor enrollments are complete.
- Recent security changes have not invalidated the decision.
- Request payload does not exceed recovery session permissions.

"Already checked on the previous screen" is insufficient. Meanwhile, the account might have been isolated, the transaction cancelled, or another recovery completed.

### 7.2. Atomicity and concurrency

Checking state then updating in two discrete steps can let two requests both succeed. Single-use requirements must be enforced by a suitable consistency mechanism such as database transactions or conditional updates.

Pseudocode:

```text
function completeRecovery(recoverySession, requestedChange):
    session = validateRestrictedRecoverySession(recoverySession)
    require(session.allows(requestedChange.type))

    begin transaction:
        recovery = lockRecoveryTransaction(session.transactionId)
        account = lockAccount(recovery.accountId)

        require(recovery.status == "PROOF_VERIFIED")
        require(serverNow() < recovery.expiresAt)
        require(recovery.purpose == requestedChange.requiredPurpose)
        require(recovery.accountSecurityVersion == account.securityVersion)
        require(requiredApprovalsAreValid(recovery))
        require(requiredWaitingPeriodHasEnded(recovery))

        applyAllowedCredentialChange(account, requestedChange)
        revokeReplacedCredentials(account, requestedChange)
        incrementAccountSecurityVersion(account)
        markRelatedRecoveryTransactionsInvalid(account)
        markRecoveryCompleted(recovery)

        appendDurableAuditEvent(account, recovery)
        appendNotificationOutboxEvent(account, recovery)
    commit transaction

    return requireFreshAuthentication()
```

Locks, lock ordering, and contention handling must be designed consistently to avoid deadlocks or lost updates. Pseudocode only illustrates invariants to protect.

Audit and notification events can be recorded durably via an outbox in the same transaction. External email sending need not happen inside the database transaction; include retry, deduplication, and failure tracking mechanisms.

### 7.3. Revocation scope

Specifications must explicitly list objects revoked per recovery type:

| Object | Question to decide |
|---|---|
| Old password | Can it still verify after the transaction completes? |
| Lost factor | Which exact credential is revoked, and which backup factors remain? |
| Active sessions | Revoke all sessions or a risk-defined subset? |
| Refresh tokens | Are token families and replacements invalidated? |
| Device remembering | Must previously trusted devices reauthenticate? |
| Recovery codes and transactions | When do old code sets, pending tokens, and old recovery sessions expire? |
| API keys and authorized apps | Revoke immediately or review within incident workflow? |
| Contact channels | Are there attacker-made changes that need review? |

For example, an application requires all old sessions and refresh tokens to become invalid within 60 seconds after completing compromise-suspected recovery. This is an architectural requirement: long-lived self-contained tokens without state checks will not satisfy it merely by changing a password.

An account security version only helps if checkpoints actually check it or receive revocation status within the committed deadline. Account for caches, cross-region nodes, and background jobs.

## 8. Support-assisted recovery and privileged accounts

### 8.1. Do not turn support into an easily spoofable factor

A support workflow must define:

- Who may intake, verify, approve, and execute.
- Mandatory evidence per account group.
- Which evidence is unacceptable standing alone.
- How to contact verification sources via pre-existing records.
- When secondary approval is required and rules preventing self-approval.
- Decision validity lifetime, granted rights, and audit logging.
- Handling emergencies, appeals, and suspected fraud.

Never call a new phone number supplied solely by the requester and treat it as an independent channel. Never accept "manager confirmation" without verifying the confirmer's identity and authority via trusted sources.

Support staff should act through tooling enforcing policies server-side. A procedural document is insufficient if the tool still offers an unrestricted "disable MFA" button.

### 8.2. Administrative accounts

For administrators, factor recovery can yield system-wide modification rights. A sample policy:

1. Verify via an organizational workflow with an authoritative source.
2. Require two independent roles to verify and approve.
3. Issue a restricted recovery session lacking data-administration rights.
4. Enroll and successfully test a permitted strong factor.
5. Revoke lost factors and access state per policy scope.
6. Reauthenticate prior to restoring admin privileges.
7. Log and notify all exceptions.

Waiting periods can reduce risk for changes like swapping contact channels or regaining privileges. Specify duration, start point, rights restricted during the wait, and cancellation conditions. A waiting period alone does not generate additional identity evidence.

Emergency access accounts need dedicated policies on custody, authorized users, monitoring, and post-incident review. Never use them as routine shortcuts to dodge recovery workflows.

## 9. Sample acceptance-ready requirement set

The requirement set below covers a hypothetical application with regular users and administrators. Thresholds are design examples, not mandatory standards for every system.

| ID | Requirement | Verification criteria |
|---|---|---|
| REC-01 | Public initiation endpoint must return a unified public response for existing and non-existent identifiers | Response code, structure, and message do not disclose accounts; separately inspect exploitable timing differences |
| REC-02 | Unverified initiation must not alter credentials, lock accounts, or revoke sessions | Flooding requests leaves the account owner's sign-in state unchanged |
| REC-03 | Link tokens must be cryptographically random, carry at least 128 bits of entropy, and expire after 15 minutes | Inspect generator/configuration; test expiration boundary using server time |
| REC-04 | Evidence must bind to account, tenant, purpose, and relevant security state | Password reset tokens fail to delete MFA, swap accounts, or switch tenants |
| REC-05 | Tokens or recovery codes must be consumed once via an atomic mechanism | Two concurrent requests across two nodes yield at most one successful mutation |
| REC-06 | OTP flows allow at most 5 failures per transaction and at most 10 failures per account in a 15-minute sliding window | New transactions, resends, or IP switches do not reset account limits |
| REC-07 | Recovery sessions expire in at most 10 minutes and call only APIs serving their issued purpose | Cannot read business data, export data, or create API keys with a recovery session |
| REC-08 | Password reset must not delete MFA or waive MFA requirements on the next sign-in | Post-reset, the account still requires mandatory factors; lost factors use a separate flow |
| REC-09 | Admin recovery requires verification, separation-of-duties approval, and strong-factor re-enrollment before restoring privileges | Missing a condition or self-approving fails to complete |
| REC-10 | After compromise-suspected recovery, all old sessions and refresh tokens must be rejected within 60 seconds | Verify old evidence fails across relevant nodes, regions, and caches |
| REC-11 | Emails/phone numbers changed less than 24 hours ago cannot serve as sole evidence to replace MFA | Swapping a channel then immediately requesting recovery fails policy |
| REC-12 | Completed transactions must write durable audits and enqueue notifications to pre-existing trusted channels within 60 seconds | Compare commit, audit, and queue-acceptance times; handle unusable old channels |
| REC-13 | Logs, traces, and analytics contain no tokens, OTPs, recovery codes, or out-of-policy identity documents | Inspect success, error, and retry branches using test secrets |
| REC-14 | If consumption state cannot be read or mandatory approval cannot be verified, recovery must not complete | Simulating timeouts, disconnections, and consistency failures makes no non-compliant mutations |

REC-01 does not mean every response must take the exact same number of milliseconds. Use uniform processing paths and asynchronous delivery, then evaluate exploitable differences under defined load. Avoid promising "un-enumerable" based solely on a generic message.

REC-06 must pair with send limits, anti-bot controls, and suitable retry-restoration support. Never let counters become permanent lockouts triggerable by outsiders. Paths using public keys or high-entropy tokens may need different anti-abuse policies.

REC-11 is a supplemental measure for a specific risk model. After 24 hours, a channel does not automatically become strong enough for every change. Channel-age checks must combine with evidence and account-type requirements.

REC-12 distinguishes enqueueing a notification from the user receiving or reading an email. Never promise inbox delivery times from a metric measuring only internal queue intake.

## 10. Tracing to architecture and test criteria

### 10.1. Risk – requirement – component matrix

| Risk | Primary requirements | Enforcement components | Acceptance evidence |
|---|---|---|---|
| R-01: Account enumeration | REC-01 | Initiation API, notification queue | Compare responses and measure timings under load scenarios |
| R-02: Channel takeover | REC-08, REC-09, REC-11 | Policy engine, channel management, MFA recovery | Email alone cannot remove MFA or seize admin rights |
| R-03: Token guessing/theft | REC-03, REC-04, REC-06, REC-13 | Token generator, verifier store, attempt limits, telemetry | Inspect config, limits, and recorded telemetry |
| R-04: Replay/concurrency | REC-05, REC-14 | Transaction store, locking or conditional updates | Two competing requests yield at most one change |
| R-05: Support social engineering | REC-09 | Support tooling, approval system | Self-approval rejected; direct API calls cannot bypass |
| R-06: Channel swap for long-term takeover | REC-04, REC-11, REC-12 | Channel history, change policy, notifications | Newly added channel insufficient for MFA-change flow |
| R-07: Old sessions alive | REC-10 | Session store, tokens, security version checks | Old tokens rejected within committed deadline |
| R-08: Disruption | REC-02, REC-06 | Anti-abuse, transaction management | Anonymous requests neither lock accounts nor revoke sessions |
| R-09: Account/tenant confusion | REC-04, REC-07 | Identity mapping, recovery API | Recovery effect never transfers to another subject |
| R-10: Support record exposure | REC-13 | Record store, permissions, and retention limits | Only authorized roles read; records purged per policy |

The matrix highlights requirements lacking enforcement points and risks lacking controls. It also provides inputs for security testing and architectural change reviews.

### 10.2. Components that must coordinate

A recovery flow typically traverses public APIs, authentication services, transaction stores, notification services, approval systems, session stores, and resource APIs.

Trust boundaries must be explicit in the design:

- Public APIs receive untrusted input; they do not decide assurance levels alone.
- Verifiers convert evidence into results with clear provenance.
- Policy engines determine granted recovery permissions.
- Credential modification services re-verify conditions at commit time.
- Resource APIs receive revocation status and permission limits within the specified deadline.
- Audit and notification systems support investigation and unauthorized-change detection.

Never store critical decisions solely in the browser or rely on a client-sent field like `recoveryApproved=true`.

### 10.3. SSO, account linking, and tenants

If identities are managed by an Identity Provider (IdP), delineate:

- Who is responsible for recovering identity passwords and factors.
- Who revokes application sessions and local permissions.
- What happens if the IdP recovered the account while the application retains old sessions.
- How identities map after email changes or account linking.
- Who holds authority to confirm users in a given organization.

Never auto-create local passwords for SSO-only accounts to "help recovery" if that bypasses organizational policy. Never merge two accounts solely because they share an email without accepted evidence and linking rules.

Email is a mutable contact address; stable identifier keys and tenant contexts must be managed separately. Someone with support rights in tenant A must never recover accounts belonging to tenant B.

## 11. Testing along abuse and failure paths

### 11.1. Test scenario suite

| Scenario | Action | Expected result |
|---|---|---|
| Happy path | Use valid evidence and complete before expiry | Updates only permitted info, writes audit, requires fresh auth per policy |
| Non-existent identifier | Submit request with fake account | Unified public response; no notification sent to arbitrary address |
| Wrong purpose | Use password reset token to call MFA-deletion API | Rejected, zero mutations |
| Wrong account/tenant | Swap account ID or tenant ID in request | Effect never transfers to another account |
| Time boundary | Attempt right before, at, and after expiry | Rejected at exact expiry per stated rule |
| Replay | Resubmit completed token or code | Produces no second mutation |
| Multi-node concurrency | Submit same evidence concurrently across two nodes | Only one transaction succeeds |
| Code resend | Request resend, test old/new codes and new transactions | Enforces validity rules while keeping cumulative attempt limits |
| Recovery session only | Call data APIs, create API keys, grant roles | All out-of-scope actions denied |
| Password reset with MFA | Complete reset then sign in with password only | Mandatory factor still required |
| Freshly changed channel | Use newly updated email as sole evidence to replace MFA | Fails policy |
| Support self-approval | Verifier also sends approval command | Server denies, emits audit |
| UI bypass | Call execution endpoint directly prior to sufficient approvals | Fails to complete |
| Old sessions | Use pre-recovery access and refresh tokens | Rejected within committed revocation window |
| Link scanning | Open email/link via scanner, GET, or preview | Neither changes credentials nor completes unintendedly |
| Dependency failure | Break transaction store, approval system, or notifications | Conditions never bypassed; notifications retried per design |
| Initiation abuse | Flood unverified requests | Neither locks account nor deletes factors; anti-spam limits apply |
| Competing recoveries | One flow completes while another stays open | Old evidence invalidated per policy; never overwrites new secret |

For cookie-based changes, also test CSRF defenses, cookie flags, and origin checks. For links, test Host headers, open redirects, referrers, and proxy log scrubbing. For mobile apps, verify links open the exact app without handing tokens to unauthorized components.

### 11.2. Evidence to collect during acceptance

Do not rely solely on HTTP codes. An endpoint may return an error after already changing a password or recording inconsistent state. Evidence should cover:

- Pre/post account and credential states.
- Transaction state, consumed tokens, and recovery sessions.
- Business effects proving no out-of-scope permissions were granted.
- Access token, refresh token, and device-remembering validity across checkpoints.
- Audit logs, queue events, and timestamps by server clock.
- Behavior under retries, timeouts, and concurrency races.

Use test accounts and synthetic secrets. Reports should never copy real tokens or identity documents to prove logs protect them.

## 12. Logging, notifications, and data privacy

### 12.1. Events to record

Sample events:

```text
recovery.request.accepted
recovery.proof.failed
recovery.proof.verified
recovery.rate_limit.applied
recovery.approval.granted
recovery.approval.denied
recovery.credentials.replaced
recovery.sessions.revoked
recovery.completed
recovery.cancelled
recovery.notification.failed
```

Each event should capture server timestamp, internal account ID if resolved, tenant, non-authorizing transaction ID, acting user or service, outcome, and appropriate internal reason code.

Never write usable tokens, OTPs, recovery codes, new passwords, or sensitive document copies into general logs. Correlation IDs must differ from secrets used to resume recovery.

User notifications should state change type, timestamp, steps if they did not perform it, and trusted contact channels. Avoid asking users to reply via email with passwords, OTPs, or recovery codes.

### 12.2. Choosing the right notification channel

If a hijacked session changed the email, notifying only the current email can help the attacker conceal the change. Policy should consider trusted pre-change channels and channel history within allowed retention bounds.

However, notifying an old channel might also leak info to a prior owner of that channel. Define history usage limits, minimal content, and handling when no independent channel remains. Never treat a notification as proof the account owner saw or consented.

An objection or recovery-cancellation request can also cause disruption. Define evidence and permitted effects of a "not me" button so unverified requests cannot delete factors or lock accounts indefinitely.

### 12.3. Minimizing support data

If verification records are required, specify purpose, minimal fields, storage location, readers, and deletion deadline. Distinguish raw data like document images from decision outcomes like "verified per procedure X."

Never retain identity records indefinitely merely because a recovery request once occurred. Also do not grant every support agent full document access if their job only requires viewing decision status.

## 13. Operations and metrics

Metrics must have clear definitions, denominators, and measurement windows.

| Metric | Sample definition | How used |
|---|---|---|
| Valid completion rate | Completed valid transactions / initiated valid transactions in period | Evaluates usability; excludes attack traffic |
| Completion time | From valid request to completion, split automated vs manual | Separates user time, waiting periods, and system processing |
| Exception rate | Recoveries taking exception paths / total completions | Detects over-reliance on bypasses |
| Revocation latency | From recovery commit to all in-scope points rejecting old evidence | Verifies targets like 60 seconds |
| Notification latency | From commit to queue intake or provider ack, measured per milestone | Do not confuse with when the user reads it |
| Suspected fraudulent recovery rate | Transactions reported/confirmed fraudulent per definition / total completions | Aids detection; depends on report and investigation quality |
| Overdue record retention | Unpurged records past retention / total due records | Controls data policy compliance |

Do not judge security solely from high completion rates. An easily hijacked flow can also post very high completion rates. Combine test outcomes, incidents, exceptions, and policy enforcement evidence.

For availability, plan for slow email, provider outages, lost devices, and users needing assistive technology. Fallback flows must still adhere to accepted evidence levels; incidents do not authorize disabling verification.

## 14. Specifications needing fixes before implementation

| Insufficient phrasing | Problem | How to clarify |
|---|---|---|
| "Allow password reset via email" | Unclear effect and evidence level | Specify valid channel, token, lifetime, change scope, and subsequent MFA |
| "Single-use token" | May still suffer race conditions | Mandate atomic check and consumption, with multi-node concurrency tests |
| "Password change signs out everywhere" | Unclear token types and deadlines | List sessions, refresh tokens, remember-device, and propagation SLA |
| "Support verifies manually" | Lacks evidence sources and authority | State evidence, roles, approvals, tool permissions, and audit |
| "ID document allows recovery" | Lacks linkage to registered identity | Accept only with valid matching basis and data policy |
| "Sending notification email suffices" | Does not prove user saw it; may hit compromised channel | Define channels, measurement points, failure handling, and objection paths |
| "Lost all factors so temporarily disable MFA" | Creates auth-level bypass path | Use separate recovery workflow, restricted rights, and proper re-enrollment |
| "Recovery finished means safe" | Attacker sessions, API keys, and changes may linger | Link to revocation, permission review, and incident response |

## 15. Applied exercise

An admin portal mandates WebAuthn at sign-in. Its forgot-password flow emails a link; clicking the link grants a full session. Support staff can delete all factors from an internal screen. Changing passwords does not invalidate refresh tokens.

Create an improved specification comprising:

1. At least five risks, covering email flow, support tools, and post-recovery lingering sessions.
2. Evidence matrix for regular users, admins, and losing all channels.
3. Uniquely identified requirements for tokens, restricted sessions, approvals, factor replacement, and revocation.
4. State diagram alongside permitted actions in each state.
5. Test cases for replay, concurrency, wrong tenant, lost dependencies, and direct API calls.
6. Acceptance evidence for revocation deadlines and permission boundaries.
7. Record retention and completion notification policies.

One remediation approach is blocking email links from directly issuing full sessions, keeping MFA requirements post-password-reset, separating support permissions, requiring proper factor re-enrollment, and folding revocation into the recovery transaction. Every change needs an enforcement point and proving tests; a procedural document cannot replace server-side controls.
