# Progressive disclosure in the account recovery experience

## 1. What problem does progressive disclosure solve?

Users who have lost access to their account often do not immediately know which procedure they need to follow. They may have forgotten their password, lost their MFA device, no longer have a usable passkey, or lost access to the channel that receives codes. If the first screen presents every method, every error scenario, and the entire security policy, users have to read and sort through a large amount of information before they can begin.

**Progressive disclosure** is a way of presenting information and actions in layers: displaying what is needed to make a decision at the current moment, then revealing more detail when the user needs it or when the context has changed.

In account recovery, this principle helps answer three questions sequentially:

- What step am I on and what do I need to do right now?
- If I cannot complete this way, which path do I take next?
- What will the action I am about to confirm change on the account?

For example, at the identifier entry step, the user needs to know what information to enter and how to proceed. They do not yet need to read the entire guide on replacing MFA, revoking sessions, or registering a new passkey. That content becomes necessary in the corresponding branches and moments.

The goal is not to make every screen as short as possible. The goal is to reduce unnecessary reading and choices while still letting users see the information that affects their decisions.

## 2. Two ways to apply it and one critical boundary

There are two common ways to apply it:

| Application method | How it works | Example in recovery |
| --- | --- | --- |
| Expand additional information on the same screen | The user actively opens an explanation as needed | “Why do I need this verification step?” |
| Reveal progressively across steps | The next screen appears after an action or confirmed outcome | Display permitted recovery tasks after the server evaluates evidence |

Both approaches can coexist. A code-entry step can still have an expandable help section, while a new-password step only appears when the transaction is authorized to perform that task.

However, **collapsing content and restricting access are two different mechanisms**. A section hidden by CSS, the `hidden` attribute, or component state may still exist in the HTML, network payload, or client-side memory.

Therefore, do not send full phone numbers, lists of authenticators, or unauthorized tasks while relying on the UI to hide them. The server must only return data matching the view permissions of the current context and re-check authorization when receiving the next action.

## 3. Distinguishing essential information from supplemental information

Before placing content inside a collapsible area, determine whether the user must read it to complete the step in an informed way.

| Content | Appropriate presentation |
| --- | --- |
| Step heading and current input requirement | Display directly |
| Error blocking continuation | Display directly, tied to the relevant field or step |
| Consequences of replacing an authenticator | Display before confirming that task |
| Information about cooldown blocking resend | Display at the resend action |
| Path when access to the current method is lost | Clear cue or action on the screen |
| Explanation of terms or minor examples | Can be expandable |
| Troubleshooting instructions encountered by only some users | Can be expandable if it does not obscure the main exit path |
| Technical implementation details of the system | Do not include in the user flow if it does not help them decide |

Do not hide a notice like “Replacing MFA will make the old method unusable” under a vague link if that is the actual consequence of the action about to be confirmed. Likewise, do not force someone who no longer has their phone to open multiple layers of help just to find an alternative.

[GOV.UK Design System on the Details component](https://design-system.service.gov.uk/components/details/) recommends using expandable sections for information only some users need, while keeping information most users need readily visible.

## 4. Structuring the flow by the state the user needs to understand

An illustrative flow can be organized as follows. Specific methods and evidence must follow the product's recovery policy; the table does not assume every system supports every option.

| State | Primary content | Expandable content | What must not be inferred |
| --- | --- | --- | --- |
| Start | Enter identifier information and submit request | Explain accepted information | Account definitely exists |
| Request accepted | Guidance to check recovery channel per public response | How to find mail or troubleshoot missing notification | Requester already controls the account |
| Suitable verification context present | Show actions or methods permitted by the server | Explain each method | Any authentication factor can be replaced |
| Performing challenge | Enter code or provide required evidence | Format explanation, method-specific help | Passing one step satisfies all conditions |
| Authorized to recover one task | Perform only the granted task, with related consequences | Supplemental guidance when needed | Recovery authorization equals a full session |
| Completed | Actual result and next action | Guidance to review account security | All security incidents have been resolved |

On each screen, a consistent structure can be applied:

1. Heading describing what needs to be done.
2. A short instruction paragraph tied to the current state.
3. Required input field or choice.
4. Primary action and easily recognizable alternative path.
5. Supplemental explanation if there is a genuine need.

If branches vary in length, it is not necessary to write “Step 2/3”. An inaccurate total step count after a user switches methods easily creates the impression that the process is dragging out. Stage labels such as “Verification” and “Recovery” with honest progress descriptions can be used instead.

## 5. Timely disclosure must also match view permissions

At a public step, a notice like the following may be appropriate:

> If the information matches an eligible account, recovery instructions will be sent via the registered channel.

This message should not be accompanied by a data field indicating `accountExists`, a list of registered MFA methods, or a masked address that only appears when the account exists. Differences at the data layer can still leak what the wording is trying to keep private.

For password reset requests, the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) recommends consistent responses for existing and non-existent accounts, as well as avoiding timing differences that enable account enumeration. Generic wording is only one part of that behavior.

