# Dynamic separation of duties: dynamic task separation in authorization

Lan is assigned two roles in the payment system: `payment_preparer` (creates orders) and `payment_approver` (approves). Assigning both roles may be necessary when staff rotate duties, but the system must not let Lan **simultaneously use two conflicting permissions within a single work session** if policy requires dynamic separation of duties. Moreover, merely prohibiting both roles from being active in one session is **not enough** to prevent Lan from creating a transaction in a first session and then self-approving that transaction in a second session.

**Dynamic separation of duties (DSD)** is a mechanism that restricts **which roles may be activated simultaneously within a session** or execution time according to defined constraints. In traditional RBAC, DSD primarily checks a session's **active roles** rather than forbidding a user from being **assigned** conflicting roles. When applied to business workflows, systems typically need additional **transaction-level / history-based separation of duties** controls, such as the rule "the creator must not approve the very transaction they created."

This lesson belongs to the **Separation of duties** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The content connects **subject – action – resource – context**, distinguishes authentication from authorization, applies RBAC/ABAC, object and tenant permissions, server-side enforcement, policy administration, auditing, and testing against privilege escalation, self-approval, and access vulnerabilities.

## 1. Learning objectives

After this lesson, you can:

- Define DSD, **role assignment**, **role activation**, **active session**, **conflicting roles**, and **cardinality constraint**.
- Distinguish **static separation of duties (SSD)** from **dynamic separation of duties (DSD)** as used in RBAC.
- Prove why session-level DSD **does not automatically guarantee** maker–checker rules on a transaction across multiple sessions.
- Design conflicting role pairs/sets, role activation policies, and effective permission sets derived strictly from **currently active roles**.
- Combine DSD with ABAC, tenant, ownership, ACL/ReBAC, resource state, and business conditions to protect sensitive actions.
- Implement SoD constraints in the session service, PEP/PDP, workflows, and transactions, including under concurrency/retries.
- Evaluate cases involving **role hierarchy, impersonation, delegation, service principals, multi-tenancy, and background jobs**.
- Handle revocation, stale sessions, policy changes, PDP/PIP failures, approval-flow bypasses, and break-glass abuse.
- Build a test matrix for DSD, maker–checker, BFLA/BOLA, cross-tenant, TOCTOU, and auditing with zero unauthorized side effects.

## 2. Business problem: one person with two conflicting duties

Suppose a payment system has these actions:

| Action | Effect | Commonly assigned role |
| --- | --- | --- |
| `payment:create` | Create a payment request | `payment_preparer` |
| `payment:edit` | Edit a draft | `payment_preparer` |
| `payment:submit` | Submit a request for approval | `payment_preparer` |
| `payment:approve` | Approve a payment order | `payment_approver` |
| `payment:release` | Release funds | `treasury_releaser` |
| `payment:audit` | View control trails | `auditor` |

Having a valid account **does not mean** a person is allowed to perform every action. Similarly, having both create and approve permissions across assigned roles does not mean the system should allow **simultaneous activation** of both permissions.

### Two goals that must be kept distinct

**Goal A — Session-level DSD:** Lan may be **assigned** `payment_preparer` and `payment_approver`, but within **a single session**, she may only activate one of the two roles (if policy marks them conflicting).

**Goal B — Per-transaction maker–checker:** Whoever created or submitted `payment-P42` must not approve **P42 itself**, even if they log out, open a new session, or switch active roles.

Goal B is **not automatically guaranteed** by session-level DSD alone. It requires checking the actor/creator/submission history on **the exact resource** at approval time, and storing that state in a trusted source.

## 3. Core terminology

| Term | Exact meaning | Example |
| --- | --- | --- |
| **Assigned role** | Role granted to a user/tenant principal | Lan is assigned both preparer and approver |
| **Active role** | Role activated in the current session | Current session only activates preparer |
| **Session** | RBAC session context containing user and active roles | `session-A-1` |
| **Permission** | Right to execute an action within a defined scope | `payment:approve` |
| **Role conflict set** | Group of roles not allowed to be active together under a constraint | {preparer, approver} |
| **DSD constraint** | Condition limiting the active roles set | Cannot have both preparer and approver active simultaneously |
| **SSD constraint** | Constraint on **role assignment** | Cannot assign both roles to the same principal |
| **Maker** | Actor who creates/initiates the business operation | Lan creates P42 |
| **Checker** | Actor who inspects/approves the business operation | Minh approves P42 |
| **Object/transaction SoD** | Exclusion condition tied to **the specific transaction and history** | P42.approver ≠ P42.creator |
| **SoD obligation** | Additional requirement that must be enforced | MFA, approval evidence, 2 approvers |
| **PDP/PEP** | Authorization decision point / enforcement point | PDP returns policy decision; PEP blocks operation |

"Dynamic" here primarily refers to **role activation state changing across sessions/times**, rather than meaning every two-person approval requirement is automatically DSD by RBAC definition.

## 4. SSD vs. DSD: at what point do they differ?

**Static separation of duties (SSD)** restricts **simultaneous assignment** of conflicting roles to a subject within policy scope. **Dynamic separation of duties (DSD)** restricts **simultaneous activation** of conflicting roles within a session.

| Scenario | SSD | Session-level DSD |
| --- | --- | --- |
| Lan is assigned preparer and approver in the same tenant | Rejected under SSD policy forbidding this pair | Assignment may be permitted |
| Lan activates both in the same session | Theoretically cannot happen if SSD blocked assignment | **Must be rejected** |
| Lan has session 1 with active preparer, session 2 with active approver | Cannot happen if both are unassigned | **Not necessarily blocked** by per-session-only DSD |
| Lan creates P42 then approves P42 in another session | SSD can make this impossible if roles are strictly separated | Session DSD **is insufficient**; per-P42 maker–checker is needed |
| Switching active roles per shift | Must change assignments if policy forbids dual assignment | Can switch roles via valid session/activation |
| Policy introduces privileged actions outside roles | Still needs action/object/context controls | Still needs action/object/context controls |

### Selection rationale

- **SSD:** the organization wants **a principal never to receive two conflicting roles** within the same scope.
- **DSD:** the organization accepts a principal rotating duties, provided they **do not activate them simultaneously** in a session.
- **Object-/history-based SoD:** the organization wants **two different people participating in the same transaction** regardless of assignments and sessions.

All three approaches can be combined. Do not rename a maker–checker rule to "DSD" and assume role activation is solved, or vice versa.

## 5. Modeling DSD with role sets and cardinality

In an RBAC model, a DSD constraint can be described as:

```text
ConflictSet = { payment_preparer, payment_approver }
Cardinality = 2

Constraint:
  number of roles in ConflictSet currently active in the same session < 2
```

This means at most **one** of the two roles may be activated. For a three-role set with `Cardinality=2`, it likewise means two or more roles from the set cannot be active at once.

Notation:

\[
\left|\operatorname{ActiveRoles}(s)\cap C\right| < k
\]

Where `s` is the session, `C` is the conflicting role set, and `k` is the cardinality threshold. This expresses the illustrative constraint meaning "cannot simultaneously activate `k` roles from the set." Depending on the library/standard, declaration structures may vary; verify semantics, especially when applying role hierarchy.

### Three-role example

```text
C = {payment_preparer, payment_approver, treasury_releaser}
k = 2

Active={payment_preparer}               -> valid
Active={payment_approver}               -> valid
Active={treasury_releaser}              -> valid
Active={payment_preparer,payment_approver} -> invalid
Active={payment_preparer,report_viewer} -> valid if report_viewer is not in C
```

If the organization wants to allow preparer and approver to be active together while forbidding **all three** simultaneously, it can declare `k=3` for the three-role set. However, this choice may **fail to achieve maker–checker security goals**: a single user still holds both create and approve permissions in the same session. Cardinality must come from business risk analysis, not merely the number of roles in the organization.

## 6. Distinguishing AssignedRoles and ActiveRoles

A typical implementation bug:

```text
AssignedRoles(Lan, tenant-A) = {preparer, approver}
ActiveRoles(session-1)       = {preparer}

Approve API checks whether assignedRoles contains approver -> ALLOW.
```

If DSD's goal is to use the session's **active roles**, the API above broke the constraint: even though approver **is not activated**, the caller was able to use approver's permission.

A session's effective permissions must be derived from active roles:

```text
SessionPermissions(s) =
  UNION Permissions(r) for r in ActiveRoles(s)
  after applying role hierarchy and relevant policy constraints
```

**Note:** `ActiveRoles(s)` must be a valid subset of assigned roles in **the correct tenant** without violating DSD. Do not query the PDP using all assigned roles and merely filter the UI by active roles.

### UI role switchers are not a security boundary

A menu saying "Working as Preparer" is only meaningful if:

1. The backend confirms the user is assigned that role.
2. The backend checks DSD before activation.
3. The session stores active roles in a trusted source.
4. The PEP uses **active role permissions** for each request.
5. No other endpoint bypasses role activation and uses assigned permissions.

