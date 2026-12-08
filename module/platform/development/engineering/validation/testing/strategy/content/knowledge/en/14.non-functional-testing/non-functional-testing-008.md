# Defining Accessibility Testing Requirements and Scope

Within the `VALIDATION_TESTING_STRATEGY` module, accessibility testing (often abbreviated as a11y testing) verifies that users can perceive information, navigate, understand, and use a product across diverse conditions and interaction modes, including when using assistive technology. Accessibility is a product quality attribute and directly affects whether users can complete business tasks.

Scope cannot be defined merely by running a scanning tool against a web page. Automated tools detect certain structural, label, contrast, or attribute errors, yet struggle to judge content meaning, reading order, keyboard operability, screen-reader experience, and workflow clarity. Testing scope must be built from requirements, users, critical journeys, supported platforms, applicable standards, and risk levels.

This lesson presents how to define accessibility requirements, select applicable standards and conformance levels, identify journeys and components to test, balance automated and manual testing, select assistive technologies, specify evidence, and document residual risks. The aim is turning accessibility expectations into verifiable conditions and a test scope matched to the product.

## 1. Understanding Accessibility and Testing Goals

### 1.1. What Is Accessibility?

Accessibility is the extent to which a product, service, or content can be perceived, understood, and used by diverse people, including people with disabilities or varied access needs. Those needs may involve vision, hearing, motor control, speech, cognition, learning, or neurology; they may also be temporary or situational.

Examples:

- Blind users can use screen readers to hear control names, roles, states, and content.
- Low-vision users can zoom text or raise contrast while still reading and interacting cleanly.
- Motor-impaired users can use keyboards or switch devices instead of mice and complex touch gestures.
- Deaf or hard-of-hearing users can access video content via captions and audio content via transcripts.
- Users with cognitive challenges may need plain language, consistent layouts, clear instructions, and specific error messages.
- Motion-sensitive users may need reduced animations or avoidance of distracting flashing content.

Accessibility does not serve only a small niche. Features like captions help in noisy rooms; keyboard navigation helps when a pointing device breaks; clear copy helps users under stress or on tiny screens.

### 1.2. Goals of Accessibility Testing

Testing must answer practical questions:

- Can users find and perceive vital information?
- Can they navigate and finish tasks with supported interaction methods?
- Can assistive technologies interpret names, roles, values, states, and content order?
- Are notifications, errors, and state changes communicated?
- Can content be read and understood at required sizes, contrast, and layouts?
- Do users have enough time and control when sessions expire or content auto-updates?
- Can critical journeys complete without being blocked by an access barrier?

An attractive page or a clean automated scan does not guarantee accessibility. Test actual task completion—such as registering, searching, ordering, paying, submitting forms, or viewing reports.

### 1.3. Accessibility Is a Product Requirement, Not Just Frontend Work

Accessibility defects can stem from many layers:

| Layer | Example issue | Verification approach |
|---|---|---|
| Content | Confusing instructions, images missing alt text | Content and context review |
| Design | Low contrast, information conveyed by color alone | Visual and design-rule inspection |
| Interface | Controls missing accessible names, lost focus | DOM/accessibility tree and assistive-tech checks |
| Interaction | Unusable by keyboard or touch | Input-method testing |
| Business logic | CAPTCHA lacking accessible alternatives, unextendable timeouts | Workflow and policy review |
| Data | Statuses or errors not announced to assistive tech | Dynamic update and status-announcement checks |
| Platform | App incompatible with screen readers on supported devices | Testing across device and assistive-tech matrix |

Therefore, accessibility requirements belong across analysis, design, content, development, testing, and operations.

## 2. Selecting Applicable Standards and Conformance Levels

### 2.1. WCAG and the Four Core Principles

The W3C Web Content Accessibility Guidelines (WCAG) are widely used for evaluating web content accessibility. WCAG organizes criteria around four principles, often called POUR:

- **Perceivable:** information and UI components must be presented in ways users can perceive.
- **Operable:** UI components and navigation must be operable.
- **Understandable:** information and UI operation must be clear and predictable.
- **Robust:** content must be reliably interpreted by current and future browsers and assistive technologies.

