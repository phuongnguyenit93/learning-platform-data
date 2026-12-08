# Human Tasks in Process DSLs

A business process often combines automated steps with steps requiring a person to review, enter information, or make a decision. For example, a purchase-request system can check budgets automatically, yet still require a manager to approve large expenses. A recruiting workflow can send emails automatically, while interviewers must evaluate candidates and record results.

A **human task** is a unit of work in a workflow assigned to a person or a group of people. The task typically has a responsible owner, input data, a form or interactive interface, status, a deadline, and an outcome to return to the process.

In a process DSL (*Domain-Specific Language*), human tasks allow describing human work as a structured component. The workflow engine can create the task, place it on a worklist, verify permissions, track progress, and resume the flow when the assignee finishes.

For example, a refund workflow can declare:

```text
workflow "refund-request" {
    start
    validate request

    humanTask "review-refund" {
        assignee = role("support-supervisor")
        form = "refund-review"
        dueIn = 4 hours
        outcome = ["approve", "reject", "need-more-info"]
    }

    when task.outcome == "approve":
        execute refund
    when task.outcome == "reject":
        notify requester
    otherwise:
        request additional information
}
```

The DSL snippet above illustrates a human task assigned to a support supervisor role. The performer fills out the form and picks an outcome. The workflow uses that outcome to follow the matching branch.

A human task is not merely an input screen. It is part of the orchestration model, with its own lifecycle, access permissions, data, deadlines, and processing history.

## 1. Why do workflows need human tasks?

Automation suits steps with clear rules and complete data. However, many processes still require human judgment because data may be incomplete, exceptions must be reviewed, or decisions carry accountability and policy implications.

Common scenarios include:

- Managers approving orders over a limit.
- Staff verifying records or supporting documents.
- Specialists assessing risk.
- Users providing missing information.
- Support agents resolving complaints.
- Moderators reviewing content.
- Team members confirming results before release.
- A domain expert handling exceptions the system cannot decide automatically.

Human tasks enable workflows to pause at the exact point requiring human input, wait for the outcome, and then continue. The engine can continue managing other steps without holding a thread or process running continuously while waiting for the user.

### Combining automated and manual work

A process often looks like this:

```mermaid
flowchart TD
    A["Receive request"] --> B["Automated check"]
    B --> C{"Human needed?"}
    C -->|No| D["Automated processing"]
    C -->|Yes| E["Create human task"]
    E --> F["Assignee handles task"]
    F --> G["Record outcome"]
    G --> H["Workflow resumes"]
    D --> H
    H --> I["Complete"]
```

This design keeps repetitive steps automated while routing exceptions or decisions requiring human accountability into trackable tasks.

## 2. Human tasks in the workflow model

A human task is usually represented as a node in the workflow graph. When execution reaches this node, the engine creates a task instance and moves the workflow state to waiting or an equivalent state.

A task definition describes shared configuration:

- Task ID or name.
- Title and description.
- People or groups eligible to take the task.
- Form and required data.
- Valid outcomes.
- Deadlines and overdue policies.
- Rules for completion or rejection.
- Permissions to view, claim, and update the task.

A task instance is a concrete occurrence of the definition within a workflow execution. It can contain:

- Unique task ID.
- Workflow instance ID.
- Assignee or candidate group.
- Form data at creation time.
- Current status.
- Creation, claim, and completion timestamps.
- Deadline and escalation state.
- Outcome and audit history.

Separating definition from instance allows the same task type to be reused across many workflows while tracking each execution individually.

## 3. Declaring human tasks in a DSL

A DSL can provide block-style syntax:

```text
humanTask "approve-expense" {
    title = "Approve expense"
    description = "Verify receipts and limits"

    assignee = role("finance-manager")
    form = "expense-approval"

    dueIn = 2 days
    outcomes = ["approved", "rejected", "more-info"]
}
```

Task names must be stable so they can be referenced from workflows, dashboards, logs, and admin tools. Title and description serve the human performer and may support localization.

