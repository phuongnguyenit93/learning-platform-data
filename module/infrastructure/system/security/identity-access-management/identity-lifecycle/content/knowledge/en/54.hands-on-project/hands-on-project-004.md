# Hands-on Project: Designing RBAC for IAM Identity Lifecycle Management

> **Chapter:** Hands-on Project  
> **Topic:** RBAC Design  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` — identity lifecycle management following **Joiner–Mover–Leaver**, from verification, account creation, and permission assignment to review and revocation upon role changes; integrating IdP, SSO, SCIM, RBAC/ABAC, service identities, auditing, and reducing residual access.  
> **Difficulty:** Intermediate | **Suggested Duration:** 120–180 minutes | **Environment:** Python 3.10+ (standard library only).

## 1. Problem Statement and Objectives

An organization shares an IAM system across multiple applications: an employee portal, source code repository, customer support system, billing, and identity administration tools. When a new employee is approved, administrators often assign groups based on intuition. After several department transfers, one person may end up holding both Finance and Engineering permissions. Some users can create and self-approve the same invoice; accounts of departed employees still retain application groups.

You are tasked with **designing a Role-Based Access Control (RBAC) policy** to replace ad-hoc direct user permission assignments. The design must answer five questions:

1. Which **resources and actions** need protection?
2. Which business roles receive which exact **least-privilege permissions**?
3. Who receives which roles, based on **verified HR sources** and which lifecycle state?
4. Which role combinations or operations must be denied by **Separation of Duties (SoD)**, tenant, MFA, or data ownership?
5. During **Mover/Leaver**, which permissions must be removed, verified, and logged?

This lab designs and validates policy; actually assigning groups to the IdP/applications via **SCIM** or APIs is a downstream execution step. RBAC states *who has what kind of permission*; SSO/OIDC/SAML authenticates sessions; ABAC adds conditions on identity, resource, and context. An identity holding roles in IAM does not mean downstream accounts are provisioned or that a login session is secure.

### Deliverables to Complete

- **Permission catalog** with names, resources, actions, and risk levels.
- **Role–permission matrix** limiting privileges and supporting review.
- **Role assignment rules** by department/job title, lifecycle state, and tenant.
- **SoD matrix** blocking conflicting role combinations; ABAC conditions for sensitive operations.
- **Policy checker** running locally to make ALLOW/DENY decisions and detect invalid role assignments.
- **Role change and offboarding scenarios**, test table, evidence logs, and production integration recommendations.

## 2. Defining the RBAC Model

The core RBAC model consists of **User/Subject (U)**, **Role (R)**, **Permission (P)**, and two relations:

- **User–Role Assignment (UA):** who holds which role, within which tenant scope.
- **Permission–Role Assignment (PA):** which actions a role permits.

During a login session, only authorized and active roles count as effective permissions. For this project, complex role hierarchies are unnecessary: each role has an explicit permission set, and a user may hold multiple non-conflicting roles. Avoid creating an overarching "super-role" that unintentionally inherits excessive privileges.

```mermaid
flowchart LR
  H["HR: verified personnel and job titles"] --> I["IAM identity registry"]
  I --> UA["User–Role Assignment in tenant"]
  RP["Role–Permission Matrix"] --> PDP["Policy Decision Point"]
  UA --> PDP
  C["ABAC: state, tenant, MFA, owner"] --> PDP
  PDP -->|ALLOW/DENY| APP["Application / API"]
  UA --> PROV["SCIM / provisioning adapter"]
  PROV --> IDP["IdP / application groups"]
  IDP --> APP
  AR["Access review & audit"] --> UA