These four principles help teams categorize requirements and catch gaps. They do not replace reading specific success criteria in the WCAG version chosen by the project.

### 2.2. Choosing the Right Version and Conformance Level

WCAG defines versions and conformance levels. Levels A, AA, and AAA indicate rising strictness. Across many web projects, WCAG 2.2 Level AA serves as a common target, though actual targets must align with laws, contracts, organizational policies, markets, and product scope.

- **Level A:** baseline criteria removing severe barriers.
- **Level AA:** adds criteria commonly used as practical targets for most products.
- **Level AAA:** stricter criteria; not always feasible or uniformly applicable across all content.

Do not declare a product "WCAG compliant" without specifying the version, conformance level, page or flow scope, evaluation method, and accepted exceptions. If governed by specific regulations, confirm the exact referenced standard and version with legal or authorized decision makers.

WCAG targets web content. Native apps, PDFs, kiosks, embedded devices, or third-party content may require additional standards, platform guidelines, and evaluation methods.

### 2.3. Turning Standards into Project Requirements

Do not apply every criterion blindly to every feature without context. Specify:

1. Applicable guideline version.
2. Target conformance level.
3. In-scope product types and platforms.
4. Journeys, pages, content, and components evaluated.
5. Which criteria apply, do not apply, or need custom evaluation.
6. Required evidence and approval authority.
7. Handling of third-party content or exceptions.

Example project requirements:

| Requirement item | Illustrative detail |
|---|---|
| Standard | WCAG 2.2 |
| Target | Level AA for defined web application scope |
| Platforms | Browsers and devices in support matrix |
| Priority journeys | Login, search, order placement, checkout, account management |
| Methods | Automated scans, manual review, keyboard, screen readers, and zoom |
| Evidence | Criteria checklist, per-journey results, defects, and supporting artifacts |
| Exceptions | Document scope, rationale, approver, and remediation plan |

This table illustrates how to document requirements, not a claim that one configuration fits every organization.

### 2.4. Distinguishing Standards Conformance from Real Usability

Passing technical criteria is a vital baseline, yet does not automatically guarantee a good experience for everyone. A properly labeled form may still use baffling jargon; a keyboard-navigable page may still have a confusing focus order; a chart with alt text may omit meaningful data insights.

Therefore, combine:

- Evaluation against standard success criteria.
- Task and real-workflow testing.
- Testing with assistive technologies.
- Feedback from users with diverse access needs where feasible.

## 3. Identifying Users, Tasks, and Priority Journeys

### 3.1. Starting from Jobs Users Need to Finish

Identify key actors, goals, and tasks instead of merely listing screens. Example for an e-commerce platform:

| User or need | Task | Barriers to look for |
|---|---|---|
| Screen-reader user | Find products and place orders | Missing control names, broken reading order, silent alerts |
| Keyboard-only user | Log in, pick products, check out | Invisible focus, controls unreachable via keyboard |
| Magnification user | Read details and finish forms | Horizontal overflow, obscured or overlapping buttons |
| Hard-of-hearing user | Watch product intro videos | Missing captions or audio-only information |
| Plain-language user | Create account and handle errors | Vague instructions, errors failing to explain fixes |
| Mobile user | Browse and order via touch or assistive tech | Small tap targets, complex gestures, broken labels |

Do not assume everyone in one group interacts identically. Needs and assistive tools vary widely; the test matrix should focus on interaction modes and risks relevant to the product.

### 3.2. Selecting High-Consequence Journeys

Prioritize tasks users must finish to access services or benefits:

- Registration, login, and account recovery.
- Searching, filtering, and reading information.
- Ordering, paying, and receiving confirmation.
- Submitting requests, uploading documents, or completing forms.
- Managing profiles, privacy, and settings.
- Scheduling, canceling, or changing services.
- Viewing statuses, notifications, and reports.
- Contacting support or resolving issues.

A defect on login or checkout can block the entire journey. Prioritize by impact on task completion, usage frequency, data sensitivity, and availability of alternatives.

