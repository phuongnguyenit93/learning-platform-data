# Defining the Boundary Between Interactive Flows and Durable Business Processes

## 1. A Web Journey May Be Only One Part of a Business Process

A user creates a purchase request, enters a justification and amount, reviews it, and submits it for approval. The next day, a manager opens the request to approve it. If it remains unprocessed after two days, the system sends a reminder. The overall process can span days even after the creator has closed their browser or their login session has expired.

Spring Web Flow is well suited to orchestrate entering inputs, validating, going back to edit, and confirming within each interactive session. Which reviewer the request is waiting on, when it was submitted, whether it was approved, and when to send reminders must all have their own business lifecycle.

This lesson belongs to the **Integrated Practice** chapter of the **SPRING_WEB_FLOW** module. The goal is to separate responsibilities, design data handoff points, and verify that a business process continues correctly even when the interactive flow has ended or been lost.

Java examples use JDK 17 and the `jakarta.validation` Bean Validation namespace. When explaining internal APIs, this guide references Spring Web Flow **3.0.1**. Purchase request statuses belong to the application's domain model, not built-in Web Flow states.

## 2. Distinguishing Two State Machines

### 2.1. Interactive States Answer: Which Step Is the User On?

```mermaid
stateDiagram-v2
    [*] --> edit
    edit --> review: next and draft saved
    review --> edit: back
    review --> submitRequest: submit
    submitRequest --> submitted: business accepted
    submitRequest --> conflict: request changed
    edit --> closed: leave
    submitted --> [*]
    closed --> [*]
```

States such as `edit` or `review` primarily serve the web interaction. They can hold unsaved input, binding errors, active tabs, or temporary selections.

### 2.2. Business States Answer: What Legal/Operational Status Does the Request Hold?

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: authorized user submits
    DRAFT --> CANCELLED: draft cancelled per policy
    SUBMITTED --> APPROVED: approver accepts
    SUBMITTED --> REJECTED: approver rejects
    SUBMITTED --> WITHDRAWN: withdrawn per policy
