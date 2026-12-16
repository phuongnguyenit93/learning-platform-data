# Designing Conditions for Accessibility via Keyboard or Assistive Technology

A feature is genuinely usable only when users can find, understand, and operate it using an appropriate input method. Users may navigate entirely by keyboard, rely on a screen reader, zoom content, enable high-contrast mode, use voice control, or combine multiple assistive technologies. If a button responds only to mouse clicks, a dialog fails to manage focus, or an error message is never announced, the business flow can be completely blocked even when the UI looks fine to mouse users.

In software testing, accessibility (commonly abbreviated as a11y) must be translated into observable, traceable test conditions. Do not stop at vague statements like "the page supports screen readers" or "keyboard works." Specify which components users can reach, which keys trigger actions, how focus moves, which name/role/state assistive technologies receive, and how dynamic changes are announced.

Within **VALIDATION_TESTING_TEST_DESIGN**, this lesson guides designing test conditions for keyboards and assistive technologies. Topics include relevant WCAG criteria, focus order, widget interactions, accessible names and semantics, forms, live announcements, dialogs, navigation in web apps, manual screen reader testing, and combining automated checks with real testing.

## 1. Turning Accessibility Requirements into Test Conditions

Non-functional requirements are often written at goal level: "Users can use all features without a mouse" or "Screen readers can read page components." To make them testable, break goals into concrete behaviors.

Example for "users can submit the registration form by keyboard":

- Users can move focus to every field and the submit button using Tab.
- Focus order reflects a logical interaction sequence.
- Current focus location is always visually identifiable.
- Users can enter input, select options, and activate buttons with appropriate keys.
- Required fields, instructions, and errors associate with their corresponding fields.
- Screen readers receive names, roles, states, and error details.
- When form submission fails, users are guided to or informed about errors.
- When submission succeeds, the outcome is announced without losing focus confusingly.

Each condition needs inputs, actions, expected results, and evidence. For example, "press Tab through the form" is the action; "focus visits name, email, password, terms, and submit button in meaningful order without skipping any control" is the observable outcome.

### Condition Categories to Decompose

| Category | Test Question |
|---|---|
| Keyboard operability | Can every function be performed without a mouse or touch? |
| Navigation and focus | Do users know where focus is, how to reach components, and how to leave them? |
| Accessible semantics | Are name, role, value, and state exposed to assistive technologies? |
| Screen reader | Are content, structure, instructions, and outcomes read in a meaningful sequence? |
| Dynamic content | Are updates, errors, loading states, and async outcomes announced? |
| Forms | Are labels, instructions, required states, and errors recognizable and linked? |
| Dialogs and widgets | Does focus move into, stay within as needed, and return cleanly from overlays? |
| Compatibility | Does behavior hold across supported browser and assistive-technology combinations? |

## 2. Defining Applicable Standards and Scope

WCAG (Web Content Accessibility Guidelines) is the widely adopted standard for evaluating web content accessibility. When designing tests, state the exact version and conformance level committed by the product, such as WCAG 2.2 Level AA. Never simply write "meets WCAG," as that omits version, level A/AA/AAA, and evaluated page/state scope.

WCAG criteria commonly relevant to keyboard and assistive technologies include:

| Criterion | Level | Content to Turn into Tests |
|---|---:|---|
| 1.3.1 Info and Relationships | A | Labels, field groups, headings, lists, and relationships represented programmatically |
| 1.3.2 Meaningful Sequence | A | Content sequence makes sense when read linearly |
| 1.4.3 Contrast (Minimum) | AA | Text contrast meets thresholds per content type |
| 1.4.11 Non-text Contrast | AA | UI components and required states have adequate contrast |
| 2.1.1 Keyboard | A | Functionality operable through a keyboard interface |
| 2.1.2 No Keyboard Trap | A | Focus can enter and exit components via keyboard |
| 2.1.4 Character Key Shortcuts | A | If single-character shortcuts exist, users can turn off, remap, or scope them to focus per criterion conditions |
| 2.4.3 Focus Order | A | Focus order preserves meaning and operability |
| 2.4.7 Focus Visible | AA | Visible indicator appears when a control receives focus |
| 2.4.11 Focus Not Obscured (Minimum) | AA, WCAG 2.2 | Focused component is not entirely hidden by author-created content |
| 2.5.7 Dragging Movements | AA, WCAG 2.2 | Equivalent single-pointer non-dragging alternative exists unless dragging is essential |
| 2.5.8 Target Size (Minimum) | AA, WCAG 2.2 | Interactive targets meet at least 24 x 24 CSS px or qualify for stated exceptions |
| 3.3.2 Labels or Instructions | A | Labels or instructions provided when content requires user input |
| 4.1.2 Name, Role, Value | A | Name, role, and state/value of components are programmatically determinable |
| 4.1.3 Status Messages | AA | Status messages can be perceived by assistive technologies without moving focus |

This list highlights representative criteria for the topic, not all of WCAG. An interface may also be subject to criteria covering color, zoom, reflow, input errors, language, timing, and more.

### Documenting Requirement Sources

For each test condition, store:

- Standard version, e.g., WCAG 2.2.
- Success Criterion ID and level A/AA/AAA.
- Relevant product requirement or internal policy.
- Component and UI state tested.
- Browser/assistive-technology combination if compatibility is required.

Never conclude an entire page complies with all of WCAG merely because several keyboard or screen reader tests passed. Conclusions must match evaluated scope.

## 3. Distinguishing Keyboard, Screen Reader, and Other Assistive Technologies

These modes are related yet require separate testing.

**Keyboard testing** verifies users can move focus, activate controls, and complete tasks using only a keyboard. It can run without turning on a screen reader.

**Screen reader testing** verifies content and UI exposed through the accessibility tree have accurate names, roles, states, structure, and announcements. Testers typically combine keyboard keys with screen reader reading commands and navigation modes.

**Other assistive technology testing** may cover voice control, magnification, screen zoom, on-screen keyboards, switch control, or high-contrast modes. Each technology interacts differently, so tie tests to user groups and platforms supported by the product.