A client sending `activeRoles=["approver"]` does not make that role active; the backend must verify and update state per contract.

## 7. Tenant-scoped DSD

Lan may have `payment_preparer` in tenant A and `payment_approver` in tenant B. Do not merge those two roles into a system-wide permission set applied across all transactions.

```text
account-17 (Lan):
  tenant-A / tp-A-17 / assigned=[preparer, approver]
  tenant-B / tp-B-17 / assigned=[viewer]

session-A:
  tenant=A
  principal=tp-A-17
  active=[preparer]
```

In tenant B, tenant A's `approver` role **does not exist as a usable permission**. If tenant A has a DSD conflict {preparer, approver}, the constraint must reference **tenant A's** role definitions/scope, not compare client-submitted role names.

### Check membership before activation

Minimum flow:

1. Authentication verifies the actor.
2. Resolve the tenant and active tenant principal.
3. Load the principal's current role assignments in the tenant.
4. Load DSD constraints applicable to the tenant/resource/process scope.
5. Verify the proposed active roles set does not violate constraints.
6. Persist protected session role state, version, and audit.
7. The PEP uses that session role state when verifying action/object.

Do not infer the effective tenant from a self-declared `X-Tenant-ID` header. Nor allow session-A to activate B's roles by changing a tenant parameter in the URL.

## 8. Designing safe role activation

Internal API example:

```http
POST /api/tenants/tenant-A/session/active-roles
Authorization: Bearer <valid-session-token>
Content-Type: application/json

{"roleIds":["payment_preparer"]}
```

This is only a **request to change active roles**, not proof that the role is already activated. The backend needs to:

- Verify actor/session, tenant principal, and membership status.
- Verify all requested roles are **assigned** in the right tenant and not revoked.
- Check role hierarchy and related effective permissions.
- Check all DSD constraints against **the post-change active roles set**, not just each individual role.
- Ensure session state updates atomically, preventing two concurrent activation requests from bypassing constraints.
- Record active role version/revision, expiry, and audit per policy.
- When constraints cannot be evaluated due to PDP/PIP failure, do not grant activation.

### Do not activate a new role before removing the old role

If a session currently has `preparer` active and wants to switch to `approver`, a single operation can **atomically replace** the active roles set:

```text
before = {payment_preparer}
requested = {payment_approver}
after = {payment_approver}

Validate(after) -> commit after
```

Do not perform `add(approver)` followed by `remove(preparer)` as two independent operations if the gap in between leaves two conflicting roles simultaneously active. Use compare-and-swap/session versioning or an appropriate transaction to prevent lost updates.

### Changing roles does not erase workflow history

After Lan switches from preparer to approver, the history `payment-P42.created_by=Lan` must remain intact. A role switch **does not erase the maker trail** and cannot make Lan eligible to self-approve P42.

## 9. Session-level DSD and transaction history: the most critical limitation

Consider this flow:

```mermaid
sequenceDiagram
    participant L as Lan
    participant S1 as Session 1
    participant S2 as Session 2
    participant P as Payment P42
    L->>S1: Activate payment_preparer
    S1->>P: Create P42 (maker=Lan)
    L->>S1: End session
    L->>S2: Activate payment_approver
    S2->>P: Request approve P42
    Note over S2,P: Session DSD may be valid
    P-->>S2: Maker-checker policy must DENY
```

In both sessions, `ActiveRoles` never simultaneously contains two conflicting roles. Thus, **standard session-level DSD is not violated**, yet the **maker ≠ checker** rule on P42 would be violated if the system allowed approval.

### Who should the transaction rule be based on?

A sample policy:

```text
CanApprove(payment, actor) =
  HasActivePermission(actor.session, "payment:approve")
  AND PaymentTenantAndScopeAllowed
  AND payment.state == "SUBMITTED"
  AND payment.created_by_actor_id != actor.account_id
  AND payment.submitted_by_actor_id != actor.account_id
  AND RequiredApprovalsAndABACConditionsSatisfied
```

This is an **illustrative business choice**. Some organizations forbid only the creator; others forbid editors, document preparers, or anyone who participated in an earlier step. Define **the object- and history-based conflicting role/action set** rather than arbitrarily checking only `created_by` if the real process requires more lineage.

### Account, tenant principal, and the actual acting human

If Lan has two tenant principals or uses delegated access, comparing only `tenantPrincipalId` may fail to detect the same actor. For maker–checker preventing self-approval by the same person, workflows generally need to store **a trusted actor identity and tenant context**, and define how impersonation/delegation, service principals, and shared accounts are handled.

One cannot prove "two accounts belong to two different humans" solely from IDs if the system allows multi-account registration or credential sharing. Identity governance processes, prohibiting shared accounts, delegation checks, and audits may be needed depending on organizational requirements.

## 10. Classifying SoD by enforcement scope

| Control type | Constraint | Data that must be stored/checked |
| --- | --- | --- |
| **SSD assignment-level** | Do not simultaneously grant conflicting roles | Role assignments + conflict policy |
| **DSD session-level** | Do not simultaneously activate conflicting roles | Active session roles + constraints |
| **Action-level DSD** | Do not execute certain actions under the wrong active capacity | Mapped action + session context |
| **Transaction-level / maker–checker** | One actor cannot perform two conflicting steps on the same object | Creator/submitter/approver history |
| **Workflow-stage SoD** | Each step needs the appropriate actor, role, and evidence | Workflow state + step assignments |
| **Multi-party approval** | Sufficient independent approvers required before release | Approval records, distinct identities, quorum |
| **Delegated/break-glass SoD** | Exceptions must be approved, bounded, and audited | Approval, TTL, actor/impersonator |

**Terminology note:** the labels action-level, transaction-level, and workflow-stage in the table reflect **architectural practice** in this lesson. They are not necessarily formally defined subsets like session-level DSD across every RBAC standard.

## 11. Role hierarchy and effective permissions

An RBAC system with a role hierarchy:

```text
finance_manager
    -> inherits payment_preparer
    -> inherits payment_approver
```

If DSD checks only **active role names**:

```text
ActiveRoles(session) = {finance_manager}

Neither "payment_preparer" nor "payment_approver" appears
in the directly stored ActiveRoles.
```

Yet the `finance_manager` role may carry both permissions through inheritance. The constraint "do not use two conflicting functions in the same session" can be broken if the policy only compares direct role pairs without examining **effective roles/permissions**.

### Safe design options

1. Define role hierarchy/DSD semantics intentionally: which composite roles are allowed to inherit conflicting permissions?
2. At activation time, check the **effective/authorized role closure** or corresponding business-permission constraints supported by the engine.
3. Do not let a composite role accidentally become a DSD bypass path.
4. If a manager role needs approval capability in special cases, separate the explicit action/exception policy rather than bundling all permissions into a default role.
5. Check both role assignments and role definition changes, since modifying a single parent role can put hundreds of sessions in violation of a constraint.

**There is no universal technical rule** that "every effective permission is equivalent to role activation": different RBAC engines compute hierarchy differently. Write tests for the actual behavior of your implementation and ensure it meets approved separation objectives.

## 12. Relationship between SoD, RBAC, ABAC, and ReBAC

DSD is typically placed inside RBAC, but real action decisions also depend on other dimensions:

```text
subject:
  account_id = account-17
  tenant_principal_id = tp-A-17
  active_roles = [payment_approver]

action:
  payment:approve

resource:
  id = payment-P42
  tenant_id = tenant-A
  created_by_account_id = account-17
  state = SUBMITTED
  amount = 120000000

context:
  session_id = session-A-2
  authentication_strength = mfa
```

Even when `payment_approver` is a valid active role, P42 **must be denied** if policy forbids the creator from self-approving.

| Model | Check in the scenario above |
| --- | --- |
| Authentication | Does the actor have a valid identity/session? |
| RBAC/DSD | Is the approver role assigned and active without conflict? |
| ABAC | Do payment state, amount, risk, MFA, and region satisfy policy? |
| ReBAC/ACL | Is the approver assigned to that project/payment? |
| Tenant isolation | Do the actor principal and payment belong to the right tenant? |
| History-based SoD | Did the actor participate as maker/editor/submitter against policy? |
| PDP/PEP | Is there a final Permit and obligations satisfied before commit? |

**Do not treat `hasApproverRole=true` as sufficient** to bypass role activation, object scope, maker–checker, or tenant policies.

## 13. Designing a state machine to protect maker–checker

A workflow:

```mermaid
flowchart LR
    D["DRAFT"] -->|"payment:submit (maker)"| S["SUBMITTED"]
    S -->|"payment:approve (checker)"| A["APPROVED"]
    S -->|"payment:reject"| R["REJECTED"]
    R -->|"payment:revise"| D
    A -->|"payment:release (releaser)"| L["RELEASED"]
    A -->|"payment:cancel"| C["CANCELLED"]
```