```

This model must live in the business data store alongside its ID, version, actor, and related details. Closing the review page does not automatically transition the request to `CANCELLED`. Ending the flow at `submitted` likewise does not mean a manager has approved it.

You do not need a one-to-one business status for every `view-state`. Conversely, the same `SUBMITTED` state can be displayed through a list page, detail page, API, or the manager's approval flow.

| Question | Where the Answer Lives |
| --- | --- |
| Is the user currently editing or reviewing the form? | Interactive flow |
| Which field just failed binding? | Form/binding layer and messages for that interaction |
| Has the request been submitted yet? | Durable business data |
| Who is permitted to approve and up to what limit? | Business policy and server-side authorization |
| After two days, who needs a reminder? | Deadline data and an independently scheduled processor |
| After session expiration, which record does the user reopen? | Business ID and an authorization-checked query |

## 3. "Saving Flow State" Is Not "Persisting a Business Process"

A flow execution is one run of a flow definition that can pause for interaction and resume on a later request. That contract is reflected in [FlowExecution API 3.0.1](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/execution/FlowExecution.java).

The repository can persist execution snapshots to support requests across the journey. Yet having a snapshot does not automatically provide:

- An identifiable record for someone else to process after the creator's session ends.
- An audit trail of committed business changes.
- Timers or reminders that fire when no browser is open.
- Concurrency control across multiple accounts and access channels.
- Retries, resumption, or side-effect reconciliation after process crashes.
- Long-lived data read contracts surviving application upgrades.

Per [FlowExecutionContext API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionContext.html), an execution models a conversation with a client; the request context drives an execution within a given request. That is a very different boundary from a dossier managed across multiple days and participants.

Not every application needs a dedicated workflow engine. For straightforward processes, a request table, transition-enforcing services, and a reminder worker may suffice. Regardless of tooling, business data and continuation mechanics must stay decoupled from keeping a web session alive.

## 4. Rules for Dividing Responsibilities

A practical test question: **if you deleted every active flow execution for this user, what facts must the system still know to honor its commitments?** Those facts generally require an independent business store.

| Responsibility | Interactive Flow | Business Service & Data | Worker / Durable Coordinator |
| --- | --- | --- | --- |
| Multi-step form entry | Leads | Supplies reference data when needed | Not involved |
| Binding and field error display | Leads | Re-validates business rules on command | Independent of UI errors |
| Saving draft for reopening | Invokes command per user intent | Stores draft, owner, version, and permissions | Cleans up expired drafts if applicable |
| Submitting for approval | Captures confirmation and calls service | Validates and commits transition | Picks up post-commit work if needed |
| Approval by another person | Separate flow or UI | Verifies permissions, status, and version | Orchestrates follow-up steps if any |
| Two-day reminder | Displays info | Persists deadline/policy | Detects due items and executes |
| Leaving page or session timeout | Ends/loses interactive context | Does not mutate business status on its own | Continues according to persisted status |
| Withdrawing a submitted request | Sends an explicit command | Decides withdrawal eligibility and persists outcome | Stops/adjusts downstream work per contract |

Services must enforce rules even when commands arrive from a REST API, admin tool, or background job. Never treat "passed through the review screen" as the sole proof that a request is eligible for submission.

## 5. Designing Data and Identifiers at the Handoff Boundary

### 5.1. Separating Flow Identifiers from Record Identifiers

An application may require several distinct IDs:

| Identifier | Meaning |
| --- | --- |
| Flow execution key | Continues an in-flight interaction managed by the repository |
| `purchaseRequestId` | Purchase dossier shared across sessions and channels |
| `version` | Data version for detecting concurrent updates |
| `submissionKey` | Identifies retries of the same submission intent |
| Event/publication ID | Tracks messages or publications requiring delivery |
| Correlation ID | Links logs/traces across related operations |

Never use an execution key as a record ID or proof of authorization. Users reopen a record by business ID, the system checks permissions, and then it starts a fresh flow with live data.

### 5.2. The Form Is Not the Final Source of State

A form model can hold the ID, read version, and editable fields. The model should be lightweight and serializable if required by the repository; never store attached persistence entities, service beans, requests, or transactions.

Abbreviated example—place each public type in its own file in production:

```java
package example.procurement;

import java.io.Serializable;
import java.math.BigDecimal;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class PurchaseForm implements Serializable {
    private static final long serialVersionUID = 1L;

    private Long requestId;
    private long version;

    @NotBlank
    private String purpose;

    @NotNull
    @DecimalMin("1")
    private BigDecimal amount;

    public Long getRequestId() { return requestId; }
    public long getVersion() { return version; }
    public String getPurpose() { return purpose; }
    public void setPurpose(String purpose) { this.purpose = purpose; }
    public BigDecimal getAmount() { return amount; }
    public void setAmount(BigDecimal amount) { this.amount = amount; }

    public void replaceWith(DraftView draft) {
        requestId = draft.requestId();
        version = draft.version();
        purpose = draft.purpose();
        amount = draft.amount();
    }
}
```

```java
package example.procurement;

import java.io.Serializable;
import java.math.BigDecimal;

public record DraftView(Long requestId, long version,
                        String purpose, BigDecimal amount)
        implements Serializable {
}
```

```java
package example.procurement;

import java.io.Serializable;
import java.time.Instant;

public record SubmitReceipt(Long requestId, long submittedVersion,
                            Instant submittedAt) implements Serializable {
}
```

This example assumes a fixed currency per application; if multiple currencies are supported, add and validate `currency` per policy. Never infer currency from a bare `BigDecimal`.

The ID and version are populated by the service; the binder allows only `purpose` and `amount`. Even so, the service re-checks ID, permissions, version, and content because the web form is not the sole trust boundary.

### 5.3. Persist Only Committed Data

A user typing into a field inside flow scope does not mean the durable draft was updated. The UI should distinguish "editing", "draft saved", and "submitted".

When saving a draft succeeds, the service returns the new version and the form updates its version. When submission succeeds, the receipt proves submission was accepted/committed per contract; the receipt is not an approval decision.

## 6. Flow-Independent Service Contract

```java
package example.procurement;

