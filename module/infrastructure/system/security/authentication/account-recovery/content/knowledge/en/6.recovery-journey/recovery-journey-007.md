# Account Recovery Journey Failure Screen

## 1. What Must the Failure Screen Guarantee?

**The recovery journey failure screen is the surface that explains why the user cannot yet proceed or has not received the desired outcome, while providing next steps aligned with actual state and the viewer's permissions.**

In the Recovery Journey chapter of the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this situation arises when users recover after losing a password, MFA, passkey, or authenticator. The screen does not only serve UX. Its copy and action buttons can leak account existence, create token-sending loops, or lead users into unintended new security changes.

A good screen should help users understand:

1. What does the system know for certain right now?
2. Can they continue, do they need to wait, check results, or take a different handling path?
3. What effects does the next action have, and which conditions are still required?

Not every displayed error means recovery failed. The browser may have lost the response after the new password was already saved. Session revocation may still be pending even though the new MFA factor was set up. An expired link also does not prove an account does not exist.

**The screen must reflect outcomes the system has grounds to confirm, while not disclosing information the current viewer lacks permission to know.**

## 2. Separating Three State Layers Before Writing Messages

A network error, a rejection decision, and an expired permission are three distinct events. Design should separate at least three layers:

| Layer | Question to answer | Example |
| --- | --- | --- |
| Communication and UI | Did the browser receive an appropriate response? | Lost connectivity, page load error, timed-out response |
| Recovery request | Which step is the case at, and is continuation permitted? | Verifying, insufficient evidence, continuation rights expired |
| Security effects | Which changes took effect, and which obligations remain? | Password changed, MFA unchanged, session revocation pending |

Using only a single `error=true` variable easily makes the system show "No changes made" even when the backend already changed the password and the client lost the response.

Similarly, HTTP status codes do not describe every business outcome. A technical error response can occur after partial changes; an accepted response also does not prove the request satisfies recovery conditions.

Example:

```text
Browser:
  Final response not yet received.

Backend:
  New password saved.
  Reset grant consumed.
  Session handling obligation pending.

Conclusion:
  Cannot instruct resubmitting the entire operation as though nothing happened.
```

The screen is a presentation of state, not the source deciding state. Error parameters in URLs, cached data, or client-side flags must not transition a case to failed, completed, or retryable.

## 3. Classifying Scenarios and Choosing Handling Directions

| Scenario group | What does the system know? | Primary handling direction |
| --- | --- | --- |
| Input data needs correction | A value failed to meet conditions for the current step | Allow fixing at that exact field if still permitted |
| Link unusable | Authority from the link does not allow continuing in current context | Provide restart path or supported help |
| Action rate-limited | Policy is throttling actions or resends | Instruct to wait or route to appropriate handling |
| Transient error, definitely not applied | Execution step reliably created no security side effects | Allow retry if permissions and conditions remain valid |
| Outcome undetermined | Unknown whether prior operation applied or not | Reconcile or query outcome before creating new effects |
| Partially applied | Known change occurred, mandatory obligations remain | Show processing status and track remaining tasks |
| Not approved | Current decision does not yet permit the change | State policy-supported handling paths |
| Backend already completed | Valid outcome exists despite earlier UI error | Bring authorized viewer to recorded outcome |

These groups are a conceptual model. A product may name them differently, while preserving the distinction between "not yet executed," "outcome unknown," and "partially executed."

A case awaiting review is also not necessarily a failure. If waiting is the expected state, the UI should say so accurately instead of telling the user to submit a new case.

### 3.1. When Only Field-Level Errors Are Needed

For example, the new password field fails policy requirements or a required value was left blank. The UI should clearly show how to fix it within publishable bounds, preserve valid context, and avoid restarting the whole journey.

For unaccepted verification codes, messages must match the granted context. Do not reveal which digit of the code was wrong or secret data the submitter is not yet allowed to know.

The UI can check formatting to help the user, while the server must still enforce security conditions, attempt limits, and grant validity. Editing JavaScript must not bypass those limits.

### 3.2. When a Dedicated Screen Is Needed

A link no longer permitting continuation, an unclear outcome, or a pending protective step usually requires a dedicated screen because the next action differs from fixing an input field.

A dedicated screen should avoid sending the user back to a form whose submit button stays active even though permissions have expired. At the same time, do not discard all context when the system can still offer a safe outcome-check step.

## 4. Messages Must Match Viewer Permissions

### 4.1. Before Trusted Context Exists

