# Coordinating Multiple Systems Using Compensation Workflows or Reconciliation Jobs

An application using **Spring Data LDAP** typically does more than update the directory alone. When an employee is onboarded, the system may need to create an LDAP entry, provision an account on an identity provider, create a mailbox, save a record in a business database, and emit events to other applications. Each system has its own API, data model, and completion timing. If one step succeeds and the next fails, data across systems can drift out of sync.

Usually there is no single transaction spanning LDAP, a relational database, HTTP services, and a message broker. Therefore, the application must orchestrate the workflow step by step, persist durable state, safely retry operations, and execute **compensating actions (compensation)** when it cannot proceed. Alongside that, a periodic **reconciliation job** detects and fixes residual drift caused by timeouts, network failures, process crashes, or replication delay.

This lesson explains how to combine these two mechanisms with Spring Data LDAP: saga orchestration, state machines, idempotency, outbox/inbox, bounded retries, conditional compensation, and reconciliation grounded in authoritative data sources.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why local transactions do not guarantee atomicity between LDAP and external systems.
- Distinguish sagas, compensation, and reconciliation.
- Design durable workflows with operation IDs, states, and checkpoints.
- Choose the authoritative data source for each category of information.
- Make LDAP operations and external service calls idempotent.
- Classify transient errors, business errors, and uncertain outcomes after timeouts.
- Design safe compensation that avoids deleting or revoking data owned by another system.
- Use transactional outbox/inbox when publishing events across services.
- Build reconciliation jobs to detect missing entries, orphaned entries, and drifted data.
- Control concurrency, replication lag, and read-after-write consistency.
- Test workflows when individual steps fail, repeat, or succeed while responses are lost.

## 2. Why Are Coordinated Workflows Needed?

Suppose an HR system onboards a new employee. A workflow may include:

1. Saving the employee record in the HR database.
2. Creating the user entry in LDAP.
3. Provisioning an account on the identity provider.
4. Creating a mailbox.
5. Adding the user to required groups.
6. Publishing an event for internal applications to sync the profile.

Each step can succeed or fail independently. For example:

| Scenario | Possible Resulting State |
| --- | --- |
| HR save succeeds, LDAP is unreachable | HR record exists without a directory entry. |
| LDAP creates entry, identity provider times out | Directory has the entry; unknown whether the external account was created. |
| Identity provider succeeds, mailbox fails | Login account exists without a mailbox. |
| Steps complete, event publishing fails | Data was created yet consumers do not know to update. |
| Directory replica has not received the change | Writer sees the new entry, while a reader on another replica does not. |

If the application simply calls APIs sequentially and returns an error when one step fails, the system can be left in a half-finished state with no way to resume or recover.

### 2.1. A Local Transaction Is Not a Distributed Transaction

The `@Transactional` annotation normally manages transactions for a specific transaction manager, such as JDBC/JPA. It does not automatically cover:

- An LDAP server accessed via `LdapTemplate` or `LdapRepository`.
- Identity provider REST APIs.
- Mailbox provisioning services.
- Message brokers.
- Databases belonging to other services.

Example:

```java
@Transactional
public void onboard(Employee employee) {
    employeeRepository.save(employee);
    personRepository.save(toLdapPerson(employee));
    identityClient.createAccount(employee);
}
```

The code above **does not create a distributed transaction**. If `personRepository.save` writes to LDAP and then `identityClient.createAccount` fails, rolling back JDBC does not automatically delete the LDAP entry. If the HTTP request times out after the external server already created the account, the application also cannot be sure the call failed.

An LDAP Modify request updates a single entry per the LDAP protocol; that does not mean an atomic transaction across multiple entries or multiple systems. LDAP has an optional transaction extension (RFC 5805), yet not every server supports it, and that extension still does not cover external databases or HTTP services.

Therefore, design workflows assuming **each step can complete independently, responses can be lost, and processes can stop between any two steps**.

## 3. Three Concepts: Saga, Compensation, and Reconciliation

| Concept | Role | Question Answered |
| --- | --- | --- |
| Saga / workflow orchestration | Coordinates multiple independent steps and persists progress state. | Which step needs to run next? |
| Compensation | Executes business actions to undo or mitigate the effect of an already succeeded step. | If we cannot proceed, what must be revoked or disabled? |
| Reconciliation | Compares actual state against expected state, then repairs or reports drift. | After an incident, which system drifted and how should it be fixed? |

### 3.1. A Saga Is Not a Long-Lived ACID Transaction

A saga is a sequence of independent local transactions or operations. Each step can commit on its own. If a step cannot proceed, the workflow executes compensating actions appropriate for the steps that already completed.

For example:

- Creating the LDAP entry succeeds.
- Creating the identity provider account succeeds.
- Creating the mailbox fails permanently.
- The saga transitions to compensation: disables the identity provider account, leaves the LDAP entry in a pending or disabled state, and records the outcome.

Compensation does not necessarily restore the exact byte-for-byte prior state. A sent email cannot be unsent; an event already processed by consumers cannot be made as if it never happened. Compensation is a **new business action**, such as sending a correction notice or revoking granted privileges.

### 3.2. Reconciliation Handles Residual Drift

Even when a saga includes compensation, the following can still happen:

- Compensation fails because an external service is down.
- The application crashes after LDAP writes but before updating workflow state.
- A timeout leaves the application unsure whether the server received the request.
- Messages are redelivered or consumers lag behind.
- Replication causes nodes to observe different states temporarily.

Reconciliation runs periodically, compares desired state with observed state, and resolves remaining incomplete cases.

**The saga manages workflow execution; compensation handles side effects that already occurred; reconciliation detects and repairs lingering drift.**

### 3.3. Orchestration vs. Choreography

Two common ways to coordinate a saga:

- **Orchestration:** a coordinator stores state and decides which system to call next. This provides single-place visibility into LDAP provisioning progress and simplifies retries/compensation.
- **Choreography:** each service emits an event after completing its step; the next service listens and performs its work. This reduces direct coupling, yet business flows become harder to trace across many branches.

For identity provisioning workflows with multiple preconditions before activating an account, orchestration is usually easier to control. Choreography remains well suited for post-processing notifications or independent consumers once the workflow completes.

## 4. Choosing the Authoritative Data Source

Before writing the workflow, identify which system is the canonical source of truth for each field.

For example:

| Data | Authoritative Source | Replicated Consumers |
| --- | --- | --- |
| Employee ID, hire date, department | HR database | LDAP, internal applications |
| DN, group memberships for directory lookup | LDAP directory or identity governance service by design | Applications |
| Mailbox status | Mail service | HR workflow, dashboard |
| Provisioning status | Workflow database | Monitoring/dashboard |
| Published integration events | Emitting service's outbox | Message broker, consumer inboxes |

Never allow multiple systems to arbitrarily edit the same field without arbitration rules. For instance, if HR is authoritative for department, reconciliation must not pull a value from LDAP and overwrite HR simply because LDAP has a newer timestamp.

### 4.1. Distinguish Identity Keys from DNs

A DN is an entry's address in the LDAP tree, not always a stable business identifier. An entry can be renamed or moved to another OU, changing its DN.

Workflows should store a durable identifier key such as:

- `employeeId` issued by HR.
- `externalIdentityId` issued by the identity service.
- `entryUUID` on servers supporting that attribute.
- `objectGUID` on Active Directory.

Attributes like `entryUUID` and `objectGUID` are server/vendor-dependent. Do not assume they exist with identical names across every directory. Applications can store a stable business key in a custom attribute if schema and policies permit.

DNs are still needed for point-in-time lookups/updates, yet should not be the sole join key across systems if DNs can change.

## 5. Designing a Durable Workflow

A workflow coordinating multiple systems should have its own operation ID and persist state in durable storage. Usually that is the orchestrator service's database, not merely a field in LDAP.

### 5.1. State Model

Example onboarding workflow:

| State | Meaning |
| --- | --- |
| `REQUESTED` | Request has been accepted. |
| `DIRECTORY_PENDING` | Pending LDAP entry created or verified. |
| `IDENTITY_PROVISIONED` | Identity provider account created. |
| `MAILBOX_PROVISIONED` | Mailbox created. |
| `GROUPS_ASSIGNED` | Required memberships updated. |
| `COMPLETED` | All mandatory steps finished. |
| `COMPENSATING` | Running compensating actions. |
| `COMPENSATED` | Mandatory compensations finished. |
| `RETRY_WAIT` | Waiting to retry after a transient failure. |
| `MANUAL_REVIEW` | Requires operator intervention. |

State diagram:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> DIRECTORY_PENDING
    DIRECTORY_PENDING --> IDENTITY_PROVISIONED
    IDENTITY_PROVISIONED --> MAILBOX_PROVISIONED
    MAILBOX_PROVISIONED --> GROUPS_ASSIGNED
    GROUPS_ASSIGNED --> COMPLETED
    DIRECTORY_PENDING --> RETRY_WAIT
    IDENTITY_PROVISIONED --> RETRY_WAIT
    MAILBOX_PROVISIONED --> RETRY_WAIT
    RETRY_WAIT --> DIRECTORY_PENDING
    RETRY_WAIT --> IDENTITY_PROVISIONED
    RETRY_WAIT --> MAILBOX_PROVISIONED
    DIRECTORY_PENDING --> COMPENSATING
    IDENTITY_PROVISIONED --> COMPENSATING
    MAILBOX_PROVISIONED --> COMPENSATING
    COMPENSATING --> COMPENSATED
    COMPENSATING --> MANUAL_REVIEW
    MANUAL_REVIEW --> COMPENSATING
    COMPLETED --> [*]
    COMPENSATED --> [*]
```

The diagram illustrates only the main states. In real implementations, persist the specific step, attempt count, latest error, next retry time, and compensation status per system.

### 5.2. Workflow Record

A workflow record might include:

| Field | Purpose |
| --- | --- |
| `operation_id` | Unique UUID for a provisioning request. |
| `business_key` | Stable employee/identity key. |
| `workflow_type` | Workflow kind, e.g., onboarding or offboarding. |
| `state` | Current state. |
| `completed_steps` | Steps confirmed completed. |
| `compensation_state` | Compensation status for each step. |
| `attempt_count` | Number of attempts. |
| `next_attempt_at` | Scheduled time for next retry. |
| `version` | Version for optimistic concurrency control. |
| `last_error_code` | Classified error code, containing no secrets. |
| `created_at`, `updated_at` | Creation and update timestamps. |

You do not need to duplicate all personal data in the workflow record. Store only identifiers and minimal state required to resume; read sensitive fields from authoritative sources when needed.

### 5.3. Persisting State Before and After Side Effects

Never update state solely in memory. A process can crash right after an external server executes an operation.

Processing pattern:

1. Claim the workflow using a lease or optimistic version.
2. Read current state and identify the next incomplete step.
3. Call the target system using the operation ID as an idempotency key.
4. Verify the outcome if the response is ambiguous.
5. Record step completion in the workflow store.
6. Advance to the next step.

If the process crashes between steps 3 and 5, the next run must be able to determine whether the earlier operation succeeded. That is why idempotency and lookups by operation ID are critical.

## 6. Example Coordinating HR, LDAP, and an Identity Provider

Assume the HR database is the system of record for employees. The provisioning service orchestrates:

1. Accepting the onboarding request and persisting the workflow.
2. Creating an LDAP entry in a staging OU or recording provisioning status under an approved custom schema.
3. Creating the account on the identity provider.
4. Adding the entry to required groups.
5. Activating access status per policy.
6. Marking the workflow complete and emitting an event.

Do not assume LDAP has a universal provisioning-status attribute across all servers. You can use a staging OU, a custom auxiliary object class, or store workflow state entirely in the application database. With Active Directory, never toggle bits in `userAccountControl` without fully understanding domain semantics and policies.

### 6.1. Coordination Diagram

```mermaid
sequenceDiagram
    participant HR as HR Service
    participant WF as Provisioning Workflow
    participant DB as Workflow DB
    participant LDAP as LDAP Directory
    participant IDP as Identity Provider
    participant MQ as Message Broker
    HR->>WF: Onboard(employeeId)
    WF->>DB: Save REQUESTED + outbox
    WF->>LDAP: Create pending entry (idempotent)
    LDAP-->>WF: Created / already exists
    WF->>DB: Mark DIRECTORY_PENDING
    WF->>IDP: Provision(operationId)
    IDP-->>WF: Provisioned
    WF->>DB: Mark IDENTITY_PROVISIONED
    WF->>LDAP: Add required group membership
    LDAP-->>WF: Updated
    WF->>DB: Mark COMPLETED + outbox event
    DB-->>MQ: Publish outbox event
