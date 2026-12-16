# Usability and User Accessibility Testing

> **Chapter:** Test Types  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — building software testing foundations from distinguishing error, defect, and failure to verification, validation, test levels, and test types; designing test cases, preparing data and environments, selecting manual or automated testing, logging defects, and evaluating coverage by risk.

## 1. Why Test Usability and Accessibility?

A movie ticket booking platform may work properly from a business logic standpoint: searching showtimes, picking seats, holding reservations, paying, and issuing tickets. Yet customers may still run into barriers:

- Seat selection buttons only change color without announcing status to screen reader users.
- Keyboard-only users cannot reach the checkout button because focus order is broken.
- Light gray text on a bright background is hard to read for users with low vision or on phones outdoors.
- Error messages vanish too quickly before users finish reading or know how to fix them.
- First-time users cannot tell whether a seat is merely held or already purchased.
- On zoomed-in screens, the confirm button gets clipped or requires constant horizontal scrolling.

These are distinct yet overlapping problems. **Usability testing** checks whether users can accomplish tasks effectively, comprehensibly, and with reasonable effort. **Accessibility testing** evaluates whether users with diverse abilities, interaction methods, and assistive technologies can access, understand, and use content and functionality.

A product may feel easy to use for most test participants while still blocking keyboard or screen reader users. Conversely, an interface structurally satisfying many technical accessibility criteria may still be confusing, overly long, or poorly worded.

Therefore, both test types must be planned intentionally and complement one another.

### Learning Objectives

After this lesson, learners can:

- Distinguish usability testing from accessibility testing, understanding their overlap and respective limits.
- Explain the POUR principles: Perceivable, Operable, Understandable, and Robust.
- Design suitable tasks, participant groups, data, and test environments.
- Test keyboard operation, focus, screen readers, contrast, zoom, reflow, forms, and multimedia content.
- Combine automated tools, manual inspection, and evaluations with users who have diverse accessibility needs.
- Measure task completion, interaction errors, assistance levels, and access barriers.
- Log reproducible defects/findings, prioritize by impact, and re-verify after fixes.

## 2. Distinguishing Usability and Accessibility

Both concepts are related yet answer different questions.

| Aspect | Usability | Accessibility |
|---|---|---|
| Core question | Can users accomplish goals easily, effectively, and with minimal confusion? | Can users with diverse abilities and interaction methods access and use functions? |
| Focus | Effectiveness, efficiency, satisfaction, learnability, and memorability. | Removing barriers to perception, operation, comprehension, and assistive tech compatibility. |
| Participants | Target users with representative experience levels and contexts. | Includes people with disabilities and assistive technology users; cover varied access needs. |
| Evidence | Task completion rates, time, errors, assistance levels, observations, and feedback. | Technical criteria checks, keyboard operation, screen readers, zoom, contrast, and lived experience. |
| Example issue | Users do not know the next step to buy a ticket. | Buy ticket button lacks an accessible name or cannot be activated via keyboard. |

### 2.1. Overlapping Areas

A single flaw can affect both:

- A "Continue" button label that poorly describes the action: new users struggle to understand it; screen reader users also lack context.
- Error messages conveyed solely in red text: users with color vision deficiency miss them; assistive technology may fail to recognize the error state.
- Focus jumping back to the top of the page after closing a modal: keyboard users lose their place, and the workflow becomes frustrating to use.
- Multi-field forms failing to mark required fields clearly: users make mistakes easily and assistive technology users struggle to complete them.

### 2.2. Accessibility Is Not Just for a Small Minority

Accessibility supports people who:
- Have visual, auditory, motor, cognitive, or neurological disabilities.
- Use screen readers, magnifiers, voice control, switches, or keyboards instead of mice.
- Face temporary limitations from injury, eye strain, noisy spaces, or poor lighting.
- Use older devices, small screens, slow networks, or non-native languages.

Never infer a person's needs from a diagnosis or personal label. Focus on tasks, barriers, interaction methods, and usage conditions.

## 3. The POUR Principles and How to Apply Them