Each transition needs:

| Transition | Role/action | Core SoD condition |
| --- | --- | --- |
| Create → DRAFT | Active preparer + `payment:create` | Record trusted maker actor |
| DRAFT → SUBMITTED | Active preparer + `payment:submit` | Record submitter; not client-supplied |
| SUBMITTED → APPROVED | Active approver + `payment:approve` | Checker differs from maker/submitter per policy |
| SUBMITTED → REJECTED | Active reviewer + `payment:reject` | Object permission and valid reason |
| APPROVED → RELEASED | Active releaser + `payment:release` | May forbid releaser from being approver |
| Any eligible → CANCELLED | `payment:cancel` | Scope, state, retention, approval |

A workflow may require **two different checkers** for payments above a threshold, or prohibit the approver from releasing funds. Those are constraints **dynamic on amount, state, actor history, and time**, and must be specified explicitly.

### Do not use session state instead of durable history

`created_by`, `submitted_by`, and approval history must be recorded from a trusted identity source, with versioning and auditing. Do not only store `lastActiveRole` in the session: sessions expire, while business accountability does not vanish.

### Self-approval across multiple steps

If Lan creates P42, Minh approves it, and later Lan is granted release permission, the policy might:

- Allow it if it only requires maker ≠ checker.
- Or deny it if it requires maker, checker, and releaser to be **three distinct actors**.

Both configurations can be valid depending on business requirements. What is mandatory is that **the policy is documented and checked at the exact transition**, rather than inferring extra rights from the APPROVED state.

## 14. Quorum, multiple approvers, and distinctness

A large payment may require **two independent approvals**:

```text
payment: P99
requiredApprovalCount: 2
makerActor: Lan

approval-1: Minh
approval-2: Hoa

AllowedToRelease if:
  at least 2 valid approvals
  belonging to at least 2 distinct actors
  no actor excluded by maker-checker policy
  approvals have not been revoked/invalidated
  current amount/version still match
```

**Two records do not mean two approvers.** Minh clicking approve twice, or the same account approving across two browsers, does not create two independent approvals.

### Quorum policy must clearly specify

- Minimum number of approvers?
- Are reviewers required to belong to **different groups/roles**?
- Is the checker of one step prohibited from also being the releaser?
- Do approvals expire or become invalidated when the payment is edited?
- If the amount changes from a lower tier to a higher tier, how many people must re-approve?
- If an approver's access is revoked after approving, is their prior approval still valid?
- Are break-glass exceptions allowed, and who approves exceptions?

Every question must have an explicit **business policy**; do not improvise logic from an `approved=true` flag.

## 15. Placing SoD in PEP/PDP with proper context

Overall flow:

```mermaid
flowchart TD
    A["Actor sends payment:approve"] --> B["Authentication: identity/session"]
    B --> C["Resolve trusted tenant principal"]
    C --> D["Load session active roles + role constraints"]
    D --> E{"Session DSD valid?"}
    E -- "No" --> DENY["Do not execute + audit"]
    E -- "Yes" --> F["Load payment, creator, submitter, state, version"]
    F --> G["PDP evaluate: action + RBAC + object + ABAC + SoD history"]
    G --> H{"PERMIT and obligations valid?"}
    H -- "No / error" --> DENY
    H -- "Yes" --> I["Conditional approval transaction"]
    I --> J{"State/actor/SoD still valid at commit?"}
    J -- "No" --> RETRY["Abort/conflict, re-evaluate"]
    J -- "Yes" --> K["Write approval + state + audit/outbox"]
```

An architecture may centralize all checks in the PDP, or check session activation in an authentication/authorization service first and then enforce maker–checker policy in the domain layer. Either way:

- Every condition **must be verified on the server**.
- Payment actor history must come from an authoritative DB/PIP.
- The PEP only executes upon receiving a **valid Permit** and when mandatory obligations can be fulfilled.
- Never default a PDP timeout or invalid response to Allow.
- Side effects require transactions/conditional checks to avoid checking right but committing wrong after data changes.

### Illustrative policy input

```json
{
  "subject": {
    "actorId": "account-24",
    "tenantId": "tenant-A",
    "tenantPrincipalId": "tp-A-24",
    "activeRoleIds": ["payment_approver"],
    "roleStateVersion": 17
  },
  "action": "payment:approve",
  "resource": {
    "type": "payment",
    "id": "payment-P42",
    "tenantId": "tenant-A",
    "createdByActorId": "account-17",
    "submittedByActorId": "account-17",
    "state": "SUBMITTED",
    "amountMinorUnits": 120000000,
    "version": 8
  },
  "context": {
    "requestId": "req-821",
    "authenticationStrength": "mfa",
    "policyVersion": "payment-sod-v4"
  }
}
```

This is an **illustrative internal JSON contract**, not a universal schema for all PDPs/AuthZEN. The `activeRoleIds` field comes from the **server session store**, not from the client; `createdByActorId`, `state`, and `amountMinorUnits` come from the payment DB. The PDP adapter must validate the actual response schema of the protocol in use.

## 16. Data schema for session role activation

In an RBAC application, assigned roles and active roles must have **semantically separate data sources**. Abbreviated PostgreSQL example:

```sql
CREATE TABLE tenant_principals (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    account_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'SUSPENDED', 'REVOKED')
    ),
    entitlement_version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tenant_roles (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    code TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'DISABLED')
    ),
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, code)
);

CREATE TABLE role_assignments (
    tenant_id UUID NOT NULL,
    principal_id UUID NOT NULL,
    role_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'REVOKED')
    ),
    PRIMARY KEY (tenant_id, principal_id, role_id),
    FOREIGN KEY (tenant_id, principal_id)
      REFERENCES tenant_principals (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES tenant_roles (tenant_id, id)
);

CREATE TABLE authz_sessions (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    principal_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'EXPIRED', 'REVOKED')
    ),
    role_state_version BIGINT NOT NULL DEFAULT 1,
    expires_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, principal_id)
      REFERENCES tenant_principals (tenant_id, id)
);

CREATE TABLE active_session_roles (
    tenant_id UUID NOT NULL,
    session_id UUID NOT NULL,
    role_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, session_id, role_id),
    FOREIGN KEY (tenant_id, session_id)
      REFERENCES authz_sessions (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES tenant_roles (tenant_id, id)
);

CREATE TABLE dsd_conflict_sets (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    name TEXT NOT NULL,
    threshold SMALLINT NOT NULL CHECK (threshold >= 2),
    status TEXT NOT NULL CHECK (
      status IN ('ACTIVE', 'DISABLED')
    ),
    policy_version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE dsd_conflict_members (
    tenant_id UUID NOT NULL,
    conflict_set_id UUID NOT NULL,
    role_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, conflict_set_id, role_id),
    FOREIGN KEY (tenant_id, conflict_set_id)
      REFERENCES dsd_conflict_sets (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
      REFERENCES tenant_roles (tenant_id, id)
);
```

**This is an educational model, not a complete production schema.** It omits identity provider mappings, role-permission tables, session token binding, audit/outbox, approvals, policy-approval history, or constraints checking member counts per conflict set. Invariants that cannot be expressed via simple FKs must be enforced by services/transactions/triggers and tests.

### Why is an active session table needed?

Role assignments answer "which roles is the principal **eligible to select**"; `active_session_roles` answers "which roles is this session **currently executing with**." A role assignment table alone is not enough to prove DSD is enforced. Conversely, an active role row must be verified to be a subset of current assignments; the schema alone does not stop an admin or bug from inserting an unassigned role.

### Session scope

In the sample schema, sessions are keyed by `(tenant_id, id)`. A system may use one account-wide login session and multiple tenant sub-sessions, but must ensure **active role state and effective tenant** never leak across boundaries. Depending on policy, additional cross-session constraints may exist; **standard per-session DSD does not automatically apply across all sessions of the same account**.

## 17. Checking role conflicts before committing activation

Given session `S42` in tenant A requesting active role set = {`payment_preparer`}. DSD constraints can be evaluated as:

```text
for each enabled conflictSet in tenant:
    activeWithinSet =
      count(distinct proposedEffectiveRoles intersect conflictSet.roles)

    if activeWithinSet >= conflictSet.threshold:
        REJECT activation

ACCEPT only when:
    principal active;
    session active, not expired;
    all proposed roles assigned and active;
    no hierarchy/policy violations;
    DSD constraint has a valid version;
    session role set updated atomically.
```

An illustrative query **to detect conflicting sets**, assuming input role IDs have been validated by the service:

```sql
WITH proposed_roles AS (
  SELECT DISTINCT unnest(:proposed_role_ids::uuid[]) AS role_id
),
violations AS (
  SELECT
    c.id AS conflict_set_id,
    COUNT(DISTINCT p.role_id) AS active_count,
    c.threshold
  FROM dsd_conflict_sets AS c
  JOIN dsd_conflict_members AS m
    ON m.tenant_id = c.tenant_id
   AND m.conflict_set_id = c.id
  JOIN proposed_roles AS p
    ON p.role_id = m.role_id
  WHERE c.tenant_id = :effective_tenant_id
    AND c.status = 'ACTIVE'
  GROUP BY c.id, c.threshold
  HAVING COUNT(DISTINCT p.role_id) >= c.threshold
)
SELECT * FROM violations;
```

**Meaning:** the query returns violating conflict sets; an empty result only proves **no violations among the queried sets**, not that the proposed roles are assigned, the principal is active, role hierarchy was handled, or policy evaluation succeeded.

### The role hierarchy issue

If `proposed_role_ids` only contains direct roles while a manager role inherits both preparer and approver, the query above can miss the conflict. Use **effective role closure** or a policy engine supporting hierarchy/DSD accordingly, and test composite roles carrying conflicting permissions.

### Race condition during two concurrent activations

```text
Request 1: activate preparer
Request 2: activate approver

Both read ActiveRoles={}
Both check one role -> both valid
Both add their role
Final ActiveRoles={preparer, approver} -> DSD violation.
```

Solution: serialize changes by **session ID**, such as `SELECT ... FOR UPDATE` on the `authz_sessions` row in a transaction, reload current roles, check the proposed set, then **replace all active roles** and increment `role_state_version`. If using a distributed session store, use equivalent compare-and-swap/atomic scripts.

## 18. Conditional transaction to replace active roles

A database transaction flow:

```sql
BEGIN;

-- Lock the session row so two activations cannot overwrite each other.
SELECT principal_id, status, role_state_version, expires_at
FROM authz_sessions
WHERE tenant_id = :tenant_id
  AND id = :session_id
FOR UPDATE;

-- Within the same transaction/service:
-- 1. Verify session/principal are active and not expired.
-- 2. Verify all proposed roles have ACTIVE role assignments.
-- 3. Compute effective role closure and check all DSD constraints.
-- 4. Verify policy_version/freshness; if unverifiable, ROLLBACK.

DELETE FROM active_session_roles
WHERE tenant_id = :tenant_id
  AND session_id = :session_id;

-- INSERT validated role IDs using parameterized statements.
-- Do not use raw role names/SQL identifiers from the request.

UPDATE authz_sessions
SET role_state_version = role_state_version + 1
WHERE tenant_id = :tenant_id
  AND id = :session_id
  AND role_state_version = :expected_role_state_version;

-- If affected rows != 1 or any condition fails:
-- ROLLBACK, do not return success.
COMMIT;
```

This is a **procedural skeleton**, not runnable SQL as-is because the validation and INSERT steps still must be implemented; do not copy it and assume it is secure. The active roles state must be updated as a single logical unit, alongside mandatory audit/outbox writes in the transaction or an equivalent mechanism.

**Isolation note:** locking the session prevents races between activations on the same session, but if role assignments or policies are modified concurrently in another transaction, you must have entitlement versioning, appropriate locking, or revalidation at permission-use time per SLA. Do not treat role-state version as the version of **every** authorization source.

## 19. SQL schema for payments and approval history

To enforce **maker–checker across multiple sessions**, durable actor history must be stored on the resource:

```sql
CREATE TABLE payments (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    created_by_account_id UUID NOT NULL,
    submitted_by_account_id UUID,
    amount_minor_units BIGINT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN (
        'DRAFT', 'SUBMITTED', 'APPROVED',
        'REJECTED', 'RELEASED', 'CANCELLED'
      )
    ),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE payment_approvals (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    payment_id UUID NOT NULL,
    approver_account_id UUID NOT NULL,
    approver_tenant_principal_id UUID NOT NULL,
    decision TEXT NOT NULL CHECK (
      decision IN ('APPROVED', 'REJECTED')
    ),
    payment_version BIGINT NOT NULL,
    policy_version TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, payment_id)
      REFERENCES payments (tenant_id, id)
);

-- One valid decision per actor per approval round
-- is an example business constraint; when supporting multiple rounds/re-approvals,
-- add approval_round, validity status, or version.
```

`created_by_account_id` and `submitted_by_account_id` must be set from the **authenticated actor** at creation/submission time, not taken from the client body. A stable internal identity mapping is needed; if accounts/identities can be merged, split, or deleted, a process is required to preserve audit identity and SoD.

### Why store both account and tenant principal?

`approver_tenant_principal_id` helps verify tenant-scoped role/action checks; `approver_account_id` helps compare maker–checker by internal actor across sessions. If the system allows **impersonation**, logs also need to record the **impersonating actor** and **effective principal** to prevent someone from self-approving under another user's identity. Defining "genuinely different people" may require identity governance controls beyond these columns.

## 20. Conditional approve preventing self-approval and lost updates

Suppose an approve step requires:

- Payment is in `SUBMITTED`.
- Authenticated actor has active `payment_approver` and `payment:approve` permission in the right tenant/object.
- Actor **differs from** `created_by_account_id` and `submitted_by_account_id`.
- Amount, approval conditions, and context satisfy policy.
- Resource has not changed since evaluation.

Illustrative SQL write guard:

```sql
UPDATE payments
SET state = 'APPROVED',
    version = version + 1
WHERE tenant_id = :effective_tenant_id
  AND id = :payment_id
  AND state = 'SUBMITTED'
  AND version = :expected_version
  AND created_by_account_id <> :verified_actor_account_id
  AND (
    submitted_by_account_id IS NULL
    OR submitted_by_account_id <> :verified_actor_account_id
  )
RETURNING id, state, version;
```

**Important:** this SQL statement only enforces part of the **workflow + maker–checker** invariants at write time. It **does not check** active roles, session DSD, project membership, approval count, owner, amount thresholds, or PDP decisions. Those conditions must be checked at the policy layer and protected consistently at commit time.

### Single transaction for approval

In a workflow requiring **one checker**:

1. Load `payments` by `(tenant_id, id)`, locking the row or using appropriate version fencing.
2. Re-verify role activation, action permission, resource scope, and maker–checker against authoritative data.
3. Only if authorized, update state conditionally.
4. Insert `payment_approvals` and audit/outbox **in the same transaction** as the state change.
5. Return success **after commit**, never before.

In a workflow requiring **two checkers**, the first approval step **must not** set state to `APPROVED` immediately. Record each individual approval, count distinct valid approvers, and only transition state when quorum is reached per policy. When payment amount/version changes, prior approvals may be invalidated according to approved rules.

### Two checkers approving concurrently

If two requests both read "already 1 approval" and both insert a second approval, the system may miscount, duplicate, or transition state twice. To check accurately:

- Lock the payment/workflow row when receiving approvals; or use serializable transaction isolation with controlled retries.
- Have a unique constraint on **tenant, payment, approval round, actor** for valid approvals if business logic requires it.
- Count **distinct actor identities** among valid approvals, not click counts or retry records.
- Use an idempotency key scoped by tenant/payment/action/actor.
- Recheck maker/submitter/previous approvers and version right before writing.
- For asynchronous webhooks/workers, protect ordering and commit outcomes just like synchronous requests.

## 21. TypeScript: evaluating role activation and action permissions

The following functions are **typed pseudocode** illustrating server-side checks, not an existing real-world API:

```ts
type AuthenticatedActor = {
  accountId: string;
  issuer: string;
  sessionId: string;
};

type RoleContext = {
  tenantId: string;
  principalId: string;
  sessionId: string;
  activeRoleIds: readonly string[];
  roleStateVersion: number;
  entitlementVersion: number;
};

type ConflictSet = {
  roleIds: readonly string[];
  threshold: number;
  policyVersion: string;
};

function assertDsdConstraints(
  activeEffectiveRoleIds: readonly string[],
  constraints: readonly ConflictSet[]
): void {
  const active = new Set(activeEffectiveRoleIds);
  for (const conflict of constraints) {
    if (!Number.isInteger(conflict.threshold) ||
        conflict.threshold < 2 ||
        conflict.threshold > new Set(conflict.roleIds).size) {
      throw new ConfigurationError("Invalid DSD constraint");
    }
    const conflicting = new Set(conflict.roleIds);
    let count = 0;
    for (const roleId of active) {
      if (conflicting.has(roleId)) count++;
    }
    if (count >= conflict.threshold) {
      throw new ForbiddenError("Conflicting active roles");
    }
  }
}

async function changeActiveRoles(
  actor: AuthenticatedActor,
  requestedTenantId: string,
  requestedRoleIds: readonly string[]
): Promise<RoleContext> {
  const tenantId = parseTenantId(requestedTenantId);
  const roleIds = validateRequestedRoleIds(requestedRoleIds);

  // Transaction ensures no two concurrent activations bypass constraints.
  return sessionStore.transactionForUpdate(
    { sessionId: actor.sessionId, tenantId },
    async tx => {
      const principal = await tx.principals.findActive({
        actorAccountId: actor.accountId, tenantId
      });
      if (!principal) throw new ForbiddenError();
      const session = await tx.sessions.findActiveOwnedByActor({
        sessionId: actor.sessionId,
        actorAccountId: actor.accountId,
        principalId: principal.id,
        tenantId
      });
      if (!session) throw new ForbiddenError();

      const assigned = await tx.roles.findCurrentAssignments({
        tenantId, principalId: principal.id
      });
      requireSubset(roleIds, assigned);

      const effectiveRoles = await tx.roles.expandEffectiveRoles({
        tenantId, directActiveRoleIds: roleIds
      });
      const constraints = await tx.policy.getCurrentDsdConstraints({
        tenantId, principalId: principal.id
      });
      assertDsdConstraints(effectiveRoles, constraints);

      const updated = await tx.sessions.replaceActiveRolesIfCurrent({
        sessionId: session.id,
        tenantId,
        expectedRoleStateVersion: session.roleStateVersion,
        activeRoleIds: roleIds
      });
      if (!updated) throw new ConflictError();

      await tx.audit.insertRoleActivation({
        actorAccountId: actor.accountId,
        tenantId,
        sessionId: session.id,
        activeRoleIds: roleIds,
        result: "ACTIVATED"
      });
      return updated;
    }
  );
}
```

