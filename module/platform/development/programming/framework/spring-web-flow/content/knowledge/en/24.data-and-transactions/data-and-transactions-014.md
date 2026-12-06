# Designing Durable Drafts and Business-Level Resume Mechanisms

## 1. Why are durable drafts needed?

A Spring Web Flow journey often spans multiple HTTP requests. Users may enter information, leave the page, close the browser, let their login session expire, or return hours later. If data lives solely in a flow execution's memory, the application may no longer have enough information to continue the journey when the execution or session expires.

For workflows such as bookings, profile registration, order creation, or multi-step declarations, users typically need the ability to:

- Save entered information and continue later.
- Sign back in and open their exact draft.
- Resume from a valid business step after the old flow execution is gone.
- Prevent data loss when requests are retried or two tabs edit concurrently.
- Prevent other users from guessing a draft ID and accessing the data.

The solution is to persist a **business draft** in a durable data store and use Spring Web Flow to orchestrate views, states, and events. A flow execution can resume if the repository still holds its state; if the execution expired, the application can create a new execution from the saved draft after verifying permissions and business state.

This lesson belongs to the **Data and Transactions** chapter of the **SPRING_WEB_FLOW** module. When modeling a multi-step journey with states, events, transitions, and subflows, distinguish flow orchestration state from long-lived business data. Separating the two makes Spring MVC integration, session management, transaction handling, and workflow recovery predictable.

## 2. Distinguishing flow execution from business draft

These two types of data serve different purposes:

| Component | Contents | Lifecycle |
| --- | --- | --- |
| Flow execution | Current state, events, scopes, orchestration data, and continuation position | Governed by Web Flow's repository and execution retention policy |
| Business draft | User-entered data, owner, business status, version, and expiration | Governed by business policy; can outlive the flow or HTTP session |

Spring Web Flow's **`FlowExecutionRepository`** manages saving and restoring execution state as configured. The repository may use server-side storage or continuation-based storage depending on configuration. Whether an execution can be resumed depends on the repository, session, execution key, and retention limits.

Business drafts should be stored separately in a database or durable store. They do not vanish just because a flow execution is no longer retained. When the user returns, the application can load the draft, verify its status, and open a new flow execution to continue from the right step.

Never treat a flow execution key as a draft ID, or treat possessing an execution key as proof of authorization. Execution keys locate flow state; draft access control must be verified at the business layer.

~~~mermaid
flowchart TD
    A["User opens journey"] --> B["Spring Web Flow"]
    B --> C["Flow execution repository"]
    C --> D["Save/restore state and continuation"]
    B --> E["BookingService"]
    E --> F["Durable draft store"]
    F --> G["Draft, owner, status, version"]
    H["User returns"] --> I["Authenticate and check permissions"]
    I --> F
    F --> J["Create or resume appropriate flow"]
    J --> B
~~~

The flow drives the journey; the business data store holds recoverable content. The two mechanisms work together without replacing each other.

## 3. Designing the draft lifecycle

Before implementing, define business statuses and allowed transitions clearly. A booking draft might follow this lifecycle:

| Status | Meaning | Allowed actions |
| --- | --- | --- |
| **DRAFT** | In progress, unconfirmed | Edit, save, resume, or cancel |
| **SUBMITTED** | Official request submitted | View outcome; no longer editable as a draft |
| **CANCELLED** | Cancelled by user | View info or start a new one |
| **EXPIRED** | Past business deadline | Restart or request support per policy |

Never let the UI determine status solely via a hidden field. Status must be managed by the server-side service/domain. Every command must check the current status before mutating it.

A draft data structure might include:

| Property | Purpose |
| --- | --- |
| **id** | Draft identifier |
| **ownerId** | Owner determined from authenticated context |
| **status** | Current business status |
| **version** | Detects concurrent updates |
| **createdAt**, **updatedAt** | Tracks creation and save timestamps |
| **expiresAt** | Draft deadline per policy |
| Business fields | Entered data needed to continue |
| **submittedAt** or **completedAt** | Completion timestamp if applicable |

Store only the data needed to resume business work. Never store passwords, access tokens, payment card details, or integration secrets in a draft. If sensitive data must be referenced, use an ID or secure token managed by a dedicated vault/system.

## 4. Saving drafts at business checkpoints

You do not need to write to the database every time a user types a character. Define meaningful checkpoints, such as:

- The user clicks "Save draft".
- The user moves from the personal details step to the service selection step.
- The user completes a major section of the form.
- The flow is about to enter the confirmation step and needs the latest state persisted.

Each save should be a short transaction completing before the request responds. Never open a database transaction and hold it while the user reads forms or waits to confirm. Users may pause for minutes or hours; long transactions hold locks and connection resources unnecessarily.

