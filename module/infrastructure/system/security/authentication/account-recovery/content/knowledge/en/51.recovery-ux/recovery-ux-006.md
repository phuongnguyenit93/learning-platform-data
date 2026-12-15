# Recovery cancellation experience — Account recovery cancellation experience

Users may want to stop recovery because they remembered their password, found their device, chose the wrong account, or realized they did not submit the request. A “Cancel” button seems simple, but its outcome depends on the actual state: whether the request is still pending, reset authorization has already been granted, or the account change has already completed.

In the SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY module, the cancellation experience needs to help users understand **what is being cancelled, whether cancellation has taken effect, and what can be done next**. The server must enforce the same semantics for tokens, recovery permissions, and in-progress changes.

The states, endpoints, and content samples in this article represent an illustrative design approach. They are not mandatory policy for every product.

## 1. Distinguishing leaving the page, cancelling a request, and reporting an incident

These three actions often appear near each other but have different effects:

| Action | Meaning to the user | System impact that must be defined |
| --- | --- | --- |
| Return to sign in or close page | Stop interacting on the current screen | Does not implicitly revoke the request |
| Cancel recovery request | Want to terminate a specific recovery transaction | Transition state and invalidate permissions belonging to that transaction |
| I did not request this | Report possible unwanted activity | May open an account protection workflow per separate policy |
| Switch method | Want to continue via another branch | Switch to a permitted branch, not necessarily cancelling the whole request |
| Undo completed change | Want to restore pre-change state | A different sensitive operation, not cancelling a pending request |

If a link only navigates back to sign in, label it “Return to sign in”. Do not use the label “Cancel request” if the backend performs no state change.

Conversely, if a button truly revokes recovery permissions, clearly state that the user will have to start a new request if they want to continue later.

Closing a confirmation dialog also differs from cancelling a request. Pressing Escape or the close button should only close the confirmation prompt; they must not automatically submit a cancellation.

## 2. Define scope before writing messages

In this article's approach, the cancellation action targets **one recovery request**, not the entire account.

A request may contain:

- Tokens or codes issued for that request.
- Pending verification results.
- Limited authorization to reset a password or re-enroll an authenticator.
- Notification tasks or related support workflows.

After successful cancellation, permissions used to continue the transaction must become invalid according to the stored state. Clearing a code box on the screen does not achieve this result.

Boundaries to state clearly:

| What can be within cancellation scope | What does not automatically happen just from cancelling |
| --- | --- |
| Terminate a pending transaction | Delete the account |
| Prevent tokens belonging to the transaction from continuing to grant access | Revoke all login sessions of the account |
| Prevent old verification results from advancing the transaction | Revert a password that has already been updated successfully |
| Record the cancellation outcome | Recall emails that already reached the user's mailbox |
| Stop or skip tasks that can still be prevented | Erase all audit evidence |

If a product has a stronger action such as “Stop all recovery requests”, it needs separate authorization, scope, and explanatory text. Do not expand an ordinary cancel button into that operation.

### Example

Lan creates request R1 and then finds her security key. Cancelling R1 should make R1's token no longer usable for recovery. It does not automatically invalidate the security key she just found or sign out all active devices.

If Lan also has request R2 at the same time, the impact on R2 must follow a clear policy. In this illustrative model, cancelling R1 does not automatically cancel R2.

## 3. A state model that helps the UI speak truthfully

A simplified model:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VERIFYING
    VERIFYING --> AUTHORIZED
    AUTHORIZED --> COMPLETED

    REQUESTED --> CANCELLED
    VERIFYING --> CANCELLED
    AUTHORIZED --> CANCELLED

    REQUESTED --> EXPIRED
    VERIFYING --> EXPIRED
    AUTHORIZED --> EXPIRED

    CANCELLED --> [*]
    COMPLETED --> [*]
    EXPIRED --> [*]
```

Meaning:

| State | Description | How cancellation is handled in the example |
| --- | --- | --- |
| `REQUESTED` | Request accepted | Allow cancel if caller is authorized |
| `VERIFYING` | Collecting or evaluating evidence | Allow cancel; late results must not reopen it |
| `AUTHORIZED` | Permitted to perform specific change, not yet completed | Allow cancel before the change is recorded |
| `CANCELLED` | Transaction terminated | Do not cause additional effects when re-sending the same intent |
| `COMPLETED` | Change completed | Cancellation cannot be treated as an undo |
| `EXPIRED` | Transaction expired | Cannot continue; explain appropriate state |

`AUTHORIZED` does not equal a full-privilege login session. It may only be permission to reset one type of credential within one transaction.

Actual states may be more numerous, especially with manual support or multiple services. What matters is not letting the frontend infer “cancelled” just because the page no longer displays the form.

There is no state transition from `CANCELLED` back to `AUTHORIZED` in this model. Users who want to proceed must go through a newly authorized request.

## 4. Placing the cancel action where it is easy to find

Cancellation should be easy to spot at steps where the transaction can still be stopped, without confusing users with verification or completion actions.

Example layout:

```text
Verify access