A foundational framework in accessibility consists of the four POUR principles:

1. **Perceivable:** information and UI components must be presented in ways users can perceive.
2. **Operable:** UI components and navigation must be usable across suitable interaction methods.
3. **Understandable:** information and operation of the UI must be easy to understand and predictable.
4. **Robust:** content must work reliably with current and future browsers and assistive technologies within standard specs.

| Principle | Test Question | Ticketing System Example |
|---|---|---|
| Perceivable | Can users perceive statuses, labels, errors, and content? | Seat status is conveyed via text/semantics, not color alone. |
| Operable | Can controls be operated via keyboard or assistive methods? | Seats can be picked, dialogs opened, and payment completed without a mouse. |
| Understandable | Are content, labels, and feedback clear and consistent? | "Seat held, unpaid" clearly contrasts with "Ticket purchased". |
| Robust | Does assistive tech accurately parse the structure? | Buttons, inputs, and states expose proper names/roles/values in the accessibility tree. |

POUR is not a checklist replacing detailed standards. It helps categorize issues and ask the right questions before choosing criteria, test cases, and evidence.

## 4. Standards and Conformance Levels

**Web Content Accessibility Guidelines (WCAG)** are widely adopted technical guidelines for evaluating web content accessibility. WCAG 2.2 organizes success criteria under the four POUR principles with conformance levels A, AA, and AAA.

- **Level A:** foundational criteria; missing them creates severe barriers.
- **Level AA:** the level many organizations target for websites/services; exact obligations depend on applicable laws, contracts, and policies.
- **Level AAA:** higher tier, not always feasible or uniformly required across all content.

Never assume a specific WCAG level is legally mandated for every country, industry, or product. Teams must verify exact standards, versions, conformance levels, and obligations with product, legal, and compliance owners.

### 4.1. Commonly Encountered WCAG Criteria

| Topic | Example Criterion | Practical Meaning |
|---|---|---|
| Alternative text | 1.1.1 Non-text Content | Meaningful images need appropriate alt text; decorative images may use empty alt to be skipped. |
| Captions | 1.2.2 Captions (Prerecorded) | Prerecorded videos with speech need synchronized captions per applicable criteria. |
| Structure | 1.3.1 Info and Relationships | Relationships, headings, labels, and structure must be programmatically determinable. |
| Color | 1.4.1 Use of Color | Color must not be used as the sole visual means of conveying information. |
| Text contrast | 1.4.3 Contrast (Minimum) | Minimum contrast is typically 4.5:1 for normal text and 3:1 for large text per criterion definitions. |
| Zoom / reflow | 1.4.4 Resize Text; 1.4.10 Reflow | Users can resize text and read content without losing information/functionality under criterion conditions. |
| Keyboard | 2.1.1 Keyboard | Functionality is operable through a keyboard interface, barring defined exceptions. |
| Focus | 2.4.7 Focus Visible; 2.4.11 Focus Not Obscured (Minimum) | Keyboard focus indicator is visible and not hidden behind other elements as required. |
| Names / labels | 2.5.3 Label in Name | Accessible names should contain the visible label text per criterion. |
| Target size | 2.5.8 Target Size (Minimum) | Interactive targets meet minimum size or exceptions; WCAG 2.2 AA sets a 24 × 24 CSS pixel minimum with specific exceptions. |
| Language | 3.1.1 Language of Page | Default human language of the page is programmatically determinable. |
| Form errors | 3.3.1 Error Identification; 3.3.2 Labels or Instructions | Errors and instructions are clearly presented and identifiable. |
| Compatibility | 4.1.2 Name, Role, Value | UI components expose programmatically determinable names, roles, and values/states. |

This table lists examples, not all of WCAG. During formal audits, reference the exact standard version and verbatim criteria required; never claim conformance based on a summary table alone.

### 4.2. Conformance Criteria Must Tie to Scope

When planning, document:
- Standard/version, conformance level, and applicability scope.
- Pages, flows, states, and content in scope.
- Third-party components or content outside direct control.
- Exceptions, rationales, and authorized approvers.
- Verification methods and evidence per criterion.

