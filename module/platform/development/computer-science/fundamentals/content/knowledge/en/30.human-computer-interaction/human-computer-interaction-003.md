# Feedback, Discoverability, and Action Consistency

## 1. Why Can a Correct Program Still Be Hard to Use?

In **Human–Computer Interaction (HCI)**, users do not directly observe algorithms, data structures, or in-memory state. They interact through the interface: buttons, input fields, menus, messages, keyboards, touch, audio, or assistive devices. Consequently, a properly programmed feature can still be judged "broken" if users do not know **what to do**, **whether the system registered their action**, or **what result just occurred**.

Imagine an ordering feature:

1. A shopper sees the `Place Order` button but does not know whether to fill in the address before or after clicking it.
2. They click the button, the UI does not change for several seconds, so they click three more times.
3. The screen abruptly navigates elsewhere without stating whether the order was created.
4. Going back, a similar button on another page is labeled `Confirm`, even though it performs the exact same action.

The system may be processing every received request correctly, yet the experience creates **uncertainty**, **duplicate actions**, and **misinterpretation errors**. Three foundational principles address this problem:

- **Feedback:** the interface informs users what happened or is happening after an action.
- **Discoverability:** users can recognize available actions and how to perform them.
- **Consistency:** similar actions, conventions, and responses behave predictably across parts of the product.

These three principles reinforce one another. If a button is hard to spot, users cannot begin. If a button accepts input without feedback, users do not know whether to wait. If the same action changes location, name, and rules on every page, users have to re-learn it.

### 1.1. From Goal to Action and Outcome Evaluation

A useful model for analyzing interaction is this cycle:

```mermaid
flowchart LR
    A["User's goal"] --> B["Recognize available actions"]
    B --> C["Choose and execute action"]
    C --> D["System processes and changes state"]
    D --> E["Interface reports outcome"]
    E --> F["User understands and evaluates"]
    F -->|"Goal not yet met"| B
```

**Discoverability** supports moving from goal to action selection. **Feedback** supports moving from state change to understanding the outcome. **Consistency** makes both steps familiar across subsequent uses.

Two gaps can be distinguished in interaction design:

- **Gulf of execution:** the user knows what they want but struggles to figure out which action achieves the goal.
- **Gulf of evaluation:** the user has acted but struggles to understand the new state and whether the goal was reached.

A good interface narrows both gaps by making actions visibly clear and providing easily interpretable feedback.

## 2. Feedback: The System Must Communicate Its State

Feedback is information helping users understand the effect of an action. It can be text, icons, button state changes, sound, haptics, progress bars, or updated data on screen. Yet a mere blink effect is rarely enough: users need to know whether the action was **received**, is **in progress**, **completed**, or **failed**.

### 2.1. Four Stages to Express

| State | What the User Needs to Know | Example on an Order Screen |
| --- | --- | --- |
| **Ready** | Which action can be taken? | Clear `Place Order` button when required information is valid. |
| **Received / processing** | Did the system receive the request, and should I wait? | `Submitting order...` with a loading indicator. |
| **Succeeded** | What is the exact result and next step? | `Order DH-1042 created`, with a link to view the order. |
| **Failed or needs correction** | What went wrong, which data needs fixing, or can I retry? | `Cannot save order because quantity exceeds stock`, pointing out the affected item. |

Simple state diagram:

```mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Processing: User clicks Place Order
    Processing --> Succeeded: Server confirms order created
    Processing --> Error: Request failed
    Error --> Processing: Retry when valid
    Succeeded --> [*]
```

Each state should present observable information while corresponding to actual application state. **Displaying "Order placed" immediately after sending a request does not prove the order was saved.** If the system processes asynchronously, express an accurate intermediate state such as `Received, verifying payment`, then update when confirmation arrives.

### 2.2. Feedback Must Be Timely Without Being Distracting

When clicking a button, users typically expect an immediate change: press effect, button state, processing label, or message. For longer operations, help them see that the software is still working.