[Recovery code                        ]
[Verify code]

Choose another method
Cancel recovery request
```

Design choices:

- Use a full label such as “Cancel recovery request” when a single word “Cancel” could mean only closing the form.
- Do not place the cancel action in a spot very prone to misclicks right next to the verify button.
- Do not hide cancellation inside multiple layers of menus.
- Make it keyboard-operable with visible focus.
- Keep the same label meaning across web, app, and related notifications.
- When the user is waiting for manual verification, still explain whether cancellation is available in that state.

There is no need to put a transaction cancel button on a page that has not created a transaction. On the initial email entry screen, a back-to-sign-in link may suffice.

If the action is merely discarding unsent input, a long warning dialog can cause unnecessary friction. Confirmation should be proportional to the real impact.

## 5. Confirm with concrete consequences

A useful confirmation box needs to answer:

1. Which request will stop?
2. Which links or codes will no longer be usable?
3. What must be done to continue later?
4. Does this action undo an already-completed change?

Template for an active request:

```text
Cancel this recovery request?

Codes and recovery permissions belonging to this request will no longer be usable.
If you want to recover later, you will need to start a new request.

[Continue recovery]  [Cancel request]
```

Do not use “Yes” and “No” labels when the user has to re-read the question to know the effect. Do not require selecting a mandatory reason if that reason is not needed to decide cancellation.

If offering a reason field for product improvement, make it optional and avoid collecting secrets. “I did not request this” may need a separate reporting path rather than becoming merely a statistical value.

### Simple HTML confirmation page

Example using a dedicated page, without relying on JavaScript to open a modal:

```html
<main>
  <h1>Cancel this recovery request?</h1>

  <p id="cancel-consequence">
    If cancelled successfully, codes and recovery permissions belonging to this request
    will no longer be usable. You will need to create a new request if you want to continue.
  </p>

  <form action="/account-recovery/cancel"
        method="post"
        aria-describedby="cancel-consequence">
    <input type="hidden"
           name="_csrf"
           value="{{CSRF_TOKEN}}">
    <input type="hidden"
           name="requestId"
           value="{{REQUEST_ID}}">

    <button type="submit">Cancel request</button>
  </form>

  <p>
    <a href="{{CONTINUE_URL}}">Continue recovery</a>
  </p>
</main>
```

Placeholders must be server-rendered and contextually escaped. `CONTINUE_URL` must be an application-allowed destination, not an arbitrary redirect passed by the caller.

`requestId` in the hidden input specifies the target object; it does not prove the sender has authorization. The backend must verify against the issued context and re-check state.

If using a modal, move focus to appropriate content when opened, trap Tab order inside the modal, allow closing with Escape, and return focus appropriately when closed. [W3C APG: Modal Dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)

Closing the modal must leave the current request as before, unless the user actively submitted and the server executed the cancellation.

## 6. Who can cancel and with what proof?

A public endpoint requiring only an email to cancel all recovery requests creates a denial-of-service opportunity against the account owner. Knowing an email is not proof of ownership.

There can be different authorization sources:

| Authorization source | Illustrative scope |
| --- | --- |
| Context of the request initiator | Cancel only the transaction managed by that context |
| Account owner session with appropriate assurance level | Act according to the account's request management policy |
| Cancel-only capability | Cancel only the bound transaction, do not reset credentials |
| Support staff | Act within a role-based and audited workflow |

Do not infer from “authorized to cancel R1” to “authorized to view or modify the entire account”.

In a capability-based approach, bind at minimum:

- Purpose is cancellation, not verification to set a password.
- Exact request and associated target.
- Expiration and reuse rules.
- Scope of data permitted to be displayed.
- Transaction states in which the action can still apply.

A token used to reset a password should not be implicitly accepted by every API merely because it also relates to recovery. Checking `purpose` or `scope` must be explicit.

Also do not give the initiator of a weak request the authority to lock the account or cancel the account owner's independent transactions. Cancellation rights must be proportional to the evidence and impact.

## 7. Opening a link does not equal confirming cancellation

An email link may be opened by preview tools or security scanners. If a GET access immediately cancels, the user can lose their request without actively doing anything.

Approach in this article:

```text
Open link
    → Show explanation and confirmation page
    → User selects “Cancel request”
    → Submit POST with valid context
    → Server decides and returns result
