# Manager relationship — Manager-relationship authorization in ReBAC

## Learning objectives

After this lesson, learners will be able to:

1. Explain the **manager relationship** as a **subject-to-subject relationship** in Relationship-Based Access Control (ReBAC), distinct from the `manager` role in RBAC.
2. Distinguish **direct manager**, **indirect manager across a reporting chain**, **functional manager**, and **acting/delegated manager**, and understand why not all relationships should be inherited by default.
3. Build policies from **subject – action – resource – context** combining roles, management relationships, tenant, object state, limits, and **separation of duties (SoD)**.
4. Represent management relationships as data with validity/expiration, look them up server-side, and prevent **cross-tenant access**, org-tree cycles, stale caches, and **BOLA/BFLA**.
5. Design server-side PEP enforcement, SQL queries, TypeScript examples, auditing, and tests for reading/approving resources of employees within a management scope.

## 1. What is a manager relationship?

In HR or expense management systems, a **manager relationship** indicates **who manages whom** or **who is assigned management authority over a specific scope**. This relationship is part of organizational data, not merely a role label.

Suppose tenant `T-A` has:

~~~text
Director Hà
└── Team Lead Lan
    ├── Employee Minh
    └── Employee An

Tenant T-B:
└── Team Lead Bình
    └── Employee Hoa
~~~

In `T-A`, Lan is the **direct manager** of Minh and An; Hà is the **direct manager** of Lan and the **indirect manager** of Minh and An. Bình in `T-B` holds no authorization relationship over people or documents in `T-A` merely for also carrying a team lead title.

One rule may allow:

> A manager may view leave requests of **direct-report employees** in the matching tenant.

Yet another rule may require:

> A director may view aggregated statistics from indirect reports, **without automatically approving all requests of subordinate employees at every level**.

The two rules use **different relationships**. Therefore, describe the exact relationship before writing policy.

### A relationship does not equal granting all permissions

A record `managerOf(Lan, Minh)` can be a **condition** for Lan to:

- View Minh's work progress.
- Approve leave requests if Lan holds the `leave.approve` role/permission.
- View certain HR data of Minh when purpose and role satisfy policy.

It **does not automatically** let Lan read salaries, change bank accounts, switch tenants, assign admin roles, or view all of Minh's personal documents.

In module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, the focus is always: **authenticate who is calling** first; then **decide which action is permitted on which resource in which context**; finally **a server-side PEP must enforce the decision**.

## 2. How does a manager relationship differ from the "manager" role?

| Aspect | `manager` role (RBAC) | `managerOf` relationship (ReBAC) |
| --- | --- | --- |
| Question answered | What type of action is the user allowed to request? | **Which people or scope** does the user manage? |
| Example | Lan has permission `expense.managerApprove` | Lan directly manages Minh in `T-A` |
| Scope | Functional definition, assigned per tenant/scope | Specific edge/relationship, with tenant and expiration |
| Data changes | Changing roles/permissions/assignments | Employee transfers departments, manager leaves, org chart updates |
| Risk if used alone | A manager could approve every request in the tenant | A manager without an assigned action permission could invoke the function |
| How they combine | Necessary condition for the action | Condition that the target belongs to the management scope |

For example, Lan has the `manager` role in `T-A`, and Bình has the `manager` role in `T-B`. Both hold the `expense.managerApprove` permission, yet **Lan can approve only requests falling within the management relationship permitted by policy**. If the same tenant has two independent teams, Lan cannot approve the other team's requests by default either.

A policy is commonly expressed as:

~~~text
canManagerApprove(expense, actor) =
  authenticated(actor)
  AND activeMembership(actor, expense.tenantId)
  AND roleGrants(actor, expense.tenantId, expense.managerApprove)
  AND directManagerOf(actor, expense.employeeId, expense.tenantId)
  AND expense.status == pending
  AND expense.createdBy != actor.id
  AND amountWithinApprovedLimit(actor, expense)
  AND obligationsSatisfied
~~~

**Having the same title in an organization does not prove a direct relationship to a resource.** Conversely, a management relationship stored in an HRIS does not automatically grant `expense.managerApprove` if the manager is suspended or that permission has not been assigned.

## 3. Common types of management relationships

| Relationship type | Semantics | Suitable policy example |
| --- | --- | --- |
| **Direct/line manager** | Person reporting directly to a manager | First-level leave approval |
| **Indirect/ancestor manager** | Higher-level manager in the reporting chain | Viewing unit-level summary dashboards |
| **Functional/dotted-line manager** | Functional or project manager, not necessarily administrative reporting | Reviewing professional task progress |
| **Project lead** | Leads a project in which the subject participates | Editing project tasks; does not automatically read HR records |
| **Acting/delegated manager** | Authorized to cover for another manager in a specific scope/period | Approving certain requests while the manager is away |
| **Organizational administrator** | Administers org/workflows, not necessarily a line manager | Editing relationship charts per dedicated policy |

### Direct and indirect must be distinguished

~~~mermaid
flowchart TD
    H["Hà — director, T-A"] -->|direct manager| L["Lan — manager, T-A"]
    L -->|direct manager| M["Minh — employee, T-A"]
    L -->|direct manager| A["An — employee, T-A"]
    B["Bình — manager, T-B"] -->|direct manager| O["Hoa — employee, T-B"]
~~~

If the policy grants access only to a **direct manager**, Hà **is not automatically permitted to approve** Minh's requests. Hà is permitted to approve only when there is a specific rule for indirect managers, delegation, or a special permission with valid limits.

**Transitive relationship** is a policy choice, not an automatic property of every relation. You may allow hierarchical access for dashboards while forbidding it for approve functions.

### One person can have multiple reporting lines

An employee may:

- Report administratively to Lan.
- Report functionally to Hà.
- Belong to a project led by another manager.

When multiple edges exist, use explicit **relation names** such as `line_manager`, `functional_manager`, `project_lead`; the `leave.approve` policy may accept only `line_manager`, while `task.review` accepts `project_lead`. Using a single generic `manager` label for all of them risks granting overly broad permissions.

## 4. Representing management relationships as a graph

ReBAC models permissions based on **relationship edges** between subjects and objects (which can be users, teams, projects, or documents). For a manager relationship, an illustrative tuple is:

