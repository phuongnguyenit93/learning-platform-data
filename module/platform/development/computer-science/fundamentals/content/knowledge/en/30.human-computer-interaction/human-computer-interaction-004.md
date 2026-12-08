# Error Prevention, Error Messages, and Recovery Support

## Learning Objectives

After this lesson, learners can:

1. Distinguish user action slips, mistakes caused by misunderstanding how the system works, and technical errors arising inside the system.
2. Design interfaces to **prevent errors** using sensible constraints, clear signifiers, timely feedback, and safe defaults.
3. Write **error messages** that clarify what happened, what is affected, and what users can do next.
4. Select appropriate **recovery** mechanisms such as inline correction, undo, retry, draft saving, session restoration, or contacting support.
5. Connect interaction design to computer science concepts: input validation, state machines, transactions, idempotency, and network error handling.
6. Test and measure error prevention, error detection, and post-error task completion, including for users relying on keyboards or assistive technologies.

This lesson belongs to the **Human-Computer Interaction** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. Its goal is to connect algorithmic thinking, logic, information representation, programs, networks, and databases with the lived experience of real people using software.

## 1. What Is an Error in Human-Computer Interaction?

Someone booking a train ticket picks the wrong date, someone filling a form omits a postal code, or a user clicks "Pay" and loses network connectivity. Each situation blocks the user's goal, yet the causes and remedies differ.

In Human–Computer Interaction (**HCI**), an "error" is not only a program crash. Errors occur when:

- A user selects or enters an action that does not match their goal.
- The interface causes users to misinterpret a button's meaning, state, or workflow.
- The software rejects valid data due to overly rigid validation.
- A valid operation fails to complete due to network drops, expired sessions, data conflicts, or service outages.
- The system completes the action without clearly reporting the result, leaving users unsure whether to redo it.

**Design responsibility:** help users reach their goal under real-world conditions, even when they lack experience, are distracted, mistype, or encounter failures. A good interface lowers the likelihood of errors and supports recovery when errors still happen.

### 1.1. Slips, Mistakes, and System Errors

Three categories help analyze root causes:

| Category | Characteristics | Examples | Primary Remedies |
|---|---|---|---|
| **Slips** — execution errors | User has the right goal but executes the wrong action | Clicking "Delete" instead of "Save", mistyping a digit | Improve visual distinction, constrain risky actions, offer undo, confirm when needed. |
| **Mistakes** — conceptual or decision errors | User builds a flawed plan due to misunderstanding the system or info | Thinking "Save draft" submitted the application; misreading time zones | Clarify mental models, labels, context, preview outcomes, and give timely guidance. |
| **Technical/system errors** | System fails to carry out the operation as expected | Timeout, storage write failure, version conflict | Report accurate state, preserve data, support safe retry and recovery paths. |

One incident can have multiple causes. If a "Submit" button sits right next to "Cancel", a user clicking the wrong one is a slip, yet the layout also contributed to the error. Do not automatically blame incidents on "careless users".

### 1.2. Distinguishing Errors, Error Detection, and Consequences

- **Input error:** a field fails a rule, such as an email missing a required symbol.
- **Action error:** an action mismatches the goal, such as picking the wrong recipient account.
- **Execution error:** a valid request fails during server processing.
- **Consequences:** lost data, wasted time, rework, duplicate payments, or wrong decisions.

The same input error might cost only a few seconds if the system pinpoints how to fix it, or cause a user to abandon the flow if the form wipes out all entered fields. Evaluating a design must therefore account for **severity and recoverability**, not merely count error messages.

## 2. Interaction Cycle: Action, Feedback, and Adjustment

Users typically move through a loop: forming a goal, choosing an action, executing it, observing feedback, comparing the result against the goal, and deciding what to do next.

~~~mermaid
flowchart LR
    A[User goal] --> B[Choose action]
    B --> C[Execute action]
    C --> D[System processes]
    D --> E[Feedback displayed]
    E --> F[User evaluates outcome]
    F -->|Needs adjustment| B
    F -->|Goal achieved| G[Done]
~~~

Risks appear at multiple points:

- **Before action:** unclear labels, overly similar controls, hidden rules.
- **During action:** error-prone inputs, buttons clicked repeatedly, lack of validation assistance.
- **After action:** missing processing indicator, vague error notices, wiped data, or uncertainty over whether the request was received.

Three corresponding layers of design are:

1. **Prevention:** make valid options easy to recognize and wrong actions hard to trigger.
2. **Detection and explanation:** inform users of the specific problem at the right moment in understandable language.
3. **Recovery support:** preserve work, offer next steps, and provide a path back to a valid state.

