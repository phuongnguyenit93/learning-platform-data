# Integrity

## 1. What does Integrity protect?

A system can keep data confidential yet still cause harm if data is modified without authorization, partially written, or transitioned into an invalid state. Altered inventory counts, an unapproved request marked as completed, or a backup missing transactions are all integrity problems.

**Integrity** is the objective of protecting data and system state against unauthorized modification or destruction, while maintaining the correctness, completeness, and consistency properties defined by the system.

This scope includes both intentional actions and errors: privilege abuse by users, programming bugs, concurrency handling issues, retried jobs, misconfigurations, or incomplete data restores.

In a security requirements specification, the statement "data must have integrity" must be translated into verifiable conditions:

- Who is allowed to create, edit, approve, delete, or restore data?
- Which fields may change in each state?
- Which business rules must always hold true?
- Must a group of changes complete together?
- When duplicate requests or concurrent updates occur, what must the outcome be?
- How are discrepancies detected and how is a recoverable state determined?

After this lesson, learners can analyze integrity objectives by asset, write invariant rules, link risks to requirements, and select appropriate verification evidence.

## 2. Placing integrity in the context of security objectives

### 2.1. Relationship with confidentiality and availability

| Objective | Key question | Example with an equipment issuance request |
|---|---|---|
| Confidentiality | Who is allowed to know or read the information? | People outside the organization cannot read request details |
| Integrity | Who is allowed to modify, and which changes are valid? | Only authorized approvers may approve; quantities and states cannot be altered outside the workflow |
| Availability | Are functions and data usable when needed? | Warehouse staff can process requests within the agreed service hours |

A single incident can affect multiple objectives. Unauthorized deletion of vouchers breaks integrity and can make data unavailable. Modifying access permissions can unauthorizedly alter policy, subsequently leading to data exposure.

Categorization helps formulate questions; when writing requirements, the full practical impact must still be tracked.

### 2.2. Integrity does not automatically prove truth outside the system

A record may remain unaltered since entry yet still be wrong from the start. For example, a staff member enters "20 devices remaining" when the actual warehouse only has 15.

Integrity protection must be combined with source verification, reconciliation, and business validation processes if the goal is to accurately reflect the real world. Signatures or checksums can help verify that content remained intact or was created with a given key; they do not by themselves verify physical stock counts.

### 2.3. Permitted changes must still follow rules

Just because an administrator has permission to edit data does not mean every change they make is valid. If the system requires that the requester cannot self-approve, normal administrative permissions should not inadvertently bypass that rule.

Special cases require explicit scope, authority, workflow, and audit trail. The objective is to clearly describe which changes are allowed, by whom, and under what conditions.

## 3. Layers to consider when specifying integrity

### 3.1. Data content

Data must have valid types, structures, value domains, and relationships. For example, issuance quantity must be a positive integer; the device must exist and belong to the organization being processed.

Structural validation is one part of integrity. A well-typed value can still exceed authorization or violate business rules.

### 3.2. State and business workflow

A request may only pass through permitted state transitions. It must not be possible to invoke the issuance operation directly to bypass approval.

Approved content must be bound to a specific version. If the device or quantity is changed after approval while retaining the old approval, the approval decision loses its meaning.

### 3.3. Transactions and concurrent updates

Related changes may need to complete together. When issuing equipment, decrementing inventory, creating a voucher, and changing state must adhere to the specified consistency model.

Two concurrently running requests must not lose each other's updates or both consume inventory sufficient for only one issuance.

### 3.4. Origin, ordering, and freshness

The system needs to know who created a change, which source supplied the data, and whether the information is still valid.

A valid message may be replayed. An older version of data may be submitted to overwrite newer changes. These scenarios require appropriate state, version, and duplicate handling controls.

### 3.5. Code, configuration, and evidence

Data protection rules can be bypassed if code or configuration is modified without authorization. Logs and backups are also assets requiring integrity protection because they support detection, investigation, and recovery.

Therefore, requirements scope may include released code, permission configurations, reference data, audit history, and recovery data.

## 4. Starting with assets and invariant rules

### 4.1. What is an invariant rule?

An **invariant** is a condition that must always hold true at defined observation points of the system.

Examples:

- Each request belongs to exactly one organization.
- The requester is not simultaneously the approver of that request.
- Inventory is non-negative after a completed issuance transaction.
- A request has at most one successful issuance voucher within the example's business scope.
- Issued content must match the approved version.

Timing and scope must be stated clearly. Within a multi-step database transaction, uncommitted intermediate states may not yet satisfy all relationships; other transactions must not observe or use that state in ways that violate consistency policy.

### 4.2. Separating objectives, requirements, design, and verification

| Component | Example |
|---|---|
| Objective | Ensure issuance requests are only fulfilled with valid content and authority |
| Risk | Requester edits quantity after approval |
| Requirement | After submission for approval, device and quantity fields must be protected according to version policy |
| Design | Freeze the submitted version; approval references that version |
| Acceptance criteria | Request to modify quantity after approval is rejected and leaves data unchanged |
| Evidence | API test results, inspection of update paths, and related permission configuration |

Choosing a transaction technology or verification algorithm does not replace stating the requirement. The team must know the desired behavior before choosing how to implement it.

## 5. End-to-end example: equipment issuance request

### 5.1. Context and assumptions

A system allows multiple organizations to manage equipment issuance requests from a warehouse. Roles include requester, approver, and warehouse staff.

The example selects the following rules:

1. Each request belongs to one organization and references devices within that organization's scope.
2. Requested quantity is a positive integer.
3. The requester may edit content while the request is in draft state.
4. Upon submission for approval, content is frozen; to make changes, the request must be terminated per workflow and a new request created.
5. The approver must have permission and be different from the requester.
6. Only approved requests may be issued.
7. Partial issuance or negative stock issuance is not permitted in this model.
8. One successful issuance creates one voucher and decrements inventory exactly once.

These rules serve the example. Products supporting reservations, multi-part issuance, or post-approval adjustments will need a different state model and invariants.

### 5.2. State model

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: Requester submits for approval
    DRAFT --> CANCELLED: Requester cancels
    SUBMITTED --> APPROVED: Authorized user approves
    SUBMITTED --> REJECTED: Authorized user rejects
    SUBMITTED --> CANCELLED: Requester cancels
    APPROVED --> ISSUED: Warehouse staff issues
    ISSUED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

State names:

- DRAFT: draft.
- SUBMITTED: submitted for approval.
- APPROVED: approved.
- ISSUED: issued.
- REJECTED: rejected.
- CANCELLED: cancelled.

Every operation also requires checking permissions and owning organization. Having an edge on the diagram does not mean any user is allowed to perform that state transition.

### 5.3. Conditions that must always hold true

```text
Request's organization = organization authorized to process the resource.

Requested quantity is an integer and greater than 0.

If approved:
    approver differs from requester;
    approval decision is bound to the submitted content version.

If issued:
    the request was previously approved;
    issued content matches approved content;
    there is exactly one successful issuance voucher;
    inventory was decremented by the exact corresponding quantity;
    post-transaction inventory is non-negative.
```

If the warehouse lacks sufficient stock, the issuance operation must fail according to the agreed error contract. The request must never hold the issued state while inventory or vouchers have not been updated accordingly.

## 6. Turning threat models into integrity requirements

| Scenario | Consequence | Required group of requirements |
|---|---|---|
| Modifying organization or request ID in API | Altering another organization's data | Authentication, resource authorization, and organization context |
| Sending extra state or approver fields | Bypassing business workflow | Updatable field restriction and state machine |
| Modifying quantity after approval | Issuing content different from what was approved | Content freezing, version binding, and approval decision |
| Two staff acting simultaneously on one request | Overwrite or duplicate issuance | Concurrency control and business invariants |
| Resending after lost response | Inventory deducted multiple times | Idempotency handling and uniqueness constraints |
| Failure between inventory update and state update | Related data becomes inconsistent | Atomic transaction or specified consistency mechanism |
| Modifying audit history | Hiding who changed what | Write, edit, delete permission protection and discrepancy detection |
| Restoring inconsistent backup copies | States, vouchers, and inventory mismatch | Verified recovery and reconciliation |

Each risk must be assessed by impact and occurrence conditions. Critical requirements must have owners, priorities, and corresponding evidence prior to release decisions.