import java.math.BigDecimal;

public interface PurchaseApplication {
    DraftView loadEditable(Long requestId, String actorId);

    DraftView saveDraft(Long requestId, long expectedVersion,
                        String purpose, BigDecimal amount, String actorId);

    SubmitReceipt submit(Long requestId, long expectedVersion,
                         String submissionKey, String actorId);
}
```

These methods take no `RequestContext`, flow scope, or execution key. Callers may be Web Flow actions or any other adapter. Errors such as unauthorized access, stale version, or disallowed status need explicit application-level contracts.

In this design, `submit` submits the already-saved draft currently under review. It never accepts a full entity or a browser-supplied `status` to overwrite the database.

### What Must a Submission Transaction Do?

At the contract level, submission may involve:

1. Resolving the actor from the authenticated context and checking permissions on the dossier.
2. Checking for an existing receipt for the same submission intent if handling a retry; verifying payload/scope alignment.
3. Reading current state and checking version, `DRAFT` status, spending limits, and mandatory rules.
4. Transitioning `DRAFT` to `SUBMITTED` using concurrency-safe updates.
5. Recording submitter, submission timestamp, locked payload, and business audit trail.
6. Saving the deduplication receipt and outbox/publication row if downstream steps run asynchronously.
7. Committing and returning the result to the web adapter.

For conditional updates, an illustrative SQL statement enforcing status/version protection is:

```sql
UPDATE purchase_request
SET status = 'SUBMITTED',
    submitted_by = :actorId,
    submitted_at = :submittedAt,
    version = version + 1
WHERE id = :requestId
  AND status = 'DRAFT'
  AND version = :expectedVersion;
```

Always check the affected row count. This SQL does not replace authorization, limit checks, receipts, or auditing; everything requiring atomicity belongs inside the designed transaction. In multi-tenant systems, enforce tenant scoping on both access and data mutations.

Spring manages service transactions when properly configured. Proxy behavior and `@Transactional` requirements are described in [Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html). Never slap the annotation onto a manually instantiated object and assume transactions apply.

## 7. Integrating the Service into a Short Interactive Flow

### 7.1. Actions Translating Business Errors into Interactive Outcomes

The example below assumes the application defines `StaleDraftException`, `SubmissionRejectedException`, and a `PurchaseApplication` bean. These exceptions are application types you implement, not Web Flow APIs.

```java
package example.procurement;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.webflow.execution.RequestContext;

public final class PurchaseActions {
    private final PurchaseApplication application;

    public PurchaseActions(PurchaseApplication application) {
        this.application = application;
    }

    public PurchaseForm load(Long requestId, String actorId) {
        PurchaseForm form = new PurchaseForm();
        form.replaceWith(application.loadEditable(requestId, actorId));
        return form;
    }

    public boolean saveDraft(PurchaseForm form, String actorId,
                             MessageContext messages) {
        try {
            DraftView saved = application.saveDraft(
                    form.getRequestId(), form.getVersion(),
                    form.getPurpose(), form.getAmount(), actorId);
            form.replaceWith(saved);
            return true;
        } catch (StaleDraftException ex) {
            messages.addMessage(new MessageBuilder().error()
                    .code("purchase.draft.changed")
                    .defaultText("The request has changed; please reconcile before saving again")
                    .build());
            return false;
        }
    }