A site may include login, checkout, results pages, and shared dialogs. Testing only the home page cannot justify claiming the whole ticket-buying journey meets accessibility requirements.

## 5. Usability Testing: Evaluating Real Tasks

Usability testing observes target users performing realistic tasks rather than merely asking whether they like the UI.

### 5.1. Aspects Commonly Evaluated

- **Effectiveness:** did the user achieve the right goal?
- **Efficiency:** how much time, steps, or effort did it require?
- **Satisfaction:** how did the user perceive the experience?
- **Learnability:** could a new user figure out how to start?
- **Memorability:** after a break, can returning users resume smoothly?
- **Error recovery:** did users understand mistakes and recover?

### 5.2. Designing Tasks

Tasks should describe goals in natural language, avoiding button-by-button instructions when observing how users navigate independently.

Example:
> "Select two adjacent seats for tonight's showtime, hold them, and complete ticket purchase. Then locate the purchased tickets in your account."

Facilitators can observe:
- How does the user search for showtimes?
- Do they understand available/held/sold seat states?
- Do they notice the seat-hold countdown timer?
- Do they understand payment and confirmation steps?
- When errors appear, do they know how to continue?
- Can they locate tickets afterward?

### 5.3. Avoiding Leading Questions

Do not ask: "Did you see the green payment button?" when evaluating whether users can find the button.

Ask instead: "What would you do next to complete your purchase?" Then observe quietly without rushing to explain. Record where users pause, misclick, ask questions, require assistance, and how they interpret states.

### 5.4. Quantitative and Qualitative Measures

| Metric | Usage | Limitations |
|---|---|---|
| Task completion rate | Proportion of participants completing tasks per predefined success rules. | Small/unrepresentative samples cannot generalize to all users. |
| Time on task | Duration to finish each task. | Requires consistent start/stop markers and assistance rules. |
| Error rate | Count of interaction errors or wrong paths per logging rules. | Must clearly define what constitutes an error and its severity. |
| Assistance rate | Number of hints or interventions required. | Facilitators must follow consistent moderation rules. |
| Satisfaction rating | Post-task perception score, e.g., brief rating scale. | Satisfaction alone does not prove effectiveness or accessibility. |
| Think-aloud / observation | Captures mental models, expectations, and decisions. | Thinking aloud may alter behavior; prompt gently. |

Standardized questionnaires like SUS or task-level scales can be used if the team understands their methodology and limits. Never treat a single satisfaction score as proof of usability across all groups.

## 6. Accessibility Testing: Starting from Interaction Modes

Users access products in varied ways. Test plans should cover the modes relevant to your product and target audience.

| Need / Mode | Barriers to Look For | Testing Approach |
|---|---|---|
| Vision | Missing alt text, low contrast, invisible focus, clipped content on zoom. | Check semantics, contrast, zoom, reflow, and screen readers. |
| Hearing | Video/audio lacking captions or suitable alternatives. | Check captions, transcripts, and non-audio equivalents for alerts. |
| Motor | Keyboard-inaccessible controls, tiny targets, forced drag gestures. | Keyboard-only, switch/voice input where relevant, target sizes, and alternatives. |
| Cognitive / learning | Dense phrasing, unpredictable flows, unclear time limits. | Task trials, check plain language, instructions, errors, and recovery. |
| Motion sensitivity | Animations or flashing causing discomfort. | Check reduced-motion preferences and flashing thresholds. |
| Language | Unset page language, inconsistent terminology. | Check language metadata, localization, and assistive tech pronunciation. |

Not every mode applies equally to every product. Base scope on functionality, audience, platform, and target criteria.

## 7. Keyboard and Focus Testing

This is one of the highest-value manual checks and typically requires no specialized equipment.

### 7.1. Basic Testing Flow