## 7. Writing specific, measurable, and verifiable requirements

### 7.1. Identity and modification permissions

**INT-AUTHZ-01:** The server must only allow request modifications when an authenticated identity has permission to perform the action on a resource belonging to the correct organization. Requester identity is established from trusted context, not taken directly from client-asserted fields.

**Acceptance criteria:**

- Unauthenticated users cannot modify protected data.
- A user with permissions at A cannot edit, approve, or issue requests belonging to B.
- Requesters cannot self-approve their own requests.
- Sending approver, requester, or out-of-scope organization fields does not modify those attributes.

**Evidence:** role, action, organization, and state matrix; testing both permitted and denied cases.

**Owner:** issuance service team and authorization policy team.

### 7.2. Content and state transitions

**INT-WF-01:** The system must only permit specified state transitions. Device and quantity content may only be edited in DRAFT. The approval decision must reference the submitted content version.

**Acceptance criteria:**

- Calling issue directly on DRAFT or SUBMITTED is rejected.
- Editing quantity after SUBMITTED leaves content unchanged.
- Approval cannot be attached to a version different from the version under review.
- In-scope standard, administrative, and background update paths all preserve the corresponding invariants.

**Evidence:** state transition tests and inspection of all relevant write paths.

**Owner:** business team and service development team.

### 7.3. Validating values and data relationships

**INT-DATA-01:** The server must validate types, value domains, and referential relationships of written data. Only fields permitted for the current action may be updated.

**Acceptance criteria:**

- Quantities of 0, negative, non-integer, or exceeding published limits are rejected.
- Non-existent devices or devices outside the organization's scope are not accepted.
- Server-managed fields such as state, version, and approval timestamp are not updated through content-editing operations.
- Invalid requests leave no partial business changes.

**Evidence:** boundary value tests, data relationship checks, and tests sending extra out-of-contract fields.

**Owner:** API team and data model management team.

Specific quantity limits must be agreed upon in the product specification. Phrases like "not too large" are insufficient for teams to build consistent behavior.

### 7.4. Concurrent updates and atomicity

**INT-TX-01:** For the example's transactional storage model, updating state, decrementing inventory, creating the voucher, and writing the durable audit record must commit together or no business changes may commit.

Update requests must specify the expected version. An operation using a stale version must not silently overwrite completed changes.

**Acceptance criteria:**

- Two concurrent update requests for the same version do not both succeed in overwriting outside policy.
- Two issuance operations cannot cause negative inventory.
- Failure before commit leaves no isolated issued state, voucher, or inventory changes.
- Success is reported only after the transaction has committed per contract.

**Evidence:** concurrency tests, controlled fault injection, and post-transaction data inspection.

**Owner:** service development team and storage team.

Systems storing data across multiple independent services must specify coordination, intermediate states, retries, and compensation. A local transaction cannot be implicitly extended into an atomicity guarantee across an entire distributed system.

### 7.5. Idempotent handling of repeated requests

**INT-RETRY-01:** A repeated request within the same idempotency key scope and with the same payload must return the established result or in-progress status per contract, without creating another voucher or decrementing inventory again.

In the example, the team chooses to retain idempotency results for at least 24 hours. Keys must have explicit scope, bound to the appropriate organization, action, and resource.

**Acceptance criteria:**

- Resending after the transaction committed when the response was lost creates no new issuance.
- Reusing a key with different content returns a conflict error per contract.
- Sending the same key concurrently does not produce two business outcomes.
- Using a new key or waiting for the old key to expire still cannot bypass the "each request is issued at most once" rule.

**Evidence:** resend, lost-response, duplicate-key, and concurrency tests.

**Owner:** API team and transaction processing team.

The 24-hour period is only an example. Interface-level idempotency and business invariants complement each other; key expiration must not remove protection enforced by terminal state.

### 7.6. Logging and change evidence

**INT-LOG-01:** Every successful business change must have a durable audit record linked to the transaction, including event ID, principal, organization, action, resource, relevant version, timestamp, and outcome within permitted logging scope.

Permissions to edit or delete history must be restricted. Denied operations must be recorded according to separate monitoring policy. Do not log passwords, tokens, or access secrets.

**Acceptance criteria:**