After appropriate evidence is provided, the server may allow a restricted context to view more information. The level disclosed depends on the evidence and purpose; do not assume that an entered identifier or opening a page is enough to view a list of contacts.

The illustrative public response contract below only demonstrates presentation structure:

```json
{
  "view": "CHECK_RECOVERY_CHANNEL",
  "messageKey": "recovery.request.received",
  "actions": [
    "OPEN_DELIVERY_HELP",
    "EDIT_IDENTIFIER",
    "OPEN_RECOVERY_OPTIONS"
  ]
}
```

These actions indicate what the UI can offer. They are not authorization grants and do not replace the server checking context when the user triggers them. “Open recovery options” at a public step can lead to general guidance rather than necessarily returning the account's private configuration.

## 6. Example: expandable help while exit paths remain clear

Suppose the user is on the screen to check their recovery channel. Troubleshooting instructions for an unarrived message are supplemental information; the path to edit the identifier and the path for losing access to the current channel need to be easy to see.

```html
<main aria-labelledby="recovery-title">
  <h1 id="recovery-title">Check your recovery channel</h1>

  <p>
    If the information matches an eligible account,
    instructions will be sent via your registered channel.
  </p>

  <p>
    Follow the service's instructions and do not share recovery codes
    with anyone else.
  </p>

  <p>
    <a href="/account-recovery/start">Edit entered information</a>
  </p>
  <p>
    <a href="/account-recovery/options">
      I no longer have access to my recovery channel
    </a>
  </p>

  <details>
    <summary>I have not received instructions</summary>
    <p>
      If you are checking email, also check your spam folder
      and verify the information you entered.
    </p>
    <p>
      If the service requires waiting before resending,
      follow the time displayed at the resend action.
    </p>
  </details>
</main>
```

The paths above illustrate navigation roles. Editing an identifier or switching methods in a real application needs to handle the corresponding transaction state on the server.

`details` and `summary` provide a built-in HTML structure to open and close supplemental content. There is no need to add another `button` inside `summary` just to perform the same toggle.

An expandable section must not contain a required error that must be fixed while remaining closed after a failed form submission. When content becomes essential in a new state, bring it to a visible area or open the containing region and guide the user to the issue.

## 7. When using a custom disclosure

If the design system requires a custom disclosure, the control must have clear semantics and state. With an HTML button, state can be expressed via `aria-expanded` and linked to the controlled region using `aria-controls`.

```html
<button
  type="button"
  id="recovery-help-toggle"
  aria-expanded="false"
  aria-controls="recovery-help-panel"
>
  Why is an additional verification step needed?
</button>

<div id="recovery-help-panel" hidden>
  <p>
    The service needs additional evidence before allowing changes
    to account access methods.
  </p>
</div>
```

```javascript
const helpToggle = document.getElementById('recovery-help-toggle');
const helpPanel = document.getElementById('recovery-help-panel');

function setRecoveryHelpExpanded(expanded) {
  if (!expanded && helpPanel.contains(document.activeElement)) {
    helpToggle.focus();
  }

  helpPanel.hidden = !expanded;
  helpToggle.setAttribute('aria-expanded', String(expanded));
}

helpToggle.addEventListener('click', () => {
  const isExpanded = helpToggle.getAttribute('aria-expanded') === 'true';
  setRecoveryHelpExpanded(!isExpanded);
});
```

According to [WAI-ARIA APG — Disclosure Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/), the expand/collapse control has a button role, supports activation with `Enter` and `Space`, and reflects state via `aria-expanded`. Using a native `button` provides that basic keyboard behavior out of the box.

When only opening an explanation, focus can usually stay on the button so the user can continue reading or press `Tab`. If transitioning completely to a new step, manage focus according to the navigation context. Do not pull focus away from an input box just because a help section was updated.

If a region about to close contains the focused element, move focus to an appropriate location before hiding it. Do not merely swap an arrow icon while forgetting to synchronize visibility state and accessibility state.

## 8. Routing branches without creating verification bypasses

An action like “Try another way” is very important for someone who lost a device. However, this action only opens a branch permitted by policy; it does not automatically lower the requirement to prove recovery eligibility.

For example, someone who can no longer use a passkey may be guided to try another registered device or a supported recovery option. It should not be assumed that losing one device always means losing all passkeys, nor should an alternative automatically be treated as sufficient for every account.

On the server side, revealing the next layer of information can be envisioned as follows:

```text
Receive user action
    ↓
Load recovery context and current state
    ↓
Check whether the action is valid in this state
    ↓
Evaluate evidence and policy conditions
    ↓
Perform state transition if permitted
    ↓
Return the exact data and actions the user is allowed to see next
```

Do not use a client flag such as `showResetForm=true` or `currentStep=4` to authorize password changes. A requester can alter the flag, call the endpoint directly, or replay an old request.

When switching methods, it must be clearly decided whether the previous challenge remains valid or is replaced, how rate limits are counted, and which evidence is retained. These are server state decisions; closing a panel does not automatically revoke a token, and opening another panel does not automatically generate new evidence.