### Input Mode Matrix

| Mode | Evidence to Collect |
|---|---|
| Keyboard only | Focus order, focus indicator, activation keys, exitability |
| Screen reader + keyboard | Name, role, state, instructions, announcements, and reading order |
| Voice control | Controls have speakable names, commands target the right control |
| Zoom/magnifier | Focus and key content remain discoverable inside narrowed viewports |
| Switch control | Controls can be scanned and activated via item-switching mechanisms |
| High contrast | Focus indicators, states, and control borders remain perceivable |

Do not let one "screen reader pass" represent every assistive technology. Nor should enabling a screen reader be treated as mandatory for basic keyboard tests, as the two defect classes can occur independently.

## 4. Building a Browser and Assistive Technology Support Matrix

Screen readers rely on operating-system and browser accessibility APIs. The same page may be exposed differently depending on the OS, browser, and assistive technology combination.

Examples commonly included in test matrices:

| Platform | Browser | Assistive Technology |
|---|---|---|
| Windows | Chrome or Edge | NVDA |
| Windows | Firefox or Chrome | NVDA |
| Windows | Edge | Narrator |
| macOS | Safari | VoiceOver |
| iOS | Safari | VoiceOver |
| Android | Chrome | TalkBack |
| Windows, if product requires | Chrome/Edge | JAWS |

These are examples for building a matrix, not a commitment that every product must support all combinations. Product teams must define official combinations based on target users, release platforms, usage data, and contractual commitments.

### Choosing Test Depth

- **Primary combinations:** run full critical keyboard and screen reader flows.
- **Secondary combinations:** run smoke tests on key page templates and risky widgets.
- **Real devices:** use when behaviors depend on touch, switch control, or mobile VoiceOver/TalkBack.
- **Version tracking:** record browser, OS, and screen reader versions when capturing evidence.

Do not expect word-for-word identical phrasing across screen readers. Verify announced information is complete and semantically accurate; exact wording, detail order, or shortcuts vary by tool.

## 5. Designing Tests for Basic Keyboard Navigation

Common keys:

| Key | Typical Behavior |
|---|---|
| Tab | Move to next focusable element |
| Shift + Tab | Move to previous focusable element |
| Enter | Activate links or buttons per element semantics |
| Space | Activate buttons and checkboxes; specific semantics in certain widgets |
| Escape | Close or cancel an overlay if supported by the widget |
| Arrow keys | Navigate within widgets such as tablists, radio groups, menus, or listboxes |
| Home / End | Jump to first/last item in certain widgets |

Do not force identical key bindings onto every component. Behavior must obey HTML semantics or the chosen widget pattern. For instance, Tab moves across page tab stops; inside a tablist following ARIA Authoring Practices, arrow keys typically switch tabs while Tab exits the tablist into the panel.

### Full-Page Navigation Test Case

1. Load the page in its initial state.
2. Do not use a mouse or touch.
3. Press Tab sequentially through controls.
4. Record each element receiving focus.
5. Verify focus indicator visibility.
6. Press Shift + Tab to traverse backward.
7. Activate functions with appropriate keys.
8. Verify focus is not lost or jumped unpredictably after updates.
9. Verify every component can be exited via keyboard.

### Cases to Verify

- Links, buttons, and form controls receive focus when needed.
- Non-interactive elements do not appear in Tab order without design justification.
- Focus order aligns with reading order and business flow.
- No mandatory control is skipped.
- Focus is never hidden behind sticky headers, banners, or overlays.
- When content is added or removed, focus stays at a meaningful location.
- No focus loops exist outside intentional modal behavior.

## 6. Focus Order and Focus Indicators

Focus order is the sequence in which keyboard users traverse elements. It must support meaning and operability, rather than mechanically mirroring an illogical DOM order.

### Testing Focus Order

For a form with full name, email, password, terms checkbox, and submit button:

- Tab moves in logical operational order.
- Shift + Tab reverses in matching order.
- Focus does not jump from page top to footer and back into mid-form.
- Keyboard-opened panels enter focus order cleanly with the new content.
- Closing overlays returns focus to an appropriate trigger point.

Avoid positive `tabindex` values to force focus order when DOM order can be fixed. Positive `tabindex` creates a separate priority tier that is brittle and drifts from reading order.

### Testing Focus Visible

When each control receives focus:

- An outline, background, underline, or equivalent indicator is clearly visible.
- The indicator is not clipped by `overflow` or covered by another layer.
- The indicator differs from hover and selected states.
- It does not rely solely on a subtle color shift.
- Focus remains perceivable across supported contrast modes or themes.

WCAG 2.2 Level AA includes Focus Not Obscured (Minimum). This criterion ensures the focused element is not completely hidden by author-created content. Focus Appearance is Level AAA; do not treat it as an AA requirement unless the product commits to AAA.

### Example Test Cases

| ID | Input/Action | Expected Result |
|---|---|---|
| KB-FOCUS-01 | Press Tab from top of page | Focus reaches the first interactive element in flow |
| KB-FOCUS-02 | Press Shift + Tab | Focus returns to the previous element |
| KB-FOCUS-03 | Tab past sticky header | Focused element is not completely obscured |
| KB-FOCUS-04 | Focus button in high-contrast theme | Focus indicator remains perceivable |
| KB-FOCUS-05 | Open and close dialog | Focus returns to trigger button or logical fallback |

## 7. Testing for No Keyboard Traps

A keyboard trap occurs when a user moves focus into a component and cannot exit using the keyboard. This is a critical blocker because it stalls the entire journey.

### Verification Scenario

- Use Tab to move focus into the component.
- Try published navigation keys.
- Use Shift + Tab to move backward.
- Use Escape or exit keys if specified by the widget.
- Verify exiting the component and continuing page navigation works.

**KB-FOCUS-08:** Move focus into each interactive widget, exercise published keys, then attempt Tab and Shift + Tab to exit. Expected result: users always have a keyboard exit; if a special exit key is required, instructions must be discoverable and understandable.

### Distinguishing Modal Focus Containment from Keyboard Traps

