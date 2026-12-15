# Account Recovery Journey Completion Screen

## 1. Role of the Completion Screen

**The recovery journey completion screen confirms the outcome recorded by the backend, explains related changes, and clearly indicates the next step the user is permitted to take.** It is a security-meaningful endpoint, not merely a page with a checkmark icon.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, users may have just reclaimed an account after losing a password, MFA, passkey, or authenticator. They need to know:

- Which recovery operation actually completed.
- Which factors were configured, replaced, or revoked.
- Whether they are already signed in or need to sign in again.
- How old sessions and recovery grants were handled.
- What mandatory steps or tasks are still pending.
- What to do if they did not perform the change.

If the page reports success too early, users might close the browser while the new factor has not been saved or the account remains unusable. If the page inadvertently grants broad usage rights, a token intended solely for recovery can become a bypass around sign-in.

For example, An lost the phone holding her MFA app. An verified evidence per policy and finished enrolling a new factor. The final page must accurately confirm the MFA reset, state the status of the old factor, and guide sign-in under current conditions. It should not merely say "Everything is safe" or claim all devices were signed out without a mechanism guaranteeing it.

## 2. Distinguishing Completion From Similar Milestones

### 2.1. Every Message Must Bind to a Specific Outcome

| Backend milestone reached | Appropriate message | What must not be inferred |
| --- | --- | --- |
| Request received | "Recovery request received" | Does not yet prove the requester has rights to reclaim the account |
| Instructions sent | "If the information matches, instructions will be sent" | User not yet verified; must not confirm account existence |
| One piece of evidence accepted | "This step verified" in permitted context | Does not necessarily permit changing factors or opening a session |
| Awaiting review or waiting period | "Request is being processed" | Must not yet be treated as completed recovery |
| Narrow setup permission granted | "You can set up a new factor" | Does not yet prove the new factor was enrolled successfully |
| Final change recorded and completion criteria met | "Reset completed for…" | Does not automatically prove a normal usage session exists |
| Only partial change completed | State completed parts and pending parts separately | Must not be collapsed into "Account fully recovered" |

Internal state names can vary across products. What matters is defining their meaning before writing copy on the page.

### 2.2. Do Not Use URLs or UI State as Proof of Success

The following signals are insufficient to report completion:

- Navigated to `/recovery/success`.
- Parameter `success=true` present in URL.
- A promise in the browser resolved.
- Setup screen sent a request without receiving an authoritative outcome.
- Recovery token is still unexpired.
- User clicked "I'm done."

The page needs to obtain outcomes from backend state that the viewer is authorized to know. If the outcome cannot be determined due to a network error, the right response is checking or unable to confirm yet—never flipping to success or asserting the operation failed.

## 3. Defining Completion Criteria Before Designing the Page

### 3.1. Contract Between Backend and UI

Product and engineering teams need to agree on completion criteria per purpose. For replacing MFA, for example:

1. Request remains valid per account state and current policy.
2. Mandatory evidence was accepted and remained valid at decision time.
3. New factor was verified via enrollment flow and saved successfully.
4. Old factor was handled strictly within requested scope.
5. Setup grant was consumed and cannot be reused to make additional independent changes.
6. Decisions handling sessions and related recovery grants were executed per defined guarantees.
7. Final outcome is saved so it can be queried back if a network response is lost.

Obligations like notifications or revocations in external systems must be classified. If an obligation is a mandatory precondition before granting further access, do not display a state claiming all conditions are met until it finishes. If it is a task that can finish asynchronously, the page must accurately express the completed scope and remaining status.

Not every operational task needs to block the final screen. However, an explicit decision is needed rather than letting the UI guess from an HTTP success status code.

### 3.2. Consistent Outcome Recording

Saving the new factor, consuming the setup grant, and marking the request completed need an appropriate consistency mechanism. Saving `COMPLETED` first and only then trying to save the new factor can cause the page to report success for a non-existent change.

For out-of-transaction tasks, pending events can be saved together with the business result and dispatched via retry-capable mechanisms. Still, "session revocation event recorded" differs from "all access points have rejected old sessions." Page copy must match real guarantees.

### 3.3. Illustrative State Flow

```mermaid
stateDiagram-v2
    [*] --> EvidenceAccepted
    EvidenceAccepted --> SetupPending: Grant narrow setup
    SetupPending --> Finalizing: Submit final change
    Finalizing --> Completed: Recorded and completion criteria met
    Finalizing --> ActionRequired: Additional step needed
    Finalizing --> Processing: Final outcome not yet determined
    Processing --> Completed: Confirmed completed
    Processing --> ActionRequired: Confirmed criteria unmet
    EvidenceAccepted --> Cancelled: Cancelled or revoked
    SetupPending --> Expired: Expired before completion
```

