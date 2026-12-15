# Recovery token error handling — Handling recovery token errors

A recovery link may be expired, already used, intended for the wrong purpose, or unverifiable because the database is experiencing an outage. A user may also lose connectivity after the server has already changed the password successfully.

All of these situations look like an "error" in the UI, yet they require different handling. Collapsing all of them into "wrong code" easily strands legitimate users. Returning every internal detail can disclose accounts, token state, or system structure. Treating every timeout as "not executed" can cause retries to apply duplicate changes.

The goal of error handling is to preserve recovery token authority boundaries, protect state integrity, minimize information leakage, and give the user a clear next step.

## 1. Four questions to answer when an error occurs

When encountering an abnormal outcome, the system needs to determine:

1. **Is there sufficient basis to verify the token?** If verification keys are missing or revocation state is unreachable, the token cannot yet be declared invalid.
2. **Has the operation already mutated state?** Not started, rolled back, committed, and unknown outcome are distinct states.
3. **How much is the recipient of the response authorized to know?** An unauthenticated requester should not see the same level of detail as a properly scoped, verified recovery session.
4. **How can the user retry safely?** Fix input data, wait out a rate limit, reuse the same operation key, or restart through a valid channel?

General principle: **never grant authority when verification cannot be completed, and never claim no mutation occurred when the transaction outcome is unknown**.

The error codes, HTTP statuses, and states below are an illustrative design for an account recovery service, not a mandatory universal standard code set.

## 2. Internal classification before designing user messages

| Internal error group | Examples | Meaning for state |
| --- | --- | --- |
| Invalid input | Oversized token, bad encoding, missing required field | No recovery action performed |
| Secret mismatch | No matching token found or secret check failed | No permission granted |
| Token no longer usable | Expired, already used, revoked | No new action allowed from that token |
| Wrong context | Wrong purpose, audience, tenant, or case | Do not transfer authority across contexts |
| Missing business conditions | Case lacks sufficient evidence, pending, or canceled | Valid token alone is insufficient to complete |
| Action input needs correction | New password fails policy | Can be corrected while session and authority remain valid |
| Rate limited | Exceeded code-guess budget or request frequency | Wait or follow appropriate support path |
| Dependency unavailable | Cannot reach token store, verification key, or revocation state | Validity not yet determinable |
| Execution failure | Write error, state constraint violation | Must determine whether rolled back or committed |
| Unknown outcome | Connection lost at commit time or lost response | Must not assume action failed |
| Post-commit task failure | Notification delivery failed after changes were saved | Primary operation may already be complete |

Accurate classification aids operations and recovery. There is no requirement to return raw internal codes to the client.

For instance, `TOKEN_EXPIRED`, `TOKEN_REVOKED`, and `TOKEN_NOT_FOUND` can map to the same public response group. Conversely, `TOKEN_STORE_UNAVAILABLE` must not be turned into "please re-enter the correct code."

## 3. Separate internal reasons from public messages

A response has three distinct layers:

| Layer | Who it serves | Appropriate content |
| --- | --- | --- |
| User message | Person performing recovery | What can be done next, without leaking out-of-scope data |
| Public application code | Client and UI | Stable action group such as retry later or request a new link |
| Operational reason | Authorized staff and systems | Error category, stage, references, and determined state |

OWASP recommends returning appropriate generic responses to users while handling detailed errors internally rather than exposing exceptions and technical details externally. [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html)

### Response for an unusable token

On public endpoints, one generic message can cover non-existent tokens, wrong secrets, expiration, prior use, revocation, or wrong purpose:

> This recovery link or code cannot be used. You can return to the recovery page to request new instructions.

Do not include the full email address, account name, token issuance time, or messages like "token belongs to another account." Never return hints about which part of a code matched.

Within an already-verified recovery session bound to the right case, the service may offer more specific guidance if policy permits, such as that the case has timed out for continuation. Merely holding a case ID or request ID does not grant permission to view those details.

### Response for infrastructure failures

> Your recovery request could not be confirmed right now. Please try again later as instructed.

This message does not declare the token wrong. Nor does it promise the operation did not happen if the error occurred after submitting completion. Unknown-outcome states require dedicated wording covered later.

## 4. Do not turn error responses into an enumeration oracle

A response can leak information through many channels beyond display text:

- Different HTTP statuses across accounts.
- JSON field names, sizes, or structure.
- Redirects to URLs containing account identifiers.
- Noticeably different processing times.
- Remaining details such as attempt counts, expiration time, or delivery channel.
- Exceptions, cookies, headers, or gateway messages.

When requesting recovery instructions by email or username, responses must stay consistent whether the account exists or not. OWASP also notes message and timing consistency in forgot-password functionality. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

At token submission, the illustrative design does not publicly distinguish "valid token ID but wrong secret" from "non-existent ID." That information could help an attacker confirm partial values.

Comparing secrets with an appropriate mechanism reduces leakage in the comparison step, yet does not make the whole request constant-time. Cache hits, database access, and code branches still differ. Meaningful differences must be minimized and resources managed; do not simply add a sleep and claim timing risks are eliminated.

Nor should unbounded expensive cryptographic work be run on every garbage string to "equalize timing." Input bounds and anti-abuse budgets still must be enforced.

## 5. Designing an error contract for APIs

Problem Details can be used to return structured error groups. RFC 9457 defines this format for HTTP APIs; error contents still need to be designed to avoid exposing sensitive data or debug details. [RFC 9457, Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)

Example for an unaccepted token:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://accounts.example.com/problems/recovery-not-accepted",
  "title": "Unable to use recovery request",
  "status": 400,
  "detail": "The recovery link or code cannot be used.",
  "code": "RECOVERY_NOT_ACCEPTED",
  "requestRef": "req_example_opaque"
}
```

The domain name and codes are illustrative examples. `requestRef` is a support reference, not a secret or authorization to read the case. Do not treat it as sufficient proof to retrieve account status.

An illustrative mapping table:

| Situation | Possible HTTP status | Client handling |
| --- | --- | --- |
| Token unusable | `400` | Guide back to a valid recovery flow |
| Request exceeds size limit | `413` | Do not automatically resend the same oversized payload |
| Action data fails policy in valid context | `422` | Allow fixing permitted fields, do not echo secret |
| Identified operation conflict in valid context | `409` | Follow guidance for the right case or operation |
| Request budget exceeded | `429` | Respect the server-provided wait period |
| Temporary dependency unavailable before execution | `503` | Retry with limits per contract |
| Unexpected error | `500` | Display safe message and support reference |

HTTP statuses should not be picked arbitrarily in each exception branch. The contract needs consistency and must consider both semantics and enumeration risks.

If returning `Retry-After`, the value must not inadvertently reveal account state details merely because the caller submitted that account's email. Clients should not loop automatically when the server has not permitted it.

`202 Accepted` is appropriate only for a contract that genuinely accepts asynchronous processing. Do not return "processing" to mask a request that was definitely rejected or an operation the service cannot track.

## 6. Which errors should the user be allowed to fix?

### 6.1. Token input

Users may copy trailing whitespace or click an old link. The UI can help with clear guidance, while the server must preserve the designed representation rules.

Do not silently truncate, swap lookalike characters, or accept partial secrets to make codes "easier to match." Any normalization, if supported, must be defined alongside the code format from the outset.

Messages may remind the user to copy the full code or open new instructions, without revealing which historical tokens for the account remain active.

### 6.2. Action data

Once appropriate recovery authority is verified, new-password errors can be explained specifically enough to fix, such as failing password policy.

This error does not need to consume password-set authority if no mutation was committed, under a design that consumes single-use tokens at completion. However:

- The token can still expire while the user edits.
- Each edit must not automatically extend expiration.
- Requests remain subject to rate limits.
- Never return the submitted password in responses, logs, or error messages.

If the design previously consumed the raw token in exchange for a narrow session, the user fixes data under that narrow session's authority. Do not revert the raw token back to unused merely because a later step encountered an error.

### 6.3. Missing recovery evidence

A valid token for one challenge is not necessarily enough to remove MFA or enroll a new passkey. When required evidence is missing, the system continues according to policy or routes to an approved support flow.

Do not resolve "missing evidence" by dropping requirements merely because the user tries repeatedly or claims urgency.

## 7. Keeping token state accurate when operations fail

For an approach where the token is consumed together with the primary change:

| Execution outcome | State to understand |
| --- | --- |
| Mutation not started | Authority not yet used; still check expiration and conditions next time |
| Transaction definitely rolled back | No primary mutation committed |
| Transaction committed successfully | Mutation and token consumption are in effect |
| Unknown commit or rollback | Outcome must be verified; do not guess |
| Post-commit notification failed | Does not mean the primary mutation failed |

Do not mark a token as used immediately upon receiving a request with a wrong secret. An outsider could use guessed values to destroy a legitimate user's recovery authority.

Conversely, do not let the password update succeed and then mark the token used in a separate job without consistency guarantees. That gap can let another request reuse the token.

A transaction or equivalent atomic update mechanism must bind the primary change with authority consumption. If the system spans multiple components, intermediate states and completion paths must be explicitly designed; do not assume separate steps always succeed together.

### Expiration time and clocks

Expiration is checked using trusted server time at the designated decision point. Never use browser-supplied time to allow an expired token.

If the service cannot trust its clock or cannot read the state needed to decide, that is a verification-capability failure. Never skip expiration checks just to keep the flow running.

### Revocation while the user keeps the page open

Checking a token once when loading a form is insufficient for a completion request minutes later. The server must re-check current state, case, purpose, and revocation conditions at execution time.

An open page does not hold perpetual authority. When the token or narrow session is no longer valid, the UI should guide the user through the official flow.

## 8. A timeout does not prove the operation did not happen

Consider this scenario:

```mermaid
sequenceDiagram
    participant U as Browser
    participant A as Recovery API
    participant D as State store
    U->>A: Complete, operation key K
    A->>D: Change password and consume token
    D-->>A: Commit succeeded
    A--xU: Response lost
    U->>U: Show undetermined outcome
    U->>A: Poll or retry exact operation K
    A->>D: Read recorded outcome for K
    D-->>A: Operation completed
    A-->>U: Return bounded result of prior operation