A modal dialog intentionally keeps focus inside while open. This is valid when users can operate and close the dialog by keyboard, returning focus to the caller afterward. It is not a keyboard trap if a working, discoverable exit exists.

Modal dialog tests must check:

- Focus moves into the dialog on open.
- Tab and Shift + Tab cycle among focusable dialog controls per modal design.
- A close button or keyboard close mechanism is supported.
- On close, focus returns to the trigger element or a sensible location if the trigger was removed.
- Background content does not receive interactions while the modal is open, per modal semantics.

Do not file a bug simply because Tab stays inside an open modal. Verify the user can close it and resume the flow.

## 8. Testing Semantics: Name, Role, and State

Screen readers need accurate metadata for each control. A `<div>` styled like a button without a role or keyboard support may be announced as plain text.

Three core properties:

- **Name (accessible name):** text identifying the control's purpose.
- **Role:** control type such as `button`, `link`, `checkbox`, `textbox`, `tab`, or `dialog`.
- **Value/State:** current value and states like `checked`, `expanded`, `selected`, `disabled`, or `invalid`.

For instance, a magnifying-glass icon button needs an accessible name like "Search." If a screen reader reads only "button" or an empty name, users do not know its purpose.

### Accessible Name Sources

Accessible names can derive from:

- Visible text inside a `button` or `link`.
- A `<label>` associated with an `input`.
- `aria-label`.
- `aria-labelledby` pointing to meaningful text.
- `alt` text on an image acting as content or control.

Prefer visible labels and native HTML associations where suitable. `aria-label` supplies a name yet does not replace visible labels needed by other users. When visible and accessible names diverge, voice-control users struggle to target the control.

### Testing Name, Role, Value

For each interactive component, verify:

- Accessible name accurately states purpose.
- Role matches behavior.
- Current state is announced.
- When state changes, the accessibility tree updates.
- Disabled or read-only controls are exposed accurately.
- No ambiguous duplicate names appear in the same context.

Example for a filter toggle button:

| State | Expected Info |
|---|---|
| Collapsed | Name "Filters", role `button`, `expanded=false` |
| Expanded | Name "Filters", role `button`, `expanded=true` |
| Panel visible | Panel has proper controlling or structural relationship |

Do not inspect HTML attributes alone. Verify semantics exposed in the browser's accessibility tree and announced by screen readers.

## 9. Preferring Native HTML Over ARIA

Native HTML elements come with built-in semantics and keyboard support:

- `<button>` for actions.
- `<a href="...">` for navigation.
- `<input>` for data entry.
- `<select>` for choices.
- `<textarea>` for multi-line text.
- `<details>`/`<summary>` for simple disclosure.
- `<fieldset>`/`<legend>` for grouping fields.

Adding `role="button"` to a `<div>` does not automatically grant button keyboard behaviors. When custom widgets are unavoidable, developers must implement focusability, activation keys, role, name, state, and expected interaction rules.

### Common Mistakes

- Using `<div>` or `<span>` with click handlers that cannot be Tabbed to.
- Using `role="button"` while handling click only and ignoring Enter/Space.
- Using `role="link"` without link navigation and activation keys.
- Putting `aria-hidden="true"` on an ancestor containing an active control.
- Applying roles mismatched with actual behavior.
- Assigning generic `aria-label="Open"` to many buttons without context.
- Setting `aria-disabled="true"` while still allowing accidental activation.

### Custom Button Checklist

If a widget must use a custom element:

- Has `role="button"`.
- Has clear accessible name.
- Receives keyboard focus.
- Enter and Space activate per chosen semantics.
- Disabled state is exposed and blocks activation.
- Post-activation focus and state update cleanly.

Whenever possible, use native `<button>` unless strong technical or design reasons require a custom button.

## 10. Testing Links and Buttons

Links navigate to destinations; buttons trigger actions. Proper semantic distinction tells screen reader users what will happen.

### Links

- Have `href` and valid destination.
- Accessible name describes destination or purpose.
- Activatable by keyboard.
- Opening a new tab is communicated when significant per design.
- Avoid fake links solely triggering actions where button semantics fit better.

### Buttons

- Accessible name describes action.
- Activatable with Enter and Space per button semantics.
- Disabled state exposed and unactivatable.
- Loading or busy buttons expose clear state.
- Focus is not needlessly lost after activation.

### Representative Test Cases

| ID | Action | Expected Result |
|---|---|---|
| KB-ACT-01 | Tab to link, press Enter | Navigates to target destination |
| KB-ACT-02 | Tab to button, press Enter | Action triggers once |
| KB-ACT-03 | Tab to button, press Space | Action triggers once |
| KB-ACT-04 | Focus disabled button and try activating | No action fires; disabled state announced |
| SR-ACT-01 | Read list of links/buttons | Names and roles clearly distinguish purpose |

Do not assume Space must activate links. Links and buttons follow distinct keyboard semantics.

## 11. Testing Complex Widgets

Custom widgets carry multiple states and keyboard rules. Confirm the interaction pattern before writing tests.

### Accordion

- Heading contains button or equivalent control with clear name.
- Expanded/collapsed state is announced.
- Enter/Space toggles state per design.
- Focus remains on control after panel toggles.
- Panel content enters reading/focus order only when appropriate.

### Tabs

- Tabs expose proper roles and relationships when using the ARIA tabs pattern.
- Active tab exposes `selected` state.
- Arrow keys move across tabs matching tablist orientation.
- Tab or Shift + Tab exits the tablist per pattern.
- Under automatic activation, panel switches with focus; under manual activation, Enter/Space activates the focused tab.
- Focus and selected tab stay synchronized per chosen policy.

### Radio Group

- Group has an accessible name or legend.
- Each option has a name and `checked` state.
- Tab enters/exits the group per radio group rules.
- Arrow keys change selection per native or ARIA pattern.
- Only one option is selected in a single-select group.

### Menu and Menu Button

- Trigger button has name and `expanded` state.
- Enter/Space opens menu per design.
- Focus moves to the right menu item.
- Arrow keys traverse menu items if menu pattern is implemented.
- Escape closes menu and returns focus to trigger button.
- Clicking outside or navigating away closes menu without losing focus.