    public String submit(PurchaseForm form, String actorId,
                         RequestContext context) {
        String key = (String) context.getFlowScope().get("submissionKey");
        try {
            SubmitReceipt receipt = application.submit(
                    form.getRequestId(), form.getVersion(), key, actorId);
            context.getFlowScope().put("receipt", receipt);
            return "submitted";
        } catch (StaleDraftException ex) {
            return "conflict";
        } catch (SubmissionRejectedException ex) {
            return "rejected";
        }
    }
}
```

`saveDraft` returns `false` so the view transition stays on the input screen when a conflict occurs. In the submit `action-state`, the returned string maps to an event choosing the next branch. Never catch all exceptions and report "submitted"; infrastructure failures need dedicated handling and can leave transaction outcomes uncertain for the client.

### 7.2. Flow Terminating Once Interactive Handoff Completes

Assume the application already configures Spring MVC, authentication, flow registry, view factory, conversion, and validators. Because the form uses the `jakarta` namespace, ensure a compatible validation provider is active. `currentUser.name` here must resolve to a stable application actor identifier; multi-tenant systems resolve the tenant server-side.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="requestId" type="long" required="true"/>

    <on-start>
        <evaluate expression="purchaseActions.load(requestId, currentUser.name)"
                  result="flowScope.form"/>
        <set name="flowScope.submissionKey"
             value="T(java.util.UUID).randomUUID().toString()"/>
    </on-start>

    <view-state id="edit" model="form">
        <binder>
            <binding property="purpose"/>
            <binding property="amount"/>
        </binder>
        <transition on="next" to="review">
            <evaluate expression="purchaseActions.saveDraft(
                        form, currentUser.name, messageContext)"/>
        </transition>
        <transition on="leave" to="closed"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review">
        <transition on="back" to="edit"
                    bind="false" validate="false"/>
        <transition on="submit" to="submitRequest"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="submitRequest">
        <evaluate expression="purchaseActions.submit(
                    form, currentUser.name, flowRequestContext)"/>
        <transition on="submitted" to="submitted"/>
        <transition on="conflict" to="conflict"/>
        <transition on="rejected" to="cannotSubmit"/>
    </action-state>

    <view-state id="conflict">
        <transition on="leave" to="closed"/>
    </view-state>

    <view-state id="cannotSubmit">
        <transition on="leave" to="closed"/>
    </view-state>

    <end-state id="submitted" view="submission-receipt"/>
    <end-state id="closed"/>
</flow>
```

This is the flow portion of the exercise; templates and application wiring are omitted from the XML snippet. `submission-receipt` merely confirms submission; the application exposes a separate dossier lookup page by business ID to track subsequent progress.

Disabling binding/validation on `review` prevents that request from mutating form fields. The `submit` service still verifies the currently persisted draft and version. Never interpret `validate="false"` as permission to skip business rules.

Leaving the flow via `leave` discards characters typed since the last successful save, because that transition skips binding. If product requirements include "Save and Exit", expose an explicit event/command with clear messaging instead of silently changing what the close button means.

A conflicted form stays intact so the user can compare values; never overwrite in-progress edits with the latest DB record automatically. Depending on product needs, you can offer a button to open the current version or a separate merge workflow.

## 8. Where Do Transactions and Locks Stop?

### 8.1. Never Hold Transactions While the User Thinks

Loading, saving drafts, submitting, and approving each run short transactions scoped to their operation. Never hold a database transaction open from `edit` through `review` waiting for a manager the next day.

A transaction guarantees atomicity within a bounded execution scope and resource set. It does not turn into a multi-request business workflow. Spring distinguishes logical/physical transaction scopes and propagation rules in [Transaction Propagation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html).

A multi-day process consists of multiple distinct commits, each governed by status and version rules. Undoing an already-committed effect requires a new business command or compensating action—never clicking Back to roll back history.

### 8.2. Flow Locks Do Not Protect Concurrent Actors on the Same Dossier

In `FlowExecutorImpl` 3.0.1, the resume path acquires a repository lock while reading, resuming, and saving/removing an execution. See [FlowExecutorImpl](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/executor/FlowExecutorImpl.java).

That lock protects the repository's internal execution state. Never rely on it as the sole protection for `purchaseRequestId`, because the same dossier can be opened in another execution, by another account, or via another API.