```

Under HTTP, safe methods have essentially read-only semantics; GET is not appropriate for a caller to request a state change such as cancelling a transaction. [RFC 9110: Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1)

If authorization relies on browser cookies, state-changing operations need appropriate CSRF protection. A confirmation button in the UI does not replace server-side checks. [OWASP: CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

For capability-bearing links, do not put secrets into analytics, arbitrary logs, or content that could leak to third parties. The landing page needs appropriate URL, asset, and referrer handling policies.

Do not use the cancellation page to automatically confirm that an email has an account. When a capability is invalid or the caller is not yet authorized to view details, responses should follow a non-disclosure contract.

## 8. Cancellation must race safely against completion

The hardest scenario: Tab A submits a cancellation while Tab B just finished verifying and submits a password change.

This cannot be solved merely by hiding the button in Tab A. Both requests may already have reached the server.

In a model using a transactional database, both cancellation and completion must obey the same synchronization mechanism on the recovery request:

```text
Begin transaction
    → Authenticate and check authorization for the exact request
    → Read/lock request or use equivalent version condition
    → Determine current state and expiration
    → Apply exactly one permitted state transition
    → Write related changes, audit records, and events to emit
Commit transaction
```

Two valid outcomes:

| Effective order at server | Result |
| --- | --- |
| Cancellation recorded first | Request becomes `CANCELLED`; subsequent completion is rejected |
| Completion recorded first | Request becomes `COMPLETED`; cancellation must not be described as having blocked the change |

Illustration of a conditional update:

```sql
UPDATE recovery_request
SET state = 'CANCELLED',
    cancelled_at = :now,
    version = version + 1
WHERE id = :requestId
  AND state IN ('REQUESTED', 'VERIFYING', 'AUTHORIZED')
  AND expires_at > :now
  AND version = :expectedVersion;
```

This SQL statement only illustrates state and version control. It does not by itself perform authentication, authorization checks, or revocation of all related grants.

If no row is updated, do not conclude “cancelled”. The backend needs to re-read within an authorized context to distinguish a changed state, already cancelled, already completed, or expired.

Invalidating grants and recording state require appropriate atomicity. Another design is for every grant-consuming operation to verify the request state within the same consistency mechanism before modifying the account. Checking once at the start of the flow and ignoring state at completion will not protect against concurrent cancellation.

In the illustrative transaction model, writing the new credential and transitioning to `COMPLETED` must belong to the same boundary that determines win/loss against cancellation. If the change lives in an external service, an orchestration protocol and intermediate states are needed; one cannot simply copy an UPDATE statement and claim the entire process stopped.

## 9. Background tasks and late-arriving results

When the user cancels, the system may already have:

- Queued an email to send.
- Started checking evidence.
- Created a manual verification request.
- Sent a response to another device.

Not every task can be recalled immediately. The experience must be grounded in what the system can guarantee.

| Task | Handling in this design |
| --- | --- |
| Unsent email that can still be intercepted | Task can be stopped |
| Already sent email | Cannot recall the message; recovery permissions inside must no longer work |
| Verification result arriving after cancellation | Must not transition request back to an active state |
| Staff currently reviewing | Sees cancelled state before making a decision |
| Redelivered event | Process according to state and event ID, do not re-create permissions |

Messages should say “Codes belonging to this request are no longer usable” when the backend guarantees that, rather than “You will not receive any more emails” if the mail queue cannot be halted absolutely.

In an event-driven architecture, a cancellation event can be written in the same transaction and published via an outbox. Consumers still have to check relevance and required state; publishing an event does not mean every service has processed it immediately.

Old links must be re-evaluated by the server. Do not rely on the browser having cleared the screen or the user having deleted the email.

## 10. Clear feedback when the network is slow or the outcome is uncertain

A UI state model:

```text
Awaiting confirmation
    → Submitting cancellation request
    → Cancelled / Cannot cancel because already completed / Expired
    → Or: Unable to determine outcome due to lost response
