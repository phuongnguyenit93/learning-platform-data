# Recovery timeout experience: user experience when account recovery times out

A user is entering a recovery code when the page reports “Session expired”. They do not know whether the code expired, the page lost connectivity, or the new password was already saved while the response never came back. If the UI merely sends them back to the sign-in screen, they may continue using an old link, submit multiple new requests, or think the account has already been recovered.

**Recovery timeout experience** is how a system explains time limits, warns when necessary, and directs users to a safe next action when they cannot continue in the current state.

In SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY, this experience must tie into password, MFA, passkey, or authentication device recovery flows. The goal is to reduce confusion and wasted steps while preserving time limits, verification conditions, and anti-account-takeover controls enforced by the server.

## 1. Do not collapse every type of timeout into one error

Different time limits answer different questions.

| Limit type | Meaning | Possible appropriate action |
| --- | --- | --- |
| Code or link expiration | Issued evidence is no longer accepted after a deadline | Request a new code or start a new request per policy |
| Recovery transaction expiration | The entire recovery attempt exceeded its maximum duration | Start over from the point permitted by the system |
| Recovery session idle timeout | The session had no qualifying activity for a period of time | Re-verify or open a new recovery session |
| Session absolute timeout | The session reached its maximum limit despite ongoing activity | Re-establish verification context per policy |
| Network request timeout | The browser has not received a result within its wait window | Check status; do not rush to conclude the transaction failed |
| Resend cooldown | Not yet permitted to trigger another code send | Wait until the time permitted by the server |
| Waiting for manual processing | The case is still under review per support workflow | View appropriate guidance or status, do not treat as code expiration |

A code resend cooldown is not the lifetime of the code. A network timeout also does not prove the recovery session has expired.

Before choosing wording, the system needs to know which object expired and what level of information is allowed to be public at that step. When expiration, prior use, or revocation cannot be safely distinguished, a generic message such as “Unable to continue with this link” can be used.

## 2. The server decides validity; the UI helps users understand

### 2.1. A countdown timer is not access authorization

Users can change their system clock, disable JavaScript, keep an old tab open, or modify browser-side data. Therefore, a button still being enabled or a timer having remaining time does not prove a code or session is still valid.

[OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) emphasizes enforcing session expiration on the server side and distinguishing idle timeout from absolute timeout. The UI can assist with warnings, but it does not replace server-side session invalidation.

Similarly, [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) requires recovery tokens to have an appropriate expiration and be single-use. A request arriving after the deadline must not be accepted just because an old page still displays remaining time.

The server must check state at the moment a sensitive action is processed. A user starting to type before the deadline does not create permission to complete after the deadline.

### 2.2. Applied limits depend on the current step

Suppose the code entry step has:

- Code expires at 09:05.
- Transaction expires at 09:12.
- Limited session for the code entry step expires at 09:08.

If all three limits apply to the code confirmation operation, the earliest cutoff is 09:05. The page should describe the time actually remaining for that operation.

However, do not take the deadline of every token that ever appeared and apply it to the entire flow. Once a code has been validly consumed and exchanged for a limited recovery session, the password-setting step may have its own expiration policy. The server must provide the limit matching the new state.

Do not let the frontend assume that “a new code was just sent” means “the entire transaction was extended”. Those two things require separate policy decisions.

### 2.3. Fetching status must not accidentally keep the session alive forever

If every status fetch counts as activity that refreshes the idle timeout, a polling loop can keep a recovery session alive even when the user has walked away.

The design needs to separate user activity accepted by policy from background UI activity. Absolute timeout must still be enforced independently of the page continuously sending requests.

Do not use a browser-side heartbeat to automatically extend recovery privileges that neither the user nor policy actively authorized.

## 3. Provide a clear time model to the UI

An internal response for a page with a valid recovery context can contain:

```json
{
  "state": "ACTIVE",
  "stage": "VERIFY_CODE",
  "version": 7,
  "serverNow": "2026-11-23T09:00:00Z",
  "actionExpiresAt": "2026-11-23T09:05:00Z",
  "resendAvailableAt": "2026-11-23T09:00:45Z",
  "canResend": false
}
```

This is an illustrative schema, not a universal API for every system.

- `actionExpiresAt` is the deadline applying to the current operation.
- `resendAvailableAt` governs the next send.
- `version` helps identify which state the response belongs to.
- `canResend` assists button presentation, while the server still checks authorization when the user acts.

Do not provide a public endpoint that accepts an email and reads the entire recovery status. Returned information must be restricted by context and verification level.

### Estimating display time

Remaining duration can be calculated from server time, then decremented using monotonic time in the browser:

```javascript
function createTimeEstimate(snapshot) {
  const serverNow = Date.parse(snapshot.serverNow);
  const deadline = Date.parse(snapshot.actionExpiresAt);

  if (!Number.isFinite(serverNow) || !Number.isFinite(deadline)) {
    throw new Error("No valid display timing data available.");
  }

  const initialRemaining = Math.max(0, deadline - serverNow);
  const baseline = performance.now();

  return function remainingMilliseconds() {
    const elapsed = performance.now() - baseline;
    return Math.max(0, initialRemaining - elapsed);
  };
}
```

