# Users' Mental Models and Presenting System State

Users do not see the data structures, execution flows, or network protocols behind an application. They interact through what the interface displays: buttons, labels, icons, messages, data, and feedback after actions. From these cues, they form an understanding of **what the system is doing, what they can do next, and whether the action they just took succeeded**.

For example, in a learning platform, after a learner clicks **"Submit"**, a spinner rotates for two seconds and disappears. Without a clear message, the learner may wonder: "Was my work saved? Do I need to submit again?" This problem does not necessarily stem from a buggy algorithm; it can arise because the interface fails to communicate the system's true state.

**Human–Computer Interaction (HCI)** studies how humans understand and use computer systems. In computer science fundamentals, HCI connects interface design with state logic, algorithms, data, operating systems, networking, and databases. Interface quality depends on both **how state is presented to users** and **the exact state semantics guaranteed by the software**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **mental model**, **conceptual model**, and **system/implementation model**; distinguish them through examples.
2. Identify the gaps between what users want to do, what the interface allows, and what users understand from feedback.
3. Design interfaces that represent **pending, processing, succeeded, failed, offline, and retryable** states with appropriate semantics.
4. Apply visibility, feedback, mapping, consistency, discoverability, and error prevention to support an accurate mental model.
5. Represent state flows using **finite-state machines**, connecting UI state with API outcomes and persisted data.
6. Distinguish optimistic feedback from confirmed persistence, avoiding false success impressions in asynchronous tasks.
7. Design accessible status notifications and evaluate mental models through user research.

## 2. What Is a Mental Model?

A **user's mental model** is the internal representation a user builds to predict how a system works. This model helps them answer questions such as:

- "What will happen if I press this button?"
- "Is the result being saved on my device or on the server?"
- "Can I go back and edit my submission?"
- "If I lose internet access, will the information I just typed disappear?"
- "Is the score updated immediately or only after the teacher grades it?"

Users construct models from prior experience, names and icons in the interface, feedback they receive, and previous successes or failures. New users and frequent users may hold **different models** for the same product.

A mental model does not need to be technically exact. A user may think of a folder icon as a "place holding documents", even though internally the system stores database records and object-storage paths. This simplification is helpful if it leads to **accurate predictions of important behaviors**. There is no need to force users to understand database schemas to get their work done.

### 2.1. Three Easily Confused Models

| Model | Whose Is It? | Purpose | Example With Saving Coursework |
| --- | --- | --- | --- |
| **Mental model** | Formed by the user during usage | Predict what will happen | "When I see the checkmark, I can close the page without losing my work." |
| **Conceptual model** | Actively constructed and communicated by the design team | Help users understand features and relationships between objects | "Drafts are auto-saved; submitting is a separate confirmation step." |
| **Implementation model** | The actual software system | Enforce rules, states, and protocols | Browser sends request, server checks permissions, DB commits and returns result. |

The three models do not have to match down to every detail. However, **the promises users rely on must match system behavior**. If the interface says "Saved" when data only exists in browser memory, the conceptual model is making a false commitment.

### 2.2. Example of Model Mismatch

A learning platform has a draft-saving feature:

1. The learner types content and sees the label **"Saved"**.
2. In reality, the label only means the content was written to the tab's local storage.
3. The learner switches to another device and cannot find the draft.
4. They conclude the system lost their work, even though the browser code ran exactly as implemented.

The problem is not that the learner "lacks technical understanding"; the interface itself led them to infer an unguaranteed state. A clearer label could be **"Saved on this device"**, or the product team needs to sync with the server before displaying **"Saved to your account"**.

## 3. From User Goal to Action and Feedback

Users usually start from a **goal**, not from software architecture. For example: "I want to finish the quiz and be sure my submission went through."

An interaction cycle can be described as:

```mermaid
flowchart LR
    G["Goal: submit work"] --> I["Form intention"]
    I --> A["Choose and execute action"]
    A --> S["System changes state"]
    S --> F["Interface displays feedback"]
    F --> E["User interprets outcome"]
    E --> G
```