~~~text
tenant:       T-A
subject:      user:lan
relation:     line_manager_of
object:       user:minh
effective:    2026-11-01 -> 2026-12-31
status:       active
source:       HRIS / authorized workflow
~~~

**Relationship edges are data with a lifecycle**, not assertions self-submitted by an API caller. A manager can change mid-day, an employee can transfer tenants, or a delegation can expire.

Other relationship examples:

~~~text
user:lan --line_manager_of--> user:minh
user:ha  --line_manager_of--> user:lan
user:minh --member_of-------> team:alpha
team:alpha --belongs_to-----> tenant:T-A
expense:E-101 --submitted_by-> user:minh
expense:E-101 --belongs_to----> tenant:T-A
~~~

From this graph, the policy can deduce Lan is the direct manager of the employee who submitted expense `E-101` **if the edge and tenant are still valid**. However, it cannot deduce from Minh being in team Alpha that Hà holds `expense.managerApprove` if the policy forbids indirect managers from approving.

### The real resource must bind to the actual target employee

A request `POST /expenses/E-101/manager-approve` must not read `employeeId=minh` from the body and use it to prove Lan is the manager. The server must resolve `E-101.employeeId` from the database, then compare against the verified management edge.

~~~text
Wrong:
  Client sends { employeeId: "minh", managerId: "lan" }
  Server trusts that Lan manages expense E-101.

Right:
  Server resolves E-101 -> real employeeId from DB.
  PIP resolves line_manager_of(Lan, real employee) in matching tenant.
  PDP evaluates role, relationship, state, SoD, and context.
~~~

## 5. Defining policy by subject – action – resource – context

Suppose a multi-tenant expense system has these business requirements:

1. Employees can read their own expenses when granted `expense.readOwn`.
2. Managers with `expense.readTeam` can read expenses only of **direct reports**.
3. Managers with `expense.managerApprove` can approve `pending` expenses of direct reports within limits and **not created by the manager themselves**.
4. Directors with `expense.readOrgSummary` can view **aggregated** data of indirect reports; they do not automatically read `bankAccount` or approve requests.
5. HR admins can update manager relationships via a controlled `orgRelationship.manage`, yet do not thereby gain permission to approve any expense.

### Permissions and additional conditions

| Action | Role permission | Required relation | Context/ABAC |
| --- | --- | --- | --- |
| `expense.readOwn` | employee | `expense.employeeId == subject.id` | Matching tenant, field masking |
| `expense.readTeam` | manager | `line_manager_of(actor, expense.employeeId)` | Allowed fields only |
| `expense.managerApprove` | manager | Direct manager of the employee | Pending, no self-approval, within limit |
| `expense.readOrgSummary` | director | Allowed ancestor manager path | Aggregated metrics only, tenant scope |
| `expense.exportTeam` | manager with export right | Employees within allowed scope | Approved columns and date range only |
| `orgRelationship.manage` | authorized HR admin | Manage edges for exact tenant | Approval, audit, SoD |

### Which conditions must apply to every branch?

A dangerous expression:

~~~text
WRONG:
  isLineManager(subject, employee)
  OR hasGlobalManagerRole(subject)
  OR expense.tenantId == subject.selectedTenant
~~~

It creates `OR` branches that can bypass tenant, object ownership, or action permissions.

Correct expression for the illustrative policy:

~~~text
PERMIT expense.managerApprove IF
    authenticated(actor)
AND activeMembership(actor, expense.tenantId)
AND activeMembership(expense.employeeId, expense.tenantId)
AND roleGrants(actor, expense.tenantId, expense.managerApprove)
AND activeLineManagerEdge(
      tenant = expense.tenantId,
      manager = actor.id,
      report = expense.employeeId
    )
AND expense.status == pending
AND expense.createdBy != actor.id
AND expense.amountMinor <= verifiedApprovalLimit(actor, expense.currency)
AND allMandatoryObligationsSatisfied

ELSE: do not execute.
~~~

Every required attribute, including `expense.tenantId`, `employeeId`, `amountMinor`, currency, and edge status, must come from a **trusted source**. If the PIP fails to return an edge or role, never default to Permit.

### Direct management does not equal access to sensitive data

A manager reading team expenses may see only `amount`, `merchant`, and `status`, without viewing bank account details or investigation notes. **Field-level authorization** must still be applied when building responses. A role/relationship sufficient for the object does not grant every field.

## 6. Relationship data must be trustworthy and valid

A `line_manager_of` edge should carry these attributes:

| Attribute | Meaning |
| --- | --- |
| `tenantId` | Tenant containing the relationship |
| `managerUserId` | Subject acting as manager |
| `reportUserId` | Managed employee |
| `relationType` | Line manager, functional manager, acting manager... |
| `validFrom` / `validUntil` | Effective time interval of the relationship |
| `status` | Active, revoked, pending... |
| `source` | HRIS, approval workflow, or authorized admin |
| `version` | Version for change control and caching |
| `createdBy` / `approvedBy` | Who modified the relationship and who approved |

**Note:** an HRIS or org system may be the source of truth for line managers; however, acting managers might need to be read from a separate **delegation service**. Never use a `managerId` field from a form or unverified header as authorization evidence.

### Checking validity periods

A relationship created in the past is not guaranteed to remain valid:

~~~text
line_manager_of(Lan, Minh, T-A)
validFrom = 2026-11-01
validUntil = 2026-12-01
status = active

If now >= validUntil:
  the relationship has expired,
  do not Permit based on this edge.
~~~

If `validUntil` can be null to represent an open-ended assignment, you must still verify `status=active`, active tenant membership, revocation signals, and policy freshness. *Having no end date* does not mean an edge is permitted to persist forever after a manager switches departments.

### Who is permitted to modify relationships?

Editing reporting lines can **indirectly grant read/approve access to vast numbers of resources**. Hence `orgRelationship.manage` is a sensitive action:

- Never allow a user to POST `managerUserId=attacker` to gain privileges.
- Restrict admins to modifying edges **within their authorized tenant and organizational scope**.
- Require approvals/SoD when changing managers of sensitive departments.
- Verify both manager and employee belong to the tenant and satisfy constraints.
- Audit old/new manager, reason, timestamp, real actor, and approval.
- Invalidate caches/decisions depending on the modified edge.