Another DSL may separate task definitions from usage sites:

```text
taskDefinition "expense-approval" {
    assignee = role("finance-manager")
    form = "expense-form"
    outcomes = ["approved", "rejected"]
}

workflow "purchase" {
    start
    humanTask use "expense-approval"
    continue
}
```

This separation is useful when multiple workflows use the same task type. Changing a task definition can impact multiple processes, so versioning and compatibility control are needed.

## 4. Assignment — routing tasks to the right person

Assignment determines who is responsible for handling a task. Common models include:

- **Assignee:** a specific person assigned the task.
- **Candidate user:** a person eligible to pick up the task.
- **Candidate group:** a group eligible to pick up the task.
- **Role-based assignment:** assigned by business role.
- **Expression-based assignment:** computes the recipient from workflow data.
- **Queue assignment:** places the task in a queue for authorized users to claim.

Examples:

```text
humanTask "verify-identity" {
    assignee = user(application.ownerId)
}

humanTask "approve-large-payment" {
    candidates = group("payment-approvers")
}

humanTask "review-region" {
    assignee = user(managerFor(application.region))
}
```

Dynamic assignment can use data such as region, department, request type, or risk level. The resolved user must be validated to ensure they are active and authorized to perform the task.

### Assignee vs. candidate

The assignee is the person currently directly responsible. A candidate is a person or group eligible to take the work.

If a task is assigned to a candidate group, a member can claim the task to become the assignee. When that happens, the engine must ensure two people cannot simultaneously claim the same task in a conflicting way.

### Assignment fallback

If no suitable person is found, the workflow needs a clear policy:

- Place the task in an administrative queue.
- Assign to a backup role.
- Route to a supervisor.
- Pause and raise a configuration error.
- Retry assignment if the directory or service is temporarily unavailable.

Never automatically assign tasks to a broad administrator account merely because an assignee could not be resolved.

## 5. Claim, release, and reassign

In a queue model, a task can be created with a set of candidates. An eligible user chooses **claim** to accept responsibility.

Common operations:

- **Claim:** take an open task.
- **Release/unclaim:** return the task to the queue before completion.
- **Reassign:** transfer the task to someone else.
- **Delegate:** delegate handling to someone else under policy.
- **Complete:** submit the outcome and finish the task.

Example states:

```text
CREATED -> READY -> CLAIMED -> COMPLETED
                    |
                    +-> RELEASED -> READY
                    |
                    +-> REASSIGNED -> READY
```

The engine needs to check permissions and state before every operation. For example, a user cannot claim a completed task or reassign a task they are not authorized to manage.

### Preventing concurrent claims

Two users might open the same task and click Claim at nearly the same time. The engine needs to execute the claim atomically—such as using optimistic locking or a transaction—so only one request succeeds.

The other user receives feedback that the task was already claimed and the UI refreshes its state.

## 6. Roles, groups, and access permissions

Roles describe business responsibilities, groups aggregate users, and permissions specify allowed actions.

Examples:

- Role `finance-manager` can approve expenses.
- Group `compliance-reviewers` can claim compliance-check tasks.
- The requester can view status but cannot self-approve.
- A supervisor can reassign tasks when the handler is absent.

Never equate a role with a specific user. A role can be assigned to multiple people and changes with the organization.

### Task-level permissions

Permissions can include:

- View task.
- View input data.
- Claim or release.
- Edit form.
- Submit outcome.
- Reassign or delegate.
- Add comments or attachments.
- Cancel task.
- View history and audit logs.

Permissions must be enforced on the server when performing actions. Hiding buttons in the UI is not a security mechanism.

### Least privilege

Handlers should only see the data necessary for the task. For example, an expense approver may need the amount and receipt, without needing to view full personal account details.

## 7. Forms and human task data

A form is the interface where users view information and enter data needed to complete the task.

A form can contain:

- Text fields.
- Numeric and currency fields.
- Date/time fields.
- Dropdowns or enums.
- Checkboxes.
- File attachments.
- Comments.
- Signatures or confirmations.
- Read-only fields displaying workflow data.

