# Step-Up Recovery Fallback When Step-Up Cannot Be Completed

**Step-up recovery fallback** is a pre-designed handling path for when a user cannot provide additional verification evidence in the usual way. In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this path helps users regain account control when they lose their password, MFA, passkey, or authentication device, while limiting attackers from abusing the recovery process.

For example, the system requires passkey authentication before changing MFA, yet the user just lost the device holding the passkey. A complete design needs a way to evaluate alternative evidence, scope permissions during recovery, and define completion conditions. Simply adding a "Can't do this step" button and dropping verification creates an account takeover path.

This lesson focuses on **safe flow transitions**, managing recovery requests, and handling cases where no self-service option remains eligible.

## 1. Distinguishing Three Types of Alternative Paths

| Handling Type | When Used? | Example |
| --- | --- | --- |
| Use another authenticator | User still holds a registered authenticator meeting requirements. | Use a backup security key instead of the passkey on a lost device. |
| Transition to recovery process | User can no longer authenticate per current requirements. | Use a combination of recovery code and remaining evidence per policy. |
| Retry or wait for system recovery | Issue lies in protocol, connectivity, or provider. | Keep verification requirements intact and allow retry when service is ready. |

All three cases may appear on the same UI, yet have different security outcomes.

Using another authenticator can complete a normal authentication. A recovery process may grant only restricted permission to set up a replacement authenticator. Retrying after a system outage creates no additional evidence.

Also distinguish end-user account recovery from administrator emergency access ("break-glass"). An emergency operational mechanism should not become an MFA-bypass button in ordinary personal recovery requests.

## 2. Identifying Why Step-Up Could Not Complete

The claim "I cannot verify" is an input to process, not evidence of account ownership.

| Cause | What May Be Happening | Handling Direction |
| --- | --- | --- |
| Challenge expired | User acted slowly or returned to a stale page. | Create a new challenge if request and attempt limits allow. |
| Repeated invalid responses | Typo, drifted OTP clock, or code-guessing behavior. | Enforce limits, provide guidance, and assess risk. |
| Browser lacks authenticator support | Current environment is incompatible. | Propose another eligible authenticator or a supported environment. |
| Lost phone or security key | Authenticator is no longer in the user's possession. | Select remaining authenticator or appropriate recovery process. |
| Suspected authenticator compromise | Someone else may hold the same evidence. | Exclude affected evidence from recovery paths needing an independent trust source. |
| SMS, push, or verification service outage | Unable to verify evidence yet. | Wait, retry, or use another policy-permitted path. |
| All supported evidence lost | Insufficient basis for automated recovery. | Escalate for procedural review or deny automated recovery. |

Never escalate privileges merely because a user failed repeatedly. An attacker can deliberately fail challenges to seek a less controlled path.