1. Load the page and put the mouse aside.
2. Use `Tab` / `Shift+Tab` to move through interactive elements.
3. Use `Enter` / `Space` to activate buttons or suitable controls.
4. Use arrow keys where UI patterns expect them, such as radio groups or menus.
5. Open and close dialogs; verify focus moves inside properly and returns to a sensible trigger.
6. Attempt picking seats, applying promo codes, entering details, and checking out.
7. Confirm no keyboard traps exist unless within properly designed modals with clear escape paths.
8. Verify focus indicators remain visible and unobstructed by sticky headers or overlays.

### 7.2. Examples of Barriers

- Seats can only be clicked with a mouse.
- Dialog close button cannot receive focus.
- `Tab` jumps from header straight to footer, skipping the form.
- Focus outline disappears against a matching background color.
- Dialog opens while focus stays trapped behind it.
- Closing a dialog resets focus to the top of the page instead of the trigger control.
- Menus require mouse hover with no keyboard trigger.

### 7.3. Checking Focus Order

Focus order must reflect meaningful reading and interaction sequence. Avoid positive `tabindex` values to force arbitrary order; prefer logical DOM order and native semantics.

For dialogs:
- Upon opening, focus moves inside the dialog content.
- If modal, keyboard navigation stays constrained within the dialog rather than wandering into background content.
- Dialog has an appropriate accessible title/name.
- Clear dismissal controls exist where required.
- Upon closing, focus returns to the initiating control or another logical spot.

## 8. Screen Reader and Semantics Testing

Screen readers rely on the accessibility tree exposed by the browser and OS. They do not simply read pixels visible on screen.

### 8.1. What to Check

- Names, roles, and states of buttons, links, checkboxes, radios, selects, and widgets.
- Heading hierarchy, landmarks, lists, tables, and content regions.
- Input field labels and programmatic label-to-input associations.
- Alt text on meaningful images; decorative images properly ignored.
- Dynamic updates like loading indicators, validation errors, search results, or cart changes announced appropriately.
- Reading order matching visual layout and task flow.
- Page language and inline language switches properly declared.

### 8.2. Prefer Native Semantics First

Well-structured HTML example:

~~~html
<label for="email">Email address</label>
<input id="email" name="email" type="email" autocomplete="email" required>

<button type="submit">Proceed to payment</button>
~~~

This snippet connects a label to its input and provides a clear button name. No extra ARIA roles are needed when native HTML already expresses semantics accurately.

Seat status example:

~~~html
<button type="button" aria-pressed="true" aria-label="Seat A12, currently selected">
  A12
</button>
~~~

This illustrates a toggleable selection button with state. In real products, verify accessible names, deselected states, unavailable seat announcements, and grid navigation. Never use ARIA to paper over broken HTML structure; the practical rule is using native elements wherever possible.

### 8.3. Checking Dynamic Announcements

When a user applies a discount code, the UI might show "Code applied". If text is merely inserted into the DOM without announcement hooks, screen reader users may not realize anything changed.

Check:
- Is the status announced when needed?
- Is politeness/urgency appropriate?
- Does it avoid repetitive chatter or interrupting critical speech?
- Is focus moved unnecessarily?
- Can missed notifications still be located on the page?

Live regions (`aria-live`) help announce dynamic updates, yet must be used carefully and verified on real browser/screen-reader combinations.

## 9. Visual Testing: Contrast, Zoom, and Reflow

### 9.1. Contrast and Color

Do not measure body text contrast alone. Check:
- Normal text and large text.
- Meaningful icons and borders.
- Focus, selected, disabled, and error states.
- Controls and charts/graphics.
- Text overlaid on images or gradients.

WCAG 2.2 criterion 1.4.3 typically requires at least 4.5:1 contrast for normal text and 3:1 for large text, subject to standard definitions and exceptions. Criterion 1.4.11 covers contrast for UI components and meaningful graphics. Reference exact criteria instead of applying one blanket ratio everywhere.

Never rely on color alone. For instance, sold seats should display a clear label or pattern/status indicator, not merely turn gray.

### 9.2. Zoom and Reflow

