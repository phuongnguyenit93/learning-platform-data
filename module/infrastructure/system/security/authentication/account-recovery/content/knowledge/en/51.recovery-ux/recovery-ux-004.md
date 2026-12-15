# Safe retry experience

## 1. What is a safe retry experience?

During account recovery, users may click a button twice, lose network connectivity after submitting a code, fail to receive an email, or reopen an expired page. A safe retry experience helps them proceed in those situations while still understanding the current state, without creating unintended side effects or weakening verification controls.

A single long wait is not enough to conclude that an operation failed. The server may already have reset the password while the response was lost on the way back. If the UI asserts “No changes were made” and re-sends it as a new operation, the user and the system can end up in two different states.

A retry experience needs to achieve three goals:

- Accurately state what is known and what is still undetermined.
- Only allow the next action that matches the server state.
- Preserve attempt limits, token validity, and recovery session permissions.

A “Retry” button is part of the UI for that policy. Hiding or disabling the button does not replace server-side controls.

## 2. Distinguishing types of retries

Do not lump every situation into a single action.

| Situation | Actual intent | Risk if handled improperly |
| --- | --- | --- |
| Lost response after submission | Re-send the same operation or check the result | Duplicate changes, duplicate notifications |
| Code rejected and user edits code | Submit new evidence | Under-counting code guessing attempts |
| Code not received | Request a resend per policy | Flooding email/SMS, invalidating an in-flight code |
| Code or context expired | Start a permitted new step or flow | Reusing evidence that is no longer valid |
| Rate-limited | Wait and then request to continue | Bypassing limits by refreshing or switching tabs |
| Operation already completed | View result and move to next step | Re-executing a sensitive action |

Editing one character of a code changes the evidence, not a transport duplicate of the same request. Conversely, sending the same operation twice due to flaky connectivity may need to be recognized as a duplicate request.

[RFC 9110 on idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2) notes that clients should not automatically retry non-idempotent operations unless there is reason to know that repeating is safe or that the initial operation was not applied. Therefore, middleware that automatically retries every POST is not an appropriate default for the entire recovery flow.

## 3. The UI must represent undetermined outcomes as well

The UI can be modeled using the following states:

| State | Illustrative message | Action |
| --- | --- | --- |
| Ready | “Enter verification code.” | Submit evidence |
| Processing | “Verifying…” | Prevent duplicate submission within the same operation |
| Outcome undetermined | “Result not yet received. The system will check the status.” | Reconcile or retry per contract |
| Evidence rejected | “Unable to verify this code.” | Edit the code or use a permitted continuation path |
| Waiting required | “Unable to continue right now. Please try again later.” | Wait as instructed |
| Context no longer usable | “Recovery session is no longer valid.” | Start over or use help |
| Completed | “Change confirmed.” | Move to the next step |

While processing, keep a clear indicator and a stable action label. Block double-clicks to reduce accidental requests, while still handling cases where the client sends requests in parallel from another tab or via API.

A timeout or cancelling a wait in the browser only says that the client stopped waiting for the result. They do not prove the server cancelled the work. Messages need to reflect this limit; do not revert automatically to a “never sent” state.

For screen readers, announce important changes via an appropriate status region. Do not read out a wait timer every second or pull focus out of an input field after every background response. When there is an error to fix, provide guidance tied to the exact field.

## 4. Operation deduplication contract

