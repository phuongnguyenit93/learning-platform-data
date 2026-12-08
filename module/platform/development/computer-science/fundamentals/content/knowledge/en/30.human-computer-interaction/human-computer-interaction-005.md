# Designing Interactions for Keyboard and Assistive Modalities

## 1. Why Must We Design for Multiple Input Methods?

In Human–Computer Interaction (HCI), a good interface must allow users to accomplish their goals using interaction methods suited to their abilities, devices, and circumstances. Mice and touchscreens are only two modalities. Many people operate via keyboard, screen reader, voice control, switch devices, on-screen keyboards, or eye-tracking hardware.

For instance, on a learning platform, a user needs to open a lesson, move between content sections, answer quiz questions, view feedback, and return to the lesson list. If the "Submit" action only runs on mouse click, or if opening a dialog makes it impossible to exit via keyboard, the learning flow breaks. This issue also affects people with temporary injuries, laptop users without a mouse, and users who want fast keyboard workflows.

Accessible interaction design is also a computer science problem: the system receives **input events**, maintains **state**, moves **focus** across elements, and emits consistent **feedback**. Semantic HTML, the browser, the operating system, and accessibility APIs collaborate to solve this problem.

### Learning Objectives

After this lesson, learners can:

1. Explain the differences between keyboard operation, browser focus, and interaction through assistive technologies.
2. Select appropriate HTML elements and keyboard conventions for common interactions.
3. Manage focus order, component states, and change announcements when the UI updates dynamically.
4. Design usable alternatives for drag-and-drop, hover, and complex gestures.
5. Test a real functional flow without using a mouse.

## 2. Foundational Model: Events, Focus, and Semantics

### 2.1. The Keyboard Sends Events; Focus Determines the Target

When a user presses a key, the operating system and browser interpret the event and dispatch it to the active component. On a web page, **focus** identifies the element currently receiving keyboard input. For example, if focus is on a text input, character keys type into that field; if focus is on a button, **Enter** or **Space** activates the button by default.

Three concepts to distinguish:

| Concept | Question It Answers | Example |
| --- | --- | --- |
| **Keyboard focus** | Which element is currently receiving input? | The "Check answer" button has a focus outline |
| **Focus order** | When pressing **Tab**, where does the user go next? | Lesson link → answer option → submit button |
| **Accessible name, role, and state** | What does assistive technology understand the element to be and what state is it in? | "Save work, button"; "Selected, tab, 2 of 3" |

When the UI updates via JavaScript, visible content may change while focus stays on an old element. Designers must decide: keep focus in place, move it to new content, or return it to the element that opened the view. This decision must follow the user's task.

### 2.2. The Semantic Layer Is the Interface Between Code and Assistive Tech

Semantic HTML elements such as <code>&lt;button&gt;</code>, <code>&lt;a href&gt;</code>, <code>&lt;input&gt;</code>, and <code>&lt;select&gt;</code> come with built-in keyboard behavior and role information. The browser translates relevant details into the **accessibility tree** so screen readers and assistive tools can understand them.

~~~mermaid
flowchart LR
    A["Users and input devices"] --> B["Operating system"]
    B --> C["Browser / application"]
    C --> D["DOM, events, and focus"]
    C --> E["Accessibility tree"]
    E --> F["Screen readers and assistive technology"]
~~~

This diagram is a conceptual model: assistive technologies can also send control commands via the OS or accessibility APIs. Therefore, **handling keyboard events does not automatically make something accessible**. A custom-drawn button might respond to Enter yet still lack a name or role for assistive tools to recognize.

Some screen readers also offer a virtual cursor mode for browsing content. This reading cursor does not always match keyboard focus; pressing **Tab** should not be assumed as the only way screen reader users explore a page.

## 3. Core Design Principles

### 3.1. Every Important Function Must Be Operable by Keyboard

Each task needs a feasible keyboard workflow: reach, activate, edit, confirm, and cancel where appropriate. Avoid locking functionality exclusively behind hover, drag-and-drop, or swipe gestures. Interactions relying on continuous path input, such as freehand drawing, may need alternative methods achieving the same goal.

