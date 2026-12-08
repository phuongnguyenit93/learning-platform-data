# Role purpose — Defining the purpose of a role

## 1. A role must answer “what responsibility is assigned?”

**Role purpose** is the business reason a set of permissions is grouped into a role to be granted, revoked, and controlled together. A good role expresses the responsibility to be fulfilled and the boundaries of that responsibility.

For example, “reviewing assigned purchase requests within the permitted scope” is a concrete purpose. “Having more permissions than a regular user” is not a sufficient description to design a secure role.

In RBAC, a role is a set of permissions assigned to users; roles help manage permissions through relatively stable responsibilities rather than handling every user–permission relationship separately. The model may also include role activation, inheritance, and constraints. [NIST: Role Based Access Control FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

This lesson belongs to the **Role Design** chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. The goal of role design here is to support protecting business invariants against approval bypass, price tampering, unauthorized operations, and duplicate request execution.

A role does not replace object-level permissions, state machines, transactions, or idempotency. It helps answer one part of the decision: what type of capability has this person been granted, based on what responsibility? The backend must still verify whether that person is allowed to use that capability on the current resource.

A useful purpose statement typically follows this form:

```text
This role enables [eligible subject group]
to perform [business responsibility/outcome]
on [granted resource types and scope],
with [key limits and conditions].
```

For example:

> PURCHASE_REVIEWER enables a person assigned review responsibility to read and record decisions on purchase orders within the binding's scope, subject to the applicable amount limit and the requirement of independence from the request creator.

Without a clear purpose statement, adding permissions to a role easily degrades into bundling every missing permission just to resolve individual support tickets.

## 2. Distinguishing a role from commonly confused concepts

| Concept | Example | Question answered |
| --- | --- | --- |
| Role definition | `PURCHASE_REVIEWER` version 3 | Which capabilities belong to this responsibility group? |
| Permission | `procurement.purchase_order.approve` | What type of action can be requested? |
| Role binding | Assign reviewer to An in project P1 until month-end | Who can use the role, in what scope, and for what duration? |
| Group | Procurement department staff group | Which identities are grouped for administration? |
| Job title | Department Head | What position does the person hold in the organization? |
| Object relationship | Requester or assigned reviewer of order O1 | How is the person related to a specific resource? |
| Workflow state | `PENDING_APPROVAL`, `APPROVED` | What business step is the object currently in? |

### 2.1. A role is not a direct copy of the org chart

A department head may need to approve within a limit, but does not need to configure the identity provider or delete audit logs. An operations staff member may need to issue approved orders, but does not need permission to approve those same orders.

Job titles or groups can serve as inputs to assign roles through a controlled workflow. They do not by themselves fully determine the actions, scope, and conditions of application permissions.

### 2.2. Having a role does not guarantee the right relationship to an object

A person with the reviewer role in project A is not necessarily allowed to approve orders in project B. Even within A, policy may allow only the assigned reviewer to approve an order, or forbid that person from approving orders they created.

Conversely, being the requester of an object does not automatically allow performing every application function. Object relationships and roles/capabilities must be combined according to an explicit policy.

### 2.3. A role is not the state of a single processing instance

Do not change a user's role to `APPROVED` when they approve an order. That state belongs to the object or decision; it does not describe a stable responsibility of the subject.

Similarly, the name `reviewer` does not prove the user has finished reviewing the content. Decision evidence and content version must reside in the business data.

## 3. Moving from workflow to roles

### 3.1. List tasks and effects first

For example, a purchase order workflow has the following activities:

1. Create and edit a request in draft state.
2. Submit the request into the review round.
3. Read the content under review and record an approve/reject decision.
4. Issue an approved order to the supplier according to the workflow.
5. Inspect history and investigate discrepancies.
6. Manage permission assignments within the delegated scope.

Each activity has different effects and responsibilities. You should not start with three tiers—`USER`, `MANAGER`, `ADMIN`—and then look for places to stuff every task into them.

### 3.2. An illustrative role set

| Role | Purpose | Typical capabilities | Not granted by this role itself |
| --- | --- | --- | --- |
| `PURCHASE_REQUESTER` | Prepare and submit purchase requests | Read appropriate data, create, edit draft, submit | Approve, edit approved content, administer roles |
| `PURCHASE_REVIEWER` | Make independent review decisions | Read version under review, approve, reject | Edit price of version under review, issue order, grant roles |
| `PURCHASE_ISSUER` | Issue orders with valid approval | Read necessary data, issue | Self-create approval or alter content to reuse old approval |
| `PURCHASE_AUDITOR` | Reconcile decisions and history | Read data/audit within granted scope and projection | Alter decisions, delete history, implicitly export all data |
| `PROJECT_ACCESS_COORDINATOR` | Coordinate permitted bindings in a project | Propose or manage specific role bindings | Edit role catalog, grant all privileges, self-approve business requests |

This is an example design, not a mandatory role list for every system. A small organization might combine certain responsibilities; another organization may need to split them further. Any decision to combine must have a sound rationale and appropriate constraints, rather than relying on the convenience of a shared endpoint.

### 3.3. Check whether each permission serves the purpose

For each permission you intend to add, ask: if this permission is removed, can the role holder still fulfill the described responsibility?

- A reviewer needs to read content to make a decision: appropriate read permission is justified.
- A reviewer needs to edit the price directly to “avoid sending it back to the requester”: the purpose has started mixing the content creator with the checker.
- An auditor needs to view audit logs: appropriate.
- An auditor needs to delete audit logs because they are viewing the audit screen: this cannot be derived from the inspection purpose.

If a new need belongs to a different responsibility, it may require a separate role, a bounded supplementary binding, or a dedicated workflow. Do not expand an existing role simply because users are used to holding that role.

## 4. Writing a purpose contract for a role

### 4.1. Role charter template

A definition can be described using the following structure:

```yaml
code: PURCHASE_REVIEWER
definitionVersion: 3
displayNameVi: Người xét duyệt mua hàng
purpose: >-
  Cho phép người được giao trách nhiệm đọc và ghi quyết định xét duyệt
  trên đơn mua hàng trong phạm vi binding và hạn mức được áp dụng.
businessOwner: procurement_control
eligibleSubjects:
  - verified_human_reviewer
permissions:
  - procurement.purchase_order.read
  - procurement.purchase_order.approve
  - procurement.purchase_order.reject
notGrantedByThisRole:
  - procurement.purchase_order.edit_draft
  - procurement.purchase_order.amend_approved
  - procurement.purchase_order.issue
  - identity.role_binding.create
supportedBindingScopes:
  - PROJECT
  - RESOURCE
supportedConstraints:
  - approval_amount_limit
  - currency
  - validity_window
mandatoryPolicies:
  - active_tenant_membership
  - resource_scope_match
  - assigned_or_eligible_reviewer
  - requester_reviewer_separation
  - current_reviewed_content
  - valid_workflow_state
reviewTriggers:
  - permission_set_changed
  - business_responsibility_changed
  - new_delegation_path
  - security_incident_or_unexpected_use
```

This is an illustrative contract. Listing a policy name in metadata does not automatically enforce that policy. The registry, engine, and processing paths must have corresponding implementations and checks.

`businessOwner` is the party responsible for explaining why the role needs to exist and which permissions are appropriate. The engineering team maintaining the code is responsible for implementation, but should not unilaterally decide business semantics by adding permissions ad hoc to fix bugs.

### 4.2. Distinguish “not granted by this role” from “this person is denied”

`notGrantedByThisRole` means those capabilities do not come from the role being described. It is not a global explicit deny.

In an additive role model, a person holding both `PURCHASE_AUDITOR` and `PURCHASE_REQUESTER` can edit a draft via the requester role, if other policies allow it. The fact that the auditor role lacks edit permission does not automatically revoke permissions from another role.

If the organization requires that an auditor for a scope cannot simultaneously create or approve within that scope, there must be an enforced assignment/activation constraint or conflict policy. Do not simply write “read only” in the description and expect all other roles to be subtracted automatically.

### 4.3. Purpose must translate into testable evidence

A good description enables verification:

```text
Purpose
  -> task to be completed
  -> selected permissions
  -> binding scope/constraints
  -> object-level policies
  -> allowed and denied behaviors in testing.
```

If a permission cannot be traced back to a task, or a critical boundary has no enforcement/test point, the role lacks a solid basis for broad assignment.

## 5. Separating role definitions from role bindings

### 5.1. The same responsibility can have multiple scopes

There is no need to create `REVIEWER_PROJECT_A_FOR_AN` and `REVIEWER_PROJECT_B_FOR_BINH` if both roles have the same responsibility and permissions. Use one role definition with bindings that carry different scopes.

For example:

```json
{
  "binding_id": "binding-reviewer-an-p1",
  "principal_id": "person-an",
  "role_code": "PURCHASE_REVIEWER",
  "definition_version": 3,
  "scope": {
    "type": "PROJECT",
    "tenant_id": "tenant-t1",
    "project_id": "project-p1"
  },
  "constraints": {
    "max_approval_amount_minor_units": 100000000,
    "currency": "VND"
  },
  "valid_from": "2026-11-22T00:00:00Z",
  "valid_until": "2026-12-01T00:00:00Z",
  "granted_by": "authorized-access-coordinator",
  "reason": "Thực hiện trách nhiệm reviewer tại project P1"
}
```

This is example data, not input that a client can self-write to grant itself a role. Identity, grantor authority, scope, and limits must be verified by the server.

### 5.2. Different limits do not necessarily require different roles

A reviewer with a 50-million limit and a reviewer with a 100-million limit may share the same type of task, differing only in a constraint. In that case, the same role can be used with a typed, unit-explicit limit in the binding/policy.

If the second person has an independent additional responsibility such as approving exceptions or changing policies, that may warrant a different capability/role. Do not use the name `SENIOR_REVIEWER` as a default excuse to grant every procurement-related permission.

### 5.3. Scope and constraints must not be lost when combining permissions

A person who is a reviewer in P1 with a high limit and a requester in P2 must not have P1's approve permission combined with P2's scope. Likewise, two reviewer bindings in two projects with different limits must not allow taking the scope from one binding and combining it with the limit from the other.

When expanding roles into effective grants, preserve binding provenance, role definition version, scope, constraints, and validity period. Simply flattening into `Set<String> permissions` loses critical data if subsequent decisions no longer know where a permission came from.

## 6. Role composition, inheritance, and separation of duties

### 6.1. Multiple roles may be valid across different objects

A person can be the requester of order A and the reviewer of order B. What the example policy needs to forbid is self-reviewing an order where that person acted on the maker side, not necessarily forbidding them from holding both roles across all resources.

Three types of controls must be distinguished:

| Mechanism | Example | Consideration |
| --- | --- | --- |
| Role assignment constraints | Prevent the same subject from holding a sensitive role combination within the same scope | Must consider scope, inherited roles, and indirect grant paths |
| Activation constraints | Allow only a compatible set of roles to be used in the current session/context | Server must verify that the activated role set was actually granted |
| Object-history policies | A person who created/edited a request cannot approve that request | Switching roles or opening another session does not erase maker history |

NIST distinguishes RBAC components such as role assignment constraints and role activation constraints within a session. In business systems, object-history/relationship conditions must be modeled and enforced appropriately, rather than relying solely on role names. [NIST: RBAC FAQs](https://csrc.nist.gov/projects/role-based-access-control/faqs).

### 6.2. A higher-level role does not mean bypassing invariants

Suppose An has both project administration and reviewer permissions. That does not make An independent of a request An created. Nor does an additional role make data edited after approval become previously approved data.

Mandatory invariants must be checked after finding a matching capability, or included in the final decision policy. A branch like `if (isAdmin) return true` easily turns an administrative role into a bypass around the entire workflow.

### 6.3. Use inheritance only when the semantics truly subsume

The relation “role X inherits role Y” means X receives permissions from Y according to system semantics. It should not be created merely because job title X sits higher than Y on an org chart.

A procurement department head does not inherently need permission to edit the role catalog or issue all orders. An experienced reviewer does not necessarily need permission to edit the content they are about to review.

If a hierarchy is used, clarify inheritance direction, prevent cycles, and assess impact when adding permissions to an inherited role. Adding a capability to `BASE_REVIEWER` can elevate privileges across many other roles at once.

For a small responsibility model, an explicit permission list is often easier to audit than a complex role tree. Choosing a hierarchy must deliver concrete governance benefits, not be an end in itself.

## 7. Separating permission administration from business permissions

### 7.1. Three distinct capabilities

| Administrative capability | Effect | Risk to control |
| --- | --- | --- |
| Edit role definition | Changes permissions every related holder can receive | Editor adds approve/issue to their own role |
| Create/edit role binding | Assigns roles to subjects within a specific scope | Self-assigning a higher role or expanding scope to another tenant/project |
| Review permission grant requests | Approves a subject receiving a role | Requester self-approves access or grants beyond delegated scope |

A `PROJECT_ACCESS_COORDINATOR` might only be allowed to assign a predefined set of roles within their project, subject to maximum limits and durations. It is neither a catalog-editing role nor does it inherently grant permission to approve purchase orders.

### 7.2. Checking indirect privilege escalation paths

Do not look only at whether a role contains `approve`. Check whether a holder can:

- Edit the definition of a role they currently hold.
- Add themselves to a group synchronized into a sensitive role.
- Assign a role to an account/service they control.
- Change the requester, assignment, or policy to make themselves eligible.
- Expand the scope or limit of an existing binding.

These paths can create business permissions even when the initial role does not directly list that capability.

An example from another platform is Kubernetes distinguishing permissions capable of bypassing protections when editing or binding roles, such as `escalate` and `bind`. The lesson for application design is that both definition management and assignment management can create privilege escalation paths; do not assume they are harmless administrative tasks. [Kubernetes: RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

### 7.3. Service account roles also need a specific purpose

For example, `APPROVAL_OUTBOX_PUBLISHER` may only need to read committed events and update delivery status in the outbox. It does not need to modify human decisions or create approvals on its own.

A bot/importer does not become an independent reviewer simply by having a different ID from the requester. If the business allows auto-approval, it needs a dedicated policy, dedicated conditions, and appropriate evidence. Do not use a single `SYSTEM_ADMIN` role for every workload just to avoid defining each service's responsibility.

## 8. Representing roles in code while preserving grant semantics

### 8.1. Role definition is capability data, not the final decision

The following Java example uses illustrative types:

```java
public record RoleDefinition(
    String code,
    int version,
    Set<Permission> permissions
) {
    public RoleDefinition {
        permissions = Set.copyOf(permissions);
    }
}

public record EffectiveGrant(
    Permission permission,
    ResourceScope scope,
    GrantConstraints constraints,
    UUID bindingId,
    String sourceRoleCode,
    int sourceRoleVersion
) {}
```

`Permission`, `ResourceScope`, and `GrantConstraints` are type contracts of the example system. Defining purpose, eligibility, and role lifecycle must still be managed in a catalog; these two records do not cover all of those facts on their own.

### 8.2. Expanding a verified binding into provenance-preserving grants

```java
public List<EffectiveGrant> materialize(
        VerifiedRoleBinding binding, RoleDefinition definition) {

    if (!binding.roleCode().equals(definition.code())
            || binding.definitionVersion() != definition.version()) {
        throw new InvalidRoleBindingException();
    }

    return definition.permissions().stream()
        .map(permission -> new EffectiveGrant(
            permission,
            binding.scope(),
            binding.effectiveConstraints(),
            binding.id(),
            definition.code(),
            definition.version()))
        .toList();
}
```

`VerifiedRoleBinding` here represents a binding that has already passed checks for grant source, subject, tenant, validity, eligibility conditions, and allowed role version. It is never constructed from a role name or JSON self-asserted by the client. Validity metadata must be checked when building the effective context and handled according to freshness requirements at the point of use.

This skeleton preserves the same scope/constraints and binding source for each permission. It does not yet perform full authorization, handle hierarchy, or form a complete runnable program ready for copy-paste execution.

If a constraint applies only to a subset of actions, the constraint model needs typed semantics that the evaluator interprets consistently. Do not interpret an arbitrary key–value map differently across services.

### 8.3. Business paths require capability and object checks

```java
public ApprovalReceipt approve(ApproveCommand cmd, TrustedActor actor) {
    return transactions.execute(tx -> {
        PurchaseOrder order = orders.lockByTenant(
            actor.tenantId(), cmd.orderId());

        authorization.require(
            actor, Permission.PURCHASE_ORDER_APPROVE, order);

        approvalRules.requireIndependentAndCurrent(actor, order, cmd);
        return approvals.applyWithAuditAndIdempotency(actor, order, cmd);
    });
}
```

In this skeleton, `authorization.require` finds a matching grant from active bindings and checks scope/constraints on that exact order. It does not merely look for the string `PURCHASE_REVIEWER` and allow every resource.

The persistence path must also protect state/version, idempotency results, and audit records within the same transaction as designed. If code only places a role annotation on a controller, other job or service paths can bypass the invariants.

## 9. Role purpose and critical enforcement boundaries

### 9.1. State machine and approved content

The issuer role serves to issue already-approved orders. Therefore, the `issue` capability must be paired with checks that the approval belongs to the right order, round, and content version—not merely checking that an `APPROVE` decision once existed in history.

The reviewer role must not allow jumping from draft to final outcome if policy requires submission first. State lives in business data and must be checked on write.

### 9.2. Concurrency and binding revocation

A role valid when opening the screen may no longer be valid when clicking the button. The backend must define a policy on timing and permission freshness: checking the current permission source, using a bounded-lifetime snapshot, or requiring atomic revocation enforcement.

Locking an order row does not automatically lock the directory or all role binding tables. If permission revocation must be synchronized with actions, a shared protocol over permission/version data or an equivalent mechanism is needed. If a delay is acceptable, its window and which actions may use it must be explicit.

Do not cache a role label in a long-lived session and treat it as the source of truth for every execution. Retired roles, expired bindings, or revoked memberships must be handled by the check path according to the chosen policy.

### 9.3. Retries and background tasks

A role answers responsibility type; it does not guarantee “at-most-once execution.” A holder of the issuer role retrying after a lost response must not issue additional orders or trigger extra business side effects outside the contract.

Use appropriate idempotency, unique constraints, and conditional updates. A role code like `ISSUER_ONCE` does not replace those mechanisms.

For jobs running after a user submits a request, clearly define whether the job uses a service role or user-delegated permissions. Checking at enqueue time is not automatically sufficient at later execution time. The workflow must preserve the original principal, purpose, and required delegation scope rather than using broad service permissions to do anything the client requested.

## 10. Role lifecycle and change control

### 10.1. Every role needs an owner and retirement criteria

Typical lifecycle:

```mermaid
flowchart LR
    A[Identify tasks] --> B[Design purpose and permissions]
    B --> C[Check boundaries and combinations]
    C --> D[Grant scoped bindings]
    D --> E[Monitor and review]
    E --> F[Adjust or retire]
    F --> B
```

Review triggers can include task changes, project transfers, contract/term expiration, adding permissions, expanding scope, changing hierarchy, or an incident showing the role is being used outside its purpose.

OWASP recommends granting the minimum permissions needed for the job and reviewing permissions to avoid privilege creep—permissions accumulating over time beyond current needs. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

### 10.2. Adding a permission to a role is an actual permission change

Suppose the current version of `PURCHASE_REVIEWER` only has read/approve/reject. Adding `amend_approved` can grant all holders the ability to alter content after approval, contradicting the purpose under which it was previously granted.

Before changing it, know which bindings are affected, what role combinations exist, and who is authorized to edit the definition. Do not evaluate the change merely by whether new code still compiles or the role name stays unchanged.

Two common models exist:

- Binding tracks the current role definition: editing the definition affects holders currently using the role; blast radius and caches/tokens must be managed.
- Binding pins a specific version: migration can be controlled per version, but old versions, retired states, and policy revocation must be managed. Do not leave old versions active indefinitely as a loophole around new rules.

Choose and document the model explicitly. The `definition_version` field in the example represents the second approach; placing a version in JSON without the evaluator checking it creates no guarantee.

### 10.3. Renaming is not changing purpose

Changing a label or display name should not automatically change permissions. Conversely, keeping the same code while changing the purpose from “independent review” to “manage all procurement” is a major change even with no name migration.

Do not reuse a retired role code for a different responsibility. Audit logs, tokens, or integrated systems still referencing the old code can misinterpret permissions.

### 10.4. Redesigning legacy roles from controlled evidence

When analyzing existing roles, active permission usage data helps identify common tasks, but does not prove every existing permission is necessary. Copying all accumulated permissions of a long-tenured employee into a standard role can institutionalize privilege creep.

Combine business requirements with usage observations, grant rationale, and rare but legitimate cases. Not seeing a permission used over a short window is also insufficient to conclude it does not serve the responsibility.

For an ambiguous legacy `ADMIN` role, split responsibilities, identify evidenced entitlements, and migrate by scope. Do not move every holder into every new role just to avoid missing-permission reports.

## 11. Verifying whether a role fits its purpose

### 11.1. Task and boundary matrix

| Scenario | Expected outcome in the example design |
| --- | --- |
| Requester creates/edits draft within granted scope | Allowed when object conditions are met |
| Requester calls approve without capability | Denied |
| Person holding both requester and reviewer self-approves own order | Denied by object-level independence policy |
| Eligible reviewer approves assigned order | Allowed with matching content/version/limit |
| Reviewer edits price directly in version under review | Not allowed solely from reviewer role |
| Project P1 reviewer acts on P2 order | Scope not expanded merely due to shared role code |
| Issuer issues unapproved order | Blocked by workflow/invariant |
| Issuer uses approval for a different content version | Blocked |
| Auditor with only inspection role tries to alter decision | No capability allows it |
| Person with auditor and requester edits valid draft | Evaluated from total permissions and actual policy, not inferred deny from auditor description |
| Access coordinator assigns role outside granted list | Blocked by permission-management policy |
| Role definition editor adds permission to role they hold | Controls prevent unauthorized privilege escalation |
| Binding expired, revoked, or role retired | Behavior matches committed freshness and lifecycle state |
| Event-publishing service attempts to record human decision | Blocked due to different purpose/capability |
| New permission added to catalog | Business roles do not auto-receive it via wildcard or full enum |
| Retry of committed action | Produces no new business effect |
| Token/client self-asserts ungranted active role | Not treated as an active role |
| Job executes after source permissions change | Handled per chosen service/delegation model and enforcement policy |

For role combinations, verify effective permissions together with scope and constraints, not only each role in isolation. If hierarchy exists, include inherited permissions.

### 11.2. Observable evidence

Audit logs for sensitive actions should enable tracing the principal, contributing role definition/version and binding, requested permission, resource/scope, policy version, outcome, and reason.

Business decisions and successful audit entries must be consistent with the committed transaction. Rejected attempts need an appropriate logging path so traces are not lost on transaction rollback. Do not log raw access tokens or secrets just to remember a subject's roles.

For denied actions, verify that state, decision, outbox, and side effects do not change improperly. For concurrency or mid-flight failures, use real transactions/connections in integration tests of the deployed system rather than only mocking `hasRole()`.

The Java structures and skeletons in this lesson are design illustrations and have not been run as a complete application.

## 12. Exercise: purpose-driven role design

An existing system has `USER`, `MANAGER`, and `ADMIN`. `MANAGER` edits requests, approves requests, reassigns reviewers, exports data, and grants employee permissions. Some users still hold permissions from projects they have already left.

Redesign it:

1. List the true business responsibilities and write a one-sentence purpose statement for each proposed role.
2. Select minimal capabilities per role, explicitly noting which capabilities do not come from that role.
3. Separate scope, limits, and validity period into bindings or policies, avoiding per-person/per-project roles when purpose does not change.
4. Determine which combinations are allowed, which are restricted, and where per-object requester–reviewer history must be checked.
5. Separate permission to edit role definitions, grant bindings, and execute procurement; identify self-escalation paths to block.
6. Choose definition/version change semantics and how to handle tokens, caches, and old bindings.
7. Plan migration from legacy roles based on evidenced entitlements rather than granting all new roles to legacy holders.
8. Provide test cases proving each role fulfills its purpose without crossing its boundaries.

A role with a clear purpose gives permission grants a rationale, revocations clear criteria, and reviews concrete evidence. A design protects business operations only when capability sets, scoped bindings, and object-level policies together uphold the defined responsibilities—even as users hold multiple roles or the system evolves over time.