Idempotency can help the server recognize re-submissions belonging to the same intent. The [AWS article on retries and idempotent APIs](https://builder.aws.com/content/3Ev0BENTyBr0XxzRk5FDZzgNYos/making-retries-safe-with-idempotent-apis) describes using a request identifier and returning results with equivalent meaning to limit side effects when retrying.

Applying this to recovery requires clearly defining:

- One identifier bound to one operation and permitted context.
- Re-submitting the same identifier with the same data does not apply the change again.
- The same identifier with different data must be handled as a conflict per contract.
- A new identifier does not invalidate attempt limits or send limits.
- An in-flight duplicate request has a clear pending result.

Hypothetical contract example:

```text
Operation: request code resend
Operation ID: op_example_A
Context: current recovery context
When response is lost: reuse op_example_A per retry contract
When user actively requests a new send: create a new operation,
but still pass cooldown and send budget checks
```

A deduplication identifier is not a verification token or login authorization. The server still validates the context, CSRF where applicable, and permission to access the result.

Specifically for one-time tokens, atomicity of checking and consuming must still be guaranteed. Merely adding an idempotency key to a request does not prevent two requests from using the same token if server-side state transitions still have a race condition.

If results must be reconciled via a status API, only return information to a context authorized to view it. Do not allow outsiders to look up progress by email or by guessing an operation ID. An existing result also does not re-grant access after authorization or the session has been revoked.

## 5. Wait times and attempt limits

Wait times help reduce request flooding and help users understand when they should continue. The server decides whether to accept a request; the UI timer only displays the current guidance.

[RFC 6585 defines HTTP 429](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) for too many requests and allows responses to include `Retry-After`. [RFC 9110 describes Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3) with a value in wait seconds or an HTTP-date timestamp.

Example at a step where disclosing the wait period is permitted:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Cache-Control: no-store
Content-Type: application/json

{
  "code": "RECOVERY_RETRY_LATER",
  "message": "Unable to continue right now. Please try again later."
}
```

The value `60` is only illustrative, not a default duration for every system.

The client needs to interpret responses according to the contract and not treat every network error as a `429`. When receiving a valid wait time, the UI informs the user of the wait period and does not send early. Once the timer finishes, the user is allowed to try continuing; the server may still re-evaluate and require waiting longer.

Automatic retry layers should have a maximum attempt count, total deadline, and appropriate backoff interval. For transient errors allowed to be retried, backoff can be increased and jitter added to reduce load spikes. Choose only one place to orchestrate retries to avoid loops across client, gateway, and service multiplying request counts.

Do not apply automatic retries to every wrong code attempt. A rejected code is a verification result, not a network failure that needs continuous replay.

## 6. Resending codes while users still know which code is valid

“Resend code” can mean resending the same still-valid code or issuing a new code, depending on design. If a new code invalidates the old code, explain clearly after the appropriate response: “Please use the newest code. Previous codes are no longer valid.”

An understandable journey includes:

1. Keep the user at the current step when requesting a resend.
2. Show processing state and prevent accidental duplicate submissions.
3. Only announce outcomes matching the server response.
4. Update guidance on which code is currently valid and the wait time.
5. Provide a continuation path if the user can no longer use this method.

Do not assert that the code has arrived in the inbox or phone just because the system accepted the request. You can guide checking the receiving channel, spam folder, and wait time; do not force users to click resend repeatedly.

When multiple responses arrive out of order, the UI needs to avoid letting an old response overwrite a new context. For instance, after switching to another method, a slow resend response must not pull the user back to the old screen.

Switching languages, refreshing the page, or opening a new tab does not reset the send budget. The server must enforce controls across appropriate scopes of the system, while avoiding overly impacting users on shared networks just because they share an IP address.

## 7. Do not turn retries into an abuse vector

[OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends protecting against excessive automated requests and not locking accounts merely because they are targeted through the forgot-password feature. Outsiders could use such lockouts to deny the account owner access.

In a safe retry design, separate:

- Limits on requests to send instructions.
- Limits on evidence verification attempts.
- Lifetime of tokens or challenges.
- Permissions and lifetime of the recovery session.
- Normal sign-in status of the account.

Requesting a new code does not implicitly reset the entire guess budget. Creating a new recovery context should also not become a way to bypass broader limits enforced by policy.

At public steps, responses need to maintain consistent disclosure levels between existing and non-existent identifiers. Wait messages, error codes, and metadata must also match that disclosure level. Do not disclose “this account only has one attempt left” if the sender is not yet authorized to know the account's private status.

Do not tell users to disable MFA, switch devices to dodge limits, or send tokens to support staff. If no usable method remains, provide a fallback process with appropriate verification; a user's difficulty does not by itself become proof of identity.

## 8. A sensitive operation completed but the response was lost

Resetting a password, replacing MFA, or revoking a passkey can alter the very state that the request relied upon. Therefore, a retry button at the final step needs to be designed alongside the state-transition contract.

For example: the server accepted the token, saved the new password, and marked the token used. The response was lost. If the client re-sends, a bare “Token already used” message might make the account owner think recovery failed.

A design with result reconciliation should allow confirming that the same operation completed within the appropriate permission scope. That does not mean allowing a used token to perform a new change. If permission to view the result no longer exists, the UI guides the user to a safe continuation path, such as signing in with the newly set method or starting over per policy.

The session scope must also be described accurately. If the change completed while part of session revocation is still pending, do not announce that all sessions have been closed. Re-sending a request must not automatically create a new sign-in session or extend the recovery session.

Sensitive data should not be saved in browser history, logs, or persistent storage just to make retries convenient. Keep the minimum information needed for the same operation within the permitted scope, then clear it upon completion.

## 9. Illustrative scenario

Nam lost the phone containing his MFA and is using a registered recovery method. The network on his computer is unstable.

| Moment | What happens | Required experience |
| --- | --- | --- |
| Nam clicks verify | One operation is sent | Show processing, prevent double-click |
| Server processes but response is lost | Client does not yet know the outcome | Show outcome undetermined |
| Client reconciles per contract | Receives result of the same operation | Advance to the right step, do not re-verify as a new intent |
| Nam requests a new code at another step | Creates a new send intent | Check cooldown and send budget |
| Nam opens another tab | Another UI instance appears | Still subject to the same server controls |
| Final change is confirmed | Flow reaches actual outcome | Announce exact change and next sign-in path |

If reconciliation fails, the system keeps an honest message and limits automatic attempts. The user has a clear continuation action rather than an infinite spinner or an unfounded success notice.

A safe retry experience helps users recover from interruptions while preserving the intent of the operation. The UI explains the state; the API contract, one-time tokens, abuse limits, and session controls keep that continuation safe.