```

### 6.2. Creating a Pending Entry

Two common approaches:

- **Staging OU:** create the entry in an OU not used to grant access. Once other steps finish, move the entry into the active OU per directory policy.
- **Custom provisioning state:** use an attribute in a custom auxiliary class, e.g., `appProvisioningState=pending`, if the organization manages schemas and every consumer respects that attribute.

A staging OU neatly isolates incomplete entries from access-granting search bases. However, verify application searches, ACLs, referrals, and move/rename rules. DNs change when moving across OUs.

If state is stored outside LDAP, the directory can hold an inactive entry while the workflow database tracks detailed progress. This fits well when you want to avoid extending schemas solely for internal process tracking.

### 6.3. Activation Gate

Do not activate an account simply because the LDAP entry was created. Perform the final privilege-granting step only after all mandatory systems confirm completion:

- Identity provider has provisioned the account.
- Mailbox is ready if required by business rules.
- Group memberships have been verified.
- HR record still permits onboarding.

If a downstream system is eventually consistent, add an explicit status check or condition wait rather than inferring completion from HTTP 202/accepted.

## 7. Idempotency: Handling Repeated Requests and Crashes

An idempotent operation can be invoked multiple times with the same operation ID without producing unintended extra side effects.

In distributed systems, retries are normal. Consumers may receive redelivered messages, clients may resend requests after timeouts, and workers may replay workflows after crashes.

### 7.1. Idempotency Keys

Generate an operation ID as soon as the request is accepted:

```java
import java.util.UUID;