Two gaps frequently discussed in interaction design are:

- **Gulf of execution:** the user knows what they want but struggles to find or understand the action required. For example, the submit button is hidden inside an unclear menu.
- **Gulf of evaluation:** the user has acted but does not know where the system stands or whether the goal was reached. For example, the button disappears with no success or failure state.

A good interface narrows both gaps: functionality is discoverable, usage is predictable, and post-action state is recognizable.

### 3.1. Principles That Support Mental Models

| Principle | Design Question | Example |
| --- | --- | --- |
| **Visibility** | Can users see important states and options? | Show "Saving..." next to the draft. |
| **Feedback** | Does the action produce timely and meaningful signals? | On confirmed submission, show "Submitted" with a timestamp when backed by evidence. |
| **Signifiers** | Can users tell which elements can be clicked, dragged, or typed into? | Button labeled "Submit" clearly instead of only an ambiguous icon. |
| **Mapping** | Do controls visually relate to their effects? | A "Delete answer" button placed right next to the specific answer it removes. |
| **Consistency** | Do similar actions share names and responses? | Use the same term "Draft" across screens. |
| **Intentional constraints** | Does the interface prevent invalid or dangerous actions? | Prevent submission when required fields are incomplete, with explanation. |
| **Recoverability** | When wrong or failed, do users know how to proceed? | Error messages include "Retry" or "Restore draft" when feasible. |

No principle replaces observing real users. A label that looks obvious to designers can be confusing to less experienced users or those using different terminology.

## 4. System State vs. User-Visible State

**System state** is the set of information defining what situation the system is in, which determines allowed operations and possible outcomes. **Presentation/UI state** is the portion of information the interface displays to the user.

For example, a submission action can involve multiple layers:

- The browser knows the user clicked the button.
- An HTTP request is in flight.
- The API received the request and checked permissions.
- The database is processing the transaction.
- The transaction committed, though the response may not have reached the browser yet.
- The browser receives confirmation and updates the UI.
- The server may later grade the work or send notifications.

If all internal states are exposed as raw technical messages, users are easily overwhelmed. Conversely, if only **"Processing..."** stays unchanged indefinitely, they do not know what to do. Design requires a **level of abstraction meaningful to the task**.

### 4.1. Separating Task State and Data State

For draft saving, there may be:

- **Task state:** unchanged → unsaved changes → saving → save succeeded or save failed.
- **Connection state:** online, disconnected, reconnecting.
- **Sync state:** local copy only, syncing, synced with server, conflict detected.
- **Permission state:** editable, read-only, session expired.

These are **different state dimensions**. Collapsing them into a single `loading` boolean makes it hard for the interface to express what is actually true. For instance, "offline" can coexist with "draft saved locally"; neither should be replaced by a generic "error".

| Situation | Clear Message | What the System Must Guarantee |
| --- | --- | --- |
| No edits yet | "No changes" or no notice needed | UI reflects current data. |
| Unsent edits | "Unsaved changes" | Do not mark as saved on the server. |
| Sent and awaiting response | "Saving..." | State is not announced as complete yet. |
| Server confirmed save | "Saved at 14:32" | Backed by confirmation per the storage contract. |
| Local copy exists, not synced | "Saved on device; waiting to sync" | Content is genuinely persisted locally as stated. |
| Failed to save | "Could not save. Retry" | Do not imply data is safe on the server. |
| Conflict across versions | "Draft was modified on another device" | Provide an appropriate comparison or resolution path. |

**Core principle:** a displayed state should correspond to a commitment the user can rely on. If a message says "Completed", it must be clear exactly which part completed and where.

### 4.2. Current State, Progress, and History

These three kinds of information serve different roles:

1. **Current state:** "Grading", "Submitted", "Not synced".
2. **Progress:** "Uploaded 4/10 MB", "Processing item 7/20", when total work can be reasonably measured.
3. **History/events:** "Submitted at 14:32", "Graded by instructor at 16:15".