### 3.3. Covering All States of Each Journey

For each task, inspect:

- Initial state and access conditions.
- Happy path.
- Invalid data and validation errors.
- Loading, waiting, or async processing states.
- Empty results or no-data states.
- Alerts, confirmations, and dialogs.
- Error states and recovery paths.
- Session timeouts or auto-updating content.
- Completion outcomes and confirmation evidence.

For example, a registration form requires more than testing empty inputs. Verify users can locate errors, understand fixes, retain valid entries, and tell when registration succeeded.

### 3.4. Identifying Content Beyond Main Web UI

Accessibility scope may need to cover:

- Transactional emails and notifications.
- PDFs, invoices, reports, and downloadable documents.
- Video, audio, captions, and transcripts.
- Charts, maps, canvases, or visual content.
- CAPTCHAs, widgets, and embedded third-party content.
- Help docs, guides, and error pages.
- System alerts and dynamically generated content.

Do not test only primary HTML pages if users must download documents or interact with embedded widgets to finish work.

## 4. Identifying Criterion Groups to Test

Exact criteria depend on the selected WCAG version and level. The groups below guide initial scoping; for formal conformance, verify against official success criteria and applicability conditions.

### 4.1. Perceivable Content

Check whether information can be perceived through multiple senses:

- Meaningful images carry purpose-appropriate alt text.
- Decorative images are properly ignored by assistive technology.
- Videos include captions for dialogue and key sounds.
- Audio content includes accurate transcripts.
- Information is not conveyed solely via color, shape, location, or sound.
- Text and UI controls meet applicable contrast ratios.
- Content remains readable when zoomed or with adjusted text spacing per criteria.
- Media includes accessible controls and avoids disruptive auto-play audio.
- Charts and visuals offer equivalent ways to grasp the data.

Example: required fields must not rely solely on a red border; add text labels or semantic indicators making the requirement explicit.

### 4.2. Operable Interactions

Check whether users can control and navigate:

- All required functionality works via keyboard where standards apply.
- No keyboard traps prevent focus from escaping.
- Focus order makes sense and follows content sequence.
- Focus indicator stays clearly visible while navigating.
- Elements are not obscured by sticky headers, dialogs, or overlays.
- Sufficient time or extension mechanisms exist where needed.
- Motion, blinking, or auto-updates can be paused, stopped, or controlled per criteria.
- Touch targets meet size and spacing criteria where applicable.
- Complex gestures offer simple alternatives when required.

Example: users must be able to open menus, pick products, change quantities, submit forms, and close dialogs using only a keyboard.

### 4.3. Understandable Content and Behavior

Check clarity and consistency of content and operation:

- Primary page or content language is properly declared.
- Inline language changes are marked where needed.
- Labels, instructions, and control names are clear.
- Navigation and naming stay consistent.
- Invalid inputs are identified and described in text.
- Error-fix suggestions are provided when appropriate.
- High-consequence actions allow review, confirmation, or reversal per criteria.
- Components behave predictably.

Example: "Invalid input" is insufficient without identifying which field failed and how to fix it.

### 4.4. Compatibility with Assistive Technology

Check structure and semantics exposed by browsers or platforms to assistive tools:

- Controls expose proper accessible names.
- Roles and states are announced accurately.
- Relationships across labels, descriptions, field groups, and errors are exposed.
- Reading order is meaningful.
- Headings and landmarks aid navigation.
- Dynamic status updates are announced when needed.
- Custom components supply proper semantics.
- DOM or accessibility-tree updates do not lose focus or vital context.

Do not sprinkle ARIA merely to silence automated scanner warnings. Prefer native semantic HTML; use ARIA only when necessary and test with real assistive technologies.

## 5. Scoping by UI Component

Certain components carry high accessibility risk due to rich interactions or dynamic states.

### 5.1. Navigation, Menus, and Links

Verify:

- Links carry descriptive destination names.
- Menus open, close, and navigate via supported input methods.
- Open/closed states are announced.
- Focus enters and exits menus logically.
- Skip links work where needed.
- Heading and landmark hierarchy supports navigation.
- Links are not distinguished by color alone unless meeting criteria.

