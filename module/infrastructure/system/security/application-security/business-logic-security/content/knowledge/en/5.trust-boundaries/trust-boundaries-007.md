# Administrator control boundary

## 1. Administrative privileges can alter the very conditions of decision-making

In the **Trust Boundaries** chapter of the **Business Logic Security** module, the administrator control boundary is where privileged tools, accounts, or tasks act upon data, configurations, and business decisions.

A system may tightly validate customer APIs while still allowing:

- Support staff to mark an order's status as paid.
- Someone editing configuration to raise the refund threshold and bypass an approval tier.
- A data-fix job to directly credit a balance without a ledger entry.
- An operator to replay a task under a new ID, creating an extra financial effect.
- A customer impersonation session to inherit all administrative privileges.
- A batch tool to write data for tenants outside its assigned scope.

These actions cross a higher-trust boundary, yet still require preconditions and evidence. Administrative privileges must be understood as sets of specific permissions, not an exemption from every business invariant.

After this lesson, you should be able to:

- Identify paths from the control plane into business state and entitlements.
- Separate technical operations, business decision rights, and policy modification rights.
- Bind approvals to exact content, tenant, and change version.
- Protect administrative operations against context spoofing, concurrency, retries, and asynchronous processing.
- Design tests proving that privilege does not become a way to bypass rules.

## 2. Where does this boundary lie?

The **control plane** consists of components governing how the system operates: admin portals, internal APIs, CLI tools, data-repair jobs, configurations, feature flags, and operational workflows.

The **business plane** is where decisions affect orders, money, inventory, access rights, or subject data.

Both planes may share a single application or database. The boundary still exists in terms of authority, even without a separate network link.

~~~mermaid
flowchart LR
    subgraph CONTROL[Control plane]
        ADMIN[Admin portal and APIs]
        OPS[CLI and operational jobs]
        CONFIG[Policies and configuration]
    end
    subgraph GUARD[Control boundary]
        AUTH[Actor and scope]
        APPROVAL[Decision with approved content]
        RULES[Invariants and execution conditions]
        AUTH --> APPROVAL
        APPROVAL --> RULES
    end
    subgraph BUSINESS[Business plane]
        DATA[State and business ledger]
        EFFECT[External effects]
    end
    ADMIN --> AUTH
    OPS --> AUTH
    CONFIG --> AUTH
    RULES --> DATA
    DATA --> EFFECT
~~~

A feature flag like "skip refund approval requirement" might not directly transfer money. It still alters authority to create financial effects. Therefore, control rigor must be based on **the impact it can produce**, not merely whether the operation updates a configuration table or a transaction table.

### 2.1. Commonly overlooked boundary bypass paths

| Entry path | Possible impact | Question to answer |
| --- | --- | --- |
| Admin API | Approve, cancel, refund, or adjust | Who has authority over the specific object and value? |
| Feature flags, policy tables | Skip a step or expand entitlements | Who may change entitlement rules and who must approve? |
| Support tools | Act on behalf of customers | Who actually initiated, whom are they representing, and what may they do? |
| Data-fix scripts | Bypass the business layer | Do invariants, history, and related ledgers remain valid? |
| Replay or backfill jobs | Re-execute old effects | Rebuilding a projection or creating real extra entitlements? |
| Batch imports | Create or edit many objects | Where are tenant scope and row-level permissions checked? |
| Database connections | Directly edit authoritative data | How are write privileges bounded and where is the evidence? |

An "internal-only" API still must authenticate callers and verify permissions. An internal network or a header containing "admin" does not prove authority.

### 2.2. Distinguish technical operations from business decisions

Someone authorized to restart a worker is not implicitly authorized to issue refunds. Someone allowed to view payment status is not implicitly allowed to alter payment outcomes. Someone investigating a discrepancy does not automatically have authority to reset a balance to match a report.

Illustrative role separation:

| Role or capability | May be permitted | Does not automatically entail |
| --- | --- | --- |
| Customer support | View assigned records, create adjustment proposals | Self-approving own proposals |
| Business manager | Approve within assigned limit and scope | Editing limits to expand own authority |
| Policy administrator | Author new policy versions | Skipping approval on that version themselves |
| System operations | Start, stop, or observe jobs | Creating new financial commands outside workflow |
| Data administrator | Perform approved repairs | Editing or deleting history to hide effects |
| Audit or reconciliation | Read evidence within needed scope | Altering decisions or source vouchers |

Role names may vary across organizations. What matters is that permissions can be expressed by action, object, value, and relationship.

## 3. Identifying the administrative actor and effective scope

A trusted admin context may need:

~~~text
identity of the person actually acting
internal account
verified session or credential
permitted tenant and scope
current capabilities
delegation relationship if any
temporary grant reference or step-up confirmation
operation source and purpose
~~~

Facts must be constructed or verified at a controlled boundary. Do not accept verbatim from JSON fields such as `isAdmin`, `approvedBy`, `scope=ALL_TENANTS`, or `skipValidation=true`.

A tenant in the request may be the target the admin wants to affect. The server must match it against current scope and the approved decision's scope. Do not treat selecting a tenant in the UI as proof of permission.

### 3.1. Powerful privileges need explicit usage conditions

Some operations may require:

- Time-bounded authority.
- Fresher authentication or step-up confirmation per policy.
- Work-ticket reference or structured reason.
- Caps on amount, record count, or tenant count.
- Independent approval prior to execution.

Those conditions must be checked by the server and bound to the action. A frontend-sent `recentlyVerified=true` flag does not prove confirmation occurred. An arbitrary work-ticket ID also does not grant authority.

Do not use strong authentication as a substitute for authorization or separation of duties. A strongly authenticated account can still intentionally submit out-of-scope requests.

### 3.2. Stale sessions and permission caches

Admin privileges may be revoked or expire while a session remains active. Policy must define which conditions require re-checking at execution time, especially for high-impact actions.

Permission caches need appropriate scope and validity mechanisms. If policy requires immediately blocking new actions after revocation, stale entitlements in a token or cache do not meet that requirement on their own.

At the same time, distinguish a new request from an already validly accepted decision. Whether to continue executing an older decision after the initiator's permissions change must be governed by policy rather than depending randomly on worker timing.

### 3.3. Impersonating or acting on behalf of customers

Support tools may let staff view the UI from the customer's perspective. Designs should keep separate:

~~~text
initiatingActor: support staff
effectiveSubject: supported customer
delegationScope: permitted actions
~~~

Do not lose track of who actually initiated. Do not let an impersonation session inherit all admin privileges into customer endpoints or all customer privileges into privileged endpoints.

It may allow view-only access, or only specific delegated actions. Acting-on-behalf rights must have their own scope and conditions, never inferred from being able to open the customer's screen.

## 4. Running example: changing the refund approval threshold

Consider an illustrative policy for tenant T1:

- Support managers may approve refund requests up to 2,000,000 VND within their assigned scope.
- Larger amounts require finance department approval.
- The proposer must not self-approve.
- Changing authorization thresholds requires independent business approval.
- Published policy versions must have immutable content.

Someone permitted to edit config proposes raising the threshold from 2,000,000 to 20,000,000 VND. This is an authority change, even though the UI shows only a single number box.

If the config endpoint allows writing the new value directly, an 8,000,000 VND refund case can flow through the support manager path without needing finance approval as before.

The boundary violation does not necessarily sit in the refund API. It lies in **turning permission to edit config data into permission to alter business authorization conditions** without control.

### 4.1. Questions that must be answered

- Who may draft changes and for which tenant?
- Who may approve changes of this type and impact level?
- Is the drafter allowed to self-approve?
- Did the approver see the exact final content?
- Which current policy version is the change based on?
- When does the change take effect and who has permission to publish it?
- Will pending decisions use the old version or require re-evaluation?
- Can we trace exactly which version authorized a given refund?

These answers must become server-side invariants and conditions. A comment saying "only admins may edit" is insufficient.

## 5. Invariants for business-impacting administrative actions

