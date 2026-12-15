# Timeout announcement — Time-limit notifications during account recovery

## 1. Expiration notices must help users continue their task

When forgetting a password or losing MFA, a passkey, or an authentication device, users often have to switch to email, a messaging app, a backup code vault, or another device. For users of screen readers, keyboards, switch controls, or input assistance tools, each context switch may require extra time.

**Timeout announcement** is how the UI notifies users of an active time limit, warns before that limit ends, and explains actions available afterward. A timer turning red is not enough: users who cannot see the screen must receive equivalent information, and users reading instructions must have an opportunity to act on the warning.

In account recovery, a good notice should answer four questions:

1. What is about to expire: verification code, link, verification step, or recovery session?
2. Approximately how much time does the user have left to act?
3. Can they request more time, request a new code, or switch to which method?
4. If it expires, which part of the work must be redone and what information is preserved?

The goal is to provide sufficient time and clear guidance while preserving the system's identity verification requirements, anti-abuse limits, and session controls.

## 2. Distinguishing types of time limits before writing messages

Different timers have different meanings. A generic label such as "Session expiring soon" easily misleads users into thinking their entire account or sign-in session is being closed.

| Limit | Meaning | Appropriate notice | Behavior to control |
|---|---|---|---|
| Verification code lifetime | Code is accepted only within a certain window | "Verification code is valid for about 2 minutes." | Server checks expiration and attempt count when receiving code |
| Recovery link lifetime | Link can only start or continue a specific action within the limit | "This link has expired. You can start a new request." | Do not restore token validity through UI actions |
| Inactivity limit | Recovery session ends if there is no system-recognized activity | "If you do not continue within 5 minutes, you will need to verify again." | Define clearly which activities count; polling does not automatically keep sessions alive |
| Absolute recovery session limit | Request ends at a fixed time even with ongoing activity | "This recovery request will end at 14:30, Vietnam time." | Activity or extension requests must not exceed policy |
| Resend cooldown | User must wait before requesting another send | "You can request a resend in 30 seconds." | Resend cooldown does not mean the current code has expired |
| Review or protection wait time | Risk check does not yet allow continuing | "You can check the result after the announced time." | Do not phrase as a deadline forcing users to rush |

Durations in this lesson only illustrate design. Actual durations must be determined by authenticator type, account risk, and user completion capability.

If multiple limits coexist, the UI must indicate the limit directly affecting the action. For example, if a code has 4 minutes left but the recovery session only has 1 minute left, displaying only "Code has 4 minutes left" is misleading. The server can return the step's effective expiration along with an appropriate reason for the UI to explain.

With passkeys or MFA, a separate challenge lifetime may also exist. An open recovery session does not imply an old challenge is still valid. After creating a new challenge, instructions must bind to the new challenge and avoid letting users continue interacting with the old request.

## 3. Understanding accessibility requirements without relaxing verification

### 3.1. Warnings are part of providing adequate time

WCAG 2.2, criterion **2.2.1 Timing Adjustable, Level A**, requires at least one appropriate option for content-imposed time limits: turn off the limit, adjust it before encountering the limit to at least 10 times the default, or allow extension. If using extension, warn beforehand, give at least 20 seconds to perform a simple action, and allow extending at least 10 times. Exceptions exist, including essential limits, real-time events, and limits longer than 20 hours. Some expiring authentication codes may qualify as essential; merely labeling something "for security" does not prove an exception on its own. [W3C: Timing Adjustable](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html)

Therefore, evaluate each timer in the recovery flow separately. A code's essential lifetime does not automatically justify a very short limit for a page where users read instructions. If a product chooses extension to meet the criterion, a single time addition is not automatically sufficient.

The 20-second warning threshold should also not become a general design target. Time to read the notice, find the button, navigate by keyboard, and wait for a network response all affect the ability to act. Design teams should choose earlier thresholds when the action involves multiple steps.

### 3.2. Announcements must be programmatically determinable