The diagram represents an illustrative model. A frontend request timeout does not automatically move backend state from `Finalizing` to failure. The UI may show "Checking outcome" while the backend has already completed.

## 4. Information Structure on the Screen

### 4.1. Order Users Need to Read

A screen should generally present in order:

1. **Primary outcome:** which operation finished or is waiting.
2. **Scope of change:** affected factors and critical consequences.
3. **Access status:** whether an appropriate session exists or sign-in is required.
4. **What to do next:** one clear primary action.
5. **Safe handling options:** notifications, security checks, or help if something looks abnormal.

Do not place internal error codes, policy revisions, or trace details in the main section. If a support reference code is needed, it must contain no secrets and must not grant access to the case on its own.

### 4.2. Clearly State What Changed

Example:

> Password reset. You can sign in with your new password. Existing MFA factors are still required at sign-in.

This sentence helps distinguish resetting a password from removing MFA. If MFA factors also changed, state that separately according to the actual outcome.

For passkeys, do not assume deleting a passkey registration on the service wiped key copies from every physical device or sync vault. One can say "Your old passkey is no longer accepted on this service" if the backend actually revoked that registration.

Similarly, revoking a trusted device does not mean data on the device was erased. Different scopes require different wording.

### 4.3. Primary Actions by Access Status

| Current state | Primary action usable | Condition |
| --- | --- | --- |
| Completed without normal session | "Sign in" | Redirect to sign-in flow per current policy |
| Appropriately scoped session issued separately | "Continue" | Backend confirmed access rights; do not rely on completion page |
| Only holds recovery result viewing permission | "Sign in" or "Close page" | Do not use result-viewing permission to open sensitive account pages |
| Processing | "Check status" or wait instructions | Do not re-run final change when merely reading status |
| Additional action needed | "Continue verification" | Exact request, exact step, and still-valid permission |

Links such as "View devices" or "Check account activity" must verify proper authorization at the destination. Placing them on the final page does not make the viewer signed in.

### 4.4. Avoid Absolute Statements

Misleading sentences include:

- "Your account is completely safe."
- "All devices signed out" when revocation was only requested.
- "Full account reclaimed" when only the password changed.
- "No one else can access" when the system has not verified all access paths.
- "You are signed in" merely because recovery verification completed.

State confirmed events and next actions. Accurate messaging helps users make better decisions than broad promises the system cannot enforce.

## 5. Adapting to the Lost Factor Type

| Situation | Content to state on completion | What to avoid |
| --- | --- | --- |
| Lost password | New password effective, how to sign in, and remaining MFA requirements | Printing back password or implicitly dropping MFA |
| Lost MFA | New factor enrolled, which factor was replaced | Displaying MFA seed or QR on the final page as public data |
| Lost passkey or passkey device | Which new registration is active, which old ones were revoked | Claiming keys were erased from all physical devices |
| Lost trusted device | Revocation status of device rights and sessions per actual scope | Confusing revoking rights with remote data wipe |
| Recovery channel updated within permitted scope | New verified channel and which channels remain usable | Showing full contact details to someone with only limited result-viewing rights |

Every recovery type does not need identical copy. A shared layout template can be used, provided the summary comes from real permitted and executed operations.

If the product issues new backup codes, a purpose-built secure saving step is needed. Do not automatically redisplay codes on every page reload or keep codes in browsing history. Confirming the user was instructed to save codes can be a mandatory pre-completion step depending on policy; never fabricate that they saved them if they were only displayed.

## 6. Page Viewing Permissions and Information Protection

### 6.1. Knowing the Path Does Not Mean Permission to View Outcomes

Status endpoints can leak whether an account exists, is undergoing recovery, changed MFA, or has a specific contact channel. Therefore, do not allow querying by arbitrary email or `request_id` to retrieve full results.

Viewing permission can rely on an appropriate session, bound recovery context, or a narrow-scoped result-viewing capability. If a secret handle acts as an access capability, treat it as sensitive information; handle unpredictability does not substitute for limiting scope and lifetime.

An outcome receipt should not simultaneously grant permission to change passwords, add passkeys, or read account data. Result confirmation rights and action rights must be separated on the backend.

### 6.2. Minimal Display Based on Need-to-Know Rights

Someone with a normal session can view more details than someone holding only permission to read a single request's outcome. Even partially masked information can help identify an account or contact channel.