**Example:** Instead of forcing learners to drag answers into order, provide "Move up" and "Move down" buttons for each item. Keyboards, switch devices, and voice control can all activate those buttons.

### 3.2. No Keyboard Traps

Users must be able to enter and leave components predictably. When a dialog opens, focus should move into appropriate content inside the dialog; **Tab** and **Shift+Tab** circulate within the open dialog; there must be a clear way to close it—usually including **Escape**—and focus should return to a sensible place afterward. Never require an undocumented key sequence to escape.

### 3.3. Focus Has a Logical Order and Is Always Visible

Focus order should generally follow content structure and task flow. If CSS rearranges visual layout without changing DOM order, users may see focus "jump" around confusingly. Check focus order on both wide and narrow viewports.

Never remove focus outlines without providing an alternative. Focus indicators must be clearly visible against actual backgrounds, even when the UI has sticky headers, floating menus, or scrollable regions. For standard targets, relevant WCAG 2.2 criteria include **2.1.1 Keyboard**, **2.1.2 No Keyboard Trap**, **2.4.3 Focus Order**, **2.4.7 Focus Visible**, and **2.4.11 Focus Not Obscured (Minimum)**.

### 3.4. Use Proper Semantics Before Writing Key Handlers

Prefer:

- Links <code>&lt;a href="..."&gt;</code> when **navigating to an address/resource**.
- Buttons <code>&lt;button&gt;</code> when **performing an action**.
- Inputs and <code>&lt;label&gt;</code> when **collecting data**.
- <code>&lt;fieldset&gt;</code> and <code>&lt;legend&gt;</code> when **grouping options sharing one question**.
- The <code>&lt;dialog&gt;</code> element when a **true modal/dialog** is needed, paired with proper open/close controls.

Never use <code>&lt;div onclick="..."&gt;</code> to mimic a button when <code>&lt;button&gt;</code> works. A native HTML button already provides focus, keyboard activation, and an accessible role. Adding <code>role="button"</code> to a <code>&lt;div&gt;</code> supplies only partial semantics; developers still have to implement focus, Enter, Space, disabled states, and many other details manually.

### 3.5. Every Change Must Have Perceivable Feedback

Announcements like "Saved", "Correct answer", or "2 errors need fixing" must be reachable by users who cannot see the screen. For non-urgent feedback, you can update a <code>role="status"</code> region. For form errors, associate errors with their respective fields; when submitting a form with multiple errors, consider moving focus to an error summary with links to each field.

Do not move focus automatically after every minor update. Abrupt focus shifts disorient users who are reading or typing.

## 4. Common Keyboard Conventions

Not every component requires pressing **Tab** through every sub-item. Composite widgets such as tab lists, menus, and grids typically have **one entry point in the Tab order**, then use arrow keys for internal navigation.

| Component | Common Input and Control Pattern | Key Considerations |
| --- | --- | --- |
| Link | **Tab** to link, **Enter** to open | Use valid <code>href</code>; do not force Space to open links |
| Button | **Tab** to button, **Enter/Space** activates | Native HTML buttons include this behavior |
| Checkbox | **Tab** to box, **Space** toggles | Provide a clear descriptive label |
| Radio group | **Tab** into group; arrow keys typically move selection, **Space** selects depending on context | Use native radios and test in real browsers |
| Tab list | **Tab** to active tab; **←/→** switches tabs; **Home/End** usually go to first/last | Synchronize focus, <code>aria-selected</code>, and panels |
| Accordion | **Tab** to button heading; **Enter/Space** expands/collapses | Button reflects state via <code>aria-expanded</code> |
| Modal dialog | Focus enters on open; **Tab/Shift+Tab** cycles inside dialog; typically **Escape** closes | Include a visible close button and restore focus |
| Custom menu | Arrow keys move across items; **Enter/Space** chooses; **Escape** closes | Use menu patterns only for true interactive menus |

Key bindings can vary by platform or UI pattern. Follow native element conventions and established patterns in the **WAI-ARIA Authoring Practices Guide** rather than inventing surprising shortcuts.

### Focus and the tabindex Attribute

