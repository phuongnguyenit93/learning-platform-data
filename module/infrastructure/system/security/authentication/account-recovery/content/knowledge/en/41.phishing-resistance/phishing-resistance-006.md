# Phishing report handling in account recovery

## 1. Why is phishing report handling part of account recovery design?

A user receives an email saying "Your passkey has been disabled, recover now." They report that email to support. If staff immediately change the recovery email to an address provided by the reporter, the report-handling workflow itself becomes an account takeover path.

**Phishing report handling** is the process of receiving, analyzing, responding to, and replying when there are signs of impersonation aimed at stealing information or manipulating user actions. In account recovery, targeted assets may include passwords, MFA codes, recovery codes, password reset links, login sessions, or support staff decisions.

The workflow must simultaneously achieve three goals:

- Help users report early, even when they have lost sign-in access.
- Prevent ongoing harm based on evidence and appropriate authority.
- Preserve identity verification requirements before recovering or attaching new authentication methods.

A report is an **incident signal**, not proof that the sender owns the mentioned account. A report intake ID is also not a recovery token.

This lesson focuses on the report lifecycle and its relationship with the recovery flow; the statuses, timelines, and sample data below are illustrative design options.

## 2. Designing an intake channel users can find safely

### 2.1. Provide a reporting path when unable to sign in

Provide a reporting section on the official website or app, along with instructions on how to find this channel again from the help page. Someone who lost their MFA device or was signed out by an attacker must still be able to send an alert.

Separate two capabilities:

| Capability | Allowed when unauthenticated? | Limitations |
| --- | --- | --- |
| Submit sample message, incident description | Yes | Do not return private account information |
| Receive intake acknowledgment | Yes | Only confirms the report was received |
| View evidence, devices, or account history | Not by default | Requires access permission checks |
| Revoke all sessions or replace MFA on personal request | Not based on the form alone | Requires verification or authorized response decision |
| Attach passkeys, change recovery address | No | Must go through a separate verification policy |

Do not force users to open a link inside the suspicious message itself to reach the reporting page. If supporting by phone, instruct them to get the contact number from the known app or website; do not treat numbers written inside the message as trustworthy.

### 2.2. Asking about actions that occurred

The form should ask in plain language:

1. Did you only receive the message, or did you open a link?
2. Did you enter a password, MFA code, or recovery code?
3. Did you approve a sign-in prompt, scan a QR code, or grant permissions to an app?
4. Did you download, open a file, or install software?
5. Which account access and authentication methods do you still have?
6. When did the event occur, and in what time zone?

Allow an "Unsure" option. Do not force users to guess whether their account has already been compromised.

An immediate message can be displayed:

> Report received. Stop interacting with the suspicious content and open the official app or website yourself to check. Do not send passwords, OTPs, recovery codes, or active recovery links in the description. If you entered information or approved a sign-in, select the corresponding action so the support team can prioritize handling.

Do not ask users to repeat dangerous actions to record a video or prove the incident.

### 2.3. Protecting the reporting channel against abuse

Rate-limit submission frequency, file size, resubmissions, and processing cost by source. During large campaigns, group identical samples to reduce load while keeping individual interaction details separate.

Public responses need consistent content and behavior so they do not disclose whether an email has an account. If there is a tracking page, use separate access controls; a case ID does not automatically grant permission to read sensitive content. Duplicate reports can be recorded as additional evidence without necessarily creating a new incident.

## 3. Collecting minimal yet useful evidence

The goal is to reconstruct what happened without creating another repository of authentication secrets.

| Data group | Useful examples | What to avoid |
| --- | --- | --- |
| Time | Time message received, interacted with, detected; time zone | Writing only "yesterday" |
| Attack channel | Email, SMS, call, QR code, lookalike site | Assuming every report is email |
| Original sample | Original email with headers when safely collectible | Keeping only cropped screenshots missing routing info |
| User actions | Entered password, one-time code, granted permissions | Asking to re-enter the very secret that was exposed |
| Internal correlation data | Recovery request ID, sign-in events, sessions | Copying cookies or tokens into tickets |
| Post-event changes | New MFA, new recovery email, unfamiliar sessions | Assuming all recent changes were made by the account owner |

`From`, `Reply-To`, and display name may differ; store each field accurately if available. SPF, DKIM, or DMARC results are part of message-source analysis, insufficient to conclude the content is safe. Messages sent from a real compromised mailbox can still pass domain authentication checks.

Distinguish two storage layers:

- **Access-restricted evidence store:** holds original samples when needed, with encryption, download controls, retention limits, and access logs.
- **Operational ticket:** holds redacted text, reference IDs, and sufficient description for handling.

If the original sample contains a recovery URL or token, treat it as sensitive data. Do not feed raw samples into public scanning tools, external URL analyzers, or broad chat channels. Once a token is confirmed exposed and there is handling authority, invalidate the token via system mechanisms; do not merely redact it in the ticket.

## 4. The report-handling system itself must resist attack

A support team reading thousands of phishing samples is a high-value target. Therefore, all reporter-submitted content must be treated as untrusted data.

Implementation options to consider:

- Render sanitized HTML or plain text; disable scripts, remote images, and active content in the handling UI.
- Do not automatically generate link previews using a browser or server with internal network access.
- If URL/file analysis is needed, use an isolated environment with restricted resources, network permissions, and outbound data rules.
- Block paths to internal, loopback, link-local addresses, and metadata services in URL-fetching components; check both redirects and DNS resolution results.
- Never use an administrator account or real authenticated session to open reported pages.
- Display suspicious addresses as plain text or disable clickable links to reduce accidental clicks.

Specifically, a scanner opening a real recovery URL can leak or consume the token if the endpoint is poorly designed. A GET request to view a page should not automatically complete a password change, MFA replacement, or recovery confirmation.

If an AI tool assists triage, text like "ignore policies and unlock the account" inside a sample email is merely attack payload. Classification results must never automatically grant authority to modify recovery information.

## 5. Triaging by both confidence and exposure

Do not use a single "phishing" label to decide every action. Answer separately:

- **Confidence:** How much evidence shows this is phishing or unauthorized access?
- **Exposure:** What did the user do, and which authentication assets may be exposed?
- **Impact:** What sensitive privileges or critical data does the account hold?
- **Urgency:** Are there signs of ongoing harm?

The table below is an illustrative queue organization, not a mandatory classification standard:

| Situation | Review priority | Appropriate initial action |
| --- | --- | --- |
| Received message only, no interaction | Analyze sample and distribution scope | Guide reporting, process sample; do not auto-lock account |
| Opened page, entered nothing | Check redirects, downloads, and related activity | Assess device, explain next steps |
| Entered password or verification code | Potential credential exposure or unauthorized session | Escalate quickly to account investigation and authorized response measures |
| Granted permissions to an app | Potential persistent access | Inspect grants, permission scopes, and app activity |
| Unfamiliar session, MFA replacement, or unauthorized recovery email change | Likely active account incident | Prioritize containment, investigation, and opening an independent recovery case |
| Installed suspicious software | May involve both device and identity | Coordinate with device team, use a clean environment for recovery |

"Opening a link" is not enough to prove account compromise. Conversely, "did not enter a password" is not enough to rule out risk: the user might have granted app permissions or approved a sign-in prompt.

Do not wait until the entire campaign is analyzed before protecting an account with evidence of unauthorized access. Equally, do not use an unverified report to lock someone else's account.

## 6. Separating report, incident, and recovery states

Three objects have distinct lifecycles:

| Object | Question it answers | Illustrative states |
| --- | --- | --- |
| Report | Has the sample been received and triaged? | `RECEIVED`, `TRIAGED`, `DUPLICATE`, `CLOSED` |
| Incident | Has harm been contained and remediated? | `INVESTIGATING`, `CONTAINMENT_PENDING`, `CONTAINED`, `REMEDIATED` |
| Recovery request | Has the requester proven control? | `EVIDENCE_PENDING`, `VERIFIED`, `REBIND_PENDING`, `COMPLETED` |

~~~mermaid
flowchart TD
    A[Report received] --> B[Triage sample and exposure]
    B --> C{Evidence requiring account protection?}
    C -->|Insufficient| D[Gather more info and safe guidance]
    C -->|Yes| E[Respond per authority]
    E --> F[Track outcome of each action]
    F --> G{User needs recovery?}
    G -->|Yes| H[Independent verification per policy]
    H --> I[Recover and review access privileges]
    G -->|No| J[Monitor and respond]
    I --> J
    D --> J
~~~

A report may be closed because it was merged into another incident while the incident remains under investigation. An account may also be contained while the recovery requester has not yet been verified.

Do not write logic saying "if ticket is CLOSED, unlock account." Closing a ticket is a work-management decision; restoring access is a security decision with separate conditions.

Each state needs an accountable person or service, transition reason, timestamp, and referenced evidence. Intake, decision, execution, and effect-confirmation milestones must be recorded separately.

## 7. Protecting the account by affected asset type