Some invariants for the threshold-change example:

~~~text
Actor acts only within currently granted scope.
Approval decision covers the exact content and tenant to publish.
Drafter must not self-approve if policy forbids.
Meaningful content edits invalidate prior approvals.
Base version matches the authoritative version upon application.
One publish decision does not produce multiple unintended changes.
History shows who proposed, who approved, and who executed.
Financial transactions must still preserve budgets and uniqueness.
~~~

Raising an approval threshold does not mean more money can be refunded than is refundable. Altering an authorization policy must not accidentally disable independent financial invariants.

### 5.1. Approvals must have sufficiently specific bindings

A change may be described by:

~~~text
changeRequestId
targetTenant
policyType
basePolicyVersion
candidatePolicySnapshot
changeContentRevision
effectiveTime or validity conditions
requestedBy
approvalDecisionId
~~~

The approval decision must reference this exact content or an equivalent immutable snapshot. If the drafter changes tenant, monetary threshold, effective time, or material conditions after approval, it must be re-evaluated per workflow.

An `approved=true` flag attached to a request ID without binding content easily permits changing the terms after approval.

Hashes can assist in matching content against a trusted reference value. A hash does not prove the approver had authority; someone able to edit both content and hash can construct a matching pair. When using hashes, consistent schemas and canonicalization are required.

### 5.2. Do not let proposals decide their own approval rules

If proposed content contains a field meaning "no approval needed," the system must not use that very field to skip approving the proposal.

Rules governing privilege changes, policy edits, and check bypasses must reside in an appropriately protected governance scope. Modifying those rules also requires a separate workflow with suitable authority.

The goal is to avoid the loop: "permitted to edit policy, therefore can edit policy to grant oneself everything." Do not solve this by inventing a bigger role name if callers can still grant themselves that role via the same weak path.

## 6. State machine for administrative changes

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit exact content and scope
    PENDING_APPROVAL --> APPROVED: Sufficient approvals per control rules
    PENDING_APPROVAL --> REJECTED: Not approved
    PENDING_APPROVAL --> DRAFT: Edit content requiring re-evaluation
    APPROVED --> DRAFT: Edit content and invalidate old approval
    APPROVED --> PUBLISHED: Publish matching binding and base version
    APPROVED --> REVOKED: Revoke per authority
~~~

This diagram illustrates publishing effective at the authoritative policy store. If supporting scheduled activation, partial rollouts, or multi-tier approvals, add corresponding states and conditions.

Each arrow must verify actor, scope, version, and preconditions. Do not accept a target state from the request and assign it directly.

### 6.1. Risk of using a stale base version

Suppose two proposals both start from policy version 12:

- Proposal A changes the threshold.
- Proposal B changes scope conditions and is published first, creating version 13.

If A overwrites the entire policy from the old base, it can erase B's approved change. Therefore, publishing A must detect that the base version no longer matches.

Require updating the proposal and re-approving, or use controlled merging if policy permits. Never auto-merge critical fields and treat old approvals as covering new content.

### 6.2. Rollbacks are also new decisions

Re-publishing old content can restore a dangerous threshold or reopen revoked privileges. Rollback rights should not be a way to bypass workflow.

Create a new version referencing the source and appropriate decision. Never retroactively edit version 12's contents to make history look as if it never changed.

If a change already caused effects like refunds, rolling back configuration does not reverse transferred money. A separate adjustment workflow for actual effects is required if warranted.

## 7. Java illustration: publishing an approved policy

The following code is **architectural skeleton code**, not a standalone runnable application. It illustrates publishing at an authoritative policy store inside a local transaction; it does not claim every service updates instantaneously upon return.

~~~java
record PublishPolicyCommand(
        String changeRequestId,
        long expectedChangeRevision,
        long expectedActivePolicyVersion,
        String idempotencyKey) {}

record PolicyPublicationReceipt(
        String publicationId,
        long policyVersion,
        String status) {}