public record ProvisioningCommand(
        UUID operationId,
        String employeeId) {
}
```

Preserve the operation ID across all steps and pass it to external systems whenever their APIs support idempotency keys.

If an external service does not support idempotency keys, the application must:

- Look up by a stable business key before creating.
- Read state after a timeout to determine the outcome.
- Compare current data against the desired state.
- Never create a duplicate record merely because the previous call missed a response.

### 7.2. Idempotency for LDAP Create

For example, a workflow needs to create an entry with a unique `employeeId`. You can define a custom attribute `appProvisioningOperationId` linking the entry to the operation, if schema allows:

```ldif
dn: uid=E-10042,ou=staging,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
objectClass: appProvisioningAux
uid: E-10042
cn: Alice Nguyen
sn: Nguyen
appProvisioningOperationId: 3b8d8c91-5d0e-4f1e-9a5c-a14c5f5b0e31
```

`appProvisioningAux` and `appProvisioningOperationId` are custom schema examples; they must be deployed and governed before use. If custom schemas are undesirable, store the `operationId`-to-DN/identity mapping in the workflow database.

Creation rules:

1. Search for the entry by business key.
2. If absent, create the entry.
3. If present and the operation ID matches, treat the earlier step as succeeded.
4. If present with a different operation ID, treat as an existing entry or conflict; do not overwrite.
5. If create returns `entryAlreadyExists`, re-read the entry to classify the outcome.

Never treat every `entryAlreadyExists` error as success. An entry at the same DN might belong to a different employee or workflow.

### 7.3. Idempotent Updates

For updates, setting target values deterministically is usually easier to retry than cumulative mutations:

- `REPLACE_ATTRIBUTE` for single-valued fields owned by the workflow.
- `ADD_ATTRIBUTE` only with duplicate checking and appropriate multi-value semantics.
- `REMOVE_ATTRIBUTE` only when specifying the exact value to delete.

For group membership, an add can fail if the value is already present. You can read membership or classify `attributeOrValueExists` as satisfied once you verify the exact DN and group. Never ignore arbitrary LDAP errors.

## 8. Retries and Timeout Handling

Not every error should be retried.

| Error Category | Examples | Action |
| --- | --- | --- |
| Transient | Connection reset, server busy, service unavailable, throttling | Retry with backoff and max limit. |
| Uncertain outcome | Timeout after sending create/update, lost response | Re-read state before retrying. |
| Business error | Employee resigned, invalid input data | Stop step and transition to business handling/compensation. |
| Schema error | `undefinedAttributeType`, `objectClassViolation`, `invalidAttributeSyntax` | Do not blindly retry; fix schema or payload. |
| Permission error | Insufficient access rights, invalid credentials | Raise ops/security alert; do not loop continuously. |
| Concurrent conflict | Entry modified by another workflow | Read version/state and arbitrate. |

### 8.1. Exponential Backoff and Jitter

A retry schedule can grow wait times exponentially with jitter:

```text
delay = min(maxDelay, baseDelay * 2^attempt) + randomJitter
```

Illustrative example:

| Attempt | Base Delay |
| --- | --- |
| 1 | 1 second |
| 2 | 2 seconds |
| 3 | 4 seconds |
| 4 | 8 seconds |
| 5 | 16 seconds |

This is not a mandatory schedule. Pick max delay, attempt count, and total duration based on workflow SLAs. Jitter prevents workers from retrying in lockstep when the directory recovers.

### 8.2. A Timeout Does Not Mean the Operation Failed

Example:

1. Application sends LDAP create.
2. LDAP server creates the entry.
3. Response is lost on the network.
4. Client receives a timeout.

If the client retries create without checking, it may get `entryAlreadyExists` and misinterpret it as a failure. Look up by business key and operation ID to verify whether the existing entry was created by the prior attempt.

The same rule applies to REST services: a timeout after a POST requires querying state by idempotency key before sending a new POST.

### 8.3. Bounded Retries and Dead-Letter / Manual Review

Once retries are exhausted:

- Set state to `MANUAL_REVIEW` or route the message to a dead-letter queue.
- Record error code, failing system, step, attempt count, and operation ID.
- Never store passwords, tokens, certificate private keys, or full sensitive payloads in error logs.
- Provide operational tooling to retry a step or run compensation after inspection.

Never leave workflows pending indefinitely without alerts and SLAs.

## 9. Compensation: Conditional Compensating Actions

Compensation must be designed before implementing side effects. For each step, answer:

- What side effect was created?
- Which system owns that side effect?
- Can it be revoked or disabled?
- Is the compensating action safe to run multiple times?
- If compensation fails, who handles it?

### 9.1. Compensating Actions Table

| Completed Step | Candidate Compensation | Notes |
| --- | --- | --- |
| Create pending LDAP entry | Delete entry only if workflow ownership is certain; or keep in disabled/quarantined state. | Avoid deleting pre-existing entries or entries edited by others. |
| Create identity account | Disable/revoke sessions or delete account per policy. | Disabling is usually safer and more reversible than deletion. |
| Create mailbox | Disable or mark pending deletion per mail-service workflow. | Mailbox data may require retention. |
| Add group membership | Remove only memberships added by this operation. | Never remove pre-existing memberships. |
| Send notification email | Send a correction notice. | Sent emails cannot be unsent. |
| Publish event | Publish a compensating or updated-state event. | Consumers must process events using versions/idempotency. |

### 9.2. Compensation Is Not a Database Rollback

If a mailbox was already provisioned and the workflow fails later, compensation may ask the mail service to disable the mailbox. That is a brand-new operation, which can itself fail and require retries. It does not turn the whole flow into an ACID transaction.

Good compensation typically:

- Has its own operation ID or key linked to the parent operation.
- Persists state before calling external systems.
- Is idempotent.
- Supports retries/backoff and failure states.
- Avoids overwriting newer data modified by others after the original step.
- Keeps an audit trail.
- Usually runs in reverse dependency order, yet follows ownership and business rules rather than blindly reversing order.

### 9.3. Never Delete LDAP Entries by DN Alone

DNs can be reused or entries can be edited by another workflow. Before deleting:

1. Read the entry by DN or immutable identity key.
2. Check `appProvisioningOperationId` or ownership marker if present.
3. Verify the entry remains in the workflow-created state.
4. Verify no groups/references require preservation.
5. Delete only if ownership still matches; otherwise transition to `MANUAL_REVIEW`.

In many organizations, disabling or moving the entry to a quarantine OU is safer than immediate deletion.

## 10. Orchestration Example with Spring

Separate orchestration from individual system adapters. The workflow service decides the next step; ports/gateways perform concrete operations.

### 10.1. Declaring Ports

```java
import java.util.UUID;

public interface DirectoryProvisioningPort {
    void createPending(UUID operationId, EmployeeIdentity identity);
    void activate(UUID operationId, String employeeId);
    void quarantineIfOwned(UUID operationId, String employeeId);
    boolean isPendingCreatedBy(UUID operationId, String employeeId);
}

public interface IdentityProviderPort {
    void provision(UUID operationId, EmployeeIdentity identity);
    void disableIfProvisionedBy(UUID operationId, String employeeId);
    boolean isProvisionedBy(UUID operationId, String employeeId);
}

public interface MailboxPort {
    void provision(UUID operationId, EmployeeIdentity identity);
    void disableIfProvisionedBy(UUID operationId, String employeeId);
}

public interface GroupMembershipPort {
    void assignRequiredGroups(UUID operationId, EmployeeIdentity identity);
    void removeGroupsAddedBy(UUID operationId, String employeeId);
}