Do not assign `role="menu"` to ordinary site navigation simply because designers call it a "menu." ARIA `menu` imposes application-style keyboard models; HTML navigation lists usually fit `<nav>`, `<ul>`, and `<a>`.

### Combobox and Autocomplete

- Field name is announced.
- Current value is read.
- `expanded` state updates.
- Suggested results are exposed and linked to input.
- Arrow keys move across suggestions per pattern.
- Enter selects active option.
- Escape closes popup or clears input per rules.
- Users can still type valid freeform values if permitted.
- DOM focus and active descendant stay aligned.

### Listbox and Grid

- Roles and group structure are exposed.
- Clear distinction between Tab entering/leaving and arrows navigating internally.
- Selected or active item is perceivable.
- Home/End or other shortcuts work per chosen pattern.
- Virtualized content still exposes position and state info.

### Date Picker

- Date input has clear name.
- Calendar trigger button has name and state.
- Current month/year are announced.
- Arrow keys step days per published rules.
- Home/End or Page Up/Page Down behave consistently if supported.
- Selected date, today, and disabled dates are distinguishable.
- Closing calendar returns focus to input or trigger button.

## 12. Testing Forms with Keyboard and Screen Readers

Forms frequently harbor defects due to multiple fields, validation states, and dynamic messages.

### Labels and Instructions

- Every field has a programmatically associated label.
- Placeholders never serve as the sole label.
- Required fields are communicated via text and appropriate semantics.
- Expected formats are explained before user input.
- Related fields are grouped using `fieldset`/`legend` or proper structure.
- Instructions do not rely solely on color or visual placement.

### Error Checking

When invalid data is entered:

- Errors are identified in text.
- Errors associate with the corresponding field, e.g., via `aria-describedby`.
- Field exposes `invalid` state when appropriate.
- Users understand how to correct the mistake.
- When multiple errors occur on submit, a summary or error-navigation mechanism exists.
- Focus moves to the summary or first invalid field per predictable policy.
- Upon correction, `invalid`/error metadata updates or clears.

Never turn a border red without text feedback. Screen reader users and color-vision-impaired users may not know which field failed.

### Checking Required Fields and States

For required fields:

- Clear visual cues or instructions exist.
- Screen readers perceive required status.
- Submitting blank returns proper error.
- Error message names the missing field.

Do not mechanically add `aria-required` if native `required` already exposes it cleanly. What matters is accurate, non-conflicting state announcement.

### Example Form Test Cases

| ID | Input/Action | Expected Result |
|---|---|---|
| FORM-A11Y-01 | Tab through fields | Every field receives focus in logical order |
| FORM-A11Y-02 | Screen reader reads email field | Reads name, role, and required state |
| FORM-A11Y-03 | Submit malformed email | Error is announced and linked to email |
| FORM-A11Y-04 | Submit form with multiple errors | Summary is announced; navigation to each error works |
| FORM-A11Y-05 | Fix invalid field | `invalid` state and error message update |
| FORM-A11Y-06 | Check terms checkbox with Space | `checked` state toggles and announces |
| FORM-A11Y-07 | Verify label-to-email association | Label identifies field; activating label focuses or toggles per semantics |

## 13. Testing Dynamic Announcements and Async Content

Modern apps update content without full page reloads. Examples:

- Search results populate as you type.
- Cart item count updates.
- Form displays errors after submit.
- File upload job finishes.
- Save confirmation toast appears.
- Filter or pagination results update.

Updating the DOM silently without announcement mechanisms leaves screen reader users unaware anything changed.

### Status Messages

WCAG 4.1.3 requires status messages to be programmatically determinable so assistive technologies present them without stealing focus. Common HTML/ARIA patterns:

- `role="status"` for non-urgent status updates.
- `role="alert"` for urgent notifications needing immediate announcement.
- `aria-live="polite"` or `assertive` for appropriate live regions.
- `aria-busy` when a region is updating and that semantics helps.

Do not use `alert` for every minor update. Excessive or constant interruptions overwhelm users. Pick politeness levels matching impact and urgency.

### Testing Dynamic Announcements

- Trigger an action mutating data.
- Verify UI state updates visually.
- Verify announcement region carries appropriate semantics.
- Verify with a screen reader that the update announces.
- Verify focus stays put if criteria require status messages without moving focus.
- Verify announcements do not repeat redundantly.
- Verify live regions are not hidden from the accessibility tree in ways that suppress output.

**SR-STATUS-01:** Focused on the add-to-cart button, trigger adding item. Expected result: cart badge updates and screen reader announces a meaningful success message without moving focus to the status region.

### Example

When a user adds an item to cart:

- Cart icon counter updates.
- A message such as "Item added to cart" appears.
- Focus stays on the add button if users continue browsing items.
- Screen reader announces the update once.

Exact voice tone or cadence need not be asserted. Verify meaningful information is announced in supported combinations.

## 14. Testing Dialogs, Popovers, and Overlays

Dialogs and popovers typically open from a trigger button and shift interaction scope—prime spots for lost or trapped focus.

### Modal Dialogs

- Have an accessible name.
- Use `dialog` or `alertdialog` role appropriately.
- Expose modal state when genuinely blocking background interaction.
- On open, focus moves to an appropriate initial position inside.
- Tab order stays inside while modal is open.
- Keyboard close mechanism exists.
- Escape closes if supported by design and safe against accidental loss on irreversible steps.
- On close, focus returns to the trigger button or logical fallback.
- Background content cannot receive focus or interaction while modal is open.

### Non-Modal Dialogs

Do not enforce modal focus trapping if users are allowed to interact with background content. Tests must match actual semantics and design.

### Popovers or Small Menus

- Consistent focus and open/close state.
- Clicking outside does not drop focus into an undefined spot.
- Escape closes per design.
- Content is keyboard and screen-reader accessible.
- Trigger-to-content relationships are exposed where needed.

### Evidence

Record:

- Element that opened the dialog.
- First element receiving focus.
- Internal focus order.
- Close key.
- Element receiving focus after close.
- Accessibility tree states before and after.

## 15. Skip Links, Landmarks, and Page Structure

Long pages or navigation-heavy layouts need mechanisms to bypass repeated blocks.

### Skip Links

- Real `<a>` link element.
- Receives focus early in Tab order.
- Becomes visible on focus if visually hidden by default.
- Activation moves focus/reading position to main content.
- Subsequent Tab/reading position makes sense.

### Landmarks

Regions like `banner`/header, `navigation`, `main`, `complementary`, and `contentinfo` help screen reader users jump quickly. Verify:

- An appropriate `main` region exists.
- Multiple `navigation` landmarks carry distinct accessible names.
- Landmarks are not improperly nested or confusingly named.
- Headings reflect content hierarchy.

### Headings and Lists

- Headings use logical nesting levels rather than picking levels solely for styling.
- Headings summarize their sections.
- Lists expose list semantics where list meaning matters.
- Data tables expose proper row/column header associations.
- Reading order stays logical under screen readers.

Structural elements do not replace keyboard testing, yet they help assistive tech parse and navigate pages efficiently.

## 16. Navigation in Single-Page Applications (SPAs)

In SPAs, URLs or views change without full browser reloads. Screen readers may miss route transitions if document titles, focus, and announcements are not updated.

### Testing Route Transitions

- Document title reflects the new page.
- Route change is announced or focus is managed appropriately.
- Focus is never stranded on a removed DOM element.
- New `main` region is discoverable.
- Users do not have to Tab repeatedly through the full header if skip links exist.
- Browser Back/Forward behaves logically.
- Route-load errors are announced.

No single focus strategy fits every SPA. Some move focus to the main heading after navigation; others keep focus on a route announcer or announce the new page. Pick a clear, consistent policy and test actual behavior.

### Dynamically Loaded Content

When result lists update:

- Users learn result counts or update status when important.
- Focus does not unexpectedly snap to the top of the page.
- If the currently focused element is removed from the DOM, focus shifts to a sensible fallback.
- Loading and error states are announced.

## 17. Testing with Screen Readers

Screen reader testing requires concrete scripts. Testers should specify:

- Platform and tool version.
- Browser and version.
- Active reading mode: browse/virtual cursor, forms/focus mode, or equivalent.
- Navigation keys or commands.
- Expected announced information.

### Common Operations

- Read from current cursor position.
- Browse headings.
- Browse links.
- Browse buttons.
- Browse form fields.
- Browse landmarks.
- Open elements lists (headings or links).
- Switch into interactive mode to operate widgets.

Specific shortcuts vary across screen readers and OSes. Test cases should list commands for the chosen combination rather than assuming universal keybindings.

### Verifying Announced Information

For each element:

- Does the name accurately describe purpose?
- Is the role accurate?
- Are `checked`/`expanded`/`selected`/`disabled` states read?
- Are instructions or errors linked?
- Does reading order preserve meaning?
- Do informative images have appropriate alternative text?
- Is decorative content skipped cleanly?

### Testing During Interaction

- Open and close menus.
- Switch tabs.
- Open dialogs.
- Fill and submit forms.
- Toggle checkboxes/radios/selects.
- Use combobox/autocomplete.
- Hear save success or error announcements.

Do not rely solely on linear top-to-bottom reading. Many bugs surface only when navigating by role via heading or button lists.

## 18. Testing Voice Control and Visible Labels

Voice control typically targets controls by visible labels or accessible names. If a button visually reads "Search" while its accessible name is "Submit query," speaking "Click Search" may fail to match.

### Test Conditions

- Accessible name contains or matches visible label.
- Same-type controls have distinguishable names.
- Icon-only buttons have clear names.
- Links avoid repetitive ambiguous "Read more" labels lacking context.
- Labels do not shift unexpectedly upon focus.
- Target components can be activated by voice in supported contexts.

WCAG 2.5.3 Label in Name (Level A) requires accessible names of text-labeled components to contain their visible text. This criterion directly guides voice-control tests.

**VOICE-LABEL-01:** Pick a button visually labeled "Search," verify its accessible name, and activate it via voice command in a supported tool. Expected result: accessible name includes the required visible label and the voice command targets that exact button without firing a similarly named neighbor.

## 19. Testing High Contrast, Zoom, and Viewports

Even when focusing on keyboards and assistive tech, focus and interaction states must remain perceivable under display adjustments.

### High-Contrast Modes

- Focus indicator stays visible.
- Control borders do not vanish against backgrounds.
- `checked`/`selected`/`expanded` states never rely solely on color.
- Meaningful icons or states remain intact.

### Zoom and Reflow

- At high zoom, focused controls stay visible.
- Sticky headers never fully obscure focus.
- Dialogs do not clip to the point of being unclosable.
- Menus or tooltips stay reachable inside the viewport.
- Standard content does not force two-dimensional scrolling under applicable WCAG reflow conditions.

### Focus Indicators and Non-Text Contrast

When borders or state indicators are needed to identify a control or state, verify applicable non-text contrast criteria. Distinguish checking focus visibility from checking contrast thresholds; the two conditions relate yet are not identical.

## 20. Designing Tests for Drag-and-Drop and Pointer Actions

Some interfaces require dragging to reorder lists, upload files, or move items. Keyboard-only or switch-control users cannot perform dragging gestures.

WCAG 2.2 includes Dragging Movements (2.5.7, Level AA): functionality using dragging movements must offer an equivalent single-pointer alternative without dragging, barring defined exceptions.

For keyboard tests, verify non-dragging mechanisms exist:

- "Move up" and "Move down" buttons.
- Action menus selecting target position.
- Numeric order input fields.
- Documented keyboard commands.

Tests must verify:

- Same business goal is achievable.
- Resulting order is accurate.
- Changes announce to screen readers.
- Focus stays at a meaningful position.
- Behavior does not depend exclusively on dragging.

For WCAG 2.5.7, test single-pointer alternatives such as individual clicks or taps; offering keyboard alternatives alone does not satisfy 2.5.7. Keyboard operability is tested separately under 2.1.1.