| Situation | Appropriate Feedback |
| --- | --- |
| Nearly instant action, e.g., toggling a local option | On/off state changes directly with clear label and meaning. |
| Saving data over a network with brief delay | `Saving...` label or wait indicator near the button; then report outcome. |
| Uploading a large file with measurable progress | Display actual progress if available, alongside filename and status. |
| Long task without reliable percentage estimate | Indeterminate activity indicator and info on whether user can keep waiting or work elsewhere. |
| Background task completes | Relevant status notification without disrupting current work context. |

Common response-time thresholds in HCI literature can serve as **design guidelines**, though no single threshold suits every user, device, and network. Prioritize accurate, observable information and test under real usage conditions.

### 2.3. Progress Bars, Spinners, and Honest Percentages

If the system genuinely knows 6 MB out of 10 MB has transferred, a progress bar can show around 60% for **transfer progress**. However, 60% bytes uploaded **does not mean** server-side processing is 60% done. Label the stage clearly, such as `Uploading: 60%` and `Verifying file`.

If progress cannot be measured, use an indeterminate indicator instead of advancing a fake percentage to 99% and stalling. False feedback erodes trust, even if the UI looks lively.

### 2.4. Success Feedback Must Be Specific Enough

`Done!` is usually less helpful than `Shipping address saved`. The second sentence states **what was done** and confirms the exact object. For high-consequence actions, include verifiable details such as order ID, amount, timestamp, or a link to details, provided the system truly confirmed them.

Do not pop up a toast for every minor interaction. For example, when selecting a tab immediately swaps panel content, the updated content and active tab state are usually sufficient feedback. Too many notifications obscure content and train users to ignore critical alerts.

## 3. Error Handling and Helping Users Recover

An effective error message does more than say "an error occurred". It tells users **what went wrong**, **how it affects their current work**, and **what they can do next**.

| Uninformative Message | More Helpful Message | Why |
| --- | --- | --- |
| `Error 400` | `Phone number must have 10 digits.` | Identifies the field and how to fix it. |
| `Failed` | `Could not save address. Your entries are preserved; please try again.` | Explains impact and recovery path. |
| `Invalid` | `Delivery date must be tomorrow or later.` | States the business rule clearly. |
| `Retry` | `Could not reach the server. Check your connection and try again.` | Gives an actionable cause when supported by system evidence. |

Avoid exposing internal details such as stack traces, SQL queries, tokens, or server paths to end users. Technical details can be logged through secure diagnostic channels for operators.

### 3.1. Preventing Errors Before Handling Them

Good design typically combines:

- **Sensible constraints:** e.g., allowing date selection only within permitted bounds without hiding system requirements.
- **Timely input validation:** catching issues early without interrupting while the user is still typing.
- **Format examples:** showing `e.g., 0912345678` when format matters and matches the audience.
- **Preserving valid data:** when one field fails, avoid forcing users to re-fill the entire form.
- **Recoverability:** offering `Undo` when appropriate, or a path back without losing data.

For instance, if a user enters an expired promo code, report `Code SALE10 has expired`, keep the cart intact, and allow changing the code. Clearing the cart and showing only `Invalid` turns a small slip into a major burden.

### 3.2. Distinguishing Cancel, Undo, and Retry

- **Cancel:** stop an operation before completion, if the system genuinely supports it. Do not display `Cancelled` while server processing continues.
- **Undo:** restore the prior state after an operation completed, when business rules permit.
- **Retry:** attempt again after failure; for operations with side effects, the application must prevent duplicate records or double charges.

Actions like permanently deleting data, transferring money, or paying usually require **explicit confirmation of consequences** and server-side deduplication. Disabling the `Submit` button only covers part of UI behavior and does not replace transaction state control.

## 4. Discoverability: Making Available Actions Clear

**Discoverability** is how easily users can find available actions, especially on first encounter with a screen. In UI design, it relates closely to three distinct concepts:

- **Affordance:** the action possibilities an object genuinely offers in relation to the user, such as a button being clickable.
- **Signifier:** a cue indicating *where* and *how* to act: a `Search` label, an input border, an icon with a caption, or an arrow opening a menu.
- **Mapping:** an understandable relationship between a control and what it affects, such as a volume control placed right next to the audio content it adjusts.