- It is possible to determine who submitted, approved, and issued a request.
- No successful transaction exists without a mandatory durable audit record within the specified scope.
- The event-writing account does not itself hold arbitrary permission to edit history if prohibited by policy.
- When central log delivery fails, committed local records are not lost and are handled according to forwarding policy.
- Repeatedly forwarded events are identified by event ID to avoid misinterpreting operation counts.

**Evidence:** transaction checks, access permission checks, sample events, and log channel interruption tests.

**Owner:** service team and audit operations team.

### 7.7. Recovery preserving data relationships

**INT-REC-01:** The recovery process must verify relationships among requests, vouchers, inventory, and event history before bringing the system back into service. Backup and recovery scope must include required data, keys, and configurations.

**Acceptance criteria:**

- After recovery, issued requests and corresponding vouchers satisfy the chosen rules.
- Reprocessing events or backlogged jobs does not decrement inventory a second time.
- Backup integrity verification and appropriate recovery point selection are performed.
- Discrepancies with physical warehouse operations are identified and reconciled per procedure.
- Drill results record recovered scope, discrepancies, and operational targets achieved.

**Evidence:** drill reports, reconciliation queries, backup check results, and discrepancy resolution records.

**Owner:** operations team together with warehouse business owner.

## 8. Selecting mechanisms by risk type

### 8.1. Authentication and authorization protect modification rights

Authentication identifies the principal according to the chosen mechanism. Authorization determines which data a principal may change and through which action.

Checks must be enforced on the side with permission to write data. Hiding an approval button in the UI does not stop a direct API request. Service accounts and operational tools also require clear permission scopes.

### 8.2. Input validation and data constraints

Input validation helps detect invalid data before processing. Constraints at the storage layer can further protect invariants they can express, such as referential integrity, uniqueness, or value conditions.

Field assignment from input data must be controlled. If an API copies all user-sent fields into the storage object, users can manipulate server-managed state or identity.

### 8.3. Transactions, locks, and version control

Transactions support atomicity within the scope guaranteed by the storage mechanism. Locks or conditional updates help coordinate concurrent operations.

For example, version control must be bound to an appropriately atomic write operation. Reading a version, comparing in the application, and then performing an unconditional write can let another update slip in between.

Inventory constraints must also withstand two concurrent issuance requests; checking the balance once before the transaction is insufficient.

### 8.4. Hash, MAC, and digital signatures

| Mechanism | What can it support? | Limitations to understand |
|---|---|---|
| Hash function | Comparing content against a trusted reference value | If the modifier can also alter the reference value, comparison no longer provides independent assurance |
| Message Authentication Code — MAC | Verifying integrity and origin under a shared-secret-key model | Any party possessing the key can generate a valid code; keys must be protected and distributed properly |
| Digital signature | Verifying content bound to a signing key using an appropriate verification key | Requires establishing key trust, signing scope, and validity policy |

These mechanisms protect different assertions. An authenticated message can still carry an unauthorized action or incorrect business data.

When using MACs or signatures, the design must fully specify protected content, data representation, intended recipient, validity, and replay prevention if needed. Uncovered parts can be altered while verification still succeeds.

A signature confirms association with the signing key under established assumptions. Attributing responsibility to an individual or concluding business truth requires additional key management, identity, and related processes.

### 8.5. Transport and storage encryption

Transport encryption can help protect data between endpoints according to the chosen mechanism. It does not prevent an authenticated user from submitting an invalid quantity or a server with write permissions from creating invalid data.

Protection mechanisms at rest must be evaluated regarding content authentication, access permissions, and key management. Simply saying "it is encrypted" does not answer who can modify data or how the system detects modification.

## 9. Illustrating an issuance operation

Assume business data, vouchers, idempotency records, and durable event records all reside within the same transaction scope. Pseudocode illustrates the design intent:

```text
principal = verify_identity(request)
command = validate_contract_and_allowed_fields(request)

BEGIN TRANSACTION

    establish_resource_permission(principal, command)

    check_or_acquire_idempotency_key(
        organization, action, resource, key, payload_fingerprint
    )
    if matching_result_exists:
        finish_per_contract_and_return_previous_result
    if same_key_different_content:
        abort_transaction_and_report_conflict

    req = read_and_lock_request_within_correct_organization()
    verify_expected_version(req, command)
    request_must_be_in_APPROVED_state()
    content_must_match_approved_version()

    inventory = read_and_lock_related_inventory_record()
    verify_sufficient_inventory()

    decrement_inventory()
    create_voucher_with_single_issuance_constraint()
    transition_state_to_ISSUED_and_increment_version()
    write_durable_audit_event()
    save_idempotency_result()

COMMIT
return_committed_result()

If error before COMMIT:
    ROLLBACK and handle per error contract
```

The actual design must choose how to hold idempotency locks, data locking order, and conflict handling appropriate to the storage mechanism. All paths updating the same data must adhere to the chosen guarantees.

Do not hold a data transaction open just to wait for an external logging system to finish. One option is writing the event or a pending-forwarding record within the same transaction, then sending it externally after commit. In that case, retries, duplicate detection, and backlog detection must be specified.

If the response is lost after commit, the user may not know whether the operation succeeded. The system must look up the result per contract rather than blindly repeating the business side effect.

## 10. Verifying integrity with concrete scenarios

| Test scenario | What to observe |
|---|---|
| User A edits request belonging to B | No change to B's data |
| Requester self-approves | Rejected and state remains unchanged |
| Sending extra state or approver fields | Server-managed fields are not altered without authorization |
| Editing quantity after submission for approval | Frozen content remains unchanged |
| Issuing from an unapproved state | No voucher or inventory change |
| Two updates using the same version | Newer data is not silently overwritten |
| Two issuances competing for the same stock | Only eligible transactions succeed; inventory is non-negative |
| Resending after lost success response | Appropriate result returned, no second side effect created |
| Same idempotency key with different content | Conflict per contract, prior result unaltered |
| Error after decrementing stock but before commit | No partial business changes remain |
| Central log channel interrupted | Durable event record persists and is forwarded per policy |
| Restoring then re-running backlogged jobs | No duplicate issuance occurs; data relationships are verified |

Valid flow tests must also be included. A system that rejects all changes can avoid many discrepancies but fails to provide required functionality.

For concurrency testing, actually create overlapping operations per scenario. Running two requests sequentially does not prove contention controls work.

For transaction testing, observe both the response and post-error data. A correct error message is insufficient if inventory was already altered.

## 11. Logging, reconciliation, and discrepancy detection

### 11.1. History must be sufficient to explain changes

An audit event may record:

```text
event_id
event_type
actor_id
organization_id
request_id
previous_version
new_version
previous_state
new_state
result
occurred_at
correlation_id
```

The field list must be tailored to investigative purposes and data protection requirements. It is unnecessary to copy all sensitive content into logs to achieve traceability.

Event data must be written in an appropriate structure, preventing inputs from forging fake events in storage or display. Read, write, edit, and delete permissions must also be controlled.

### 11.2. Tamper detection needs an appropriate independent anchor

A hash chain can help detect alterations if reference points and management permissions are properly protected. If the same principal can edit all logs and all related verification values, detection capability is limited.

Therefore, the design may require permission separation, checkpoint protection, or appropriate retention mechanisms. Each choice must be accompanied by a threat model and concrete verification methods.

### 11.3. Reconciliation complements preventive controls

Periodic reconciliation can detect:

- Issued requests missing vouchers.
- Duplicate vouchers for the same request.
- Inventory or total deltas violating defined relationships.
- Committed events not forwarded beyond a threshold.
- Physical operations not yet reflected in data or vice versa.

Discrepancies need an assigned recipient and resolution workflow. Do not automatically overwrite data just to clear errors in reconciliation reports; first determine the authoritative source and preserve evidence.

## 12. Recovering when integrity has been compromised

An integrity incident may be detected late, after multiple backups already contain corrupted data. The newest backup may not be an appropriate restore point.

The procedure must clarify:

1. Scope of affected assets, transactions, and time window.
2. How to stop ongoing changes from further corrupting data.
3. Sources of evidence preserved for investigation.
4. Basis for selecting the restore point or data remediation plan.
5. How to reconcile transactions after the restore point.
6. How to handle jobs and events that might be replayed.
7. How to confirm correctness before resuming service.