Outsiders can open public pages, enter someone else's email, or tamper with error parameters in the URL. Messages must not disclose data such as:

- Whether the account exists.
- Which MFA or passkey types the account has.
- Recovery addresses, including hints not cleared for public disclosure.
- Whether the account is under investigation or has active sessions.
- Risk-scoring rules, detailed rejection reasons, or account-specific limits.

For example, instead of showing "This email is not registered" or "This account has no MFA to reset," a public form can say: "Unable to continue the request this way. Please use the supported recovery instructions."

The level of detail must stay consistent across copy, status codes, API payloads, and observable behavior. A generic sentence on screen cannot hide an `account_exists=false` field still returned by the API.

### 4.2. Within a Recovery Step With Appropriate Viewing Rights

Once the server establishes a scoped context, more specific details can be provided for that step. For instance, someone authorized to reset a password can be guided to fix a new password that fails policy.

Viewing details and performing changes still need separation. A context permitted to view an old outcome does not automatically permit setting a password a second time.

Detail levels must also not be inferred solely from knowing a case ID. An intake ID locates an event; it is not automatically evidence permitting reading the whole case.

### 4.3. For Support Agents

Agents may need to see internal reason codes and processing statuses to assist users. These permissions must be scoped by role and account boundary.

Codes such as "evidence insufficient," "dependency pending revocation confirmation," or "awaiting reconciliation" can be useful in internal tools. They should not be copied verbatim onto public screens automatically.

Agents also do not need to know passwords, tokens, OTPs, or MFA secrets to explain errors. A support reference code on screen must not become an excuse to ask users to send those secrets.

## 5. Structure of a Useful Error Screen

A screen should have clear sections with an amount of information suited to the context:

| Component | Purpose | Example |
| --- | --- | --- |
| Title | Name current status accurately | "Unable to confirm outcome yet" |
| Brief explanation | State what is known and limits of the conclusion | "Connection was interrupted while the request was processing." |
| Primary action | Lead to the safe next step | "Check status" if lookup permission exists |
| Secondary action | Offer valid support or return paths | "Open recovery help" |
| Timing details | Explain when continuation is possible if known for sure | Server-permitted retry timestamp |
| Reference code | Help support locate the exact event | A secret-free code granting no access on its own |

Prioritize a single primary action. Placing "Resend," "Start over," "Confirm again," and "Sign in now" side-by-side makes it hard for users to tell which choice might trigger a change.

### 5.1. Sample Messages by State

| Confirmed condition | Usable content | Action to consider |
| --- | --- | --- |
| Link no longer permits continuation | "This link cannot be used to continue recovery." | Start a new request if permitted or open help |
| Input in a valid step needs correction | "Please check the highlighted details and submit again." | Fix data in current step |
| System did not receive execution and retry is possible | "Unable to complete this step. You can try again." | Retry after verifying current rights |
| Prior operation outcome unclear | "Outcome not yet confirmed. Check status before submitting again." | Controlled outcome check |
| New factor set up, mandatory work remains | "New method configured. Remaining security steps are completing." | Monitor status |
| Recovery criteria unmet | "Request does not currently meet recovery requirements." | View supported options |
| Resend rate-limited | "Unable to submit another request right now. Follow instructions to continue." | Wait or use valid support path |

These messages are design examples, not universal templates for every viewing permission. Only display that a factor changed when the viewer is permitted to know that account's outcome.

Never assert "no changes occurred" if the system has not confirmed it. Nor display "notification sent" when the task was only placed in a queue.

### 5.2. Avoid Turning Copy Into False Promises

A screen should not promise "wait a few minutes and everything will finish" when the backend holds no corresponding guarantee. If a retry timestamp is known, use current data from the server; if unknown, clearly state checking or support paths.

Do not use "your account is safe" simply because one error resolved. Password reset, MFA replacement, session revocation, and incident handling can be separate obligations.

If a recovery session expired, do not assume every app session was also signed out. If the user clicks cancel, do not assume already-applied changes were reverted.

## 6. Safety Rules for the "Try Again" Button

### 6.1. Retrying a Read Step Differs From Re-Executing a Change

Reloading status details and resubmitting a new password request do not carry the same effect. A retry button must clearly identify which one it performs.

A read-only operation still requires authorization and rate limits, yet it must not issue more tokens, open new cases, or alter factors. Those effects require distinct actions with corresponding conditions.

Never automatically retry a security-changing operation simply because a networking library caught an error. A response error does not prove the earlier submission went unapplied.