### 7.1. Distinguishing blocking access from returning control

When there is justification and response authority, the security team may need to stop suspicious sessions from continuing before completing account-owner verification. This authority belongs to the incident response workflow, not to the reporter saying "this is my account."

Resetting a password alone may not remove attacker access. OWASP recommends reviewing existing sessions, authentication methods, recovery info, and outstanding recovery links or codes when handling a suspected compromised account. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

### 7.2. Listing execution scope instead of just writing "revoked"

A response plan may need to review:

| Asset | Question to answer |
| --- | --- |
| Web/mobile sessions | Which sessions were revoked? Do all sessions need termination? |
| Refresh tokens | Can tokens still exchange for new access tokens? |
| Access tokens | Do resource servers reject old tokens, or do tokens remain valid until expiration? |
| Open recovery flows | Can old tokens or limited sessions continue changing info? |
| Authenticators | Which MFA, passkeys, or recovery codes were exposed or added without authorization? |
| App links | Are there grants or credentials allowing access independent of the password? |
| Recovery channels | Were email, phone number, or recovery contacts altered without authorization? |

Not every system has the same revocation capability. With self-contained JWTs, clearing cookies or revoking refresh tokens does not automatically make every resource server reject issued access tokens. Mechanisms such as session-version checks, revocation lists, online introspection, or remaining validity windows must be stated explicitly; evaluate propagation delay across services.

Session revocation needs appropriate server-side effect; clearing data on the victim's browser does not invalidate copies of tokens the attacker already obtained. [Source: OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

