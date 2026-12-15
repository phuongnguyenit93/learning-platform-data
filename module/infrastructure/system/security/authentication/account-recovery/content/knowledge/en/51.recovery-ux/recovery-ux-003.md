# Recovery progress indicator — Displaying account recovery progress

## 1. Progress must help users decide the next step

A recovery progress indicator is a component that tells users where they are in the account recovery flow, what has been completed, and what needs to happen next.

People who have lost a password, MFA, passkey, or authentication device often do not know whether their request has been received. If they only see a spinner, they may submit multiple requests, mistakenly use an old code, close the page when interaction is still needed, or assume the account is already safe prematurely.

A useful progress indicator needs to answer:

1. Has the request been accepted by the system?
2. Is the system processing or waiting on the user?
3. Which steps have completed within the scope permitted to be disclosed?
4. What does the user need to do, and can they leave the page?
5. If the wait takes a long time, what options do they have?

The value of this component lies in the trustworthiness of the information and actionability. A smooth progress bar that does not reflect the real state can cause users to make wrong decisions.

**Example:** After the user submits a recovery code, the server has only placed the request in a queue. The UI should display “Information received, pending processing” if that is the actual state. It must not yet be marked “Verification successful”.

## 2. Distinguishing progress, time, and access authorization

These three concepts are related but do not replace one another:

| Concept | Meaning | Example |
| --- | --- | --- |
| Processing progress | Which parts of the work have completed | Documents accepted, awaiting review |
| Time | Deadline or waiting period of a step | Can request a resend after the specified time |
| Access authorization | Which actions the user is permitted to perform | Allowed to set a new password but does not yet have a full sign-in session |

Reaching the final step in the UI does not grant permission to execute the final action. The server must still verify the conditions of each request.

Similarly, a countdown timer reaching zero only indicates that a point in time has arrived according to the UI's calculation. It does not prove verification is complete or that the recovery request has been approved.

When defining a “Completed” label, clearly state what was completed:

- Completed uploading documents.
- Completed verifying one piece of evidence.
- Completed changing the password or attaching a new authentication method.
- Completed the entire recovery flow according to the service's conditions.

Do not use the same green checkmark with the same “Success” message for all of the cases above.

## 3. Choosing the format based on the type of work

Not every step can be represented by a percentage.

| Format | Suitable when | Limitation to explain |
| --- | --- | --- |
| Step list | Users need to understand the major stages | Number of steps does not indicate how long each step takes |
| Value-based progress bar | Total work and completed amount are measurable | Must state clearly what the bar is measuring |
| Indeterminate processing indicator | Work is in progress without known total or duration | Must include a status description and guidance when waiting long |
| Timestamp or wait timer | There is a real timestamp determined by the server | Must distinguish expiration, resend availability, and protective wait period |
| Event timeline | Recovery spans a long period or has multiple additions | Only disclose information matching the recipient's view permissions |

A flow can combine formats: a step list for the overall journey, a percentage bar for file upload, and a waiting notice for manual processing.

If a file upload reaches 100%, the label should say “Upload data sent; waiting for server confirmation” when the server has not yet confirmed intake. Only then can it transition to “Documents accepted”.

Do not turn the number of completed steps into “how secure the account is”. Step three out of four does not mean the account is 75% secure.

## 4. Deriving business state from the server

The UI should not infer progress from button clicks, number of screens visited, or elapsed time.

An illustrative state model:

| Internal state | Meaning | Content that can be presented in an authorized context |
| --- | --- | --- |
| ACCEPTED | Request has been accepted | “Request received.” |
| AWAITING_USER | User needs to provide the next step | “Enter the code to continue.” |
| VERIFYING | Submitted evidence is being processed | “Checking the information you submitted.” |
| WAITING_REVIEW | Waiting for manual processing | “Your request is awaiting review.” |
| WAITING_PERIOD | In a policy-mandated waiting period | “You can continue starting at the displayed time.” |
| READY_FOR_CHANGE | Conditions met to perform a specific change | “You can set up a new method.” |
| APPLYING_CHANGE | Applying the change | “Saving security changes.” |
| COMPLETED | Defined completion conditions reached | “Access method restored. Please sign in again.” |
| EXPIRED | Transaction or continuation authorization expired | “This request has expired.” |
| CANCELLED | Server confirmed request was cancelled | “Request cancelled.” |
| UNABLE_TO_COMPLETE | Flow cannot proceed based on processing result | “Unable to complete using this method.” |

This is an illustrative schema, not a mandatory set of states for every service. An unauthenticated screen may only be allowed to see a general public status rather than all the states in the table.