All three must be considered from initial task-flow design, not added as error messages after coding is finished.

## 3. Preventing Errors Before the User Clicks

### 3.1. Clearly Show the Meaning and Result of Actions

Labels such as "OK", "Confirm", or "Continue" often lack context. For important actions, describe the outcome clearly:

| Less Clear | Clearer in Context |
|---|---|
| "OK" in a file deletion dialog | "Delete 3 files" |
| "Confirm" on a checkout page | "Place order and pay" |
| "Submit" on a form | "Submit application" |
| "Cancel" next to a save button | "Discard unsaved changes" |

Labels must reflect **actual behavior**. If the system only creates an order awaiting payment, do not label it "Paid".

A **signifier** (a cue indicating how to interact)—such as clear button styling, appropriate cursors, field labels, or icons with text—helps users spot controls. Actual *affordance* must match what the UI suggests.

### 3.2. Sensible Constraints Instead of Guessing

**Constraints** narrow choices to reduce invalid actions:

- Allow selecting dates only within valid ranges if the schedule truly knows those bounds.
- Show only shipping methods supported for the selected address.
- For item quantities, use numeric controls with appropriate min/max guidance, while still validating on the server.
- When the user picks "In-store pickup", show store selection instead of forcing unnecessary shipping address fields.

However, rigid constraints can introduce new errors. If a calendar blocks dates because availability has not finished loading, users may think no slots remain. Distinguish **loading**, **no options available**, and **invalid**.

**Never use disabled state as the sole explanation.** A disabled button without clear indication of how to re-enable it feels like a "broken UI". When appropriate, display missing requirements right near the button.

### 3.3. Safe Defaults

Defaults should minimize risk if users leave them unchanged:

- Keeping personal data private can be an appropriate default depending on context.
- For bulk notifications, default to "Preview" before actual sending.
- Document editors should clearly distinguish saved changes from drafts.

Avoid pre-checking options with legal, financial, or data-consent implications without explicit user choice. "Safe" covers both user autonomy and real-world impact, not merely reducing clicks.

### 3.4. Prevent Errors Using Recognition Rather Than Recall

Users make mistakes when forced to recall codes, field names, or rules from another screen. Help them **recognize** information right at the decision point:

- Display expected format directly beneath the input field.
- Provide valid example values, clearly distinguishing examples from real user input.
- Keep field labels visible even after text is entered; never rely on placeholders as the sole label.
- Display units (kg, MB, VND) instead of making users guess.
- When displaying times, state the time zone clearly.
- Let users review order items, delivery address, and total fees before hard-to-reverse actions.

This technique ties into **information representation**: the same value can be interpreted differently without units, data types, or context.

### 3.5. Immediate Feedback and System Status

When users act, the interface should communicate:

- Whether the system **received** the action.
- Whether the task is **in progress** or finished.
- Whether the outcome **succeeded**, **failed**, or is **undetermined**.
- Whether they can continue, cancel, or retry.

For example, when uploading a file, display filename, size, measurable progress, and statuses like "Uploading", "Saved", or "Upload failed". An indefinite spinner without context only leaves users waiting or clicking again.

Feedback must match the real system state. Never display "Saved" merely because the UI appended a row locally before server confirmation.

## 4. Validating Input at the Right Moment

**Validation** checks data against validity rules. It can occur while typing, on leaving a field, on form submission, and on the server.

### 4.1. Where Should Validation Run?

| Timing | Best Suited For | Risks to Avoid |
|---|---|---|
| **While typing** | Format hints, character counts, password strength indicators | Flagging errors mid-typing; causing continuous layout shifts. |
| **On leaving a field (blur)** | Complete format checks like birth date or email address | Warning too early or failing to clear after the user fixes it. |
| **On submit** | Holistic checks and cross-field rules | Reporting errors only at submit forces users to hunt back through many fields. |
| **On the server** | Authoritative data validation, permissions, inventory, uniqueness | Latency and interruption; must return errors mappable back to UI fields. |

**Client-side validation is not a security boundary.** Users or external tools can send requests straight to the API, bypassing the browser. The server must always enforce business rules and access control.

### 4.2. Do Not Report Errors Too Early

Suppose a user is typing `an@example.com`. As soon as they type `an@`, flashing a red "Invalid email!" message is distracting. A friendlier policy:

- Give a brief format hint upfront when helpful.
- Validate on blur or first submission attempt.
- Once a field has been flagged with an error, update feedback as the user edits at an appropriate cadence.
- Avoid silently rewriting user input if auto-correction might alter intended meaning.

This differs from system-level enforcement: the server still runs full validation upon submission.

### 4.3. Distinguish Validation Rules From Failure Causes

Consider a ticket quantity field:

- **Invalid format:** entering "two" when an integer is required.
- **Out of range:** entering 0 when rules allow 1 to 6.
- **Insufficient availability:** entering a valid 4 tickets when only 2 remain.
- **Service unresponsive:** remaining ticket count could not be determined.

Four situations require four distinct messages and recovery paths. Do not collapse all of them into "Invalid value".

## 5. What Should a Helpful Error Message Contain?

A good message helps users answer three questions:

1. **What happened?**
2. **How does it affect my work?**
3. **What can I do next?**

Concise writing formula:

> **Specific problem + impact scope + next action (when available).**

Not every error requires a paragraph. A single-field mistake may only need "End date must be after start date." Conversely, a payment error with an uncertain outcome needs clear explanation to keep users from paying twice.

### 5.1. Comparing Vague vs. Actionable Messages

| Unhelpful Message | Improved Message | Why It Is Better |
|---|---|---|
| "An error occurred." | "Could not save draft. Your entered text is still here. Please try saving again." | States data status and next step. |
| "Invalid input." | "Quantity must be between 1 and 6." | States the rule in familiar terms. |
| "Error 409." | "This document was updated elsewhere. Review the latest changes before saving." | Translates technical code into the real issue. |
| "Login failed." | "Email or password is incorrect. Check and try again, or reset your password." | Helps recover without leaking whether an account exists. |
| "Upload failed." | "Could not upload file because it exceeds the 10 MB limit. Choose a smaller file." | Gives specific reason and fix when known. |
| "Timeout." | "Order status could not be confirmed. Check your order history before placing another." | Avoids suggesting an action that could cause duplicate transactions. |

Assert a cause only when the system **has reliable evidence**. If connectivity drops during checkout, the UI should not declare "Payment failed" unless it knows the server failed to process it.

### 5.2. Point to the Exact Location and Preserve Context

If an error belongs to one field, place the message right next to that field. When multiple fields have errors, add an **error summary** at the top of the form; each item links to its field while keeping inline messages at each field.

If an error affects the entire task, such as a temporary service outage preventing saves, place the notice in the task status area or page-level alert region. Never drop a server error underneath an unrelated email input.

Users should clearly see:

- Which data they entered is still preserved.
- Which field or step needs fixing.
- Which parts saved successfully and which did not.
- Appropriate action buttons: "Edit", "Retry", "View latest version", "Restore draft", etc.

### 5.3. Tone and Language

Messages should be:

- Neutral, polite, and direct; avoid "You did this wrong" or blaming phrasing.
- Written in terms users understand, without requiring stack traces or HTTP status knowledge.
- Free of internal codes in the main body; reference IDs can go in a support details area.
- Using number, date, and unit formatting familiar to the interface locale.
- Honest about certainty, likelihood, and unknowns; never claim data is saved without confirmation.

For example, instead of "You entered the wrong card number", write "Check your card number and try again" when format error is known; do not blame the card number specifically if the payment provider only returned a generic decline.

## 6. Designing Error Messages in Forms

Consider an account creation form with full name, email, and password fields.

### 6.1. States to Display

A field may move through these states:

~~~mermaid
stateDiagram-v2
    [*] --> Empty
    Empty --> Typing: Starts typing
    Typing --> Valid: Passes validation
    Typing --> NeedsFix: Validation finds issue
    NeedsFix --> Typing: User edits
    Valid --> Typing: User edits
    Valid --> Submitting: Form submitted
    Submitting --> Succeeded: Server confirms
    Submitting --> NeedsFix: Server returns field error
    Submitting --> SystemError: Task failure / unknown outcome
    SystemError --> Submitting: Safe retry
~~~

This diagram illustrates an example flow; an interface does not have to display every state identically. A multi-field form also needs overall form state separate from individual field states.

### 6.2. HTML Example for a Field With an Error

~~~html
<form>
  <div>
    <label for="email">Email address</label>
    <input
      id="email"
      name="email"
      type="email"
      autocomplete="email"
      aria-invalid="true"
      aria-describedby="email-hint email-error"
      value="abc@"
    >
    <p id="email-hint">Example: name@example.com</p>
    <p id="email-error">Check your email address, e.g., name@example.com.</p>
  </div>

  <button type="submit">Create account</button>