A percentage progress bar is only appropriate if the system can estimate the fraction of work completed. When total duration is unknown, use an activity indicator paired with an explanation or stage milestones; **never fake 95% completion just because the user has waited a long time**.

## 5. Designing Feedback Matched to Processing Time

Humans perceive time and waiting. If feedback is too slow or missing, they may click repeatedly, leave the page, or assume the system is broken.

The ranges below are **common rules of thumb**, not mandatory timing standards for every user and device:

| Time Scale | Feedback to Consider | Risk Without Feedback |
| --- | --- | --- |
| Nearly instant | Visual change on the button or corresponding content | User unsure the action registered. |
| Noticeable wait | Show working state; dim or lock duplicate submission when appropriate | User clicks repeatedly or abandons. |
| Long-running task | Explain the work, show measurable progress, offer cancel or continue when appropriate | User has no idea how long to wait. |
| Excessive wait or failure | Show helpful cause, retry option, and recovery channel | User gets stuck or loses data. |

Avoid flashing a spinner on and off rapidly when a task finishes immediately. However, delaying a spinner **must never delay confirmation or hide errors**. Feedback should reflect actual state and user needs.

### 5.1. Confirmation Feedback Differs From Initiation Feedback

After clicking **"Submit"**, these two sentences are not equivalent:

- **"Submission request received"**: the server or queue accepted the work; processing may not be finished yet.
- **"Work submitted successfully"**: the system confirms the submission satisfied its contract, e.g., the work is durably stored and recorded.

If the API only returns acknowledgment of **queued for later processing**, the UI should not display final success. It can show an intermediate state like "Processing submission", then update once the server result arrives.

### 5.2. Optimistic Feedback (Optimistic UI)

**Optimistic UI** updates the interface assuming an action will succeed before the server confirms it. It can make interactions feel snappy, such as clicking "Like" on a post or checking off a list item.

However, **expected state** must be distinguished from **confirmed state**. If the operation fails, the UI must roll back or show the true result.

| Action | Consider Optimistic UI? | Condition |
| --- | --- | --- |
| Toggling a personal bookmark | Possibly | Has a sync mechanism and handles write failures. |
| Reordering a local display list | Usually reasonable | As long as it does not touch unconfirmed shared state. |
| Submitting an official exam | Exercise extreme caution | Do not say "submitted" before contract confirmation. |
| Payment or money transfer | Must not show final result before confirmation | Must handle unknown states and prevent duplicate submission. |

Optimistic feedback does not actually make the network or database faster; it reduces **perceived latency** in interactions that can be safely corrected or recovered.

## 6. Modeling Interfaces With State Machines

When states have many cases and transitions, modeling with a **finite-state machine (FSM)** prevents contradictory situations.

Suppose a submission system has these states:

- `editing`: learner is editing.
- `submitting`: request has been sent, no conclusion yet.
- `pending`: server confirmed receipt, awaiting final processing.
- `submitted`: submission confirmed complete per contract.
- `failed`: known that the request did not succeed or cannot complete and requires action.
- `unknown`: final outcome unknown because connection dropped after sending; needs reconciliation with server.

```mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> Submitting: Click Submit
    Submitting --> Submitted: Confirmed submitted
    Submitting --> Pending: Accepted, processing later
    Submitting --> Failed: Server rejected / definite error
    Submitting --> Unknown: Lost response, outcome unknown
    Pending --> Submitted: Server state completed
    Pending --> Failed: Final processing failed
    Pending --> Unknown: Unable to query status
    Unknown --> Submitted: Lookup confirms submitted
    Unknown --> Pending: Lookup shows still processing
    Unknown --> Failed: Lookup confirms failure
    Failed --> Editing: Edit data or safely retry
```

This diagram is an illustrative model. A real contract must explicitly specify that **`unknown` differs from `failed`**: if the network drops after the server commits, the client not receiving a response does not mean the server failed to save. Uncontrolled retrying can create two submissions.

### 6.1. State and Allowed-Actions Table