The flow can have branches and supplemental loops:

~~~mermaid
flowchart TD
    A[Accepted] --> B[User action required]
    B --> C[Verifying]
    C --> D[Waiting for review or delay period]
    C --> E[Authorized to make change]
    D --> B
    D --> E
    E --> F[Applying change]
    F --> G[Completed within defined scope]
    B --> H[Expired or cancelled]
    D --> H
~~~

Returning to an additional step does not necessarily mean losing all progress. The content can say “Additional information is needed to continue verification”, while preserving what was already completed if the server still recognizes it.

Do not disclose sensitive internal states such as risk scores, fraud detection conditions, or check details that users do not need to know in order to act.

## 5. Step lists should reflect branching journeys

An illustrative step list for recovery after losing MFA:

1. Choose recovery method.
2. Verify ownership.
3. Set up new authentication method.
4. Finish and sign in again.

During stage two, code entry, review waiting, or adding information may arise. There is no need to turn every internal sub-task into a new top-level step on the page.

If the number of steps is not fixed, a phrase like “Verifying ownership” may fit better than “Step 2/3”. If the total step count changes, explain the reason based on the user's needs rather than making the progress bar jump backward confusingly.

A step is marked completed when the server confirms the completion condition of that step. For example:

- Sending a code check request does not mean the code is valid yet.
- Receiving permission to set a password does not mean the password has been saved yet.
- Creating a session revocation job does not mean every session has been revoked yet.
- Successfully handing off an email to a provider does not prove the account owner has read it.

Future steps should have clear labels without creating the impression that they can be skipped. If going back is allowed, the server must decide whether already-verified data remains valid or must be re-verified.

A “Back” button also needs to be distinguished from “Cancel request”. Returning to the previous screen does not automatically undo a security change that has already taken effect.

## 6. Wait times need specific meaning

A recovery screen may contain several types of time values:

| Type of time | Purpose | When the milestone is reached |
| --- | --- | --- |
| Code or link expiration | Limit how long a piece of evidence can be used | Must respond according to server check results |
| Resend availability time | Limit abuse of code-sending actions | Server decides whether resending is allowed |
| Protective waiting period | Delay a sensitive change per policy | Continuation conditions still need to be checked |
| Processing estimate | Help users set expectations | Does not automatically transition the request to success |
| Last updated timestamp | Show freshness of displayed information | Does not prove staff is actively viewing the case right now |

Timestamps for calculation should be provided by the server. The UI can use `serverTime` and a monotonic clock to display the wait within the session, then re-synchronize on reload or reconnect. Changing the OS clock or reopening the page must not extend the real deadline.

A helpful statement when waiting for manual review:

> Your request is awaiting review. You do not need to send anything else right now. You may close this page and check back using the instructions provided.

Only use this statement if the user actually has a way to return and closing the page does not lose the sole continuation method.

If there is a reliable estimate, write “Estimated processing time…” and explain what to do if the estimate is exceeded. If there is no basis for an estimate, do not invent a number of minutes or a queue position.

Do not let a timer continually reset to the same number on every refresh. Users need to see the same deadline for the same transaction.

## 7. Separating connection status from recovery status

A network error does not by itself prove the recovery request failed. An operation may have been executed by the server even though the browser never received the response.

Two layers should be distinguished:

- **Latest business state:** what the server has confirmed about the transaction.
- **Observation state:** whether the UI can currently fetch a fresh update.

Example:

> Last update: verifying. Currently unable to connect for a new status. We have not determined the next outcome yet.

This statement is more accurate than “Recovery failed, please submit again” when only a timeout error occurred.

For polling or event update streams, define:

- Update frequency appropriate to the state and expected wait time.
- Backoff and limits when connections fail or are rate-limited.
- How to fetch a fresh snapshot when reopening the page.
- How to stop observing when the transaction ends or view permissions expire.
- How to distinguish an old transaction from a new recovery attempt.

Reading status must be a read-only observation operation. It must not consume a one-time code, automatically resend an OTP, extend the transaction, or automatically complete a change.

When a tab is hidden or a device goes offline, the polling rate can decrease. This does not “pause” progress on the server unless the business logic actually defines it that way.

## 8. Synchronizing when responses arrive late or across multiple tabs

Two responses can arrive in a different order than the server generated them. If the UI applies every response as soon as it arrives, the user might see “Completed” and then revert to “Processing”.

A display snapshot can carry a monotonically increasing version number per transaction:

~~~json
{
  "viewVersion": 15,
  "displayStage": "WAITING_REVIEW",
  "messageKey": "recovery.review.waiting",
  "statusAsOf": "2026-11-23T09:00:00Z",
  "serverTime": "2026-11-23T09:00:02Z",
  "nextPollAfterSeconds": 30,
  "estimatedCompletionAt": null,
  "canLeavePage": true,
  "allowedActions": ["VIEW_HELP"]
}
~~~

Field names and values only illustrate the data contract, not configuration written into the module.

The UI needs to bind responses to the exact transaction being displayed and ignore older versions of that transaction. Do not compare versions from two different recovery attempts as if they belonged to the same sequence.

A handling case:

1. Tab A receives snapshot version 15 and displays waiting for review.
2. Tab B performs an additional step; the server advances to version 16.
3. Tab A fetches the latest state and updates to version 16.
4. A late-arriving version 15 response must not overwrite version 16.

Preventing duplicate button clicks in the browser reduces confusion but is not enough to prevent executing a business action twice. Mutating operations still need proper idempotency mechanisms and server-side state checks.

`allowedActions` helps the UI know which choices should be presented. Modifying this array in the browser does not create extra permissions; the server must independently validate each incoming action.

`canLeavePage` is also an experience commitment. Only return `true` when there is a continuation mechanism truly suitable for the transaction. Do not use this value if leaving the page loses a secret that the system cannot safely re-issue.

## 9. Disclosing progress without exposing the account

A recovery tracking page can become an account enumeration tool if it returns detailed information based solely on an email or a guessable case ID.

Two observation levels must be separated:

| Context | Information that can be provided by design |
| --- | --- |
| User just submitted an identifier on a public page | Generic response that does not confirm account existence |
| User authorized to track a specific recovery transaction | Status of the transaction within granted permissions |
| User verified enough to qualify for a sensitive step | Instructions and next actions corresponding to that authorization |

A public response can be:

> If the information matches a recoverable account, we will send instructions via the registered channel.

Do not switch to “Verifying this account's MFA” simply because a few seconds have passed. Information about verification methods can also reveal that the account exists.