Check:
- Browser zoom up to levels specified in applicable criteria.
- Narrow viewport widths.
- No clipped text, overlapping buttons, or lost functionality.
- No two-dimensional horizontal scrolling required for standard reading content where reflow criteria apply.
- Dialogs, menus, and tables remain usable on small screens.
- Users can resize text without losing content.

### 9.3. Do Not Rely on Screenshots Alone

Screenshots help document visual bugs yet cannot replace live interaction testing. Focus visibility, reading order, semantics, zoom, and screen reader announcements must be verified in live states.

## 10. Content, Forms, and Error Messages Testing

Content is part of accessibility. A technically valid form still creates barriers if labels, instructions, or errors are unclear.

### 10.1. Forms

Check:
- Every field has a proper label or accessible name.
- Required fields are indicated via text/semantics, not color alone.
- Placeholders do not replace persistent labels.
- Formatting instructions appear upfront or when needed.
- Related field groups carry appropriate legends/headings.
- Errors bind programmatically to fields and get announced.
- After invalid submission, users know which fields need fixing and how.
- Previously entered data is preserved rather than wiped unnecessarily.

Good error message example:
> "Invalid date of birth. Enter in DD/MM/YYYY format, e.g., 05/09/1995."

"Invalid input" tells users neither which field failed nor how to fix it.

### 10.2. Errors and Action Confirmation

For payments or ticket cancellations:
- Warnings clearly state consequences.
- Users can review details before irreversible actions.
- Success/failure notifications do not rely solely on color or audio.
- Processing states show clear indicators and announcements.
- When failures happen, users know whether to retry or check status first.

### 10.3. Language and Clarity

- Use short sentences and plain, consistent terminology.
- Explain necessary domain terms.
- Avoid purely spatial instructions like "click the button on the right".
- State deadlines, rules, and consequences explicitly.
- Keep messaging consistent across web, mobile, email, and customer support.

## 11. Audio, Video, and Motion Content

Accessibility testing must cover non-text media modes.

| Content | Checks |
|---|---|
| Video with speech | Synchronized, accurate captions identifying speakers/important sounds where appropriate. |
| Audio-only | Transcripts or text alternatives per applicable criteria. |
| Video with key visual info | Consider audio descriptions or alternative text summaries when needed. |
| Audio alerts | Visual/text equivalents present; never sound alone. |
| Animations / motion | Option to disable/reduce motion where needed; avoid disorientation or discomfort. |
| Auto-playing content | Pause/stop/mute controls matching applicable criteria. |
| Flashing content | Avoid exceeding flash thresholds per safety guidelines. |

For example, playing only a chime on "Payment successful" fails users who cannot hear; displaying text in an unannounced region may fail screen reader users.

## 12. Combining Automated Tools and Manual Testing

Automated tools quickly flag certain defects, yet cannot fully evaluate usability or accessibility.

### 12.1. What Automated Tools Help Detect

- Missing accessible names or labels in detectable structures.
- Certain heading/landmark hierarchy errors.
- Color contrast in computable scenarios.
- Invalid ARIA attribute values.
- Programmatically testable WCAG rule violations.
- Certain HTML and semantic issues.

Common tools/ecosystems include axe, Lighthouse, WAVE, and platform accessibility checkers. Pick tools matching your stack and track versions/rule sets consistently.

### 12.2. What Tools Cannot Fully Evaluate Alone

- Whether alt text conveys the image's true meaning.
- Whether labels make sense to users.
- Whether reading order matches purpose.
- Whether users complete tasks naturally.
- Whether messages are helpful and timely.
- Whether copy fits user context, language, and literacy levels.
- Whether specific users can operate the product with their assistive setups.

Therefore, **never conclude a product is accessible merely because an automated scanner reported zero issues**. Likewise, not every scanner flag is a valid defect; triage findings against context and criteria.

### 12.3. Method Comparison Matrix