**Technical limitations:** `transactionForUpdate`, `requireSubset`, `expandEffectiveRoles`, and repository methods are hypothetical interfaces. Production must handle missing actors/principals, rollbacks, competing policy changes, and session/token freshness; `getCurrentDsdConstraints` must return verified, versioned data. Returning `updated` is only safe if the transaction has genuinely committed.

### Use only active roles for permissions

A PEP must not:

```ts
// WRONG when DSD relies on role activation:
const permissions = await roleStore.permissionsForAllAssignedRoles(principal);
```

Instead, use the **effective permissions from valid active roles**, and still check object/tenant/context:

```text
SessionEffectivePermissions =
  Permissions(ValidatedActiveRoles)

CanPerformAction =
  SessionEffectivePermissions includes requestedAction
  AND TenantAndObjectScopeAllowed
  AND WorkflowSoDAllowed
  AND ABACAndContextConditionsAllowed
```

## 22. TypeScript: PEP protecting approval by the right person

Payment approval endpoint example:

```ts
type Decision =
  | { effect: "PERMIT"; obligations?: unknown[] }
  | { effect: "DENY" | "NOT_APPLICABLE" }
  | { effect: "INDETERMINATE"; reason?: string };

async function approvePayment(req: Request, res: Response) {
  const actor = await authentication.requireVerifiedActor(req);
  const tenantId = parseTenantId(req.params.tenantId);
  const paymentId = parsePaymentId(req.params.paymentId);

  const principal = await tenantPrincipals.findActive({
    actorAccountId: actor.accountId, tenantId
  });
  if (!principal) throw new ForbiddenError();

  const sessionRoles = await sessions.findCurrentRolesForActor({
    actor,
    tenantId,
    principalId: principal.id
  });
  if (!sessionRoles) throw new ForbiddenError();

  const activeStateValid = await dsdPolicy.validateSessionRoleState({
    principal, sessionRoles, tenantId
  });
  if (!activeStateValid) throw new ForbiddenError();

  const payment = await payments.findOne({ tenantId, paymentId });
  if (!payment) throw new NotFoundError();

  // Check actor history even if session only has approver active.
  if (payment.createdByAccountId === actor.accountId ||
      payment.submittedByAccountId === actor.accountId) {
    throw new ForbiddenError();
  }

  let decision: Decision;
  try {
    const raw: unknown = await pdp.evaluate({
      subject: {
        accountId: actor.accountId,
        tenantId,
        tenantPrincipalId: principal.id,
        activeRoleIds: sessionRoles.activeRoleIds
      },
      action: "payment:approve",
      resource: {
        type: "payment",
        id: payment.id,
        tenantId: payment.tenantId,
        state: payment.state,
        amountMinorUnits: payment.amountMinorUnits,
        createdByAccountId: payment.createdByAccountId,
        submittedByAccountId: payment.submittedByAccountId,
        version: payment.version
      },
      context: {
        requestId: req.id,
        roleStateVersion: sessionRoles.roleStateVersion
      }
    });
    decision = parseValidatedDecision(raw);
  } catch (error) {
    await audit.recordPdpUnavailable({
      requestId: req.id, tenantId, paymentId, actorId: actor.accountId
    });
    throw new ServiceUnavailableError();
  }

  if (decision.effect === "INDETERMINATE") {
    throw new ServiceUnavailableError();
  }
  if (decision.effect !== "PERMIT") throw new ForbiddenError();

  const requiredObligations =
    obligationEnforcer.validate(decision.obligations);
  await obligationEnforcer.verifyPrerequisites(requiredObligations);

  const result = await paymentWorkflow.approveIfStillAuthorized({
    tenantId, paymentId,
    actorAccountId: actor.accountId,
    approverPrincipalId: principal.id,
    expectedVersion: payment.version,
    expectedRoleStateVersion: sessionRoles.roleStateVersion,
    obligations: requiredObligations,
    requestId: req.id
  });
  if (!result) throw new ConflictError();
  return res.status(200).json({
    paymentId: result.id,
    state: result.state,
    version: result.version
  });
}
```

**This is an architectural example, not ready-to-run production code.** `approveIfStillAuthorized` must revalidate **maker–checker, payment state, amount, tenant, active role/session, membership, policy, and mandatory obligations** at commit time or via an appropriate consistency mechanism. Checking `createdBy` at the start of the handler is only a precheck, **not a substitute for transactional invariants**.

When the PDP returns Permit based on a snapshot, the session role could be revoked or the payment modified before commit. Using `expectedVersion` for the payment alone **is insufficient** if roles/memberships/DSD policies live in another table/service. Version fencing, transaction locks, rechecks, or an evidenced consistency contract are needed.

### Do not trust client-supplied `approverId`

```json
{
  "paymentId": "P42",
  "approverId": "account-24",
  "approved": true
}
```

The backend **must not take the approver identity from the body** for SoD checks or history recording. The actor is the owner of the verified credential; delegation must have explicit evidence and cannot be legitimized by a self-declared ID string.

## 23. Illustrative Rego for approval conditions

A **Rego v1** example allowing an active approver to perform `payment:approve` if in the right tenant and not the maker/submitter. `input` must be constructed by a trusted server PEP/PIP:

```rego
package payments.approval

import rego.v1

default allow := false

valid_tenant if {
  input.subject.membership_active == true
  input.subject.tenant_id == input.resource.tenant_id
}

approver_role_active if {
  input.context.session_roles_verified == true
  input.context.dsd_session_valid == true
  some i
  input.subject.active_roles[i] == "payment_approver"
}

distinct_checker if {
  is_string(input.subject.account_id)
  is_string(input.resource.created_by_account_id)
  is_string(input.resource.submitted_by_account_id)
  input.subject.account_id != input.resource.created_by_account_id
  input.subject.account_id != input.resource.submitted_by_account_id
}

allow if {
  input.action == "payment:approve"
  valid_tenant
  approver_role_active
  distinct_checker
  input.resource.state == "SUBMITTED"
  input.context.authn_strength == "mfa"
  input.context.object_scope_allowed == true
}
```

**Limitations:** the sample is intentionally simple and does not check the role permission catalog, amount/quorum, legal holds, policy version, conflicting delegation, approval history, or multi-stage approvals. It demonstrates boolean conditions for teaching, not a production-complete policy. `session_roles_verified` and `dsd_session_valid` must be **server-verified** from trusted session/role stores; if the client sets them to `true`, the policy loses all meaning.

**Rego returns `allow=false` on non-match**, but the PDP/PEP adapter must still distinguish engine errors, timeouts, missing inputs, and malformed responses, and handle them **fail closed** per contract. Do not treat `false`/`undefined` as a sufficient rejection explanation without telemetry.

## 24. SoD rules for privilege-administration functions

Maker–checker does not apply only to money. Operations such as **granting roles, changing policies, and altering security configurations** also carry self-approval risk:

| Task | Maker | Checker | Suggested constraint |
| --- | --- | --- | --- |
| Propose admin role grant | Security operator | Independent security approver | Proposer cannot self-approve |
| Propose broader `allow` policy | Policy editor | Policy reviewer | Cannot self-publish privilege-expanding changes |
| Change MFA configuration | Identity admin | Change approver | Verify impact and rollback |
| Issue privileged API credentials | Credential operator | Credential approver | Do not self-issue and use |
| Add member to privileged team | Team manager | Privileged-team reviewer | Prevent adding self against policy |
| Approve refund | Refund operator | Refund reviewer | Actor differs from refund creator |