In software, a rectangle that looks like a button but cannot be clicked is a **misleading signifier**. Conversely, a link that only appears on mouse hover may be a real action yet hard to discover for keyboard or touch users.

### 4.1. Clear Labels Beat Ambiguous Icons

Consider three buttons:

| Design | What Users Might Understand | What to Consider |
| --- | --- | --- |
| Three-dots icon only | More options exist, unclear which ones | Can suit overflow menus if cues and placement are familiar. |
| `Add` button | Unclear whether adding a product, address, or user | Include the object name: `Add address`. |
| `Save changes` button | Reasonably clear action and target | Use the same label on screens performing equivalent actions. |

Do not assume everyone interprets an icon identically. A trash can usually suggests deletion, but does not convey temporary trash vs. permanent deletion. When consequences matter, display a sufficiently specific label or explanation.

### 4.2. Ways to Improve Discoverability

1. **Prioritize primary actions:** place key actions where they are easy to find, distinct from secondary actions, while keeping needed secondary actions reachable.
2. **Use goal-oriented labels:** `View order history` is more predictable than `Details` out of context.
3. **Create information hierarchy:** headings, field groups, and ordering that match the workflow users expect.
4. **Show available choices:** menus, tabs, links, filters, and inputs with clear interactive cues.
5. **Reflect understandable constraints:** if a button is not yet usable, indicate missing conditions near the action.
6. **Allow progressive disclosure:** advanced options can open on demand, but common tasks should not be buried under too many layers.

**Discoverable does not mean every action must be visible simultaneously.** A crowded interface can prevent users from finding what they need. Design balances visibility, priority, complexity, and usage frequency.

### 4.3. Do Not Mistake "Disabled" for User Guidance

A dimmed `Continue` button with no explanation can leave users puzzled as to why they cannot proceed. Approaches include:

- Place required-field rules next to the relevant fields and notify what is missing when appropriate.
- If using `disabled`, keep the reason somewhere readable by both keyboard users and assistive technologies.
- When the action validates a form, leaving the button enabled and pointing out specific errors is often more helpful than disabling it upfront.

No single rule fits every case: verify with real tasks and target users. Standard HTML disabled buttons usually cannot receive Tab focus, so reasons must not live exclusively inside a tooltip on the disabled button itself.

## 5. Designing Predictable Navigation and Next Steps

In a multi-screen product, users need to know:

- **Where am I?** Headings, position in a flow, breadcrumbs where appropriate.
- **Where can I go?** Menus, tabs, next/back buttons, clear options.
- **What did I just do?** Selected highlights, state changes, saved results.
- **What do I do next?** Primary action, next step, or error resolution path.

For instance, an account signup flow has three steps: `Personal Info → Verification → Finish`. A step indicator should show **the current step** and whether users can go back while keeping entered data. If a step is locked, explain the prerequisite to unlock it.

### 5.1. Distinguishing Links and Buttons

- **Links** are generally for **navigating to another resource or page**, such as `View order details`.
- **Buttons** are generally for **performing an action**, such as `Save changes`, `Clear filters`, or `Open dialog`.

In HTML, using `<a href="...">` for navigation and `<button>` for actions gives keyboard users, assistive technologies, and browsers predictable behavior. Styling a `<div>` as a fake button without handling focus, Enter/Space keys, accessible name, and states harms both discoverability and consistency.

### 5.2. State Indicators Aid Self-Orientation

The currently active tab, applied filters, cart item count, and read/unread indicators are examples of **state indicators**. They help because users do not have to remember actions taken on previous screens.

However, avoid conveying information solely through color. A red dot with no name or description can be unclear to color-vision-deficient users or screen reader users. Add text like `3 unread notifications` and ensure the information is exposed to assistive technologies.

## 6. Consistency: Reducing Re-Learning Costs

**Consistency** helps users form a **mental model**: once they learn how one control works, they can predict how similar controls behave elsewhere.

### 6.1. Three Scopes of Consistency

