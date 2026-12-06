# Completing Tests for Multi-Tab Usage and Duplicate Confirmations

## 1. Practice Objective

A flow that works in a single tab does not automatically preserve data isolation when the user opens additional tabs. A confirmation button disabled after one click also does not prove the system avoids creating duplicate submissions when requests are replayed, when users submit from stale pages, or when responses drop after server commit.

In **SPRING_WEB_FLOW**, this exercise combines scopes, execution keys, snapshots, form binding, validation, transitions, MVC integration, and persistence rules to test a multi-step application-submission journey.

Upon completion, you must prove two independent properties:

1. Data and navigation across journeys never bleed between tabs or users.
2. The same submission operation never creates duplicate business outcomes when re-confirmed.

API examples target Spring Web Flow 3.0.0 as a baseline. Browser examples use Playwright Test with TypeScript; illustrative SQL targets PostgreSQL 17. Service names, tables, and test IDs are exercise-defined rather than built-in Web Flow components. This guide supplies specifications and code to apply inside a test project; no live application test suite was run while authoring this guide.

## 2. Distinguishing Multi-Tab Scenarios

| Scenario | Session | Execution | Business Draft | Primary Risk |
|---|---|---|---|---|
| Two tabs start two new flows | Shared | Distinct | Distinct | Form or navigation uses the wrong shared scope |
| Two tabs open the same execution URL | Shared | Same conversation, possibly different snapshots | Same | Events from stale page, stale data, or ended execution |
| Two flows open the same draft | Shared or distinct | Distinct | Same | Revision overwrite or submitting the same draft twice |
| Two users | Distinct | Distinct | Scoped by access permissions | Viewing or modifying someone else's data |
| One tab replays a request | Shared | Stale or expired | Same | Duplicate business operation |