### 5.2. Forms

Verify:

- Every field has a properly associated label.
- Instructions and expected formats are announced.
- Required fields are identified in text or semantics.
- Errors associate with fields and announce cleanly.
- On failed submission, focus or alerts guide users to errors.
- Valid entered values are preserved rather than wiped unnecessarily.
- Field groups have clear names and relationships.
- CAPTCHAs or verification checks offer accessible alternatives.
- Previously supplied data is not unnecessarily re-requested when restricted by criteria.

### 5.3. Dialogs, Modals, and Popovers

Verify:

- On open, title and role are announced.
- Focus moves inside the interactive region appropriately.
- Users can operate and dismiss via supported methods.
- Focus returns to a logical trigger element on close.
- Background content is inert/suppressed while modal is open.
- Focus never leaks behind or stays trapped outside.
- Content remains unclipped when zoomed.

### 5.4. Tables, Lists, and Complex Data

Verify:

- Headers and row/column structures are exposed programmatically.
- Header-to-cell associations are clear.
- Tables remain navigable on small screens.
- Spaces or decorative characters are not used to fake layout structure.
- Equivalents or summaries exist for dense complex data.
- Sort and filter outcomes are announced on update.

### 5.5. Custom Components

For comboboxes, date pickers, tabs, trees, sliders, or custom widgets, check:

- Role and accessible name.
- Open, closed, selected, and disabled states.
- Arrow and shortcut keys matching expected interaction patterns.
- Focus management and operation order.
- Value-change announcements.
- Behavior across target screen readers and devices.

Custom components carry higher risk than native HTML controls because teams must re-implement default platform behaviors themselves. Prefer native controls or vetted libraries whenever possible, and still verify within product context.

## 6. Choosing Automated and Manual Testing Methods

### 6.1. Automated Checks

Automated tools help spot:

- Missing attributes or accessible names in certain cases.
- Broken heading or landmark hierarchies.
- Computable color-contrast failures.
- Invalid ARIA roles or attributes.
- Certain structural and semantic violations.
- Issues detectable directly from DOM or accessibility tree.

Automated checks fit repeated runs on pull requests, CI, or representative pages. However, they cannot reliably confirm:

- Whether alt text accurately conveys image purpose.
- Whether reading order makes business sense.
- Whether focus stays easy to track and unobstructed across all states.
- Whether full journeys can finish via keyboard.
- Whether screen readers announce info clearly in understandable order.
- Whether instructions, copy, and error messages are easy to understand.
- Whether real users can finish their work.

Automated scan results never equal accessibility certification.

### 6.2. Manual Checks

Manual activities typically include:

- Keyboard-only navigation across full journeys.
- Checking focus visibility, focus order, and escape paths.
- Using screen readers to inspect structure, labels, states, and alerts.
- Zooming content and checking reflow.
- Checking contrast and focus indicators visually.
- Disabling CSS or viewing alternative layouts when relevant.
- Checking captions, transcripts, and media controls.
- Reviewing copy, language clarity, and instructions.
- Testing with users having diverse access needs when feasible.

Manual does not mean visual inspection alone. Checks require keyboards, screen readers, OS accessibility settings, and real devices.

### 6.3. Layering Across Testing Tiers

| Tier | Suitable checks |
|---|---|
| Component | Accessible names, roles, states, labels, and component keyboard behavior |
| Page / feature | Headings, landmarks, focus order, form errors, dynamic alerts |
| Journey / E2E | End-to-end task completion via keyboard or assistive tech |
| System / platform | Browser, device, OS, and assistive-tech compatibility |
| Content review | Language, alt text, captions, instructions, and documents |

Do not rely on a single tier. Component bugs surface early; journey bugs need end-to-end context; content issues need human judgment.

## 7. Selecting Assistive Technologies and Platform Matrix

### 7.1. Defining Supported Combinations to Test

You cannot test every browser, OS, device, and assistive tool. Build a matrix from target users, supported platforms, and risk.