| Value | Meaning | When to Use |
| --- | --- | --- |
| Omitted | Browser decides based on element type | Default choice for links, buttons, inputs |
| <code>tabindex="0"</code> | Adds element to natural Tab order | Single entry point for a custom widget when genuinely needed |
| <code>tabindex="-1"</code> | Allows programmatic focus without adding a Tab stop | Headings after route change, focusable panels, or inactive tabs in a tablist |
| Positive integer | Manual Tab priority override | Avoid, as it breaks reading order and is hard to maintain |

**Do not intercept Tab with JavaScript** to simulate page navigation. Handle arrow keys only inside widgets following that keyboard convention, and call <code>preventDefault()</code> only when avoiding conflicting default browser behavior.

## 5. Example 1: A Multiple-Choice Quiz Usable Without a Mouse

Suppose a lesson asks: "Which data structure follows the FIFO principle?" A good design uses a radio group, a check button, and a feedback region. Semantic HTML lets the browser handle most keyboard mechanics.

~~~html
<a class="skip-link" href="#main">Skip navigation</a>

<main id="main" tabindex="-1">
  <h1>Knowledge check</h1>
  <form id="quiz">
    <fieldset>
      <legend>Which data structure follows the FIFO principle?</legend>
      <label>
        <input type="radio" name="answer" value="stack">
        Stack
      </label>
      <label>
        <input type="radio" name="answer" value="queue">
        Queue
      </label>
      <label>
        <input type="radio" name="answer" value="tree">
        Tree
      </label>
    </fieldset>

    <button type="submit">Check answer</button>
    <p id="feedback" role="status"></p>
  </form>
</main>

<script>
  const form = document.querySelector("#quiz");
  const feedback = document.querySelector("#feedback");

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const selected = form.querySelector('input[name="answer"]:checked');

    if (!selected) {
      feedback.textContent = "Please choose an answer before checking.";
      return;
    }

    feedback.textContent = selected.value === "queue"
      ? "Correct. A Queue removes the first element inserted."
      : "Not quite. Remember first-in, first-out.";
  });
</script>
~~~

To show clear focus, CSS like the following can be used:

~~~css
.skip-link {
  position: absolute;
  top: -5rem;
  left: 1rem;
  padding: 0.75rem;
  background: white;
  color: black;
  z-index: 100;
}

.skip-link:focus {
  top: 1rem;
}

:where(a, button, input, select, textarea):focus-visible {
  outline: 3px solid #1259c3;
  outline-offset: 3px;
}

html {
  scroll-padding-top: 5rem; /* Prevent fixed header from hiding focused content */
}
~~~

In this example, **Tab** reaches the option group and button, arrow keys change the selection inside the radio group via native browser behavior, and the submit button works with Enter/Space. The <code>role="status"</code> region notifies many screen readers when content updates. Outline colors and sizes must be tested against the real interface; this CSS is only a starting pattern.

**Key point:** Working interaction still needs meaningful names. Writing "Click here" instead of "Check answer" makes it hard for screen reader users browsing a list of buttons to tell what it does.

## 6. Example 2: Designing a Tab Group With a State Model

A tab group clearly illustrates how **data structures**, **state machines**, and HCI connect. At any moment, exactly one tab is selected; that tab is normally the **Tab** entry point from outside the group. When users press arrow keys, the application updates three coupled values together:

1. Which tab is selected (<code>aria-selected</code>).
2. Which tab sits in the Tab order (<code>tabIndex</code>).
3. Which content panel is visible (<code>hidden</code>).

This is the **roving tabindex** pattern. The example below uses **automatic activation**: moving focus with arrow keys also switches panels immediately. Use this only when panel content is already available and renders instantly; if each tab switch triggers a slow data fetch, consider manual activation via Enter/Space.

~~~html
<div id="lesson-tabs" role="tablist" aria-label="Lesson sections">
  <button id="tab-theory" type="button" role="tab"
          aria-selected="true" aria-controls="panel-theory" tabindex="0">
    Theory
  </button>
  <button id="tab-example" type="button" role="tab"
          aria-selected="false" aria-controls="panel-example" tabindex="-1">
    Examples
  </button>
  <button id="tab-practice" type="button" role="tab"
          aria-selected="false" aria-controls="panel-practice" tabindex="-1">
    Practice
  </button>