</form>
~~~

This code **illustrates a static error state**, not a complete working form. In a real application:

- `aria-invalid` should reflect current validation state rather than always being `true`.
- `aria-describedby` links helper hints and error text to the input.
- Fields must have real labels; red styling or warning icons must not be the sole signal.
- After submitting with errors, guide user attention to the error summary or first invalid field predictably, avoiding jarring repeated focus jumps.
- When errors appear dynamically, announce them cleanly for assistive-technology users; adding ARIA alone does not guarantee every screen reader behaves identically.
- Entered values should be retained for correction. For sensitive inputs like passwords, apply tailored policies for retention, autofill, and security.

### 6.3. Handling Multiple Simultaneous Errors

If a form has 15 fields, users need an overview instead of just "There are 3 errors." For example:

~~~text
Could not submit application. Please check 3 items:
- Date of birth: enter a valid date in the guided format.
- Phone number: missing 1 digit.
- Attachment: only PDF or PNG supported, max 10 MB.
Your other entries are still preserved.
~~~

The goal is not to cram everything into one long banner. The summary aids navigation; inline messages next to each field guide editing right in place.

An often overlooked case: client-side validation passes, yet the server reports an error. Map server errors back to the right fields whenever possible, while preserving all valid values in other fields.

## 7. Recovery Support: Helping Users Continue Their Work

**Recovery** moves users from a problem state back to a state where they can achieve their goal. Different situations call for different recovery mechanisms.

| Situation | Appropriate Recovery Path | What Must Be Guaranteed |
|---|---|---|
| One invalid form field | Edit inline at the field | Preserve data in all other fields. |
| Accidentally deleted a note | **Undo** if supported | State scope and time window for undo. |
| Connection dropped saving draft | Save locally temporarily, sync later or offer retry | Do not report "saved to server" without confirmation. |
| Login session expired | Allow re-login, then resume task if safe | Avoid losing prior edits; keep sensitive info secure. |
| One file upload failed | Retry just that file or choose another | Clearly show which files succeeded and which failed. |
| Two people edited the same doc | View newer version, merge, or pick a version | Never silently overwrite another person's work. |
| Payment outcome unknown | Query transaction status before creating another request | Prevent double charges or duplicate orders. |

### 7.1. Undo vs. Confirmation: Choose by Reversibility

**Undo** usually fits easily reversible actions, such as moving a note to trash. The interface can show "Moved 1 note to trash. Undo" and keep undo available for a usable window.

**Confirmation** is helpful when consequences are severe or hard to reverse, such as permanently deleting data, publishing content organization-wide, or transferring money. A confirmation dialog should:

- Name the **target object** and **concrete consequence**.
- Use explicit action buttons like "Delete permanently", not "OK".
- Provide an easy-to-find safe option, such as "Keep".
- Avoid popping up repetitive warnings for routine actions, as users develop a habit of clicking through without reading.

A confirmation dialog does not replace technical safeguards: if two concurrent requests still create two transactions, asking for confirmation in the UI will not prevent the processing-layer bug.

### 7.2. Preserving Work Progress

Recovery works best when the system plans ahead:

- **Autosave:** save drafts periodically or on meaningful edits; distinguish "Saving", "Saved at...", and "Save failed".
- **Drafts and version history:** let users revert to saved versions after bad edits.
- **Remember current step:** when a session expires, return users to the same page and step whenever safe.
- **Preserve filters and navigation state:** users should not repeat tedious setup steps to return where they were.
- **Resumable uploads:** if infrastructure supports it, avoid restarting large uploads from zero; if unsupported, clearly tell users they must re-upload.
- **Contacting support:** surface reference IDs, timestamps, and failing steps without forcing users to collect technical logs.

Draft persistence also requires defining who can access drafts, where they are stored, for how long, and when they are purged; never silently persist sensitive data long-term without user awareness.

## 8. Network Failures: Why "Retry" Is Not Always Safe

An important example bridging HCI, networking, and databases:

1. A user clicks "Pay".
2. The browser sends the request to the server.
3. The server processes successfully and commits the transaction.
4. The connection drops before the response reaches the browser.

The browser only knows **no response arrived**. It cannot tell whether the request **never arrived**, **arrived and failed**, or **succeeded**.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Interface
    participant S as Server
    U->>C: Clicks Pay
    C->>S: Payment request (task key K)
    S->>S: Records transaction successfully
    S--xC: Response lost
    C-->>U: Outcome not confirmed yet
    C->>S: Query status of task K
    S-->>C: Completed
    C-->>U: Display payment confirmation
