# Segregation of Duties

## 1. Why should one person not control every step?

Suppose an application allows the same person to create a payment proposal, approve that proposal, and edit logs to conceal the operation. That person does not need to compromise anyone else's credentials to complete a high-risk sequence of actions. Even without fraud, a mistake can pass through the entire workflow without inspection by an independent party.

**Segregation of duties**, commonly abbreviated **SoD**, is the principle of separating conflicting duties or capabilities so that no single subject controls an entire sequence of actions requiring independent verification. The term **separation of duties** is also frequently used with this meaning.

In IAM and identity governance, SoD applies both to deciding who may hold which permissions and to controlling how permissions are used. Certain permission combinations should not be granted to the same person; there are also permissions one person may hold yet must not use together in a single session or on the same transaction.

The goal of SoD is to reduce opportunities for abuse, reduce undetected errors, and establish clear accountability. SoD does not guarantee eliminating all risks: two people can still collude, two accounts can be compromised by the same party, or an administrator might attempt to disable control mechanisms.

## 2. Distinguishing from least privilege, MFA, and ordinary approval

**Least privilege** requires granting only necessary permissions within an appropriate scope and duration. SoD additionally examines the danger when capabilities are combined.

An employee may genuinely need permission to create proposals and permission to approve others' proposals. Each permission individually has a business reason, yet using both on their own proposal still violates segregation of duties policy.

| Control | Primary problem addressed | What is not automatically guaranteed |
|---|---|---|
| MFA | Increases confidence in authentication | The authenticated user lacks conflicting permission combinations |
| Least privilege | Limits excess permissions in scope, action, and time | Steps requiring independence are properly separated |
| RBAC or ABAC | Expresses and enforces authorization decisions | Every role, attribute, and grant path complies with SoD |
| Single approval step | Has a person or mechanism review requests | The approver is sufficiently independent from creator, beneficiary, or executor per policy |
| SoD | Limits conflicting combinations of duties and actions | Collusion does not occur or all admin paths cannot be abused |

Two buttons labeled "create" and "approve" on a UI do not constitute SoD if the same person can still click both. Likewise, entering a password twice by the same person does not create two independent controllers.

## 3. Three places to enforce constraints

### 3.1. Separation at provisioning time: static separation of duty

Static constraints prevent granting conflicting roles or permissions simultaneously to the same subject within a defined policy scope.

For example, an organization's policy prohibits the same person from holding both permission to modify vendor payout account details and permission to approve disbursements within the same unit. When a request for the second permission arrives, the system must evaluate existing permissions before deciding.

With two roles `VendorBankEditor` and `PaymentApprover`, an illustrative rule is:

```text
Within the same unit scope:
    do not grant VendorBankEditor and PaymentApprover simultaneously
    to the same person.
```

This constraint controls held capabilities without waiting for a specific transaction to occur. Conversely, it can restrict operations if the organization needs one person to perform different duties in non-conflicting contexts. Thus, rule scope must be clear.

### 3.2. Separation at role activation: dynamic separation of duty

In RBAC, dynamic constraints typically restrict which roles can be activated together within one session. A person may be assigned multiple roles yet cannot activate a conflicting combination simultaneously in that session.

Illustrative example: an operator is assigned both creator and reviewer roles to work across different shifts, but cannot activate both roles together in a single session per system rules.

Session-based limits do not by themselves prevent that person from creating a record in session one and approving that exact record in session two. If the business requirement is "cannot approve records one created," a history- and transaction-object-based control is needed.

### 3.3. Separation on transactions or workflows

The application checks the relationship between the current subject and prior actions taken on the same transaction. A common rule is **maker-checker**: the preparer and the checker or approver must be independent per policy.

```text
Approver of proposal X must:
    have permission to approve X within the current scope
    AND not be the person who created X.
```

More sensitive workflows may require multiple independent approvers, such as two distinct people for the same version of a proposal. The number required and independence criteria are business decisions, with no single mandatory number across all systems.

| Constraint type | Evaluation timing | Information needed | Limitations to remember |
|---|---|---|---|
| Static | Granting or changing permissions | Permissions and scopes the subject already holds or will receive | Does not replace granular controls on individual objects |
| Dynamic per session | Activating roles in a session | Assigned roles and currently active roles | Does not itself prevent using another session to act on the same transaction |
| Transaction or history-based | Performing a business step | Who performed prior steps, object, version, and status | Requires trustworthy business data and application-level enforcement |

Constraint types can be combined. All runtime checks should not be lumped under one label while ignoring differences in scope and required data.

## 4. Identifying conflicts from business processes, not just role names

SoD begins by identifying action sequences that create risk if one subject controls the entire chain. Only then are those actions mapped to permissions, roles, groups, and applications.