</div>

<section id="panel-theory" role="tabpanel"
         aria-labelledby="tab-theory" tabindex="0">
  <h2>Theory</h2>
  <p>Focus determines where keyboard input is received.</p>
</section>
<section id="panel-example" role="tabpanel"
         aria-labelledby="tab-example" tabindex="0" hidden>
  <h2>Examples</h2>
  <p>Tab moves across entry points on the page.</p>
</section>
<section id="panel-practice" role="tabpanel"
         aria-labelledby="tab-practice" tabindex="0" hidden>
  <h2>Practice</h2>
  <p>Try operating the page without a mouse.</p>
</section>

<script>
  const tabList = document.querySelector("#lesson-tabs");
  const tabs = [...tabList.querySelectorAll('[role="tab"]')];

  function activateTab(index) {
    tabs.forEach((tab, i) => {
      const selected = i === index;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;

      const panel = document.getElementById(
        tab.getAttribute("aria-controls")
      );
      panel.hidden = !selected;
    });
    tabs[index].focus();
  }

  tabList.addEventListener("keydown", (event) => {
    const current = tabs.indexOf(document.activeElement);
    if (current < 0) return;

    let next;
    if (event.key === "ArrowRight") {
      next = (current + 1) % tabs.length;
    } else if (event.key === "ArrowLeft") {
      next = (current - 1 + tabs.length) % tabs.length;
    } else if (event.key === "Home") {
      next = 0;
    } else if (event.key === "End") {
      next = tabs.length - 1;
    } else {
      return;
    }

    event.preventDefault();
    activateTab(next);
  });

  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => activateTab(i));
  });
</script>
~~~

This pattern assumes horizontal tabs. For vertical tabs, declare the proper orientation and handle **ArrowUp/ArrowDown**. In production apps, encapsulate this into a component, manage dynamic tab lists, and verify with screen readers. Do not apply <code>role="tab"</code> to arbitrary navigation link bars; when the goal is navigating to another page, standard links are usually more appropriate.

### 6.1. From an Algorithmic Perspective

Suppose there are <code>n</code> tabs with selected index <code>i</code>. Pressing right computes the new index as <code>(i + 1) mod n</code>; pressing left computes <code>(i - 1 + n) mod n</code>. This yields cyclic state transitions without out-of-bounds array access.

This illustrative code updates all <code>n</code> tabs/panels on each switch, costing **O(n)**. For small tab groups, that is simple and easy to verify. When building massive data tables or grids, consider localized focus and state updates to avoid redundant work. Regardless of optimization, these invariants must hold:

- Exactly one tab has <code>aria-selected="true"</code>.
- Exactly one tab in the group has <code>tabIndex=0</code>.
- The open panel matches the selected tab.
- Focus follows expected keyboard conventions.

## 7. Assistive Modalities and What Each Requires

| Modality | How Users Interact | Critical Design Requirements |
| --- | --- | --- |
| **Screen readers** | Listen to name, role, state; use browse commands and activation | Headings, labels, form relationships, reading order, and status announcements must be semantic |
| **Keyboards or on-screen keyboards** | Tab, arrow keys, Enter, Space, and shortcuts | Clear focus; no mouse required; never block text entry |
| **Switch control** | Sequential scanning then activating focused element | Reasonable number of stops, clear labels, no multi-key chords required |
| **Voice control** | Speak command names or control labels | Accessible name should contain the visible button text |
| **Eye tracking / alternative pointers** | Select targets via gaze or dwell time | Sufficient target size and spacing; avoid requiring pinpoint accuracy |
| **Screen magnification** | View a small slice of the page zoomed in | Focus never obscured, content not clipped, avoid requiring simultaneous 2D scrolling |

These modalities do not work identically. For example, voice control software recognizes a button by the visible "Submit" label; if the underlying accessible name is "Confirm 7", users struggle to invoke it by voice. Good UI patterns start from clear structure and labels rather than inventing custom shortcuts for every assistive device.