public PolicyPublicationReceipt publishPolicy(
        AdminActor actor,
        PublishPolicyCommand command) {

    validateCommand(command);

    return transactions.required(() -> {
        var change = changeRequests.lockByTenantAndId(
                actor.activeTenantId(),
                command.changeRequestId());

        permissions.requireCurrentPublishCapability(actor, change.scope());

        var scope = new IdempotencyScope(
                actor.activeTenantId(),
                actor.subjectId(),
                "PUBLISH_POLICY");

        var replay = idempotency.claimOrReplay(
                scope,
                command.idempotencyKey(),
                fingerprints.forPolicyPublication(command));

        if (replay.isPresent()) {
            return replay.get();
        }

        change.requireContentRevision(command.expectedChangeRevision());
        change.requireApprovedAndUnpublished();

        var approval = approvals.loadForChange(change.approvalDecisionId());
        approval.requireValidForExactChange(
                change.approvalBinding(), serverClock.instant());
        separationRules.requireValidParticipants(change, approval);
        publicationGuardrails.requirePermittedCandidate(change, approval);

        var head = activePolicies.lockHead(
                change.tenantId(), change.policyType());

        head.requireVersion(command.expectedActivePolicyVersion());
        change.requireBasePolicyVersion(head.version());

        var version = policyVersions.insertImmutable(change.candidateSnapshot());
        var publication = head.activateNext(version);
        activePolicies.save(head);
        change.markPublished(publication.id(), version.number());
        changeRequests.save(change);

        auditOutbox.appendPolicyPublished(
                actor.auditIdentity(), change, approval, publication);

        var result = new PolicyPublicationReceipt(
                publication.id(),
                version.number(),
                "PUBLISHED_AT_AUTHORITY");

        idempotency.complete(scope, command.idempotencyKey(), result);
        return result;
    });
}
~~~

Mandatory contracts of the skeleton code:

1. `AdminActor` is constructed from authentication boundaries and verified admin permissions. The selected tenant must fall within permitted scope.
2. `requireCurrentPublishCapability` checks permissions on the specific policy type and tenant. It does not treat authoring rights as publishing rights.
3. Checking permissions before replay protects result data. Conditions applicable only to a new publication are checked after replay, because the first attempt already transitioned state validly.
4. `claimOrReplay` uses storage with a unique constraint, matches fingerprints, and handles concurrency per contract. If the transaction aborts due to conflict, terminate it before re-reading or retrying.
5. `approvalBinding` covers content, tenant, policy type, base version, and key validity conditions. The approval record is loaded from a trusted source, not accepted from the client.
6. `separationRules` enforces mandatory relationships such as drafter differing from approver. Who may publish after approval is a separate rule; neither automatically requires nor waives a third party.
7. `publicationGuardrails` enforces authoritative guardrails independent of proposed values that could self-expand authority. For instance, this flow applies only to immediate publication; scheduled activation requires a corresponding flow.
8. Locking the head and checking base version prevents two proposals from overwriting a previously published decision. Other write paths must use compatible mechanisms and consistent lock ordering.
9. The new immutable version, active reference, request state, audit event, and idempotency result commit or roll back together.
10. A new request key does not permit re-publishing an already-used request. The state machine and business-decision uniqueness constraints must still exist.

This skeleton does not implement cache updates across all services. `PUBLISHED_AT_AUTHORITY` reflects completion at the authoritative source, not confirmation of synchronous system-wide rollout.

## 8. Policy versions must reach the exact place creating effects

A properly approved change can still produce wrong decisions if services keep using an off-policy old version.

Define:

- Where the authoritative version for a new decision is chosen.
- Which data is snapshotted alongside the decision.
- When version or revocation status must be re-checked.
- Whether pending decisions keep validity or require re-evaluation.
- If a consumer has not received the new version, may it proceed or must it wait?

In one design, sensitive tasks fetch or verify the version reference from the authoritative source before making a decision. Caches provide the immutable content of that version, never arbitrarily picking an older version merely because it reads faster.

Another design may have an explicitly defined transition period. In that case, know which policy applies at each milestone; never describe an asynchronous rollout as an atomic switch across all services.