This prevents **privilege escalation via modifying relationship data**, even when the approve endpoint already enforces ReBAC checks.

## 7. PEP – PDP – PIP flow diagram for manager relationships

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Expense DB
    participant I as Membership + Manager PIP
    participant D as PDP
    C->>E: POST /expenses/E-101/manager-approve
    E->>E: Authenticate actor, action from route
    E->>R: Resolve E-101 + tenant + employee + status
    R-->>E: Real expense and version
    E->>I: Membership + direct manager edge in tenant
    I-->>E: Roles + active edge
    E->>D: Actor/action/expense/context
    D-->>E: Permit/Deny/Indeterminate + obligations
    alt Trusted final Permit
        E->>R: Conditional update + audit/outbox
        R-->>E: Succeeded or Conflict
        E-->>C: Safe result
    else No valid Permit
        E-->>C: Do not execute action
    end
~~~

### Responsibilities of each component

- **PEP:** server/API or command handler blocking the action, not merely hiding UI buttons.
- **PDP:** combines RBAC permissions, ReBAC, tenant, ABAC, SoD, and makes the final decision.
- **PIP:** loads memberships, reporting edges, expense state, limits, and context from authoritative sources.
- **PAP:** manages policies, versions, edge administration rights, and rollouts.

Do not let the frontend decide `isManager=true` and send it to the PEP as a trusted assertion. If HRIS data is delayed or the manager PIP fails, sensitive actions must **fail closed**; return 503 or an appropriate error rather than guessing the manager from department names.

## 8. SQL: modeling manager relationships by tenant