~~~

### 8.1. Idempotency

In API design, an **idempotent** operation allows resending the same request without causing unintended extra side effects after the first application. For creating transactions or orders, the caller can attach an **idempotency key**; the server stores and recognizes duplicate keys within a designed scope and retention window.

Illustrative snippet:

~~~text
POST /payments
Idempotency-Key: checkout-7f2d

{ "orderId": "ORDER-42", "amount": 150000 }
~~~

A retry with the same key and payload must be handled per the API contract so the user is not charged twice. **Simply disabling the UI button does not guarantee idempotency**: users can reload the page, open another tab, or networks may automatically retry.

Key considerations:

- Server design must define key scope, cache results, validate matching payloads, and handle concurrent requests.
- Never reuse an old key for a distinct new transaction.
- When outcome is unknown, the UI should look up status via task ID or transaction reference before suggesting creating a new transaction.
- The UI only displays "paid" when backed by evidence from an authoritative source.

### 8.2. Distinguishing Retry, Resume, and Recreate

**Retry** repeats the same operation under safe rules. **Resume** continues an incomplete operation, such as chunked file uploads. **Recreate** starts a new operation, which may introduce separate side effects.

A bare "Retry" button is ambiguous among these three meanings. For sensitive actions, labels and behavior must clarify whether it will "Check status again" or "Resend request".

## 9. System States and Error Codes: Designing From the Inside Out

Friendly error messages depend on accurate underlying technical states. An ordering app might model states like this:

~~~text
DRAFT -> SUBMITTING -> CONFIRMED
                  -> REJECTED_VALIDATION
                  -> REJECTED_BUSINESS_RULE
                  -> UNKNOWN_RESULT
                  -> FAILED_RETRYABLE
~~~

Where:

- **DRAFT:** data is still a draft, not yet submitted.
- **SUBMITTING:** submission started, awaiting result.
- **CONFIRMED:** authoritative source confirmed completion.
- **REJECTED_VALIDATION:** invalid data, user can fix it.
- **REJECTED_BUSINESS_RULE:** syntactically valid but breaks a business rule, e.g., insufficient stock.
- **UNKNOWN_RESULT:** unknown whether the request took effect; requires reconciliation.
- **FAILED_RETRYABLE:** system knows the operation did not complete and supports safe retry.

This is **an illustrative model**; real applications must define exact state transitions, response codes, and processing order. Avoid inferring `UNKNOWN_RESULT` blindly from every network error if the protocol provides proof of outcome.

### 9.1. Error Contract Between API and UI

The server can return structured errors so the UI can locate and explain them:

~~~json
{
  "code": "QUANTITY_EXCEEDS_AVAILABLE",
  "field": "quantity",
  "params": {
    "available": 2
  },
  "requestId": "req-abc123"
}
~~~

An English UI can render the error code and parameters as:

> "Only 2 items left in stock. Reduce the quantity and try again."

Implementation principles:

- **Stable error codes:** decouple machine-readable meaning from display copy.
- **Controlled parameters:** return only data safe for the user to see; never leak SQL details, internal paths, or other accounts' data.
- **Located errors:** if tied to a field, the server should specify the field name or data path.
- **Request ID:** helps support teams trace logs; do not treat it as proof that a transaction succeeded.
- **HTTP status alone is insufficient:** `400`, `409`, or `500` carry technical meaning, whereas users need actionable explanations.

Specific error formats vary across APIs. Field names and codes above are illustrative, not a mandatory standard.

### 9.2. Technical Guarantees Behind Real Recovery

| User Expectation | Technical Mechanisms Likely Needed |
|---|---|
| "I don't want to lose what I just typed." | Drafts, autosave, durable storage, and restoration. |
| "I don't want to pay twice." | Idempotency keys, transactions, and status reconciliation. |
| "I don't want to overwrite a colleague's edits." | Versioning, version checks, optimistic concurrency control. |
| "I want to know whether my request finished." | Queryable task state, reference IDs, and accurate feedback. |
| "I want to undo accidental deletions." | Soft delete, revision history, or reversible operations. |
| "I don't want others seeing my private info." | Server-side authorization, sanitized error payloads, temporary-storage policies. |

**UI design and system design must work together.** An "Undo" button is meaningless if deleted data is unrecoverable; a "Saved" notice is false if data only sits in browser memory.

## 10. Multi-User Editing Conflicts

Suppose two people open the same profile at version 5:

1. Person A updates the phone number and saves, creating version 6.
2. Person B still sees version 5 and updates the address.
3. If B overwrites the entire profile with old data, A's phone number change gets wiped out.

This is a **lost update**. Interfaces must avoid letting users silently overwrite someone else's work.

A common approach is version-conditioned updates:

~~~text
B sends request:
  update profile
  expected_version = 5

Server detects current version = 6
  => Reject overwrite; return CONFLICT

Interface:
  "This profile was updated elsewhere.
   Review the new version and keep the changes you just entered."
~~~

If edits do not overlap, the system may propose a controlled merge. If both edited the same field, let the user choose which value to keep. For rich content, show a side-by-side comparison; never silently accept an overwrite without explicit rules.

Version locks, ETag/If-Match headers, or conditional checks inside transactions support this principle. The interface must **preserve B's unsaved edits** while helping resolve the conflict; otherwise a "conflict detected" notice only causes extra loss.

## 11. Prioritizing and Presenting Errors

Not every issue warrants a full-screen modal. Choose visibility based on **impact on the task** and **required user action**.

| Problem Type | Suitable Placement / Feedback | Example |
|---|---|---|
| Pre-error guidance | Helper line directly beside control | "Max 10 MB, PDF or PNG." |
| Fixable single-field error | Inline message next to field, with status | "End date must be after start date." |
| Multiple errors on submit | Form-top summary + inline errors per field | "3 items need your attention." |
| Secondary action fails | Notice near related feature, allow retry | "Could not load preview image." |
| Entire task blocked | Clear notice in main flow with recovery action | "Could not save document." |
| Hard-to-reverse action | Intentional confirmation before executing | "Permanently delete 15 files?" |
| Uncertain transaction result | Dedicated status and result lookup | "Checking payment status." |

Do not color everything red. Color, icons, wording, placement, and headings should collaborate to distinguish severity, while **never relying solely on color**. A "Checking status" state is neutral information and should not be styled like a confirmed failure.

Avoid auto-dismissing toasts for errors users need to read or act upon. Even if toasts are used for routine successes, important errors need a stable location users can revisit.

## 12. Accessibility When Errors Occur

Users may interact via keyboard, screen reader, zoom, voice control, or touch screens. An error flow that works only with a mouse on a large screen is inadequate.

### 12.1. Principles to Verify

- **Labels and instructions:** every important field has a programmatically determinable label; instructions are not hidden inside placeholders.
- **Error association:** messages are linked to their respective fields so assistive tools can retrieve them.
- **Dynamic announcements:** when errors appear after submit or async completion, assistive-technology users receive timely notification.
- **Focus:** after submitting a form with errors, move focus usefully; avoid trapping focus or jumping unexpectedly while typing.
- **Keyboard:** users can reach errors and recovery controls without needing a mouse.
- **Color and contrast:** errors remain understandable without distinguishing red/green; text meets readability contrast.
- **Timing:** do not rush users reading and fixing errors; on session timeout, warn and preserve work per security policy.
- **Language:** use short sentences, familiar words, and consistent terms; never rely on bare icons without text.

**ARIA does not replace semantic HTML.** Prioritize `label`, proper input types, and logical page structure before adding ARIA attributes. Then test manually with keyboards and assistive tools, because inspecting the DOM or running automated checks alone cannot verify lived experience.

### 12.2. Focus and Error Handling Example

When a user clicks "Submit" and three errors exist, one pattern is:

1. Show an error summary headed "Could not submit application".
2. Move focus to the summary heading or container in a way tested with assistive technologies.
3. Let users jump to each error, fix it, and resubmit without losing data.
4. Avoid moving focus and opening a new dialog simultaneously unless necessary.

No single rule like "always focus the first input" suits every flow. What matters is whether users **notice the error, know where to fix it, and do not lose their place**.

## 13. Practical Case: Designing an Online Application Submission Flow

Suppose a learning portal has an application workflow consisting of: personal details, course selection, file upload, and final confirmation.

### 13.1. Poor Version

- Birth-date field uses only placeholder "DD/MM/YYYY".
- "Continue" button is disabled without explanation.
- User uploads a large file; screen shows only a spinner.
- Session expires, wiping the entire form.
- After clicking "Submit", screen displays "Error 500".
- User clicks "Submit" again because they do not know whether the previous application was created.

These issues span multiple stages: poor guidance, missing feedback, no data preservation, vague messages, and unsafe recovery.

### 13.2. Improved Version

**Personal details step:** birth-date field has a persistent label, format hint, and validation after input completion; invalid fields are flagged while other fields remain intact.