### Do not use an admin role to bypass SoD

A dangerous policy:

```ts
// WRONG if admins are still bound by maker–checker.
if (roles.includes("admin")) return allow();
if (request.createdBy !== actor.id) return allow();
```

Privileged operations must have action-specific policies, SoD, tenant/object scope, and approvals. If an organization has **break-glass**, that is a **separate exception path**, not a single `admin => allow all` line.

### Bypass via role assignment

If an actor can grant themselves `payment_approver` or disable DSD constraints, all session/approval controls can be defeated. Therefore, managing roles, permissions, and DSD policies also requires:

- Separate actions (`role:assign`, `policy:publish`, `dsd_constraint:update`).
- Authorization over target/tenant and grantable role scope.
- SoD/approval for privilege-increasing changes.
- Auditing of actor, before/after state, policy version, and validity.
- No self-granting or self-approving one's own changes when policy forbids it.

## 25. Impersonation, delegation, and multiple sessions

### Impersonation

A support agent may be authorized to act **on behalf of** a customer. If only `effective_user=customer` is recorded, the system may forget that the real actor is the support agent and let that agent self-approve a transaction they created.

Should store:

```text
authenticatedActorId = support-account-17
effectivePrincipalId = customer-tp-A-24
delegationId = approved-delegation-9
tenantId = tenant-A
action = payment:approve
```

Depending on policy, a valid approval may require the **real actor** to differ from the maker, the **effective subject** to hold approver permissions, and the delegation to permit that action. Do not treat impersonation as changing maker history identity.

### Delegation

An absent approver may delegate to someone else. Delegation must have:

- Authenticated delegator and delegatee principals.
- Tenant, object/process scope, action, and expiration.
- Valid delegation-granting authority; cannot delegate beyond grantable scope.
- Business-appropriate maker–checker checks on real actor/effective subject.
- Limits on delegation chains, cycle prevention, and no self-delegation if policy forbids it.
- Auditing of actor, delegator, delegatee, and reason.

**A delegation grant does not erase** maker/submitter history or allow two conflicting roles to be active in the same session.

### Multiple sessions on the same account

A user may open two tabs, two devices, or multiple tokens. Standard session-level DSD applies **per session**; if an organization needs to prevent conflicting active roles across **all concurrent sessions of an account**, that is a stronger constraint requiring **cross-session activation coordination** (account/tenant locking, versioning, expired session cleanup). Even then, it still **does not replace transaction history**: the user could create and then approve sequentially.

## 26. Service principals, queue workers, and SoD

Payment approval is usually performed by a human actor, but a worker may process requests asynchronously:

```text
API:
  actor = account-24
  tenantPrincipal = tp-A-24
  action = payment:approve
  payment = P42

Queue:
  ApprovedCommand {paymentId, initiatorAccountId, tenantId, ...}

Worker:
  executor = payment-worker-service
  requestedOnBehalfOf = account-24
```

If the worker has broad DB credentials and fills in `checker=payment-worker`, it can bypass the `actor ≠ maker` check. Controls:

1. The API authenticates the actor, checks request permissions, and creates a job with trusted provenance.
2. Queue/messages protect producer identity, tenant, and integrity; never trust client-submitted payloads.
3. The worker verifies service identity **and** initiator/effective principal.
4. Before side effects, the worker rechecks permissions, DSD/SoD, resource state, history, and expiry per policy.
5. Record the approval under the **valid initiating actor**, not a generic service name, while also auditing the executor.
6. Transition state only via a transaction/conditional update and ensure idempotency on retries.

### Long-queued jobs

An approval job is queued at t1, but the user's role is revoked at t2 before the worker runs. If policy requires permissions to remain valid at execution time, the job must be blocked. If the system uses time-bound signed approval authorizations, semantics and revocation must be clearly defined; **do not treat a queue message as a permanent Permit**.

## 27. Break-glass: controlled exceptions

In an emergency, an organization may need to act even when normal separation of duties is hard to meet. However, "break-glass" must be a **dedicated security process**, not an environment that disables all SoD.

A design may require:

- Strongly authenticated actor authorized to request break-glass.
- Business justification, incident/ticket ID, and specific scope.
- Short TTL; only selected actions and tenants/resources allowed.
- Prior approval or heightened monitoring/post-review based on risk.
- Immutable auditing, security alerts, and restricted log access.
- Automatic termination of permissions after TTL; no indefinite privileged roles.

**Do not put `if (isAdmin || emergency) allow()` in every endpoint** if `emergency` is a client flag. Policy requires a verified source, boundaries, and exception evidence.

### Break-glass does not erase legal/compliance duties

An exception may allow operational handling, but does not authorize deleting audits, skipping sensitive-data rules, or altering actor history. If business operations must execute a transaction with an SoD conflict, the system must record **exception type, decision-maker, scope, timestamp, and outcome**, then route it to post-hoc review per policy.

## 28. Caches, policy versions, and role revocation

A cached `PERMIT` may persist after a user switches active roles:

```text
t1: Session has approver active, PDP Permits payment:approve.
t2: Session switches to preparer.
t3: API uses cached Permit of approver to approve P42.
```

This breaks session-level DSD if the cache is not bound to **current role state**.

Authorization cache keys may need:

```text
actor + tenantPrincipal + tenant + sessionId
  + activeRoleStateVersion + entitlementVersion
  + action + resourceId + resourceVersion
  + workflowHistoryVersion + policyVersion
  + relevantContext
```

These are dimensions to consider, not a universal formula for every system. Approval history, role hierarchy, risk score, revocation, and group membership may reside in separate sources; cache TTL/invalidation must meet SLA.

### Do not use positive decisions after a role switch

- Role activation/deactivation must increment versions and invalidate permission/decision caches.
- Role revocation or tenant membership revocation must prevent the session from using stale permissions.
- Newly applied DSD policies must handle sessions whose currently active role combination has become invalid.
- An overly long cached `DENY` can cause false denials after granting permissions; freshness is needed for deny as well.
- For sensitive actions, consider re-evaluating right before commit.

### Auth tokens containing roles

A JWT containing a list of assigned roles at issuance may **not reflect current role activation or revocation**. If an architecture uses token snapshots, it needs short TTLs, version/session validation, or token exchange/refresh on role switches. Do not let the frontend tamper with token claims to "activate approver."

## 29. Auditing DSD and maker–checker

Audits must show who actually did what and **which controls were enforced**:

```json
{
  "eventType": "payment_authorization_evaluated",
  "requestId": "req-821",
  "actorAccountId": "account-17",
  "tenantPrincipalId": "tp-A-17",
  "tenantId": "tenant-A",
  "sessionId": "session-A-2",
  "activeRoleStateVersion": 17,
  "action": "payment:approve",
  "resourceId": "payment-P42",
  "resourceVersion": 8,
  "makerActorId": "account-17",
  "policyVersion": "payment-sod-v4",
  "decision": "DENY",
  "reasonCode": "MAKER_CHECKER_CONFLICT",
  "enforcementOutcome": "NOT_EXECUTED"
}
```

This is an **illustrative internal event**; not a mandatory schema. Role activation events should include **actor, tenant, session, old/new active roles, constraint/policy version, and result**. Approval events need actor/effective subject, maker/submitter, approval round, object version, decision, and commit outcome.

### Distinguishing three event layers

1. **Policy decision:** whether the PDP permitted, denied, or could not evaluate.
2. **Workflow enforcement:** whether payment state or approval records actually changed.
3. **Role-state mutation:** which roles were activated/revoked in the session at that time.

A `DENY` log does not prove safety if an approval was inserted or the payment was released. Tests and monitoring must verify **actual side effects**.

### Privacy and audit integrity

Maker/checker audits contain employee behavior and sensitive transaction data. Log only minimal necessary data, and protect access, retention, clock synchronization, and integrity against unauthorized modification/deletion. Do not log access tokens, session cookies, MFA keys, or unnecessary financial dossier details.

## 30. Common implementation mistakes

**1. Confusing SSD with DSD.** Forbidding dual assignment when policy only needs to prohibit simultaneous activation, or allowing dual assignment without checking activation.

**2. Computing permissions from assigned roles.** A user with only preparer active can still call `payment:approve` because approver is assigned.

**3. UI-only DSD.** A dropdown switches role colors, but the API does not verify session active roles.

**4. Checking DSD per individual role.** Two concurrent activations add conflicting roles because **the final proposed role set** was not checked.

**5. Ignoring hierarchy/composite roles.** A manager role inherits both create and approve permissions and bypasses the conflict set.

**6. Assuming session DSD prevents self-approval across two sessions.** An actor creates P42 in a preparer session and approves it in another approver session.

**7. Comparing makers solely by tenant principal.** An actor on the same account uses delegation/impersonation or another identity not evaluated per policy.

**8. Trusting `createdBy` or `approverId` in the body.** Client self-declares creator or approver to evade maker–checker.