### 7.1. Keyboard Shortcuts: Useful Yet Conflict-Prone

Shortcuts can help learners jump quickly to search or quiz sections. However, single-character shortcuts like "S" can conflict with screen reader commands, typing in inputs, or browser shortcuts. If offering single-character shortcuts, provide a way to disable them, remap them, or restrict them to when a relevant component holds focus, matching WCAG 2.1.4.

Never attach a page-wide listener calling <code>preventDefault()</code> on all keys. When rich editors or input method editors (IMEs) such as Vietnamese keyboards are active, avoid triggering commands during composition events. The <code>aria-keyshortcuts</code> attribute documents shortcuts for assistive tech but **does not implement key behavior**.

### 7.2. Alternatives to Drag-and-Drop and Gestures

Suppose an exercise asks learners to order the steps of a search algorithm. Alongside drag-and-drop, provide actions:

1. Select a step via **Tab** or assistive selection commands.
2. Activate "Move this step up" or "Move this step down".
3. Afterward, keep focus on a sensible control and announce "Moved step 3 up to position 2".
4. Update visual order, DOM order, and accessibility structure consistently.

To avoid overwhelming users with chatter, announce only meaningful changes. Place feedback in a <code>role="status"</code> region; do not jump focus to the status message after every reorder.

## 8. Managing Focus in Real Task Flows

### 8.1. Opening and Closing Dialogs

When a learner clicks "View instructions", a dialog opens with options. On open, focus must move into appropriate dialog content or controls; on close, focus should return to the trigger button if it still exists. In modern web apps, the <code>&lt;dialog&gt;</code> element and <code>showModal()</code> leverage native browser modal handling.

~~~html
<button id="open-guide" type="button">View instructions</button>
<dialog id="guide" aria-labelledby="guide-title">
  <h2 id="guide-title">Exercise instructions</h2>
  <p>Use Tab to reach choices, then select the right answer.</p>
  <form method="dialog">
    <button type="submit">Close instructions</button>
  </form>
</dialog>

<script>
  const opener = document.querySelector("#open-guide");
  const guide = document.querySelector("#guide");

  opener.addEventListener("click", () => guide.showModal());
  guide.addEventListener("close", () => {
    if (opener.isConnected) opener.focus();
  });
</script>
~~~

In production, verify initial focus, **Escape** behavior, inertness of background elements, and what happens if the trigger button is removed during UI updates. Dialogs guarding critical actions should not dismiss accidentally if data would be lost; close/cancel options must remain explicit.

### 8.2. After Page Navigation or Dynamic Updates

In a single-page application (SPA), clicking "Next lesson" may swap main content without a full page reload. If focus stays on the old button or lands on a removed element, keyboard users lose track of where they are. A solid strategy is updating the document title and intentionally moving focus to the main heading (with <code>tabindex="-1"</code>) once new content renders.

Conversely, when users merely select an answer or expand an explanation, usually **keep focus** on the activated control. The general rule is: move focus when **task context changes**, and keep focus when only **local feedback** updates.

### 8.3. Form Errors and Announcements

If multiple fields are invalid, display an error summary at the top of the form, allow jumping to each invalid field, and link error text to inputs via <code>aria-describedby</code> or proper labeling. Never rely solely on red styling; users need to know where the error is, what went wrong, and how to fix it. When input is required, messages should help learners complete entry rather than just saying "Invalid data".

## 9. Common Implementation Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Attaching only <code>click</code> to a <code>&lt;div&gt;</code> | Cannot be reached or activated consistently via keyboard | Replace with <code>&lt;button&gt;</code> |
| Setting <code>outline: none</code> with no replacement | Users cannot see where focus is | Use <code>:focus-visible</code> with a clear outline |
| Assigning positive <code>tabindex</code> to many elements | Tab jumps out of content order | Arrange DOM logically; rely on natural Tab order |
| Adding <code>role="button"</code> as the only fix | Has role but lacks built-in activation behavior | Use native elements or implement complete keyboard semantics |
| Focus resets to top of page when closing modal | Users lose their place | Restore focus to the trigger button or sensible fallback |
| Content appears only on hover | Keyboard and touch users struggle to access it | Support focus/click and keep core info visible without hover |
| Showing only visual messages after submit | Screen readers may miss the result | Use semantic announcements matching urgency |
| Global single-key shortcuts | Interferes with typing or conflicts with assistive tools | Allow disabling/remapping or scope to focused component |