**Course selection step:** displays open courses only once data finishes loading; if loading fails, clearly states "Could not load course list" with a "Reload" button.

**File upload step:** states supported formats, size limit, and upload progress; marks "Uploaded successfully" only upon server confirmation; if one file fails, keeps successfully uploaded files.

**While drafting:** auto-saves drafts as supported; displays "Saving", "Saved", or "Could not save". On session expiration, guides re-login and restores data safely.

**Before submitting:** review page displays entered content, files, selected course, relevant policies, and "Submit application" button.

**After submitting:** uses a request key or proper deduplication. Upon confirmation, displays application ID. If connectivity drops, lets users look up status before creating another request.

### 13.3. Design Checklist for the Scenario

| Step | Likely Error | Prevention | When Error Still Occurs |
|---|---|---|---|
| Enter birth date | Wrong format or nonexistent date | Label, hint, value validation | Specify expected format and target field. |
| Choose course | Selecting a closed course | Clear enrollment status, fresh data | Explain course closed, suggest picking another. |
| Upload file | File too large, network drop | State limits, show progress | Keep successful files, allow retrying failed file. |
| Save draft | Lost connection | Periodic save, save status | Keep local copy if safe and report unsynced state. |
| Final submit | Duplicate clicks or lost response | Processing state, operation ID | Look up outcome, prevent duplicate applications. |
| Post-submit edit | Edits no longer allowed | Clarify lock cutoff before submit | Explain amendment request process if available. |

This table illustrates one core rule: **error prevention and handling must fit the concrete task**, rather than applying the same generic "Retry" popup to everything.

## 14. Testing Error Prevention and Recovery Design

An interface that looks obvious to its builders can still trip up newcomers. Testing should cover both functional behavior and real usage experience.

### 14.1. Key Test Scenarios

1. **Missing required data:** submit the form with an empty required field; verify whether users identify which field and how to fix it.
2. **Invalid formats:** enter nonexistent dates, out-of-range numbers, wrong file types; verify accurate error wording.
3. **Fixing multiple errors:** user fixes error one then error two; data in other fields must stay intact.
4. **Repeated action clicks:** click submit consecutively and/or reload the page; verify no unintended duplicate side effects occur.
5. **Network loss before/after server write:** test both cases to verify "unknown" messaging and recovery path.
6. **Expired session:** midway through form or file upload; check ability to log back in and continue.
7. **Concurrent edits:** deliberately trigger a version conflict; verify no silent data loss occurs.
8. **Accidental actions:** test accidental delete and undo; verify undo window and feedback.
9. **Keyboard/assistive tech:** navigate errors without a mouse; check labels, focus, and live announcements.
10. **Narrow screen or zoom:** errors must not obscure action buttons, break scrolling, or cause disorientation.

For network scenarios, tests must control when the response drops. Simulating only "server always returns 500" fails to test the case where the write succeeded but the response was lost.

### 14.2. Measuring Effectiveness

Useful metrics:

| Metric | Interpretation | Caveat |
|---|---|---|
| **Task completion rate** | Share of users reaching the goal under test conditions | Define "completion" by actual outcome, not button click. |
| **Step error rate** | Issues per step execution | Categorize by root cause; low rate alone does not prove clarity. |
| **Recovery time** | Duration from noticing an error to resuming or finishing | May legitimately rise due to necessary safety checks. |
| **Post-error abandonment rate** | Share of users quitting after hitting a failure | Examine causes; do not blame UI alone. |
| **Retry success rate** | Share of valid retries completing the task | Do not use this to encourage blind retries on duplicating actions. |
| **Data loss or duplicate effects** | Lost text, duplicate sends, double charges | May be rare yet carry high severity. |
| **Message comprehension** | Users accurately explain the error and next step | Evaluate via observation and task interviews. |

For example: out of 100 form submissions, 20 hit validation errors; 18 fix and complete, 2 abandon. This indicates investigating **why 20 errors occurred** and **why 2 users failed to recover**, rather than concluding a 90% recovery rate is good enough.

Metric logging must respect privacy. Logs can record **error codes, task step, timestamp, app version, and request ID** instead of storing raw user input. For errors involving passwords, payment details, or private data, strictly avoid logging sensitive values.

## 15. Common Design Pitfalls

### "Just Add a Confirmation Popup"

When users have to confirm constantly, they click through by habit. For reversible actions, Undo is usually smoother; for irreversible actions, use meaningful confirmation alongside technical safeguards limiting harm.

### "An Error Code Is Enough"