**9. Checking only role, not tenant/object.** Approver A approves B's payment or a payment outside project scope.

**10. Skipping state conditions.** Approving an unsubmitted, already released, or cancelled document.

**11. Not checking transaction version.** Payment amount changes after Permit, yet the old approval is still used.

**12. Counting approvals instead of distinct actors.** One person approving twice fulfills a two-person quorum.

**13. Worker using service identity as checker.** The initiator self-approves through a broadly privileged queue/worker.

**14. Giving admins unconditional bypass.** An admin role self-publishes policies, self-assigns roles, or approves its own proposals.

**15. Stale session/cache after role switch.** A cached approver Permit persists after the session switches to preparer.

**16. Missing PDP/PIP error handling.** Timeouts or unmatched role policies default to Allow.

**17. Leaving DSD policy edits unprotected.** A constrained user edits the conflict set to approve their own transaction.

**18. Unaudited/TTL-less break-glass.** A client emergency flag erases all boundaries.

**19. Logging only HTTP status.** No visibility into role state, maker/checker, or commit-time side effects.

**20. Protecting only REST.** GraphQL, RPC, batch import, cron, or workers still expose a direct path to the use case without SoD checks.

## 31. Dynamic separation of duties test matrix

Setup:

- Tenant A has Lan (`account-17`, `tp-A-17`), Minh (`account-24`, `tp-A-24`), and Hoa (`account-31`, `tp-A-31`).
- Lan is **assigned** both `payment_preparer` and `payment_approver` but is constrained by DSD **never to activate both simultaneously**.
- Minh is assigned and has active approver, with approval permission on project A1; Hoa is assigned releaser.
- Tenant B has separate role assignments and payments; Lan has no approval permission in B.
- `P42` in A, creator/submitter Lan, `SUBMITTED`, version 8.
- `P43` in A, creator Minh, `SUBMITTED`, version 3.
- `P44` in A, creator Hoa, `DRAFT`; `PB1` belongs to tenant B.
- Supports simulating two sessions, role inheritance, PDP/PIP timeouts, account revocation, stale caches, and concurrent approval requests.

| Case | Condition / action | Expected |
| --- | --- | --- |
| 1 | Lan is **assigned** both preparer and approver under DSD policy | Assignment may be valid; does not mean simultaneous activation |
| 2 | Lan requests activating only preparer | Permit activation if role is assigned and constraints pass |
| 3 | Lan requests activating only approver | Permit activation if role is assigned and constraints pass |
| 4 | Lan requests activating both preparer and approver in one session | Reject, do not persist conflicting combination |
| 5 | Session with active preparer calls `payment:approve` | Deny despite assigned approver |
| 6 | Session with active approver calls `payment:create` | Deny if preparer is inactive and action is not granted elsewhere |
| 7 | Lan sends `activeRoles=["approver"]` from UI without server activation | No approver permission from payload |
| 8 | Client injects an unassigned role ID | Reject role activation |
| 9 | Actor is suspended while active role row remains | Do not Permit action |
| 10 | Expired session has active roles | Do not use those roles to authorize |
| 11 | Two concurrent activations add conflicting roles | No violating final state; transaction/CAS blocks |
| 12 | Two concurrent activations with same role-state version | One request conflicts or orders validly |
| 13 | Manager role inherits preparer and approver | Test detects/enforces effective policy, no DSD bypass |
| 14 | Policy conflict set changes while session is active | Session must be re-evaluated/invalidated per policy rollout |
| 15 | Approver role assignment revoked while session remains active | Approver permission removed per SLA |
| 16 | Switch tenant A→B while holding active role in A | B does not receive A's permissions |
| 17 | Role named "approver" in B has different permissions from A | Use B's catalog/assignments in proper scope |
| 18 | DSD validator timeout | Do not allow role activation |
| 19 | DSD validator returns malformed conflict set | Reject/indeterminate, no Permit |
| 20 | Session 1 Lan active preparer, creates P42 | Record creator account Lan on resource/audit |
| 21 | Session 2 Lan active approver, approves P42 | **Deny due to maker–checker**, despite valid session DSD |
| 22 | Session 2 Lan approves P43 created by Minh | May Permit if role/action/ACL/ABAC and other SoD pass |
| 23 | Minh approves P42 with active approver role | May Permit when project scope, state, and obligations pass |
| 24 | Minh has approver role assigned but not active | Deny per role activation |
| 25 | Minh is checker but payment is in out-of-scope project | Deny object authorization |
| 26 | Minh calls approve on `PB1` in tenant B | Deny cross-tenant |
| 27 | Minh calls approve on `P44` still in DRAFT | Deny due to wrong state |
| 28 | Client spoofs `createdBy=Minh` so Lan can approve P42 | Must not alter DB maker history |
| 29 | Client spoofs `approverId=Minh` while Lan sends request | Server uses Lan from authentication |
| 30 | Impersonator is maker, effective principal differs | Actor/effective principal policy still blocks unauthorized self-approval |
| 31 | Approver delegation out of tenant or expired | Deny, do not infer rights from self-declared chain |
| 32 | User with same account has two tenant principals | Check same actor and tenant scope per SoD policy |
| 33 | Two accounts belong to same real user per governance signals | Evaluate identity governance per policy; do not assume IDs self-prove |
| 34 | Payment P42 changes amount after precheck before commit | Version guard aborts/re-evaluates |
| 35 | Payment changes `SUBMITTED → CANCELLED` before approve | Do not approve cancelled object |
| 36 | Session role revoked after PDP Permit before DB write | Recheck/fence per consistency SLA, do not use old Permit |
| 37 | Creator edited by client via payment PATCH | Must not change creator via normal update action |
| 38 | Submitter Lan differs from creator Minh, Lan tries to approve | Deny if policy also excludes submitter |
| 39 | Checker previously edited payment content | Deny if policy excludes historical editors |
| 40 | Quorum 2, Minh submits approve twice | Count only 1 distinct actor; idempotent retry |
| 41 | Quorum 2, Minh and Hoa approve validly | Reaches 2 distinct actors if role/scope match |
| 42 | Quorum 2, Minh and another session also of Minh | Quorum not met |
| 43 | Quorum 2, first approval expired or invalidated | Do not count toward quorum |
| 44 | Payment amount edited after 1 approval | Invalidate/re-evaluate approvals per policy |
| 45 | Two checkers write approvals concurrently | No duplicates or invalid state transition |
| 46 | Releaser is also maker under 3-person SoD policy | Do not release against constraint |
| 47 | GraphQL approve mutation calls use case directly | Same policy as REST, no bypass |
| 48 | Internal gRPC approve without user delegation | Do not use service admin to approve |
| 49 | WebSocket message approves after role deactivated | Deny per current active roles |
| 50 | Worker runs approval job of user who lost role | Recheck/deny per policy |
| 51 | Queue message self-declares `initiator=Minh` | Do not trust unauthenticated producer data |
| 52 | Creator transfers ownership to Minh before self-approving | Maker history unchanged; still Deny Lan |
| 53 | Lan self-grants approver role without grantable scope | Deny self-escalation, assignment unchanged |
| 54 | Lan edits DSD conflict set to activate both roles | Deny without policy-management permission and approval |
| 55 | Break-glass missing ticket/TTL/approval | Deny, do not default emergency flag |
| 56 | Approved break-glass for exact action/resource | Follow explicit exception, audit, and expiration |
| 57 | Role-state cache holds approver Permit after role switch | Do not reuse |
| 58 | Cached Permit for tenant A used for B | Do not reuse |
| 59 | PDP returns Deny or NotApplicable | No approval/queue side effects |
| 60 | PDP timeout or malformed response | Fail closed, appropriate error, no side effects |
| 61 | PIP fails to return mandatory `created_by` | Do not assume maker differs from checker |
| 62 | New DSD rule lacks PDP policy yet | No-match must not be treated as Permit |
| 63 | Actor tries approving via bulk endpoint across multiple payments | Check each payment/history and action |
| 64 | Approval API returns error after DB write | Test detects unauthorized side effect |
| 65 | Audit lacks real actor or active role version | Detect missing decision evidence |
| 66 | Reviewer search/list exposes out-of-scope payments | Object collection filtering leaks no metadata |

### Practical testing methodology

For each case, do not stop at the HTTP response. Inspect:

- **Role-state store:** active roles before/after, session status, and version.
- **Role assignments/policy:** no unauthorized modification, conflict sets remain effective.
- **Payment DB:** state, `created_by`, `submitted_by`, version, and amount.
- **Approval table:** distinct approvers, approval round, status, and approval evidence.
- **Queue/outbox:** no disbursement jobs or notifications emitted on Deny.
- **Artifacts/notifications:** no payment orders released before policy is satisfied.
- **Cache:** no stale Permits remain after role switches, revocations, or new policy versions.
- **Audit:** includes real actor, effective principal, tenant, action, decision, and enforcement outcome.