| Scope | What Should Be Consistent | Example |
| --- | --- | --- |
| **Within the same screen** | Naming, layout, error presentation, step order | Required fields share consistent label and error conventions. |
| **Across screens in the product** | Navigation, primary actions, icons, loading states, terminology | `Save changes` behaves the same way in profile and settings. |
| **With platform and domain conventions** | Familiar shortcuts, button behavior, modal open/close, selection patterns | Tab moves focus, Enter activates appropriate controls; links open pages. |

A red button meaning `Delete` on page A while meaning `Save` on page B is error-prone. Likewise, if `Cancel` on one screen closes a dialog without altering data, another screen should not use `Cancel` to silently discard a draft.

### 6.2. Language Consistency

Pick one term for the same concept and use it throughout. For example:

| Inconsistent | Unified | Reason |
| --- | --- | --- |
| `Cart` / `Basket` / `Shopping List` | `Cart` if that is the chosen product term | Eliminates guessing whether they refer to the same object. |
| `Save` / `Update` / `Confirm` used interchangeably for one action | `Save changes` for the same write operation | Users know the exact effect. |
| `Success!` in one place, silent in another | Feedback rules scaled by importance | Experience becomes predictable and verifiable. |

Consistency does not mean rigidly **using one word for every action**. `Pay now` must differ from `Save cart` because their consequences differ. The goal is: **similar actions respond similarly; actions with different meanings are clearly distinguished**.

### 6.3. Layout and Interaction Consistency

Comparable regions should share similar structure: heading, content, primary action, secondary action, status message. When using a design system, teams can provide shared components:

- `PrimaryButton` with uniform sizing, focus, loading, and disabled states.
- `FormField` with label, format hint, error region, and assistive-technology associations.
- `StatusMessage` with consistent presentation for success, warning, and error.
- `Dialog` with clear heading, focus handling, close button, Escape behavior, and confirmation rules.

Shared components reduce visual drift, yet **do not guarantee a good experience by themselves**. For instance, making every delete button red is insufficient if one screen deletes temporarily while another deletes permanently without explanation.

### 6.4. When Should Something Be Different?

Sometimes an established pattern should be broken because **consequences or context genuinely differ**: permanently deleting an account deserves stronger signals than closing a menu; changing admin permissions may warrant an extra verification step. Differences should have a clear rationale and remain consistent across actions of comparable risk.

## 7. Combining All Three Principles in an Ordering Flow

Consider an order confirmation screen showing: two items, total 216,000 VND, delivery address, and a test payment option.

| Moment | Discoverability | Feedback | Consistency |
| --- | --- | --- | --- |
| Before clicking | Prominent `Place Order` button; clear terms and total | Displays selected items and stock availability | Button label, placement, and currency format match prior steps |
| On click | User sees primary action was triggered | `Creating order...`, prevents duplicate UI clicks | Loading pattern matches other submit actions |
| On success | `View order` button easy to find | Order ID, confirmed status, saved details | Uses same order status definitions as purchase history |
| On stock error | Pinpoints item and how to adjust quantity | `Only 1 unit left for Product A` | Errors follow global form validation rules |
| On connection loss | Options to check status or safely retry | `Order status not yet confirmed. Check your orders before placing again.` | Network-error rules consistent across side-effect transactions |

### 7.1. Hard Error: User Does Not Know Whether Server Processed the Request

Suppose the client sends an order-creation request, the server records the order, and the connection drops before the client gets the response. If the UI says `Order failed` and automatically retries, the user could end up with two orders.

Here HCI **ties tightly to system architecture**:

1. The interface expresses uncertainty: `Order status could not be confirmed`.
2. The app can check status via a request ID or order lookup if the protocol supports it.
3. The API should enforce appropriate deduplication, such as an **idempotency key** for order creation.
4. Only display `Order created` when reliable evidence exists; show clear next steps.

**Truthful feedback must be grounded in actual state**, not merely a button animation. Backend controls and frontend messaging must align.

### 7.2. Preventing Double-Clicks While Keeping Recovery Intact

When sending a request, temporarily disabling the submit button or switching it to `Processing...` helps prevent double-clicks. When a retryable failure occurs, the button must become usable again. Keeping entered inputs prevents forcing users to type everything over.