### 6.2. Safe Deduplication Is Not Extra Authority

For the same approved operation, the system can recognize a resubmission and return the recorded outcome instead of creating additional effects. This mechanism is commonly called safe replay handling or idempotency.

Operation identifiers must bind to the appropriate payload, account, and scope. Reusing the same identifier to submit a different password or switch target accounts must never be processed as a valid request.

Idempotency identifiers are also not authentication evidence by themselves. If a change grant was consumed, querying or re-fetching an outcome needs its own designed authorized context. Never reopen a one-time token just to make a "Try again" button work.

### 6.3. Conditions Must Be Checked at Action Time

A visible button does not prove permissions remain valid. When the user clicks, the server must verify state, scope, deadlines, and relevant conditions.

If two tabs are open, an older tab may still show a valid form while the other tab already completed. Submissions from the older tab must be handled consistently without making extra changes or overwriting an approved outcome.

If the user no longer holds permission to view outcomes, the UI should route to an appropriate authentication or recovery step. Do not expose account details on a public lookup path simply because an error happened beforehand.

## 7. Undetermined Outcomes and Failures After Partial Change

### 7.1. Lost Response Does Not Mean Unexecuted

Suppose the user submits a new password. The backend saves it successfully and consumes the reset grant, but the connection breaks before the response reaches the browser.

If the UI says "Password change failed, enter a different password and try again," the user may generate requests conflicting with existing state. If the system reopens a used token, fixing the UX bug weakens single-use properties.

Appropriate handling keeps an operation identifier and a controlled outcome-checking mechanism. When holding sufficient rights, the UI can query the system for that execution's outcome. If lookup rights are gone, guide continuation through a valid context.

While reconciliation is unfinished, copy should say "outcome not yet confirmed" instead of asserting success or failure. This prevents users from making another change just to test whether the previous one happened.

### 7.2. Core Change Effective Yet Protective Obligations Remain

For instance, a new MFA factor was confirmed while blocking sessions linked to a lost device is not yet guaranteed. If policy requires that step prior to completion, the case has not yet met completion conditions.

A screen for an authorized viewer can state the new factor is configured and protective steps are completing. Never say "no changes made" or "all devices signed out" when untrue.

Remaining work must be durably recorded and pursued. A browser button should not be the only mechanism re-triggering revocation tasks. A user closing the page must not cause the system to forget incurred security obligations.

If escalation to support becomes necessary, agents need visibility into what already happened so they do not restart the entire process and accidentally grant extra rights.

### 7.3. Cancel, Go Back, and Undo Are Three Different Things

Clicking "Back to sign in" might only change UI location. Clicking "Cancel request" might request terminating unused grants if still permitted. Neither operation automatically proves old passwords, old sessions, or old factors were restored.

Do not retain old passwords just to put them back when a flow errors. For potentially exposed factors or channels, restoring prior configuration can also reopen unauthorized access paths.

If a compensation or remediation workflow exists, it must be a distinct action with its own policy and audit trail. The UI needs to state true impacts rather than using "cancel" to mask a new security change.

## 8. Handling Links, Rate Limits, and Alternative Paths

### 8.1. Expired, Used, or Invalid Links

Someone opening a link may not have permission to know detailed reasons. A generic message like "This link cannot be used to continue" fits many pre-verification situations.

If context permits stating the link expired, the UI can state so clearly and offer a path to request new instructions. Still, creating a new request requires anti-abuse policy; do not auto-send emails every time an error screen loads.

Used links must not reopen modification rights. If the system supports viewing outcomes, check viewing rights separately rather than treating an old token as an indefinite license.

Account for previewers and mail scanners as well. Visiting a URL to render a page must not auto-complete security changes or consume one-time modification grants. If a page load itself strips the user's rights, the error screen may be hiding an upstream design flaw.

### 8.2. Attempt or Resend Rate Limits

The screen may ask the user to wait, with timing grounded in disclosable data and server state. Client-side timers are display-only; adjusting the clock or editing page code must not bypass limits.

Do not publicly expose an account's private attempt budget on a surface anyone can view. When providing a retry time, define which context it belongs to without leaking out-of-scope data.

"Resend code" buttons need appropriate independent limits. Do not auto-issue new codes in a loop whenever a user hits an error; doing so can trigger mass sends and confuse users across multiple codes.

Public recovery requests should also not strip an account of all valid factors merely because many failed attempts occurred. Throttling abuse and locking the account owner's access are separate decisions.

### 8.3. Alternative Paths Must Not Weaken Verification Requirements