```

An appropriate client-facing message can be:

> Outcome could not be confirmed. Check status or retry as instructed for the same request.

Never state with certainty "password change failed" merely because the browser did not receive a response. Nor create a new request with a different password and treat it as a retry of the earlier operation.

### Idempotency must bind to the exact operation

A client-supplied operation key alone is insufficient to grant authority. The server must bind the operation record to:

- Verified account and recovery case.
- Purpose and corresponding token or grant.
- Authorized subject or continuation session.
- Distinguishable action payload.
- Result retention duration and read-back scope.

The same key with a different action payload must be treated as a conflict, not overwrite the prior outcome.

If fingerprinting a request containing a new password, never store plaintext or a fast hash that could be used to brute-force passwords offline. Use an appropriate protection mechanism, such as a separately managed keyed fingerprint with minimal retention. Never log secret fingerprints.

Reading back a completed outcome is not exercising the authority a second time. The service may return bounded confirmation for the exact operation and valid access proof within the defined state window. That does not grant a consumed token new mutation authority.

### Never auto-"undo" an unknown outcome

If connection drops at commit time, do not run a new transaction setting the token back to unused "so the user can try again." The original transaction may already have completed.

Read authoritative state or let recovery reconciliation determine the outcome. If that cannot be done yet, keep the outcome as undetermined and grant no extra authority. A `500` or `504` response is not by itself proof that data remained unchanged.

## 9. Separate side-task failures from the primary outcome

After a successful mutation, the service may need to send notifications or synchronize state with other components.

If sending a notification email fails:

- Do not turn the response into "password was not set" when it actually committed.
- Record the pending delivery reliably, such as via an outbox.
- Retry delivery with appropriate deduplication.
- Do not restore the consumed token.

However, not every step is a mere side task. If policy requires blocking compromised sessions before allowing further access, the service must have a way to enforce that condition. Merely emitting a "please revoke sessions" event does not prove every component has already blocked those sessions.

A conditional completion state or withholding new sessions until required security conditions are met may be needed. Both the UI and API must accurately reflect what is known rather than using the same word "success" for every stage.

The distinction is **which steps can be retried later without breaking security guarantees**, not merely which steps run in the background.

## 10. Attempt limits and requesting new tokens

At least three budgets should be separated:

| Budget | Goal |
| --- | --- |
| Token issuance or resend requests | Reduce spam and delivery cost |
| Secret attempts | Reduce code guessing |
| Completion or status checks | Protect resources and prevent retry storms |

A database read failure is not a user guessing a code wrong. Do not increment wrong-secret counters merely because a dependency timed out.

Conversely, do not let a resend or a new case wipe out previous attempt budgets. Limits must coordinate across appropriate signals while avoiding letting outsiders lock out legitimate logins merely by submitting an account name.

A token error must never automatically:

- Send the secret to a newly entered address in the request.
- Downgrade from a stronger channel to a weaker channel.
- Disable MFA because "the system is failing."
- Issue new tokens without limit.
- Revoke all sign-in methods merely from an unauthenticated request.

If allowing new instruction requests, the system uses policy-approved channels and defined reissuance rules. Whether a new code revokes older codes must be a consistent policy weighing disruption to legitimate users, not decided ad hoc in each exception branch.

## 11. Logging errors without creating new token leaks

An illustrative operational event:

```json
{
  "event": "recovery.token_rejected",
  "requestRef": "req_example_opaque",
  "caseRef": "rc_example_opaque",
  "tokenRecordRef": "tr_example_opaque",
  "stage": "VALIDATE_CONTEXT",
  "reason": "PURPOSE_MISMATCH",
  "publicCode": "RECOVERY_NOT_ACCEPTED",
  "stateMutation": "NONE"
}
```

References should only be logged when there is a verified basis for mapping them. Never assert that a garbage request belongs to a specific account.

Never log:

- Raw tokens or a slice useful for exploitation.
- Full URLs containing secrets.
- New passwords, OTPs, or other recovery codes.
- Authorization headers, cookies, or recovery grants.
- Full request bodies via automatic debug loggers.

Even digests or references can serve activity correlation, so access controls and retention limits are needed.

Useful metrics can include rejection rates by stage, dependency errors, verification latency, undetermined outcomes, retries, and unsent notification jobs. Avoid putting personal identifiers into high-cardinality metric labels.

When an unexpected exception occurs, the client receives a safe message with a reference. Technical details belong only in access-controlled operational channels and must still be scrubbed of secrets.

## 12. UI and support need clear next steps

| What the user sees | Appropriate next step |
| --- | --- |
| Link or code unusable | Return to official recovery page for new instructions |
| Action data needs fixing | Correct permitted fields while authority remains active |
| Rate limited | Wait as instructed; do not loop requests |
| Temporarily unable to verify | Retry with limits once service is ready |
| Outcome unknown | Check exact operation status or retry with same operation key per contract |
| Needs support | Provide request reference; never send token or password |

When showing errors, the UI should avoid wiping all safe context of an in-progress action and forcing users to spawn many cases. However, do not keep the new password in the browser for long merely to support retries.

Across locales, clients should rely on stable application codes to choose actions rather than parsing error prose. Translated text must preserve the same meaning regarding state and authority.

Support staff can use a request reference to look up records within their permissions. Someone providing a reference does not automatically gain permission to read the located case's data.

Never ask users to paste an entire recovery link into a support chat. A safe request reference should never contain an embedded secret.

## 13. Consolidated example: changing password then losing response

Linh opens a valid password reset link. The system uses a token that only permits setting a new password, not disabling MFA.

1. Linh enters a password that fails policy. The service returns correction guidance within the valid recovery context; no mutation is committed and completion authority is not consumed.
2. Linh fixes the password and submits operation K.
3. The server re-checks the token, case state, and policy; it commits the new password alongside token consumption.
4. Linh's network drops before receiving the response.
5. The UI displays an undetermined outcome rather than claiming the operation failed.
6. Upon reconnecting, the protected flow reads outcome K or retries exact K per contract.
7. The server returns confirmation of the prior operation; it does not change the password a second time and does not grant a full login session merely from reading the outcome.
8. Any unsent notification is retried through a durable mechanism.

If Linh reuses the token with a new operation key to choose a different password, that is a new action on an already-consumed authority and must be rejected.

If the token store was unreachable before verification began, the situation differs: the service could not verify and must not change the password. Both errors can look like a connection drop on the client, so server-side state tracking is essential.

## 14. Principles to preserve

- Classify internal errors in sufficient detail, but disclose externally only what matches authority and need.
- Wrong, expired, or wrong-context tokens must not become an account enumeration oracle.
- Infrastructure unavailability does not mean the secret is wrong.
- Without verification evidence, grant no authority; without knowing the outcome, do not assume failure.
- Primary mutation and single-use authority consumption must have consistency guarantees.
- Retries must bind to the exact operation without creating new authority or altering prior payloads.
- Post-commit notification failures differ from errors prior to state mutation.
- Support guidance uses safe references, never asking users to share tokens.

Recovery token error handling is part of the authorization decision. Messages, state, and recovery mechanisms must together accurately reflect what the system verified and executed.