```

### 2.1. Permission Catalog

Permissions are named in `resource:action` format, representing backend/API actions; names must be consistent and not tied to UI screen labels.

| Permission | Resource / Action | Risk | Additional Conditions |
|---|---|---|---|
| `portal:view` | View employee portal | Low | Identity ACTIVE, matching tenant |
| `repo:read` | Read authorized team code repositories | Medium | Tenant and repository scope checked at app |
| `ticket:read` | View authorized tickets | Medium | Queue/customer scope at app |
| `ticket:reply` | Reply to tickets | Medium | Permission check on specific ticket |
| `invoice:read` | View invoices | Medium | Matching tenant and data scope |
| `invoice:create` | Create requests/invoices | High | Limit policies and transaction attributes at app |
| `invoice:approve` | Approve invoices | High | MFA, different creator, matching tenant and limits |
| `identity:assign` | Grant or revoke another person's roles | Very High | MFA, no self-granting, approval workflow |
| `identity:review` | Read effective permissions for review | High | MFA, scope and audit data limits |

**Lab limitation note:** The checker below implements conditions for tenant, state, effective date, MFA, no self-approval of transactions, and no self-assignment of roles. Conditions for repository, queue, invoice scope, and monetary limits must be added to the production application's policy decision point, as the lab lacks detailed resource data.

### 2.2. Role–Permission Matrix

| Role | Assigned Permissions | Who Typically Holds It? |
|---|---|---|
| `employee` | `portal:view` | ACTIVE employees |
| `engineering_reader` | `repo:read` | Engineering / Developer |
| `support_agent` | `ticket:read`, `ticket:reply` | Support / Agent |
| `finance_requester` | `invoice:read`, `invoice:create` | Finance / Clerk |
| `finance_approver` | `invoice:read`, `invoice:approve` | Finance / Manager |
| `iam_operator` | `identity:assign` | Security / IAM Operator |
| `iam_reviewer` | `identity:review` | Security / IAM Reviewer |

Job titles are **not roles**. HR job titles are mapped via *job-role mapping*, e.g., `Engineering|Developer → employee + engineering_reader`. Never assign permissions directly by email, and never trust a client-supplied `requested_role` field.

### 2.3. HR-Driven Role Assignment Rules

| Department | Job Title | Policy Roles |
|---|---|---|
| Engineering | Developer | `employee`, `engineering_reader` |
| Support | Agent | `employee`, `support_agent` |
| Finance | Clerk | `employee`, `finance_requester` |
| Finance | Manager | `employee`, `finance_approver` |
| Security | IAM Operator | `employee`, `iam_operator` |
| Security | IAM Reviewer | `employee`, `iam_reviewer` |

Roles are assigned only after the HR/approval source is verified and the start date has arrived. `PENDING_START` or `DISABLED` accounts have no effective roles. Any exception (e.g., temporary extra access) requires a separate request with an owner, approval, expiration, and revocation schedule; the lab intentionally does **not** support ad-hoc exceptions.

### 2.4. Separation of Duties (SoD)

| Conflicting Role Pair | Why Block It? |
|---|---|
| `finance_requester` + `finance_approver` | One person must not both create and approve requests under the same business model |
| `iam_operator` + `iam_reviewer` | The person granting permissions must not act as the independent control/reviewer |

This is **Static SoD (SSD)**: reject immediately when an assignment configuration contains two conflicting roles. At the operation level, there is also **Dynamic SoD (DSD)**: even when a user holds a valid approval role, they still cannot approve **an invoice they created themselves**. Similarly, an IAM operator cannot self-assign roles. These are per-action conditions beyond a pure RBAC matrix.

## 3. Architecture and Decision Flow

```mermaid
flowchart TD
  A["API requests operation"] --> B{"Subject valid and ACTIVE?"}
  B -- No --> DENY["DENY + reason"]
  B -- Yes --> C{"start_date reached?"}
  C -- No --> DENY
  C -- Yes --> D{"Subject tenant = resource tenant?"}
  D -- No --> DENY
  D -- Yes --> E{"Current roles grant permission?"}
  E -- No --> DENY
  E -- Yes --> F{"MFA for sensitive permission?"}
  F -- No --> DENY
  F -- Yes --> G{"Satisfies dynamic SoD & resource rules?"}
  G -- No --> DENY
  G -- Yes --> ALLOW["ALLOW + audit"]
```

**Deny by default:** any undefined subject, role, permission, tenant, or required attribute is denied. Do not infer that holding the `employee` role grants access to every resource in the same tenant; applications must still check object-level scope (repository, queue, invoice, dollar limit, etc.).

### Trust Boundaries

- **Source of role assignments:** verified HR data, approvals, and IAM rules; never take roles from a user's HTTP request.
- **Source of resource tenant and owner:** resources queried by a trusted backend, never trust caller-asserted strings in production.
- **Source of MFA:** verified assertions/claims from the session or IdP, never trust a UI checkbox or client-passed flag.
- **Source of state:** identity registry updated from Joiner–Mover–Leaver with version control and auditing.
- **Enforcement point:** the application/API (PEP) enforces the PDP's decision. SSO tokens/groups can lag when roles change; sensitive permissions must check current state or enforce appropriately short session lifetimes.

## 4. Creating the Policy Dataset

This lab uses a self-contained JSON file instead of deploying a real IdP. Create a dedicated lab directory:

```text
iam-rbac-lab/
├── rbac-policy.json
└── rbac_lab.py
```

Save the following content into `rbac-policy.json`. Names, emails, and subjects are all **dummy data**; `example.test` is not a real email domain.

```json
{
  "version": "rbac-lab-v1",
  "permission_catalog": [
    "portal:view", "repo:read", "ticket:read", "ticket:reply",
    "invoice:read", "invoice:create", "invoice:approve",
    "identity:assign", "identity:review"
  ],
  "role_permissions": {
    "employee": ["portal:view"],
    "engineering_reader": ["repo:read"],
    "support_agent": ["ticket:read", "ticket:reply"],
    "finance_requester": ["invoice:read", "invoice:create"],
    "finance_approver": ["invoice:read", "invoice:approve"],
    "iam_operator": ["identity:assign"],
    "iam_reviewer": ["identity:review"]
  },
  "job_roles": {
    "Engineering|Developer": ["employee", "engineering_reader"],
    "Support|Agent": ["employee", "support_agent"],
    "Finance|Clerk": ["employee", "finance_requester"],
    "Finance|Manager": ["employee", "finance_approver"],
    "Security|IAM Operator": ["employee", "iam_operator"],
    "Security|IAM Reviewer": ["employee", "iam_reviewer"]
  },
  "sod": [
    ["finance_requester", "finance_approver"],
    ["iam_operator", "iam_reviewer"]
  ],
  "sensitive_permissions": [
    "invoice:approve", "identity:assign", "identity:review"
  ],
  "identities": [
    {
      "identity_id": "sub-100001",
      "employee_id": "EMP-100001",
      "tenant_id": "tenant-a",
      "work_email": "dev@example.test",
      "department": "Engineering",
      "job_title": "Developer",
      "start_date": "2020-01-01",
      "state": "ACTIVE",
      "roles": ["employee", "engineering_reader"]
    },
    {
      "identity_id": "sub-100002",
      "employee_id": "EMP-100002",
      "tenant_id": "tenant-a",
      "work_email": "support@example.test",
      "department": "Support",
      "job_title": "Agent",
      "start_date": "2020-01-01",
      "state": "ACTIVE",
      "roles": ["employee", "support_agent"]
    },
    {
      "identity_id": "sub-100003",
      "employee_id": "EMP-100003",
      "tenant_id": "tenant-a",
      "work_email": "clerk@example.test",
      "department": "Finance",
      "job_title": "Clerk",
      "start_date": "2020-01-01",
      "state": "ACTIVE",
      "roles": ["employee", "finance_requester"]
    },
    {
      "identity_id": "sub-100004",
      "employee_id": "EMP-100004",
      "tenant_id": "tenant-a",
      "work_email": "manager@example.test",
      "department": "Finance",
      "job_title": "Manager",
      "start_date": "2020-01-01",
      "state": "ACTIVE",
      "roles": ["employee", "finance_approver"]
    },
    {
      "identity_id": "sub-100005",
      "employee_id": "EMP-100005",
      "tenant_id": "tenant-a",
      "work_email": "operator@example.test",
      "department": "Security",
      "job_title": "IAM Operator",
      "start_date": "2020-01-01",
      "state": "ACTIVE",
      "roles": ["employee", "iam_operator"]
    },
    {
      "identity_id": "sub-100006",
      "employee_id": "EMP-100006",
      "tenant_id": "tenant-a",
      "work_email": "reviewer@example.test",
      "department": "Security",
      "job_title": "IAM Reviewer",
      "start_date": "2020-01-01",
      "state": "ACTIVE",
      "roles": ["employee", "iam_reviewer"]
    },
    {
      "identity_id": "sub-100007",
      "employee_id": "EMP-100007",
      "tenant_id": "tenant-a",
      "work_email": "future@example.test",
      "department": "Support",
      "job_title": "Agent",
      "start_date": "2099-01-01",
      "state": "PENDING_START",
      "roles": []
    },
    {
      "identity_id": "sub-100008",
      "employee_id": "EMP-100008",
      "tenant_id": "tenant-a",
      "work_email": "leaver@example.test",
      "department": "Finance",
      "job_title": "Clerk",
      "start_date": "2020-01-01",
      "state": "DISABLED",
      "roles": []
    },
    {
      "identity_id": "sub-200001",
      "employee_id": "EMP-200001",
      "tenant_id": "tenant-b",
      "work_email": "dev-other-tenant@example.test",
      "department": "Engineering",
      "job_title": "Developer",
      "start_date": "2020-01-01",
      "state": "ACTIVE",
      "roles": ["employee", "engineering_reader"]
    }
  ]
}
```

**Reading the data before coding:** `sub-100001` is a developer in `tenant-a`, whereas `sub-200001` has the same job role in `tenant-b`. Having the same role does **not** grant cross-tenant access. `sub-100007` has not started work yet and `sub-100008` is disabled, so neither holds effective roles.

## 5. Writing the RBAC/ABAC Checker Tool

Create `rbac_lab.py`. The tool supports four operations:

- `validate`: verifies policy structure, valid permissions, HR-aligned assignments, uniqueness, and Static SoD.
- `matrix`: prints the expected effective permissions of each role (for review).
- `check`: returns an ALLOW/DENY decision for a subject, permission, tenant, and operation conditions; prints reason and UTC timestamp.
- `review`: prints assignments to prepare for access certification.

```python
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