**DRAG-ALT-01:** On a drag-sortable list, use the single-click/tap alternative to move an item. Expected result: identical outcome achieved without dragging; updated order and announcements are accurate. Run a separate keyboard test confirming the feature is not pointer-only either.

## 21. Designing Test Suites by Component and State

To avoid missing states, list each component alongside all possible states.

| Component | States to Consider |
|---|---|
| Button | enabled, disabled, loading, pressed/toggled |
| Link | default, visited, opens new tab if applicable |
| Input | empty, filled, required, invalid, disabled, read-only |
| Checkbox | unchecked, checked, indeterminate if supported |
| Radio group | each option, unselected, disabled option |
| Accordion | collapsed, expanded |
| Tabs | each tab focused, selected, matching panel |
| Dialog | closed, open, internal focus, error, closed returning focus |
| Menu | closed, open, item focus, submenu if present |
| Combobox | empty, suggestions shown, expanded, active option, selected |
| Live region | idle, new announcement, replaced announcement |
| SPA route | pre-transition, loading, post-transition, error |

Test every state for both keyboard behavior and assistive technology info. Equivalence partitioning can avoid redundant combinations, provided every distinct-behavior state is covered.

## 22. Complete Example: Testing a Registration Flow

Suppose a registration page contains:

- Full name.
- Email.
- Password.
- Terms agreement checkbox.
- Create account button.
- Error or success announcement region.

### Preconditions

- Page loaded.
- No account exists for test email.
- User operates via keyboard alone or with screen reader active.
- Browser and assistive technology are in the support matrix.

### Keyboard Script

1. Load page and press Tab.
2. Verify focus moves to the first interactive element.
3. Step sequentially through each field.
4. Enter name, email, and password.
5. Press Space to check the terms box.
6. Tab to the Create account button.
7. Press Enter or Space to submit.
8. Verify focus and outcome announcement.

### Error Script

1. Leave email blank or enter malformed email.
2. Submit via keyboard.
3. Verify text error renders.
4. Verify with screen reader that error associates with email field.
5. Verify user can jump to invalid field and fix it.
6. Resubmit and verify error updates or clears.

### Test Case Matrix

| ID | Mode | Input/Action | Expected Result |
|---|---|---|---|
| SIGN-A11Y-01 | Keyboard | Tab across registration page | Focus visits controls in logical order |
| SIGN-A11Y-02 | Keyboard | Shift + Tab from submit button | Focus reverses in exact order |
| SIGN-A11Y-03 | Keyboard | Space on checkbox | `checked` toggles with visible indicator |
| SIGN-A11Y-04 | Keyboard | Enter on submit button | Form submits once |
| SIGN-A11Y-05 | Screen reader | Read email field | Announces name, role, and `required` if applicable |
| SIGN-A11Y-06 | Screen reader | Submit invalid email | Error announces and links to email |
| SIGN-A11Y-07 | Screen reader | Submit succeeds | Success announces without unintended focus loss |
| SIGN-A11Y-08 | Keyboard | Traverse entire page | Zero keyboard traps |
| SIGN-A11Y-09 | Zoom/keyboard | Zoom in and focus submit button | Button and focus indicator not completely obscured |
| SIGN-A11Y-10 | Compatibility | Run on primary support combo | Registration completes; semantics and announcements hold |

## 23. Accessibility Test Case Specification Template

Accessibility test cases need enough detail for others to reproduce without guessing keystrokes.

| Field | Content |
|---|---|
| Test ID | Unique test ID |
| Requirement ID | Product requirement or WCAG Success Criterion |
| Component/page | Component or page under test |
| User scenario | Task user needs to complete |
| Input mode | Keyboard, screen reader, voice, switch, or zoom |
| Environment | OS, browser, screen reader, and versions |
| Preconditions | Page state, data, and initial focus |
| Steps | Concrete key sequence, reading commands, or actions |
| Expected focus | Element receiving focus after each key step |
| Expected semantics | Name, role, value/state, and relationships |
| Expected announcement | Info screen reader must announce |
| Expected result | Task completed and UI state |
| Evidence | Video, screenshots, logs, accessibility tree, or version notes |
| Severity/risk | Impact if user cannot complete the task |

### Specification Example

**Test ID:** DIALOG-KB-01  
**Requirement:** Modal dialog can be operated and closed via keyboard.  
**Precondition:** Page has "View details" button; dialog is closed.  
**Steps:** Tab to button; press Enter; inspect focus; Tab through controls; Shift + Tab; press Escape.  
**Expected focus:** Focus enters dialog on open, cycles across dialog controls, and returns to trigger button on close.  
**Expected semantics:** Dialog has accessible name and proper role; modal state exposed if genuinely modal.  
**Expected result:** User opens, operates, and closes dialog without a mouse; zero keyboard traps.  
**Evidence:** Browser/OS/screen reader combination, key sequence, before/after focused elements, and accessibility tree notes.

## 24. Building a WCAG-to-Test-Case Traceability Matrix

Traceability shows which criteria have tests, which fail, and which remain untested.

| WCAG/Requirement | Test Condition | Example Test ID |
|---|---|---|
| 2.1.1 Keyboard | All functions operable by keyboard | KB-ACT-01 to KB-ACT-04 |
| 2.1.2 No Keyboard Trap | Focus can exit every component | KB-FOCUS-08 |
| 2.4.3 Focus Order | Logical focus sequence | KB-FOCUS-01/02 |
| 2.4.7 Focus Visible | Focus has visual indicator | KB-FOCUS-04 |
| 2.4.11 Focus Not Obscured | Focus not completely hidden | KB-FOCUS-03 |
| 4.1.2 Name, Role, Value | Name/role/state exposed | SR-ACT-01 |
| 4.1.3 Status Messages | Dynamic updates perceived by assistive tech | SR-STATUS-01 |
| 3.3.2 Labels or Instructions | Inputs have labels/instructions | FORM-A11Y-01/02 |
| 2.5.3 Label in Name | Accessible name matches visible label | VOICE-LABEL-01 |
| 2.5.7 Dragging Movements | Non-dragging alternative available | DRAG-ALT-01 |