OWASP describes the risk of downgrading MFA requirements via weak fallback flows and recommends controlling transitions to lower-assurance methods. [OWASP Multifactor Authentication Cheat Sheet — MFA Downgrade Attacks](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#mfa-downgrade-attacks)

## 3. Conditions to Uphold When Transitioning Flows

### 3.1. Open Only Predefined Paths

The backend decides which paths are allowed for the account and action under consideration.

Never let the client send `fallback=true`, `skipMfa=true`, or `supportApproved=true` and treat that as authorization. The UI displays only choices permitted by the backend.

### 3.2. Preserve the Protection Objective

An alternative path may use different evidence than everyday login. Conditions, residual risk, and granted permissions must be evaluated within recovery policy.

Do not infer that a recovery step labeled "enhanced" achieves the same AAL as strong authentication. Nor alter mandatory requirements simply to help users finish faster.

### 3.3. Use Evidence with Appropriate Provenance

Evidence must be trustworthily bound to the account. A channel newly added by the requester does not by itself create evidence of prior ownership.

For example, entering a new email and receiving a code at that new email shows only that the requester controls that address. It does not prove they are authorized to replace MFA on the target account.

### 3.4. Grant Permissions in Stages

Permission to submit a recovery request does not mean permission to view private data. Permission to submit evidence does not mean permission to replace an authenticator. Permission to configure a new authenticator does not necessarily mean permission to perform all account operations.

### 3.5. Maintain Explicit Terminal States

A request may complete, expire, be cancelled, or be rejected. Every state must have rules for challenges, tokens, temporary permissions, and pending data.

If no eligible basis remains, stopping automated recovery is a pre-designed outcome.

## 4. Recovery Paths That Can Be Supported

### 4.1. Previously Registered Backup Authenticator

This is usually the least disruptive path if the user still has an authenticator satisfying policy.

For example, passkey on phone is lost, but a pre-registered security key remains. The backend requires proof using that key for that exact account and operation.

Do not merely check whether a credential exists in a list. Verify the actual response, revocation state, and related security conditions.

### 4.2. Pre-Established Recovery Evidence

Services can support saved recovery codes, recovery codes issued to an established address, or configured recovery contacts.

NIST classifies recovery methods into saved recovery codes, issued recovery codes, recovery contacts, and repeated identity proofing. Accepted combinations depend on account requirements; a single code is not sufficient by default for every case. [NIST SP 800-63B-4 — Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery)

Policy must specify which evidence must combine with which evidence. Two codes sent to the same mailbox or two codes from the same saved set do not become two independent sources.

Recovery contacts must have an established relationship and address via an approved process. Never let a requester designate a new contact during an incident and use that contact's confirmation to take over the account.

### 4.3. Identity Re-Proofing

This path requires a trustworthy matching baseline between the real-world identity and the account.

For example, a service that verified identity at account opening can have a process to repeat an appropriate portion of those checks. A pseudonymous account never bound to a real identity cannot have ownership proven merely by submitting a new ID photo.

Do not collect ID documents or biometrics by default for every service. You must determine whether that data actually proves a link to the account and which workflows are authorized to process it.

### 4.4. Controlled Support Handling

Support staff can coordinate evidence collection and review according to procedures. They do not themselves become an authentication factor substituting for the account owner.

For sensitive operations, a service may require distinct reviewers and approvers. Two people agreeing still does not make an evidence-deficient case eligible.

### 4.5. Waiting or Denying Automated Recovery

This is a necessary option when no evidence meeting requirements remains.

Messages should help users understand the status and official support channels. Never promise guaranteed account recovery when the system lacks a verification basis.

## 5. Designing Transition Conditions

Each recovery path should have a policy profile concrete enough for the backend to enforce.

| Aspect | Example Questions to Answer |
| --- | --- |
| Scope | Which password, TOTP, or passkey replacement does this path allow? |
| Entry conditions | Which account tier does it belong to? Is compromise suspected? |
| Evidence | Which evidence is mandatory, and which provenance is accepted? |
| Exclusions | Is an email suspected of compromise excluded? May a newly added factor be used? |
| Freshness | How long do the recovery decision and evidence remain valid? |
| Waiting period | When is waiting required, and what must be re-checked afterward? |
| Manual review | Who may view, assess, and approve? |
| Post-verification permissions | Only setting up a new authenticator, or anything else? |
| Expiration and retries | How can an old request be resumed? When must it restart? |
| Completion | How are related sessions, tokens, and authenticators handled? |

Do not design a default cascade like:

```text
Passkey unusable
    -> Try TOTP
    -> Try SMS
    -> Ask personal details
    -> Allow dropping MFA
```

A safer sequence requires policy decisions at each point:

```text
Current option incomplete
    -> Identify reason and context
    -> Find another eligible path
    -> Collect and verify that path's evidence
    -> Grant restricted permission for the exact request
    -> Complete or transition to waiting/rejected state
```

Failure of one option is not a license to switch to just any remaining option.

## 6. Managing Requests via Server-Side States

The example below models an authenticator replacement request after recovery. State names are illustrative, not a mandatory standard.

| State | Meaning | Maximum Permissions in Example |
| --- | --- | --- |
| `REQUESTED` | Request received, insufficient evidence so far. | Track context and view appropriate instructions. |
| `EVIDENCE_PENDING` | Collecting evidence along a permitted path. | Submit evidence for that exact request. |
| `REVIEW_REQUIRED` | Needs review under support workflow. | Supplement case and view publicly permitted status. |
| `WAITING` | Current evidence conditions met, but waiting control remains. | Monitor or respond to request within permitted scope. |
| `READY_TO_BIND` | Permitted to configure a replacement authenticator. | Configure the exact authenticator in the request. |
| `COMPLETED` | Change accepted and recorded consistently. | Flow ends; sign in anew per policy. |
| `EXPIRED`, `CANCELLED`, `REJECTED` | Request ended without completing the change. | View appropriate message or initiate a new request. |

```mermaid
flowchart TD
    A["REQUESTED"] --> B["Evaluate recovery path"]
    B --> C["EVIDENCE_PENDING"]
    B --> D["REVIEW_REQUIRED"]
    B --> X["REJECTED"]
    C --> E{"Evidence satisfies policy?"}
    D --> F{"Review and evidence both pass?"}
    E -->|Not yet, attempts remain| C
    F -->|Needs supplement| D
    E -->|Met| G{"Waiting condition applies?"}
    F -->|Met| G
    G -->|Yes| H["WAITING"]
    G -->|No| I["Re-check current conditions"]
    H --> J{"Time elapsed and all conditions still valid?"}
    J -->|Yes| I
    J -->|Needs re-evaluation| D
    I --> K["READY_TO_BIND"]
    K --> L["Configure and verify new authenticator"]
    L --> M["Complete change via single-use grant"]
    M --> N["COMPLETED"]
```

Every incomplete step must obey expiration and cancellation rules, even where the diagram omits all those edges.

Specifically, move from `WAITING` to configuration only when **conditions remain valid**. A timer expiring does not by itself verify identity.

## 7. What Should Recovery Context Store?

An illustrative record:

```json
{
  "requestId": "recovery-request-731",
  "subjectId": "account-123",
  "action": "REPLACE_TOTP",
  "targetAuthenticatorId": "totp-old",
  "contextRef": "restricted-context-902",
  "routeId": "existing-secret-and-saved-code",
  "policyVersion": "recovery-v4",
  "baselineSecurityVersion": 18,
  "evidenceRefs": [
    "evidence-281",
    "evidence-282"
  ],
  "state": "WAITING",
  "waitUntil": "2026-11-23T04:00:00Z",
  "requestExpiresAt": "2026-11-23T05:00:00Z",
  "version": 6
}
```

Identifiers and timestamps are illustrative only. A one-hour wait is not a universal requirement for every account.

Key points to note:

- `subjectId` and action are bound to evidence by the backend, never concluded from client input.
- `contextRef` points to a restricted context; a public request ID itself must not serve as an access credential.
- `routeId` identifies the chosen condition set, rather than recording a generic "fell back."
- `evidenceRefs` point to verification results, never storing plaintext passwords or recovery codes.
- `baselineSecurityVersion` detects whether security configuration changed while the request was waiting.
- `version` handles concurrent updates on the request itself.

If account configuration changes, re-evaluate which changes affect the decision. Never blindly proceed on a stale snapshot, nor treat a newly appeared email as a trustworthy channel for the pending request itself.

## 8. Protecting Tokens and Single-Use Evidence

A fallback flow may involve challenges, recovery codes, and short-lived execution grants. Each role must be defined.

| Data | Role | What Must Not Be Inferred |
| --- | --- | --- |
| Request ID | Look up workflow within permitted context. | Knowing the request ID does not mean permission to modify the account. |
| Challenge | Requests a proof. | Having a challenge does not mean verification succeeded. |
| Recovery code | Participates in a defined recovery path. | A valid code does not grant access to all functions. |
| Execution grant | Permits an approved operation within a specific scope and lifetime. | A grant is not a regular full-privilege session. |

Designs must use secrets generated by appropriate randomness, stored securely, and time-limited. Short codes need guessing protections and matching storage safeguards; hashing a short code does not by itself make it hard to brute-force if data leaks.

When a recovery code is verified successfully:

1. Mark the code as used and record the result for that exact request atomically.
2. Prevent that code from verifying concurrently in another request.
3. Resume based on persisted state and valid context.
4. Never revert the code to unused simply because the user closed their browser.

A continuation path is needed if the code was consumed before the user finished setting up the new authenticator. If the continuation context expires, the system requires other eligible evidence or evaluates per policy; never arbitrarily reopen old codes.

Never log OTPs, recovery codes, session cookies, or execution tokens in logs or support ticket contents.

## 9. Executing Changes Consistently

The pseudocode below illustrates completion after a recovery path has been approved. It does not show every implementation detail.

```text
completeFallback(serverContext, requestId, grantRef, candidateCredential):
    requireValidRestrictedContext(serverContext)
    enforceRequestIntegrity(serverContext)
    enforceAbuseLimits(serverContext, requestId)

    transaction:
        request = loadAndLockRecoveryRequest(requestId)
        account = loadAndLockAccount(request.subjectId)
        grant = loadAndLockExecutionGrant(grantRef)

        requireContextOwnsRequest(serverContext, request)
        requireState(request, READY_TO_BIND)
        requireNotExpired(request, serverTime())
        requireGrantMatchesActionAndContext(grant, request, serverContext)
        requireGrantAvailableAndFresh(grant, serverTime())
        requireRecoveryDecisionStillValid(account, request)
        requireAuthorizationForTarget(account, request)
        requireCandidateBoundToApprovedEnrollment(candidateCredential, request)
        requireCandidateProtocolVerification(candidateCredential)

        activateApprovedReplacement(account, request, candidateCredential)
        applyAuthenticatorAndSessionPolicy(account, request)
        consumeGrant(grant)
        markCompleted(request)
        enqueueAuditAndNotificationEvents(account, request)

    return completionResultWithoutGeneralLoginSession()
```

Key constraints:

- Grant binds to the exact account, action, target authenticator, and execution context.
- If operation data changes, relevant bindings must be re-evaluated.
- Grant checking and consumption must be consistent with the account modification.
- Repeated requests after success need idempotent handling; never perform a second replacement.
- Notification delivery failures must not cause a completed change to run again.

An outbox can persist events in the same transaction and hand them to the notification system afterward. If authenticators and sessions reside across multiple services, the architecture needs corresponding consistency mechanisms; never assume a single database transaction spans the entire system.

The new authenticator must pass protocol verification before activation. However, the requester controlling the new authenticator only proves the setup works; replacement authority must come from the prior recovery decision.

OWASP notes that recovery and re-enrollment flows can weaken passkey account protection if creating new credentials is uncontrolled. [OWASP Passkey Security Cheat Sheet — Account Recovery and Bootstrap](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#account-recovery-and-bootstrap)

## 10. Waiting Periods and Notifications

A waiting period creates an opportunity to detect unfamiliar requests, receive feedback from the account owner, or complete review. It creates no additional evidence about the requester.

Policy must specify:

- When waiting applies and which event starts the timer.
- Whether the request may be modified while waiting.
- Which alerts send the request back to review.
- How long the recovery decision remains valid.
- Which continuation evidence is required when the user returns.
- Behavior upon expiration or loss of browser context.

Do not take an initial short-lived grant and continually extend it across multi-day waits. A time-bounded recovery decision can be stored server-side, issuing short-lived execution grants only when conditions are met.

For an already consumed recovery code, do not demand re-entering that exact code to resume. The backend must check validity of the saved decision and continuation rules. When fresh evidence is required, specify which evidence types are permitted rather than silently updating authentication timestamps.

Notifications should indicate:

- A recovery or authentication-method change request occurred.
- Timestamp and necessary context at an appropriate data level.
- How to report a request the owner did not initiate.
- Official support channels.

A recently changed address may not be the sole trustworthy channel for sending alerts. Also do not blindly restore an old address merely because it once existed: that address may have been replaced due to loss of control.

Feedback links in notifications must be purpose-limited. A token solely for reporting a suspicious request must not simultaneously grant login or account-configuration privileges.

Silence after a notification does not by itself prove the requester is the account owner.

## 11. Manual Support While Maintaining Control

A support workflow needs entry criteria, evaluation steps, and authority bounds.

| Control Point | How to Apply in Illustrative Design |
| --- | --- |
| Separate requester verification from staff authorization | A staff member logged into support tools does not mean the caller is verified. |
| Structured records | Log evidence type, verification source, and decision reason via reference codes. |
| Least privilege | Allow approving the specific recovery type rather than directly editing any account field. |
| Risk-based additional approval | Require independent approvers for sensitive accounts or actions when policy specifies. |
| Resist impersonation and pressure | Never use titles, urgency, or public info as decision evidence. |
| Traceability | Link decisions to requests, policy versions, and authorized personnel. |
| Data protection | Collect and store only necessary records within permitted processing scope. |

Never ask users to read recovery codes or OTPs to staff if the workflow has a system-verified secure submission channel. Staff seeing secrets increases the number of places where secrets can leak.

If there is a dedicated workflow for an internal workforce, identify which HR data sources or confirmation channels carry validity and assess impersonation risks. Do not apply a phone-call confirmation model to all public services.

If an exception goes beyond normal policy, establish a well-defined exception governance path. Never use direct database modification privileges to resolve individual tickets while bypassing audit logs and permission bounds.

## 12. Service Outages and Anti-Abuse

### 12.1. Provider Outage Is Not Verification Evidence

When SMS or push services fail, the backend may keep the request pending, allow bounded retries, or offer another eligible path.

Never flip `verificationStatus` to success upon timeout. Unverifiable results must remain unverified.

If the risk evaluation service is down, behavior must be predefined. For sensitive changes, require an eligible evidence path independent of that service or pause; never default an outage to low risk.

### 12.2. Switching Paths Must Not Clear Attempt History

Limits are needed at challenge, request, and account levels as appropriate to the design.

Someone failing TOTP repeatedly and switching to recovery codes is still within the same abuse context. Per-challenge counters alone are insufficient to protect the overall process.

Creating a new request also must not become a way to reset all brute-force budgets.

### 12.3. Do Not Let Outsiders Easily Lock Out the Owner

An unverified recovery request should not automatically delete authenticators, revoke all sessions, or lock all logins.

Distinguish:

- Suppressing an authenticator from proposal in the current request because the requester says it is lost.
- Suspending or revoking an authenticator at the account level via an authenticated loss-reporting workflow and policy.
- Applying incident response measures from trusted system signals.

Actions with different impact levels require different bases.

### 12.4. Limit Account Enumeration and Bulk Notifications

At public entry points, use consistent messaging for both existing and non-existing accounts while avoiding easily observable timing differences.

Rate-limit email, SMS, and push sends. Status can be shown repeatedly to the same user without sending a brand-new secret every time they reload the page.

## 13. Example: Recovering After Losing a Phone

Suppose a personal document storage service has an account using password and TOTP. The user loses their phone, still remembers their password, and has a separately stored recovery code.

In the example, service policy accepts the combination of a valid password plus a previously issued recovery code to unlock TOTP replacement, provided no indicators discredit this evidence.

Processing flow:

1. The user selects "I can no longer use my authenticator app."
2. The backend creates a restricted context without granting document-reading permissions.
3. The backend evaluates the recovery path and verifies the mandatory evidence.
4. The valid recovery code is consumed once, with the result bound to the request.
5. If waiting or additional review is required per policy, the request enters the corresponding state.
6. Once all conditions pass, the backend issues short-lived permission to configure a replacement TOTP.
7. The user confirms the new setup; the backend completes the change consistently and handles related records.
8. The recovery flow ends. The user signs in with the new configuration before using regular features.
9. The system sends notifications about the change and how to respond if unauthorized.

Variants that change the decision:

| Variant | What Must Change |
| --- | --- |
| A backup security key meeting requirements remains | Can use that authenticator instead of going deep into recovery. |
| Recovery code resides in a sync vault suspected of compromise | Do not automatically treat that code as isolated from the incident. |
| Neither password nor recovery code remains | Open only another path for which the account truly qualifies; do not drop evidence requirements. |
| Recovery email was recently changed before the incident | Evaluate change history and provenance; do not rely solely on the new email. |
| User closes the page after the code was consumed | Resume via valid context or restart policy; do not restore the used code. |

This example does not assert every service must use the same combination or achieve the same AAL. What matters is grounded path transitions, restricted permissions, and controlled changes through completion.

## 14. Sessions and Access Privileges After Recovery

A recovery context should not be accepted by regular APIs as a full login session. Enforce context types and scopes on the backend, rather than merely hiding buttons in the UI.

When crossing an authentication boundary or changing privilege levels, rotate the session ID or secret appropriately to reduce session fixation risk. Old sessions must be handled server-side per policy. [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change)

If the account shows signs of compromise, changing the password alone may not remove the attacker's access. Address active sessions, compromised authenticators, unauthorized changes, and pending recovery requests. [OWASP Forgot Password Cheat Sheet — Account Recovery After Suspected Compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise)

In an illustrative design, the completion step may:

- Revoke authenticators identified as compromised per policy.
- Invalidate related sessions and refresh tokens.
- Invalidate old grants, password reset links, and recovery requests that could reopen unauthorized access.
- Require a fresh login with the updated configuration.
- Allow the verified account owner to review recovery methods and related changes.

With self-contained access tokens, revoking refresh tokens does not automatically invalidate already issued access tokens immediately. A state check, security version mechanism, or an explicitly accepted short validity window in the architecture is needed.

Do not display "account is secure" merely because a new password was saved while an attacker's session can still be used.

## 15. Observing Fallback Path Effectiveness

Monitor both user completion ability and abuse risk.

| Metric | Interpretation |
| --- | --- |
| Fallback transition rate | Requests switching paths divided by step-up requests for the same operation group and period. |
| Completion rate per path | Completed requests divided by started requests for each path; separate user errors from service failures. |
| Count of requests with no eligible path | Indicates need for backup authenticator preparation or improved support workflows. |
| Wait time and manual handling duration | Helps spot bottlenecks causing prolonged lockouts. |
| Path switches before success | May suggest UI bugs or downgrade-probing behavior. |
| Blocked code or grant reuse count | Correlate across concurrent requests, valid resends, and attack indicators. |
| Changes reported by account owners | Must be combined with investigation results to assess post-recovery takeover risk. |

Never boost completion rates by silently dropping a mandatory requirement. Nor treat many blocked users as proof that the system defends well.

When specifying a fallback path, design documentation must cover **transition conditions, required evidence, permissions in each state, termination criteria, and final session handling**. The models and pseudocode in this lesson are study examples; applying a specific standard requires reviewing all recovery, authenticator, and session requirements of that standard.