Never create two separate browser contexts and treat them as two tabs sharing a session. In Playwright, multiple `Page` instances inside one `BrowserContext` simulate tabs sharing a browser session; separate contexts isolate user sessions. See [Playwright: Pages](https://playwright.dev/docs/pages) and [BrowserContext](https://playwright.dev/docs/api/class-browsercontext).

Nor should you treat matching draft IDs as proof that two tabs share an execution. An application may allow two separate executions to open the same saved draft; in that case, enforce permissions, revisions, and update rules at the business layer.

## 3. Problem Statement and Acceptance Contract

### 3.1. Application Submission Journey

```mermaid
flowchart LR
    A[enterDetails] -->|next: valid, save draft| B[review]
    B -->|edit| A
    B -->|confirm| C[submit]
    C -->|success or prior receipt returned| D[done]
    C -->|stale revision| E[staleDraft]
    C -->|operation reused with different data| F[operationConflict]
```

The journey's model includes:

| Property | Role |
|---|---|
| `draftId` | Draft application identifier |
| `title`, `contactEmail` | User-entered data |
| `revision` | Data version reviewed by the user |
| `operationId` | Stable identifier of the prepared confirmation command |
| `submissionId` | Outcome ID after successful submission |

`operationId` is generated or issued server-side per command lifecycle and stays stable when retrying that exact command. If the user edits content and advances the revision, the application must issue an updated confirmation command; never reuse the same key for a different payload while treating it as an equivalent retry.

### 3.2. Mandatory Invariants

- Two new flows in the same session maintain isolated drafts; editing Tab A never alters Tab B's model.
- Failed validation never calls the submission confirmation service.
- Each draft in this example produces at most one final submission outcome.
- Same owner, `operationId`, and equivalent content return the already-created outcome if the service receives a retry.
- Same `operationId` with different content is rejected per contract rather than silently overwritten.
- A stale revision can never submit content different from what the user just reviewed.
- Requests carrying an ended execution key are handled explicitly; never silently open a new application as though it were re-confirmed.
- Lost responses after commit never cause retries to create another submission or another notification intent.

These rules form the exercise's contract. If your product lets a draft be submitted multiple times as separate filings, define "submission attempt" explicitly and adjust constraints and tests accordingly.

## 4. Three Defensive Layers with Distinct Responsibilities

| Layer | Examples | What It Protects | What It Does Not Guarantee |
|---|---|---|---|
| UI | Disable button, show spinner | Reduces accidental double-clicks | Replayed requests, other tabs, lost responses |
| Web Flow/repository | Keys, snapshots, execution locks, flow completion | Orchestration and execution lifecycle | Concurrent commands from another execution or another node |
| Service/database | Revisions, business keys, transactions, uniqueness | Write invariants under concurrency | Automatically rendering the right recovery UI to the user |

`DefaultFlowExecutionRepository` invalidates executions and snapshots upon completion. That is a vital lifecycle protection; see [DefaultFlowExecutionRepository Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/repository/impl/DefaultFlowExecutionRepository.html).

However, an operation may commit before the response finishes or before end-state persistence completes. Two separate executions can also call the service concurrently. Therefore, tests must never stop at "the flow ended, so duplicates are impossible".

Similarly, `JdkConcurrentConversationLock` uses `ReentrantLock`; an in-JVM lock does not automatically coordinate two execution copies across two JVMs. See [JdkConcurrentConversationLock Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/conversation/impl/JdkConcurrentConversationLock.html).

## 5. Scoping the Flow and Model Properly

### 5.1. Do Not Use Session as a Shared Holder for the Active Form

A common mistake:

```text
session.currentDraft = draft of whichever tab opened most recently
```

When Tab A submits, the action reads `session.currentDraft` and can accidentally submit Tab B's draft. The right structure here is for each execution to hold its model in flow scope while the service validates the durable draft against the current user identity.

Use conversation scope only when sharing data between a root flow and its subflows within the same journey. It is not a shared variable across every tab in the session. Scope lifecycles are described in [Spring Web Flow: Variable Scopes](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/).

### 5.2. Illustrative Flow Excerpt

The excerpt below assumes a flow already wired with a compatible view factory, services, and model classes. `draftService.openDraft()` resolves identity from the authentication context and creates an isolated draft for the new execution. `saveForReview()` persists valid input and prepares the revision/`operationId` for confirmation.

```xml
<on-start>
    <evaluate expression="draftService.openDraft()"
              result="flowScope.draft"/>
</on-start>

<view-state id="enterDetails" model="draft">
    <binder>
        <binding property="title"/>
        <binding property="contactEmail"/>
    </binder>
    <transition on="next" to="review">
        <evaluate expression="draftService.saveForReview(draft)"
                  result="flowScope.draft"/>
    </transition>
</view-state>

<view-state id="review">
    <transition on="edit" to="enterDetails"/>
    <transition on="confirm" to="submit"/>
</view-state>

<action-state id="submit">
    <evaluate expression="submissionService.confirm(
                draft.draftId, draft.revision, draft.operationId)"
              result="flowScope.receipt"/>
    <transition on="success" to="done"/>
    <transition on-exception="example.StaleDraftException" to="staleDraft"/>
    <transition on-exception="example.OperationConflictException"
                to="operationConflict"/>
</action-state>

<view-state id="staleDraft"/>
<view-state id="operationConflict"/>

<end-state id="done">
    <output name="submissionId" value="receipt.submissionId"/>
</end-state>
```

Exception names are application-defined test types. Recovery branches need appropriate UI copy and follow-up actions; the excerpt omits full views and technical-error paths.

Form binding allows only user-editable fields. Never permit binding `ownerId`, submission status, or confirmation metadata from requests. The service must still verify ownership, revision, and the prepared command server-side even when those values reside in flow scope.

Configure model/validator validation so `next` advances only when title and email are valid. Declaring a model in XML alone does not automatically generate all business validation rules.

### 5.3. Forms Must Submit to Their Own Execution

In MVC views, forms must use the continuation URL provided by the integration—typically `flowExecutionUrl`—and emit events per convention. Never point every form at a shared flow-start URL and rely on `currentDraft` in session to guess which tab submitted.

In Faces, preserve the runtime's postback, `ViewState`, and client ID mechanisms. Never replace a Faces request with a hand-rolled `_eventId` form and assume you tested the full Faces lifecycle.

## 6. Confirmation Contract at the Data Layer

### 6.1. Two Kinds of Uniqueness

Illustrative PostgreSQL schema for submission records:

```sql
CREATE TABLE application_submission (
    submission_id uuid PRIMARY KEY,
    owner_id uuid NOT NULL,
    draft_id uuid NOT NULL,
    operation_id uuid NOT NULL,
    source_revision bigint NOT NULL,
    payload_hash varchar(64) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_submission_operation UNIQUE (owner_id, operation_id),
    CONSTRAINT uq_submission_draft UNIQUE (owner_id, draft_id)
);
```

This is a minimal schema snippet to illustrate constraints; it omits the draft table, foreign keys, audit columns, and full domain states.

The two constraints solve two distinct problems:

- `owner_id + operation_id` detects replays of the exact same command within a user's scope.
- `owner_id + draft_id` enforces that a draft can be finally submitted at most once, even across different commands.

Unique constraints are enforced by the database; see [PostgreSQL 17: Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html). Never replace them with an unprotected "SELECT if missing then INSERT" pattern.

### 6.2. Reference Transaction Flow

The pseudocode below describes the contract, not a complete JDBC/JPA implementation:

```text
confirm(authenticatedUser, draftId, expectedRevision, operationId):
    begin transaction
    resolve owner from authenticatedUser
    lock owner's draft with appropriate locking
    if missing or unauthorized: reject

    look up existing submission by operationId within owner scope
    if found:
        compare draft, source revision, and payload fingerprint
        if equivalent: return existing receipt
        if different: reject with operation conflict

    if draft already submitted:
        handle per existing-result / conflict policy
        do not create a new result

    if draft.revision differs from expectedRevision: reject stale draft
    verify operationId matches the command prepared for this revision
    run validation and current permission checks
    insert submission and mark draft submitted
    write notification/outbox intent if applicable
    commit
    return receipt
```

In PostgreSQL, row locking via `SELECT ... FOR UPDATE` can form part of the design; test real transactions and isolation levels. See [PostgreSQL 17: Explicit Locking](https://www.postgresql.org/docs/17/explicit-locking.html).

The fingerprint must be computed server-side from normalized data and key command fields. Never accept a client-sent hash as proof of identical content. When comparing retries, use the prepared command's/stored result's fingerprint; never re-hash a mutated draft and mistake it for the same command.

Uniqueness errors can also surface under concurrency; the service must map those cases properly to look up an equivalent outcome or return a conflict. Never catch all database errors and report success. On stacks where a transaction is marked rollback-only after failure, subsequent reads must run outside the failed transaction boundary.

### 6.3. Notifications and External Systems

A deduplicated submission does not guarantee deduplicated emails or messages. If using an outbox, assert the number of business intents recorded per submission. An outbox record can still be delivered more than once; consumers or external providers need appropriate idempotent handling.

Distinguish "one notification intent" from "exactly one network call". Never claim end-to-end exactly-once external delivery merely because the submission table has a unique constraint.

## 7. Building the Test Matrix

| Code | Scenario | Primary Assertion |
|---|---|---|
| MT-01 | Two tabs launch two executions | Drafts and inputs remain isolated |
| MT-02 | Two tabs share one execution and draft | No cross-draft corruption; stale tab handled properly |
| MT-03 | Two executions on same draft, different revisions | Stale revision rejected without overwriting |
| DS-01 | Double-click same button | Inspect actual requests and verify zero duplicate outcomes |
| DS-02 | Stale tab confirms after other tab completed | Does not silently start a new draft or double-write |
| DS-03 | Two concurrent confirm calls at service | Single submission, response matches contract |
| DS-04 | Commit succeeds, response lost | Retry retrieves existing receipt or safe lookup path |
| DS-05 | Same `operationId`, different content | Rejected as conflict without altering prior result |
| DS-06 | Different operation on already-submitted draft | Second submission not created |
| SEC-01 | Different user supplies someone else's draft/key | Cannot read or submit across users |
| VAL-01 | Invalid input data | Confirm service not called; zero submissions |
| HIST-01 | Back/old snapshot after editing | Never bypasses revision or validation checks |
| LIMIT-01 | Opening beyond execution limit | Evicted execution handled cleanly without switching drafts |

Execution/snapshot limits can cause older tabs to lose continuation capability. Tests must distinguish policy eviction from leaked/mixed data. Never open more tabs than the configured limit and immediately blame broken scoping.

## 8. Browser Testing Two Independent Flows

### 8.1. UI Test Fixture Contract

The test application must expose:

- `/spring/application` starts a new execution when no key is passed.
- Form with labels `Title`, `Contact Email`, and buttons `Review` and `Edit`.
- Heading `Review Application` on the review step.
- Marker `data-testid="draft-reference"` for the active draft ID.
- Markers `review-title` and `review-email` for reviewed values.

Test IDs are solely locator attributes; production screens do not need to expose execution keys or internal IDs. If the application requires login, the login fixture must complete before the actions below.

### 8.2. Playwright Example

```ts
import { test, expect, type Page } from '@playwright/test';

async function fillAndReview(page: Page, title: string, email: string) {
  await page.getByLabel('Title', { exact: true }).fill(title);
  await page.getByLabel('Contact Email', { exact: true }).fill(email);
  await page.getByRole('button', { name: 'Review', exact: true }).click();
  await expect(page.getByRole('heading', {
    name: 'Review Application', exact: true,
  })).toBeVisible();
}

test('two tabs keep separate drafts in one browser context',
  async ({ context }) => {
    const tabA = await context.newPage();
    const tabB = await context.newPage();

    // Open A first so the session is established before opening B.
    await tabA.goto('/spring/application');
    const draftA = (await tabA.getByTestId('draft-reference').innerText()).trim();
    expect(draftA).not.toBe('');

    await tabB.goto('/spring/application');
    const draftB = (await tabB.getByTestId('draft-reference').innerText()).trim();
    expect(draftB).not.toBe('');
    expect(draftB).not.toBe(draftA);

    await fillAndReview(tabA, 'Application A', 'a@example.test');
    await fillAndReview(tabB, 'Application B', 'b@example.test');

    await expect(tabA.getByTestId('review-title')).toHaveText('Application A');
    await expect(tabA.getByTestId('review-email')).toHaveText('a@example.test');
    await expect(tabB.getByTestId('review-title')).toHaveText('Application B');
    await expect(tabB.getByTestId('review-email')).toHaveText('b@example.test');

    await tabA.getByRole('button', { name: 'Edit', exact: true }).click();
    await fillAndReview(tabA, 'Application A Edited', 'a@example.test');

    await expect(tabB.getByTestId('review-title')).toHaveText('Application B');
    await expect(tabB.getByTestId('draft-reference')).toHaveText(draftB);
  });
```

`baseURL`, authentication, per-run test data, and cleanup are part of test suite configuration. This test avoids two separate contexts because the goal is proving two executions in the same session do not mix.

Opening A before B also avoids a subtle artifact: two concurrent first requests before a session cookie is established could create two separate sessions, accidentally invalidating the "same session" precondition.

DOM assertions should be backed by model or durable-data assertions when verifying draft persistence. One tab still displaying old HTML does not by itself prove server-side data was not overwritten.

## 9. Stale Tab Confirming After Execution Ended

### 9.1. Different Setup from Launching a New Flow

To simulate a shared execution in the sample MVC setup:

1. Open Tab A, enter data, and reach review.
2. Copy the continuation URL active in the browser.
3. Open Tab B at that URL inside the same browser context.
4. Verify both tabs show the same draft and prepared content.
5. Let A confirm successfully.
6. Have B submit from its stale page and assert the specified outcome.

A GET to the same URL may create a new snapshot or re-render per repository behavior. Both tabs do not have to keep the exact same key string forever; verify they share the conversation/draft through proper observations.

### 9.2. Specification for the Test Application

```text
Given:
  A and B both hold the review page of the same journey submitting draft D.
When:
  A confirms and receives receipt R.
Then:
  D has one submission, with receipt R.
When:
  B submits the confirm event from its previously opened page.
Then:
  B receives "This journey has already ended" per the configured handler.
  Does not auto-create a new draft to pretend resubmission succeeded.
  Database still has exactly one submission for D.
  No additional notification intent is recorded.
```

This is a UI policy chosen for the exercise, not Web Flow's default message. If your product offers an authorized receipt lookup path, you can display R to Tab B; in that case, tests must verify the exact receipt and ownership.

Never swallow every exception from B and pass the test. A hung-page timeout, an unexpected HTTP 500, and an execution-ended notice are distinct outcomes.

### 9.3. Inspecting Data via a Test Adapter

The test suite should have a database/audit read adapter, restricted to test environments, supporting operations like:

```text
countSubmissions(owner, draftId)
findSubmission(owner, draftId)
countNotificationIntents(submissionId)
countRootStarts(testRunId)
```

These functions are a project-implemented test-support contract, not built-in framework endpoints. Never expose a public production API just to count submissions from tests.

Asserting `countRootStarts` catches bugs where a fallback silently starts a fresh execution after an old key expires, even when the database does not yet show a second submission.

## 10. Testing True Concurrency at the Service Layer

### 10.1. Why Double-Clicking Is Insufficient

`dblclick()` may deliver only a single request to the server if the button disables or a client library debounces clicks. Two closely spaced clicks can also be serialized by the flow lock before ever reaching the service.

Therefore, alongside browser behavior tests, write a service integration test where two transactions collide directly at the contested lock point.

### 10.2. Pseudocode for a Barrier-Based Test Suite

```text
Given:
  Database contains draft D owned by user U, revision V.
  Operation O is prepared for D and V.
  No submission exists yet for D or O.

Arrange:
  Spawn two workers, each with an independent transaction.
  Both invoke confirm(U, D, V, O).
  Test hook pauses both right before acquiring the draft lock.
  Wait for both workers with a bounded timeout.

Act:
  Release the barrier so both proceed.
  Await both completing or returning contract errors.

Assert:
  Exactly one submission exists for D.
  Exactly one outcome exists for O.
  Both equivalent calls receive the same submissionId per service contract.
  Only one notification intent exists for that submission.
  Draft is in submitted status with expected revision.
```

Place the barrier before lock acquisition—never place a barrier requiring both workers to cross after the first worker already holds an exclusive lock, which deadlocks the test itself.

Use a database engine and isolation level representative of production. Never wrap the test in an outer transaction holding uncommitted setup data and expect other connections' workers to see it. Keep data setup, worker transactions, and cleanup strictly separate.

If your service contract returns a conflict on the second concurrent call instead of the existing receipt, update assertions accordingly. In this exercise, retrying the equivalent command returns the same receipt, while payload or revision conflicts are rejected.

### 10.3. Mandatory Variants

- Same D, V, O, and same fingerprint: returns the same outcome.
- Same O with different draft or fingerprint: rejects conflict without altering prior result.
- New operation when D is already submitted: never creates a second submission.
- Stale V compared to current draft: rejects as stale without overwriting.
- Different user passing D/O: never leaks receipts or submits across accounts.

Do not use the `confirm()` method invocation count as the primary deduplication assertion. Under retries, the method may legitimately be invoked multiple times; what must hold is a single business outcome and permitted side effects.

## 11. Testing Lost Responses After Commit

Failure before database write and failure after commit are two distinct scenarios:

```text
Case A:
  service fails before commit → no submission exists → retry executes a new attempt.

Case B:
  commit succeeds → response lost → client does not know outcome
  → retry or status lookup must locate the existing submission.
```

Test Case B requires a post-commit fault injection point or response-drop hook once transaction completion is confirmed. Dropping a request before the server receives it does not represent "committed but response lost".

After the fault, verify the database contains receipt R, then retry the same `operationId` via the service or application recovery path. If the old execution already ended, an old HTTP request may be rejected by the repository before the service runs; therefore, test both stale-key handling and the service idempotency contract.

Never generate a fresh `operationId` on each retry. If the client no longer holds a valid key, the application needs an authenticated lookup by draft/command rather than telling the user to submit a brand-new application to guess whether the prior one succeeded.

## 12. Back, Form Edits, and Stale Snapshots

An important scenario:

```text
A reviews draft D at revision 7.
B edits the same draft D and saves revision 8.
A confirms from the revision 7 page.
```

Under this exercise's contract, A must receive a notice that data changed along with a path to reload current content. Never silently submit revision 8 when the user only reviewed revision 7, and never overwrite revision 8 with revision 7.

Similarly, browser Back can return the user to an older flow snapshot. Snapshots restore orchestration state at a past moment; they do not roll back database records or external side effects committed afterward.

Test representative snapshots rather than only the latest URL. When history is bounded and a snapshot has been evicted, the outcome must follow your expiration/recovery policy rather than switching to another draft in the session.

## 13. Validation and Boundaries That Must Not Be Conflated

### 13.1. Validation Before Confirmation

Add tests submitting blank titles or invalid emails:

- The user stays on the input step with meaningful error messages.
- Does not advance into a valid review step.
- The confirm service is never invoked.
- Zero submissions or notification intents are created.

Service-layer validation is still required for stale requests, changed data, or non-UI calls. Form validation improves UX; it does not replace commit-time invariants.

### 13.2. CSRF and Operation ID

CSRF tokens and operation IDs serve different purposes. CSRF guards request origin tied to authentication; `operationId` identifies a business command and retries. Never treat one mechanism as proof that the other was enforced.

When testing replays, keep auth and CSRF valid if your goal is verifying business deduplication. A request blocked by a filter before reaching the service does not prove the service withstands duplicate requests.

### 13.3. Multiple Executions and Repository Limits

Keep active flow counts below repository limits when testing isolation. Write a separate test intentionally exceeding limits to verify how evicted tabs respond. Never combine both goals into one test where failure causes are ambiguous.

In multi-node clusters, add tests where two nodes confirm concurrently if your architecture routes requests across nodes. A single-JVM test does not prove distributed locking or session replication works.

## 14. Making the Test Suite Reliable and Readable

### 14.1. Wait on Observable Outcomes

Use assertions waiting for headings, receipts, messages, or committed database rows instead of fixed sleeps. When testing Ajax, wait for the corresponding button's request and assert DOM changes after the response. For background outbox processing, poll with a bounded timeout and verify the target outcome type.

`Promise.all()` merely dispatches operations closely in time from the test client; it does not create a deterministic race point on the server. When testing race conditions, use barriers or deliberate test hooks.

### 14.2. Isolation and Cleanup

Give each test its own run ID, draft, operation, and fixtures. Two tabs within one test intentionally share a browser context; two independent tests must never share sessions or static error flags.

Scope cleanup to each test's data and wait for background workers to finish. Never truncate shared tables or wipe shared session stores just to make subsequent tests pass. On failure, capture traces and evidence before cleaning up fixtures.

### 14.3. Evidence Needed When Tests Fail

| Evidence | Helps Distinguish |
|---|---|
| Per-tab URL/action and events | Mixed executions vs. unintended new flow start |
| Flow/state and correlation ID | Wrong transition branch vs. render error |
| Protected draft ID, revision, `operationId` | Wrong draft, stale revision, vs. command retry |
| Receipt and durable row count | True duplicate write vs. duplicate UI display |
| Outbox intent count and consumer results | Duplicate business write vs. duplicate message delivery |
| Error/response type on stale tab | Policy-driven execution eviction vs. unexpected failure |

Never use raw execution keys, cookies, or sensitive form inputs as metric labels. In shared logs and artifacts, keep diagnostic fields appropriately masked.

## 15. Sequence for Completing the Practice Exercise

1. Finalize the contract on how many times a draft can be submitted, when `operationId` rotates, and which revision is confirmed.
2. Verify scopes and form actions so each execution mutates only its own model.
3. Add validation and stale/conflict branches with clear messages.
4. Implement constraints, transactions, and receipt retrieval at the service/database layer.
5. Write a test with two tabs running separate executions in the same session.
6. Write a test with a stale tab resubmitting after execution completion.
7. Write a service concurrency test with two transactions and an explicit synchronization point.
8. Inject a post-commit failure to verify retries or result lookup.
9. Add stale snapshot, cross-user, and execution-limit tests.
10. Run HTTP/browser tests matching your real technology stack; explicitly note any Faces, Ajax, or multi-node gaps not yet covered.

Final acceptance criteria:

- Coverage includes distinct executions, shared execution, and shared draft scenarios.
- Two tabs in one session are never mistaken for two independent sessions.
- Outcomes are verified against committed database rows rather than click counts or HTTP 200 alone.
- Equivalent retries receive the receipt per contract; conflicting commands are rejected.
- One draft never produces two submissions or unintended duplicate business intents.
- Requests from stale pages never silently start fresh work.
- Revisions, permissions, and validation remain enforced at the write boundary.
- Race tests use explicit synchronization, bounded timeouts, and independent transactions.
- Lost-response cases are clearly separated from pre-commit failures.
- Test reporting accurately states what was proven across UI, flow, service, database, and infrastructure.

A multi-step journey is thoroughly tested when users can open multiple tabs, revisit stale pages, and retry after failures while the system still binds the right data to the right work. Spring Web Flow provides orchestration structure; contracts and tests at the write boundary guarantee confirmations never turn into duplicated business operations.