```

Sample success response in an authorized context:

```json
{
  "state": "CANCELLED",
  "cancellationApplied": true,
  "messageKey": "recovery.cancel.confirmed",
  "nextActions": [
    "GO_TO_LOGIN",
    "START_NEW_REQUEST"
  ]
}
```

Sample when completion won first:

```json
{
  "state": "COMPLETED",
  "cancellationApplied": false,
  "messageKey": "recovery.cancel.too_late",
  "nextActions": [
    "VIEW_ACCOUNT_PROTECTION_HELP"
  ]
}
```

Only provide details when current authorization permits. Public APIs must not use these states to let strangers infer the status of an account.

UI rules:

- While waiting, show “Submitting cancellation request”, not yet “Cancelled”.
- Prevent duplicate submits in the client to reduce redundant actions; the backend must still tolerate re-submissions.
- If the response is lost, use “Unable to determine cancellation outcome. Check status before continuing”.
- Do not close the page and report success just because the request was sent.
- Allow re-checking status using a suitably scoped context.
- If the response is `202` for asynchronous processing, only say accepted; wait for the final outcome before saying cancelled.

Idempotency of effect means re-sending the same intent does not cause another state transition or restore revoked authorization. It does not mean every one-time token must be accepted forever.

A limited receipt-viewing context can be kept so the user can check the outcome. That context must not continue granting verification or reset permissions. If sufficient authorization to view no longer exists, use an appropriate message instead of fabricating a success state.

## 11. Content for each outcome

| Actual outcome | Content sample | Next action |
| --- | --- | --- |
| Cancelled before completion | This request has been cancelled. Codes and recovery permissions for this request are no longer usable | Return to sign in or start a new request |
| Already cancelled previously | This request has already been cancelled | Show appropriate next path, do not recreate |
| Expired | This request is no longer valid | Start over per policy |
| Change already completed | Cannot cancel request because the change has already completed | Account protection guidance or appropriate next step |
| Unable to determine outcome | Confirmation result not yet received | Check again via permitted path |
| No valid context | Cannot use this link to process the request | General help, avoid data leakage |

A cancellation outcome should not assert “Your password has not changed” across the whole account. Another transaction might have just changed the password. Describe the specific scope instead: this request was stopped before completion.

In-place status notices can use `role="status"` so assistive technologies recognize them without forcing a focus change. [W3C: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

If transitioning to a new result screen, provide a clear heading and appropriate focus placement. Avoid both focusing the entire result block and broadcasting all of its content repeatedly via a live region.

Do not redirect too quickly before the user can read the result. A “Go to sign in” link lets them proceed intentionally.

## 12. “I did not request this” needs its own path

The recipient of a recovery email may not be the initiator. They need to understand whether:

- There is only an incomplete request.
- An account change has already occurred.
- What protection steps need to be taken next.

However, do not use a weak click as the basis for automatically altering all account security settings.

In the illustrative design:

1. The report link opens an explanatory page rather than making sensitive changes via GET.
2. The capability or session is checked with the corresponding scope.
3. Transaction cancellation is processed if still available.
4. The suspicious report is recorded separately.
5. Actions like revoking sessions or checking authenticators follow account protection policy.

Do not promise “Clicking cancel makes the account completely safe”. An attacker may already have a sign-in session or have made another change.

OWASP notes that recovering a suspected compromised account may require reviewing sessions, authenticators, and recovery info beyond changing the password. [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Also avoid letting unauthorized parties repeatedly initiate and cancel requests to obstruct the account owner. Cancellation permissions and anti-abuse measures must be properly scoped; a suspicious-activity report does not automatically grant permission to lock someone else's account.

## 13. After cancellation: starting over and data handling

An “Undo cancel” button easily creates the expectation that old codes can be reused. In this article's terminal-state model, continuing requires creating a new request.

A new request needs:

- A new transaction identifier.
- New secrets and expiration if issuance is permitted.
- Applicable risk controls and request limits.
- Verification conditions matching the current state.

Do not restore an old grant just because the user pressed browser Back. If the product reuses still-valid evidence per policy, that must be an explicit backend decision, not the page retaining a `verified=true` flag.

Regarding data:

| Data | Handling direction |
| --- | --- |
| Code being entered or unsent new password | Clear from UI state when ending appropriately |
| Grant used to modify the account | Invalidate per the cancelled request |
| Late-arriving verification result | Do not use to reopen the transaction |
| Required audit logs | Retain per policy; do not confuse cancellation with erasing history |
| Submitted case or identity documents | Handle per retention policy; do not promise immediate deletion without a mechanism |

Do not log raw tokens, backup codes, or document contents into a “user clicked cancel” event. If experience analytics are needed, use minimal data such as stage, cancellation outcome, and technical errors stripped of secrets.

## 14. Scenarios that help clarify the design

| Scenario | Required behavior |
| --- | --- |
| User only returns to sign in | Do not say the request was revoked if it was not cancelled |
| Escape on confirmation dialog | Close dialog, do not send cancellation |
| Submitting cancellation twice | Do not produce two state changes or create new permissions |
| Lost response after submission | Show uncertain outcome and provide a way to check |
| Another tab is completing | Server determines one clear effective order |
| Email arrives after cancellation | Link or code cannot continue the transaction |
| Late verification result arrives | Do not resurrect the cancelled request |
| Non-initiator recipient | Provide appropriate reporting and protection path |
| Request already completed | Do not present cancellation as an undo operation |
| User changes mind after cancelling | Start a new request per policy |
| Multiple recovery requests exist | Impact scope is explained and enforced accurately |
| Result page opened via keyboard | Has heading, focus, and operable next action |

A trustworthy cancellation experience requires consistency across button labels, action authorization, server state, and outcome messaging. Users should only be told “cancelled” when the system genuinely guarantees that the transaction can no longer proceed under the issued recovery permissions.