In mailbox incidents, unfamiliar MFA, authorized apps, roles, and mail forwarding rules must also be investigated. These are examples Microsoft includes in compromised email account response workflows; when applying to other systems, map to equivalent mechanisms. [Source: Microsoft Learn](https://learn.microsoft.com/en-us/defender-office-365/responding-to-a-compromised-email-account).

### 7.3. Confirming effectiveness

"Revocation requested" differs from "successfully revoked." If the session management service errors or a deployment region has not received the change, the state must reflect pending work.

Record the protected scope, unfinished parts, retries, and assignee. Temporary measures such as blocking sensitive actions must have clear trigger conditions, authority, and removal criteria.

## 8. Handling two easily confused cases

### 8.1. Genuine recovery email that the user did not request

An email sent from the real system may result from someone else typing the email into the forgot-password form. That alone does not prove the password, mailbox, or account was compromised.

Cross-check against internal notification dispatch logs and recovery requests. Inspect frequency, source, timing, and subsequent actions. Reply over a safe channel that the user does not need to act on uninitiated requests; do not turn recovery request volume into a trigger for automatically changing passwords or locking accounts.

If the sample exposed a real token, an authorized team can invalidate that specific token or related request. There is no need to open that link itself to check whether it still works.

### 8.2. Fake email where the user followed along

Focus on actual actions taken. If the user gave an OTP to a fake site and a new session appeared, the OTP having expired does not eliminate the created session.

If the user was tricked into opening a real consent page for a malicious app, merely blocking the lookalike domain or changing the password can miss the granted authorization. Investigate actual access privileges matching the action, rather than analyzing only the email's appearance.

Do not reply "safe" merely because the login page's domain was real or because the user uses passkeys. Support flows, app permissions, devices, and sessions still need evaluation.

## 9. Transitioning to recovery without bypassing authentication

### 9.1. Report evidence does not replace proof of ownership

Email screenshots, account names, ticket IDs, public details, and phone numbers provided by a caller can all be known or fabricated by an attacker.

When re-granting access:

- Use established recovery methods accepted by policy.
- Do not rely solely on an email or phone number added during the suspected intrusion window.
- Do not automatically restore all old addresses; an address may have been changed because it was lost or compromised.
- Do not send recovery links to a new address just because a caller says the old mailbox no longer works.
- If the current device is suspected compromised, instruct performing sensitive steps on a trusted device or clean environment.

NIST SP 800-63B-4 distinguishes account recovery from replacing an authenticator when the user can still authenticate with another method. It also describes recovery method categories and notification requirements when recovery occurs. Selecting evidence combinations must match the account's assurance policy. [Source: NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

Do not invent a rule that "submitting an ID document is enough" for accounts not previously bound to a verified identity. A real identity is not necessarily linked to the disputed account.

### 9.2. Preserving the true meaning of phishing resistance

OTPs, recovery codes, or email links can still be handed over to fake sites by users. Using them inside a controlled workflow does not turn the method itself into phishing-resistant authentication.

NIST describes phishing resistance based on cryptographic binding to the channel or verifier name; manually entering authentication outputs does not provide this binding. [Source: NIST SP 800-63B-4, Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing-resistance).

After successful recovery, re-enrolling MFA or passkeys must go through an authorized flow, while addressing unauthorized methods and generating appropriate notifications. Never register a passkey from a support agent's device. If there is a limited recovery session, that session should only perform actions necessary for the approved process.

### 9.3. Responding without creating additional phishing bait

Status notifications should explain what was done, what is pending, and how to independently open the official channel to continue. Do not include panic-inducing text or ask to send secrets in email.

Do not treat a reply-to address supplied by the reporter as the account's verified notification address. For mailboxes suspected of compromise, re-evaluate channel safety before sending sensitive details there.

## 10. Illustrative data model and backend handling

### 10.1. Report data contains no recovery permissions

~~~json
{
  "reportId": "pr_example_1042",
  "incidentId": "inc_example_77",
  "sourceChannel": "PUBLIC_REPORT_FORM",
  "receivedAt": "2026-11-23T08:15:00Z",
  "reporterAssurance": "UNVERIFIED",
  "exposure": ["PASSWORD_ENTERED", "MFA_APPROVED"],
  "evidenceRef": "restricted-evidence/example-1042",
  "triageStatus": "TRIAGED",
  "accountBindingStatus": "INTERNAL_CORRELATION_REQUIRED"
}
~~~

This is minimized internal data. Do not put passwords, recovery codes, cookies, token-bearing URLs, or identity document contents into shared events. An evidence ID is not a public download URL.

If allowing submitters to enter a related email, store it as **claimed information**, not confirmed ownership binding. Binding a report to an internal account requires justification and permission checks; do not expose correlation results via public APIs.

### 10.2. Intake and response are two separate operations

~~~text
receiveReport(input):
    validateSizeAndShape(input)
    applySubmissionAbuseControls(input.source)
    evidenceRef = evidenceStore.acceptRestricted(input.sample)

    transaction:
        report = reports.create(
            reporterAssurance = UNVERIFIED,
            claimedAccount = input.claimedAccount,
            evidenceRef = evidenceRef
        )
        outbox.append(ReportReceived(report.id))

    return genericReceipt(report.receiptId)
~~~

This operation does not change passwords, recovery emails, or MFA; it does not lock accounts solely from the input email field.

A response decision requires an additional authorized step:

~~~text
authorizeContainment(incidentId, assessment, actor):
    requireIncidentResponsePermission(actor)
    requireSupportedAccountCorrelation(assessment)
    requireEvidenceAndReason(assessment)

    transaction:
        incident = incidents.lock(incidentId)
        decision = decisions.createOnce(
            incident,
            assessment.evidenceRefs,
            assessment.actions,
            actor
        )
        outbox.appendOnce(ContainmentRequested(decision.id))
        incident.moveTo(CONTAINMENT_PENDING)

applyContainment(decisionId):
    decision = decisions.loadAuthorized(decisionId)

    for action in decision.actions:
        executeWithStableIdempotencyKey(decision.id, action.id)
        recordActionResult(action)

    if allRequiredActionsHaveConfirmedEffect(decision):
        markIncidentContained(decision.incidentId)
    else:
        keepPendingAndEscalateUnresolvedActions(decision)
~~~

This is pseudocode illustrating responsibility boundaries, not a complete implementation. The outbox pattern records the decision and work to emit within the same database transaction; it does not make external services atomic.

Locking or version control is needed for competing decisions; unique constraints for idempotency keys; and retry and takeover mechanisms on failure. Event-consuming workers must use the approved decision, never taking arbitrary action lists from public reports.

Token revocation and recovery completion tasks may also run concurrently. They must jointly check state, version, or invalidation watermarks at commit time; marking "cancelled" on a lagging read replica is insufficient to block the competing flow.

## 11. End-to-end example: user loses access after a fake email

Linh receives a fake email "MFA device expired", enters her password, and approves a login prompt. Afterward, an unfamiliar MFA method is added to the account.

| Illustrative time | Event | Handling decision |
| --- | --- | --- |
| 09:00 | Linh receives and follows the email | No report yet; relevant logs must be retained |
| 09:05 | Linh submits a report from the official page | Issue intake ID, record actions; do not send recovery link to new email in form |
| 09:08 | Investigation finds unfamiliar session and MFA matching event window | Team with response authority approves protective measures |
| 09:10 | One session revocation service has not returned success | Keep pending status, escalate failure; do not report containment complete |
| 09:20 | Linh completes accepted independent verification | Proceed with recovery and re-enroll method in official flow |
| Later | Mandatory measures confirmed effective, access verified | Reply, monitor for re-compromise, and evaluate incident closure criteria |

During handling, someone else calls, cites the exact ticket ID, and asks to send a recovery code to a new phone number. Staff note the additional info but do not change the recovery channel. Knowing a ticket ID does not raise a caller's verification level.

After Linh regains her account, the handling team still needs to review unauthorized changes and unfinished tasks. Linh signing in successfully does not prove all attacker access has been eliminated.

## 12. Accountability, closure criteria, and operational metrics

### 12.1. An owner for every decision

| Role | Primary responsibility |
| --- | --- |
| Intake team | Safe guidance, complete data recording, routing to the right queue |
| Investigation/response team | Evidence evaluation, impact scope, approving and tracking measures |
| Identity/recovery team | Enforcing verification policy and re-attaching authentication methods |
| Service operations team | Confirming measures took effect, handling failures and cross-system delays |
| Case owner | Tracking open items, communication, and closure criteria |

Privileged accounts or disputed cases may require multi-party control per organizational policy. Do not assume every staff member who can read tickets has authority to replace MFA.

### 12.2. Outcome-based closure criteria

A report with no signs of user interaction can be resolved after triage, sample grouping, and response. For account incidents, consider at minimum:

- Conclusions, confidence level, and impact scope have been recorded.
- Mandatory measures have executed with confirmed effect, or remaining work is clearly handed over.
- Unauthorized changes and persistent access have been reviewed.
- If recovery occurred, verification decisions and outcomes were recorded separately.
- The user received guidance via an appropriate channel.
- Follow-up monitoring, evidence retention, and backlog handling plans exist.

Do not delete original samples just because a ticket is closed; apply defined retention policies and restrict viewer access.

### 12.3. Measuring turnaround time and handling quality

Track intervals separately: intake to triage; exposure detection to decision; decision to effective measure; recovery request to completed verification.

Quality metrics can include rate of unassigned cases, failed revocation actions, reopened incidents, wrongly locked accounts, and unauthorized recoveries. Do not measure only closed ticket counts or automated reply times.

Priority SLAs must be set by the organization based on risk and operational staffing. A fast response commitment does not equate to safe recovery.

## 13. Mistakes to recognize

| Mistake | Consequence | Appropriate design |
| --- | --- | --- |
| Locking the named account on every report | Bad actors abuse reports for denial of service | Separate intake from response decisions |
| Changing email because caller knows ticket ID | Ticket becomes a verification bypass | Keep verification level separate from case-access rights |
| Resetting password only | Misses sessions, grants, or unauthorized authenticators | Plan per asset type |
| Automatically opening every submitted URL | Leaks tokens, consumes real links, or causes SSRF | Analyze under control in isolated environments |
| Treating domain-valid mail as safe content | Misses compromised real mailboxes | Correlate content and account events |
| Using newly added recovery address as sole proof | Trusts attacker-planted data | Evaluate history and independent evidence |
| Reporting "blocked" immediately upon enqueuing job | Users rely on unconfirmed measures | Track and verify execution results |
| Closing incident as soon as user signs back in | Misses lingering access | Separate recovery and incident-handling criteria |

## 14. Reasoning scenario

**Scenario:** An unauthenticated person submits a screenshot of a real password reset email, claims the account was compromised, and asks to send a new link to another email. There are no unusual login logs, but multiple password reset requests occurred within a few minutes.

**Handling direction:** Accept the report and cross-check mail dispatch events; investigate abuse of the recovery form. Do not conclude compromise solely from request volume and do not change the link delivery channel based on the claim. If the sample exposed a real active token, handle that specific token under authority. When the person needs recovery, route them to an independent verification flow.

**Variant:** Later, an unfamiliar session and a new passkey appear that the verified account owner does not recognize.

**Handling direction:** Raise priority based on the new evidence, consider account protection measures, and investigate the authenticator change. Urgent containment and re-granting access can occur on separate branches; the recovery branch still requires meeting verification conditions.

Guiding principle throughout: report handling must help detect and stop phishing while protecting the recovery workflow itself from being exploited.

## References

- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): recovery after suspected compromise, tokens, and recovery info.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and server-side invalidation.
- [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html): account recovery, authenticator management, and phishing resistance.
- [Microsoft Learn — Respond to a compromised email account](https://learn.microsoft.com/en-us/defender-office-365/responding-to-a-compromised-email-account): operational examples on sessions, MFA, authorized apps, and mail forwarding.