| Method | Suitable For | Limitations |
|---|---|---|
| Automated scan | Rapidly catching repeatable rule violations. | False positives/negatives; lacks semantic understanding. |
| Keyboard-only | Checking operability, focus visibility, and order. | Does not simulate all assistive technologies. |
| Screen reader | Checking semantics, names, states, and reading flow. | Requires skilled testers; behavior varies by browser/SR combo. |
| Zoom / reflow / contrast | Checking presentation and visual perceivability. | Does not evaluate full workflow comprehension. |
| Expert review | Evaluating criteria, structure, and risks. | May miss issues only real users encounter. |
| Usability study with users | Observing real tasks, barriers, and assistance needs. | Requires careful recruitment, study design, and sample-limit awareness. |

## 13. Organizing Testing with Users Who Have Accessibility Needs

Evaluating with people with disabilities or assistive tech users provides vital real-world evidence. Conduct sessions respectfully, thoughtfully, and never treat participants as props merely to "prove" compliance.

### 13.1. Preparation

- Define clear tasks and research questions.
- Recruit participants aligned with relevant interaction methods.
- Ask ahead about preferred assistive tech/setups without demanding unnecessary medical diagnoses.
- Ensure invitations, consent forms, and incentives (if any) are fully accessible.
- Allow breaks, switching methods, or stopping at any time.
- Disclose recording plans and obtain explicit separate consent.
- Protect personal data, especially if tasks involve real info.

### 13.2. During Sessions

- Deliver neutral task prompts.
- Never grab the mouse or operate controls unless asked.
- Observe barriers, user workarounds, and assistance given.
- Ask what caused pauses or uncertainty.
- Never blame participants when tasks fail.
- Note successful strategies as well as failures.

### 13.3. After Sessions

- Synthesize issues by task, impact severity, and barrier type.
- Separate product bugs from local environment/setup issues.
- Clarify interpretations with participants if anything seemed ambiguous.
- Never publish identities or sensitive info without consent.
- Convert findings into action items with owners and retest plans.

A few qualitative sessions uncover critical barriers yet do not yield statistically representative rates across entire populations. Quantitative metrics require proper sample sizing and study design.

## 14. Designing Usability and Accessibility Test Cases

Example test matrix for the ticket booking journey:

| ID | Condition / Mode | Action | Expected Result |
|---|---|---|---|
| A11Y-01 | Keyboard-only | Search showtimes, pick seats, proceed to payment. | All required functions operable; focus visible and in logical order. |
| A11Y-02 | Screen reader | Navigate the seat grid. | Seat name/role/status clearly announced; unavailable seats distinguishable. |
| A11Y-03 | Zoom / reflow | Zoom in and narrow viewport. | No lost info/functionality; critical content unobstructed. |
| A11Y-04 | Contrast | Check text, focus, states, and controls. | Meets applicable thresholds/criteria; status not conveyed by color alone. |
| A11Y-05 | Form errors | Submit malformed email. | Error identified in text, linked to field, with correction guidance. |
| USE-01 | New user | Buy ticket from search to ticket retrieval. | Completes task per criteria; time/errors/assistance recorded. |
| USE-02 | Interrupted payment | Resume after timeout. | User understands status and knows to check status before retrying. |
| A11Y-06 | Reduced motion | Enable reduce-motion OS setting. | Non-essential motion reduced per designed support. |
| A11Y-07 | Assistive tech | Hear dynamic seat-hold status updates. | Key state changes announced without excessive chatter. |

Expected results must be tailored to the app, standard, device, and assistive tech chosen. Never paste a generic "accessible" expected result onto every case.

### 14.1. Test Cases Must Record Environment Details

Capture at minimum:
- Build/version, browser/OS, and viewport.
- Assistive technology and version if applicable.
- Zoom, contrast, reduce-motion, or input settings.
- Account/role and data.
- Steps, expected/actual results, and evidence.
- Conditions that could alter outcomes.

For example, a bug occurring only on a specific browser and screen reader pairing requires recording that exact pairing so the team can reproduce it.

## 15. Logging and Prioritizing Defects

An accessibility/usability finding needs sufficient context for developers and product owners to grasp its impact.

### 15.1. Finding Report Template