OWASP recommends consistent responses for forgot-password requests and avoiding timing differences that reveal account existence. That principle should be considered for public progress responses as well, not just the initial submit button. See [Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

Tracking permissions should be bound to a single transaction with appropriate limits. They do not implicitly allow setting a password, removing MFA, or creating a full session. A reference ID used when contacting support should also not by itself carry permission to view sensitive information.

Do not place tracking secrets, OTPs, or recovery tokens in logs, analytics systems, or URLs sent to third parties. If the continuation mechanism uses a privileged link, control leakage and expiration of that link itself; do not assume having a URL is secure enough.

Progress content should only mention details that help the user act. “One more verification step is needed” is usually more appropriate than disclosing fraud score thresholds or device rules being applied.

## 10. Supporting screen reader users

Progress information needs to be perceivable through text and UI semantics, rather than only through color or motion.

According to W3C's explanation of WCAG 2.2 SC 4.1.3, status messages within the scope of the criterion need a programmatic way to be determined so assistive technologies can present them without moving focus to them. See [Understanding Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html).

An example step list:

~~~html
<section aria-labelledby="recovery-heading">
  <h2 id="recovery-heading">Account recovery progress</h2>

  <ol aria-label="Recovery stages">
    <li>Choose method — completed</li>
    <li aria-current="step">Verify ownership — in progress</li>
    <li>Set up new method — not started</li>
    <li>Finish and sign in again — not started</li>
  </ol>

  <p id="recovery-status" role="status" aria-atomic="true">
    Checking the information you submitted. You do not need to enter more yet.
  </p>
</section>
~~~

The status region should be created in the DOM before any changes need to be announced. When the state transitions from waiting to needing a code, update with a meaningful message rather than merely changing a number.

Do not re-announce the exact same sentence on every polling cycle. A timer updating every second should also not cause screen readers to read repeatedly. Important transitions such as resend becoming available or a code expiring can be announced, while keeping visual time for those who need to see it.

For a measurable progress bar, a separate example for file upload:

~~~html
<p id="upload-label">Document upload progress</p>

<div role="progressbar"
     aria-labelledby="upload-label"
     aria-valuemin="0"
     aria-valuemax="100"
     aria-valuenow="42">
  42%
</div>

<p>This is file transfer progress, not the verification result.</p>
~~~

WAI-ARIA defines `progressbar` and related value attributes. When progress is indeterminate, do not set `aria-valuenow` to a fake percentage. A progress bar needs an accessible name and information accurate to what it is measuring. See [WAI-ARIA: progressbar](https://www.w3.org/TR/wai-aria-1.2/#progressbar).

Progress indicator components do not automatically form a continuous live announcement region. When changes need to be announced, use an appropriate mechanism and avoid reading too much repetitive information.

If a new step produces a form, manage headings and focus so the user can find the next task. Do not automatically pull focus back to the indicator every time the server returns a new snapshot.

In addition, text status labels, logical reading order, sufficient contrast, and reduced-motion support are needed. A green icon or an animated bar is not enough to describe success, error, or waiting.

## 11. Writing messages paired with concrete actions

Each state should come with an explanation and suitable options. Only offer operations the service actually supports.

| State | Illustrative message | Appropriate action |
| --- | --- | --- |
| Waiting for user to enter code | “Enter the code to continue verification.” | Enter code; view how to use another method if permitted |
| Server is processing | “Checking the information you submitted.” | Wait; view help |
| Waiting for review | “Your request is awaiting review. You do not need to send anything else.” | View return instructions if available |
| Update connection lost | “Unable to fetch new status yet. Previous result is still shown below.” | Try reconnecting |
| Transaction expired | “This request has expired. Start over to receive new instructions.” | Start a new transaction per policy |
| Change is being saved | “Saving security change. Completion not yet confirmed.” | Wait for result or look up the same transaction again |
| Recovery scope completed | “Recovery complete. Please sign in again with the newly configured method.” | Go to normal sign-in flow |

If the user clicks “Cancel”, the UI can temporarily show “Requesting cancellation”. Only transition to “Cancelled” when the server confirms it. If the change already completed before the cancellation request, display the actual outcome and appropriate instructions instead of pretending it was reversed.

Avoid having a “Retry” button with an unclear meaning. “Reload status” differs from “Resend code” and “Start new request”. Each action can have different impacts, limits, and verification requirements.

## 12. End-to-end example: losing a phone containing MFA

Minh still remembers his password but cannot use the phone that holds his authenticator app. The service allows a recovery flow under defined conditions.

**Choose method:** Minh sees the main stages and permitted options. Selecting a method only moves the UI to the corresponding step; it is not marked as verification succeeded yet.

**Submit evidence:** Minh submits the required information. When the server confirms intake, the screen changes to “Checking information”. If documents are uploaded, the 100% upload bar is kept separate from the verification stage.

**Waiting for processing:** The request needs review. The screen shows what has been confirmed, the update timestamp, and how to return. If there is no reliable estimate, a frozen 90% bar is not shown.

**Network loss:** Minh sees a notice that the new status could not be fetched yet. The app does not automatically re-submit evidence and does not create a second recovery request just because polling failed.

**Authorized to change:** The server confirms Minh can set up new MFA. The UI transitions to the corresponding stage. That authorization has its own scope and expiration; it does not automatically become access to every function of the account.

**Applying change:** Minh completes setup. The server confirms the new method has been attached. If mandatory protection tasks are still unfinished, the screen describes the remaining state and actual access restrictions.

**Completion:** Once the completion conditions of the flow are met, the UI guides signing in again. Claims such as all sessions being revoked appear only when the service's mechanism actually confirms that.

If at this point an old tab receives a late “Awaiting review” response, the state version prevents it from overwriting the new result. When tracking permissions expire, the old tab stops updating and directs continuation appropriately.

## 13. Common design mistakes

| Mistake | Consequence | Better design approach |
| --- | --- | --- |
| Increasing percentage by timer without real data | Users trust fake progress | Use meaningful states or measurable percentages |
| Equating timeout with failed recovery | Users create duplicate requests or miss an existing outcome | Re-query the transaction and state current information limits |
| Showing “processing” when waiting on the user | Users wait pointlessly | State clearly whether to enter a code or perform a step |
| Refreshing the page loses all progress | Causes repeated actions and wrong codes | Restore snapshot according to valid continuation permissions |
| Countdown hitting zero unlocks skipping a step | UI becomes a control bypass | Server decides conditions for every action |
| Every polling cycle re-announces via screen reader | Causes constant interruption | Only announce meaningful changes |
| Public progress leaks MFA or account existence | Increases enumeration risk | Separate public responses from access-controlled status |
| One green checkmark represents both recovery and full account protection | Creates a premature sense of safety | State clearly the scope of completed work |

A trustworthy progress indicator needs to connect real state, understandable messages, and the next action. In account recovery, that clarity helps users proceed properly while preserving verification conditions and access controls.