| State | What the User Sees | Allowed Actions | Source of Truth |
| --- | --- | --- | --- |
| `editing` | "You have not submitted yet" | Edit, submit | UI data |
| `submitting` | "Sending submission..." | Monitor, cancel if API genuinely supports it | In-flight request |
| `pending` | "Received, processing" | View status, leave page if tracking is supported | Server receipt acknowledgment |
| `submitted` | "Submitted successfully" | View confirmation, review per policy | Server final outcome confirmation |
| `failed` | "Could not submit" with reason and fix | Edit, retry | Known failure result |
| `unknown` | "Outcome not confirmed yet. Checking..." | Check status, safely retry when guided | Lost response or missing confirmation data |

A system may add states such as `expired`, `cancelled`, `conflicted`, or `graded` if the product requires them. **Do not multiply states merely to mirror every internal function**; users need distinctions that lead to different actions or expectations.

### 6.2. State Machine Invariants

Important rules can be turned into automated tests:

- The `submitted` state only appears when a valid contract confirmation exists.
- When the outcome is undetermined, the UI never displays both "submitted" and "submission failed" at the same time.
- Actions invalid in a given state must be rejected with explanation or remain unavailable.
- A response from an older request must never overwrite newer data.
- If a task cannot be cancelled, the UI must not display a "Cancel" button promising guaranteed cancellation.

Invariants connect application logic with UI design; they are not merely visual criteria.

## 7. Connecting UI State With APIs and Actual Data

In distributed systems, **sent**, **accepted**, **processed**, and **persisted** can differ. Displayed state must come from an explicit server contract, not merely from a JavaScript function returning.

### 7.1. A Semantically Accurate Submission Journey

Example of a synchronous submission flow where the API confirms success only after data is written according to the commitment:

```mermaid
sequenceDiagram
    actor U as Learner
    participant UI as Interface
    participant API as Server
    participant DB as Database
    U->>UI: Clicks "Submit"
    UI->>UI: Shows "Sending"
    UI->>API: POST /submissions
    API->>API: Authenticate and check permissions
    API->>DB: Write submission
    DB-->>API: Commit succeeds
    API-->>UI: Confirm submitted
    UI-->>U: Shows "Submitted successfully"
```

This flow illustrates a sufficient condition for a "submitted" message under the contract. If the server offloads the task to a queue, the **queued** event only proves the request was accepted; UI state must reflect that distinction.

### 7.2. HTTP Status Does Not Replace a Business Contract

| Response | Common Meaning | Note for UI |
| --- | --- | --- |
| `200 OK` | Server handled HTTP request successfully | Must read the contract payload to know whether submitted or only one step completed. |
| `201 Created` | Resource created | Say "submitted" only if the created resource has final submitted status. |
| `202 Accepted` | Request accepted for processing, may not be finished | Display "processing" and track outcome if API supports it. |
| `400 Bad Request` or defined input validation error | Invalid request | Point out fields to fix, preserve user data when safe. |
| `401 Unauthorized` | Valid authentication required | Allow re-login and preserve draft according to policy. |
| `403 Forbidden` | Lacking permission to perform action | Explain restriction; do not suggest retrying will succeed unless permissions change. |
| `409 Conflict` | Conflict with resource state | Let user inspect/resolve the conflict per business rules. |
| `5xx` | Server failed to process as expected | Avoid reporting success; if write outcome is unknown, look up status to reconcile. |

These are general interpretations; an HTTP status **alone is not enough** to determine every business state. Clear response schemas, error codes, task identifiers, and lookup rules are required.

### 7.3. What Does a Lost Response Mean?

A tricky scenario:

1. The learner clicks "Submit", and the request reaches the server.
2. The database commits successfully.
3. The network drops before the client receives the response.
4. The browser reports a timeout.

From the browser's perspective, **there is not enough information to conclude whether the work was submitted**. An appropriate UI might say: "Outcome not yet confirmed. Checking submission status." The server should support lookup by submission ID or idempotency key; if retry is allowed, it must be designed so repeated actions do not create unintended side effects.

This is a direct example of **network and data-transaction logic governing experience design**, rather than staying solely inside backend documentation.