For complex tasks, consider whether users may cancel, navigate away, or leave work running in the background. The interface must not promise `Cancelled successfully` unless stopping server processing is confirmed.

## 8. Accessibility Is Part of Feedback and Discoverability

An interface may be clear with a mouse on a large monitor yet hard to use for keyboard-only users, people with low vision, or assistive-technology users. Thus, all three principles must be tested across **multiple interaction modes**, not just on screenshots.

### 8.1. Keyboard-Usable Interaction Cues

Proper HTML elements carry built-in semantics:

```html
<label for="email">Email address</label>
<input id="email" name="email" type="email" autocomplete="email">

<button type="submit">Save changes</button>
<a href="/orders">View orders</a>
```

Here, label binds to input, button represents an action, and link represents navigation. Browsers normally supply keyboard support and screen-reader semantics from these elements. Maintain a **visible focus indicator** and logical focus order; never remove outlines without replacing them with an equal or better indicator.

### 8.2. Feedback Without Relying on Color Alone

A field with a red border when invalid needs accompanying text like `Email must contain an @ character`, programmatically linked to the field. Similarly, success states need text or an accessible name alongside color/icons.

Illustrative semantic snippet:

```html
<label for="phone">Phone number</label>
<input id="phone" aria-invalid="true" aria-describedby="phone-error">
<p id="phone-error">Phone number must have 10 digits.</p>
```

This illustrates **a static error state**. In a real application, `aria-invalid` and the error message must update dynamically based on validation rather than staying `true`. Do not rely on ARIA to replace basic HTML validation and labels.

### 8.3. Dynamic Status Announcements

If `Saving` and `Saved` text updates via JavaScript without reloading the page, screen reader users need a way to hear the update. A suitable live region can be:

```html
<p id="save-status" role="status" aria-live="polite"></p>
```

The app then updates this region's `textContent` as state changes. `role="status"` fits non-urgent updates; for severe errors needing immediate attention, consider another notification mechanism and focus management. Do not use `role="alert"` for every minor change, as excessive alerts are disruptive. Actual announcement behavior must be verified with target screen readers and browsers.

### 8.4. Touch-Screen Discoverability

Hover only exists for certain input devices. If `Delete` or `Edit` buttons appear only on mouse hover, touch or keyboard users may never discover them. Ensure controls remain discoverable and activatable; if swipe gestures are used, provide a clear alternative when appropriate.

## 9. Implementation Example: Save Button With Feedback and Recovery

The HTML/JavaScript example below simulates saving settings. It demonstrates:

- Understandable action labels and a labeled group of options.
- Feedback on start, success, and error.
- Preventing duplicate submissions while processing.
- A `role="status"` live region to announce changes.
- Preserving user selections on failure so they can retry.

**Note:** This is a local simulation; `simulateSave` does not write to a database or send HTTP requests. The interface only reports the simulated outcome. In a real product, replace this with an API call and report success based on genuine server confirmation.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Save feedback example</title>
</head>
<body>
  <h1>Notification settings</h1>

  <form id="settings-form">
    <fieldset id="settings-fields">
      <legend>Preferences</legend>

      <label>
        <input type="checkbox" id="notifications" checked>
        Receive order notifications
      </label>

      <p>
        <label>
          <input type="checkbox" id="simulate-error">
          Simulate network error to test the interface
        </label>
      </p>

      <button type="submit" id="save-button">Save settings</button>
    </fieldset>
  </form>

  <p id="save-status" role="status" aria-live="polite"></p>

  <script>
    const form = document.getElementById("settings-form");
    const fields = document.getElementById("settings-fields");
    const status = document.getElementById("save-status");
    let saving = false;

    async function simulateSave(shouldFail) {
      await new Promise(resolve => setTimeout(resolve, 700));
      if (shouldFail) throw new Error("Simulated connection loss");
    }

    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      if (saving) return;

      // Capture form values at the moment Save is clicked.
      const receiveNotifications =
        document.getElementById("notifications").checked;
      const shouldFail = document.getElementById("simulate-error").checked;
      saving = true;
      fields.disabled = true;
      status.textContent = "Simulating saving settings...";

      try {
        await simulateSave(shouldFail);
        status.textContent = receiveNotifications
          ? "Simulated save succeeded: notifications enabled."
          : "Simulated save succeeded: notifications disabled.";
      } catch (error) {
        status.textContent =
          "Simulated save failed. Your selections are preserved; please try again.";
      } finally {
        fields.disabled = false;
        saving = false;
      }
    });
  </script>