## 10. A Repeatable Testing Process

Mouse testing proves nothing about keyboard usability. Test **complete user flows**, not isolated buttons.

### 10.1. Test Scenario: Study a Lesson and Submit a Quiz

1. Load the page, set the mouse aside, and use only the keyboard. Press **Tab** to check "Skip navigation", lesson links, and main content; inspect focus visibility.
2. Press **Shift+Tab** to verify backward navigation; confirm no focusable element hides beneath fixed headers or overlays.
3. Open each content tab using **Enter/Space** or arrow keys as designed; verify the visible panel matches the announced selected tab.
4. Pick an answer in the radio group and submit with **Enter/Space**. Verify feedback is clear and focus does not jump unexpectedly.
5. Open the instructions dialog, navigate controls inside it, and close via button or **Escape** if supported; verify focus returns sensibly.
6. Test page zoom, narrow viewport widths, and items near the bottom of scroll containers; focus stays visible and content is not clipped into unusability.

Then re-run the flow using a **screen reader** paired with the keyboard. Check that it announces button names, question legends, radio/tab states, headings, and feedback accurately. Test with NVDA/JAWS on Windows or VoiceOver on macOS/iOS depending on target platforms; explicitly document browser and assistive-technology combinations tested.

### 10.2. Minimum Testing Matrix

| Test Area | Pass Condition |
| --- | --- |
| Functional reach | All essential actions can be reached and activated by keyboard |
| Navigation order | Focus follows a meaningful sequence forward and backward |
| Focus visibility | Focus indicator is clearly visible and never obscured |
| Composite widgets | Arrow keys, Enter, Space, Home/End, Escape match widget conventions |
| Name / role / state | Assistive tools announce all necessary semantics accurately |
| Dynamic updates | Status changes are perceivable; focus stays or moves purposefully |
| Alternatives | Drag-and-drop, hover, and gestures have non-pointer equivalents |
| Consistency | Behavior remains understandable across viewport sizes and input modes |

Automated tools catch missing labels, structural mistakes, or certain ARIA bugs, yet cannot verify complete focus order, keyboard patterns, navigation ergonomics, or feedback clarity. Manual testing is therefore mandatory for evaluating real experience.

## 11. Applied Exercise

**Scenario:** A learning page has three sections ("Theory", "Examples", "Practice"), a multiple-choice question, a hints dialog, and an exercise to order algorithm steps via drag-and-drop.

Design:

1. **Focus map:** List Tab stops in order from start to end, plus arrow-key rules inside the tab group.
2. **State table:** For each component, list possible states (e.g., selected/unselected tab, open/closed modal), transition triggers, and user feedback.
3. **Drag-and-drop alternative:** Provide reorder buttons and announce outcomes when moving a step.
4. **Test script:** Describe how to complete the lesson without a mouse; specify where focus should land after opening/closing the modal or changing sections.

**Self-evaluation criteria:** The task flow finishes via keyboard alone; no traps exist; users always know where focus is; name, role, and state carry proper semantics; assistive technologies receive needed information without disruption.

## 12. Key Takeaways and References

Designing interactions for keyboard and assistive modalities begins with **user goals**, then selects **semantic elements**, defines **focus and state rules**, and tests across **end-to-end task flows**. Concepts like events, state machines, DOM structure, and algorithmic complexity explain why components work correctly; real observation with users and assistive tools confirms they are genuinely usable.

Standards and pattern references:

- [W3C – Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): criteria for keyboard access, focus order, focus visibility, and name/role/state.
- [W3C – WAI-ARIA Authoring Practices Guide](https://www.w3.org/WAI/ARIA/apg/): keyboard and ARIA interaction patterns for tabs, accordions, dialogs, menus, grids, and more.
- [W3C – WAI Tutorials](https://www.w3.org/WAI/tutorials/): practical guides for semantics, form labels, page structure, and common UI components.
