# Preview Mode, Confirmation, and Auditing for High-Impact Tasks

A command can delete data, revoke permissions, deploy releases, close accounts, or alter system-wide configuration. For such operations, merely checking syntax and calling a service as soon as the user hits Enter is not enough. Users need to see the scope of impact beforehand, have a clear opportunity to confirm, and the system must record evidence of the decision along with the execution outcome.

Spring Shell provides interactive components such as ConfirmationInput and ComponentFlow to build confirmation steps inside a shell session. However, preview mode, approval rules, operational safety, and the audit trail remain the application's responsibility. This lesson shows how to combine those parts into a controllable, testable, and traceable workflow.

## Learning objectives

After this lesson, you will be able to:

- Design commands with a preview mode that mutates no data.
- Distinguish preview, dry-run, confirmation, and execution.
- Use ConfirmationInput or ComponentFlow to prompt for confirmation in an interactive session.
- Choose explicit confirmation mechanisms for commands run via scripts or automation.
- Design preview information so users understand the exact targets and impact.
- Re-verify state, permissions, and data immediately before execution.
- Record audit events for preview, rejection, cancellation, start, success, and failure.
- Distinguish an audit trail from regular technical logs.
- Protect operations against duplicate runs, data changing between preview and execution, and inconsistent logging.
- Test confirmation, cancellation, dry-run, non-interactive, and execution failure paths.

## 1. Why do high-impact tasks require a dedicated workflow?

A command such as listing customers normally only reads data. If a user enters the wrong filter, the consequence is mainly receiving unexpected results. By contrast, a command that deletes thousands of records or deploys to production can cause irreversible effects.

Examples:

~~~text
storage purge --bucket customer-archive --older-than-days 365
account disable --account-id A-1042
deployment apply --environment production --version 2026.11.26
access revoke --role billing-admin --user user-42
~~~

Before running these commands, the user needs to know:

- Which targets will be affected.
- The scope and count of affected records or resources.
- The target environment or tenant.
- Whether the action is reversible.
- What conditions could cause results to differ from expectations.
- What the system will do if part of the operation fails.

A safe workflow typically has four stages:

1. **Preview:** compute and present the expected impact.
2. **Confirmation:** ask the user to confirm that specific action and scope.
3. **Execution:** re-check conditions and perform the change.
4. **Audit:** record who requested, who confirmed, what happened, and the final outcome.

~~~mermaid
flowchart TD
    A[Receive command and validate input] --> B[Verify identity and permissions]
    B --> C[Generate read-only preview]
    C --> D[Display targets and impact]
    D --> E{Preview only?}
    E -->|Yes| F[Record preview]
    F --> G[Exit without modifying data]
    E -->|No| H{Valid confirmation?}
    H -->|No| I[Record cancellation or rejection]
    I --> J[Exit without executing]
    H -->|Yes| K[Re-verify state and permissions]
    K --> L[Execute inside transaction or safe guard]
    L --> M[Write audit outcome]
    M --> N[Return result to user]
~~~

These stages can span multiple layers. Spring Shell handles input and drives the command experience; the service/domain layer verifies and executes the action; the audit service records events.

## 2. Distinguishing preview, dry-run, confirmation, and execution

These terms are often used near one another yet carry distinct meanings:

| Concept | Purpose | Modifies business data? |
|---|---|---|
| Preview | Shows what is expected to happen | No |
| Dry-run | Runs the calculation/validation workflow without committing changes | No, when designed properly |
| Confirmation | Records the user's agreement to the presented action and scope | No |
| Execution | Performs the real action | Potentially yes |
| Audit | Persists a trace of the request, decision, and outcome | Writes audit data, does not modify target business data |

Spring Shell does not automatically provide a universal dry-run flag for all commands. The application declares an option such as --dry-run itself and ensures that branch invokes no write operations. Similarly, displaying a confirmation prompt does not automatically ensure the service executes only what was previewed.

A true dry-run does not merely skip the final write statement. It must avoid side effects across the entire flow, such as:

- Never deleting, updating, or creating business records.
- Never sending real emails or notifications.
- Never dispatching commands to a deployment system.
- Never irreversibly consuming resources or quotas.
- Never creating reservations or resource locks without clear release rules.

You may still record an audit event noting that a preview was requested. That event must remain distinct from a successful execution event so reports do not mistake a dry-run for a real change.

## 3. Designing a read-only preview

The preview must be generated from the exact same filtering rules and business conditions as the real operation. If the preview counts records using one filter while execution uses another, users may confirm one impact while the system applies another.

A useful preview should show:

| Information | Example |
|---|---|
| Action | Delete old archive objects |
| Target | Bucket customer-archive |
| Environment | production |
| Scope | 2,480 objects |
| Estimated size | 18.6 GB |
| Filter condition | Objects older than 365 days |
| Impact | Unrecoverable after the retention window ends |
| Snapshot/version | storage revision 8f3a... |
| Calculation timestamp | 2026-11-26T14:20:00Z |

Snapshot or version metadata helps detect data changes between preview and execution. If the data source does not support versions, the service must recalculate conditions and compare impact before committing.

Example model:

~~~java
public record PurgePreview(
        String bucket,
        int affectedObjects,
        long estimatedBytes,
        String filterDescription,
        String snapshotVersion,
        Instant calculatedAt,
        boolean irreversible) {
}
~~~

Service creating only the preview:

~~~java
public PurgePreview previewPurge(String bucket, int olderThanDays) {
    Instant cutoff = clock.instant().minus(olderThanDays, ChronoUnit.DAYS);
    PurgeSelection selection = repository.findPurgeCandidates(bucket, cutoff);

    return new PurgePreview(
            bucket,
            selection.count(),
            selection.totalBytes(),
            "created before " + cutoff,
            selection.snapshotVersion(),
            clock.instant(),
            true);
}
~~~

This example is illustrative. The repository must execute a read-only query; never delete, mark, transition state, or reserve resources inside the preview method.

### 3.1. A preview is not a data lock

A preview reflects state at a point in time. After it is shown, new records may be created, permissions may be revoked, or filter criteria may shift. Never treat a preview as a reservation or a guarantee that execution will affect the exact count shown.

A safe approach is binding the preview to a snapshot version, revision, or time-limited token. When the user confirms, the service:

1. Re-reads current state.
2. Verifies the actor still holds permission.
3. Verifies the version/snapshot still matches.
4. Recomputes the affected scope if needed.
5. Rejects and requires a fresh preview if the scope has changed materially.

For high-consequence operations, never silently expand the scope after the user has confirmed. If the preview showed 100 resources but execution now finds 140 resources, stop and require fresh confirmation.

## 4. Presenting the preview so users confirm accurately

Do not show only a generic question like “Are you sure?”. The prompt must tie back to the details the user just reviewed:

~~~text
STORAGE PURGE PLAN

Environment:      production
Bucket:           customer-archive
Condition:        older than 365 days
Object count:     2,480
Size:             18.6 GB
Recoverability:   None after deletion

This action will permanently delete the objects in the scope above.
Continue? [y/N]
~~~

Key facts should sit close to the confirmation question so users do not have to remember a preview printed much earlier. For multi-step workflows, summarize the target and impact right before the final step.

For very high-risk operations, a yes/no answer may not be enough. You can require the user to retype the environment name or a specific confirmation phrase, for example:

~~~text
To continue, type exactly: DELETE customer-archive
~~~

Typed confirmation helps reduce accidental actions, yet it is still not authorization. A user who types the exact phrase must still possess permission to perform the action.

## 5. Prompting for confirmation in Spring Shell 3.4

Spring Shell 3.4 provides ConfirmationInput, a component that prompts for a yes/no response. The component takes a terminal, question text, and default value. Documentation recommends defaulting to false so the user must actively choose Yes rather than accidentally accepting by pressing Enter.

The example below uses the legacy annotation model to illustrate the interactive component:

~~~java
import org.springframework.shell.component.ConfirmationInput;
import org.springframework.shell.component.ConfirmationInput.ConfirmationInputContext;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;

@ShellComponent
public class StorageCommands extends AbstractShellComponent {

    public boolean confirmPurge(PurgePreview preview) {
        String question = "Delete " + preview.affectedObjects()
                + " objects from " + preview.bucket() + "?";

        ConfirmationInput component =
                new ConfirmationInput(getTerminal(), question, false);
        component.setResourceLoader(getResourceLoader());
        component.setTemplateExecutor(getTemplateExecutor());

        ConfirmationInputContext context =
                component.run(ConfirmationInputContext.empty());

        return Boolean.TRUE.equals(context.getResultValue());
    }
}
~~~

The false argument in the constructor sets the default choice. If the user merely presses Enter, the component does not confirm the action. The outcome is read via getResultValue().

Official docs: [Confirmation component — Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/components/ui/confirmation.html) and [ConfirmationInput API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ConfirmationInput.html).

### 5.1. Prompt only after displaying the preview

The order should be:

1. Generate the preview.
2. Print all impact information.
3. Ask the confirmation question referencing the target and scope.
4. If the user declines, exit without calling the data-mutating service.
5. If the user confirms, call the execution service with the previewed snapshot/version.

Never ask for confirmation before calculating the scope. If the user confirms before knowing how many records will be deleted, that consent is not bound to a concrete impact.

### 5.2. Combining multiple steps with ComponentFlow

When additional input and confirmation are needed, ComponentFlow can chain multiple components into one flow. For example, a flow might ask the user to select an environment, enter a change reason, and give final confirmation.

~~~java
ComponentFlow flow = componentFlowBuilder.clone()
        .reset()
        .withStringInput("reason")
            .name("Reason for change")
            .and()
        .withConfirmationInput("confirm")
            .name("Confirm deployment to production")
            .defaultValue(false)
            .and()
        .build();

ComponentFlow.ComponentFlowResult result = flow.run();
~~~