A typical save flow:

1. Receive the bound form model.
2. Validate structure and business rules.
3. Identify the current user from the security context.
4. Load the draft by both ID and owner.
5. Verify the draft is still in an editable status.
6. Apply allowed fields and save inside a transaction.
7. Return the new version along with display information.

Service example:

~~~java
@Service
public class BookingDraftService {

    private final BookingDraftRepository repository;
    private final CurrentUserProvider currentUser;
    private final Clock clock;

    public BookingDraftService(
            BookingDraftRepository repository,
            CurrentUserProvider currentUser,
            Clock clock) {
        this.repository = repository;
        this.currentUser = currentUser;
        this.clock = clock;
    }

    @Transactional
    public DraftSnapshot saveDraft(
            String draftId,
            long expectedVersion,
            EditBookingDraftForm form) {

        String ownerId = currentUser.requireUserId();

        BookingDraft draft = repository
            .findByIdAndOwnerId(draftId, ownerId)
            .orElseThrow(DraftNotFoundException::new);

        if (!draft.isEditableAt(clock.instant())) {
            throw new DraftNotEditableException();
        }

        if (draft.getVersion() != expectedVersion) {
            throw new DraftConflictException();
        }

        draft.updateFrom(form);
        draft.touch(clock.instant());

        repository.saveAndFlush(draft);
        return DraftSnapshot.from(draft);
    }
}
~~~

This example assumes the entity uses optimistic locking and the repository queries by both ID and owner ID. `updateFrom` applies only permitted fields from the form model; it does not copy the entire request onto the entity. Explicit version checking yields clear conflict errors; `@Version` on the entity is still required so the database catches races occurring between read and write.

## 5. Preventing overwrites when multiple tabs or requests edit concurrently

A user may open the same draft in two tabs. Tab A and Tab B both read version 4. Tab A saves first, creating version 5. If Tab B proceeds to write without checking the version, A's newer data can be overwritten.

Use optimistic locking to detect this case:

~~~java
@Entity
public class BookingDraft {

    @Id
    private String id;

    private String ownerId;

    @Enumerated(EnumType.STRING)
    private DraftStatus status;

    @Version
    private long version;

    // Business fields and domain methods.
}
~~~

The form or command carries the read version. On save, the service verifies the expected version and updates within a transaction. If the version no longer matches, the application should:

- Preserve the previously saved draft.
- Notify the user that the data was updated elsewhere.
- Allow reloading the new data so the user can decide how to re-edit.
- Avoid silent overwrites without explicit merge rules.

`@Version` does not replace ownership checks or status checks. It only detects concurrent update conflicts.

If business rules allow multiple collaborators to edit together, design explicit collaboration policies—such as edit locks, field partitioning, or merge rules. Never assume a draft is safe for multi-user editing simply because each request runs in a transaction.

## 6. Structuring the flow to save and resume drafts

The flow should retain the draft ID and temporary orchestration data. Durable content is read and written via services. A small form DTO restricts bound input.

Illustrative flow example:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="draftId" type="java.lang.String"/>

    <on-start>
        <evaluate
            expression="bookingDraftService.loadFormForCurrentUser(draftId)"
            result="flowScope.draftForm"/>
    </on-start>

    <view-state id="details"
                view="booking/details"
                model="draftForm">
        <transition on="saveAndContinue" to="saveAndReview"/>
        <transition on="saveForLater" to="saveDraft"/>
    </view-state>

    <action-state id="saveDraft">
        <evaluate
            expression="bookingDraftService.saveDraft(
                draftId,
                flowScope.draftForm.version,
                flowScope.draftForm)"/>
        <transition on="success" to="saved"/>
    </action-state>

    <action-state id="saveAndReview">
        <evaluate
            expression="bookingDraftService.saveDraft(
                draftId,
                flowScope.draftForm.version,
                flowScope.draftForm)"/>
        <transition on="success" to="review"/>
    </action-state>

    <view-state id="review" view="booking/review">
        <transition on="confirm" to="submit"/>
        <transition on="edit" to="details"/>
    </view-state>

    <action-state id="submit">
        <evaluate expression="bookingDraftService.submitDraft(draftId)"/>
        <transition on="success" to="completed"/>
    </action-state>

    <end-state id="saved"/>
    <end-state id="completed"/>
</flow>
~~~

This structural example requires adapting expression syntax, form mappings, and validation handling to your project's Web Flow version. Action-states decouple user events from persistence operations. In real implementations, the service takes the expected version, returns results or throws appropriate business errors, and the flow includes validation and conflict branches.

## 7. Resuming by business logic while the flow execution still exists

When a user returns and the old flow execution still lives in the repository, the application can resume that execution via Web Flow's mechanism. An execution key or continuation locates the corresponding state depending on repository settings.