IDs in the table are examples. Projects must map to real test IDs and never mark criteria passing simply because a similarly named test exists.

### Traceability Statuses

- **Covered:** suitable test exists with evidence.
- **Passed:** test executed and met expected results within documented scope.
- **Failed:** reproducible defect exists.
- **Not tested:** not yet run or missing evidence.
- **Not applicable:** documented justification why criterion does not apply to evaluated scope.

Never abuse "not applicable" to skip hard-to-test criteria. Document rationale and scope approver where required.

## 25. Prioritizing by Risk and Impact

Not every accessibility defect carries equal impact. Prioritize by likelihood of blocking user tasks and business consequences.

### Very High Risk

- Cannot log in or submit forms via keyboard.
- Keyboard trap blocks entire page.
- Dialog cannot be closed by keyboard.
- Payment or confirmation button lacks accessible name.
- Validation errors are imperceptible and unfixable.
- Focus lost after critical action leaving user unaware of state.

### High Risk

- Focus order causes skipped controls or wrong actions.
- `checked`/`expanded`/`selected` states unannounced.
- Save results or async errors unannounced.
- Custom widgets lack suitable arrow/keyboard navigation.
- Voice control fails to target buttons by visible label.

### Medium Risk

- Missing landmarks or headings lengthen navigation.
- Generic link labels still inferable from nearby context.
- Focus indicator hard to see in a rarely used theme.
- Minor non-critical status messages unclearly announced.

Exact severity depends on real user impact, frequency, and affected groups. An issue blocking a core task can be a blocker even on a single primary supported combination.

## 26. Automated Testing and Tool Limitations

Automated accessibility tools catch issues such as:

- Missing accessible names determinable from the DOM.
- Duplicate IDs.
- Invalid heading or landmark structures.
- Certain ARIA syntax mistakes.
- Certain contrast violations.
- Broken label-input associations.

Yet automated tools cannot fully verify:

- Whether focus order genuinely makes sense for the task.
- Whether users can complete every flow via keyboard.
- Whether focus gets obscured across all states and viewports.
- Whether screen readers announce proper context during interactions.
- Whether accessible names meaningfully describe purpose to humans.
- Whether dialogs restore focus properly after error flows.
- Whether custom widgets behave intuitively across combinations.

Therefore, sound workflows combine:

1. Code linting/static checks.
2. Automated accessibility scans across pages and states.
3. Manual keyboard testing.
4. Screen reader testing on primary combinations.
5. Complete business flow verification.
6. Regression checks after shared component changes.

Never treat an automated tool score as WCAG compliance certification.

## 27. Inspecting the Accessibility Tree

The accessibility tree is the structure browsers expose to assistive technologies, typically containing node names, roles, states, and relationships.

For debugging or evidence, inspect:

- Accessibility panel in Browser Developer Tools.
- Platform Accessibility Inspector tools.
- Actual output read by screen readers.

### Questions to Verify

- Does the element appear in the tree when needed?
- Is the accessible name accurate?
- Is the role appropriate?
- Do `checked`, `expanded`, `selected`, `disabled`, or `invalid` states update?
- Are `label`, `description`, `controls`, `labelledby`, or `describedby` relationships accurate?
- Are decorative elements cluttering the tree?
- Is readable content mistakenly hidden by `aria-hidden` or `hidden`?

Do not inspect source HTML alone. Browsers compute accessible names and semantics across multiple attributes; verify the final exposed tree.

## 28. Testing Hidden Content and Visibility States

Content can be hidden via CSS, `hidden`, `aria-hidden`, or conditional rendering. Verify whether hidden content should exist in focus order and the accessibility tree.

### Test Conditions

- Collapsed components prevent hidden controls from receiving focus.
- Expanded content enters reading and navigation order when needed.
- `aria-hidden="true"` never wraps a focused element or interactive descendants.
- Disabled/hidden items are not announced as active choices.
- State changes update the accessibility tree.
- Focus is never placed on removed or hidden nodes.

### Accordion Example

When collapsed:

- Toggle button still receives focus.
- `expanded=false` is announced.
- Controls inside the panel cannot receive focus while collapsed and inactive.

When expanded:

- `expanded=true`.
- Panel is visible and readable.
- Focus stays on button or moves per explicit design.

## 29. Testing Errors and Loading States in Async Flows

When users trigger an action, the system may take time to respond. Users need to know:

- Action was received.
- Currently processing.
- Succeeded or failed.
- Whether to retry or fix input.

### Testing Loading States

- Button or task region announces processing state.
- `disabled`/`busy` state is exposed if applicable.
- Users cannot accidentally re-trigger duplicate side effects outside policy.
- Upon completion, loading state clears.
- Focus is not lost.

### Testing Network Errors

- Error displays as text.
- Message is announced.
- Users can reach the retry button by keyboard.
- After retry, state updates.
- Never leave `aria-busy="true"` stuck permanently once the operation finishes.

### Testing Rapidly Updating Content

For frequently changing live metrics, avoid announcing every tick if noisy. Determine appropriate update cadence and politeness; tests verify critical updates announce without constantly interrupting reading.

## 30. Testing Mobile Devices and Switch Control

On mobile devices, hardware keyboards may not be the primary input. Users may rely on VoiceOver, TalkBack, switch control, or external keyboards.

### Mobile Screen Reader Checks

- Swipe traverses elements in meaningful order.
- Names, roles, and states are read.
- Controls activate via double-tap or equivalent gestures.
- Dialogs and menus preserve back/close navigation.
- New content areas announce when needed.
- No hidden or duplicate focus stops create noise.

### Switch Control Checks

- Interactive controls appear in the scan loop.
- Users can select, open, and close widgets.
- No mandatory hold-and-drag gestures lack alternatives.
- Focus/selection remains determinable post-action.

Test on physical devices whenever possible, as desktop browser emulation does not fully mirror mobile OS accessibility APIs.

## 31. Testing Resilience Across State Changes