"Try another method" and "Contact support" buttons must reflect paths genuinely accepted by policy. Do not automatically drop MFA because a user entered wrong values many times.

For passkeys, a cancelled prompt or temporarily unavailable device can lead to retrying or using another valid factor. Do not treat an enrollment failure as though a key unaccepted by the server was successfully attached.

If all factors are lost and no suitable evidence remains, the system may need a supplementary verification branch or disallow recovery for now. A friendly screen does not mean promising support will always unlock the account.

## 9. Contract Between Backend and UI

### 9.1. Return a Scoped Presentation State

The backend can map internal state into a UI-oriented model based on the viewer's current permissions. There is no need to send raw case structures, risk scores, and technical exceptions down to the browser.

The example below applies to a context already holding permission to check the exact operation's outcome:

```json
{
  "view": "RESULT_UNCONFIRMED",
  "message_key": "recovery.result_unconfirmed",
  "available_actions": [
    "CHECK_STATUS",
    "OPEN_RECOVERY_HELP"
  ],
  "retry_at": null,
  "support_reference": "RCV-7K2M"
}
```

Fields illustrate the contract only. `support_reference` helps support locate events and does not grant case-viewing permissions on its own. Outcome-checking rights must come from a separate mechanism with appropriate scope and lifetime.

The action list is a display hint, not an authorization certificate. Upon receiving an action, the server must still re-verify conditions. Never let clients add `RESET_MFA` to the list and execute that operation.

### 9.2. Identify Authoritative Data Sources

A mapping pipeline can follow this sequence:

1. Check access context and determine what the viewer may know.
2. Read trusted state of the case and relevant operation.
3. Determine whether there is a final outcome, partial outcome, or need for reconciliation.
4. Pick messages and actions within permitted scope.
5. Re-check permissions at the time the user executes the next action.

Never take a `message` string or status code from the URL and treat it as business truth. If navigation parameters are supported, map only allowlisted values and re-read state as needed.

Error messages must not reflect user-supplied input as unsanitized HTML. Never put stack traces, queries, internal service names, or tokens on screen to "help support."

Pages and responses containing sensitive data need appropriate caching policies. Switching accounts or pressing back must not leak a previous person's outcome screen from mis-scoped cache reuse.

### 9.3. Handling Unrecognized Errors

The UI may encounter a new code or unreadable response. A safe fallback message and appropriate help path are needed; never guess that every unfamiliar code means expired rights or definitively unexecuted changes.

For a mutation waiting on results, unrecognized errors can still fall into the undetermined-outcome group. The UI should not automatically switch to a new submission just because it did not understand a response code.

Status checks can be rate-limited and intervals adjusted using system signals. Avoid unbounded polling loops or letting multiple tabs generate heavy load when a dependency is degraded.

## 10. Accessibility and Handling On-Screen Data

Someone who just lost an authenticator may be using an unfamiliar device, poor connectivity, or assistive technology. Screens must remain understandable under these conditions:

- Titles and copy must describe the issue in text; do not rely solely on red color or icons.
- Field errors need association with the exact input field, discoverable and fixable via keyboard.
- When moving to a dedicated error page, focus placement should help users recognize new content.
- Dynamic status updates need appropriate announcements for assistive tools without re-reading the whole page on every poll.
- Rate-limited buttons need a reason and path forward, not just dimmed styling.
- Terminology and action names need consistency across the rest of the journey.

Retaining non-sensitive input can cut re-typing effort. However, never keep new passwords, OTPs, or tokens in URLs, analytics events, or persistent storage just to restore a failed form.

When context becomes invalid, handle secret inputs appropriately rather than leaving forms active indefinitely. If asking the user to re-enter a value, explain briefly within safe bounds.

Copy-support-code features should copy only necessary data. Never bundle entire recovery URLs or token contents into a "diagnostic bundle" that users might send over unsafe channels.

## 11. Example: Lost Response After Setting a New Password

Lan forgot her password yet still retains an MFA factor. Policy for this scenario allows password reset once evidence is sufficient and requires handling a set of old sessions before case completion.

Lan submits the new password. The backend saves the change, consumes the reset grant, and records session-handling work. Immediately afterward, the response to the browser drops.

| Milestone | Grounded state | Appropriate presentation |
| --- | --- | --- |
| T1 | Operation submitted, client lacks final outcome | Show processing; disallow free duplicate submissions |
| T2 | Backend saved password, client lost connection | Outcome not yet confirmed at client; offer authorized check step |
| T3 | Valid lookup confirms password updated, session handling pending | State change took effect and protective work continues |
| T4 | Mandatory conditions met | Display completion within accurate scope |
| T5 | Lan initiates new sign-in | Active MFA requirements remain enforced |