~~~text
FINDING ID:
BUILD / ENVIRONMENT:
PAGE / COMPONENT / USER JOURNEY:
STANDARD / CRITERION (if applicable):
USER ROLE / INPUT METHOD / ASSISTIVE TECHNOLOGY:
PRECONDITION:
STEPS TO REPRODUCE:
EXPECTED:
ACTUAL:
BARRIER / USER IMPACT:
EVIDENCE:
FREQUENCY / SCOPE:
SEVERITY / PRIORITY:
OWNER / NEXT ACTION:
RETEST METHOD:
~~~

Example:
- **Finding:** A11Y-02 — seat selection button lacks an appropriate accessible name.
- **Condition:** Web build 1.4, browser and screen reader recorded in test run.
- **Steps:** `Tab` to the seat grid, navigate to seat A12.
- **Expected:** User perceives seat ID, available/held/sold status, and selectability.
- **Actual:** Screen reader announces only "button" with no useful name or state.
- **Impact:** User cannot select seats with confidence.
- **Action:** Fix accessible name/semantics and retest with both keyboard and screen reader.

### 15.2. Prioritizing by Impact and Task Blocking

Consider:
- Are users completely blocked from an essential function?
- Does an accessible workaround exist?
- How many flows/pages/user groups are affected?
- Does it violate mandatory criteria, contracts, or regulations?
- Could it trigger wrong transactions, data loss, or irreversible actions?
- Is it reliably reproducible on supported setups?

Never prioritize solely by how many participants hit the bug in a small study. A barrier can severely block a user group even if the sample size was small.

### 15.3. Retest and Regression

After fixes:
- Retest exact reproduction steps and tech combinations.
- Verify related states: focus, selected, disabled, error, loading.
- Regress affected keyboard, screen reader, and responsive flows.
- Rerun automated scanners if relevant rules apply.
- Revalidate with users when changes significantly alter experience or comprehension.
- Record clearly whether findings are closed, still open, or conditionally accepted.

## 16. Combining Usability, Accessibility, and Release Criteria

A sound release gate never relies solely on a usability score or automated scanner count.

| Question | Evidence |
|---|---|
| Can target users complete critical tasks? | Task completion, observations, errors, and assistance rates. |
| Do essential interaction modes work? | Keyboard, screen readers, zoom, input methods, and semantics. |
| Are chosen accessibility standards met? | Criteria mapping, manual/automated results, and exceptions. |
| Are copy and states comprehensible? | Task trials, user feedback, content reviews, and error messages. |
| What severe barriers remain? | Findings, impacts, workarounds, and owners. |
| Can support/operations assist struggling users? | Support channels, help docs, monitoring, and escalation workflows. |

### 16.1. When to Delay Broad Release

Consider delaying or limiting rollout when:
- Users cannot complete an essential task using a supported access method.
- Severe barriers breach mandatory criteria or commitments.
- Checkout/booking flows could cause mistaken transactions due to inaccessible status info.
- Critical forms cannot be identified or error-corrected.
- High-risk pages/flows lack evidence.
- Exceptions lack review by authorized decision makers.

Accepting exceptions requires formal policy and authority—never turn missing evidence into a pass claim.

## 17. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Treating usability and accessibility as identical | Risks missing technical or experiential barriers | Define separate objectives and evidence, then combine |
| Running scanners alone | Misses semantics, workflows, keyboard, and real issues | Combine automated, manual, expert, and user testing |
| Testing only with a mouse | Misses keyboard/focus bugs | Test keyboard-only and relevant assistive modes |
| Checking contrast only | Misses semantics, structure, announcements, and interaction | Cover all POUR principles and complete journeys |
| Patching everything with ARIA | Can create broken semantics or conflicts | Prefer native HTML, apply ARIA carefully, test live |
| Asking users "Did you like it?" | Vague feedback lacking task evidence | Assign realistic tasks, observe, and measure clear criteria |
| Leading participants | Results fail to reflect natural behavior | Use neutral prompts and strict assistance rules |
| Testing only with internal staff | Lacks diversity in abilities and context | Recruit representative users, including assistive tech users |
| Extrapolating from tiny samples | Unsupported broad claims | State limits and match methods to questions |
| Omitting assistive tech versions | Bugs become irreproducible | Log device, OS, browser, and assistive tech versions |