Example of two tabs reading version 7:

```text
Tab A: saveDraft(expectedVersion=7) → commits version 8
Tab B: saveDraft(expectedVersion=7) → conflict, does not overwrite version 8
```

Similarly, if `review` shows version 8 while an administrator updated the dossier to version 9, submitting version 8 must re-check. Reaching `review` does not prove data is still current.

### 8.3. Business Commit Can Succeed While the Response Fails

An important failure mode:

```text
DB commits SUBMITTED and receipt successfully
→ saving snapshot or HTTP connection fails
→ browser never receives the receipt
```

The client lacking a response does not mean the database rolled back. Services must support safe lookup/retries; the UI can direct the user to the dossier status page to see what happened.

Never attach audit creation or downstream task dispatch solely to a "flow ended" listener assuming it is atomic with the submit transaction. Flow listeners are good for observing interaction lifecycles; business evidence must commit alongside the business record itself.

## 9. Preventing Duplicates Where Side Effects Can Occur

`submissionKey` in the example flow identifies retries within the same journey. It alone does not cover every case:

- After session expiration, a new flow can generate a fresh key.
- A user can open two flows for the same dossier.
- Another API can submit the same intent outside the flow.
- Two requests can arrive before either receives a receipt.

Therefore, the service needs both an idempotency contract and status/version guards. For single-submission requests in this simplified model, the `DRAFT` → `SUBMITTED` transition must be database-enforced; a new key must never allow a second submission from `SUBMITTED`.

An illustrative policy:

| Scenario | Expected Behavior |
| --- | --- |
| Same actor, same operation key, and same intent payload | Return stored receipt after checking current permissions |
| Same key, yet different request ID, version, or payload | Reject improper key reuse |
| New key, yet dossier is already `SUBMITTED` | Create no second transition/outbox row; return status/receipt or already-submitted error |
| Stale version while still `DRAFT` | Report conflict; never submit content the user did not review |
| Different account using the same key string | Never expose another account's receipt |

Key scoping should include actor/tenant and operation type per contract, backed by unique constraints or equivalent synchronization. Payloads must be compared semantically; enforcing a unique key without comparing content can return the wrong result.

If your product allows editing and resubmitting after `REJECTED`, introduce a separate revision or submission-attempt record. Never loosely reopen `DRAFT` → `SUBMITTED` in a way that overwrites receipts and audits from earlier attempts.

Never claim every side effect is "exactly once" merely because a UUID exists. For external services, enforce deduplication keys and reconciliation rules at that integration boundary.

## 10. Downstream Business Steps Run Independently of Web Sessions

### 10.1. Dispatching Work After Commit Without Losing Tasks

After submission, the system may need to create an approval task and send notifications. If you commit the DB first and send a message afterward, the process might crash in between. If you send before commit, consumers might read an uncommitted or rolled-back dossier.

One solution is writing an outbox/publication record inside the same transaction as `SUBMITTED` and the audit entry. A dispatcher reads that record, publishes the work, and marks completion per chosen mechanism. Because redelivery can occur, consumers must check event IDs/statuses to avoid creating duplicate approval tasks or notifications outside policy.