Example:

```text
form "expense-approval" {
    field amount: Money readOnly
    field costCenter: String readOnly
    field receipt: Attachment required
    field decision: Enum["approve", "reject"] required
    field comment: String
}
```

Form definitions need to bind to schemas so the server can validate data. The client can pre-validate for better UX, but the server must still validate all submitted data.

### Input and output mapping

Tasks can read data from workflow variables and return entered data back to the workflow.

```text
humanTask "review-expense" {
    input {
        amount = workflow.expense.amount
        requester = workflow.expense.requester
    }

    output {
        decision -> workflow.approval.decision
        comment -> workflow.approval.comment
    }
}
```

Explicit mapping prevents forms from accidentally overwriting workflow variables or leaking data outside task scope.

## 8. Data and outcome validation

Validation can occur at multiple levels:

1. **Field validation:** check type, length, format, and requiredness.
2. **Form validation:** check relationships across multiple fields.
3. **Business validation:** check business policies.
4. **Authorization validation:** verify the submitter has permission to submit the outcome.
5. **Workflow validation:** verify the task is still in a state permitting completion.

For example, if the approver selects `reject`, a comment may be required:

```text
validate form "expense-approval" {
    if decision == "reject":
        require comment
}
```

If validation fails, the task remains in progress and the UI receives a list of errors for the user to fix. Never mark the task completed first and only afterward discover invalid output.

### Server-side validation

Form data is untrusted input. The server must re-validate schemas, file limits, contents, permissions, and workflow state. Never trust hidden fields or client-supplied user IDs.

## 9. Task lifecycle and states

A human task typically goes through a lifecycle:

- **Created:** task instance was just created.
- **Ready/Open:** ready to be claimed or worked on.
- **Claimed:** a person has claimed the task.
- **In progress:** currently being worked on.
- **Completed:** valid outcome submitted.
- **Cancelled:** task canceled by workflow or administration.
- **Failed:** task cannot continue due to system error or policy.
- **Suspended:** task paused by policy.

Not every system needs every state. The DSL needs to define valid state transitions and conditions for each transition.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Ready
    Ready --> Claimed
    Claimed --> InProgress
    Claimed --> Ready: Release
    InProgress --> Completed
    Ready --> Cancelled
    Claimed --> Cancelled
    InProgress --> Suspended
    Suspended --> InProgress
    Completed --> [*]
    Cancelled --> [*]
```

A completed task is normally not edited directly. If an outcome needs correction, create a correction task or a supplemental process to preserve audit history.

## 10. Deadlines, due dates, and SLAs

Human tasks wait on people, so they need deadlines. A DSL can declare relative or absolute deadlines:

```text
humanTask "review-case" {
    assignee = role("case-reviewer")
    dueIn = 8 hours
    priority = "high"
}
```

Distinguish between:

- **Due date:** when the task should be completed.
- **SLA:** processing time target per policy.
- **Reminder:** notification sent before or near the deadline.
- **Escalation:** raising level or altering handling when overdue.

Time can be measured in calendar hours or business hours. If using a business calendar, specify the timezone, holidays, and applicable working schedule.

### Timer semantics

Timers need to be persisted durably so the workflow engine can recover after restarts. Do not rely solely on in-memory timers within a single process, as tasks can lose deadlines when workers or servers restart.

## 11. Reminders and escalations

Reminders notify the assignee or candidates that a task is approaching or past its deadline.

Escalation can:

- Send a notification to a supervisor.
- Raise priority.
- Reassign the task to another group.
- Assign to a backup person.
- Create a follow-up task.
- Trigger a timeout branch in the workflow.

Example:

```text
humanTask "approve-purchase" {
    assignee = role("department-manager")
    dueIn = 1 day

    on overdue:
        notify role("department-head")
        escalate to role("department-head")
}
```

Avoid sending infinite reminders or having escalations spawn duplicate tasks. The engine should persist the last sent time, retry counts, and escalation state.

If a task completes right before the timer is processed, the engine must re-check state so it does not trigger unnecessary escalations.

## 12. Approvals and multi-level approvals

Some processes require one or more approvers before proceeding.

For example, small expenses need one management level while large expenses also require finance:

```text
humanTask "manager-approval" {
    assignee = managerFor(request.department)
    outcomes = ["approved", "rejected"]
}