public interface WorkflowStore {
    ProvisioningWorkflow load(UUID operationId);
    ProvisioningWorkflow claim(UUID operationId, String workerId);
    void markDirectoryPending(UUID operationId);
    void markIdentityProvisioned(UUID operationId);
    void markMailboxProvisioned(UUID operationId);
    void markGroupsAssigned(UUID operationId);
    void markCompleted(UUID operationId);
    void markCompensating(UUID operationId, String reason);
    void markCompensated(UUID operationId);
    void scheduleRetry(UUID operationId, String step, String errorCode);
    void markManualReview(UUID operationId, String reason);
}
```

These interfaces illustrate application ports. `WorkflowStore` is normally backed by the orchestrator's database; `DirectoryProvisioningPort` can use `LdapRepository` or `LdapTemplate`; the remaining ports call external systems.

### 10.2. Workflow Coordinator

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class ProvisioningCoordinator {
    private final WorkflowStore store;
    private final DirectoryProvisioningPort directory;
    private final IdentityProviderPort identityProvider;
    private final MailboxPort mailbox;
    private final GroupMembershipPort groups;

    public ProvisioningCoordinator(
            WorkflowStore store,
            DirectoryProvisioningPort directory,
            IdentityProviderPort identityProvider,
            MailboxPort mailbox,
            GroupMembershipPort groups) {
        this.store = store;
        this.directory = directory;
        this.identityProvider = identityProvider;
        this.mailbox = mailbox;
        this.groups = groups;
    }

    public void execute(UUID operationId, String workerId) {
        ProvisioningWorkflow workflow =
                store.claim(operationId, workerId);

        try {
            if (!workflow.directoryPending()) {
                directory.createPending(
                        operationId, workflow.identity());
                store.markDirectoryPending(operationId);
            }

            if (!workflow.identityProvisioned()) {
                identityProvider.provision(
                        operationId, workflow.identity());
                store.markIdentityProvisioned(operationId);
            }

            if (!workflow.mailboxProvisioned()) {
                mailbox.provision(
                        operationId, workflow.identity());
                store.markMailboxProvisioned(operationId);
            }

            if (!workflow.groupsAssigned()) {
                groups.assignRequiredGroups(
                        operationId, workflow.identity());
                store.markGroupsAssigned(operationId);
            }

            directory.activate(
                    operationId, workflow.identity().employeeId());
            store.markCompleted(operationId);
        } catch (PermanentProvisioningException ex) {
            store.markCompensating(operationId, ex.code());
            // Compensation is resumed by a separate worker from durable state.
            throw ex;
        } catch (TransientProvisioningException ex) {
            store.scheduleRetry(
                    operationId, workflow.currentStep(), ex.code());
            throw ex;
        }
    }
}
```

This is an illustrative skeleton, not a copy-paste class: `ProvisioningWorkflow`, exceptions, and store implementations belong to the application. Key design points:

- Never mark a step complete before its side effect is verified.
- Ports must be idempotent because the process can crash after the side effect and before `mark...`.
- `claim` needs a lease or optimistic locking so two workers do not execute the same workflow concurrently.
- Never hold a long database transaction open across LDAP/HTTP calls. Each workflow state update should be a short local transaction.
- If a timeout makes an outcome uncertain, the adapter must inspect actual state before throwing a transient error for the coordinator to retry.

### 10.3. Do Not Wrap the Entire Saga in `@Transactional`

Use `@Transactional` for individual local state changes, such as saving workflow state and an outbox event in the same database:

```java
@Transactional
public UUID acceptOnboarding(EmployeeIdentity identity) {
    UUID operationId = UUID.randomUUID();
    workflowRepository.save(
            ProvisioningWorkflow.requested(operationId, identity));
    outboxRepository.save(
            OutboxEvent.onboardingRequested(operationId));
    return operationId;
}
```

This transaction guarantees only that both operations in the same database commit or roll back together. It does not span creating the LDAP entry or calling the identity provider. Workers process the outbox/workflow after the local transaction commits.

## 11. Transactional Outbox and Inbox

If a service needs to publish events after updating a workflow, it can hit the dual-write problem:

1. Database commit succeeds.
2. Publishing the event to the broker fails.

Or the reverse:

1. Event publish succeeds.
2. Database rolls back.

The transactional outbox solves this by writing business state and the event to publish inside **the same database transaction**.

### 11.1. Outbox Flow

```mermaid
flowchart TD
    A["Service receives command"] --> B["DB transaction"]
    B --> C["Update workflow state"]
    B --> D["Insert outbox event"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox publisher"]
    F --> G["Message broker"]
    G --> H["Consumer"]
    H --> I["Inbox deduplication + local transaction"]
```

A publisher may send an event more than once if it crashes after publishing but before marking the outbox row sent. Consumers therefore also need idempotency/deduplication.

### 11.2. Inbox and Deduplication

A consumer stores processed `eventId` values in an inbox table. Within the same local transaction:

1. Check if `eventId` already exists.
2. If yes, ignore the duplicate message.
3. If no, apply the business change.
4. Insert `eventId` into the inbox.
5. Commit.

Never assume a message broker guarantees end-to-end exactly-once processing. Design consumers for at-least-once delivery with idempotent operations.

### 11.3. LDAP Does Not Automatically Act as an Outbox

An LDAP entry modification does not automatically emit a message to a broker. Some directories provide changelogs, access logs, or synchronization APIs, yet those are vendor/config-specific and do not replace a general transactional outbox.

When events must be emitted alongside LDAP updates:

- Persist workflow state/outbox in the orchestrator database.
- Execute LDAP operations by operation ID.
- Emit completion events only after verifying LDAP matches the expected state.
- If LDAP is the system of record and cannot share a transaction with an outbox DB, use reconciliation to catch cases where LDAP changed without an outbox record.

## 12. Reconciliation Jobs

Reconciliation is a periodic process comparing expected state against observed state. It does more than retry workflows; it detects drift caused by out-of-band edits or old failures.

### 12.1. Common Types of Drift

| Expected State | Observed State | Action |
| --- | --- | --- |
| Workflow completed; LDAP entry must exist | Entry not found | Check replicas/ACLs first; then recreate or alert. |
| Workflow completed; identity account must be active | Account disabled/deleted | Check system of record and policy; restore or escalate to manual review. |
| LDAP entry has valid employeeId | No matching workflow/HR record | Classify orphaned entry; quarantine if policy permits. |
| Entry has group memberships per HR role | Missing membership | Add membership if HR is authoritative. |
| Entry no longer belongs to old department | Old membership remains | Remove membership if no other source requires it. |
| Workflow pending beyond SLA | No step progress | Retry, run compensation, or alert operations. |
| Two systems have different emails | Mismatched values | Repair replica system from authoritative source. |

### 12.2. Safe Reconciliation Process

A reconciliation job should follow these steps:

1. Select a clear scope, such as active employees in an OU or workflows pending past SLA.
2. Read the authoritative data source.
3. Read target system state using stable identifier keys.
4. Normalize values for comparison according to business semantics.
5. Classify mismatches: missing, extra, value mismatch, stale, or uncertain.
6. Generate repair commands carrying idempotency keys.
7. Auto-repair only cases with unambiguous rules; route ambiguous cases to manual review.
8. Record audits, metrics, and per-entry outcomes.