A page that no longer holds sufficient viewing rights can show a neutral message and sign-in guidance. Do not embed detailed status into HTML and merely hide it with CSS.

### 6.3. Do Not Carry Secrets Onto the Final Screen

Never put into the page, query string, logs, or analytics tools:

- New passwords.
- OTPs, backup codes, or MFA seeds.
- Factor reset tokens or still-usable setup grants.
- Unnecessary raw identity data.
- Full contents of evidence submitted by the user.

If the initial flow received a token via link, exchange and handle the token securely, reducing chances of secrets remaining in URLs, navigation history, or referrers sent to third parties. Merely stripping the string from the address bar via JavaScript does not replace invalidating the token on the backend.

Sensitive pages need appropriate caching policies, such as disallowing storing sensitive responses in normal caches, and control over third-party content. Cache policies do not prevent users from taking screenshots or local device captures; do not promise that level of protection.

## 7. Reloads, Back Button, and Network Errors

### 7.1. Separate Mutation From Receipt Reading

A commonly useful pattern is:

```text
Submit completion operation with authorization checks
    -> backend records result and consumes grant exactly once
    -> return receipt identifier or viewing context
    -> navigate to authorized receipt-reading page
```

Subsequent page loads only read the outcome. They do not reset the password again, create extra passkeys, or automatically issue another set of backup codes.

A `GET` request to the final page should not perform factor changes or consume verification evidence. Browsers, link previewers, or scanners can fetch a URL before the user actively opens it.

Conversely, the final mutation operation needs authorization checks, state checks, and anti-CSRF measures suited to the active authentication mechanism. Having the "Complete" button inside a trusted UI does not protect the endpoint on its own.

### 7.2. Complete Exactly Once, Yet Allow Safe Re-Reading

Repeated requests can occur when users double-click, browsers retry, or connectivity drops. Ensure the same completion intent does not create multiple independent changes.

An idempotency key can help identify intent, but it must bind to the account, request, and operation content. Never reuse a key for a different payload and mistakenly return an old result. The key also does not replace authorization checks.

If the backend already completed and the user retries the same valid operation, the recorded result can be returned or redirected to the receipt per policy. There is no need to reopen a single-use grant just to redisplay the screen.

After completion, the outcome record and result-viewing rights may have a different lifecycle from the setup token. A used setup token must remain invalid, even while the receipt remains viewable within permitted scope.

### 7.3. When the Final Response Is Lost

For example, the backend saved the new MFA factor, but the response disconnected. If the UI says "Setup failed, try again," the user might delete the newly created config or generate unintended extra changes.

Handling should be:

1. Show that the outcome has not yet been confirmed.
2. Use an authorized context to query authoritative status.
3. If already completed, display the recorded receipt.
4. If not yet completed and still permitted to continue, guide to the proper step.
5. If still undetermined, keep waiting status or provide a help path; do not guess the outcome.

Polling, if used, needs reasonable intervals, timeouts, and stopping when the page no longer needs monitoring. Do not repeatedly replay the completion mutation to "check if it went through."

### 7.4. Returning to Setup Page Must Not Revive Old Grants

Users might press the back button and see an old form still in browser memory. The backend must still reject consumed or revoked grants.

The UI should re-synchronize state when reopened, lock invalid actions, and redirect to the outcome or active step. Merely disabling buttons via JavaScript is insufficient if the endpoint still accepts stale requests.

## 8. Partial State and Asynchronous Tasks

### 8.1. Determine Which Parts Are Mandatory Conditions

Classify tasks according to each flow's contract:

| Task | Decision question | Impact on screen |
| --- | --- | --- |
| Save new factor | Is this the core committed change? | Until saved successfully, do not report factor is active |
| Revoke old factor | Is it mandatory before considering replacement complete? | If mandatory and pending, do not report full replacement |
| Revoke sessions | Which scope, enforcement points, and latency are acceptable? | State true outcome; do not conflate dispatch with completed revocation |
| Send notification | Blocking condition or post-follow-up task? | If non-blocking, do not turn send error into restart-from-scratch prompt |
| Save mandatory audit trail | Saved atomically with outcome or separate mechanism? | Do not display commitment without reliable status |
| Sync an external system | Does it affect subsequent access rights? | Open dependent actions only once relevant conditions pass |

There is no universal answer stating every notification error must lock the account, or every external error can be ignored. Assign obligations to the right risk level and enforce consistently.

### 8.2. Report Pending State With Specific Scope

For instance, if policy allows password reset completion before all external sessions confirm revocation, one can present:

> New password saved. Requests to sign out old sessions are being processed. You can check status again here.

This sentence fits only if the product genuinely permits that outcome and provides an authoritative check path. Do not use it to mask a failure where policy requires blocking subsequent rights.

If session revocation is a mandatory prerequisite to proceed, the page needs to state protective steps are completing and withhold features governed by that condition.

### 8.3. Do Not Force Users to Restart to Fix Post-Processing Errors

If the core change committed yet notification failed, asking to rerun the entire recovery can cause:

- Invalidating the newly configured factor.
- Issuing extra codes or tokens.
- Resetting anti-abuse budgets.
- Generating multiple hard-to-distinguish events.
- Leaving users unsure which credentials are currently active.

Post-processing tasks need controlled backend retries, limits, and monitoring. The page should only allow actions matching real state, avoiding a single generic "Retry" button covering both account changes and notification sends.

## 9. Sessions, Navigation, and Next Steps

### 9.1. Recovery Completion Does Not Automatically Create a Normal Session

One flow may choose to send the user back to sign in. Another may issue a session once current authentication and authorization criteria are met. Both must be explicitly designed.

Do not use recovery tokens or recovery-only cookies as a full-account usage session. If a new session is issued, make separate decisions regarding:

- Authentication level achieved and missing requirements.
- Granted permissions.
- Session lifecycle and session ID rotation per design.
- Account status at issuance time.
- Scope of prior session revocations.
- Temporary post-recovery restrictions, if any.

A restricted session permitting only setup completion should not be labeled "Fully signed in" by the UI.

### 9.2. Guide Users to Security Checks Based on Current Rights

After appropriate sign-in, users can be guided to review recent activity, devices, authenticators, and recovery channels. These steps help spot abnormal changes but do not replace mandatory pre-completion controls.

If a mandatory step remains, such as confirming the new factor works or saving backup information per policy, place it within the flow and corresponding state. Never hide a mandatory step in a minor link on a "Completed" page.

### 9.3. Navigation Must Have Controlled Destinations

A "Continue" button can turn into a phishing redirect if taking its target directly from an unvalidated `returnUrl`.

Use internal destinations or an allowlisted set bound to the actual journey. For mobile apps or multi-device flows, control app-switching mechanisms and avoid putting broad-privilege tokens into forwarding links.

Do not redirect away too fast before the user can read important changes. If auto-navigation is designed in, provide user control and avoid losing actionable information.

## 10. Copy Templates and an End-to-End Scenario

### 10.1. Password Reset, Not Yet Signed In

Suppose the backend confirms the new password was saved, the reset grant was consumed, and sessions covered by the notice below were actually blocked:

```text
Password reset

You can sign in with your new password.
Existing MFA is still required when signing in.

Old sessions for this application have been revoked.

[Sign in]

After signing in, review recent activity
and your recovery methods.
```

The phrase "for this application" bounds the scope. Only include the revocation sentence when enforcement has met that exact condition. Do not infer session status at an external identity provider from resetting the app's password.

### 10.2. MFA Replaced, Receipt-Viewing Permission Only

Suppose An enrolled and verified a new factor, the backend revoked the replaced factor, and no normal usage session has been issued yet:

```text
MFA reset completed

Your new MFA factor has been enrolled.
The replaced factor is no longer accepted on this service.

You are not signed in to your account.
Please sign in using your currently required factors.

[Sign in]

If you did not make this change,
open the guide for handling suspected unauthorized account access.
```

If the design retains certain other factors, state that within authorized context. Do not assume resetting one factor means deleting all other factors.

### 10.3. Outcome Unconfirmed Due to Connection Error

```text
Checking outcome

Connection was interrupted after you submitted the completion step.
We have not confirmed the final status yet.

[Check status]

You do not need to resubmit the change while the system is checking.
```

This button only reads status. If the backend confirms completion, the page transitions to the receipt. If it confirms the change did not execute, the UI then guides the appropriate next step.

### 10.4. An's Progression

| Step | What happens | Required behavior |
| --- | --- | --- |
| 1 | An loses phone holding MFA | Select matching recovery flow; do not treat as forgot-password |
| 2 | An completes evidence per policy | Receives narrow setup grant; not yet considered MFA replaced |
| 3 | An enrolls new factor | Backend verifies and records factor per workflow |
| 4 | An submits completion, connection drops | Do not automatically report failure or allow infinite re-creation |
| 5 | Browser queries outcome using authorized context | Receives backend-saved receipt |
| 6 | Page confirms changed scope | Clearly states new factor, revoked factor, and sign-in status |
| 7 | An reloads page | Reads same outcome again; creates no extra factors |
| 8 | An signs in | Passes active authentication requirements and restrictions |