KEYS = {
    "version", "permission_catalog", "role_permissions",
    "job_roles", "sod", "sensitive_permissions", "identities",
}
IDENTITY_KEYS = {
    "identity_id", "employee_id", "tenant_id", "work_email",
    "department", "job_title", "start_date", "state", "roles",
}
STATES = {"ACTIVE", "PENDING_START", "DISABLED"}
TENANTS = {"tenant-a", "tenant-b"}


def fail(message):
    raise ValueError(message)


def require(condition, message):
    if not condition:
        fail(message)


def unique_object(pairs):
    """Reject duplicate JSON keys; do not silently take the last value."""
    result = {}
    for key, value in pairs:
        if key in result:
            fail(f"DUPLICATE_JSON_KEY: {key}")
        result[key] = value
    return result


def now_utc():
    return dt.datetime.now(dt.timezone.utc)


def ensure_list_of_str(value, label, nonempty=False):
    require(isinstance(value, list), f"{label}: NOT_LIST")
    require(not nonempty or bool(value), f"{label}: EMPTY")
    require(all(isinstance(x, str) and x for x in value),
            f"{label}: INVALID_ITEM")
    require(len(value) == len(set(value)), f"{label}: DUPLICATE_ITEM")


def validate_policy(policy):
    require(isinstance(policy, dict) and set(policy) == KEYS,
            "INVALID_TOP_LEVEL_SCHEMA")
    require(isinstance(policy["version"], str) and policy["version"],
            "INVALID_VERSION")

    permissions = policy["permission_catalog"]
    ensure_list_of_str(permissions, "permission_catalog", nonempty=True)
    require(all(re.fullmatch(r"[a-z][a-z0-9_-]*:[a-z][a-z0-9_-]*", p)
                for p in permissions), "INVALID_PERMISSION_NAME")
    catalog = set(permissions)

    role_permissions = policy["role_permissions"]
    require(isinstance(role_permissions, dict) and bool(role_permissions),
            "INVALID_ROLE_PERMISSIONS")
    roles = set(role_permissions)
    require(all(re.fullmatch(r"[a-z][a-z0-9_]*", r) for r in roles),
            "INVALID_ROLE_NAME")
    for role, assigned in role_permissions.items():
        ensure_list_of_str(assigned, f"role {role}", nonempty=True)
        require(set(assigned) <= catalog,
                f"UNKNOWN_PERMISSION_IN_ROLE: {role}")

    mappings = policy["job_roles"]
    require(isinstance(mappings, dict) and bool(mappings),
            "INVALID_JOB_ROLES")
    for job, job_role_list in mappings.items():
        require(isinstance(job, str) and len(job.split("|")) == 2,
                f"INVALID_JOB_MAPPING: {job}")
        ensure_list_of_str(job_role_list, f"job {job}", nonempty=True)
        require(set(job_role_list) <= roles,
                f"UNKNOWN_ROLE_IN_MAPPING: {job}")

    pairs = policy["sod"]
    require(isinstance(pairs, list), "INVALID_SOD_SCHEMA")
    seen_pairs = set()
    for pair in pairs:
        require(isinstance(pair, list) and len(pair) == 2,
                "INVALID_SOD_PAIR")
        ensure_list_of_str(pair, "sod_pair", nonempty=True)
        require(set(pair) <= roles, "UNKNOWN_ROLE_IN_SOD")
        normalized = tuple(sorted(pair))
        require(normalized not in seen_pairs, "DUPLICATE_SOD_PAIR")
        seen_pairs.add(normalized)

    sensitive = policy["sensitive_permissions"]
    ensure_list_of_str(sensitive, "sensitive_permissions")
    require(set(sensitive) <= catalog, "UNKNOWN_SENSITIVE_PERMISSION")

    identities = policy["identities"]
    require(isinstance(identities, list), "INVALID_IDENTITIES")
    seen_subjects, seen_employees, seen_emails = set(), set(), set()
    for item in identities:
        require(isinstance(item, dict) and set(item) == IDENTITY_KEYS,
                "INVALID_IDENTITY_SCHEMA")
        for field in IDENTITY_KEYS - {"roles"}:
            require(isinstance(item[field], str) and item[field],
                    f"INVALID_IDENTITY_FIELD: {field}")
        require(re.fullmatch(r"sub-[0-9]{6}", item["identity_id"]) is not None,
                "INVALID_SUBJECT_ID")
        require(re.fullmatch(r"EMP-[0-9]{6}", item["employee_id"]) is not None,
                "INVALID_EMPLOYEE_ID")
        require(item["tenant_id"] in TENANTS, "INVALID_TENANT")
        require(re.fullmatch(r"[a-z0-9._%+-]+@example\.test",
                             item["work_email"]) is not None,
                "INVALID_LAB_EMAIL")
        require(item["state"] in STATES, "INVALID_LIFECYCLE_STATE")
        start = dt.date.fromisoformat(item["start_date"])
        require(start.isoformat() == item["start_date"],
                "INVALID_START_DATE")

        ensure_list_of_str(item["roles"], "assigned_roles")
        assigned = set(item["roles"])
        require(assigned <= roles, "UNKNOWN_ASSIGNED_ROLE")
        for pair in pairs:
            require(not set(pair) <= assigned,
                    f"SOD_CONFLICT: {item['identity_id']} {pair}")

        subject = item["identity_id"]
        person_key = (item["tenant_id"], item["employee_id"])
        email_key = (item["tenant_id"], item["work_email"])
        require(subject not in seen_subjects, "DUPLICATE_SUBJECT")
        require(person_key not in seen_employees, "DUPLICATE_EMPLOYEE_IN_TENANT")
        require(email_key not in seen_emails, "DUPLICATE_EMAIL_IN_TENANT")
        seen_subjects.add(subject)
        seen_employees.add(person_key)
        seen_emails.add(email_key)

        job_key = item["department"] + "|" + item["job_title"]
        require(job_key in mappings, f"NO_JOB_MAPPING: {job_key}")
        if item["state"] == "ACTIVE":
            require(start <= now_utc().date(),
                    f"ACTIVE_BEFORE_START: {subject}")
            require(assigned == set(mappings[job_key]),
                    f"ROLE_DRIFT_FROM_HR: {subject}")
        else:
            require(not assigned, f"INACTIVE_WITH_ROLES: {subject}")

    return policy