Accessibility must hold across UI transitions, not only initial page load.

Key moments to check:

- Opening/closing menus, accordions, dialogs.
- Adding/removing table rows.
- Changing filters or sorting.
- SPA route transitions.
- Showing validation errors.
- Loading additional items.
- Resizing viewports or zooming.
- Switching themes or contrast modes.
- Updating UI after async responses.

After each change, verify:

- Focus sits in a meaningful spot.
- Name/role/state updated.
- New content announces as needed.
- Hidden content can no longer receive focus.
- Users can continue the task without starting over.

## 32. Example Coverage Matrix for an Admin Page

Suppose an admin page includes a sidebar, data table, filters, pagination, delete confirmation dialog, and result notifications.

| Area | Keyboard | Screen Reader | States to Test |
|---|---|---|---|
| Sidebar | Tab, Enter, focus order | Link names, navigation landmark | Current page, open menu |
| Filters | Tab, input, select, reset | Labels, roles, values, result status | Empty, populated, filtering |
| Table | Navigate and trigger actions | Table headers, row/column context | With data, empty, loading, error |
| Pagination | Tab, Enter, disabled | Button names, current page | First, middle, last |
| Delete dialog | Open, navigate, Escape/close | Dialog name, modal, announcement | Open, error, confirm, closed |
| Notifications | Focus not stolen | Status message | Success, failure |

### Representative Test Cases

- `ADMIN-KB-01`: Tab through sidebar and open page with Enter.
- `ADMIN-SR-01`: Read navigation landmark name and current page link.
- `ADMIN-FILTER-01`: Enter filter, verify label and result status.
- `ADMIN-TABLE-01`: Read column headers and cell row associations.
- `ADMIN-PAGE-01`: Paginate via keyboard, verify disabled buttons.
- `ADMIN-DIALOG-01`: Open delete dialog, verify initial focus and exit path.
- `ADMIN-STATUS-01`: Confirm deletion, verify result announces and focus stays logical.

## 33. Common Mistakes in Accessibility Test Design

- **Running automated scans only.** Misses focus order, keyboard traps, and screen reader context.
- **Testing with mouse only.** Fails to detect features inoperable by keyboard.
- **Merging keyboard and screen reader tests.** Both test groups serve distinct objectives.
- **Treating `aria-label` presence as sufficient.** Having the attribute does not prove the accessible name makes sense.
- **Replacing native HTML with ARIA unnecessarily.** Risks custom widgets missing keyboard behavior.
- **Using `role="menu"` for ordinary navigation.** Imposes wrong keyboard patterns and semantics.
- **Using positive `tabindex` to patch focus order.** Creates unpredictable focus traversal.
- **Mistaking modal focus containment for a trap.** Ignores requirements for closing and returning focus.
- **Testing focus indicators only in default state.** Misses themes, zoom, sticky headers, and dialogs.
- **Verifying only visible error text.** Misses field linking and screen reader announcements.
- **Using `role="alert"` for every update.** Causes disruptive over-announcement.
- **Assuming identical speech across screen readers.** Rigid string assertions create brittle tests.
- **Omitting OS/browser/AT combinations.** Makes compatibility bugs hard to reproduce.
- **Skipping post-DOM-mutation checks.** Focus easily gets lost on route or list updates.
- **Ignoring visible label vs. accessible name alignment.** Breaks voice-control targeting.
- **Not linking tests to WCAG or requirements.** Makes coverage hard to prove.

## 34. Process for Designing Keyboard and Assistive Technology Tests

1. **Define scope.** Pages, business flows, devices, and committed AT combinations.
2. **Read requirements.** Record WCAG version, level A/AA/AAA, and relevant criteria.
3. **List components.** Links, buttons, forms, widgets, dialogs, menus, tables, and live content.
4. **List states.** Open/closed, enabled/disabled, selected, invalid, loading, success, and error.
5. **Choose input modes.** Keyboard, screen reader, voice, switch, zoom, or contrast mode.
6. **Specify actions.** Concrete key sequences or reading commands.
7. **Define expected focus.** Target element receiving focus after each key step.
8. **Define expected semantics.** Name, role, value/state, and relationships.
9. **Define expected announcements.** Information assistive tech must announce.
10. **Verify complete flows.** Login, search, form submission, payment, or core tasks.
11. **Select tools.** Automated scans, browser accessibility tree, screen readers, and real devices.
12. **Prioritize by risk.** Core functions, interaction blockers, keyboard traps, and data-loss flaws.
13. **Retain evidence.** Videos, key sequences, environments, tree outputs, and tool versions.
14. **Trace.** Link test IDs to requirements/WCAG Success Criteria.
15. **Regression test.** Re-run whenever shared components, focus styles, routes, or semantics change.

## 35. Pre-Approval Accessibility Test Checklist

- Page scope, flows, and supported combinations are clearly documented.
- WCAG version and conformance level are specified.
- All core functions are keyboard operable.
- Focus order is logical with visible indicators.
- Focus is not completely obscured across key states.
- No keyboard traps exist outside modal containment with valid exits.
- Links and buttons use proper semantics and activation keys.
- Custom widgets follow consistent keyboard models.
- Names, roles, values, and states are exposed accurately.
- Labels, instructions, required states, and errors associate with fields.
- Dynamic updates are perceivable by assistive technologies.
- Dialogs open, close, and restore focus accurately.
- SPA routes and content updates preserve context.
- Screen reader tests cover primary combinations.
- Voice/switch/zoom/contrast tests run where in support scope.
- Automated scans are paired with manual verification.
- Accessibility tree is inspected when diagnosing.
- Evidence records OS, browser, screen reader, and versions.
- Each test has an ID linked to requirements or WCAG criteria.
- Defects are prioritized by task completion impact.

Effective accessibility test design starts from the tasks users must complete. When keyboard actions, focus points, accessible semantics, and announcements are specified as concrete conditions, teams verify both the UI and the assistive-technology experience. The result is not merely a page you can Tab through, but a business flow users can discover, understand, operate, and finish through every access method the product commits to support.