</body>
</html>
```

### 9.1. Analyzing the Example Across the Three Principles

| Principle | Detail in Example | Significance |
| --- | --- | --- |
| Feedback | `Simulating saving...`, success/error messages | Users know which stage the system is in. |
| Discoverability | `Save settings`, checkbox labels, `Preferences` group | Purpose of every control is clearly communicated. |
| Consistency | Same submit button, same status region for every save | Repeated actions follow predictable conventions. |
| Error recovery | `finally` re-enables controls; selections preserved | Users can edit or retry without re-entering. |
| Accessibility | `button`, `label`, `fieldset`, `role="status"` | Semantic support for keyboards and assistive technologies. |

### 9.2. Limitations to Address in a Real System

In production applications, more cases must be designed:

1. **API save confirmation:** report success only when the server returns reliable status and data was handled per protocol.
2. **Edits made during submission:** e.g., locking the input group while submitting; complex forms may need a strategy tracking saved state vs. dirty edits.
3. **Messages not vanishing too quickly:** users need sufficient reading time, especially when using assistive devices.
4. **Post-submit focus:** disabling the entire `fieldset` temporarily makes controls non-interactive; check focus placement, especially for keyboard-only users. Another design keeps inputs active and tracks data versions.
5. **Handling timeouts and uncertain states:** if an API call has side effects, do not automatically assert failure just because the client received no response.
6. **Testing browsers, devices, and languages:** verify controls fit small screens, remain readable, stay operable, and respond accurately.

## 10. State Consistency in Asynchronous Applications

In networked programs, an action does not always complete instantaneously. UI feedback must be designed alongside state logic, data handling, and recoverability.

### 10.1. Minimal State Transition Table

| App State | Submit Button | Message | Allowed Transitions |
| --- | --- | --- | --- |
| `idle` | Clickable | Data entry guidance | `loading` |
| `loading` | Temporarily prevents duplicate sends | `Processing...` | `success`, `error`, or unknown state |
| `success` | Navigate/view result as needed | `Completed...` with confirmed details | Ready to continue a new task |
| `error` | Retryable when safe | Error message and recovery path | `loading` on retry |

This design avoids inconsistencies such as **the button still saying `Saving...` while text underneath reads `Saved`**. When multiple UI areas share state, derive them from a single source of truth instead of letting each component guess.

### 10.2. Optimistic UI

Sometimes the UI updates immediately before server confirmation, such as marking a post as "liked" so the action feels fast. This is **optimistic UI**, useful when success probability is high, the action is reversible, and consequences are low.

Yet if the server rejects it, the UI must **restore prior state and explain**, or switch to an appropriate pending state. For money transfers, payment confirmations, or critical deletions, assuming success early can cause serious confusion.

### 10.3. Out-of-Order Responses Across Multiple Requests

For example, a user types `ca`, then rapidly types `cam`. The search request for `ca` might finish *after* the request for `cam`. If the UI always displays whichever response arrives last, stale results overwrite current ones.

A sound design determines which result **still matches the current state**. It can use request IDs, version numbers, or cancel obsolete requests if the API supports it. From an HCI perspective, users must see results matching the displayed query; otherwise feedback feels inconsistent even when every API call returns valid data.

## 11. Evaluating the Three Principles Through User Research

You cannot validate that a button is "easy to spot" by designer intuition alone. Use **concrete tasks** with appropriate participants, observe actual behavior, and record verifiable metrics.

### 11.1. Sample Usability Test Plan

Have participants perform three tasks on a prototype or test environment:

1. Find how to change the shipping address of an unprocessed order.
2. Save notification settings and determine whether the action succeeded.
3. Fix a missing field during checkout and continue without re-entering everything.

Do not ask only `Do you like the interface?`. Observe **where users look for the first action**, **whether they click repeatedly**, **whether they understand outcome messages**, and **whether they accurately predict what happens when navigating**.

### 11.2. Observation Metrics

| Metric | How to Collect | Relevance |
| --- | --- | --- |
| **Task completion rate** | Participants reaching the goal per preset criteria / total tested | Overall interaction effectiveness |
| **Time to find primary action** | From screen view until spotting the right control | Discoverability |
| **Wrong actions / duplicate clicks** | Log misclicks, backtracks, duplicate requests | Feedback and signifier clarity |
| **State comprehension** | Ask post-action: `Was it saved? Why do you think so?` | Feedback and gulf of evaluation |
| **Cross-screen predictability** | After learning page A, can users find the right method on page B? | Consistency |
| **Assistance needed** | Record times facilitator had to intervene | Self-discoverability of the flow |
| **Self-reported confidence & ease** | Post-task questions paired with real observation | Adds subjective perspective |

Metrics require **consistent definitions**. For instance, `task completion` does not mean clicking a button; it requires confirming the correct end state. For saving settings, a failed attempt where the user spots the error and recovers successfully can be scored according to a pre-defined rubric.

### 11.3. Before-and-After Design Comparison Example

Suppose two UI prototypes are tested with suitable user groups on the same task. **Hypothetical** data:

| Criterion | Interface A | Interface B |
| --- | ---: | ---: |
| Number of test participants | 10 | 10 |
| Found save button without guidance | 6 | 9 |
| Knew exact status after clicking | 5 | 9 |
| Clicked submit multiple times due to missing feedback | 4 | 1 |

These figures suggest B may be easier to use in the test, yet **a small sample alone does not prove** improvement across all users. Consider recruitment, task difficulty, testing order, usage context, and qualitative issues encountered. When results remain inconclusive, test further on representative groups or cross-check live usage data.

### 11.4. Accessibility Testing

Alongside mouse observation, test:

- Keyboard-only navigation: Tab, Shift+Tab, Enter, Space, and going back.
- Contrast, zoom, and small-screen layout.
- Accessible names of buttons/inputs and error-to-field associations.
- Whether screen readers announce status updates properly.
- Alternatives for actions depending on hover, color, swipe, or drag-and-drop.

Automated checks catch some technical violations, but manual evaluation of real behavior and user understanding remains essential.

## 12. Common Design Mistakes

| Issue | Consequence | Improvement |
| --- | --- | --- |
| Submit button gives no feedback during slow requests | Users click repeatedly, unsure system received request | Display waiting state and appropriately limit duplicate sends. |
| Toast says `Success!` before data is confirmed | Causes misunderstanding, erodes trust | Tie feedback to true state and concrete results. |
| Unlabeled icons for infrequent tasks | Users do not know what the button does | Use clear labels or contextual explanations. |
| Pages use different terms for the same action | Users must re-learn terminology | Standardize vocabulary via design system and content guidelines. |
| Indicating errors solely with a red border | Users may miss or misunderstand the issue | Include specific text messages linked to the field. |
| Indefinite spinner only | Users do not know whether to wait or retry | Add status text, timeout/recovery options, and progress when available. |
| Dangerous actions placed next to primary actions without distinction | Increases risk of accidental clicks | Differentiate consequences, labels, placement, and add confirmation if needed. |
| Disabled button with no explanation | Users do not know what condition is missing | State requirements clearly and show how to resolve. |
| Same state displayed differently across components | Users receive contradictory signals | Use a unified state source and clear transition rules. |
| Designed only for mouse and desktop | Touch/keyboard users struggle to find actions | Test across input methods and screen sizes. |

A **visually attractive** interface is not automatically easy to use; what must be evaluated is whether users accomplish their work with acceptable effort, confusion, and error rates.

## 13. Iterative Design and Improvement Process

A practical workflow for improving an existing screen:

1. **Identify tasks and users:** who is doing what, under what conditions, and what defines success?
2. **List actions and states:** which actions can users start, and what success, error, or waiting outcomes follow each?
3. **Sketch interaction cues:** button names, positions, labels, hints, and required preconditions.
4. **Define feedback:** what appears immediately upon action, while waiting, and once an outcome arrives?
5. **Check consistency:** compare terms, navigation, shortcuts, form structure, and state displays with the rest of the product.
6. **Review errors and recovery:** invalid inputs, network drops, duplicate requests, unknown states, potential data loss.
7. **Test with users:** observe tasks, message comprehension, interaction errors, and differences across devices/accessibility.
8. **Fix and re-measure:** adjust based on evidence, verifying changes do not make other tasks harder.

For development teams, this requires coordination across design, frontend, backend, QA, and content writers. The UI needs **the truth about state** from backend components, and APIs should describe outcomes clearly enough for accurate UI feedback.

## 14. Practice Exercises

### Exercise 1 — Choose Honest Feedback

A file upload app has two stages: uploading 100 MB over the network and processing the file on the server. After all 100 MB is uploaded, the server needs an unknown amount of time to validate data. Should the UI keep showing a `99%` progress bar until completion? Propose better feedback.

**Hint:** Separate `Uploading: 100%` and `Validating file...`; use percentage progress only when backed by reliable data tied to a specific stage.

### Exercise 2 — Spot Poor Discoverability

A settings screen shows only a gear icon in one corner. Users must hover over it to reveal an `Export data` button. Identify at least two risks and suggest improvements.

**Hint:** Hard to discover, unsuitable for touch and keyboard users. Place `Export data` inside a clearly labeled menu, reveal on focus, and support keyboard activation.

### Exercise 3 — Audit Consistency

On the profile page, `Save` persists data and shows `Saved`. On the address page, `Confirm` also persists data but closes the page immediately with no result message. If both actions share the same goal, what would you standardize?

**Hint:** Functional naming, loading state, success/error notifications, data preservation, and post-save behavior.

### Exercise 4 — Handle Duplicate Submission Errors

A user clicks `Place Order`, the client loses connectivity, yet the server may have created the order. If the user clicks again, what is the risk? Propose both UI and server-side solutions.

**Hint:** Two orders may be created. The UI reports an unconfirmed status and lets users check results; the backend needs deduplication mechanisms such as idempotency keys where appropriate.

### Exercise 5 — Spot Unhelpful Messages

Rewrite the two messages below so users know how to recover:

```text
Error 422
Operation failed
```

**Hint:** Add context. For example, if a phone number is invalid, write `Phone number must have 10 digits`. If saving failed due to network, write `Could not save right now. Your entries are preserved; please try again` when data is genuinely kept.

### Exercise 6 — Design a User Test

You want to know whether renaming a button from `Next` to `Confirm order` helps users understand consequences more clearly. Propose one test task, two metrics, and one post-action evaluation question.

**Hint:** Show users the screen prior to confirmation and ask them to describe what will happen if clicked; measure accurate predictions and unassisted completions; ask `After clicking the button, do you expect the order to be created or only to move to another step?`.

### Exercise 7 — Accessibility Evaluation

An input lacks a label, its border turns red on error, the submit button shows no focus state, and a `Saved` message appears via JavaScript without being announced. Propose fixes for each issue.

**Hint:** Associate a `label` with the input, provide text error messages, keep visible focus indicators, and use an appropriate live region for dynamic updates; re-test using keyboard and screen reader.

## 15. Summary

**Discoverability** tells users *what they can do*; **feedback** tells them *what is happening and what happened*; **consistency** helps them *predict how the system will behave* based on prior experience. These three principles complement one another throughout an interaction sequence: finding the right action, performing it, receiving signals, understanding the outcome, and continuing or recovering.

When building software, treat interface information as part of correctness: labels must accurately describe actions, feedback must reflect real state, screens must follow learnable conventions, and users must have recovery paths when errors occur. Combining clear state modeling, semantic HTML elements, user testing, and observation of real errors turns a technical feature into an understandable, controllable, and reliable experience.