Web example:

| Platform | Assistive tech / method | Objective |
|---|---|---|
| Windows + supported browsers | NVDA or JAWS per product matrix | Verify reading, navigation, and forms |
| macOS + supported browsers | VoiceOver | Verify accessibility tree and interactions |
| iOS | VoiceOver and touch controls | Verify native apps or mobile web |
| Android | TalkBack | Verify names, roles, states, and gestures |
| Desktop | Keyboard only, no mouse | Confirm navigation and controls |
| Browser zoom | Zoom and reflow | Confirm content stays readable and usable |

Real matrices must reflect the browser, OS, and assistive-tool combinations committed by organizational policy. Software updates shift behavior; always log versions when reporting.

### 7.2. Keyboard Testing

A basic walkthrough:

1. Use Tab and Shift+Tab to step through interactive controls.
2. Track focus position at every step.
3. Press Enter or Space to activate controls appropriately.
4. Use arrow keys or shortcuts matching widget interaction patterns.
5. Open and close menus, dialogs, dropdowns, and custom widgets.
6. Confirm zero keyboard traps.
7. Verify focus is never hidden behind headers, footers, or overlays.
8. Complete an entire critical journey without touching a mouse.

Do not stop after tabbing through the landing page. Exercise dynamic states and error branches where focus often gets lost after DOM updates.

### 7.3. Screen-Reader Testing

Focus on:

- Control names, roles, and states.
- Headings, landmarks, and reading sequence.
- Form field labels and descriptions.
- Error and status announcements.
- Dynamically loaded content.
- Dialogs, menus, and custom widgets.
- Avoiding image-only or color-only information.
- Completing tasks without looking at the visual screen.

Log exact assistive-tech names and versions. Passing on one screen reader does not automatically guarantee compatibility across other combinations.

### 7.4. Zoom and Reflow Testing

Test at zoom levels and font scales required by standards or project rules. Inspect:

- No clipped or overlapping text.
- No lost content or hidden functionality.
- No two-dimensional horizontal scrolling on standard content under applicable criteria, except content requiring two-dimensional layout.
- Menus and dialogs remain usable.
- Buttons and inputs stay unobstructed.
- Users can finish tasks without resetting zoom to default.

Distinguish full-page zoom from text-only resizing or spacing overrides; each surfaces different layout bugs.

### 7.5. Mobile Testing

Beyond screen readers, check:

- Touch target sizes and spacing.
- Alternatives for drag, swipe, or multi-finger gestures.
- Orientation support and responsive layout.
- Whether virtual keyboards obscure inputs or action buttons.
- Focus and scroll behavior when dialogs or validation errors appear.
- Voice control or switch access if in scope.
- OS font-scaling and accessibility settings.

## 8. Turning Accessibility Requirements into Test Criteria

Testable requirements state condition, action, and observable outcome. Avoid vague lines like "UI must be disability-friendly."

### 8.1. Acceptance Criteria Examples

| Goal | Verifiable criterion | Evidence |
|---|---|---|
| Control name recognition | Every field and button has a purpose-fitting accessible name | Accessibility tree and screen reader |
| Keyboard usage | Users finish registration using only a keyboard | Walkthrough video or checklist, final state |
| Visible focus | Focus remains visibly marked and unobstructed at every step | Screenshots of focus states |
| Form errors | On invalid input, errors appear in text and link to fields | DOM, accessibility tree, and spoken alert |
| Video content | Dialogue and key sounds have synchronized captions | Caption review and playback |
| Zoom | Content and features stay usable at target zoom level | Screenshots and journey outcomes |
| Contrast | Text and UI elements meet applicable ratios | Contrast measurements and live states |
| Dynamic updates | Status updates reach assistive tech when needed | Screen-reader verification |

Specific numeric thresholds must match the chosen WCAG version or standard. This table shows how to link criteria to evidence, not a substitute for official criteria lists.

### 8.2. Given–When–Then Example