If at T2 the screen claims "password unchanged," Lan receives false information. If a "Try again" button reopens the reset grant, the system breaks single-use enforcement. If at T3 it says "all devices signed out," the system overstates real guarantees.

An illustrative reconciliation flow:

```mermaid
sequenceDiagram
    participant UI as UI
    participant API as Recovery Service
    participant DB as Durable State
    participant Worker as Protection Worker

    UI->>API: Submit change with scoped grant and operation ID
    API->>DB: Save change, consume grant, record remaining work consistently
    DB-->>API: Recorded
    API--xUI: Response lost
    UI->>API: Query outcome using authorized context
    API->>DB: Read exact operation outcome
    DB-->>API: Changed, protective obligations remain
    API-->>UI: Display achieved parts and pending state
    Worker->>DB: Record obligation outcome once conditions confirmed met
    UI->>API: Check status with bounded access
    API->>DB: Read updated state
    DB-->>API: Completion criteria met
    API-->>UI: Completion result within approved scope
```

The outcome-checking context needs dedicated design so it does not depend on reopening a consumed change grant. A support code displayed on screen does not replace that context.

Completing password reset does not mean Lan is signed in, nor does it allow dropping MFA that Lan still holds. If Lan also lost MFA, an appropriate recovery scope is needed rather than editing error copy to mask unperformed work.

## 12. Logging, Support, and Evaluating Screen Behavior

### 12.1. Recording Reasons Without Logging Secrets

An error-screen event can include step type, controlled internal reason code, operation status, reference code, message version, and selected action.

Never log passwords, verification codes, full tokens, or full URLs containing tokens. Technical data like exceptions and request bodies also need sanitization so secrets are not accidentally pushed into observability systems.

Separating public and internal details may be necessary:

```text
User-facing content:
  Unable to confirm outcome yet.
  Support code: RCV-7K2M.

Role-scoped operational details:
  Operation reference.
  Parts of change effective.
  Pending obligations.
  Reconciliation status.
  Sanitized technical cause.
```

Support agents must verify the caller's authority before disclosing details or making changes. Simply reading out the support code is insufficient to issue a new token.

### 12.2. Measuring the Right Units and Outcomes

Error-screen display counts do not equal failed account recoveries. One user may reload multiple times, while the backend might have completed during the same interval.

Metrics that help detect issues include:

| Metric | Interpretation to preserve |
| --- | --- |
| Views by error group | Separate views, operations, and cases |
| Retry button clicks | Do not treat every click as a valid new change |
| Time spent in undetermined state | Measure from needing reconciliation to obtaining reliable outcome |
| Cases awaiting protective obligations | Separate from cases with unapplied changes |
| Support escalation rate | Examine context and error type; do not assume fraud by default |
| Cases where backend completed while UI showed error | Identify mismatches between business state and presentation |

Understandable messages can reduce duplicate submissions and support tickets. However, lowering error-screen counts by dropping verification or reporting early success defeats the security goal.

### 12.3. Scenarios for Screen Specification

| Scenario | Behavior requiring explicit specification |
| --- | --- |
| Outsider enters non-existent identifier | Return no details disclosing account or factor existence |
| Used link reopened | Grant no additional change permissions |
| Client loses response after password saved | Do not assert unchanged; provide appropriate reconciliation path |
| MFA setup done while session revocation pending | Do not report completed if revocation is a mandatory prerequisite |
| User cancels passkey operation | Do not treat factor as lost or deleted automatically |
| Backend has not accepted passkey registration result | Do not show enrolled successfully solely because device reported creation |
| Two tabs both submit a single-use grant | Do not create two independent effects beyond permitted scope |
| Tampering with error code or account in URL | Never alter authority or expose another case |
| Response code unrecognized by UI | Safe fallback message; do not auto-resubmit change |
| Attempt limit reached | Never let client-side counters replace server controls |
| User presses back or closes page | Do not promise undo; remaining security work continues tracking |
| Escalated to support after repeated errors | Do not auto-weaken verification or reopen consumed tokens |

When writing specifications, describe actual state, viewer permissions, permitted messages, and each button's effects. This makes the failure screen a controlled step in the recovery journey, helping users proceed properly even when communications, evidence, or technical dependencies fail.