`@TransactionalEventListener` attaches handlers to transaction phases—defaulting to after-commit—yet in-memory listeners do not survive process crashes for replay. See [Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

One mechanism that persists publication tracking is the Event Publication Registry in Spring Modulith; its docs describe recording and retrying incomplete publications. That is an integration option to evaluate against your application's version/infrastructure, not a requirement for using Web Flow. See [Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html).

### 10.2. Approvers Have Their Own Interactive Session

A manager opens the approval task by business ID. The application verifies role, org scope, `SUBMITTED` status, and current version, then renders an approval form.

```text
Creator's flow:
edit → review → submit → ends

Durable business state:
DRAFT → SUBMITTED → awaits persisted decision

Approver's flow at a later time:
load task → inspect dossier → decide → ends

Service:
approve/reject enforcing current actor, version, and rules
```

Never pass the creator's execution key to the manager to "resume" the same session. Both users have different permissions, interactive state, and login lifecycles; the dossier itself links the two work sessions.

Nor does a `subflow-state` create a durable approval task for another account. Subflows are useful for reusing steps within a single interactive session, such as selecting a cost center or adding vendor details. When handing work off to another person later, create a durable business task with its own ID and permissions.

### 10.3. Reminders and Deadlines Require Persisted Timestamps

Reminder times can be derived from `submittedAt` or a persisted `dueAt` per policy. A periodic worker or workflow engine detects due tasks, re-checks current status, and sends reminders.

Never rely on a JavaScript timer on a waiting page to mark a dossier overdue. Never use session timeout duration as a business deadline. An approver might have acted from another device; the worker must re-read live status before creating reminders or escalating overdue items.

Business timestamps and timezone policies must be explicit. For retries, persist attempt counts and next-retry timestamps; never expect a sleeping thread inside a web process to survive restarts.

## 11. When Are Data + Services Enough, and When Is an Orchestrator Needed?

| Process Characteristic | Typically Appropriate Design |
| --- | --- |
| One user completes multi-step entry ending in a short command | Web Flow for interaction; service/DB for committed effect |
| Draft must reopen across multiple sessions | Persist business draft and relaunch flow from draft |
| Single approval step and simple deadline | Status/task table plus worker suffices if contracts are clear |
| Multiple roles, parallel branches, multiple deadlines, and compensation | Consider a workflow engine/orchestrator with durable storage and ops tooling |
| Long-running machine tasks needing retries or checkpoints | Batch/job runner or durable execution engine suited to workload |
| Screen navigation and form error display only | Do not turn every `view-state` into a business status |

Do not judge solely by screen count. Two screens can belong to a month-long business process; ten screens can belong to one brief data-entry session.

If adopting a workflow engine, clearly define what it owns: scheduling, user tasks, retries, timers, or execution audit. Business invariants such as spending limits, approval authority, and dossier consistency must still be guarded at the right boundaries. Never let two systems freely mutate status without a synchronization contract.

Domain status and orchestrator state can coexist. Define which source is authoritative for business outcomes and how reconciliation handles interrupted updates between systems; never treat them automatically as one shared transaction.

## 12. Recovery, Leaving the Flow, and Withdrawing Are Distinct Operations

| Event | Interactive Effect | Business Effect to Design |
| --- | --- | --- |
| `back` on `review` | Returns to `edit`, preserves model appropriately | Does not undo the previous `saveDraft` |
| `leave` while editing | Ends interactive session | Saved draft remains; unsaved edits may be lost |
| Session expires | Old execution cannot resume | Reopen via business ID if still authorized |
| User retries submit after network error | May represent the same submit intent | Look up / apply idempotency; create no second submission |
| Withdraw a `SUBMITTED` request | Separate confirmation flow/action | `WITHDRAW` command with rules, audit, and downstream effects |
| Manager rejects | Ends approval session | `REJECTED` persisted with version and permissions |
| Approval already triggered external systems | UI may simply show current status | Cancellation/compensation, if allowed, requires its own business workflow |

On the reopen path, query status before selecting UI. If the dossier is already `SUBMITTED`, never let `loadEditable` sneak it back into the edit screen and overwrite it. Open a read-only detail page or a flow matching currently permitted actions instead.

If an old flow snapshot becomes incompatible after an application upgrade, a schema/version-managed business draft serves as the basis to resume work. Never assume every variable ever placed in flow scope was durably persisted.

For file attachments, successfully uploading into a request temporary file is not enough. Move the file to managed storage with an explicit lifecycle and attach its ID/metadata to the dossier once retained. The flow holds only references and display state.

## 13. Testing to Prove the Boundaries

### 13.1. Each Test Layer Answers Its Own Questions

| Layer | What Must Be Proven |
| --- | --- |
| Flow execution | `Next`/`Back`/`Leave`, action outcomes, interactive errors, and receipts/outcomes |
| MVC/binding | Whitelisted fields only, conversion/validation, and authenticated principal |
| Application/domain service | Permissions, status, versioning, idempotency, and write side effects |
| Persistence/outbox | Request, audit, receipt, and publication commit/rollback per contract |
| Worker/orchestrator | Task pickup, timers, retries, and post-crash reconciliation |
| End-to-end | Creator submits, session ends, another actor processes, creator views updated outcome |

Asserting state `submitted` in a flow test does not prove the database is `SUBMITTED`. Conversely, inspecting only DB rows misses a form binding an extra `ownerId` or a review screen displaying the wrong amount.

### 13.2. Mandatory Exercise Scenario Suite

| Case | Action | Expected Outcome |
| --- | --- | --- |
| B01 | Valid form edits and `Next` | Draft saved; form receives new version and enters `review` |
| B02 | `Next` with invalid input | Stays in `edit`; submit command not called |
| B03 | `Back` from `review` | Retains saved data; no business submit transition occurs |
| B04 | `Leave` before submit | Flow ends; does not automatically turn draft into `CANCELLED` |
| B05 | Valid `submit` | DB `SUBMITTED`, receipt/audit/publication recorded per contract; flow ends |
| B06 | Submit from two tabs | No duplicate submit transitions or duplicate approval tasks |
| B07 | Resubmit same key after lost response | Retrieves existing committed outcome or safely re-handles |
| B08 | New flow with new key opens already-submitted dossier | Does not create a second submission merely because the key is new |
| B09 | Save draft with stale version | Reports conflict; does not overwrite newer changes |
| B10 | Session expires after saving draft | New flow loads accurate, authorized business data |
| B11 | Delete execution after submit | Approver can still locate and process the dossier |
| B12 | Worker crashes after commit before dispatching notification | Task is recovered/reconciled; processing duty is not lost |
| B13 | Unauthorized approver | Cannot alter status even with valid URL or ID |
| B14 | Two approvers act concurrently | One valid decision commits per policy/version |
| B15 | Reminder fires after dossier already approved | No invalid overdue action taken against wrong status |
| B16 | Snapshot/HTTP failure after submit commit | No false rollback reported; receipt/status lookup path exists |

To test transactions and deduplication, use a real test DB and receipt store. A mock always returning the same receipt helps test navigation, yet proves neither unique constraints nor concurrency control.

### 13.3. Special Test: Drop the Web Session While Preserving Business State

Run in an isolated practice environment:

1. Creator saves a draft and records the business ID.
2. Invalidate the session/delete the execution using test controls, then log in again.
3. Reopen the dossier by ID and verify committed data; unsaved edits are not assumed intact.
4. Submit successfully, then delete the creator's execution again.
5. Manager logs in under a separate account and approves through their own service/flow.
6. Worker processes due reminders or publications per policy independently of the creator's browser.
7. Creator reopens the detail page and sees the current status and accurate history.

This is a verification guide, not a claim that these steps were executed while writing this lesson. If step 5 works only while the creator's session remains alive, revisit where state and processing ownership live.

## 14. Practice Deliverables

Learners should complete the following in their practice application:

1. Two separate diagrams for the interactive flow and business states, with explicit handoff points.
2. A data table distinguishing transient fields, saved drafts, committed submission data, and audit records.
3. Commands/services with explicit actor, version, idempotency, and outcome contracts.
4. Independent entry and approval flows, accessing dossiers by authorization-checked business IDs.
5. Mechanisms to continue work after commit and after process failures suited to process scale.
6. A test suite proving journeys, data, and downstream processing survive web session termination.

The single most important evaluation criterion is being able to explain clearly what was committed at every response boundary: merely typed by the user, draft saved, submitted, or approved. When these states have clear owners, Web Flow can stay focused on multi-step interaction while the business process runs and recovers according to its true lifecycle.