A simple PostgreSQL example using **one row per relationship**. This structure is for learning and must be adapted to real schemas, transactions, and enterprise requirements.

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE manager_relationships (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    manager_user_id TEXT NOT NULL,
    report_user_id TEXT NOT NULL,
    relation_type TEXT NOT NULL
      CHECK (relation_type IN ('line_manager', 'functional_manager')),
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked', 'pending')),
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 1,
    created_by TEXT NOT NULL,
    CHECK (manager_user_id <> report_user_id),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    FOREIGN KEY (manager_user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id),
    FOREIGN KEY (report_user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE INDEX idx_manager_active_scope
ON manager_relationships
    (tenant_id, manager_user_id, relation_type,
     report_user_id, status, valid_from, valid_until);
~~~

The two composite foreign keys ensure both manager and report **are referenced within the same tenant**. However, foreign keys **do not guarantee memberships are active**, do not prevent management cycles, and do not prevent overlapping active intervals. Add constraints/controls or separate current-edge and history tables as needed by the business.

### Checking direct management

~~~sql
SELECT 1
FROM manager_relationships AS rel
JOIN tenant_memberships AS manager_m
  ON manager_m.user_id = rel.manager_user_id
 AND manager_m.tenant_id = rel.tenant_id
JOIN tenant_memberships AS report_m
  ON report_m.user_id = rel.report_user_id
 AND report_m.tenant_id = rel.tenant_id
WHERE rel.tenant_id = :verified_expense_tenant_id
  AND rel.manager_user_id = :authenticated_actor_id
  AND rel.report_user_id = :verified_expense_employee_id
  AND rel.relation_type = 'line_manager'
  AND rel.status = 'active'
  AND rel.valid_from <= CURRENT_TIMESTAMP
  AND (rel.valid_until IS NULL
       OR rel.valid_until > CURRENT_TIMESTAMP)
  AND manager_m.status = 'active'
  AND report_m.status = 'active'
LIMIT 1;
~~~

This result proves the **direct relationship** is valid in the database. It **does not yet grant Permit** because role/permission, expense state, SoD, limits, and obligations are still absent.

### Which queries easily create vulnerabilities?

~~~sql
-- WRONG: checks only whether the actor has any report anywhere.
SELECT 1
FROM manager_relationships
WHERE manager_user_id = :actor_id
LIMIT 1;

-- WRONG: trusts client-supplied tenant instead of the resource's tenant.
SELECT 1
FROM manager_relationships
WHERE manager_user_id = :actor_id
  AND tenant_id = :client_supplied_tenant_id;
~~~

Either query can let a manager approve expenses of **someone outside their team or in another tenant**. Extract `expense.employeeId` and `expense.tenantId` from the resolved expense record, then match the exact edge.

## 9. Indirect management: recursive queries with clear policies

If business rules allow directors to read **summaries** of multi-level subordinates, you need to find **ancestor managers** in the reporting tree. Never reuse this result by default for `expense.managerApprove`.

### PostgreSQL recursive CTE example

The snippet below retrieves subordinates along **line manager** within the exact tenant across active edges. A path array prevents cycles and a depth bound protects against abnormally deep trees.

~~~sql
WITH RECURSIVE reports AS (
  -- Direct reports of the viewer.
  SELECT rel.report_user_id AS employee_id,
         ARRAY[:authenticated_manager_id, rel.report_user_id]::text[]
           AS path,
         1 AS depth
  FROM manager_relationships AS rel
  JOIN tenant_memberships AS m
    ON m.user_id = rel.report_user_id
   AND m.tenant_id = rel.tenant_id
   AND m.status = 'active'
  WHERE rel.tenant_id = :verified_tenant_id
    AND rel.manager_user_id = :authenticated_manager_id
    AND rel.relation_type = 'line_manager'
    AND rel.status = 'active'
    AND rel.valid_from <= CURRENT_TIMESTAMP
    AND (rel.valid_until IS NULL
         OR rel.valid_until > CURRENT_TIMESTAMP)

  UNION ALL

  -- Expand one level down; skip nodes already in path.
  SELECT rel.report_user_id,
         reports.path || rel.report_user_id,
         reports.depth + 1
  FROM manager_relationships AS rel
  JOIN reports ON rel.manager_user_id = reports.employee_id
  JOIN tenant_memberships AS m
    ON m.user_id = rel.report_user_id
   AND m.tenant_id = rel.tenant_id
   AND m.status = 'active'
  WHERE rel.tenant_id = :verified_tenant_id
    AND rel.relation_type = 'line_manager'
    AND rel.status = 'active'
    AND rel.valid_from <= CURRENT_TIMESTAMP
    AND (rel.valid_until IS NULL
         OR rel.valid_until > CURRENT_TIMESTAMP)
    AND rel.report_user_id <> ALL(reports.path)
    AND reports.depth < 10
)
SELECT DISTINCT employee_id
FROM reports;
~~~

**Limitations of the example:** verify **the starting manager** holds active membership and the appropriate role/permission **outside the CTE**, and define how to handle data containing cycles, multiple parents, time-varying relations, or depths exceeding the bound. Never use this list directly to return sensitive records or approve expenses; the PDP must still evaluate action and classification.

### Three different policies using one reporting graph

| Action | Uses transitive relation? | Limits |
| --- | --- | --- |
| `expense.managerApprove` | **No** in this example | Direct manager only, pending, SoD, limit |
| `expense.readTeam` | Per policy, typically direct | Rows and fields within scope only |
| `org.readSummary` | **Possibly yes** | Authorized aggregates only; never expose salaries/accounts automatically |

A system might use **depth = 1** for approvals and allow summaries up to depth **max N** by role. Test the exact algorithm, rather than simply asking "is this person in the tree?".

## 10. TypeScript: evaluating manager permissions on expenses

The policy function below models a rule where **only the direct manager can approve**, holding a tenant-assigned role and a per-currency limit. Inputs are authenticated and loaded from a trusted PIP/DB before entering the policy.

~~~ts
type Action =
  | "expense.readTeam"
  | "expense.managerApprove";

type Subject = {
  id: string;
  authenticated: boolean;
};

type ManagerMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly ("employee" | "manager" | "director")[];
  // Limits are expressed in the smallest unit of each currency.
  approvalLimitMinorByCurrency: Readonly<Record<string, number>>;
};

type Expense = {
  id: string;
  tenantId: string;
  employeeId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved";
  amountMinor: number;
  currency: string;
  version: number;
};

// Only a trusted PIP adapter may instantiate this type after
// validating source, tenant, relationship, and validity at runtime.
type VerifiedManagerLink = {
  managerId: string;
  reportId: string;
  tenantId: string;
  relationType: "line_manager" | "functional_manager";
  status: "active" | "revoked";
  validFromMs: number;
  validUntilMs: number | null;
  relationVersion: number;
};

type Context = {
  nowMs: number;
  managerLink: VerifiedManagerLink | null;
  mandatoryObligationsAvailable: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

function activeDirectManagerLink(
  actorId: string,
  expense: Expense,
  context: Context
): boolean {
  const rel = context.managerLink;
  if (!rel || rel.status !== "active" ||
      rel.relationType !== "line_manager") return false;

  const validTimes =
    Number.isSafeInteger(context.nowMs) &&
    Number.isSafeInteger(rel.validFromMs) &&
    (rel.validUntilMs === null ||
      Number.isSafeInteger(rel.validUntilMs)) &&
    rel.validFromMs <= context.nowMs &&
    (rel.validUntilMs === null || rel.validUntilMs > context.nowMs);

  return validTimes &&
    rel.managerId === actorId &&
    rel.reportId === expense.employeeId &&
    rel.tenantId === expense.tenantId;
}

function decideExpenseManagerAction(input: {
  actor: Subject;
  action: string;
  expense: Expense;
  membership: ManagerMembership | null;
  context: Context;
}): Decision {
  const { actor, action, expense, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny",
    reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      !membership.active ||
      membership.userId !== actor.id ||
      membership.tenantId !== expense.tenantId ||
      !membership.roles.includes("manager")) {
    return deny("MISSING_MANAGER_ROLE_IN_TENANT");
  }

  if (!activeDirectManagerLink(actor.id, expense, context)) {
    return deny("NO_ACTIVE_DIRECT_MANAGER_RELATION");
  }

  if (!context.mandatoryObligationsAvailable) {
    return deny("MANDATORY_OBLIGATION_UNAVAILABLE");
  }

  if (action === "expense.readTeam") {
    return { effect: "Permit", ruleId: "read-direct-report.v1" };
  }

  if (action === "expense.managerApprove") {
    if (expense.status !== "pending") return deny("NOT_PENDING");
    if (expense.createdBy === actor.id) return deny("SELF_APPROVAL");

    // Validate currency and integer values before comparing limits.
    const limit = membership.approvalLimitMinorByCurrency[expense.currency];
    if (!Number.isSafeInteger(expense.amountMinor) ||
        expense.amountMinor < 0 ||
        !Number.isSafeInteger(limit) ||
        limit < 0 ||
        expense.amountMinor > limit) {
      return deny("APPROVAL_LIMIT_NOT_MET");
    }
    return { effect: "Permit", ruleId: "approve-direct-report.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Security note:** the `VerifiedManagerLink` type does not make JSON trustworthy by itself. The PIP adapter must verify the source (HRIS/approved workflow), relationship, tenant, timestamps, and status at runtime before passing it into the function. If the PIP returns missing/malformed data or times out, never synthesize a fake edge to grant Permit.

The code assumes the `manager` role has `expense.readTeam` and `expense.managerApprove` permissions under the example policy. In production, it is better to fetch **role–permission mappings** from a reviewed catalog/version rather than hard-coding a role with unbounded approval authority.

### Why must limits be bound to currency?

Comparing `amount <= 1000000` without a currency can be wrong: one million VND differs from one million USD. Limits should be supplied from a trusted source in **minor currency units** or an exact monetary type, applying exchange-rate and valuation-time rules if needed. The TypeScript code above uses integer minor units for a simple example; never use unchecked floating point for financial decisions.

## 11. Server-side PEP for the expense approval function

Manager permissions must be enforced at the API/service; never rely on `managerId` data rendered in the UI.

~~~ts
async function managerApproveExpense(request: Request, expenseId: string) {
  // auth, db, managerPip, audit, and response are illustrative interfaces.
  const actor = await requireAuthenticatedActor(request);

  let expense: Expense | null;
  let membership: ManagerMembership | null;
  let managerLink: VerifiedManagerLink | null;
  try {
    expense = await db.findExpenseById(expenseId);
    if (!expense) return notFound();

    // Always use real tenant/employee from the expense in DB.
    membership = await db.loadManagerMembership({
      actorId: actor.id,
      tenantId: expense.tenantId
    });
    managerLink = await managerPip.loadVerifiedDirectManagerLink({
      tenantId: expense.tenantId,
      managerId: actor.id,
      reportId: expense.employeeId
    });
  } catch {
    // Without trusted PIP data => do not approve.
    return serviceUnavailable();
  }

  const decision = decideExpenseManagerAction({
    actor: { id: actor.id, authenticated: true },
    action: "expense.managerApprove", // Server maps from route.
    expense,
    membership,
    context: {
      nowMs: Date.now(),
      managerLink,
      mandatoryObligationsAvailable: true
    }
  });

  if (decision.effect !== "Permit") {
    await auditBestEffortDeniedDecision({
      actorId: actor.id,
      action: "expense.managerApprove",
      expenseId,
      reasonCode: decision.reasonCode
    });
    return forbidden();
  }

  // Do not let client PATCH status arbitrarily or change employeeId/tenantId.
  try {
    return await db.transaction(async tx => {
      const updated = await tx.approveExpenseIfCurrentlyAuthorized({
        expenseId: expense.id,
        verifiedTenantId: expense.tenantId,
        expectedEmployeeId: expense.employeeId,
        actorId: actor.id,
        expectedVersion: expense.version,
        currency: expense.currency,
        amountMinor: expense.amountMinor
      });
      if (!updated) return conflict();

      await tx.insertMandatoryAudit({
        actorId: actor.id,
        action: "expense.managerApprove",
        resourceId: expense.id,
        tenantId: expense.tenantId,
        decision: "Permit",
        execution: "Succeeded"
      });
      await tx.insertOutbox({
        type: "expense.managerApproved",
        expenseId: expense.id,
        tenantId: expense.tenantId
      });
      return ok({ id: expense.id, status: updated.status });
    });
  } catch {
    return serviceUnavailable();
  }
}
~~~

This is **illustrative pseudocode**: `approveExpenseIfCurrentlyAuthorized` must re-check the constraints for matching tenant, employee, manager relationship, role/permission, SoD, state, limit, and version using an appropriate consistency mechanism. Never write a repository that only updates `WHERE id = ...` and assume the earlier Permit suffices.

If auditing is a mandatory obligation, write the audit record in the same transaction or an equivalently reliable design. `Permit` means the action **may** execute; **it does not guarantee the commit succeeded**.

## 12. Preventing TOCTOU when manager relationships change

**Time-of-check/time-of-use** risk is clear when manager relationships change:

~~~text
T1: Lan is currently Minh's direct manager -> PDP Permits approving E-101.
T2: HR changes Minh's manager from Lan to An, revoking the old edge.
T3: Lan's request runs UPDATE E-101 using the Permit from T1.

Without checking at the write point, Lan could approve after losing permission.
~~~

### Conditional SQL UPDATE

Illustrative query at the write point. Tables `expenses`, `roles`, `role_permissions`, and `tenant_role_assignments` here are assumed components properly defined in the system.

~~~sql
UPDATE expenses AS e
SET status = 'manager_approved',
    version = version + 1,
    manager_approved_by = :authenticated_actor_id
WHERE e.id = :expense_id
  AND e.tenant_id = :verified_tenant_id
  AND e.employee_id = :expected_employee_id
  AND e.status = 'pending'
  AND e.created_by <> :authenticated_actor_id
  AND e.version = :expected_version
  AND e.amount_minor <= :verified_limit_minor
  AND e.currency = :verified_limit_currency
  AND EXISTS (
    SELECT 1
    FROM manager_relationships AS rel
    JOIN tenant_memberships AS manager_m
      ON manager_m.tenant_id = rel.tenant_id
     AND manager_m.user_id = rel.manager_user_id
    JOIN tenant_memberships AS report_m
      ON report_m.tenant_id = rel.tenant_id
     AND report_m.user_id = rel.report_user_id
    WHERE rel.tenant_id = e.tenant_id
      AND rel.manager_user_id = :authenticated_actor_id
      AND rel.report_user_id = e.employee_id
      AND rel.relation_type = 'line_manager'
      AND rel.status = 'active'
      AND rel.valid_from <= CURRENT_TIMESTAMP
      AND (rel.valid_until IS NULL OR
           rel.valid_until > CURRENT_TIMESTAMP)
      AND manager_m.status = 'active'
      AND report_m.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM tenant_role_assignments AS a
    JOIN role_permissions AS rp ON rp.role_id = a.role_id
    WHERE a.user_id = :authenticated_actor_id
      AND a.tenant_id = e.tenant_id
      AND a.status = 'active'
      AND rp.permission_id = 'expense.managerApprove'
  )
RETURNING e.id, e.status, e.version;
~~~

**Important warnings:**

1. `:verified_limit_minor` and `:verified_limit_currency` must come from an authoritative limit source, never directly from the request. If limits change concurrently, manage freshness/transactions accordingly.
2. The example assumes the assignment table has a `status` column and `manager_relationships` has the structure from section 8. Do not copy this SQL verbatim into an incompatible schema.
3. Checking tables inside the SQL statement **does not prove immunity to all races** with a concurrent relationship-revocation transaction. Specify isolation levels, locking, versions, or transaction boundaries per consistency requirements.
4. If the UPDATE returns 0 rows, never report approved; return `409 Conflict` or a safe response per API contract.

### Another approach: relationship versioning

If the system has a `relationshipVersion`, decisions can be bound to the version of management data read:

~~~text
PDP evaluation:
  relation = line_manager_of(Lan, Minh, T-A)
  relationVersion = 12

Commit:
  write only when relation is still active and version == 12
  along with all other role/tenant/expense conditions.
~~~

Versioning detects stale edges, yet must be checked against the **authoritative source** with proper transaction handling; a version inside an old token does not guarantee the permission is still valid.

## 13. Beware of cycles, multiple managers, and complex org structures

### Reporting cycles

~~~text
Lan -> Minh
Minh -> An
An -> Lan   (abnormal cycle)
~~~

If a policy computes ancestor managers via graph traversal without cycle checks, it can query infinitely or grant unexpected indirect access.

The design needs to:

- Prevent **self-manager**.
- Detect cycles when creating/updating edges.
- Bound traversal depth and visited nodes.
- Define rules when org data is invalid or out of sync.
- Never pick an "arbitrary" manager when two conflicting direct managers exist.

### Multiple reporting lines

If Minh has both line manager Lan and functional manager Hà:

~~~text
line_manager_of(Lan, Minh)      -> may approve leave/expenses.
functional_manager_of(Hà, Minh) -> may perform technical reviews.
~~~

Hà **does not inherently hold** `expense.managerApprove` from a functional edge. If the business wants functional managers to participate, define explicit rules/actions and review risks.

### When a manager can manage themselves indirectly

Even when `managerId != reportId` on every edge, a long cycle can make a user an ancestor of themselves. Policies allowing indirect managers must specifically block paths looping back to the actor and enforce SoD on expense `createdBy`, beneficiaries, and related financial ties.

## 14. Delegation and acting managers

A line manager may go on leave and wish to grant short-term approval rights to a backup. **Delegation must not be modeled by permanently rewriting reporting lines** when the business need is merely temporary authority.

Example delegation tuple:

~~~json
{
  "tenantId": "T-A",
  "delegatorId": "user-lan",
  "delegateId": "user-ha",
  "relation": "acting_manager_for",
  "allowedActions": ["expense.managerApprove"],
  "scope": {
    "employeeIds": ["user-minh", "user-an"]
  },
  "validFrom": "2026-11-28T00:00:00Z",
  "validUntil": "2026-12-03T00:00:00Z",
  "status": "approved"
}
~~~

**A delegation contract must specify:**

1. Who is allowed to create, approve, and revoke delegations.
2. Whether the delegate requires baseline roles/permissions to execute the action.
3. Whether tenant, employee, action, duration, and limit scopes are narrowed.
4. Whether delegation can be re-delegated; by default it should remain disallowed.
5. Whether SoD still forbids the delegate from approving their own expenses (typically yes).
6. Auditing records the **actual actor** as Hà, **delegator** as Lan, and the relevant resource/tenant.

**Do not equate delegation with impersonation.** If an act-on-behalf mechanism exists, verify the actor's right to act on behalf, protect tokens/credentials, and record both identities separately; never just swap `subjectId` based on a client header.

### Revoking delegation while a job is running

A job accepted while a delegation was valid might execute after the relationship is revoked. Define when permissions are finalized, when re-evaluation occurs, cache TTLs, and how jobs are canceled if permissions lapse. For financial actions, relying indefinitely on a past grant is usually inappropriate.

## 15. Manager relationships in read, list, search, and export

### Reading only direct reports' resources

A team expense list endpoint must never do:

~~~sql
-- WRONG: returns every expense in the tenant because the actor holds the manager role.
SELECT * FROM expenses
WHERE tenant_id = :tenant_id;
~~~

Instead, the query must restrict to employees within authorized relationships:

~~~sql
SELECT e.id, e.employee_id, e.amount_minor, e.currency, e.status
FROM expenses AS e
JOIN manager_relationships AS rel
  ON rel.tenant_id = e.tenant_id
 AND rel.report_user_id = e.employee_id
 AND rel.manager_user_id = :authenticated_actor_id
 AND rel.relation_type = 'line_manager'
 AND rel.status = 'active'
 AND rel.valid_from <= CURRENT_TIMESTAMP
 AND (rel.valid_until IS NULL OR
      rel.valid_until > CURRENT_TIMESTAMP)
JOIN tenant_memberships AS manager_m
  ON manager_m.user_id = :authenticated_actor_id
 AND manager_m.tenant_id = e.tenant_id
 AND manager_m.status = 'active'
WHERE e.tenant_id = :verified_tenant_id
ORDER BY e.id
LIMIT :page_size OFFSET :offset;
~~~

**This is not yet a full policy**: verify the actor holds `expense.readTeam` and protect fields like bank accounts, medical/health reasons, or sensitive comments. If multiple valid overlapping edges exist, the query can duplicate rows; in production use `EXISTS` or enforce uniqueness so counts/pagination stay consistent.

### Counts and aggregations

`COUNT(*)` across the entire tenant can leak data sizes of other teams. Before computing aggregates or pagination, filter to **the authorized row set** by tenant/relation. For org summaries across indirect reports, add summary permissions and small-group inference protections if required by the business.

### Exports and background jobs

`expense.exportTeam` is not automatically implied by `expense.readTeam`. Exported files may contain many fields or large volumes of data; you must:

- Evaluate export permission separately.
- Determine the employee set in the exact permitted direct/indirect scope.
- Export only permitted fields, never adding `bankAccount`/`riskNote` automatically.
- Preserve actor, tenant, scope, timestamp, and policy version in the job.
- Enforce permissions when the worker runs and when the user downloads the file per policy.
- Never use a service account with broad DB privileges to export outside the user's scope.

### Resources not tied directly to an employee

For tasks/documents belonging to a project, HR manager relationships **may not** govern task authorization. If policy relies on `project_lead` or `team_editor`, query the exact relation type and parent resource instead of assuming "a manager always has access".

## 16. Responses, auditing, and operations when relationships change

### HTTP status codes and limiting resource existence disclosure

| Scenario | Possible response | Key point |
| --- | --- | --- |
| Unauthenticated actor | `401` | Do not execute function |
| Not direct manager or missing role | `403` or `404` | Do not leak data of out-of-scope employees |
| Resource does not exist | `404` | Do not reveal another person's relationships |
| PIP/PDP timeout or unverifiable edge | `503`/appropriate error | Fail closed, never assume manager |
| Permit but edge/status/version changed before commit | `409`/appropriate response | Do not update |
| Permit and approval succeeded | `200`/`204` | Consistent audit and side effects |

Status codes are design suggestions, not a single mandatory rule. In multi-tenant APIs, `404` is often used to conceal existence of out-of-scope objects; still protect response metadata, viewable logs, and timing side channels where appropriate.

### Auditing a ReBAC decision

~~~json
{
  "event": "authorization.relationship_decision",
  "requestId": "req-901",
  "actorId": "user-lan",
  "action": "expense.managerApprove",
  "resourceId": "E-101",
  "tenantId": "T-A",
  "relation": "line_manager",
  "relationVersion": 12,
  "policyId": "manager-expense-approve.v1",
  "effect": "Deny",
  "reasonCode": "NO_ACTIVE_DIRECT_MANAGER_RELATION",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

This is illustrative data, excluding expense amounts or personal notes. For delegations, also record the delegator and verified scope. Audit **decisions** and **execution outcomes** separately: Permit at T1 followed by 0 rows updated at T2 is **Permit + Conflict**, not "approved".

### Operational monitoring

- Counts of duplicate active manager edges, cross-tenant edges, cycles, or orphans.
- HRIS/graph service sync lag and PIP data staleness.
- Deny rates by action, relation type, and tenant; spikes after org-chart changes.
- Permission caches not yet invalidated after revocation.
- Requests lacking Permit that still produced an update, export, or side effect — **must be 0**.

### Protecting privacy

Manager relationships reveal organizational structure and can indirectly expose HR details. Never allow an API to list the entire graph arbitrarily if a caller only has permission to view their team. Audits/logs should limit fields to required IDs and metadata with appropriate retention and access controls.

## 17. Manager relationship test matrix

**Test dataset:**

- `T-A`: Hà (director), Lan (manager), Minh and An (employees), Phúc (manager of another team).
- `T-B`: Bình (manager), Hoa (employee).
- Active **line manager** relationships: `Hà → Lan`, `Lan → Minh`, `Lan → An`, `Bình → Hoa`.
- `E-101`: tenant `T-A`, employee Minh, creator Minh, status pending, amount 500,000 VND.
- `E-102`: tenant `T-A`, employee An, creator An, status pending, amount 5,000,000 VND.
- `E-201`: tenant `T-B`, employee Hoa, creator Hoa, status pending.
- Lan has active manager role in `T-A` and limit 1,000,000 VND; Phúc is also an active manager in `T-A` but does not manage Minh/An.
- Hà has director role, with only `expense.readOrgSummary` via transitive relation; no `expense.managerApprove` permission in the example.

| Request | Expected | Explanation |
| --- | --- | --- |
| Lan approves `E-101` | **Permit** | Direct manager, matching tenant, pending, within limit |
| Phúc approves `E-101` | **Deny** | Same role and tenant but no manager relation |
| Bình approves `E-101` | **Deny** | Manager in another tenant |
| Hà approves `E-101` | **Deny** | Indirect manager only, lacks approve permission |
| Hà reads org summary for Minh | Can **Permit** | Director + transitive relation + summary policy |
| Lan approves `E-102` | **Deny** | Exceeds granted limit |
| Lan reads expense `E-101` | Can **Permit** | Direct report + `readTeam` permission |
| Lan reads Minh's `bankAccount` | **Deny** without dedicated field policy | Manager relation does not expose sensitive data |
| Lan approves expense Lan created | **Deny** | SoD forbids self-approval |
| Lan has manager role but edge to Minh expired | **Deny** | Relationship no longer valid |
| Lan has functional edge to Minh but no line edge | **Deny** for approval | Wrong relationship type |
| Lan no longer has active membership in `T-A` | **Deny** | Role/tenant no longer valid |
| Client sends fake `managerId=lan` and `employeeId=minh` | **Deny** if real resource/edge mismatches | Never trust client |
| HR transfers Minh to new manager between check and commit | **Do not commit** | Prevents TOCTOU |
| PIP timeout or malformed edge | **Do not execute** | Fail closed |
| Export includes expenses of `T-B` employees | **Deny/exclude from set** | Tenant isolation |

### TypeScript unit tests with `node:test`

Assuming types/functions imported from section 10:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const actor: Subject = { id: "lan", authenticated: true };
const membership: ManagerMembership = {
  userId: "lan",
  tenantId: "T-A",
  active: true,
  roles: ["manager"],
  approvalLimitMinorByCurrency: { VND: 1_000_000 }
};
const expense: Expense = {
  id: "E-101",
  tenantId: "T-A",
  employeeId: "minh",
  createdBy: "minh",
  status: "pending",
  amountMinor: 500_000,
  currency: "VND",
  version: 1
};
const link: VerifiedManagerLink = {
  managerId: "lan",
  reportId: "minh",
  tenantId: "T-A",
  relationType: "line_manager",
  status: "active",
  validFromMs: now - 1000,
  validUntilMs: now + 60_000,
  relationVersion: 12
};

const context: Context = {
  nowMs: now,
  managerLink: link,
  mandatoryObligationsAvailable: true
};

function effect(overrides: {
  action?: string;
  expense?: Expense;
  membership?: ManagerMembership | null;
  context?: Context;
  actor?: Subject;
} = {}) {
  return decideExpenseManagerAction({
    actor: overrides.actor ?? actor,
    action: overrides.action ?? "expense.managerApprove",
    expense: overrides.expense ?? expense,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    context: overrides.context ?? context
  }).effect;
}

test("direct manager with valid role/tenant/limit is Permitted", () => {
  assert.equal(effect(), "Permit");
});

test("non-direct manager is Denied", () => {
  assert.equal(effect({
    context: { ...context, managerLink: null }
  }), "Deny");
  assert.equal(effect({
    context: {
      ...context,
      managerLink: { ...link, relationType: "functional_manager" }
    }
  }), "Deny");
});

test("wrong tenant or non-matching report edge is Denied", () => {
  assert.equal(effect({
    expense: { ...expense, tenantId: "T-B" }
  }), "Deny");
  assert.equal(effect({
    context: {
      ...context,
      managerLink: { ...link, reportId: "nguoi-khac" }
    }
  }), "Deny");
});

test("revoked or expired relationship is Denied", () => {
  assert.equal(effect({
    context: {
      ...context,
      managerLink: { ...link, status: "revoked" }
    }
  }), "Deny");
  assert.equal(effect({
    context: {
      ...context,
      managerLink: { ...link, validUntilMs: now - 1 }
    }
  }), "Deny");
});

test("self-approval and pending constraint", () => {
  assert.equal(effect({
    expense: { ...expense, createdBy: "lan" }
  }), "Deny");
  assert.equal(effect({
    expense: { ...expense, status: "approved" }
  }), "Deny");
});

test("over limit or wrong currency is Denied", () => {
  assert.equal(effect({
    expense: { ...expense, amountMinor: 2_000_000 }
  }), "Deny");
  assert.equal(effect({
    expense: { ...expense, currency: "USD" }
  }), "Deny");
});

test("revoked role, different action, or failed obligation is Denied", () => {
  assert.equal(effect({
    membership: { ...membership, active: false }
  }), "Deny");
  assert.equal(effect({ action: "expense.exportTeam" }), "Deny");
  assert.equal(effect({
    context: { ...context, mandatoryObligationsAvailable: false }
  }), "Deny");
});
~~~

**Unit tests do not replace integration tests.** Real API tests must verify **database rows/versions, queue events, export files, and audits** after Deny or error. When a user submits a URL/ID of an out-of-scope expense, neither content nor sensitive metadata may be returned.

### Essential integration tests

1. **Manager changes between PDP and UPDATE:** simulate concurrency, ensuring the transaction does not commit unauthorized changes.
2. **Wrong resource employee:** client-claimed `employeeId` differing from actual data must be ignored or rejected.
3. **Role in another tenant:** roles must not carry across tenants.
4. **Reporting cycle:** importing an edge that creates a cycle must be detected/blocked; traversal must not hang.
5. **REST/GraphQL/gRPC paths:** every entry point for approval invokes equivalent enforcement.
6. **Bulk approve:** an ID belonging to another employee must not pass just because the first element had Permit.
7. **Export/query:** filter rows before counts, limits, and CSV generation; do not export sensitive fields.
8. **Delegation:** expired, out-of-scope, self-approval, and unauthorized re-delegation all Deny.
9. **PIP unavailable/stale cache:** never assume the user is manager; decisions meet freshness requirements.
10. **Audit/side effects:** do not emit webhooks or update state on Deny/Indeterminate.

## 18. Case study: mid-month manager change

An enterprise has:

~~~text
Tenant T-A:
  Manager Lan -> Minh
  Manager Phúc -> An

On 01/12, Minh transfers teams:
  New manager: Phúc
  Former manager: Lan
~~~

Minh submits expense `E-500` on 28/11, while still in Lan's team. On 02/12, Phúc receives the approval request. Business policy states "only the employee's **current** manager at approval time may approve", unless an approved delegation exists.

### Questions

1. On 02/12, can Lan approve `E-500` merely because she was manager when the expense was created?
2. Can Phúc approve `E-500` if he holds an active manager role and a current direct edge?
3. If the system used the manager **at the time the expense was incurred** instead of the current one, what data would need to be stored and verified?
4. If both Lan and Phúc appear as active direct managers due to a sync bug, how should the system behave?
5. If Hà is Phúc's director, can Hà self-approve `E-500` via the indirect relationship?
6. How can you protect a request Lan submitted on 30/11 that only commits on 02/12?
7. What must the audit record when a decision was Permit at the earlier time but is no longer valid at commit time?

### Suggested answers

1. **No** under the "current manager" policy: the old relationship has expired and cannot Permit on 02/12.
2. **Yes**, provided Phúc satisfies all permissions, tenant, direct relation, limit, pending state, SoD, and obligations.
3. Needs a **time-valid historical snapshot/relationship** and a policy defining when authority is anchored; never infer solely from expense creation time while skipping tenant/role checks.
4. If the business allows only one line manager, detect the conflict and **never pick one person randomly** to grant permission. Run remediation and fail safely.
5. **No**, if the approve action is restricted to direct managers. A director role or transitive path does not automatically grant that permission.
6. Use conditional updates/transactions verifying the edge is still active at write time, along with version and still-valid conditions; if mismatched, do not commit.
7. Record actor, action, resource, tenant, relation/policy version, and distinguish **authorization decision Permit** from **execution outcome Conflict/NotExecuted**, never falsely logging that the expense was approved.

### Practical exercise

Write a `leave.approve` policy allowing either *current direct manager* or *delegated acting manager*. Specify that both branches enforce common conditions: active membership in the same tenant, approve permission, pending leave, no self-approval, valid unexpired delegation, and within scope. Write tests for delegation expiring mid-request, revoked roles, and employee tenant transfer.

## 19. Manager relationship implementation checklist

- [ ] Distinguish the manager role (allowed to request actions) from direct/indirect/functional manager relationships (who is managed).
- [ ] Explicitly define relation types per action; do not inherit approve permissions via ancestors automatically.
- [ ] Bind manager edges to tenant, manager, report, status, validity window, and trusted source.
- [ ] Provide grant/modify/revoke workflows, reviews, auditing, and cache invalidation for every relationship.
- [ ] Never trust client-claimed `managerId`, `employeeId`, `tenantId`, or `isManager`.
- [ ] Resolve the real resource server-side; match relationship edges against `resource.employeeId`.
- [ ] Verify actor's membership/roles in the resource's tenant, not an arbitrary tenant.
- [ ] Combine RBAC, direct manager relation, state, SoD, limits, and obligations in policy.
- [ ] Managers do not inherently read salaries, `bankAccount`, or all sensitive fields.
- [ ] Graph traversal enforces cycle detection, depth limits, and safe handling of multi-manager/bad edges.
- [ ] Keep delegation separate from permanent reporting lines, with action/scope/duration/approval.
- [ ] PEP enforces server-side across REST, GraphQL, workers, lists, bulk, and exports.
- [ ] Without a valid Permit, on missing edges, or on PIP/PDP failure, **fail closed**.
- [ ] Conditional writes/transactions protect permissions if manager/role/resource changes between check and commit.
- [ ] Decision caches and role/edge versions have full scope, TTL, and revocation handling.
- [ ] Audits store actor/effective subject, relation, tenant, policy, and execution outcome without leaking excess data.
- [ ] Test same-tenant cross-team, cross-tenant, indirect-only, functional-only, and expired/revoked edges.
- [ ] Test self-approval, over-limit, jobs/exports, sync errors, and TOCTOU.
- [ ] Verify **zero database updates or side effects** occur without Permit.

## 20. Key takeaways

**Manager relationship** is a concrete relationship between a manager and a subordinate, not an all-access pass attached to the `manager` role. ReBAC uses relationship edges to determine **the exact employees or resources within management scope**, while RBAC states **which types of actions** the subject may request. To achieve Permit, the system must combine **subject – action – resource – context**, semantically accurate direct/indirect relations, tenant, membership, state, limits, and separation of duties. Relationships must come from trusted sources, carry validity/revocation, and handle malformed or stale graphs safely. Server-side PEPs must **deny by default**, execute only valid final Permits, and re-check at write time against TOCTOU; audits and tests must prove **no action, data, or side effect exceeds the granted management scope**.