## 8. Code Example: Representing State With One Clear Source of Truth

A common UI programming mistake is using multiple independent boolean flags:

```javascript
let isLoading = true;
let isSuccess = true;
let isError = true;
```

All three flags can be true simultaneously, making the screen spin a loader, announce success, and show an error at the same time. For a task with mutually exclusive outcomes, using **one well-defined state** reduces contradictory UI states.

Illustrative plain JavaScript example, without UI library dependencies:

```javascript
const labels = {
  editing: "You have not submitted yet",
  submitting: "Sending submission...",
  pending: "Received; processing",
  submitted: "Submitted successfully",
  failed: "Could not submit. Check and try again",
  unknown: "Outcome not yet confirmed; please check status"
};

function stateView(status) {
  if (!(status in labels)) {
    throw new Error("Unknown submission status");
  }
  return {
    message: labels[status],
    submitEnabled: status === "editing" || status === "failed",
    showCheckStatus: status === "pending" || status === "unknown"
  };
}

function renderSubmission(status, statusNode, submitButton) {
  const view = stateView(status);
  statusNode.textContent = view.message;
  submitButton.disabled = !view.submitEnabled;
}
```

The `stateView` function maps domain state to presentation; separating it allows testing each state without network calls. In a real product, state-transition events, request versioning, validation, and status-lookup methods are also needed.

### 8.1. Preventing Stale Responses From Overwriting New State

Suppose a user types the query "algorithms", then changes it to "databases". Two search requests run concurrently. The older request may respond **after** the newer one; if the UI always renders whichever response arrives last, the user sees results that do not match the current query.

One way to prevent this is assigning each search a sequence number:

```javascript
let latestRequest = 0;

async function searchLessons(query, outputNode) {
  const requestId = ++latestRequest;
  outputNode.textContent = "Searching...";

  try {
    const response = await fetch(
      "/api/lessons?q=" + encodeURIComponent(query)
    );
    if (!response.ok) throw new Error("Search failed");

    const lessons = await response.json();
    if (requestId !== latestRequest) return; // Discard stale result.

    outputNode.textContent = lessons.length
      ? "Found " + lessons.length + " lessons"
      : "No lessons found";
  } catch (error) {
    if (requestId !== latestRequest) return;
    outputNode.textContent = "Could not search. Please try again.";
  }
}
```

This illustrates the principle of **updating the UI only with results from the current request**. In real implementations, cancelling old requests (such as `AbortController`) can save resources; however, client-side cancellation does not guarantee the server stopped processing. For write operations, ordering and data versioning must be enforced on the server; a UI counter alone does not resolve data conflicts.

## 9. Status Feedback Must Be Understandable and Accessible

Presenting state is not merely switching between green and red. Interfaces need **clear wording, labeled icons where needed, and appropriate signals across different interaction modes**.

### 9.1. Do Not Rely on Color Alone

| Not Clear Enough | Better |
| --- | --- |
| Green dot | "Synced" with icon or named status |
| Red border on input field | "Invalid email format" placed near the corresponding field |
| Spinner without explanation | "Submitting work..." |
| Popup "An error occurred" | "Could not save draft. Content remains on this device. Retry" when guaranteed |

Use wording that describes **what is happening and the next action**. Avoid exposing stack traces, internal error codes, or unnecessary private data in user-facing messages. A support reference ID can be helpful when contacting customer support.

### 9.2. Assistive Technologies and Dynamic Announcements

On web pages, status text that changes after user action must be communicated to keyboard and assistive-technology users. A live status region can be used:

```html
<p id="submission-status" role="status" aria-live="polite">
  You have not submitted yet
</p>
<button type="button" id="submit-button">Submit</button>
```

`role="status"` typically implies `polite` announcements; adding `aria-live="polite"` here clarifies intent rather than requiring attribute duplication in every case. When code updates the `textContent` of a status element already present in the DOM, many assistive technologies can announce the new text without forcing focus movement.