when request.amount > 50000000:
    humanTask "finance-approval" {
        assignee = role("finance-director")
        outcomes = ["approved", "rejected"]
    }
```

Clarify:

- Who has approval authority.
- Whether the requester may self-approve.
- Whether approvers must differ from the requester.
- Which branch the workflow takes on rejection.
- Whether approval requires recording a reason or supporting documents.
- Whether multiple sequential or parallel levels are required.

### Separation of duties

Separation of duties requires different roles or people to perform sensitive steps. For example, the person who creates an expense cannot be the person who approves it.

The engine must enforce this rule on the server, based on authenticated identities and task history, not just client-submitted values.

## 13. Multiple handlers: parallel and multi-instance tasks

A workflow can create multiple tasks for multiple people or groups.

### Parallel tasks

Tasks are created and active concurrently. The workflow waits for all or a completion condition.

For example, a deployment request requires Security, Operations, and Product reviews.

```text
parallel {
    humanTask "security-review" assignee role("security")
    humanTask "operations-review" assignee role("operations")
    humanTask "product-review" assignee role("product")
}
join all
```

### Multi-instance tasks

One task definition is instantiated multiple times, typically over a list of people or data items.

For example, each committee member evaluates a candidate profile:

```text
multiInstance reviewers as reviewer in committee.members {
    humanTask "score-candidate" {
        assignee = reviewer
        form = "candidate-score"
    }
}
```

### Completion policy

The workflow needs to specify completion criteria:

- **All:** all tasks must complete.
- **Any:** only one task needs to complete.
- **Quorum:** a required count or percentage of votes.
- **Threshold:** score or votes reaching a threshold.
- **First response:** the first outcome is accepted.

If the policy is Any, remaining tasks must be canceled or closed under explicit rules once a qualifying outcome is received.

## 14. Delegation and reassignment

An assignee may be absent, on leave, or lack the right expertise. Workflows need controlled handoffs.

**Delegation** grants handling authority within a defined scope and duration. **Reassignment** changes the official assignee.

A process can declare:

```text
humanTask "review-contract" {
    assignee = role("legal-reviewer")
    allowDelegate = true
    allowReassign = role("team-lead")
}
```

During handoff, the system should record the delegator/reassigner, recipient, reason, and timestamp. If a task was claimed or has unsaved draft form data, define whether drafts are preserved or must be confirmed before transfer.

Do not allow arbitrary delegation outside the organization or beyond task permission boundaries.

## 15. Comments, attachments, and collaboration in tasks

Many human tasks require back-and-forth clarification. Tasks can support:

- Chronological comments.
- Mentioning involved users.
- Attachments or document links.
- Requests for additional information.
- Form change history.
- Internal notes vs. notes visible to the requester.

Internal comments must be separated from information sent to customers. View permissions must be enforced per content category.

Attachments need limits on size, file type, access permissions, and retention duration. Never use client-provided file paths without validating read permissions.

## 16. Task inbox and user interface

A task inbox is where users view pending, in-progress, or completed work.

Typically displayed information:

- Task title and description.
- Related workflow or request.
- Assignee/candidate group.
- Priority.
- Due date and SLA status.
- Creation timestamp.
- Current state.
- Available actions.

An inbox can support filtering by state, group, task type, priority, deadline, and requester.

### UI is not the source of truth

The client may display Claim, Complete, or Reassign buttons based on loaded state. But when clicked, the server still needs to verify the task has not changed and the user still has permission.

If the task was claimed or completed by someone else, the server returns a conflict and the client refreshes its data.

## 17. Integrating forms and workflow variables

Human tasks typically read data from the workflow context and write outcomes back to that context.

Clearly define:

- Input mapping.
- Output mapping.
- Which variables are read-only.
- Which variables may be updated.
- Which fields may be left blank.
- How sensitive data is handled.
- Data types and schema versions.

Example:

```text
humanTask "confirm-address" {
    input {
        customerName = workflow.customer.name
        currentAddress = workflow.customer.address
    }

    output {
        confirmedAddress -> workflow.customer.confirmedAddress
        verified -> workflow.customer.addressVerified
    }
}
```

Never let a form send all workflow variables back to the server and overwrite them. Only declared output fields may be updated.

## 18. Human tasks and transaction boundaries

A task may wait for hours or days. You cannot keep a database transaction open while waiting for a user.

Instead, the workflow engine typically:

1. Saves workflow state.
2. Creates the task instance and saves needed data.
3. Commits the transaction.
4. Waits for user interaction.
5. Receives the completion command.
6. Opens a new transaction to validate, save outcomes, and resume the workflow.

Task completion must handle duplicate requests caused by network retries or double-clicks. Task versions, idempotency keys, or optimistic locking can be used.

### Snapshots and changing data

While a task waits, underlying data may change. The DSL needs to specify whether the form uses a creation-time snapshot or reads live data when opened.

For sensitive fields, show a revision or warning if source data changed. On submit, the server can check the version to prevent submitting decisions based on stale data.

## 19. Events and notifications

Human tasks can emit events when created, claimed, updated, completed, overdue, or canceled.

Example events:

```text
TaskCreated
TaskClaimed
TaskCompleted
TaskReassigned
TaskOverdue
TaskCancelled
```

Events can be used to:

- Send emails or notifications.
- Update the task inbox.
- Sync dashboards.
- Write audit logs.
- Trigger other workflows.
- Track SLAs and performance.

Events should include task ID, workflow ID, event type, timestamp, and version. Consumers must handle duplicate events because message brokers may redeliver messages.

Notifications should not contain full sensitive data. Usually only enough context is needed for the recipient to open the task inside the authenticated application.

## 20. Security and privacy

Human tasks often contain personal, financial, or internal information. Both task contents and task actions must be protected.

Key principles:

- Authenticate users before allowing task access.
- Enforce authorization by task, workflow, tenant, and resource.
- Apply least privilege to fields and attachments.
- Enforce permissions on the server for every command.
- Never trust client-supplied assignees or roles.
- Protect data in transit and at rest.
- Mask sensitive data when full display is unnecessary.
- Restrict export and download permissions.
- Audit critical operations.
- Apply retention policies to tasks and attachments.

### Tenant isolation

In multi-tenant workflows, tasks of one tenant must never be accessible to users of another tenant merely by knowing a task ID. Every query must check tenant context and resource permissions.

### Access auditing

Beyond recording who completed a task, some systems need to log who viewed sensitive data or downloaded attachments. Access auditing must balance investigability against excessive data collection.

## 21. Audit trail and processing history

An audit trail is an immutable or controlled history of key lifecycle events in a task.

An audit record may include:

- Task ID and workflow instance ID.
- Actor ID and role at the time of the action.
- Action performed.
- Before and after states.
- Timestamp.
- Reason or comment.
- Correlation ID.
- Task definition and form versions.

Example:

```text
10:02 TaskCreated      by workflow-engine
10:05 TaskClaimed      by user-42
10:17 FormSubmitted   by user-42
10:17 TaskCompleted   outcome=approved
```

Users should not be allowed to edit or delete audit records in ways that lose history. If a correction is needed, record a new event referencing the previous record.

## 22. Errors, retries, and recovery

Human tasks can encounter errors from directory services, notification services, form validation, databases, or the workflow engine.

Distinguish between:

- **Validation error:** submitted data is invalid; the user can fix it.
- **Authorization error:** user lacks permission; reject the operation.
- **Concurrency conflict:** task already changed; client needs to reload.
- **Transient infrastructure error:** can be retried safely.
- **Permanent configuration error:** assignee or form cannot be resolved; requires operational intervention.
- **Workflow cancellation:** task is no longer needed because another branch ended.

Retries must be idempotent. If task completion was persisted but the response was lost, resending the request must not produce a second outcome or downstream action.

The workflow engine should persist state durably to recover after restarts. Timers, assignments, task form references, and pending events must not exist solely in memory.

## 23. Human tasks and compensation

A human task sometimes sits between steps that already created side effects. For example, a workflow reserves resources before waiting for manager approval.

If the task is rejected or expires, the workflow may need compensation to release reservations or undo an earlier action.

Compensation is a compensating business action, not necessarily rolling back the original database transaction. The DSL should clearly declare compensating actions and execution conditions.

Never hold long-lived database transactions or resource locks while waiting for human tasks. Use time-bounded reservations or saga-style orchestration where appropriate.

## 24. Business hours and business calendars

Human task deadlines often depend on working hours, holidays, and timezones.

For example, "complete within 8 business hours" differs from "complete within 8 calendar hours." If a task is created at 16:00 on Friday, a business-hours deadline may fall on the next working day.

The DSL or runtime needs to define:

- Applicable calendar.
- Timezone.
- Workday start/end hours.
- Weekends and public holidays.
- Daylight saving time handling, if applicable.
- Behavior when a calendar changes after a task was created.

The calendar version can be snapshotted at task creation so deadlines do not shift unexpectedly.

## 25. Human tasks in BPMN and workflow engines

In BPMN, a User Task represents work performed by a human user. The workflow engine can create a task for a participant or lane and then wait for completion.

Custom DSLs may use similar concepts with different syntax and semantics. What matters is that the task model captures:

- Where the workflow pauses to wait.
- Who or which group is responsible.
- What data must be supplied.
- What outcome is returned.
- Timeouts and events that may occur.
- Permissions and audits.

A DSL can compile human tasks into internal service tasks, database task records, or messages sent to a task management service. Backend implementations may vary, but the workflow contract must remain consistent.

## 26. End-to-end example: purchase request handling

Suppose an employee submits a purchase request. The system validates data and limits. If the amount is small, the workflow auto-approves; if over the limit, manager approval is required.

```text
workflow "purchase-request" {
    start

    validate request

    when request.amount <= 5000000:
        execute autoApprove
    otherwise:
        humanTask "manager-review" {
            title = "Approve purchase request"
            candidates = role("department-manager")
            form = "purchase-approval"
            dueIn = 2 businessDays
            outcomes = ["approved", "rejected", "more-info"]
        }

    when task.outcome == "approved":
        execute createPurchaseOrder
    when task.outcome == "rejected":
        notify requester
    otherwise:
        humanTask "requester-update" {
            assignee = user(request.ownerId)
            form = "purchase-correction"
            dueIn = 3 businessDays
        }
}
```

This flow has an automated branch and a branch waiting for a manager. When the task finishes, the engine uses `outcome` to determine the next step. If additional information is needed, the workflow creates a task for the requester.

In production, output mapping, approval permissions, timeout handling, business calendars, data snapshots, and whether the old task is closed or kept in history when creating a follow-up task must all be clearly defined.

## 27. Testing human tasks

Human tasks must be tested at both the DSL and runtime levels.

Recommended test cases:

- Assignment to users, roles, and groups.
- Unresolved assignee.
- Concurrent candidate claims.
- Unauthorized user attempting to view or complete a task.
- Form missing required fields.
- Type mismatch in output mapping.
- Completing a task twice.
- Reassign or delegate.
- Deadlines and reminders.
- Escalation when overdue.
- Parallel tasks with all/any/quorum.
- Workflow canceled while task is open.
- Source data changing while task is waiting.
- Invalid or oversized attachments.
- Retry after a lost response.
- Recovering timers and tasks after an engine restart.

### Lifecycle testing

State transitions can be tested with a table:

| Current state | Command | Expected state |
|---|---|---|
| Ready | Claim | Claimed |
| Claimed | Release | Ready |
| Claimed | Valid Complete | Completed |
| Completed | Complete again | Conflict or idempotent result |
| Ready | Cancel | Cancelled |
| Cancelled | Claim | Rejected |

Tests should verify states, permissions, events, and output data.

## 28. Common design mistakes

**Treating a human task as a simple form.** Tasks also have assignment, lifecycle, deadlines, permissions, and audits. Model them completely.

**Assigning to a role without fallback.** If no matching user exists, the workflow can stall. Provide queues or escalations to handle assignment failures.

**Checking permissions only in the UI.** Users can call APIs directly. The server must validate every command.

**Holding transactions while waiting for users.** Tasks can last days. Persist state durably and use short transactions for each operation.

**Allowing two users to claim the same task.** Can cause overwrites or duplicate processing. Use atomic claims or optimistic locking.

**Not distinguishing candidates from assignees.** Unclear who may take the task versus who is currently accountable. Define distinct semantics.

**Not validating form data on the server.** Clients can send wrong types or disallowed fields. Validate schemas, business rules, and authorization server-side.

**Not defining null or missing data.** Workflows can branch wrongly when forms omit fields. Specify required, optional, and defaults explicitly.

**Repeated escalation notifications.** Timers and retries can generate duplicate notifications or tasks. Persist state and make handlers idempotent.

**Ignoring tasks when workflows are canceled.** Open tasks may remain visible in inboxes. Define cancellation policies and sync states.

**Leaking data via notifications or attachments.** Send minimal info and check permissions when opening documents.

**Not storing audit trails.** Hard to determine who approved or changed data. Record events with actor, timestamp, and task version.

## 29. Process for designing human tasks in a DSL

When designing a human task, follow this sequence:

1. Identify why the workflow requires human participation.
2. Define task ID, title, and description.
3. Determine assignee, candidate users/groups, or assignment expression.
4. Design roles and permissions for viewing, claiming, updating, completing, and administering.
5. Declare the form schema and input/output mapping.
6. Define valid outcomes and result types.
7. Define lifecycle and state transitions.
8. Set due dates, SLAs, calendars, reminders, and escalations.
9. Define claim, release, reassign, and delegation policies.
10. Design parallel/multi-instance behavior and completion policies if needed.
11. Specify transaction boundaries, concurrency, and idempotency.
12. Design events, notifications, and audit trails.
13. Define cancellation, compensation, and recovery.
14. Test permissions, validation, timeouts, duplicate commands, and restarts.
15. Version task definitions and forms to manage changes.

## 30. Self-check questions

1. What is a human task, and why do workflows need to combine human tasks with automated tasks?
2. Distinguish task definition from task instance.
3. How do assignee, candidate user, candidate group, and role-based assignment differ?
4. What do claim, release, reassign, and delegate mean?
5. Why does dynamic assignment need a fallback?
6. How do form schemas and input/output mappings protect workflow variables?
7. What states does a task lifecycle typically contain?
8. How do due date, SLA, reminder, and escalation differ?
9. How should approval workflows enforce separation of duties?
10. How do parallel tasks and multi-instance tasks differ?
11. When are all, any, and quorum completion policies used?
12. Why should database transactions not remain open while waiting for a user?
13. How do optimistic locking or atomic claims prevent race conditions?
14. What information should task events and audit trails store?
15. How should timeouts, cancellations, and compensation be handled?
16. Why must access permissions be checked on the server for every operation?
17. What concurrency and retry cases must be tested for human tasks?
18. Design a purchase-approval human task including assignment, form, outcomes, deadline, escalation, and audit.

Human tasks bring user accountability and judgment into automated flows in a controlled manner. When a DSL clearly describes assignment, forms, permissions, states, deadlines, outcomes, and audits, the workflow engine can coordinate work, wait for decisions, and resume execution while maintaining traceability and recoverability.