However, before processing a resume request, the application still must ensure:

- The user is authenticated and the session is valid.
- The draft belongs to the current user or the user has access permission.
- Business status still permits continuing.
- The draft has not expired.
- Preconditions that could have changed since the last save are re-checked.

Flow state may have been saved earlier while the database draft changed via another request or a background process. Therefore, never place blind trust in snapshot data inside flow scope for critical business decisions. Before confirming, the service must reload or re-verify durable state.

## 8. Recovering when the flow execution has expired

If the session expires, the execution is evicted, or the continuation becomes invalid, the user cannot resume the old flow. That does not have to mean losing the draft. If the draft was durably persisted, the application can start a fresh flow execution.

Draft resume workflow:

1. User opens the drafts list or a resume link.
2. Application authenticates the user.
3. Service loads the draft by ID and owner ID—never by ID alone.
4. Service checks status, expiration, and permission to resume.
5. Application determines the appropriate business state to start the new flow.
6. New flow loads the form model from the draft and continues the journey.
7. Before critical operations, the service re-checks version and status.

~~~mermaid
flowchart TD
    A["User chooses Resume draft"] --> B{"Old execution still valid?"}
    B -- "Yes" --> C["Restore flow execution"]
    B -- "No" --> D["Authenticate user"]
    D --> E["Load draft by ID and owner"]
    E --> F{"Unexpired and permitted to resume?"}
    F -- "No" --> G["Notify expired or unauthorized"]
    F -- "Yes" --> H["Create new flow execution"]
    H --> I["Populate data from draft"]
    C --> J["Verify business status"]
    I --> J
    J --> K["Continue from appropriate step"]
~~~

Do not attempt to reconstruct exact old UI states by reading arbitrary parameters from URLs. A durable draft should record business progress—such as `DETAILS_COMPLETED` or `WAITING_FOR_REVIEW`—and the new flow selects its starting state from that status. This lets you refactor UI screens or flow definitions without coupling draft records to old state IDs.

If the flow definition changes between visits, consider storing a `workflowVersion` or `schemaVersion` on the draft. When an older version is no longer compatible, the service can migrate data, ask the user to re-confirm, or route the draft for support.

## 9. Expiration, cleanup, and retention policy

Drafts need business lifetimes. For example, a price quote may remain valid for 24 hours; an application form may be kept for 30 days. Expiration must be stored on the server and checked on resume or submit.

A cleanup job can mark overdue drafts as `EXPIRED`, then delete or archive data per retention policy. Do not rely solely on HTTP session eviction to clean up drafts, since durable drafts have an independent lifecycle.

A retention policy should define:

- How long a draft can be resumed.
- Which data is kept after expiration.
- When unnecessary personal data is purged.
- How submitted or cancelled drafts are handled.
- How users are notified when resumption is no longer possible.

When a user opens an expired draft, do not restore it into the flow as if it were still valid. Clearly display its status and offer appropriate next actions, such as starting a new request or contacting support.

## 10. Transactions on confirmation and preventing duplicate processing

Saving a draft and confirming a business operation are two distinct operations. Users may click confirm multiple times, browsers may retry requests, or networks may drop after the server finished processing but before the response reached the browser.

The confirmation service must be idempotent: repeated submission of the same confirmation request must not create multiple orders or multiple charges. Use a server-generated and server-managed request ID/idempotency key combined with a unique constraint in the data store.

Conceptual handling example:

~~~java
@Transactional
public SubmissionResult submitDraft(
        String draftId,
        String idempotencyKey) {

    String ownerId = currentUser.requireUserId();

    SubmissionResult previous =
        submissionRepository.findByIdempotencyKey(idempotencyKey);

    if (previous != null) {
        return previous;
    }

    BookingDraft draft = repository
        .findByIdAndOwnerId(draftId, ownerId)
        .orElseThrow(DraftNotFoundException::new);

    draft.validateForSubmission();
    draft.markSubmitted(clock.instant());

    SubmissionResult result = submissionRepository
        .createForDraft(draft, idempotencyKey);

    return result;
}
~~~

This is a conceptual example. In production, enforce a unique constraint on the idempotency key and handle concurrent conflicts inside the transaction. Never rely solely on a pre-check query, since two requests can both see "not found" and both attempt insertion.

If confirmation must invoke external systems such as a payment gateway or notifications, never hold a database transaction open while waiting on the network. Persist request state and an outbox event inside the same transaction, then let a worker handle external calls with retry/idempotency. Transition the flow to completion only once business outcomes satisfy acceptance conditions.

## 11. Security when resuming drafts

A draft ID is neither a secret nor proof of ownership. A user can edit an ID in a URL or craft manual requests. Every read, save, resume, cancel, and submit operation must check permissions in the service.