Policy update messages must prevent duplicate and stale application. Version 14 arriving after 15 must not revert the active reference back to 14. Restoring backups must also restore effective changes before resuming policy-based processing.

If a mandatory current condition cannot be verified, do not default to allowing privileged operations. How to wait, reject, or handle emergencies must have an explicit contract.

## 9. Data-repair jobs, replays, and external effects

### 9.1. Data repairs must not break ledgers and relationships

Admin tools should not provide a "set new balance" command without knowing which transaction caused the change. For monetary assets, adjusting transactions with grounds, permissions, matching contra-entries, and history are required.

Similarly, changing `PAID` in an orders table does not prove money was received. Setting `REFUNDED` does not refund money at the provider. Tools must distinguish fixing projections, fixing states needing reconciliation, and creating real effects.

If direct repairs are needed, define affected invariants, record scope, expected versions, and before–after evidence. Do not rely merely on the operator knowing SQL.

### 9.2. Replays must preserve exact semantics

At least two distinct operations exist:

- Rebuilding a projection from existing events.
- Re-executing commands capable of producing external effects.

Rebuilding a reporting screen should not re-dispatch refund commands. Replay jobs for real effects must use stable command identifiers and business uniqueness, rather than generating new IDs to avoid duplicate errors.

A `force` flag may only carry meaning within a narrow contract. It must not implicitly bypass permission, budget, approval, state, and deduplication checks simultaneously.

### 9.3. Local transactions do not span external providers

An outbox prevents losing committed intent before calling external services. It does not guarantee external effects occur exactly once.

Combine stable command IDs, idempotency per provider contract, state-transition preconditions, and reconciliation. On timeout, do not create a new business command or release holds merely because no response arrived.

Operators handling uncertain commands must see the corresponding evidence. A "retry" button must not turn an uncertain status into permission to execute again.

## 10. Batch operations need a verifiable approved scope

Being permitted to edit one record does not grant permission to edit one million records. Batches amplify blast radius and widen the gap between preview and execution.

A change plan may need:

~~~text
batchId
tenant and object scope
action along with changed values
frozen list or snapshot of target set
expected versions of critical objects
caps on record count and aggregate value
proposer and approval decision
halt, retry, and partial-handling conditions
~~~

### 10.1. Previews do not guarantee the dataset at runtime

If a preview runs a filter and hours later the job re-runs that filter, the matching set may have changed. Approvers may have approved 100 records while the job affects 150 records.

Freeze the target list and required versions, or explicitly define authority to apply to a dynamic set with clear caps and preconditions. Do not treat an old preview as approving every future record matching the filter.

Each object still needs exact tenant, relationships, and state. Authority on the first row does not cover the rest.

### 10.2. Partial batches must have partial state

If processed across multiple transactions, the entire batch is no longer atomic. Track which items succeeded, failed, or remain uncertain.

Retries must use stable identifiers for each child intent, never re-running everything under new IDs and creating duplicate effects. Cancelling a job does not roll back already committed or externally completed effects.

Responses and reports must reflect that state accurately. Do not report full success merely because the job was enqueued.

## 11. Emergency privileges must be designed in advance

**Break-glass** is a mechanism for using privileges in emergencies under a defined policy. It must not be a secret parameter disabling all controls.

A design may specify:

- Who is eligible to activate it and how they must authenticate.
- Which actions, tenants, objects, and limits are covered.
- Validity window and automatic expiration mechanism.
- Conditions requiring pre-approval or post-incident review by incident type.
- Audit trails, alerts, and accountable reviewers.
- Which invariants or effect types still cannot be bypassed.

Depending on the situation, policy may allow an emergency workflow differing from normal workflows. That difference must be expressed as a scoped privilege and decision, not by turning off all validation.

For instance, emergency permission to halt a refund flow does not grant permission to credit funds into wallets. Permission to release certain stuck tasks does not grant permission to alter history proving tasks were approved.

Expired privileges must be enforced where new effects are created, not merely by hiding UI buttons. Credentials or permission copies issued during an incident must also fall under appropriate revocation mechanisms.