Components execute in declaration order. ComponentFlow also supports conditional navigation via a next handler; if the handler returns null or a nonexistent ID, the flow stops. See [Flow components — Spring Shell](https://docs.spring.io/spring-shell/reference/components/flow/index.html) and [ConfirmationInputSpec API](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/api/java/org/springframework/shell/component/flow/ConfirmationInputSpec.html).

Flow organizes interactive input. It does not automatically create transactions, audit records, or permission checks. Those responsibilities still belong to services and the application.

## 6. Handling commands in non-interactive mode

Automation, CI/CD, and scripts usually do not have a human at the terminal to answer prompts. A command waiting on ConfirmationInput in this environment may hang indefinitely or fail due to lacking an interactive terminal.

In non-interactive mode, never automatically treat the absence of an answer as consent. You can design automation commands to require an explicit confirmation flag:

~~~text
storage purge-batch --bucket customer-archive --older-than-days 365 --yes
~~~

Rules:

- If only --dry-run is present, generate the preview and exit.
- If a real change is intended, require --yes or a valid approval token.
- If explicit confirmation is missing, reject before invoking any write operation.
- --yes only skips the interactive prompt; it grants no permissions and bypasses no business checks.
- For operations requiring two-person approval, --yes cannot replace the approval workflow.

Example batch command:

~~~java
@ShellMethod(key = "storage purge-batch")
public String purgeBatch(
        @ShellOption("--bucket") String bucket,
        @ShellOption("--older-than-days") int olderThanDays,
        @ShellOption(value = "--dry-run", defaultValue = "false") boolean dryRun,
        @ShellOption(value = "--yes", defaultValue = "false") boolean yes) {

    PurgePreview preview = purgeService.previewPurge(bucket, olderThanDays);

    if (dryRun) {
        auditService.recordPreview(preview, currentActor.require());
        return previewFormatter.format(preview);
    }

    if (!yes) {
        auditService.recordRejected(
                "storage purge-batch", bucket, "explicit --yes is required");
        throw new IllegalArgumentException(
                "Refusing to purge data without explicit --yes");
    }

    return executePurge(preview, currentActor.require());
}
~~~

This is an entry point for automation, so it opens no prompt. An interactive command can use ConfirmationInput; both entry points should invoke the same execution service to avoid maintaining two diverging sets of business rules.

In Spring Shell 4.x, the runner is selected at the application level on startup. When running non-interactively, design commands to accept all required inputs from arguments and fail when explicit confirmation is missing. Do not rely on reading further input from the terminal.

Component APIs also changed packages across major versions. In 4.x, ConfirmationInput and ComponentFlow reside under packages org.springframework.shell.jline.tui.component and org.springframework.shell.jline.tui.component.flow; the application needs the corresponding JLine module to use them. Match imports against your active minor version instead of copying 3.x's org.springframework.shell.component package.

## 7. The dry-run and yes flags must have independent semantics

Two common flags:

- --dry-run: only calculates and presents impact without committing changes.
- --yes: explicit confirmation for a single non-interactive execution.

Recommended behavior matrix:

| --dry-run | --yes | Behavior |
|---|---|---|
| false | false | Interactive session asks confirmation; batch rejects |
| true | false | Preview only, modifies no data |
| true | true | Still preview only, modifies no data |
| false | true | May execute after permission and condition checks |

Never let --yes override --dry-run. When the user requests a dry-run, the system must not commit even if the yes flag is also passed.

Default both flags to false. Avoid defaulting to yes, and avoid vague flags like --force without documenting precisely which step it bypasses. If --force exists, documentation must state its exact limits and never let it bypass authorization, validation, or state checks.

## 8. Executing the exact confirmed plan

Once the user agrees, do not simply rerun a generic query and act on whatever latest results match. The service must bind execution to the preview the user reviewed.

Example:

~~~java
public PurgeResult executePurge(
        PurgePreview preview,
        UserIdentity actor) {

    authorization.requirePermission(actor, "storage:purge", preview.bucket());

    return transactionTemplate.execute(status -> {
        PurgeSelection current = repository.findPurgeCandidates(
                preview.bucket(), preview.filterDescription());

        if (!current.snapshotVersion().equals(preview.snapshotVersion())) {
            throw new PreviewExpiredException(
                    "Storage state changed; create a new preview");
        }

        return repository.deleteCandidates(current.ids());
    });
}
~~~

This snippet illustrates the principle, not a full repository implementation. In a real application, filters should be represented as typed data rather than a descriptive string; snapshot versions should be generated and checked using the data store's mechanisms.

Key points:

- The service re-checks authorization for the specific actor and resource.
- The service verifies the preview has not expired and data has not changed.
- Writes and concurrency checks must be protected by transactions, locks, or optimistic concurrency control.
- If scope changed, abort and require a fresh preview.
- Never accept a client-submitted preview as proof that the user was granted permission.

## 9. Confirmation does not replace authorization

A user consenting does not mean the user is authorized. An account could pass --yes or pick Yes in a prompt while still lacking permission to delete another tenant's data.

Verification layers must stay distinct:

| Layer | Question |
|---|---|
| Authentication | Who is invoking the command? |
| Authorization | Is the actor permitted to perform this action on this resource? |
| Preview | What is the expected impact? |
| Confirmation | Did the actor agree to the presented action and scope? |
| Execution guard | Are state and permissions still valid at commit time? |
| Audit | Who requested/confirmed, what decision was made, and what was the outcome? |

The service must obtain the actor from a trusted authentication context. Never accept a --user-id string from the command and blindly treat it as an authenticated identity.

If a user can confirm an operation they are not permitted to run, the prompt creates an illusion of control without protecting the resource.

## 10. Recording operations with an audit trail

An audit trail is a structured event history of significant actions. It helps answer:

- Who requested the operation?
- Which resource or scope was affected?
- Who confirmed or declined?
- When did the operation start and finish?
- How many changes did the system perform?
- Was the outcome success, failure, or cancellation?
- Did any error or policy block the operation?

Spring Shell does not automatically generate an audit trail for every command. The application must integrate an audit service or an appropriate event-logging mechanism.

An audit event should contain these fields:

| Field | Purpose |
|---|---|
| eventId | Unique identifier of the event |
| operationId/correlationId | Links events belonging to the same operation |
| occurredAt | Timestamp in UTC |
| actorId | Authenticated identity of the actor |
| action | Action name, e.g., storage.purge |
| target | Target bucket, account, environment, or resource |
| scopeSummary | Previewed impact scope |
| previewVersion | Confirmed snapshot/version |
| confirmation | Interactive yes, explicit flag, approval token, or declined |
| executionMode | Interactive, non-interactive, or automation |
| outcome | Previewed, cancelled, started, succeeded, failed, or rejected |
| reason | Sanitized rejection/failure reason |
| affectedCount | Actual count changed, if applicable |

Example record:

~~~json
{
  "eventId": "evt-8d31",
  "operationId": "op-20261126-0042",
  "occurredAt": "2026-11-26T15:20:31Z",
  "actorId": "operator-17",
  "action": "storage.purge",
  "target": "customer-archive",
  "scopeSummary": {
    "affectedObjects": 2480,
    "estimatedBytes": 19971597926
  },
  "previewVersion": "rev-8f3a",
  "confirmation": "interactive-yes",
  "executionMode": "interactive",
  "outcome": "succeeded",
  "affectedCount": 2480
}
~~~

This is an illustrative schema. Never include passwords, access tokens, session cookies, or secret data in events. Store personal data only when justified by purpose, access controls, and retention limits.

## 11. Recording multiple events across the operation lifecycle

A single event at the end of a command is rarely enough to distinguish an operation that was cancelled, rejected, or started and then failed. For important actions, record lifecycle milestones:

| Event | When to record |
|---|---|
| PREVIEWED | Preview is generated and returned to the user |
| CONFIRMATION_DECLINED | User selects No or cancels the prompt |
| EXECUTION_REJECTED | Missing confirmation or insufficient permissions |
| EXECUTION_STARTED | Passed checks and began applying changes |
| EXECUTION_SUCCEEDED | Operation committed successfully |
| EXECUTION_FAILED | Operation failed, with a safe error code |

Not every application needs all events. Choose a set sufficient to reconstruct the lifecycle and support auditing.

A workflow might record:

~~~text
15:20:01Z PREVIEWED          actor=operator-17 target=customer-archive count=2480
15:20:08Z CONFIRMATION_DECLINED actor=operator-17 target=customer-archive
~~~

In this case there is no EXECUTION_STARTED or EXECUTION_SUCCEEDED because the user cancelled.

If a command is rejected due to missing --yes in batch mode, log EXECUTION_REJECTED with an appropriate reason. Never log success simply because the process exited without an exception.

## 12. Distinguishing audit logs from operational logs

Operational logs serve debugging and system monitoring. An audit trail serves action traceability and accountability. Both log streams may be shipped to the same platform, yet they should not be treated as identical.

| Operational logs | Audit trail |
|---|---|
| Focus on errors, latency, stack traces, metrics | Focus on actor, action, target, decision, and outcome |
| May vary across debug/info/warn levels | Requires a stable schema and explicit retention policy |
| May be sampled or throttled under load | Must not arbitrarily drop critical events |
| Used by operations engineers | Used by operations, security, and authorized auditors |
| Stack traces can be helpful | Reasons must be sanitized and never leak secrets |

Never use a free-form log message like “user did something” as the sole audit record. Store structured events queryable by actor, action, target, timestamp, and operation ID.

Audit storage needs access controls, retention limits, backups, and unauthorized tamper detection matching the risk level. For systems with strict audit requirements, consider append-only stores or integrity verification mechanisms.

## 13. Coupling audits with transactions and error handling

A success audit record must accurately reflect committed state. If a success audit is written before the business transaction commits, an event saying “succeeded” could appear even though the data actually rolled back.

Several options:

**Same transaction:** write the business change and audit event in the same database transaction. If the transaction rolls back, both roll back. This ensures consistency when a single database supports suitable transactions.

**Transactional outbox:** write the business change and an outbox event in the same transaction. A publisher reads the outbox and forwards events to the centralized audit/log store. This helps when the audit store is a separate system.

**Start and outcome events:** log EXECUTION_STARTED before the operation, then log SUCCEEDED or FAILED once the outcome is known. If the process crashes mid-flight, a started event with no outcome signals the need for reconciliation.

For operations with side effects in external systems, a database transaction cannot automatically roll back those external effects. You need idempotency keys, operation state tracking, controlled retries, and reconciliation workflows.

Never swallow errors when auditing is mandatory. If the audit store is unavailable, policy must specify whether the action may proceed or must halt. For high-impact operations, many systems fail closed: refuse to execute the change if required auditing cannot be recorded.

## 14. Preventing duplicate runs and unintended retries

Scripts, schedulers, and CI systems may resend the same command after timeouts or missing responses. If a delete, create, or deploy command is not idempotent, retries can cause duplicate effects.

You can use an operation ID or idempotency key:

~~~text
storage purge-batch \
  --bucket customer-archive \
  --older-than-days 365 \
  --request-id purge-20261126-0042 \
  --yes
~~~

The service stores the operation ID state and rejects or returns the prior outcome if the same request is replayed. The key must be bound to the actor, action, and normalized payload; disallow reusing the same key with different parameters.

For batch operations, clearly define atomicity semantics:

- Entire batch succeeds or fails together.
- Partial success returning an error list.
- Split into multiple checkpointed chunks.

The audit trail must reflect that policy, especially when part of the data was modified before an error occurred.

## 15. Processing flow from command to service

A command can follow this structure:

~~~java
public String purgeInteractive(String bucket, int olderThanDays) {
    UserIdentity actor = currentActor.require();

    authorization.requirePermission(actor, "storage:purge", bucket);

    PurgePreview preview = purgeService.previewPurge(bucket, olderThanDays);
    auditService.recordPreview(preview, actor);

    terminalOutput.print(previewFormatter.format(preview));

    if (!confirmationService.confirm(preview)) {
        auditService.recordCancelled(preview, actor);
        return "Cancelled. No data was modified.";
    }

    PurgeResult result = purgeService.executePurge(preview, actor);
    auditService.recordSucceeded(preview, result, actor);

    return "Deleted " + result.affectedObjects() + " objects.";
}
~~~

This illustrates application-level structure; interfaces such as currentActor, authorization, terminalOutput, confirmationService, and auditService are project-defined components. Spring Shell provides command dispatch and interactive components, while these services must be implemented for the specific system.

Never let the command method be the only place guarding the operation. The executing service must independently check permissions, snapshot/version, and validity. If the service is invoked from REST, a scheduler, or a message consumer, those rules must still hold.

## 16. Handling rejections, cancellations, and failures

These three situations must be distinguished:

| Situation | Meaning | Behavior |
|---|---|---|
| Declined/cancelled | User viewed preview and chose not to proceed | Do not execute; record cancellation |
| Rejected | Missing permission, missing --yes, or policy violation | Reject prior to mutation |
| Failed | Execution started but encountered an error | Record failure and actual resulting state |

Never treat Cancelled as Failed. A user choosing No is a valid outcome of a safe workflow.

Never print stack traces or internal details in a production terminal. Return a clear message with an operation ID so operators can look up audit/logs:

~~~text
Unable to perform the operation because data changed after preview.
Please create a new preview. Operation: op-20261126-0042
~~~

If part of an operation succeeded before failing, output and audits must clearly state what was modified. Never report “no changes made” when the system already committed partial changes.

## 17. Testing preview, confirmation, and auditing

Spring Shell provides test utilities to send commands, simulate input, and assert on output. In Spring Shell 4.0.3, documentation describes ShellTest, ShellTestClient, ShellScreen, ShellAssertions, and ShellInputProvider. [Testing — Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/testing.html).

Testing should cover multiple layers:

### 17.1. Unit tests for the preview service

- Preview never invokes repository write methods.
- Preview filters and scope match execution.
- affected count and estimated size are calculated accurately.
- Snapshot/version is created and retained in the preview.
- Preview creates no reservations and sends no real notifications.

### 17.2. Unit tests for confirmation policy

- Prompt defaults to No.
- Answering No does not invoke the execution service.
- Answering Yes proceeds only after the preview was shown.
- Typed confirmation must match exactly when policy requires it.
- Cancelling the prompt or losing the terminal is never interpreted as Yes.

### 17.3. Integration tests for the command

- --dry-run calls preview only and triggers no mutations.
- --dry-run combined with --yes still modifies no data.
- Interactive No performs no operation.
- Interactive Yes executes the exact previewed scope.
- Non-interactive missing --yes is rejected without waiting for input.
- Non-interactive with --yes still checks authorization.
- Snapshot changing after preview causes execution rejection.
- Permissions revoked before commit cause execution rejection.

### 17.4. Testing audit logging

- Preview emits a PREVIEWED event.
- User cancellation emits a CONFIRMATION_DECLINED event.
- Missing --yes emits an EXECUTION_REJECTED event.
- Execution start emits EXECUTION_STARTED.
- Successful commit emits EXECUTION_SUCCEEDED.
- Execution error emits EXECUTION_FAILED.
- Operation ID correlates related events.
- Audit records contain no passwords, tokens, or secrets.
- Retries with the same idempotency key cause no duplicate side effects.

Summary test matrix:

| Scenario | Modifies data | Expected audit |
|---|---|---|
| Normal preview | No | PREVIEWED |
| Dry-run | No | PREVIEWED or DRY_RUN_COMPLETED |
| User chooses No | No | CONFIRMATION_DECLINED |
| Batch missing --yes | No | EXECUTION_REJECTED |
| Unauthorized | No | EXECUTION_REJECTED |
| Yes with valid conditions | Yes | STARTED, SUCCEEDED |
| Snapshot changed | No | EXECUTION_REJECTED/FAILED per policy |
| Mid-execution failure | Potentially partial | STARTED, FAILED, and details of committed portion |

For interactive components, use a test input provider to simulate answers. For non-interactive execution, test at the process or runner level to verify the program terminates without waiting on terminal input.

## 18. Common mistakes

### Dry-run still triggers side effects

Inspect the entire flow, not only the final delete/update statement. Sending emails, creating reservations, publishing messages, or writing secondary state are also side effects.

### Confirming before showing scope

Users do not know what they are agreeing to. Generate and display the preview first, then prompt.

### Defaulting prompts to Yes

Users may press Enter out of habit and unintentionally trigger the operation. Default to false and require an explicit affirmative action.

### Invoking ConfirmationInput in batch mode

Lacking an interactive terminal can cause commands to hang or fail. Separate interactive and automation paths, or use an execution-mode-aware policy; non-interactive runs must require explicit confirmation flags.

### Letting --yes bypass authorization

--yes only indicates confirmation for a single run. The service must still authenticate the actor and check permissions and state.

### Executing against a stale preview

Data can change between the two steps. Bind the preview to a version or recompute; reject and require a fresh preview when the scope differs.

### Writing audits only after completion

If the process dies mid-flight, no trace shows the operation ever started. Record start and outcome events according to policy.

### Writing audit events asynchronously before commit

Success may be logged even if the transaction rolls back. Use the same transaction or a transactional outbox when consistency is required.

### Logging the entire command line

Commands may contain tokens or sensitive details. Log normalized, sanitized arguments; never store secrets.

### Treating Cancelled as Failed

A user selecting No is a valid outcome. Record a distinct cancelled state.

### Retries causing duplicate execution

Use an idempotency key/operation ID, track operation state, and design services to handle repeated requests safely.

## 19. Pre-release checklist for high-impact commands

- [ ] Command clearly documents target objects and impact scope.
- [ ] Preview is strictly read-only with zero side effects.
- [ ] Preview displays environment, target, count, filter criteria, and consequences.
- [ ] Preview includes a version/snapshot or change-detection mechanism.
- [ ] Dry-run never commits even when --yes is supplied.
- [ ] Confirmation appears only after the user sees the preview.
- [ ] Confirmation defaults to No.
- [ ] Non-interactive mode never waits on prompts and requires explicit confirmation.
- [ ] --yes never bypasses authentication, authorization, or validation.
- [ ] Service re-verifies permissions and state immediately before commit.
- [ ] Operation uses appropriate transactions, locks, or concurrency controls.
- [ ] Idempotency keys or duplicate-retry guards exist where needed.
- [ ] Audit records actor, action, target, timestamp, decision, and outcome.
- [ ] Audit distinguishes previewed, cancelled, rejected, started, succeeded, and failed.
- [ ] Audit never contains passwords, tokens, or unnecessary sensitive data.
- [ ] Retention policy, read permissions, and tamper protection exist for audit logs.
- [ ] Tests cover dry-run, Yes, No, batch, failures, stale previews, and auditing.

## 20. Self-check

**Question 1.** How does preview differ from execution?

**Suggested answer:** Preview calculates and presents expected impact without modifying business data. Execution performs the real change after passing all required checks.

**Question 2.** Why should ConfirmationInput default to false?

**Suggested answer:** So an operation is never accepted merely because the user pressed Enter or failed to actively choose Yes.

**Question 3.** Why should a confirmation prompt never be opened in non-interactive mode?

**Suggested answer:** Automation has no human to answer prompts; the command can hang or fail. Require an explicit confirmation flag such as --yes and reject if missing.

**Question 4.** Does --yes replace authorization?

**Suggested answer:** No. It only signals execution confirmation for a single invocation. The service must still authenticate the actor and check resource permissions.

**Question 5.** Why must the snapshot be re-checked after the user confirms?

**Suggested answer:** Data or permissions may change between preview and execution. If the scope has changed, stop and require a fresh preview and confirmation.

**Question 6.** Which audit event should be recorded when the user chooses No?

**Suggested answer:** Record a confirmation-declined or cancellation event, such as CONFIRMATION_DECLINED; never record EXECUTION_SUCCEEDED.

**Question 7.** How do you keep audits consistent with transactions?

**Suggested answer:** Write audits in the same transaction or use a transactional outbox; for long-running operations or external side effects, record a started event and the final outcome afterward.

## Conclusion

High-impact tasks require a clear workflow from preview to audit. The preview must be read-only and show the exact scope; confirmation must bind to a specific action and default to declining; execution must re-verify permissions, snapshots, and preconditions right before mutating state; and the audit trail must capture who requested, who confirmed, and the real outcome.

Spring Shell 3.4 provides ConfirmationInput and ComponentFlow for building confirmation experiences in interactive sessions. For automation, require explicit confirmation through arguments and never wait on prompts. These mechanisms do not replace authorization, transactions, or audit services. When each responsibility lives in the right layer and is tested independently, a CLI can carry out critical operations clearly, safely, and traceably.

## References

- [Spring Shell 3.4.3 — Confirmation component](https://docs.spring.io/spring-shell/reference/3.4/components/ui/confirmation.html)
- [Spring Shell 3.4.3 — Flow components](https://docs.spring.io/spring-shell/reference/components/flow/index.html)
- [Spring Shell 3.4.3 — ConfirmationInput API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ConfirmationInput.html)
- [Spring Shell 3.4.3 — ComponentFlow API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/flow/ComponentFlow.html)
- [Spring Shell 4.0.3 — ConfirmationInput API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/ConfirmationInput.html)
- [Spring Shell 4.0.3 — ComponentFlow API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/flow/ComponentFlow.html)
- [Spring Shell 4.0.3 — Testing](https://docs.spring.io/spring-shell/reference/testing.html)