~~~gherkin
Feature: Accessible account registration

  Scenario: User completes registration using only keyboard
    Given the registration page has loaded
      And the user has not entered data
    When the user navigates using Tab and Shift+Tab
      And fills required fields
      And submits the form via keyboard
    Then all required controls can receive focus
      And focus location remains visible
      And errors are described in text if data is invalid
      And when data is valid, the account is created
      And completion status is announced
~~~

This scenario may split into separate test cases: happy-path verification, form error checks, and screen-reader announcement checks. Splitting eases bug diagnosis and sharpens evidence.

### 8.3. Recording Environment Conditions

For each test case, log:

- App and page version.
- Browser, OS, and device.
- Assistive technology and version.
- Zoom, contrast, or reduced-motion settings if relevant.
- Language and test data.
- Initial state.
- Execution steps.
- Expected vs. actual behavior.
- Evidence and test limitations.

## 9. Risk Analysis and Scope Prioritization

Not every page carries equal risk. Prioritize by likelihood of blocking users from vital tasks, consequence severity, and number of people affected.

### 9.1. Assessment Factors

- **Task criticality:** does it touch login, payment, benefits, personal data, or core services?
- **Blocking severity:** can users finish via another path?
- **Blast radius:** does the bug affect one page, shared components, or full journeys?
- **Frequency:** how often is the task or component used?
- **Discoverability:** can users recognize and work around the issue?
- **Alternative access:** does a practical, equivalent alternative exist without imposing extra burden?
- **Compliance mandates:** do mandatory standards or legal obligations apply?

### 9.2. Suggested Priority Matrix

| Level | Example | Handling |
|---|---|---|
| Critical | Unable to log in, pay, or submit requests with assistive tech; vital content unperceivable | Block journey acceptance until resolved or formally waived |
| High | Shared component breaks navigation or reading across many pages | Prioritize fixing shared component and regress dependent pages |
| Medium | Workaround exists for content or action, but creates heavy friction | Plan fix with defined scope and owner |
| Low | Minor impact on tasks, easy to notice, usable workaround exists | Track in improvement backlog |

An alternative method counts as equivalent only when users can genuinely access it, complete their task, and are not forced to disclose private info or endure unreasonable hurdles.

### 9.3. Defining Minimum and Extended Scope

Minimum scope should cover:

- Core journeys and major states.
- Shared components such as navigation, forms, dialogs, and notifications.
- Committed input methods.
- A representative assistive-technology matrix.
- Mandatory criteria per standards and policy.

Extended scope can cover:

- Less common yet high-consequence journeys.
- Additional browsers, devices, and assistive tools.
- PDFs, videos, charts, and third-party widgets.
- Testing with users having diverse access needs.
- Edge cases involving timing, motion, auth, and live-updating data.

## 10. Defect Reporting and Evidence Evaluation

### 10.1. Defect Report Contents

An accessibility defect report should include:

- Defect ID and priority.
- Affected page, component, and journey.
- Related criterion or requirement.
- Affected user group or interaction mode.
- Environment, browser, OS, and assistive technology.
- Preconditions and reproduction steps.
- Expected vs. actual result.
- Evidence such as screenshots, videos, accessibility trees, logs, or interaction notes.
- Impact on task completion.
- Suggested fix direction if root cause is known.

Avoid filing screenshot-only bugs for screen-reader or focus-order issues. Describe precisely what the assistive tool announced or which action failed.

### 10.2. Separating Tool False Positives from Product Bugs

Automated tools can raise alerts irrelevant to context or miss real user barriers. During triage:

1. Identify the rule and criterion flagged by the tool.
2. Inspect the component in live context.
3. Verify manually or with assistive technology.
4. Record conclusion: confirmed bug, justified false positive, insufficient evidence, or out-of-scope issue.
5. If a rule creates noise, tune configuration transparently and document why.

Never close a confirmed user-impacting bug simply because an automated scanner stayed silent.

### 10.3. Evaluating Results by Journey

A journey counts as validated only when users can complete the goal and applicable criteria have been verified. Reports should state:

- Tested journeys and platforms.
- Assistive technologies and input methods used.
- Criteria passed, failed, blocked, or untested.
- Blockers stopping users from completing tasks.
- Limits of tooling and the test matrix.
- Residual risks and authorized acceptors.