| Illustrative workflow | Capabilities to consider separating | Risk when combined |
|---|---|---|
| Disbursement management | Modifying payee info and approving payments | Altering payout target then approving fund transfer |
| Sensitive provisioning | Requesting access for oneself and approving that access | Self-deciding one's own access scope |
| Software deployment | Creating changes and approving release into sensitive environments | Pushing unverified changes directly into production |
| Infrastructure administration | Making changes and editing change-audit evidence | Concealing or falsifying operation history |
| Credential management | Creating access credentials and self-confirming handover or verification | Creating unverified access without independent confirmation |

These examples are not universal bans for every organization. Business owners and risk owners must determine which combinations to prohibit, which require per-transaction checks, and which have alternative controls.

Permissions may reside across two different applications. One vendor-management system allows editing payout info while a disbursement system grants approval rights. Checking conflicts only inside each application misses cross-system toxic combinations.

## 5. Describing an SoD rule clearly

A useful rule must state the controlled subject boundary, conflicting combination, scope, enforcement timing, and violation handling. Writing only "no conflicting permissions" is insufficient for operators or software to decide accurately.

The following example is an illustrative policy model, not a standard schema or production-ready configuration:

```yaml
ruleId: sod-vendor-payment-example
description: Separate updating vendor bank details from approving payments
subjectBoundary: canonical-human-identity
scope:
  sameTenant: true
  sameBusinessUnit: true
conflictingCapabilities:
  - vendor.bank-account.update
  - payment.approve
checkAt:
  - access-request
  - entitlement-change
  - reconciliation
defaultOutcome: BLOCK_CONFLICTING_GRANT
exception:
  requiresIndependentApproval: true
  requiresExpiry: true
```

`subjectBoundary` indicates the rule evaluates the same human individual rather than merely two username strings. Tenant and unit conditions restrict where the permission combination is considered conflicting. However, if a user can move data or operate across units, the scope model must reflect that impact path.

Transaction-based rules need additional data such as `createdBy`, prior approvers, content version, required number of independent approvals, and workflow state. All of this cannot be inferred from role lists alone.

## 6. Same person, multiple accounts, and multiple grant paths

### 6.1. Two accounts do not guarantee two independent subjects

One person may have a standard account, an admin account, and accounts across multiple systems. If SoD must separate by human individual, comparing two different `accountId` strings is insufficient.

For example, Huong uses a regular account to create a request, then uses an admin account to approve it. The application sees two different usernames, yet the "no self-approval" policy is still violated.

Accounts must map to a stable canonical subject identifier within the proper management scope. Display email or client-submitted usernames are not a sole trustworthy basis for this comparison. If mapping is missing on an operation requiring an independence check, the system must handle the unknown state under explicit policy instead of assuming two accounts are two different people.

### 6.2. Considering effective and inherited permissions

A subject can receive the same capability via nested groups, composite roles, direct grants, or administrative rights allowing self-assignment of roles. Checking two surface roles falls short if another role contains the same conflicting permission.

Factors requiring modeling include:

- Direct permissions and permissions coming from roles, groups, or inheritance relationships.
- Resource scope where permissions actually apply.
- Validity durations and periods when permissions overlap.
- Abilities to escalate privileges, impersonate, or modify authorization policies.
- Application grant paths outside the central IAM system.

Not every governance system can compute every effective permission across all contexts. Unobservable portions must be documented and addressed rather than reporting a "no conflict" result broader than the checked scope.

## 7. Embedding SoD into the permission lifecycle

```mermaid
flowchart TD
    A[Access request or permission change] --> B[Aggregate relevant permissions and scopes]
    B --> C{SoD conflict?}
    C -->|No| D[Proceed with approval workflow]
    C -->|Yes| E[Block or route to exception workflow]
    D --> F[Execute on target system]
    E --> F
    F --> G[Reconcile actual permissions]
    G --> H[Review changes and discrepancies]
```

The exception branch may proceed to execution only after meeting all permitted exception conditions. A blocked request does not automatically become allowed just because it was escalated to an administrator.

### 7.1. Pre-provisioning checks

When granting a new permission, evaluate the projected permission set after the change. Evaluating the new permission in isolation cannot detect toxic combinations with existing permissions.

Two pending requests can also create a conflict. For example, two approvers act concurrently on two different permissions while each sees only the old state. The system needs mechanisms to detect or block simultaneous application of invalid combinations, such as re-checking at provisioning time and coordinating consistent updates by subject and scope.

### 7.2. Checking when role contents change

Adding a permission to a role can trigger conflicts for many holders of that role without any new access requests. Therefore, role definition edits, group relationships, and inheritance rules also fall within control scope.

One handling model is running impact analysis before publishing changes, then reconciling actual outcomes. Out-of-band administrative paths must be monitored for discrepancies.

### 7.3. Handling pre-existing conflicts

When introducing SoD into a live environment, many pre-existing conflicting combinations may surface. Verify mappings and scopes before acting, then assign accountable owners to choose revocation, adjustment, or justified exceptions.