## 32. Property-based invariants and concurrency testing

Invariants help test many role and workflow combinations rather than just a few examples:

```text
Invariant 1 — Session DSD:
  for each session s and conflict set (C, k):
    |EffectiveActiveRoles(s) ∩ C| < k
  or session is invalidated/has no Permit.

Invariant 2 — Activation scope:
  ActiveRoles(s) ⊆ AssignedRoles(principal, tenant)
  and principal/session/tenant remain valid.

Invariant 3 — Active, not merely assigned:
  HasAssignedRole(approver) AND NOT ActiveRole(approver)
  => never self-grants payment:approve via that role.

Invariant 4 — Maker–checker:
  actorAccountId == payment.createdByActorId
  => cannot approve same payment if policy forbids self-approval.

Invariant 5 — Submitter–checker:
  actorAccountId == payment.submittedByActorId
  => cannot approve under policy forbidding submitter self-approval.

Invariant 6 — Tenant/object:
  payment.tenant != effectiveTenant
  or actor lacks object permission
  => no Permit for payment:approve.

Invariant 7 — Workflow:
  payment.state != SUBMITTED
  => approve does not transition payment to APPROVED.

Invariant 8 — Quorum:
  Approved(payment)
  => distinct qualified checker count >= required count
     on the current approval round/version.

Invariant 9 — Concurrency:
  Concurrent activation/approval
  => at transaction end no role conflict, duplicate checker,
     lost update, or unapproved release.

Invariant 10 — Fail closed:
  PDP/PIP/DSD/session verification untrusted
  => protected side effects == 0.
```

### Concurrency tests should deliberately force interleavings

Test examples:

```text
Activation:
  T1 reads active={}
  T2 reads active={}
  T1 tries to add preparer
  T2 tries to add approver
  Expect neither combination ever commits both roles in the same session.

Approval:
  T1 reads P42 version=8
  T2 edits amount on P42, version=9
  T1 tries to approve using policy computed on version=8
  Expect abort/re-evaluate; never approve new data with an old decision.

Quorum:
  T1/T2 both belong to Minh across two sessions
  concurrently click approve P42
  Expect only one identity counted toward quorum.
```

Use appropriate transaction isolation, concurrency barriers, idempotency tests, and fault injection to observe **final database state**. A test that only expects one of two requests to return `409` is insufficient if both still produced side effects.

## 33. Case study 1: "select active role" configuration

A system has:

```text
AssignedRoles(Lan) = {payment_preparer, payment_approver}
Session.activeRole = "payment_preparer"

All API middleware:
  permissions = getPermissions(AssignedRoles(Lan))
  if action in permissions: ALLOW
```

Answer:

1. **Is DSD enforced yet?** No, because the middleware grants permissions based on **assigned roles** rather than **active roles**.
2. **If the UI hides the Approve button, is it secure?** No. Lan can still call the approve API directly.
3. **What if Lan switches her UI active role to approver and approves P42 that she created?** DSD may be valid in the new session, but **per-P42 maker–checker must block it**.
4. **What if a manager role inherits both permissions?** Must check role hierarchy and effective permission constraints, not only direct role IDs.
5. **What if role switches occur concurrently from two tabs?** Needs atomic replacement/CAS so final active roles do not conflict.
6. **What if the token contains assigned roles at login?** The token cannot be proof of current active roles unless the architecture implements token/session-bound role activation and appropriate freshness.

### Alternative design

```text
AuthenticatedActor
  -> TrustedTenantPrincipal
  -> Session.ActiveRoles (server verified)
  -> ValidateDSD/RoleHierarchy
  -> EffectivePermissions(active roles)
  -> PEP/PDP for requested action + object + context
  -> MakerChecker/WorkflowHistory
  -> Conditional side effect / audit
```

For payment creation and approval functions, **do not use an overly broad `payment:manage` action** that causes a session with only preparer active to still have approve permission because another role inherited that action.

## 34. Case study 2: two approvals, one person

A workflow requires 2 checkers to approve high-value `payment-P99`:

```ts
async function approve(req, payment) {
  if (!req.user.roles.includes("approver")) throw new ForbiddenError();
  await db.approvals.insert({
    paymentId: payment.id,
    approverId: req.body.approverId
  });
  const count = await db.approvals.count({ paymentId: payment.id });
  if (count >= 2) await db.payments.setApproved(payment.id);
}
```

Identify the issues:

1. `req.user.roles` may represent **assigned roles**, not DSD-validated active roles.
2. `approverId` is client-supplied: one user can **impersonate two people**.
3. Does not compare actor against stored maker/submitter.
4. Does not check tenant, payment scope, membership, or `payment:approve` action.
5. Does not check state/version/amount; approval may apply to a modified payment.
6. Counts rows instead of **distinct actors**, so the same account approving twice suffices.
7. Does not identify approval round/status; old approvals may still be counted after reject/revise.
8. No transaction/lock: two parallel requests can insert and transition state erroneously.
9. No idempotency, audit, approval expiry, or policy version.
10. Does not check paths through GraphQL/gRPC/workers or delegation.
11. If the write succeeds but returns an HTTP error, retries may create duplicates.

### Design direction

```text
Approve(P99, actor):
  verify authenticated actor, tenant principal and session active approver;
  check DSD constraints and action permission;
  load P99 from authoritative DB by tenant+ID;
  check amount, state, ACL, maker/submitter history;
  check actor not already approved this round;
  validate obligations/MFA/approval scope;
  transaction lock payment/version;
  insert unique approval for verified actor and current round;
  count distinct, qualified, unrevoked approvers;
  set APPROVED only if current quorum policy fulfilled;
  atomically audit/outbox; commit.
```

If an approver previously approved and then withdraws approval, policy must define how updates/quorum work; do not count revoked records. If an actor's permissions are revoked after approving, the organization must define whether prior approvals stay valid or require re-approval.

## 35. Dynamic separation of duties implementation checklist

- Have **assigned role, active role, session, action permission**, and actual grant sources been distinguished?
- Have **SSD assignment constraints**, **DSD session constraints**, and **per-transaction maker–checker** been distinguished?
- Are conflict sets and cardinality clearly defined and checked against proposed **effective active roles**?
- Could role hierarchies/composite roles accidentally carry conflicting permissions?
- Are all role activations/deactivations server-checked and persisted **atomically**, blocking races between two tabs/sessions?
- Are principals, active roles, and constraints bound to tenant, session, policy version, entitlement version, and revocation?
- Does the PEP use **active role permissions**, rather than assigned roles or UI roles?
- Are action → resource → context bound to the right tenant/object, without relying on role names to bypass ABAC/ACL?
- Is maker/submitter/editor history recorded from the **authenticated actor**, never from the request body, and persisted across sessions?
- Does the maker–checker rule clearly specify who is excluded: creator, submitter, editor, owner, or previous approver?
- Does approval/quorum count **distinct qualified actors** on the right payment version/round?
- Do amount/state changes after approval trigger invalidation/reapproval per policy?
- Do conditional writes/transactions verify state, version, role/membership freshness, and SoD at commit?
- Do GraphQL, RPC, WebSocket, queue workers, imports, and scheduled jobs enforce the same policy as REST?
- Do impersonation, delegation, and service principals record real actor/effective subject and check action permissions?
- Do APIs modifying roles, DSD constraints, SoD policies, or approval workflows have dedicated permissions and privilege-escalation review?
- Does break-glass have a dedicated action, scope, TTL, approval or post-review, audit, and rollback?
- Do caches/tokens/sessions invalidate or check versions after role switches, revocations, and policy rollouts?
- Do PDP/PIP, session store, and approval store failures or missing required data **fail closed**?
- Do audits record active role state, maker/checker, tenant, payment version, decision, and enforcement outcome?
- Have two sessions of the same actor, two-tab activations, role hierarchy, duplicate quorum, TOCTOU, and post-Deny side effects been tested?

## Summary

**Dynamic separation of duties (DSD)** in RBAC restricts **conflicting roles from being activated simultaneously within a session**. DSD allows a principal to be **assigned** multiple roles for duty rotation, while requiring the system to verify **active roles** and grant permissions only from currently active roles. However, **session-level DSD does not automatically stop an actor from creating a transaction in one session and self-approving it in another**. Achieving maker–checker control requires storing creator/submitter/approval history from trusted actors and checking **transaction-level SoD** at the appropriate business step, even across role switches, impersonation, workers, or concurrent data changes.

A secure design coordinates **authentication, tenant principals, RBAC/DSD, ABAC, object/ACL permissions, workflow state, maker–checker policy, and server-side PEPs**; combined with **transactions, version/consistency safeguards, fail-closed handling, auditing, and negative tests that verify side effects**. The ultimate goal is to **prevent any single person from self-authorizing actions with a conflict of interest**, while upholding **least privilege, deny by default, and tenant isolation** across every execution path.