Browser-based admin portals still require session protection and request-forgery defense per architecture. Requests arriving from a same-origin admin page do not replace the privilege preconditions above.

## 12. Audit trails and trust model limits

For a business-impacting change, we must be able to answer:

~~~text
Who initiated?
Who drafted the content?
Who approved which content?
Who published or executed?
What are the tenant and object scopes?
What were the before and after versions?
Which decision permitted the effect?
What were the actual outcome and external effect?
~~~

A correlation chain for the example:

~~~text
adminRequestId
  -> changeRequestId + contentRevision
  -> approvalDecisionId
  -> publicationId + policyVersion
  -> refundDecisionId
  -> refundExecutionId
  -> externalTransactionId
~~~

Do not copy secrets or full personal data into logs. Protected snapshots, reason codes, and necessary references can be stored. Read permissions for evidence must also be scoped.

### 12.1. Logging in the same transaction does not make evidence tamper-proof against everyone

An audit outbox ensures audit intent moves with local changes when transactions work properly. It does not stop an account with direct write access to the entire database from altering both data and outbox.

Depending on the threat model, store evidence in a separate privilege domain, restrict modification/deletion rights, and monitor handoffs. Business operators should not simultaneously hold privileges to erase traces of their own actions.

If one subject controls the application, database, and all evidence stores, checks wholly inside those components cannot independently prove nothing was altered. Clearly define which components and operators remain trusted, alongside external control boundaries if objectives require them.

This sets verifiable protection goals. Never promise that an append-only column or ordinary audit table defeats all infrastructure-admin levels on its own.

### 12.2. Signals worth investigating

- Granting temporary privileges and immediately editing policies to widen those privileges.
- Changing thresholds or feature flags close to high-value effects.
- Repeatedly using force-run or replay flags on the same transaction.
- Acting on tenants outside the recorded work scope.
- Policy versions in use lacking a corresponding publication.
- Financial effects untraceable to an authoritative decision.
- History gaps or modifications via write paths emitting no trace.

These signals aid investigation; they do not by themselves prove fraud. Monitoring also does not replace enforcing permissions and invariants before effects occur.

## 13. Testing the administrator control boundary

Perform testing in authorized environments and data. Tests must cover APIs, operational tools, batches, and workers, not just interactions on admin screens.

| Scenario | Test action | What must be proven |
| --- | --- | --- |
| Spoofed privileges | Send admin flags, role headers, or self-chosen tenant | Does not replace authoritative context and permissions |
| Out-of-scope target | T1 admin actor acts on T2 data | No unauthorized effects or data exposure |
| Action-type escalation | Drafter calls publish endpoint | Drafting permission does not become publishing permission |
| Self-approval | Drafter uses another account or role of same identity when policy forbids | Does not satisfy independence requirement |
| Edit after approval | Approve threshold 2 to 5 million then change content to 20 million | Old approval does not apply |
| Swap tenant or effective time | Keep decisionId while altering scope or validity conditions | Mismatching binding is detected |
| Self-bypass controls | Proposal includes no-approval flag then tries using it to publish | Control rules cannot be disabled by proposal itself |
| Revoked privileges | Keep old session after losing required admin capability | New actions follow current validity policy |
| Stale base version | Two proposals on same base, one published first | Later one does not overwrite new changes outside workflow |
| Retry same request | Lose response then resend same key and content | Same publication, no extra effects |
| New key | Send different key for already-published change | Does not duplicate publication decision |
| Failure mid-transaction | Inject fault after saving version before updating head or outbox | Partial local state is not committed |
| Consumer receives stale version | Deliver newer then older version notice | Active reference does not regress |
| Batch target set shifts | Add records matching filter after preview | Acts only within exact approved scope and limits |
| Replay job | Rerun projection and financial commands | Does not emit real effects from read-rebuilding flows |
| Uncertain external outcome | Effect occurred externally yet worker timed out | Does not create new command or wrongly release entitlements |
| Expired emergency privilege | Act after expiration or outside granted scope | No new privileged effects created |
| Tampering with history | Use business privileges to try editing or deleting evidence | Blocked under designed permission model |