`ERR_27` helps log diagnostics but does not tell users what to do. Main messages should speak task language, optionally tucking a reference ID into support details.

### "Browser Validation Means the Server Doesn't Need to Validate"

Browser checks provide fast feedback, not correctness or security guarantees. The API must perform full validation, and the UI must handle API error responses gracefully.

### "On Failure, Clear the Form and Start Over"

This wastes user effort, especially on long forms. Most cases should preserve entered data, guide users to what needs fixing, and protect sensitive fields according to policy.

### "Lost Connection Definitely Means Unprocessed"

In distributed systems, a lost response does not mean the server skipped the request. Operations like payments, orders, or submissions need status lookup and deduplication safeguards.

### "Error Messages Are Just Copywriting"

An interface cannot truthfully claim "Can be undone" if data is already gone, nor "Saved" without confirmation. Error experience depends jointly on design, APIs, databases, and infrastructure.

## 16. Practice Exercises

**Exercise 1 — Classify Situations.** Someone means to save a document but accidentally clicks "Delete"; someone thinks "Preview" means "Submitted"; someone clicks "Submit" properly but the server times out. Classify each and propose one way to help.

**Suggested answer:** clicking wrong button is a slip—separate buttons and support Undo; misunderstanding is a mistake—improve labels/states; timeout is a technical error—preserve data and offer safe status check or retry.

**Exercise 2 — Rewrite a Message.** Replace "Something went wrong" when a form has 2 invalid fields identified by the server.

**Example answer:** "Could not submit application. Check the phone number and birth date marked below; your other entries are still preserved." Pair with specific inline messages at each field.

**Exercise 3 — Interpret Network Feedback.** A user creates an order, the server saves it, and the response is lost. Can the UI immediately say "Order failed, please place it again"? Why?

**Answer:** No. From the browser's perspective the outcome is unknown; reordering may create a duplicate order. Look up status using transaction/request ID and enforce deduplication.

**Exercise 4 — Design Deletion Flows.** Compare a note recoverable from trash versus data that will be permanently deleted; choose Undo or Confirmation and explain.

**Hint:** For trashable notes, allow deletion with Undo; for permanent deletion, warn of consequences and require explicit confirmation, while considering backup/restore policies.

**Exercise 5 — Analyze a Conflict.** Two users edit the same profile from version 5. User A saves version 6; user B submits an edit based on the stale version. What should the system do to prevent data loss?

**Answer:** Check version on write, detect conflict, preserve B's changes, show the newer version, and support controlled merging or selection.

**Exercise 6 — Test Accessibility.** On submit, a form highlights errors only with red borders and no text. What difficulties do keyboard-only and screen reader users face?

**Answer:** They may not know which field failed or why. Link descriptive text to fields, provide concrete instructions, manage focus and live announcements appropriately, and test with assistive technologies.

## 17. Key Takeaways

- **Error prevention** starts with clear labels, visible states, sensible constraints, safe defaults, and recognizable options.
- **Helpful error messages** describe the specific problem, impact, and next action; never blame users or claim facts the system does not know.
- **Recovery** requires preserving effort, supporting edits, Undo, restoration, or state reconciliation; different errors require different recovery paths.
- **UI and backend share responsibility.** Server-side validation, deduplication, version checks, and draft persistence form the technical foundation for trustworthy recovery.
- **Accessibility is part of error handling:** users must be able to detect, understand, and fix errors across interaction modes.
- **Measure and test against real goals:** how many users complete after an error, whether data loss or duplicate effects occur, and which recurring errors can be prevented upfront.

### Key Terminology

| Term | Meaning |
|---|---|
| Slip | Executing the wrong action despite having the right goal. |
| Mistake | Choosing a flawed plan or action due to misunderstanding the situation or system. |
| Constraint | Limiting options to reduce invalid actions. |
| Signifier | A cue helping users perceive where and how to interact. |
| Validation | Checking data against validity rules. |
| Inline error | Error message placed near the related control or field. |
| Error summary | Consolidated list of errors, typically linking to places needing fixes. |
| Recovery | Returning users to a state where they can continue and reach their goal. |
| Undo | Reversing a completed change if supported by the system. |
| Autosave | Automatically saving work progress, requiring clear save-state feedback. |
| Idempotency | Property allowing a request to repeat per contract without multiplying unintended side effects. |
| Conflict / lost update | Update conflict / prior changes being unintentionally overwritten. |
| Focus management | How an interface directs keyboard or assistive-technology focus. |
| Error code / request ID | Error classification code / reference identifier for technical support lookup. |