def load(path):
    text = Path(path).read_text(encoding="utf-8")
    return validate_policy(json.loads(text, object_pairs_hook=unique_object))


def effective(policy, subject):
    answer = set()
    for role in subject["roles"]:
        answer.update(policy["role_permissions"][role])
    return sorted(answer)


def find_subject(policy, identity_id):
    return next((x for x in policy["identities"]
                 if x["identity_id"] == identity_id), None)


def decide(policy, args):
    subject = find_subject(policy, args.subject)
    if subject is None:
        return "DENY", "UNKNOWN_SUBJECT"
    if subject["state"] != "ACTIVE":
        return "DENY", "LIFECYCLE_NOT_ACTIVE"
    if dt.date.fromisoformat(subject["start_date"]) > now_utc().date():
        return "DENY", "BEFORE_START_DATE"
    if subject["tenant_id"] != args.resource_tenant:
        return "DENY", "TENANT_MISMATCH"
    if args.permission not in policy["permission_catalog"]:
        return "DENY", "UNKNOWN_PERMISSION"
    if args.permission not in effective(policy, subject):
        return "DENY", "ROLE_DOES_NOT_GRANT_PERMISSION"
    if args.permission in policy["sensitive_permissions"] and not args.mfa:
        return "DENY", "MFA_REQUIRED"

    # Dynamic SoD: resource attributes must come from a trusted backend.
    if args.permission == "invoice:approve":
        if not args.owner:
            return "DENY", "MISSING_INVOICE_OWNER"
        if args.owner == subject["identity_id"]:
            return "DENY", "SELF_APPROVAL_FORBIDDEN"
        owner = find_subject(policy, args.owner)
        if owner is None or owner["tenant_id"] != subject["tenant_id"]:
            return "DENY", "UNKNOWN_OR_CROSS_TENANT_OWNER"
    if args.permission == "identity:assign":
        if not args.target:
            return "DENY", "MISSING_ASSIGNMENT_TARGET"
        if args.target == subject["identity_id"]:
            return "DENY", "SELF_ROLE_GRANT_FORBIDDEN"
        target = find_subject(policy, args.target)
        if target is None or target["tenant_id"] != subject["tenant_id"]:
            return "DENY", "UNKNOWN_OR_CROSS_TENANT_TARGET"
        if target["state"] != "ACTIVE":
            return "DENY", "TARGET_NOT_ACTIVE"

    return "ALLOW", "POLICY_SATISFIED"