WCAG **4.1.3 Status Messages, Level AA**, addresses ensuring status messages that appear without changing context are perceived by assistive technologies via appropriate roles or attributes. That does not mean every tick of a timer must be spoken aloud. [W3C: Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

WCAG **2.2.6 Timeouts, Level AAA**, focuses on warning about inactivity periods that could cause data loss, unless data is preserved for more than 20 hours while the user is inactive. This is not a requirement to keep recovery tokens valid for over 20 hours. [W3C: Timeouts](https://www.w3.org/WAI/WCAG22/Understanding/timeouts.html)

An implementation with valid ARIA attributes still needs testing with screen readers and real interactions. DOM attributes alone do not prove users heard, understood, and had time to use the provided action.

## 4. Designing state-driven announcement sequences

An easy-to-follow flow can use the following states:

```mermaid
stateDiagram-v2
    [*] --> Active: Server confirms request is currently valid
    Active --> Warning: Little time remaining per estimate
    Warning --> Checking: User requests more time
    Active --> Checking: Need to re-confirm status
    Warning --> Checking: Local timer reaches 0 or page reopens
    Checking --> Active: Server confirms still valid or grants new window
    Checking --> Expired: Server confirms expired
    Checking --> Unavailable: Request already used or revoked
    Checking --> Completed: Server confirms recovery succeeded
    Expired --> [*]
    Unavailable --> [*]
    Completed --> [*]
```

`Checking` represents an inconclusive interval. A network error in this state must not be phrased as "Code has expired," nor allow continuing as if verification succeeded. When connectivity returns, the UI reconciles with the server.

### 4.1. At the start

Explain time limits before the user invests effort:

> The verification code is valid for about 5 minutes after it is generated. If you need a new code, select "Request resend." The system will tell you which code is still usable.

This static notice sits in the page's normal reading order. Do not rely on a live region pre-populated on page load as the sole way to provide initial information.

For inactivity limits, state clearly that it is **inactivity** time, rather than making users think they only have that much time for the entire process.

### 4.2. When nearing expiration

An illustrative policy might warn at 2 minutes, 1 minute, and an urgent threshold at 20 seconds remaining. There is no requirement to use these exact three thresholds. For a step lasting only 1 minute, redesign the warning thresholds accordingly.

| Situation | Illustrative wording | Accompanying action |
|---|---|---|
| Session eligible for extension | "Verification step has about 1 minute remaining. Select 'I need more time' if you want to continue." | Extend button is ready and keyboard-accessible |
| Code has fixed lifetime | "Current code has about 1 minute remaining. If the code expires, you can request a new one." | Clear guidance on how to get a new code per policy |
| Session ending soon and cannot be extended | "Recovery request has about 1 minute remaining. Afterward you will need to start a new request." | Restart link and info on preserved data |
| Unable to confirm limit | "Unable to update remaining time yet. Check your connection and try again." | Reconnect retry action without concluding expiration |

Every announcement must convey a complete thought. Reading only "20" or "A little left" fails to specify the subject and needed action.

### 4.3. Upon expiration

Once the server confirms expiration, the notice must persist long enough for users to re-read it:

> The verification code has expired. Select "Request new code" to continue. You will need to enter the new code sent to your selected recovery channel.

If all ability to continue the session is lost:

> The recovery session has ended. You need to start a new request and verify again. Your account password or authentication methods were not changed by this step.

Use the final sentence only when the server has confirmed that exact business state. If the response to a form submission was lost, the UI cannot yet know whether the change occurred; verify the outcome before emitting a definitive announcement.

Do not automatically redirect pages the instant a timer hits 0. Keep the notice, present a clear action, and handle navigation according to user choice or a pre-announced flow.

## 5. Using live regions, alerts, and focus in their proper roles

### 5.1. Separating the visual timer from the announcement channel

The timer can update every second so sighted users can estimate remaining time, while the announcement channel updates only on notable changes.

```html
<section aria-labelledby="recovery-title" lang="en">
  <h2 id="recovery-title">Verify recovery request</h2>

  <p id="timeout-help">
    Displayed time is an estimate. The system confirms validity
    when you continue. Extensions are only available when permitted for the request.
  </p>

  <p>
    Estimated time remaining:
    <span id="recovery-timer" role="timer" aria-live="off">--:--</span>
  </p>

  <p id="timeout-status" role="status" aria-atomic="true"></p>
  <p id="timeout-alert" role="alert" aria-atomic="true"></p>

  <button id="extend-time" type="button"
          aria-describedby="timeout-help" disabled>
    I need more time
  </button>
  <button id="restart-recovery" type="button" disabled>
    Start new request
  </button>
</section>
```

`role="status"` suits routine updates; `role="alert"` is for urgent information needing immediate attention. Do not place both roles on the same notice, and do not duplicate the same sentence across multiple spoken regions. Screen reader users can still navigate to the timer to read it on demand.

Dynamic announcement regions should exist before their content is updated. Warnings must appear as text and not rely solely on color, sound, or vibration. An urgent alert should not auto-dismiss after a few seconds. [W3C APG: Alert Pattern](https://www.w3.org/WAI/ARIA/apg/patterns/alert/)

If the user disables or lowers audio notifications, visual information and actions must still work. Do not use flashing or motion effects to create urgency.

### 5.2. Keeping focus stable

Routine warnings do not need to steal focus from the code input field. The user may be on the last character, listening to a field label, or using screen reader navigation commands. Unexpected focus shifts can make them lose their place and cost more time.

If a design genuinely requires a dialog demanding a decision, full keyboard behavior and dialog focus management must be implemented. Do not merely add `role="alertdialog"` to a block of text. The extend button needs a clear name; closing the dialog must not automatically be interpreted as agreeing to extend.

After the user actively starts a new request and the UI switches to another step, focus can move to the new heading or first appropriate field. That is an intentional context change, unlike hijacking focus at every timer threshold.

## 6. Illustrating a presentation layer without repeating every second

The following example only illustrates presenting state and deduplicating announcements. It does not validate tokens, call extension APIs, or replace server-side session handling.

The orchestration layer provides `state`, estimated remaining seconds, action display permissions, and `windowVersion`. `windowVersion` is a time-window version identifier issued by the server or mapped from server responses; it is not a secret and holds no authentication authority.

```javascript
const timer = document.querySelector('#recovery-timer');
const statusRegion = document.querySelector('#timeout-status');
const alertRegion = document.querySelector('#timeout-alert');
const extendButton = document.querySelector('#extend-time');
const restartButton = document.querySelector('#restart-recovery');

let currentVersion;
let lastMessageKey = '';
const announcedBands = new Set();

function announce(key, message, urgent = false) {
  if (key === lastMessageKey) return;
  statusRegion.textContent = urgent ? '' : message;
  alertRegion.textContent = urgent ? message : '';
  lastMessageKey = key;
}

function renderTimeout(model) {
  if (model.windowVersion !== currentVersion) {
    currentVersion = model.windowVersion;
    announcedBands.clear();
    lastMessageKey = '';
  }

  let state = model.state;
  const seconds = model.remainingSeconds;
  if (state === 'ACTIVE'
      && (!Number.isFinite(seconds) || seconds <= 0)) {
    // Local timer has no authority to conclude EXPIRED.
    state = 'CHECKING';
  }

  const active = state === 'ACTIVE';
  extendButton.disabled = !(active && model.canExtend);
  restartButton.disabled = !model.canRestart;

  if (!active) {
    timer.textContent = '--:--';
    const messages = {
      CHECKING: 'Confirming status. Please keep this page open.',
      UNKNOWN: 'Status not yet confirmed. Please check your connection.',
      EXPIRED: 'The request has expired. You need to start a new request.',
      CONSUMED: 'This request can no longer be used. Please check the result.',
      REVOKED: 'This request can no longer be used. Please review continuation instructions.',
      COMPLETED: 'Recovery step has completed.'
    };
    announce(
      state,
      messages[state] ?? messages.UNKNOWN,
      ['EXPIRED', 'CONSUMED', 'REVOKED'].includes(state)
    );
    return;
  }

  const rounded = Math.ceil(seconds);
  const minutes = Math.floor(rounded / 60);
  const remainder = String(rounded % 60).padStart(2, '0');
  timer.textContent = `${minutes}:${remainder}`;

  // When returning from a background tab, pick only the most relevant threshold.
  const band = seconds <= 20 ? 20
    : seconds <= 60 ? 60
    : seconds <= 120 ? 120
    : null;

  if (band === null) {
    announce('ACTIVE', 'Request is active. You can continue verification.');
    return;
  }

  if (announcedBands.has(band)) return;
  announcedBands.add(band);
  const action = model.canExtend
    ? 'Select "I need more time" if needed.'
    : 'If the request expires, follow the instructions to continue.';
  announce(
    `WARNING-${band}`,
    `Request has about ${Math.ceil(seconds)} seconds remaining. ${action}`,
    band === 20
  );
}
```

The caller must implement the remaining parts:

- Fetch status from the API of the exact recovery request; discard stale late responses using the corresponding version or sequence number.
- Calculate remaining seconds from the server timestamp and elapsed time, rather than subtracting one second on each callback.
- When the estimate reaches 0, confirm status or process the result of an in-flight submission; only use `EXPIRED` after the server's conclusion.
- On connection loss or API timeout, transition to `UNKNOWN` with an appropriate retry action.
- After the server accepts an extension, supply the new time window and announce "Time added" if appropriate; do not change the version simply due to page re-rendering.
- Bind event handlers to both buttons, show progress while submitting, and prevent duplicate submissions. Do not interpret browser-side `canExtend` as server-side permission to extend.
- Stop schedulers, abort unnecessary network requests, and remove listeners when leaving the step or completing.

The example uses one set of notices for the **request's effective lifetime**. If a product has separate timers for the code and the session, each notice needs a clear subject name and a coordination mechanism to prevent two warnings from talking over each other.

## 7. Server time and real-world browser scenarios

### 7.1. Do not use callback counts as a clock

`setInterval` is a schedule requesting code execution, not proof that exactly one second has passed. Browsers may throttle background tabs, devices may sleep, and users may change the system clock.

A response describing timing might look like:

```json
{
  "state": "ACTIVE",
  "serverNow": "2026-11-24T07:00:00Z",
  "effectiveExpiresAt": "2026-11-24T07:05:00Z",
  "windowVersion": "window-3",
  "canExtend": false,
  "canRestart": true
}
```

These fields are for display purposes. Tokens, verification codes, and identity-proof data do not need to appear in timing responses.

While the page is active, you can estimate:

```text
initial_budget = effectiveExpiresAt - serverNow
remaining_time ≈ initial_budget - elapsed_time
```

Response transmission latency must be considered. Starting measurement when sending the request and subtracting the full round-trip time is a conservative estimate, though it can make the UI report less time than actually remains. Starting measurement upon receiving the response without compensating for latency can make the UI report more time than actually remains. Neither should ever become the basis for accepting or rejecting a token.

Monotonic clocks like `performance.now()` help measure elapsed time while the page is running, though reconciliation with the server is still needed when the device wakes up or the page is restored. Do not assume counters on every operating system handle sleep states identically.

### 7.2. Background tabs, multiple tabs, and late responses

When a page returns from the background, do not replay all missed warnings one by one. If the current state has only a few seconds left, emit one announcement suited to the present, then confirm status if needed.

When a user opens multiple tabs, tab A may finish recovery while tab B still shows a timer. Tab B must accept the conclusion that the request was already used or revoked when contacting the server again. Syncing across tabs can update the UI sooner, but does not replace server-side checks and should not pass secret codes over UI sync channels.

Suppose a new extension response returns, and then an older status-check response arrives afterward. If the UI applies responses in arrival order without checking versions, the new expiration could be overwritten by the old one. Bind responses to the right request, version, and current state. A stale `ACTIVE` response must also never reopen a completed request.

### 7.3. Submissions occurring right near expiration

A user may click "Verify" before the timer hits 0, yet the request reaches the server after expiration. Policy must define the decision point and handle it consistently on the server; the UI does not treat the button click timestamp as proof.

Conversely, the server may have succeeded while the response returns slowly. Do not let a timer callback overwrite a success outcome with an expiration notice. Business results confirmed by the server must be reflected consistently in the UI.

## 8. Extending a session, issuing a new code, and re-verifying are distinct actions

### 8.1. Extending a recovery session

If policy permits extensions, the "I need more time" button sends an explicit request to the server. The server must re-evaluate state, absolute limits, extension count, and risk conditions. The expiration changes only after the server accepts.

Do not extend because a screen reader just read a warning, because a counter re-rendered, or because a background polling request ran. Those events do not prove the user is continuing verification.

An extension request also has no authority to skip identity verification steps. An attacker could keep the UI open or call the endpoint directly; permission to continue the flow must be checked on the server for each action.

### 8.2. Issuing a new code

Requesting a new code creates a different situation from extending a session. The system must explicitly decide whether the old code remains valid or is replaced, and announce that policy when appropriate. Do not silently reset the old code's timer and lead the user to believe that code was extended.

If policy dictates that only the newest code is usable, you can announce after code issuance is confirmed:

> You requested a new code. When you receive it, use the newest code; the previous code can no longer be used.

Use this sentence only when it matches actual behavior. A "request accepted for sending" response also does not mean the email or SMS has already been delivered to the user's device.

OWASP recommends that password reset codes or tokens have appropriate randomness, be protected, be single-use, and expire after a suitable period; recovery requests also need replay/spam protection and must avoid disclosing account existence. These principles still apply when providing accessible actions like requesting a new code. [OWASP: Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

### 8.3. Re-verifying or switching methods

When losing an MFA device or passkey, users may need an alternative recovery path that has been designed and risk-assessed. Expiration notices should guide them to that path when appropriate, instead of infinitely looping actions on a lost device.

Providing extra time does not substitute for identity evidence. Do not turn the "I need more time" option into permission to disable MFA, change the recovery address, or register a new passkey immediately. If manual support is needed, that workflow must still enforce clear proof requirements and action controls.

## 9. Preserving sufficient context while avoiding leaks through announcements

Users should not have to re-read all instructions just because a code expired. You can preserve language selection, the instruction step being viewed, or the method type they selected if that data complies with product policy.

Do not use preventing data loss as a reason to store new passwords, OTPs, backup codes, or tokens in `localStorage`, analytics drafts, or logs. Preserving context does not mean preserving the validity of expired verification evidence. For fields containing secrets, apply an appropriate clearing policy upon leaving the step, expiration, or completion.

Before channel control is proven, announcement variants and timing APIs can also become account enumeration channels. For instance, returning real expirations for an existing email while returning an immediate error for another exposes a difference even if the visible screen text is identical.

Therefore, notices for the initial request step should be consistent, such as:

> If the information matches, recovery instructions will be sent through your registered channel. You can request again after the displayed wait time.

Display more detailed status only when the recovery context permits it. Do not include full email addresses, phone numbers, verification codes, or tokens in live regions unnecessarily. Content spoken aloud can be overheard by people nearby.

Durations must also be clearly localized: "2 minutes" is easier to understand than "120000 ms." For an absolute timestamp, show the time zone; for an inactivity limit, state the inactivity condition explicitly. Avoid abbreviations that are hard for screen readers to pronounce.

## 10. Scenarios to verify during implementation

The following table describes test scenarios for a product implementing this lesson, not a claim that any specific UI already meets compliance.

| Scenario | Observable outcome required |
|---|---|
| Keyboard only | Can locate and activate extend or restart actions; warnings do not lose input position |
| Using a screen reader while entering code | Hears contextual warnings; does not hear counter spoken every second |
| Page already includes expiration info on load | Can find the info in normal reading order without relying on dynamic announcements |
| Warning arrives while listening to instructions | Can continue or re-read instructions; urgent level is not overused |
| Zoomed in or viewed on small screen | Notices and buttons do not cover input fields or fall outside accessible area |
| Tab backgrounded then reopened | Displays current status; does not replay old warning sequence |
| User changes device clock | Server still decides expiration; UI has a way to reconcile |
| Network lost while requesting more time | Does not announce extension success without confirmation; provides a way to re-check |
| Double click or out-of-order responses | Does not duplicate action; stale response does not overwrite new expiration |
| Code submitted near expiration | Notice reflects actual processing result, not inferred from button click time |
| Recovery completed in another tab | Remaining tab disallows reusing request and shows appropriate continuation notice |
| New code request rate-limited | Explains resend cooldown without confusing it with code lifetime |
| Session expires while typing | Stable notice, states restart steps, and handles secret fields per policy |
| Nonexistent account identifier | Announcements, API behavior, and timing info do not inadvertently reveal differences |

Automated tests can verify states, versions, and live region update counts. Real-world testing across supported screen reader, browser, and device combinations must be added; DOM inspection alone cannot verify the entire spoken experience.

If measuring effectiveness, you can track expiration counts, restart counts, extension request rates, and completion times per step. Do not record secrets in telemetry, and do not infer a user has a disability solely from UI usage behavior.

## 11. Common design mistakes

- **Changing color only or using a clock icon:** lacks text information and equivalent announcements for assistive technology.
- **Putting the entire countdown in an urgent announcement region:** continuously interrupts instructions and typing.
- **Opening a dialog at every milestone:** increases interaction steps, makes users lose position, and consumes remaining time.
- **Saying "extended" right after clicking the button:** UI reaches a conclusion before the server, leading to errors on network failure or rejection.
- **Auto-issuing new codes to avoid expiration:** can cause burst sends, replace the code the user is entering, and complicate abuse control.
- **Letting any background activity keep sessions alive:** renders inactivity limits meaningless and extends the attack window.
- **Using local expiration to conclude business failure:** can mask a change that the server already executed successfully.
- **Sending users back to the start of the flow without explanation:** loses context and causes repeated attempts with a lost authentication method.

Timeout notification design needs to connect three parts: the user understands what is happening, the UI provides accessible actions, and the server enforces expiration and verification conditions accurately. When these three align, users have a better chance of completing recovery without weakening account controls.