For critical errors needing immediate attention, `role="alert"` may be considered, but **do not overuse it** because frequent alerts interrupt users. Test with target screen readers, browsers, and devices: the mere presence of attributes in HTML does not prove the actual experience works well.

### 9.3. Loading States and Controls

- When disabling a button to prevent duplicate submissions, indicate **why it cannot be clicked yet**, avoiding a dimmed button with no explanation.
- If users need to cancel a task, provide a "Cancel" button only when the system supports cancellation with defined semantics.
- When an input field has an error, link the message to that field; support keyboard navigation, logical focus order, and instructions to fix.
- When a long task finishes, consider keeping the user's position and announcing status rather than automatically redirecting and causing disorientation.
- If countdown timers or progress bars are present, state units clearly and do not fake precision.

### 9.4. Terminology Consistency

**"Save draft"**, **"Submit"**, **"Send for grading"**, and **"Graded"** mean different things. Do not use "Complete" for finishing data entry, saving a draft, and final submission alike. The same term should carry **the same meaning across screens**; if a feature needs a special term, explain it in context.

## 10. Preventing Errors and Supporting Recovery

An accurate mental model helps users **predict**; a good design also helps them **recover** when predictions are wrong or the system fails.

### 10.1. Prevent Errors Before They Happen

For example, in a submission form:

- Clearly state required fields, data types, file limits, and deadlines before users spend effort typing.
- Validate errors at appropriate times instead of making users discover all errors only after clicking submit.
- Confirm before irreversible actions; avoid confirmation dialogs for every minor action, as they train users to dismiss them automatically.
- If unsaved data exists and the user is about to leave the page, consider warning or auto-saving a draft, but **do not promise saving if the system has not actually done it**.

### 10.2. Recovering After Errors

An error message should answer, whenever possible:

1. **What did not complete?** "Work could not be submitted."
2. **Where is the current data?** "Content is still in the draft on this device" if true.
3. **What can the user do?** "Check connection", "Retry", "View submission status", "Contact support".
4. **Is there data loss or risk of duplicate submission?** When outcome is unknown, use neutral wording and a reconciliation path.

For instance, "Connection lost. Please submit again immediately" can be unsafe if the server already received the work. A better message is "Connection lost before receiving confirmation; please check submission status" when a lookup feature exists.

### 10.3. Undo and Irreversible Operations

**Undo** lowers the cost of mistakes and encourages exploring the interface. However, "Undo" should only exist when the system can genuinely reverse the action, including effects on data, notifications, and third parties.

If a delete operation has propagated to another service or sent emails, recovery may only be a **compensating action**, unable to erase every effect that occurred. The interface must communicate this limitation instead of promising complete rollback to the prior state.

## 11. Evaluating Mental Models Through Research and Testing

Designers cannot deduce users' full mental models from personal intuition. You must **observe behavior**, ask how users interpret cues, and check whether messages lead them to make right decisions.

### 11.1. Interviews and Observation

Helpful questions:

- "What do you think happened when you clicked this button?"
- "What does this checkmark mean to you?"
- "What would you do if your internet dropped right after submitting?"
- "Do you think this draft would appear on another phone?"
- "How do you know your work has been graded and the score published?"

Do not ask only "Is the interface easy to use?", as users may answer positively even while misunderstanding the state. Asking them to **explain in their own words** and perform a concrete task usually yields stronger evidence.

### 11.2. Usability Testing

Design a realistic task: "You have 3 minutes to submit the assignment. After submitting, prove that the system recorded your work." Observe:

- How users locate the button and interpret labels.
- How they react to "Sending", "Received", and "Submitted" states.
- Whether they click repeatedly, leave the page, or retry when network fails.
- Whether they find how to check submission status.
- Whether their explanation of confirmation cues matches the contract.

Results should record **situations and reasons**. A high task completion rate can still mask misunderstanding if users "finish submitting" without being able to verify the work was saved.

### 11.3. Useful Metrics