This is only a UI estimation function. It does not account for response transmission latency and does not replace the server clock. Behavior when a device sleeps or a browser pauses also needs to be handled by reloading state when appropriate.

Do not implement a timer merely by subtracting one second on every callback and treating the result as accurate. Timers in background tabs can be throttled.

When the user returns to the tab or regains connectivity, the UI should fetch the current state before continuing a sensitive action. If it cannot fetch yet, state clearly that the status has not been confirmed.

## 4. Experience before expiration

### 4.1. State limits when helpful

Users should know relevant limits before being blocked, for example:

> This code has a time limit. Enter the most recent code permitted by the system. If it is no longer usable, you can request a new code.

When the exact deadline of the active code is known, remaining time or the expiration timestamp can be displayed. Do not claim “plenty of time left” from a stale unsynchronized value.

Do not force users to complete unnecessary parts during a time-sensitive window. For instance, lengthy policy explanations can be presented before issuing the code instead of consuming most of the code's lifetime.

### 4.2. Purposeful warnings

An approaching-expiration warning needs to state clearly what is about to expire:

- “Verification code is about to expire.”
- “The current recovery session is about to end.”
- “You still need to wait before requesting a code resend.”

Avoid an unlabeled timer in the corner of the page. It leaves users unsure whether it is counting down to code expiration or to resend availability.

Do not use high-pressure phrasing like “Only seconds left to save your account”. Messages should be calm, specific, and paired with the next option.

If the design supports requesting more time for a session, the button must invoke a server-authorized action. Do not merely reset the timer in the browser. When the server denies it, the UI must explain the next step instead of displaying a fake new deadline.

### 4.3. Accessibility and security limits

Screen reader users, users with motor impairments, or users who read slowly may need more time. Every deadline should not be treated as fixed merely because the feature belongs to security.

[W3C WAI on Timing Adjustable](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable) outlines ways to give users control over time limits and related exceptions. Some authentication codes with essential time limits may qualify for exceptions; that does not mean every idle timeout or automatic redirect is automatically exempt.

Solutions should be chosen per limit. You can reduce unnecessary steps, allow pasting or autofilling codes, provide a better-suited method, or support extending a session if policy allows. Do not automatically extend an expired token.

A timer can update visually every second, but it should not broadcast every second through a live region. Announce only meaningful milestones. Expiration details and next options need to remain available for the user to re-read.

## 5. When the displayed timer reaches zero

The UI needs to distinguish a local estimate from a server conclusion.

| Condition | Possible wording | Next step |
| --- | --- | --- |
| Local timer hits zero, no confirmation yet | “Checking whether this step can still continue.” | Reload state under current context |
| Server confirms code is no longer usable | “Cannot verify with this code. You can request a new code if permitted.” | Offer code issuance action per policy |
| Server confirms recovery session expired | “Recovery session has timed out. Please start over to verify safely.” | Server-determined restart point |
| No connection to confirm | “Unable to check recovery status yet. Check your connection and try again.” | Recheck button, do not assume transaction failed |
| Transaction completed and context is allowed to know | “Operation completed.” | Direct to sign-in step or next guidance per policy |

Messages are examples. If an internal state is not allowed to be public, use an appropriate neutral message group.

Do not conclude “Code expired” just because of a fetch timeout. Likewise, do not show success based on the user clicking the button before the timer hit zero.

### Keep a clear ending point

An expiration screen should explain:

1. Which step can no longer continue.
2. What the user needs to do next.
3. Which information must be re-entered.
4. Support options if no suitable method remains.

Do not leave the user on a disabled form with no path forward. If they can only start over, there needs to be a clearly named “Start new request” action.

Avoid redirecting immediately upon expiration and making the notice disappear. You can replace the content region with the expired state, keep instructions readable, and place focus purposefully when that change matches the current interaction.

## 6. Network timeout after a sensitive action

The hardest scenario usually occurs after the user submits a new password or confirms changing an authentication method.

There are three possibilities:

- The request never reached the server.
- The server received it but has not finished.
- The server finished, while the response was lost or delayed.

From the browser's perspective, a timeout may not distinguish those three possibilities. Therefore, “Change failed, please submit again” can be wrong.

A more accurate notice:

> Unable to confirm the outcome of the operation yet. The system is checking the status. Do not submit the request again until further guidance is shown.

If automatic checking is not possible, provide a rate-limited recheck action and specific instructions. Do not leave a “checking” state running indefinitely without options.

### Synchronizing by transaction

The server can provide the status of the specific transaction within a protected context. If the action supports idempotency, retry requests must bind to the same operation and same payload per the system contract.