Permissions to reset a password, replace MFA, revoke sessions, and add a passkey also need clear scopes. The UI should not group all tasks under a label named “Recovery complete” if the transaction is only authorized to perform one task.

## 9. Errors, waiting, and expiration also need timely disclosure

Progressive disclosure is most useful when the revealed content matches the problem currently occurring, rather than putting every foreseeable error on the screen from the start.

| Situation | Must display immediately | Expandable detail |
| --- | --- | --- |
| Missing required data | Field to fix and concise correction guidance | Format example if needed |
| Notification not yet received | Primary action and appropriate waiting state | Instructions to search mail or check device |
| Request is being processed | Confirm the system is processing, avoid duplicate submissions | Further explanation if there is significant delay |
| Code unusable | Safe message and path to retry or start over | Explanation of how to use the right type of code |
| Transaction expired | Clearly state cannot continue with the old transaction | How to start a new transaction |
| Needs further review | Acceptance status and actions the user can still take | Process explanation at an appropriate level |

Do not promise “almost done” if the support branch still requires manual review and has no definite timeframe. If there is a waiting period due to security policy, explain the next action the user can take; do not present a policy wait as a technical outage if that is not true.

Expiration times and resend availability times must be based on server state. Reopening the page or closing and reopening help must not refresh the true deadline of the challenge.

When an error involves secrets or account status, detailed content must still obey disclosure permissions. Do not let a “View error details” section reveal whether the account exists, which factors are registered, or internal risk evaluation mechanisms.

## 10. Going back, reloading, and continuing on another device

Users performing recovery often have to switch from the browser to an email app or to another device. The experience needs to distinguish presentation state from transaction state:

- Whether a help section is expanded or collapsed is presentation state.
- Whether a challenge has been verified, expired, or used is business/transaction state.
- Whether resetting the password or replacing MFA is permitted is an authorization decision within the transaction.

On reload, the server must re-determine the appropriate screen from the actual state. Do not restore authorization simply from the last step saved in `localStorage`. If presentation preferences are saved, avoid storing tokens, backup codes, or sensitive evidence alongside them.

When pressing back, the user can edit information or switch methods, but that action does not automatically reverse a used token or restore expired authorization. If changing the identifier makes the old context invalid, the UI needs to explain which step must be redone.

For a transaction completed in another tab, the current tab needs to handle the updated response from the server and navigate to the right state. Do not let a stale form keep asserting that the user is still allowed to use that challenge.

A good flow also does not force users to re-read every instruction they already understood just because they opened a help section. Keep exploring supplemental information independent from restarting the transaction, unless the user explicitly selects an action that changes the transaction.

## 11. Counterproductive ways of applying it

| Design | Why it causes difficulty | Better direction |
| --- | --- | --- |
| Showing all methods and policies on the first page | Users must sort through too much information themselves | Organize by current decision and state |
| Placing every paragraph inside an accordion | Users must open multiple places to understand basic steps | Keep essential content outside collapsible areas |
| Links labeled only “Learn more” | Hard to tell if the content solves their specific problem | Use descriptive labels like “I have not received a code” |
| Hiding the lost-device path inside multiple layers of help | Users get stuck on a method they cannot use | Show alternative paths prominently |
| Auto-sending OTP when opening a method | Exploration triggers unintended side effects | Separate viewing info from confirming send |
| Only hiding unauthorized forms with CSS | UI is treated as an authorization mechanism | Check data and actions on the server |
| Always moving focus to top of page when opening help | Users lose their reading or typing position | Manage focus according to the type of change |
| Hiding MFA replacement consequences in footnotes | Users do not understand the impact before confirming | Display consequences at the decision point |

Some choices may need more explanation, especially when a lost device or suspected account takeover is involved. Do not apply a rigid rule such as “each screen may only have one sentence” if doing so omits decision-critical information.

## 12. Applied scenario

A user forgot their password and no longer has the phone containing their MFA app. They still have access to a registered contact channel and have a previously saved backup code. The service must decide which combination of evidence satisfies policy; the UI only presents the permitted branches.

A suitable way to organize this is:

1. The first screen asks for the required identifier information, with a clear help path.
2. The public response guides the next step without confirming account configuration.
3. Once a suitable verification context exists, the UI shows the tasks and methods permitted by the server.
4. When the user indicates they lost their phone, the next branch explains the alternative evidence required by policy.
5. Long explanations about backup codes can be expandable; code input requirements and errors to fix always remain easily visible.
6. Before a change such as replacing MFA, the actual consequences are displayed directly so the user gives informed confirmation.
7. The final outcome clearly states which tasks completed and the next action, such as signing in again or reviewing devices per policy.

Designing progressive disclosure for account recovery needs to align three things: **what information the user needs right now, what information the current context is allowed to view, and what actions the server actually permits**. When those three align, the UI can be easier to understand while preserving verification boundaries and recovery authorization.