| Metric | Question Answered | Limitation |
| --- | --- | --- |
| Task completion rate | How many reach the goal by observed criteria? | Must define "complete" independently of user confidence. |
| Time on task | How long does it take to achieve the goal? | Shorter is not always better if it causes misclicks or skipped checks. |
| Wrong actions / duplicate sends | Does the UI induce mistaken actions? | Must separate design flaws from network failures or intentional behavior. |
| State comprehension | Do users understand "Received" vs. "Submitted"? | Should be asked verbally and tested in real context. |
| Self-recovery ability | On error, can users continue? | Must simulate representative error cases. |
| Confidence and trust | Do users feel they can rely on the system? | Subjective rating; must cross-check against actual correctness. |

### 11.4. Testing Uncommon States

The happy-path success state is only part of the experience. Also test:

- Slow responses or network drops during submission.
- Server receives request but client times out.
- Login session expires while saving a draft.
- Two tabs editing the same record simultaneously.
- Data saved locally but not synced yet.
- Oversized files or unsupported formats.
- Users using keyboards, screen readers, or small screens.

For each case, check **system behavior**, **displayed messages**, and **user interpretation**. This is where software testing, reliability, and HCI meet.

## 12. End-to-End Example: Redesigning Learning Progress Saving

Suppose a "Complete lesson" feature has an old flow:

1. Learner clicks the button.
2. The button turns into a green checkmark immediately.
3. The browser sends a network request.
4. If the server errors out, the UI leaves the checkmark unchanged; the learner thinks progress was saved.

This is a classic example of a **wrong mental model caused by feedback that misrepresents state**. We want to redesign it without forcing users to understand HTTP, retries, or database transactions.

### 12.1. Define the Contract Before Coding the Interface

Assumed product requirements:

- A lesson is marked complete when the server confirms the saved state.
- Resending the request for the same learner and lesson does not increment completion count.
- If the server does not confirm, the UI must not claim it was saved.
- Learners can look up true status after a lost response.

To support this contract, the backend can use an identifier key, unique constraints, and readable database state. These details do not need to appear on screen, yet they determine **which message is truthful**.

### 12.2. Design Recognizable User States

| Case | Message | Controls |
| --- | --- | --- |
| Not completed | "Mark as complete" | Mark button |
| Sending | "Updating progress..." | Temporarily prevent duplicate clicks while keeping info readable |
| Server confirms success | "Completed" | Checkmark; action matching product rules |
| Server reports save failure | "Could not save progress" | "Retry" if data remains and action is safe |
| Lost response, outcome unknown | "Checking progress..." | "Check again" or automatic reconciliation if supported |
| Saved locally, not synced (if offline supported) | "Saved on device, not synced" | Display connection status and how to sync |

If the product does not support offline storage, **never display "saved on device" merely to reassure the user**. Every displayed state must have a corresponding mechanism in software.

### 12.3. Minimum Test Cases

A test suite should verify:

1. Click mark → UI shows "Updating" before result arrives.
2. Server commits successfully → UI shows "Completed".
3. Server returns failure → UI does not keep a fake success checkmark.
4. Request committed but response lost → UI enters unknown state and offers a lookup path.
5. Repeated clicks → do not create duplicate progress or corrupt state.
6. New state fetched from server after reload → UI matches persisted data.
7. Keyboard and screen reader users → learn about state changes.
8. One learner's data does not appear for another account unless authorized.

These tests cover both correctness and state communication. Measuring tasks with real users adds evidence that labels and flows are **understood accurately**, not just working in code.

## 13. Common Mistakes