Never auto-delete an entry merely because one search did not find it. The search base/scope may be wrong, ACLs may hide it, referrals may not be followed, or a replica may lag.

### 12.3. Group Membership Reconciliation Example

Suppose HR is authoritative for departments and directory groups control access. Workflow:

- Read active employees from HR.
- Compute expected group sets from department/role rules.
- Read current memberships from LDAP.
- Compute `missing = expected - actual`.
- Compute `extra = actual - expected`.
- Add/remove only memberships owned by the provisioning policy.

Never delete group memberships granted by administrators or other systems if the workflow does not own them. Separate managed groups from manually managed groups to avoid conflicts.

## 13. Implementing Reconciliation with Spring

A job can use `@Scheduled` to run periodically, though running across multiple instances requires work distribution/claiming.

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class ProvisioningReconciliationJob {
    private final ReconciliationService reconciliationService;

    public ProvisioningReconciliationJob(
            ReconciliationService reconciliationService) {
        this.reconciliationService = reconciliationService;
    }

    @Scheduled(fixedDelay = 60_000)
    public void reconcile() {
        reconciliationService.runBatch(200);
    }
}
```

This example illustrates only the scheduler; the application must enable scheduling via appropriate Spring configuration (e.g., `@EnableScheduling`). In production, add:

- Distributed lock or database claim so multiple instances do not process the same batch concurrently.
- Paging and bounded batch sizes.
- Checkpoints to resume after crashes.
- Timeouts and rate limits for LDAP/HTTP.
- Retries/backoff for transient failures.
- Dry-run mode before enabling auto-repair.
- Metrics for mismatch, repaired, skipped, conflict, and error counts.

### 13.1. Separate Scanning from Repairing

Support two modes:

- **Audit-only:** read-only, generates mismatch reports without mutating data.
- **Auto-repair:** applies verified repair rules for unambiguous mismatches.

When first rolling out reconciliation, run audit-only first to evaluate false positives, read permissions, and data semantics. Enable auto-repair later only for cases safe to automate.

### 13.2. Paging and Projections

Large directories should be traversed using the LDAP paged results control when supported by the server. Request only the attributes needed for reconciliation, such as:

- employeeId
- mail
- department
- objectClass
- member or related attributes when value sets are not huge

Avoid fetching binary attributes or every entry attribute when reconciliation does not need them. For large groups in Active Directory, `member` may require ranged retrieval; do not confuse that mechanism with search paging.

## 14. Concurrency and Conflicts Across Multiple Workflows

Two requests can update the same identity concurrently:

- HR changes department while offboarding is running.
- Duplicate onboarding events arrive.
- An administrator edits group membership while reconciliation is running.
- An old worker resumes after its lease expired and a new worker already claimed the workflow.

These situations cannot be solved by retries alone. Ownership and concurrency controls are required.

### 14.1. Claiming Workflows with Leases or Optimistic Locking

A workflow store can use:

- `version` incremented on every update.
- `locked_by`, `lease_until` for temporary claims.
- Conditional updates succeeding only if version/state match what was read.

Conceptual SQL example:

```sql
UPDATE provisioning_workflow
SET state = 'IDENTITY_PROVISIONED',
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE operation_id = :operationId
  AND version = :expectedVersion
  AND state = 'DIRECTORY_PENDING';