An idempotency key does not grant authorization, bypass expiration, or turn a new request into an old transaction. The server must decide how to return an already-completed result without executing the change a second time.

Do not automatically re-send a password change command repeatedly just because the browser received no response. Also do not keep the new password in logs, URLs, or browser storage to support retries.

If the result indicates completion, handle it according to the flow's session policy. Do not automatically sign the user in solely because a recovery operation succeeded.

## 7. Restarting without breaking verification boundaries

Restarting should reduce unnecessary effort, but it must not turn an expired state into active authorization.

Low-sensitivity presentation choices, such as language or UI accessibility needs, can be preserved. Retaining the destination address, identity data, or previously entered evidence requires its own policy appropriate for shared devices and sensitivity levels.

Do not automatically copy an expired code into a new request. Do not restore passwords or secret codes from `localStorage`, URL parameters, or navigation history.

### Continuation points decided by the server

Restarting can be divided into cases:

| Real state | Possible continuation point |
| --- | --- |
| Old code expired but transaction still valid | Request new evidence within the transaction if policy permits |
| Current step session expired, other eligible evidence exists | Server re-evaluates and determines permitted step |
| Transaction completely invalidated | Start a new request |
| Manual recovery case active | Guide according to the case, do not auto-create duplicate cases |

Do not let the frontend decide to skip a verification step because it remembers a `verified = true` variable.

If prior verification can be reused, the server must manage the scope, expiration, and conditions of that evidence. The UI only presents the permitted next step.

## 8. Resending codes, multiple tabs, and sleeping devices

### 8.1. Resending does not mean extending

When a user requests a new code, the UI needs to clarify the applicable policy. If a new code replaces the previous one, state clearly to use only the new code. If the system has different rules, do not invent a claim like “all old codes have been revoked”.

The server decides:

- Whether resending is permitted.
- Whether the old code remains valid.
- Expiration of the new code.
- Whether transaction and session limits change.
- Remaining anti-abuse limits.

Do not create a loophole allowing unlimited resends to evade maximum duration limits. Resend cooldowns must be enforced on the server side, even if the user refreshes the page.

### 8.2. Multiple tabs

One tab may show a code as still valid while another tab just completed or started a new request. The UI should not let a response from an old tab overwrite the new state when the user continues.

Cross-tab messaging can assist the UX, but it is not the authoritative source of truth. Every sensitive action still requires the server to check the session and transaction.

When a user presses Back to an old form, state saved in browser history does not prove authorization is still valid. The page needs to synchronize appropriately before accepting a new operation.

### 8.3. Device sleep or switching apps

Users may leave the page to read email or open an authenticator app. This is a normal part of recovery and should not be framed as erroneous behavior.

When they return, fetch the current state and explain if a new code is needed. Do not treat reopening the tab as sufficient proof to extend the session.

If status is unknown due to being offline, keep a neutral notice and provide a way to recheck. Do not show both “Code expired” and “Verifying code” at the same time.

## 9. Presentation state model

UI states can be used to avoid contradictory messages:

```text
ACTIVE
  -> EXPIRING_SOON
  -> CHECKING_CURRENT_STATE

CHECKING_CURRENT_STATE
  -> ACTIVE
  -> NO_LONGER_USABLE
  -> OUTCOME_PENDING
  -> COMPLETED
  -> CONNECTION_UNAVAILABLE

OUTCOME_PENDING
  -> CHECKING_CURRENT_STATE

CONNECTION_UNAVAILABLE
  -> CHECKING_CURRENT_STATE

NO_LONGER_USABLE
  -> START_ALLOWED_RECOVERY_PATH
```

This is an illustrative presentation model, not the verification state machine on the server.

When transitioning states:

- Only accept responses matching the displayed transaction and version.
- Ignore stale responses that could pull the screen back to an earlier step.
- Clear busy state once a final outcome arrives.
- Do not keep a submit button active in a state the server has confirmed is no longer usable.
- Do not treat a disabled button as an access control measure.

If a response is grouped as “unable to continue”, the UI does not need to expose every internal reason. The server can still record technical causes in access-controlled observability data.

## 10. A complete progression

A user starts account recovery because they lost their password and no longer have their old phone. After selecting a system-permitted method, they receive a code but take time switching apps to read it.

The page warns that the code is about to expire. Upon returning, the local timer has reached zero, so the UI checks the status. The server indicates the code is no longer usable, while the transaction still permits requesting new evidence. The user receives instructions to get a new code; the transaction's maximum deadline is not automatically reset.

After verifying, the user enters a new password. That submission hits a network timeout. The UI states that the outcome is not yet confirmed, checks the operation's status, and receives confirmation that it completed. It does not blindly re-send the change and does not falsely report that the password was not saved.

The user is directed to sign in per system policy. Sessions needing revocation are handled on the server; the UI does not treat an expired recovery session as a full sign-in session.

A clear timeout experience helps users understand what expired, what remains unknown, and what safe action can be taken next.