## 18. Practice Exercise

### Scenario

A ticketing app receives these reported issues:
- Keyboard users cannot open the seat picker.
- Screen reader reads every seat as "button" without seat ID or status.
- Users at 200% zoom cannot see the confirm button because a sticky bar covers it.
- Some new users click "Hold seat" thinking they already bought the ticket.
- Automated tools report zero errors on this page.

**Tasks:**

1. Classify each issue under usability, accessibility, or both.
2. Identify relevant POUR principles.
3. Propose test cases, modes, and expected results for each issue.
4. Explain why clean automated scanner output is insufficient to declare the page compliant.
5. Propose release criteria and evidence needed before launch.

### Suggested Solutions

| Issue | Classification / Principle | Test and Expected Result |
|---|---|---|
| Cannot open seat picker via keyboard | Accessibility — Operable; also hurts usability | Keyboard-only: open, navigate, select, and confirm seats via keys; focus visible and state updates. |
| Screen reader reads only "button" | Accessibility — Perceivable / Robust | Screen reader: every seat exposes clear name, role, and status sufficient for choice. |
| Button obscured at 200% zoom | Accessibility — Perceivable / Operable; usability | Zoom/reflow: confirm button stays visible and operable with zero lost info/functionality. |
| Confusing seat hold with ticket purchase | Usability and potentially accessibility | Task trial: users accurately explain status, know payment is still required, and identify final result. |

Scanners may not detect that a button is covered at a specific viewport, that an accessible name exists yet is meaningless, or that technically valid copy confuses users. Manual testing, screen readers, zoom checks, and user research remain essential.

Before release, the team needs evidence for keyboard seat selection, screen reader names/states, unobstructed reflow/focus, and clear user distinction between holding and paying. Each finding needs an owner, retest, and residual risk decision.

## 19. Usability and Accessibility Testing Checklist

### Usability
- [ ] Tasks reflect real user goals?
- [ ] Participants match target roles and contexts?
- [ ] Task completion, time, errors, and assistance logged per definitions?
- [ ] Facilitators avoid leading participants?
- [ ] Feedback tied to specific tasks and findings?

### Accessibility
- [ ] Standard, version, conformance level, and scope defined?
- [ ] All four POUR principles considered?
- [ ] Essential functions operable by keyboard?
- [ ] Focus visible, logically ordered, and unobstructed?
- [ ] Names/roles/values, labels, headings, and landmarks appropriate?
- [ ] Screen readers announce critical content and state changes?
- [ ] Contrast, zoom, reflow, and color independence verified?
- [ ] Forms, errors, instructions, video/audio, and motion evaluated per scope?
- [ ] Manual checks performed with assistive tech and suitable users?

### Conclusions and Tracking
- [ ] Tools, rule sets, builds, browsers, and assistive tech recorded?
- [ ] Findings include expected/actual, impact, and reproduction steps?
- [ ] False positives/accepted exceptions have rationale and owners?
- [ ] Retests/regression performed after fixes?
- [ ] Residual risks and sample/environment limits reported?
- [ ] Release decisions made by authorized owners based on evidence?

## 20. Takeaways

**Usability testing** checks whether users can accomplish tasks effectively and comprehensibly. **Accessibility testing** checks whether users with diverse abilities, interaction methods, and assistive technologies can access and use the product. The two overlap yet never replace each other.

Combine POUR principles, applicable criteria, automated scans, keyboard checks, screen readers, zoom/reflow checks, expert reviews, and user testing. Automated tools flag repeatable patterns; real-world usability and accessibility evidence requires observing live interaction and context.

Before declaring an experience ready, ask: **"Who can complete the task, through which methods, facing what barriers, based on which criteria and evidence, and who still risks being left behind?"**