If two tabs complete simultaneously, only one valid change is accepted per coordination rules. The other tab must receive an appropriate outcome without minting new grants simply because its UI had not updated yet.

## 11. Accessibility, Language, and Help

### 11.1. Do Not Rely Solely on Color or Icons

Green color and checkmarks can assist, but they do not replace written confirmation sentences. Clearly differentiate succeeded, processing, action required, and unable to continue.

Page titles, reading order, button labels, and dynamic announcements need to work well with keyboards and assistive technologies. When navigating to a new screen, ensure users can perceive the title and main content. For background status updates, avoid repeatedly stealing focus or re-reading the entire page.

Waiting states need proper notices; avoid using the exact same success icon while tucking a "processing" line into a hard-to-notice spot.

### 11.2. Present Times From Authoritative Data

If waiting periods or result-viewing deadlines remain, pull timestamps from the backend. Client countdown clocks are display-only and do not decide continuation rights.

Specify time zones clearly when showing a concrete timestamp. Do not merely say "tomorrow" when users in different time zones could misinterpret it. If waiting time has not elapsed, that is a workflow status screen, not full completion.

### 11.3. Safe Guidance When Unwanted Changes Occur

Help links need to be easy to spot and go to a trusted destination. Someone viewing the page or receiving a notification should not be instructed to send passwords, OTPs, or backup codes to support agents.

Completion notices should go to appropriate channels per policy, especially considering cases where a new channel was added during the recovery flow itself. Do not consider sending to a newly added unverified channel sufficient to alert the old account owner.

Do not promise a "Wasn't me" button can instantly undo every change if the system cannot deliver that. If that action opens a protection or investigation flow, state it clearly and control permissions for subsequent actions. A GET link in an email must not automatically alter factors or permanently lock accounts solely because a scanner opened it.

### 11.4. Device Switching Must Not Drop Bindings

Users may open emails on another phone or want to continue on a computer. A dedicated device hand-off path is needed if the product supports it.

Do not waive bindings simply because a user explains "I switched devices." If they lack permission to read outcomes on the new device, require sign-in or an evidence-backed hand-off step. Never disclose full results solely from a public support reference code.

## 12. Journey Monitoring and Properties to Preserve

### 12.1. Distinguish Business Completion From Screen Views

There are at least two distinct events:

- The backend recorded completion of a recovery change.
- Someone viewed the outcome screen.

The first event can happen even if the browser closes before loading the page. The second event can occur multiple times from reloads. Therefore, do not use `success_page` views as the count of successfully recovered accounts or trigger extra security actions from page views.

One can additionally track time from completion to sign-in, rate of unconfirmed outcomes, number of pending post-processing tasks, and users needing help. Metrics should distinguish recovery type, access status, and error reasons within allowable data collection limits.

Do not put secrets or unnecessary identifying data into analytics events. Internal correlation IDs aid investigation without copying full recovery payloads.

### 12.2. Behavioral Properties to Verify During Testing

| Scenario | Guarantee to preserve |
| --- | --- |
| Directly opening a URL containing "success" | Do not report completion based solely on URL |
| Verified yet new factor not saved | Do not show recovery as completed |
| Backend saved yet response lost | Authoritative outcome can be read; no prompt to recreate change |
| Reloading or pressing back button | Do not revive consumed grants or create extra factors |
| Two completion requests concurrently | Do not produce multiple independent changes violating policy |
| Holder of receipt-viewing rights only | Cannot use receipt to access account data or operations |
| Unauthorized viewer guesses request ID | Cannot read outcomes or account details |
| A revocation task still pending | Copy reflects true scope; subsequent rights obey mandatory conditions |
| Password changed while MFA unchanged | Copy and sign-in flow still reflect MFA requirement |
| Receiving navigation destination from client | Never redirect outside permitted destinations |
| Previewer opens link | Perform no account changes via GET alone |
| Inspecting HTML, URLs, logs, and analytics events | No recovery secrets or raw evidence obtained |
| Using assistive tools or keyboard | Outcome and next actions recognizable without relying on color |
| Switching devices or losing result-viewing rights | Appropriate guidance; never auto-open broader permissions |

The completion screen must accurately answer: what changed, what rights the user currently holds, and what the next step is. Concise copy on the page is trustworthy only when backed by backend state, proper viewing permissions, and deduplication controls across the entire recovery journey.