Do not automatically strip every seemingly conflicting permission without understanding operational impact. Yet marking a violation "acknowledged" is also not resolution. Remediation decisions must be tracked through to execution and verification.

## 8. Enforcing maker-checker in applications

For the rule "do not approve proposals created by oneself," the enforcement point must sit where approval executes, not only in the UI. Direct API calls must be subject to the same rule.

The pseudocode below illustrates key conditions:

```text
function approveRequest(authenticatedContext, requestId, expectedVersion):
    actor = resolveTrustedCanonicalSubject(authenticatedContext)

    begin transaction
        item = loadRequestForUpdate(requestId, actor.tenantId)

        require item exists
        require item.state == PENDING_APPROVAL
        require item.version == expectedVersion
        require actor has current approval permission for item.scope
        require actor.humanId != item.createdByHumanId
        require actor.humanId has not approved this item version

        recordApproval(item.id, item.version, actor.humanId)

        if independentApprovalThresholdReached(item):
            transitionToApproved(item)

        recordAuditEvent(item, actor)
    commit transaction
```

This is control pseudocode, not a complete program. `actor` must derive from a trusted authenticated context; callers must not pass an arbitrary `humanId` to impersonate someone else. Creator and approval history must also be server-controlled data.

Reading state, validating conditions, and recording decisions must occur with appropriate consistency guarantees. If checks and writes are separated, two concurrent requests could bypass approval limits or approve a changed version. Locks or conditional version-checked updates resolve only data within their actual consistency boundary.

If permissions reside in an external service, a local database transaction cannot lock permission state at that external service. The design must account for authorization decision freshness, concurrent changes, and re-verification before effective actions.

Additionally, approval must bind to the exact content. If amount, payee, or resource scope changes after approval, apply appropriate re-approval rules. Do not reuse a generic "approved" flag across all versions.

## 9. Exceptions, small teams, and service identities

### 9.1. Exceptions need limits

An SoD exception must specify the exempted rule, subject, scope, justification, risk acceptor, duration, and compensating controls. Requesters should not self-approve exceptions for themselves when the rule demands independent review.

Compensating controls may include operation value or scope caps, short-term grants, heightened monitoring, or independent post-action review. Distinguish preventive from detective measures: post-hoc review cannot block a transaction already completed.

Expired exceptions must lead to revocation or workflow re-evaluation. Renaming a violation as an "exception" without an accountable owner and deadline merely loses track of risk.

### 9.2. Small headcount does not remove control needs

Small teams may struggle to staff two people for every action. Mandatory independence can be narrowed to high-impact actions, using reviewers from another team with appropriate authority.

If only detective review or another compensating control is feasible, acknowledge its limits. Do not describe a single person executing and self-signing as independent separation.

### 9.3. Service accounts can also accumulate conflicting capabilities

A bot permitted to create requests and auto-approve every request can nullify maker-checker design. Turning an approval step into an automated job does not inherently create independence.

Automated workflows require explicit decision policies, scoped workload permissions, accountable owners, change management, and execution evidence. If one person can arbitrarily alter both automation rules and check outcomes, re-evaluate that control path.

## 10. Evidence and scenarios to verify

For provisioning constraints, evidence must link the subject, relevant permission set, scope, policy version, evaluation outcome, and final decision. For transaction constraints, add object ID, content version, actor at each step, and execution outcome.

Logs must be protected according to the system's threat model. If the same person performing an operation can alter all evidence undetected, independent verification degrades. Do not log passwords, tokens, or credential secrets in evidence.

Illustrative scenarios to verify design:

| Scenario | Expected outcome per example rule |
|---|---|
| Creator approves their own proposal | Rejected server-side |
| Same person uses two different accounts | Still recognized as the same subject when policy separates by human |
| Another person with proper scoped permission approves | Processed per current state and conditions |
| Two conflicting permissions requested in parallel | Not applied into a policy-violating combination from stale reads |
| Conflicting permission comes from a nested group | Detected within the published permission model scope |
| User switches sessions to self-approve | Still blocked by transaction-level checks |
| Content modified after approval | Old approval not reused if change requires re-approval |
| Same approval repeated | Not counted as multiple independent approvers |
| Expired exception | Not used to continue permitting access |
| Calling API directly bypassing UI | Still subject to SoD checks at enforcement point |

Operational metrics may include open conflicts by risk level, remediation time, soon-to-expire exceptions, mapped account coverage, and blocked self-approvals. Distinguish "no violations detected" from "insufficient data or unmonitored access paths."

## 11. Key takeaways

SoD separates conflicting capabilities or actions to maintain independent verification within a workflow. Provisioning-time, role-activation-time, and transaction-time constraints solve different problems; selection must match what needs preventing and what data the system can verify.

Effective SoD control requires accurately identifying subjects, understanding effective permissions and impact scope, enforcing at active access paths, and tracking decisions to outcomes. Two accounts, two sessions, or two UI steps cannot replace the independence business policy requires.