```

If 0 rows are updated, another worker modified the workflow or the state is no longer valid. Re-read state rather than overwriting.

### 14.2. LDAP Compare-and-Set

LDAP does not provide a portable version field like JPA `@Version` across all servers. Some servers offer `entryCSN`, `modifyTimestamp`, `uSNChanged`, or similar attributes, yet semantics and suitability as concurrency tokens are vendor-dependent.

LDAP Assertion Control (RFC 4528) allows attaching a condition that must hold before the server applies the operation, if supported by the server. Conceptual example: change group membership only if the current version/status still matches the read value.

Never assume every directory supports Assertion Control or that Spring LDAP enables it automatically. Verify capabilities, control configuration, and target server behavior.

Without compare-and-set:

- Minimize the number of writers owning the same attribute.
- Route changes for the same business key through a single coordinator.
- Record operation IDs/audits to detect conflicts.
- Re-read after updates and reconcile if the outcome differs.

### 14.3. Do Not Treat Read-Then-Write as Atomic

This pattern has a race condition:

1. Read `member`.
2. Check that Alice is not yet in the group.
3. Another worker adds Alice.
4. Current worker replaces the entire membership set using the stale snapshot.

This can lose the other worker's update. For multi-valued sets, prefer adding/removing individual values rather than replacing the whole set unless you own the entire collection. If read-modify-write is required, use proper concurrency control or serialization.

## 15. Consistency and LDAP Replication

Many directories replicate across nodes. After a successful write on one node, other nodes may not see the change immediately.

Example:

1. Provisioning service writes the entry to LDAP writer A.
2. Search service reads from replica B.
3. Replica B has not received the update yet.
4. Search service concludes the entry does not exist.

This may be replication lag rather than a failed write.

### 15.1. Read-After-Write

When a workflow must verify immediately after writing:

- Re-read from the same writer/endpoint if architecture allows.
- Or wait for replication convergence per server policy.
- Avoid triggering compensation solely because a read replica does not see the entry yet.
- Distinguish not-found from an authoritative endpoint vs. not-found from a potentially stale replica.

### 15.2. Choosing Endpoints by Role

You can separate:

- Writer endpoint: handles provisioning mutations.
- Read endpoint: serves normal queries.
- Reconciliation endpoint: reads from a node with permissions and sufficiently fresh data for comparison.

With Active Directory, pick appropriate domain controllers/sites and monitor replication. With OpenLDAP, behavior depends on syncrepl/multi-provider topology and deployment configuration.

Never assume instant replication or that all topologies offer identical consistency guarantees.

### 15.3. Unconverged Intermediate States

Workflows can track intermediate states:

- `WRITE_ACCEPTED`: writer acknowledged.
- `VERIFY_PENDING`: waiting to observe data on the verification endpoint.
- `VERIFIED`: data converged per business criteria.

Emit `ProvisioningCompleted` only once completion criteria are clearly satisfied. If an event merely means the writer accepted the operation, name and document the contract differently so consumers do not assume all replicas are synchronized.

## 16. Security and Auditing for Distributed Workflows

Workflows touch employee records, group memberships, tokens, and account statuses. Ensure:

- Use LDAPS or StartTLS with proper certificate validation.
- Use least-privilege bind accounts tailored to each operation type.
- Never write passwords, access tokens, certificate private keys, or raw binary payloads to logs.
- Log operation IDs, sanitized business keys, steps, endpoint aliases, result codes, and durations.
- Separate business audit logs from debug logs.
- Restrict who can replay workflows or trigger manual compensation.
- Record the actor, reason, and timestamp of manual repairs.
- Protect outbox/inbox tables and the workflow database as sensitive operational data.

Compensation can revoke access privileges. Therefore, it requires auditing and authorization at least as strict as privilege-granting operations.

## 17. Testing Sagas and Reconciliation

Do not test only the happy path. Simulate failures at every boundary between systems.

### 17.1. Fault Matrix

| Fault Point | Test to Run | Expected Outcome |
| --- | --- | --- |
| Before creating LDAP entry | LDAP unavailable | Workflow retries; no identity account created. |
| After LDAP creates entry, response times out | Dropped response | Retry looks up entry by operation ID; no duplicate created. |
| Identity provider creates account then times out | Ambiguous outcome | Query by idempotency key before re-provisioning. |
| Mailbox fails permanently | Permanent error | Workflow enters COMPENSATING. |
| Compensation disable account fails | External service unavailable | Record compensation pending, retry, and alert. |
| Crash before recording step completed | Kill worker after side effect | New worker verifies side effect and continues. |
| Outbox published but not marked sent | Crash publisher | Event may redeliver; consumer deduplicates. |
| Consumer receives message twice | Duplicate event | Business change applied only once. |
| Lagging replica | Read from stale replica | Never conclude entry is missing or run delete compensation. |
| Two workers claim same workflow | Concurrent execution | Lease/version prevents stale state overwrites. |
| Admin edits group membership | Concurrent external update | Reconciliation respects ownership/policy. |
| Reconciliation runs twice | Duplicate repair | Repair is idempotent; no repeated side effects. |

### 17.2. Testing Compensation

For each side effect, verify:

- Compensation touches only resources created or owned by the current operation.
- Repeating compensation causes no new business errors.
- If compensation fails, state is persisted for retry.
- If the resource was modified by another actor, workflow transitions to manual review.
- Audits clearly link the original action and compensating action.

### 17.3. Testing Reconciliation

Seed test cases:

- Workflow completed, yet LDAP entry is missing.
- LDAP entry exists, yet no workflow record exists.
- Missing or extra group memberships.
- Entry carries a different operation ID.
- Entry has not yet replicated to the read endpoint.
- ACL hides some entries from search results.

Run audit-only first and verify the mismatch report. Then run auto-repair against a test directory to confirm accurate and repeatable repairs.

## 18. Operations and Observability

Distributed workflows require metrics per operation and per step:

| Metric | Meaning |
| --- | --- |
| Workflow count by state | How many requests are pending/completed/compensating. |
| Oldest pending age | How long the oldest pending workflow has waited. |
| Step latency | How long LDAP, identity, mailbox, or publish calls take. |
| Retry count | Which step frequently hits transient errors. |
| Compensation failures | How many compensating actions remain unfinished. |
| Reconciliation mismatch count | Drift counts categorized by type. |
| Auto-repair success/failure | Effectiveness and safety of automated repairs. |
| Replication lag | Delay between writer and read replica if exposed by server. |
| Outbox backlog | Events waiting to be published. |

Base alerts on SLAs and trends:

- Workflows pending beyond deadline.
- Repeated compensation failures.
- Continuously growing outbox backlog.
- Abnormal mismatch spikes detected by reconciliation.
- LDAP error rate or latency exceeding thresholds.
- Replication lag breaking read-after-write SLAs.

Do not count total errors alone. Provide a dashboard with drill-down by operation ID so operators can trace a workflow end to end.

## 19. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Wrapping LDAP and REST in `@Transactional` expecting joint rollback | Entry or external account is left behind. | Use sagas and compensation; transactions cover only local resources. |
| Retrying POST/create without idempotency | Creates duplicate accounts or duplicate side effects. | Operation ID, lookup before retry, and idempotent adapters. |
| Deleting LDAP entry immediately when any later step fails | May delete pre-existing or actively used entries. | Check ownership; prefer quarantine/disable. |
| Marking workflow complete right after HTTP 202 | Consumers mistakenly assume provisioning is ready. | Explicitly distinguish accepted/provisioned/verified states. |
| Treating timeouts as definite failures | Recreates resources already created by the server. | Read actual state after ambiguous outcomes. |
| Not persisting durable workflow state | Crashes lose progress and prevent resuming. | Workflow store, checkpoints, and outbox. |
| Reconciliation auto-deletes entries missing from HR | Accidentally deletes entries due to ACL, search scope, or replication. | Audit-only mode, authoritative sources, ownership, and manual review. |
| Replacing entire group membership | Loses concurrent updates from other writers. | Add/remove individual values or use concurrency control. |
| Running jobs on every instance without claims | Multiple workers mutate the same entry concurrently. | Distributed locks, leases, or optimistic versions. |
| Ignoring replica lag | Triggers false mismatches or wrong compensation. | Read authoritative endpoints and track convergence states. |

## 20. Practice Exercises

**Exercise 1.** A service created an LDAP entry, then called the identity provider, and the request timed out. Should it delete the LDAP entry immediately?

**Answer:** No. A timeout does not prove the identity provider failed to create the account. First query status using the idempotency key; only if you confirm the workflow cannot proceed should you run compensation per ownership and policy.

**Exercise 2.** Why does Spring `@Transactional` fail to roll back an LDAP entry when a database transaction rolls back?

**Answer:** A standard transaction manager manages only enlisted resources such as JDBC. `LdapTemplate` and REST services do not automatically participate in that transaction.

**Exercise 3.** A workflow crashes after LDAP create succeeds but before saving the `DIRECTORY_PENDING` state. How can it resume safely?

**Answer:** Search for the entry by business key/operation ID, verify ownership, and treat the step as succeeded if the entry matches; do not create a new one merely because the workflow state was not updated yet.

**Exercise 4.** When mailbox provisioning fails permanently, what compensations might earlier steps perform?

**Answer:** Disable the identity account, keep the LDAP entry pending/quarantined or delete it only if workflow-owned and allowed by policy; persist each compensation state for retries.

**Exercise 5.** Why should DN not be used as the sole business key in a workflow?

**Answer:** DNs can change when entries are renamed or moved. Use an immutable employee/identity ID to join data, while treating the DN as the current address for LDAP operations.

**Exercise 6.** What bug does the transactional outbox solve?

**Answer:** It writes business state and the event to publish inside the same database transaction, preventing cases where the DB commits without saving the event or an event publishes before a DB rollback. Publishers/consumers still must handle duplicate delivery.

**Exercise 7.** An LDAP replica does not yet show an entry just created on the writer. Should reconciliation create the entry again?

**Answer:** Not immediately. Check endpoints, ACLs, and replication lag; read from the writer or wait for convergence before concluding the entry is missing.

**Exercise 8.** Two workers both read group membership and then replace the entire value set. What is the risk?

**Answer:** The later writer can overwrite the earlier writer's update. Use value-level add/remove, serialize per group, or use compare-and-set/Assertion Control if supported by the server.

## 21. Pre-Deployment Design Checklist

### Workflow

- [ ] Has a unique operation ID and stable business key.
- [ ] Has a state machine and per-step status tracking.
- [ ] Workflow state is persisted durably.
- [ ] Uses leases/optimistic locking to prevent duplicate worker execution.
- [ ] Never holds local DB transactions open across multi-system calls.

### Integration

- [ ] Each adapter has an idempotency strategy.
- [ ] Timeouts are handled as uncertain outcomes where appropriate.
- [ ] Retries have backoff, jitter, limits, and error classification.
- [ ] Outbox/inbox is used when reliable event publishing is needed.
- [ ] Systems have a clear source of truth for every field.

### Compensation

- [ ] Compensation is defined for every side effect.
- [ ] Ownership is verified before disabling/deleting/removing.
- [ ] Compensation is idempotent and has its own retries.
- [ ] Manual review exists for conflicts or non-automatable compensation.
- [ ] Audit trail and proper operational permissions are in place.

### Reconciliation

- [ ] Supports audit-only mode and mismatch reports.
- [ ] Uses paging, checkpoints, rate limits, and attribute projections.
- [ ] Repairs apply only when source of truth and ownership are unambiguous.
- [ ] Handles ACLs, referrals, and replica lag.
- [ ] Jobs re-run safely and expose metrics/alerts.

### Testing

- [ ] Simulates crashes after side effects.
- [ ] Simulates timeouts and lost responses.
- [ ] Simulates duplicate commands/events.
- [ ] Simulates failed compensation.
- [ ] Simulates concurrent updates and replication lag.
- [ ] Runs reconciliation multiple times to verify idempotency.

## 22. Key Takeaways

- No standard `@Transactional` automatically turns LDAP, SQL, REST, and a message broker into one shared ACID transaction.
- **Sagas** coordinate steps; **compensation** executes compensating business actions; **reconciliation** detects and repairs lingering drift.
- Persist operation IDs, workflow states, and checkpoints durably to resume cleanly after crashes.
- Design every side effect to be idempotent; verify timeouts by reading actual state before retrying.
- Compensation must verify ownership, preferring disable/quarantine when deletion risks data loss.
- Transactional outbox/inbox handles dual-writes and duplicate message delivery; consumers still need deduplication.
- Designate authoritative sources per field and use immutable identity keys rather than relying solely on DNs.
- Reconciliation should support audit-only mode, paging, rate limits, checkpoints, and clear repair rules.
- Guard concurrency with leases/versions; use LDAP Assertion Control only when supported by the server.
- Replication can lag; never conclude data is lost solely because one replica has not seen the change yet.

## References

- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511.html): LDAP operations, Modify requests, and the protocol.
- [RFC 5805 — LDAP Transactions](https://www.rfc-editor.org/rfc/rfc5805.html): optional LDAP transaction extension and transaction scope.
- [RFC 4528 — LDAP Assertion Control](https://www.rfc-editor.org/rfc/rfc4528.html): assertion conditions prior to executing LDAP operations.
- [Spring LDAP — LdapTemplate](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html): API for directory access, lookup, and modification.
- [Spring Data LDAP — Reference](https://docs.spring.io/spring-ldap/reference/repositories.html): repository abstraction and LDAP entity mapping.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction management in Spring and transaction manager boundaries.
- [Microservices.io — Saga pattern](https://microservices.io/patterns/data/saga.html): coordinating multi-step workflows across local transactions and compensation.
- [Microservices.io — Transactional Outbox](https://microservices.io/patterns/data/transactional-outbox.html): persisting events alongside business transactions and publishing asynchronously.