| Mistake | Consequence | How to Improve |
| --- | --- | --- |
| Assuming users think like developers | Terminology and screen structure feel unpredictable | Start from users' goals and vocabulary. |
| Showing success right after sending a request | Users believe data is safe even if server may fail | Tie final confirmation to guaranteed outcomes. |
| Spinner with no message | Users do not know what is happening or when to act | Use meaningful status labels and progress. |
| Using one `loading` flag for everything | Cannot separate sending, pending, offline, and error | Model states according to domain logic. |
| Relying on color alone for error or success | Users may miss or misinterpret it | Pair with text, named icons, and accessible announcements. |
| Exposing all internal technical states | Excessive detail increases cognitive load | Translate technical state into actionable information. |
| Saying "Saved" for data only in tab memory | Creates false expectations, erodes trust | Describe exact storage location and guarantee level. |
| Treating timeout as definite failure | Can cause duplicate submissions when server already committed | Provide an unknown state and lookup mechanism. |
| Fake percentage progress bars | Users lose trust when progress stalls | Calculate percentages only from measurable work. |
| Ignoring edge cases | Users get stranded on real errors | Test network drops, expired sessions, long loads, conflicts. |
| Evaluating only by team intuition | Users' mental models are guessed | Observe tasks and ask users to interpret states. |
| Designing Undo without real reversal | False promise of recoverability | Clearly state undoable actions and limits. |

## 14. Practice Exercises

### Exercise A — Distinguish the Three Models

A learning app shows a cloud icon and the text **"Saved"**. In reality, the system only writes drafts to local storage and periodically syncs to the server when online.

1. What mental model might users form from the word "Saved"?
2. How does the actual implementation model differ from what they may infer?
3. Propose two distinct status messages for "saved locally" and "synced".
4. If the server rejects an update due to a conflict, what should the UI help the user do?
5. Name one way to test whether users accurately understand the difference between the two messages.

### Exercise B — Design a State Machine

Design a feature to upload a lesson document with the states `idle`, `uploading`, `verifying`, `uploaded`, `failed`, and `unknown`.

1. Draw the state diagram and label transition conditions.
2. Indicate when the message "Upload succeeded" is valid.
3. Distinguish "all bytes transmitted" from "server verified and stored the document".
4. Identify when the task can be cancelled; what compensating action might be needed?
5. Write three invariants to prevent the UI from showing contradictory messages.

**Hint:** Sending all bytes over the network does not prove the system stored and processed the file properly. Placing final confirmation at the contract boundary avoids confusion.

### Exercise C — Handle Out-of-Order Search Results

A user searches for **"network"**, then quickly switches to **"databases"**. The response for "databases" arrives first, and the response for "network" arrives afterward.

1. If the UI simply renders whichever response arrives last, what will the user see?
2. Propose a mechanism to ensure displayed results match the active keyword.
3. When a request is aborted by the browser, can you assert that the server stopped searching?
4. What test proves the UI cannot be overwritten by a stale response?
5. What status should display when the new keyword yields no results, and when the new query fails?

### Exercise D — Mental Model Research

Prepare a quick user test for the **assignment submission** feature:

1. Write two realistic tasks, including one with a network drop during submission.
2. Write three neutral questions to probe which state users infer.
3. Define "completion" and "accurate understanding" criteria independently of user confidence.
4. List observations to log: repeated clicks, retries, checking confirmation info, leaving the page.
5. Propose one UI change based on a hypothetical finding, then describe how to re-test it.

## 15. Checklist for Designing and Testing System State

- [ ] Identified users, goals, and actions they need to take.
- [ ] Distinguished mental models, conceptual models, and how the real system operates.
- [ ] Clearly defined "succeeded", "processing", "failed", and "unknown".
- [ ] Every message about saved data is backed by the corresponding system guarantee.
- [ ] Documented key states and transitions, avoiding contradictory state combinations.
- [ ] Handled network drops, timeouts, retries, repeated actions, and out-of-order responses.
- [ ] Provided wait feedback and appropriate error recovery paths.
- [ ] Used percentage progress only when backed by measurable work.
- [ ] Important states have clear text labels, not color alone.
- [ ] Verified keyboard usability and status announcements with assistive technologies.
- [ ] Observed users performing tasks and checked that they interpret confirmations accurately.
- [ ] Added tests for state logic, data handling, and error experiences.

**Key takeaway:** The interface is where users build their understanding of the system. Good design helps them answer three questions: **"What can I do?", "What is happening?", and "To what extent is the outcome guaranteed?"** An accurate mental model is built through clear naming, controls, and feedback, backed by sound state logic, network handling, and real data guarantees.