def show_matrix(policy):
    for role, permissions in sorted(policy["role_permissions"].items()):
        print(f"{role}: {', '.join(sorted(permissions))}")


def show_review(policy):
    for subject in sorted(policy["identities"],
                          key=lambda x: x["identity_id"]):
        p = effective(policy, subject)
        if subject["state"] != "ACTIVE":
            p = []
        sensitive = sorted(set(p) & set(policy["sensitive_permissions"]))
        record = {
            "subject": subject["identity_id"],
            "tenant": subject["tenant_id"],
            "state": subject["state"],
            "roles": subject["roles"],
            "effective_permissions": p,
            "sensitive_permissions": sensitive,
        }
        print(json.dumps(record, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description="IAM RBAC design lab")
    parser.add_argument("--policy", default="rbac-policy.json")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    sub.add_parser("matrix")
    sub.add_parser("review")
    check = sub.add_parser("check")
    check.add_argument("--subject", required=True)
    check.add_argument("--permission", required=True)
    check.add_argument("--resource-tenant", required=True)
    check.add_argument("--mfa", action="store_true")
    check.add_argument("--owner", help="Invoice creator: identity_id")
    check.add_argument("--target", help="Role assignment target: identity_id")
    args = parser.parse_args()

    policy = load(args.policy)
    if args.command == "validate":
        print(f"POLICY_VALID: {policy['version']}; "
              f"identities={len(policy['identities'])}; "
              f"roles={len(policy['role_permissions'])}")
    elif args.command == "matrix":
        show_matrix(policy)
    elif args.command == "review":
        show_review(policy)
    else:
        result, reason = decide(policy, args)
        print(json.dumps({
            "at_utc": now_utc().isoformat(),
            "policy_version": policy["version"],
            "subject": args.subject,
            "permission": args.permission,
            "resource_tenant": args.resource_tenant,
            "decision": result,
            "reason": reason,
        }, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"POLICY_ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
```

**Implementation boundaries:** This is an educational policy evaluator, not a production authorization server. It reads a trusted policy file from disk, does not verify tokens/claims, does not provision SCIM accounts, does not talk to an IdP, does not store immutable audit logs, and does not query resource attributes from a backend. Therefore, `--mfa`, `--owner`, `--resource-tenant`, and `--target` are for simulation only: in a real application, those attributes must come from verified data. Specifically, `identity:assign` here only checks **administrative feature access**; actually assigning a role also requires verifying allowed roles, approval status, recipient SoD, and audit logging in a separate administrative workflow.


## 6. Running Tests and Explaining Decisions

Run commands from the lab directory containing `rbac-policy.json` and `rbac_lab.py`:

```bash
python rbac_lab.py validate
python rbac_lab.py matrix
python rbac_lab.py review
```

Result of `validate` on the sample policy:

```text
POLICY_VALID: rbac-lab-v1; identities=9; roles=7
```

`matrix` must list all seven roles and their declared permissions accurately. `review` prints nine JSON records: ACTIVE users have their corresponding roles/permissions; `PENDING_START` or `DISABLED` users have an empty effective permission list. Records for `tenant-a` and `tenant-b` must remain distinct.

### 6.1. Matching Role: Allowed

A developer reads a repository in their own tenant:

```bash
python rbac_lab.py check --subject sub-100001 --permission repo:read --resource-tenant tenant-a
```

Verify the JSON output has `decision: "ALLOW"` and `reason: "POLICY_SATISFIED"`. MFA is not required here because `repo:read` is not in `sensitive_permissions` of the lab policy; a real application must still verify specific repository scope and may enforce stricter conditions.

A support agent replies to a ticket:

```bash
python rbac_lab.py check --subject sub-100002 --permission ticket:reply --resource-tenant tenant-a
```

Expected: `ALLOW`. A developer attempting this permission will be denied:

```bash
python rbac_lab.py check --subject sub-100001 --permission ticket:reply --resource-tenant tenant-a
```

Expected: `DENY` with reason `ROLE_DOES_NOT_GRANT_PERMISSION`.

### 6.2. Holding a Role Does Not Mean Cross-Tenant Access

The same `engineering_reader` role appears in both tenants. Run:

```bash
python rbac_lab.py check --subject sub-100001 --permission repo:read --resource-tenant tenant-b
python rbac_lab.py check --subject sub-200001 --permission repo:read --resource-tenant tenant-b
```

The respective outputs are:

| Subject | Resource Tenant | Decision |
|---|---|---|
| `sub-100001` (tenant-a) | `tenant-b` | `DENY: TENANT_MISMATCH` |
| `sub-200001` (tenant-b) | `tenant-b` | `ALLOW: POLICY_SATISFIED` |

**Key takeaway:** Roles decide which action types are allowed. Tenant and object-level resource permissions must still be enforced at the policy enforcement point.

### 6.3. Joiner and Leaver States

```bash
python rbac_lab.py check --subject sub-100007 --permission ticket:read --resource-tenant tenant-a
python rbac_lab.py check --subject sub-100008 --permission invoice:create --resource-tenant tenant-a
```

Both return `DENY: LIFECYCLE_NOT_ACTIVE`. `sub-100007` has not reached their start date, while `sub-100008` has been disabled. Removing effective roles in policy does not automatically revoke tokens or downstream permissions; the Leaver workflow must send revocation requests to the IdP and applications, then reconcile.

### 6.4. MFA and Dynamic SoD When Approving Invoices

The user with the `finance_approver` role is `sub-100004`. Suppose an invoice was created by `sub-100003` in `tenant-a`:

```bash
# Missing MFA => DENY.
python rbac_lab.py check --subject sub-100004 --permission invoice:approve --resource-tenant tenant-a --owner sub-100003

# With MFA, creator differs from approver => ALLOW.
python rbac_lab.py check --subject sub-100004 --permission invoice:approve --resource-tenant tenant-a --owner sub-100003 --mfa

# With MFA, but creator is also the approver => DENY.
python rbac_lab.py check --subject sub-100004 --permission invoice:approve --resource-tenant tenant-a --owner sub-100004 --mfa
```

Result sequence: `MFA_REQUIRED`, `POLICY_SATISFIED`, `SELF_APPROVAL_FORBIDDEN`. The `--owner` flag in the lab represents the invoice creator ID fetched from trusted resource data. In real systems, never let users self-declare a different owner to bypass SoD.

Note: The lab only checks *who is permitted to approve from a permission perspective*. The backend must still verify invoice state, monetary limits, transaction version, prior approval state, and prevent replays from causing duplicate approvals.

### 6.5. IAM Admin Privileges and Self-Granting Roles

```bash
# Operator without verified MFA => DENY.
python rbac_lab.py check --subject sub-100005 --permission identity:assign --resource-tenant tenant-a --target sub-100004

# With MFA, but attempting to grant role to self => DENY.
python rbac_lab.py check --subject sub-100005 --permission identity:assign --resource-tenant tenant-a --target sub-100005 --mfa

# With MFA, target in another tenant => DENY.
python rbac_lab.py check --subject sub-100005 --permission identity:assign --resource-tenant tenant-a --target sub-200001 --mfa

# Admin feature access for an ACTIVE target in the same tenant => ALLOW.
python rbac_lab.py check --subject sub-100005 --permission identity:assign --resource-tenant tenant-a --target sub-100004 --mfa
```

Reasons in order: `MFA_REQUIRED`, `SELF_ROLE_GRANT_FORBIDDEN`, `UNKNOWN_OR_CROSS_TENANT_TARGET`, `POLICY_SATISFIED`. The final decision **only permits entering the role-assignment workflow**, not executing a role grant directly. The admin service must further validate the target role, job-mapping fit, SoD conflicts, approval ticket, and logging before modifying anything.

### 6.6. Expected vs. Actual Comparison

| Case | Correct Decision | Reason |
|---|---|---|
| Developer reads own tenant's repository | ALLOW | Role `engineering_reader` has `repo:read` |
| Developer replies to ticket | DENY | Lacks `ticket:reply` |
| `tenant-a` developer reads `tenant-b` resource | DENY | `TENANT_MISMATCH` |
| Finance Manager approves invoice without MFA | DENY | `MFA_REQUIRED` |
| Finance Manager approves another's invoice with MFA | ALLOW | Satisfies RBAC and owner condition |
| Finance Manager approves own invoice | DENY | `SELF_APPROVAL_FORBIDDEN` |
| IAM Operator self-grants permission | DENY | `SELF_ROLE_GRANT_FORBIDDEN` |
| IAM Operator acts on target in another tenant | DENY | `UNKNOWN_OR_CROSS_TENANT_TARGET` |
| Employee before start date | DENY | `LIFECYCLE_NOT_ACTIVE` |
| Departed employee | DENY | `LIFECYCLE_NOT_ACTIVE` |

## 7. Mover Exercise: Changing Roles and Revoking Old Permissions

Suppose `sub-100001` transfers from **Engineering / Developer** to **Support / Agent**. The resulting state must be computed from the new approved HR source:

| State | Department / Job Title | Effective Roles | Effective Permissions |
|---|---|---|---|
| Before Mover | Engineering / Developer | `employee`, `engineering_reader` | `portal:view`, `repo:read` |
| After Mover | Support / Agent | `employee`, `support_agent` | `portal:view`, `ticket:read`, `ticket:reply` |
| Permissions to revoke | — | `engineering_reader` | `repo:read` |

Copy `rbac-policy.json` to `rbac-policy-mover.json` in the lab directory using an editor or OS file copy. For **only the record with `identity_id="sub-100001"`**, change:

```json
{
  "department": "Support",
  "job_title": "Agent",
  "roles": ["employee", "support_agent"]
}
```

These are **the fields to change**, not the entire object: keep `identity_id`, `employee_id`, `tenant_id`, `work_email`, `start_date`, and `state` unchanged. Update the copy's `version` to `rbac-lab-v2-mover`.

Then run:

```bash
python rbac_lab.py --policy rbac-policy-mover.json validate
python rbac_lab.py --policy rbac-policy-mover.json check --subject sub-100001 --permission repo:read --resource-tenant tenant-a
python rbac_lab.py --policy rbac-policy-mover.json check --subject sub-100001 --permission ticket:reply --resource-tenant tenant-a
```

Expected: policy valid; `repo:read` returns `DENY: ROLE_DOES_NOT_GRANT_PERMISSION`; `ticket:reply` returns `ALLOW`. If you add `support_agent` but forget to remove `engineering_reader`, the validator reports `ROLE_DRIFT_FROM_HR`. That is a sign of **residual access**.

In production, after updating desired state:

1. Remove the IdP/SCIM group or application role representing `engineering_reader`; block unauthorized requests immediately at the enforcement point.
2. Provision `support_agent` and only the newly approved permissions.
3. Reconcile actual state in repositories, the ticketing system, SSO sessions, and direct grants.
4. Record evidence of actor, HR ticket, old/new permissions, timestamps, and ACKs from each application.

If an application supports membership updates via SCIM Groups, revocation can be a PATCH with `op: remove` for the exact member. Use the provider's **real Group and User IDs**; never guess from group names or emails. Removing an IdP group may not terminate active sessions, so session re-evaluation/revocation policies are still needed.

## 8. Leaver and Joiner Exercises

### 8.1. Leaver: Deny and Revoke

Create a copy `rbac-policy-leaver.json` from the original policy, setting `sub-100003` (Finance Clerk) to:

```json
{
  "state": "DISABLED",
  "roles": []
}
```

Keep other fields unchanged and update `version` to mark the policy revision. Then run:

```bash
python rbac_lab.py --policy rbac-policy-leaver.json validate
python rbac_lab.py --policy rbac-policy-leaver.json check --subject sub-100003 --permission invoice:create --resource-tenant tenant-a
```

The checker must report the policy valid and return `DENY: LIFECYCLE_NOT_ACTIVE`. In enterprise environments, **Leaver is not finished just by editing a policy file**. You must disable the account at the IdP, block SSO, revoke refresh/access tokens and sessions where possible, remove application groups/entitlements, invalidate keys/credentials, inspect related service accounts, and reconcile after revocation.

### 8.2. Joiner: Start-Date Conditional Access

`sub-100007` is `PENDING_START` with date `2099-01-01` and empty roles. This is the correct state for an approved Joiner whose start date has not arrived. When the date arrives and HR confirms validity, the workflow transitions to:

```json
{
  "state": "ACTIVE",
  "roles": ["employee", "support_agent"]
}
```

The checker has no mock clock flag; it uses real UTC dates, so **do not modify the future subject's state in the policy file to force a test PASS**. To test a due Joiner scenario, create a new subject with a past `start_date`, `state=ACTIVE`, and mapped roles, then run `validate`/`check`. Activation in production must come from trusted HR sources and schedulers.

## 9. Testing SoD and Policy Drift

Create a copy of the policy file for each test. Modify only the copy, run `validate`, record the result, then restore the copy or create a fresh one for the next test.

| Test | Modification / Request | Expected Result |
|---|---|---|
| Conflicting role assignment | Add `finance_approver` to `sub-100003` who holds `finance_requester` | `SOD_CONFLICT` |
| Both assigning and reviewing roles | Add `iam_reviewer` to `sub-100005` who is `iam_operator` | `SOD_CONFLICT` |
| Role mismatched with HR title | Change Developer's role to `support_agent` while keeping Department/Job title | `ROLE_DRIFT_FROM_HR` |
| DISABLED user still has roles | Add `finance_requester` to `sub-100008` | `INACTIVE_WITH_ROLES` |
| Job mapping points to nonexistent role | Add `fake_admin` in `job_roles` | `UNKNOWN_ROLE_IN_MAPPING` |
| Role contains unlisted permission | Add `system:root` to `engineering_reader` | `UNKNOWN_PERMISSION_IN_ROLE` |
| Duplicate permission in a role | Repeat `repo:read` in `engineering_reader` array | `DUPLICATE_ITEM` |
| Out-of-scope tenant | Change `tenant_id` to `tenant-x` | `INVALID_TENANT` |
| Duplicate employee ID in tenant | Duplicate another user's `employee_id` in same tenant with different subject | `DUPLICATE_EMPLOYEE_IN_TENANT` |
| Duplicate JSON key | Put two `"state"` keys in the same object | `DUPLICATE_JSON_KEY` |
| Nonexistent subject | Use `--subject sub-999999` | `DENY: UNKNOWN_SUBJECT` |
| Undeclared permission | Use `--permission database:drop` | `DENY: UNKNOWN_PERMISSION` |
| Missing owner on approval | Finance Manager with MFA without `--owner` | `DENY: MISSING_INVOICE_OWNER` |
| Owner in different tenant | `tenant-a` Finance Manager approves invoice owned by `sub-200001` | `DENY: UNKNOWN_OR_CROSS_TENANT_OWNER` |

**Error explanation:** The tool loads and validates the *entire policy* before returning decisions. If the file contains invalid assignments or SoD conflicts, the tool exits with `POLICY_ERROR` and exit code 2 rather than partially permitting an invalid policy. When the policy is valid but the request fails conditions, it outputs `DENY`. Distinguish both cases in your report.

### Intentional Weakness for Discussion

One could edit both `permission_catalog` and `role_permissions` to add a new permission, and `validate` would still PASS if the structure remained consistent. That **does not prove** the new permission is business-approved. Production requires a controlled source-of-truth, change approval, code review for policy-as-code, signed/versioned policies, restricted write permissions, and change logs. A schema checker only catches mechanical misconfigurations, not missing business authorization.

## 10. Access Review and Audit Evidence

Run:

```bash
python rbac_lab.py review
```

Each record contains subject, tenant, state, effective roles, permissions, and sensitive permissions. Reviewers must compare these against HR and **actual** granted permissions in the IdP/applications. For records no longer valid, revocation actions must be executed and confirmed complete.

Review form template:

| Field | Example / Meaning |
|---|---|
| `review_cycle` | Review cycle per policy, e.g., quarterly |
| `subject_id` / `tenant_id` | Identity under review, avoiding email keys |
| `hr_role` | Department and Job title from verified HR |
| `assigned_roles` | Current roles in IAM |
| `effective_permissions` | Permissions computed from roles at review time |
| `actual_entitlements` | Permissions/groups in the IdP and each SaaS app |
| `approval_reference` | Ticket, approver, expiration if applicable |
| `review_decision` | Keep / revoke / investigate and justification |
| `evidence` | Timestamp, actor, ACK, reconciliation result |

Do not include passwords, tokens, or unnecessary personal data in logs. The JSON output of `check` includes a UTC timestamp and reason for learner evidence, but it is **not an immutable audit log**. Production should forward audit records to a centralized log management system with restricted edit/delete access, role-based read access, and a retention policy.

### Role Review Checklist

- Does the role have a **business owner** and clear purpose description?
- Does each permission match the job function under **least privilege**?
- Does any role combine both creation and approval of the same transaction?
- Are roles scoped by tenant, application, and resource? Are there any unapproved global admin privileges?
- Are there expired temporary permissions or exceptions? Is there revocation evidence?
- Do Movers retain old roles? Do Leavers still have groups, API keys, or sessions?
- Does IAM's list match reality in IdP/SaaS? Are there orphan accounts?
- Do service accounts have dedicated owners, scopes, expirations, and rotation schedules?

## 11. Integration with IAM, IdP, SCIM, SSO, and ABAC

### 11.1. Role–Group Mapping

In deployment, internal roles map per connector:

| IAM Role | Example IdP/App Group | Implementation Requirement |
|---|---|---|
| `employee` | `iam-employee` | Only ACTIVE accounts receive the group |
| `engineering_reader` | `source-repo-readers` | Revoke upon leaving Engineering |
| `support_agent` | `support-ticket-agents` | Enforce queue scope at app |
| `finance_requester` | `finance-submitters` | Cannot be paired with approver role |
| `finance_approver` | `finance-approvers` | MFA and self-approval block at API |
| `iam_operator` | `iam-operators` | Scoped admin rights + approval workflow |
| `iam_reviewer` | `iam-access-reviewers` | Read-only access to required audit data |

**Group displayName is not Group ID.** The adapter must resolve the right group for the tenant/connector, store provider-issued resource IDs, and apply idempotent membership updates. In SCIM 2.0, Users, Groups, and SSO logins are distinct layers; `SCIM PATCH /Groups` only updates membership and does not guarantee applications have refreshed permissions or invalidated old sessions.

### 11.2. Permission Execution Order During Mover and Leaver

```mermaid
sequenceDiagram
  participant HR as Authoritative HR
  participant IAM as IAM lifecycle / PDP
  participant IdP as IdP and SCIM
  participant App as Application / PEP
  HR->>IAM: Approved, versioned Mover or Leaver
  IAM->>IAM: Compute new permissions, revoke old permissions
  IAM->>App: Deny expired permissions where possible
  IAM->>IdP: Remove Group / disable account
  IdP-->>IAM: ACK or error, remote ID
  IAM->>App: Sync downstream entitlements
  App-->>IAM: Enforcement result
  IAM->>IAM: Reconcile, audit, access review
```

Changes across multiple systems may not complete atomically. Enforce **fail closed** for sensitive permissions, use correlation-keyed retries, dead-letter queues, and reconciliation until actual state matches policy. Never allow a stale Joiner event arriving after a Leaver to reopen an account: verify HR state version and event ordering.

### 11.3. Service Accounts Are Distinct from Employees

Service accounts need application-specific roles/permission limits, not HR job titles. For example, a worker only holds `invoice:read` for one tenant and one API; the owner is a responsible team or individual, with an expiration date, secret rotation, and decommission revocation. Never assign `iam_operator` to a service account just to read IAM metadata; design narrow permissions instead.

## 12. Deliverables and Acceptance Criteria

Submission package includes:

1. **Design document:** permission catalog, role–permission matrix, job-role mapping, SoD matrix, tenant/MFA/ownership rules, and owner per role.
2. **Lab files:** `rbac-policy.json`, `rbac_lab.py`, and policy copies for Mover/Leaver/SoD tests (dummy data).
3. **Command execution evidence:** `validate`, `matrix`, `check`, and `review`; recording ALLOW/DENY decisions with reasons.
4. **Results table from Section 9:** recording modified input, command, expected, actual, and PASS/FAIL; explaining at least two configuration errors and two policy-correct DENY decisions.
5. **An integration diagram:** HR → IAM role assignment → SCIM/IdP → app/PEP → access review; showing where SoD and ABAC are enforced.
6. **A 200–300 word analysis:** why role mapping must revoke old permissions on Mover and why disabling a Leaver account is insufficient to guarantee zero residual access.

| Criterion | Points |
|---|---:|
| Clear permission catalog (resource, action, risk) | 15 |
| Least-privilege RBAC matrix, HR mapping, correct tenant isolation | 20 |
| Static/Dynamic SoD and MFA/owner conditions | 20 |
| Mover/Leaver have no stale roles, correct effective permissions | 20 |
| Negative tests, fail closed, auditing, and access review | 15 |
| IdP/SSO/SCIM integration documentation and presentation | 10 |
| **Total** | **100** |

**Passing criteria:** The baseline policy validates; ACTIVE users hold only HR-mapped roles; zero cross-tenant access; conflicting roles are rejected; invoice self-approval is blocked; `PENDING_START` and `DISABLED` users have no effective permissions; on Mover, old permissions disappear with a corresponding IdP/SaaS revocation plan.

### Advanced Discussion Questions

1. In an enterprise with 50 departments and thousands of permissions, how do you avoid **role explosion**? When should coarse roles be combined with ABAC instead of creating roles for every combination?
2. An employee legitimately holds two duties requiring `finance_requester` and `finance_approver` in different business units. How do you design **scoped** SoD and session rules to still prevent self-approval?
3. If roles inside an SSO token are still unexpired when HR removes a user from a privileged group, how should APIs handle it without waiting for token expiration?
4. If an application supports SSO but not SCIM Groups, how do you enforce and reconcile the role–permission matrix?
5. When `iam_operator` is allowed to initiate role-assignment workflows, who approves sensitive role grants and how do you block self-escalation?
6. Since service accounts lack job titles, how are their owners, expirations, permission scopes, and access reviews established?

This project is complete when you prove that your RBAC design **grants just enough access for the job**, **blocks conflicts and out-of-context access**, and **supports verifiable permission revocation** across Joiner–Mover–Leaver stages.