For concurrency, let transactions genuinely contend on the same head, change, or budget. Two sequential requests do not prove atomicity. Mock repositories do not prove locks, uniqueness, or rollback.

After each scenario, inspect:

- Content and state of the change request.
- Whether approval has exact binding and valid participants.
- Counts of publications, immutable versions, and active head.
- Outbox records, idempotency results, and history.
- Which version downstream business decisions actually used.
- Actual or simulated external financial effect counts.

Sequence-generation tests can be added: draft, edit, submit, approve, revoke, publish, retry, and roll back. After every commit step, no active version may appear without a valid decision or using an approval for different content.

## 14. Implementations that easily turn privileges into shortcuts

| Implementation pattern | What is missing | Path to completion |
| --- | --- | --- |
| Having admin role skips all checks | Does not bound impact by action and object | Explicit permissions, scope, and independent invariants |
| Feature flags need no approval because they are just config | Flags can alter permissions or skip workflows | Classify by impact and apply matching change control |
| Approved flag tied only to request ID | Content can change after approval | Bind content, scope, and version |
| Editors can alter approval rules themselves | Proposals can grant themselves authority | Control rules live in separately protected scope |
| Direct SQL treated as default exception | Bypasses ledgers, relationships, and state | Planned remediation, invariants, and evidence |
| Replay with new IDs to avoid duplicate errors | Can create additional real effects | Keep intent identity and business uniqueness |
| Logs sit under same edit privileges as data | Same subject can alter evidence too | Separate privileges and storage domains per threat model |
| Automatic rollback without review | Can reopen dangerous privileges | New decision with references and preconditions |
| Batch preview treated as approving all future matches | Target set can shift | Snapshots or dynamic-set authority with clear limits |
| Outbox emitted means everywhere updated | Consumers may lag or fail | Track versions and propagation status properly |

## 15. Self-check exercises

### Exercise 1: configurator who does not directly issue refunds

An administrator lacks refund permission yet can turn off finance-approval requirements. Afterward, a normal flow refunds an amount exceeding the old threshold.

**Answer hint:** the ability to alter entitlement conditions is a business-impacting privilege. Control policy edits, require independent approval where applicable, and trace which version permitted the effect. Do not protect only the endpoint that directly moves money.

### Exercise 2: approved request with edited content

An approver approves a change for T1. Before publishing, the drafter switches the target tenant to T2 while keeping the same `decisionId`.

**Answer hint:** approval must bind tenant together with all impactful content. Changing scope invalidates the binding and requires re-processing through the workflow. Publishing rights must also be checked on the exact target tenant.

### Exercise 3: stuck refund command and force-retry button

The provider may have refunded the money yet the worker timed out. An operator clicks "force retry," and the tool generates a new command ID and sends it again.

**Answer hint:** an uncertain outcome is not a decision to refund again. Use a stable command ID, query or retry per contract, hold budget, and reconcile. A force-run flag must never bypass business-effect uniqueness.

### Exercise 4: is a single audit table sufficient?

An operator can edit all business tables and the audit table in the same database. The design claims the audit table ensures all changes are impossible to conceal.

**Answer hint:** the claim exceeds the permission model. If the same subject can edit both data and evidence, restrict permissions or place evidence in an appropriate independent boundary. Also define clearly which infrastructure-admin level is trusted; an internal check cannot protect against a subject controlling the entire environment.

## 16. Key takeaways

The administrator control boundary protects where technical privileges and configuration editing capabilities become authority to alter business outcomes. Role names or network locations are insufficient to determine whether an operation is permitted.

A verifiable design requires permissions by action and object, tenant scoping, separation of duties, content-bound approvals, immutable versions, and consistent enforcement boundaries. Jobs, batches, direct SQL, emergency privileges, and replay tasks must all sit inside that model.

The core question is: **What effect does this privilege permit, within what scope, based on which decision, and what prevents it from expanding itself into permission to bypass the very rules protecting the business?**