Two operational objectives are commonly involved:

- **RPO:** acceptable data loss limit, usually expressed as a time interval.
- **RTO:** target time to restore service to an agreed operational level, with clear measurement milestones.

The integrity objective adds the question: is the restored data correct and complete according to defined rules? Meeting the recovery time while serving corrupted data still fails this objective.

With equipment issuance, physical actions in the real world do not automatically reverse when a database rolls back in time. The team must reconcile vouchers, warehouse activity, and post-restore-point changes before resuming issuance.

## 13. Linking requirements to architecture and the development lifecycle

### 13.1. Illustrative traceability table

| Risk | Requirement | Enforcement point | Evidence |
|---|---|---|---|
| Cross-organization data modification | INT-AUTHZ-01 | API, policy layer, and data write path | Permission matrix and resource tests |
| Issuing content different from approved content | INT-WF-01 | State model and content versioning | Freeze and state transition tests |
| Partial writes or inventory contention | INT-TX-01 | Transaction boundary and concurrency mechanism | Fault injection and overlapping operation tests |
| Duplicate issuance after retry | INT-RETRY-01 | API contract, idempotency records, and business constraints | Lost-response, duplicate-key, and terminal-state tests |
| Concealing changes | INT-LOG-01 | Event records, permissions, and forwarding path | Event, configuration, and interruption checks |
| Inconsistent data recovery | INT-REC-01 | Recovery procedure and reconciliation | Drills and data relationship reports |

### 13.2. Protecting what enforces the rules

If unauthorized actors modify code, permission configurations, or reference data, invariants can be bypassed. Integrity requirements must consider:

- Permissions to modify code and release.
- Build provenance and traceability back to code versions.
- Change processes for configurations affecting permissions or transactions.
- Permissions of service accounts and maintenance tools.
- Validation of bulk data imports and data migration scripts.

A maintenance job bypassing rules can cause discrepancies just like an API path. Privileged paths must be managed with clear scope and procedures.

### 13.3. When must requirements be revisited?

Impact must be assessed when adding partial issuance, changing approval models, opening integration APIs, splitting databases, adding queues, or changing recovery methods.

Each change can alter invariants, transaction boundaries, idempotency conditions, and required evidence. Test results must be tied to the applicable code version, configuration, data model, and policy.

## 14. Common mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Writing only "data must have integrity" | Cannot determine passing criteria | Specify principal, action, state, invariants, and evidence |
| Validating input only in the UI | Direct requests or background jobs bypass controls | Enforce at trusted write paths and appropriate storage layers |
| Equating login with edit permission | Valid users edit out-of-scope resources | Check action against resource and organization |
| Assuming hashes always prove origin | Modifier alters both data and reference value | Define trust model and protect verification anchors |
| Using encryption instead of business rules | Invalid data is still sent over protected channels | Combine channel protection, permissions, and invariants |
| Checking version then writing unconditionally | Lost updates under contention | Bind version condition to a write mechanism with appropriate guarantees |
| Preventing duplicates only with expiring keys | New or expired keys cause a second side effect | Enforce business invariants and terminal states |
| Testing only backup creation | Unknown whether data restores properly | Conduct drills, reconcile relationships, and handle replay |
| Fixing incident data without keeping evidence | Difficult to determine root cause and impact scope | Preserve evidence, establish authoritative source, and record corrections |

## 15. Practice exercise

A system allows staff to submit service configuration change requests. An authorized approver reviews the content, and a background job then applies the configuration. Requests can be resent when the user loses connection.

Perform the following:

1. List the assets requiring integrity protection, including content, state, configuration version, and history.
2. Write at least five invariant rules, explicitly stating timing and applicable scope.
3. Describe the risks: post-approval edits, self-approval, applying stale versions, duplicate execution, and mid-step failures.
4. Write requirements for modification permissions, versioning, concurrency, logging, and recovery.
5. Select acceptance criteria for each requirement, including valid and denied cases.
6. Specify the evidence needed before release and one change that would require regenerating previous evidence.
7. Explain which assertions hashes or signatures can protect and which parts still require business validation.

A specification reaches a usable level when developers know which rules to uphold, testers know what to observe, and operators know how to detect, trace, and recover when discrepancies appear.