Never use a single automated scan percentage as the sole conclusion on product accessibility.

## 11. Integrating Accessibility Testing into the SDLC

### 11.1. During Analysis and Design

- Capture accessibility requirements alongside functional requirements.
- Select applicable standard and conformance level.
- Review users, tasks, and interaction modes.
- Design semantics, focus, announcements, and copy upfront.
- Audit shared components and UI libraries.
- Define acceptance criteria and evidence sources.

### 11.2. During Development

- Use semantic HTML and native controls where appropriate.
- Maintain labels, states, and component relationships.
- Manage focus properly on dynamic content updates.
- Avoid conveying information by color or visuals alone.
- Run formatters, linters, and appropriate accessibility checks.
- Review alt text, captions, and error messages.

### 11.3. During CI and Testing

- Run automated checks on modified pages or components.
- Use component tests to assert semantics and states.
- Manually keyboard-test priority journeys.
- Run screen-reader checks across the selected matrix.
- Test zoom, reflow, and error states.
- Track new and regression defects in shared components.

### 11.4. Pre-Release and Post-Release

- Audit high-risk journeys on release candidate builds.
- Confirm blocking bugs are resolved or formally dispositioned.
- Check third-party content and widgets.
- Maintain feedback and accessibility bug reporting channels.
- Track platform, browser, and assistive-technology updates.
- Re-evaluate when adding new journeys, components, or content.

## 12. Common Mistakes

1. **Running only automated scanners:** misses content meaning, focus, keyboard, and screen-reader experience issues.
2. **Testing only the homepage:** overlooks critical journeys like login, checkout, or form submissions.
3. **Focusing only on vision:** neglects motor, auditory, cognitive needs, and assistive technologies.
4. **Treating ARIA as a default fix:** applies improper semantics or breaks native control behavior.
5. **Testing only initial state:** ignores dialogs, errors, dynamic loading, post-update focus, and timeouts.
6. **Generalizing from one assistive-tech pairing:** ignores the broader platform matrix committed by the product.
7. **Equating checklist compliance with good experience:** misses whether users can actually finish real work.
8. **Ignoring non-HTML content:** misses PDFs, videos, emails, charts, or third-party widgets.
9. **Omitting environment versions:** makes bugs hard to reproduce and results non-comparable.
10. **Accepting non-equivalent workarounds:** forces users to rely on others or endure complex extra steps for the same task.
11. **Failing to prioritize blockers:** fixes cosmetic tweaks ahead of bugs preventing login or payment.
12. **Dropping post-release checks:** new components or content quietly reintroduce barriers.

## 13. Accessibility Scoping Checklist

- [ ] Users, access needs, and critical tasks are identified.
- [ ] Standard version, conformance level, and adoption basis are chosen.
- [ ] In-scope platforms, browsers, devices, and assistive technologies are listed.
- [ ] Journeys, states, error branches, and related content are cataloged.
- [ ] Four principles—perceivable, operable, understandable, and robust—are considered.
- [ ] Keyboard, focus, semantics, labels, and announcement requirements are defined.
- [ ] Contrast, zoom, reflow, captions, and alt text are addressed.
- [ ] Components and journeys for automated vs. manual checks are chosen.
- [ ] Tests requiring real screen readers or assistive hardware are identified.
- [ ] Observable acceptance criteria and evidence sources are documented.
- [ ] Defects are prioritized by blocking severity, impact, and scope.
- [ ] Third-party content/components and test limitations are clearly noted.
- [ ] Owners, defect statuses, and residual-risk acceptance rules are defined.
- [ ] Accessibility checks are embedded in reviews, CI, regression, and releases.
- [ ] Feedback channels and change-triggered re-evaluations are in place.

Properly defining accessibility requirements and testing scope lets teams prove users can complete work via supported interaction modes. Combining applicable standards, automated checks, manual inspections, assistive technologies, and journey evaluation yields better-grounded accessibility conclusions and a truer reflection of real user experience.