Key rules:

- Derive `ownerId` from server-authenticated identity.
- Query drafts by both ID and owner ID, or enforce equivalent authorization.
- Never trust client-supplied owner IDs, statuses, prices, or current step names.
- Enforce CSRF protection on state-changing requests per application security config.
- Never place personal data or secrets into query strings, execution keys, or logs.
- Re-verify permissions when a user resumes a flow after a long interval.
- Never let a flow key substitute for draft access authorization.

For resume links sent by email, use unpredictable random tokens that are time-limited, revocable, and scoped strictly to limited actions. Even after consuming a token, still require login or step-up verification commensurate with business sensitivity.

## 12. Testing durable persistence and business-level resume

Tests must cover both the flow execution and the draft store.

| Test case | Setup | Expected result |
| --- | --- | --- |
| Normal save and resume | Save draft, reopen in same session | Form loads with saved data |
| Resume after session expiration | Keep draft in DB, expire old execution | New flow created from draft after permission check |
| Another user opens draft ID | Log in with another account | Cannot read or modify the draft |
| Expired draft | `expiresAt` has passed | Resume and submit rejected |
| Two tabs save concurrently | Both read same version, then update sequentially | Stale write receives conflict, no silent overwrite |
| Duplicate submit | Send same idempotency key multiple times | Only one business outcome created |
| Flow definition changes version | Draft carries older workflow version | Migrated or handled compatibly per policy |
| External system failure | Gateway fails after recording request | Safe retry possible without creating duplicate transactions |

Include dedicated test groups:

- **Service unit tests:** verify ownership, status, version, expiration, and idempotency.
- **Flow tests:** verify states, events, transitions, and calls to save/resume services.
- **Repository integration tests:** verify `@Version`, unique constraints, and transactions really work against a test database.
- **MVC/security tests:** verify login, CSRF, and authorization when opening resume links.
- **Recovery tests:** simulate missing execution, then launch a new flow from the draft.

Do not merely check that a page rendered. Verify data belongs to the right owner, matches the right version, has valid business status, and avoids duplicate execution.

## 13. Design process for save and resume mechanisms

When adding draft-saving capabilities to a flow, follow this order:

1. **Identify recoverable data.** Separate durable business data from ephemeral UI orchestration state.
2. **Define the draft lifecycle.** Pick statuses, expiration, resume rights, and submission preconditions.
3. **Design schema and versioning.** Store owner, version, update timestamps, and workflow/schema version if needed.
4. **Build short-transaction services.** Persist checkpoints in separate transactions; never hold transactions open while users think.
5. **Restrict input data.** Use dedicated form models, validate server-side, and map only allowed fields.
6. **Protect access.** Enforce owner and permission checks on every draft operation.
7. **Build resume paths.** If the execution is still valid, restore it; otherwise load the draft and start a new flow from its business status.
8. **Handle concurrency and retries.** Use optimistic locking, idempotency keys, and proper data constraints.
9. **Define expiration policies.** Mark, clean up, and notify per business lifecycle.
10. **Test recovery.** Cover expired sessions, lost executions, other users, two tabs, and duplicate submit requests.

For example, a booking flow keeps `draftId` and `draftForm` in flow scope. Each checkpoint invokes `BookingDraftService` to persist data to the database. When the user returns, the service loads the draft by ID and current user. If the old execution expired, a new flow launches from the draft and picks the matching state from its business status. On confirmation, the service checks version, permissions, expiration, and idempotency before creating the official outcome.

## 14. Self-check

- Do `FlowExecutionRepository` and a draft store share the same job? No. Web Flow's repository saves/restores executions; the draft store persists long-lived business data.
- Why avoid holding a transaction across the entire flow? Because flows can wait on users for a long time, holding connections and locks unnecessarily.
- When should draft data be persisted? At defined business checkpoints or when the user explicitly saves.
- How do you stop two tabs from overwriting each other? Use optimistic locking/versions and explicit conflict handling.
- Can a user resume after the flow execution expires? Yes, if the draft is still valid; authenticate the user, check permissions, and create a new execution from durable data.
- Is knowing the draft ID enough to grant access? No. The service must verify owner and business permissions.
- Why does submit need idempotency? So retried requests never produce multiple business outcomes.
- Should critical confirmation decisions trust states or values in flow scope? No; the service must re-verify durable data and current preconditions.
- How should expired drafts be handled? Reject resumption per policy, notify clearly, and offer an appropriate next step.

Designing durable drafts separates the business lifecycle from the flow execution lifecycle. By combining short transactions, authorization checks, optimistic locking, idempotency, and launching new flows from drafts, Spring Web Flow can safely resume user journeys even when the old session or execution is gone.
