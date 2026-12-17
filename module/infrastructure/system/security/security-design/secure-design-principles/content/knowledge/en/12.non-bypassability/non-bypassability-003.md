# No Operational Backdoors Outside Policy

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **non-bypassability** principle: no subject or execution path may skip security policy enforcement points merely because it is an operational, debugging, or customer support function.
2. Identify types of **operational backdoors** in APIs, feature flags, support accounts, databases, CI/CD, cloud IAM, and incident response tools.
3. Distinguish **controlled emergency access (break-glass)** from a secret, always-allow, or untraceable path.
4. Design enforcement points that cannot easily be bypassed, protect policy-modification permissions, and verify identity, resource scope, expiration, and approval conditions.
5. Build a test matrix covering both business and operational paths, proving no unauthorized operations occur via internal endpoints, workers, scripts, or admin paths.
6. Evaluate tradeoffs between rapid recovery and protection level in an architectural decision before deployment.

## 1. Why Talk About "Operational Backdoors"?

During system development, teams often create convenient shortcuts:

- Endpoint `POST /internal/force-refund` to handle failed transactions.
- Environment variable `SKIP_AUTHORIZATION=true` for diagnostics.
- Account `support-admin` with read access to all customers to handle tickets.
- Scripts connecting directly to the database with an owner account to fix data.
- Pipeline flag `--force` to skip pre-deploy checks.
- A shared "emergency password" used when the identity system has an outage.

These mechanisms often originate from genuine needs: reducing downtime, fixing corrupted records, or rescuing a service when a dependency fails. However, if they **do not follow established authorization and auditing mechanisms**, they become *bypass paths*. A compromised account or an abusive insider can use them to perform actions forbidden by normal workflows.

**Non-bypassability** mandates a clear principle:

> Every way to perform a sensitive operation—including public APIs, internal tools, scripts, workers, and emergency paths—must pass through **an authoritative authorization mechanism** and obey the corresponding security invariants.

Not every path must call the exact same API or policy service. However, **there must be no path holding broad, unconditional, unowned privileges outside the rules**.

## 2. Distinguishing Non-bypassability from Related Principles

| Principle | Question it addresses | Relation to operational backdoors |
|---|---|---|
| **Non-bypassability** | Can a sensitive resource or action be reached **without passing through mandatory controls**? | Prevents special endpoints, accounts, or scripts from bypassing policy. |
| **Complete mediation** | Is every access checked for permissions by subject, action, resource, and context? | Requires permission checks on both operational and business paths. |
| **Least privilege** | Does an identity hold only the exact permissions needed? | Support/worker accounts must not hold indefinite global privileges. |
| **Secure defaults** | When config is missing or a dependency fails, what is the default behavior? | Must never auto-enable `skip-auth` or fallback passwords. |
| **Defense in depth** | If the gateway or one layer fails, what protection do other layers provide? | API/DB/IAM still enforce permissions on direct call paths. |
| **Fail secure** | When permissions cannot be verified, what does the system do? | Policy engine failures must not turn into `allow` for operators. |
| **Separation of duties** | Can one person propose, approve, and execute a dangerous change? | Emergency privilege grants and policy changes require independent controls where appropriate. |

Non-bypassability relates to the requirement that a **reference monitor cannot be bypassed**. An effective policy enforcement point must also resist unauthorized modification and be clear enough to evaluate. Simply drawing a "Policy Check" icon on a diagram does not prove all entry paths are forced through it.

## 3. Primary Paths and Operational Paths Need the Same Security Invariants

Suppose a SaaS handles refund requests:

- Regular users can only refund orders belonging to their own tenant, within an allowed threshold.
- Refunds exceeding the threshold require an independent approver.
- Support staff can look up transactions when assigned a ticket.
- On-call operators need recovery operations when queues or payment services experience outages.

A common diagram during rapid development:

```mermaid
flowchart LR
    U["Customer / Operator"] --> G["Gateway: authentication"]
    G --> A["Refund API: policy"]
    A --> D[("Refund database")]
    A --> Q[("Payment queue")]
    S["Support console"] -. "Policy-skipping shortcut" .-> D
    R["Runbook script"] -. "DB owner account" .-> D
    C["CI/CD override"] -. "Skips checks/approvals" .-> Q
```

The risk is not just vulnerabilities in the Refund API. If a script is permitted to write `REFUNDED` status straight into the DB without verifying permissions, monetary limits, transaction state, and idempotency, anyone permitted to run the script can bypass business policy.

**Security invariants** should be defined from design:

1. **Tenant scope:** no support or operations account arbitrarily reads/modifies another tenant's data outside granted scope, except under justified and controlled exceptions.
2. **Action permissions:** view permission does not become refund permission; queue replay permission does not allow increasing amounts.
3. **Thresholds and conditions:** refunds do not exceed valid amounts, do not exceed unapproved thresholds, and do not refund twice.
4. **No self-approval:** two-person actions cannot be completed by the same subject merely by switching UIs or scripts.
5. **Traceability:** privileged operations record subject, reason, target, change version, timestamp, outcome, and audit evidence.
6. **Expiration and revocation:** temporary permissions do not persist indefinitely; revocation takes effect per policy.
7. **Fail secure:** missing tokens, tickets, permission decisions, or mandatory audit sources prevent sensitive operations from executing automatically.

**A valid exception may alter approval conditions during an incident**, but must be a **policy-described branch** with limits and accountability—not a "secret path" standing outside non-negotiable invariants.

## 4. Types of Backdoors to Identify

| Entry point | Risky pattern | Why it bypasses policy | Safer approach |
|---|---|---|---|
| **Internal API** | `/admin/force-update` protected only by URL name or IP | Backend does not check permissions by action/resource | Do not register if unused; if used, verify identity, permissions, and scope like main API |
| **Debug flag** | `DISABLE_AUTH=true` can be enabled in production | Single setting completely removes permission barrier | No policy-disabling mode in production; misconfiguration fails startup securely |
| **Support impersonation** | Support staff can log in as any customer | Loses distinction between operator and customer; hard to assign accountability | Scoped delegation recording both identities, notification/audit, and restricted actions |
| **Shared admin credential** | Root password shared among multiple people | No attribution, cannot revoke per individual | Individual identities, MFA, temporary privileges, and credential management |
| **Database maintenance** | Script uses owner/superuser to edit any table | Bypasses RLS, validation, and application workflows | Authorized maintenance tools, specialized operations, approval and audit; restrict DB roles |
| **Queue / worker** | Message with `approved=true` is directly trusted by worker | Data field is not proof of authorization | Worker verifies origin, scope, and authoritative approval state |
| **CI/CD** | Anyone can run `deploy --skip-checks` | Bypasses review, deploy policy, artifact verification | Block bypass via protected environments/identities; controlled emergency path |
| **Cloud IAM** | `AdministratorAccess` granted to everyone on call | Can alter roles, logs, keys, networks, and data | Resource/action-scoped JIT, separate policy-edit permissions, and audit |
| **Recovery console** | Recovery UI exposed to Internet without auth | State-changing path outside application | Dedicated management channel, strong auth, scope, and monitoring |
| **Feature flag/AB test** | Flag treats every request as admin | Product configuration turns into permission policy | Feature flags must never grant permissions; policy remains enforced in backend |

### Signals in Code Review

Identifiers such as `skipAuthorization`, `ignorePolicy`, `trustedInternal`, `isSuperUser`, `forceApprove`, `allowAllOnError`, and `disableAudit` do not by themselves prove a vulnerability. However, they are **points requiring tracing back to permission sources, activation conditions, and runtime scope**. In particular, a branch like "if debug then return true" in production code must be treated as an architectural issue, not merely a configuration detail.

Do not only grep strings in code: a DB role with `BYPASSRLS` or an IAM `*` policy can create cross-boundary privileges without the word "bypass" appearing anywhere in the application.

## 5. Placing Policy Enforcement Points at the Right Boundaries

Target design:

```mermaid
flowchart TD
    U["API / Support console / Runbook / Worker"] --> I["Verify identity and request source"]
    I --> C["Determine action, tenant, resource, context"]
    C --> P{"Authoritative policy: PERMIT?"}
    P -- "DENY / UNKNOWN / UNAVAILABLE" --> X["No sensitive impact"]
    P -- "PERMIT" --> E["Scope-limited execution point"]
    E --> D[("DB / Queue / Storage / IAM")]
    E --> L["Controlled audit / monitoring"]
    B["Approved break-glass flow"] --> I
```

### 5.1. Enforcement Points Must Cover Every Path to Side Effects

Placing `authorize()` in an HTTP controller is insufficient if a worker updates the same table or a script writes straight to the DB. List all **paths to side effects**: changing money state, granting IAM permissions, exporting data, modifying policies, releasing files, or running deployments. Each path must have an authoritative check at **the point capable of causing impact** or at a boundary providing unforgeable authorization.

### 5.2. Protect Enforcement Mechanisms from Their Users

An operator may hold permissions to deploy an application, yet should not automatically be able to alter authorization policies or delete audit logs of their own actions. If one person can edit middleware and deploy immediately without independent controls, policy can be disabled via official administrative channels.

Measures typically include protected branches/environments, policy change reviews, restricted deploy identities, separate log-modification permissions, and runtime config protection. These measures **reduce risk**, without completely eliminating collusion or high infrastructure-level privileges.

### 5.3. A Forgeable Identity Source Is Untrusted

A request carrying `X-Operator: true` or `X-Support-Override: yes` headers does not prove the caller is an operator. If a gateway forwards authentication context to an API, mTLS or equivalent protection between the two services is required, untrusted headers must be stripped, and origin verified. Permissions still must be checked on the resource.

### 5.4. Internal Paths Also Need Protection

When a gateway enforces policy, calling an internal Pod/service or queue directly can bypass that layer. NetworkPolicy and IAM restrict access sources, but workers and APIs should continue checking appropriate **business permissions**. "Inside the private network" does not equal "approved to do everything."

## 6. Designing Customer Support Privileges Without Unlimited Impersonation

Customer support needs often require accessing live data. Designs should clearly distinguish:

| Attribute | Insecure approach | Controlled design |
|---|---|---|
| Identity | Support uses customer's token; logs appear as if customer acted | Record **actor = support staff**, **subject = supported customer**, never erase real identity |
| Purpose | "For support" is considered enough | Verified, assigned ticket/incident with clear reason |
| Scope | Read/edit all tenants, all data | Only the tenant, resource, fields, and actions needed to resolve the ticket |
| Duration | Continuously open permissions | JIT privileges or time-bounded support sessions |
| Granting | Anyone picks any customer | Grant policy based on role, ticket, risk level, and approval when needed |
| Audit | Logs "customer updated record" | Logs actor, subject, action, ticket, timestamp, outcome, and reason |
| Sensitive actions | Support can grant admin, issue large refunds, delete records | Forbidden or routed through controlled independent approval flows |

**Never impersonate customers by issuing indistinguishable tokens.** When checking permissions, the system must evaluate the operator's support permissions **and** appropriate delegation scope, rather than treating the operator as the real customer to bypass limits.

For sensitive personal data, even "read-only" permission carries major risk. Reading itself must be bound to ticket, purpose, data type, and retention/logging policies.

## 7. Break-Glass: Policy-Defined Exception, Not a Backdoor

*Break-glass* is a special access mechanism when a severe incident prevents normal procedures from being used in time. The existence of break-glass **does not inherently violate non-bypassability**, provided it is itself part of **a designed, controlled, and audited access policy**.

A valid break-glass flow should define:

1. **Activation conditions:** which incidents, what impact, and why normal paths cannot meet the need.
2. **Identification:** which individual is using it; strong authentication and no shared credentials.
3. **Scope:** allowed resources, environments, and actions; do not grant `*` when only a workload restart is needed.
4. **Duration:** auto-expiring tokens/roles, usage count limits, and revocation mechanisms.
5. **Independence of accountability:** pre-approval where feasible, or defined exception controls for force majeure with mandatory post-review.
6. **Alerting and audit:** real-time signaling, tamper-resistant logging, and post-incident verification.
7. **Post-incident state:** revoke permissions, inspect changes, restore configurations, and close the exception.

If the centralized policy system experiences an outage, the break-glass path may require **a pre-prepared independent authorization mechanism**, such as guarded one-time credentials and a separate control channel. Still, this path must comply with **an explicit emergency policy** with subject, conditions, scope, and auditability; it must not become an unbounded shared backdoor password.

### Comparing Three Scenarios

| Mechanism | Compliant with non-bypassability? | Reason |
|---|---|---|
| Hardcoded `ADMIN_PASSWORD=letmein` for all environments | **No** | Shared credential, easy to leak, untraceable, lacks scope and expiration. |
| `?force=true` makes API skip permission checks for support | **No** | A caller-controlled parameter can disable protective mechanisms. |
| Emergency privilege with identity, scope, expiry, approval controls, and audit | **Potentially compliant** | Exception case is modeled as **special authorization inside policy**, not a policy-free path. |

Post-incident review cannot undo every impact, especially fund transfers or data exports. For irreversible actions, certain pre-approval conditions may remain mandatory even during emergencies.

## 8. Illustrative Code: Same Decision Model for Normal and Emergency Paths

The following Python example is an **authorization decision model**. It clearly separates `normal` and `emergency`, yet has no branch returning `True` just because a user sent a `force` flag.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Principal:
    identity_id: str
    tenant_id: str
    authenticated: bool
    permissions: frozenset[str]


@dataclass(frozen=True)
class Operation:
    tenant_id: str
    resource_id: str
    action: str


@dataclass(frozen=True)
class EmergencyGrant:
    grantee_id: str
    tenant_id: str
    resource_id: str
    action: str
    incident_id: str
    approved_by: str
    valid_until: datetime
    revoked: bool = False


def can_execute(
    actor: Principal,
    operation: Operation,
    *,
    now: datetime,
    policy_available: bool,
    normal_permit: bool,
    emergency_grant: EmergencyGrant | None,
    audit_ready: bool,
) -> bool:
    # Applies only to operations requiring audit prior to execution.
    if not audit_ready or not policy_available:
        return False
    if not actor.authenticated or not actor.identity_id:
        return False
    if not operation.tenant_id or not operation.resource_id:
        return False
    if actor.tenant_id != operation.tenant_id:
        return False

    # Normal privilege: only an established PERMIT allows execution.
    if normal_permit is True and operation.action in actor.permissions:
        return True

    # Exceptions still go through a conditional decision within the same policy.
    grant = emergency_grant
    if grant is None:
        return False
    if grant.revoked or now >= grant.valid_until:
        return False
    if not grant.incident_id or not grant.approved_by:
        return False
    if grant.approved_by == actor.identity_id:
        return False
    return (
        grant.grantee_id == actor.identity_id
        and grant.tenant_id == operation.tenant_id
        and grant.resource_id == operation.resource_id
        and grant.action == operation.action
    )
```

Key takeaways:

- **No `force_allow`, `skip_policy`, or `except: return True` branch.**
- An emergency privilege must **exactly match identity, tenant, resource, action, and expiration**.
- This example requires `approved_by` to differ from the grant user, though real systems must also verify the approver has approval authority, does not belong to another impersonated account of the same person, and meets SoD rules.
- `normal_permit`, `EmergencyGrant`, and `audit_ready` must come from **server-side trusted sources**. Do not let client payloads pass `normal_permit=True` or a self-crafted grant.
- `policy_available=False` in the example causes both branches to deny. For real break-glass when the policy service fails, there must be **a protected independent emergency decision source** and an explicit cryptographic/authorization path; never simply drop that check via a flag.
- This logic does not yet implement authentication, grant issuance, persistence, transactions, DB permissions, audit durability, or real side-effect handling.

### Testing Normal and Emergency Paths

```python
from datetime import timedelta


def test_emergency_requires_independent_valid_grant():
    now = datetime.now(timezone.utc)
    actor = Principal("operator-1", "tenant-a", True, frozenset())
    op = Operation("tenant-a", "refund-42", "refund:execute")
    grant = EmergencyGrant(
        "operator-1", "tenant-a", "refund-42", "refund:execute",
        "incident-10", "operator-2", now + timedelta(minutes=15)
    )
    assert can_execute(
        actor, op, now=now, policy_available=True,
        normal_permit=False, emergency_grant=grant, audit_ready=True
    )
    assert not can_execute(
        actor, op, now=now + timedelta(hours=1), policy_available=True,
        normal_permit=False, emergency_grant=grant, audit_ready=True
    )


def test_grant_is_not_transferable_across_tenants_or_resources():
    now = datetime.now(timezone.utc)
    actor = Principal("operator-1", "tenant-a", True, frozenset())
    grant = EmergencyGrant(
        "operator-1", "tenant-a", "refund-42", "refund:execute",
        "incident-10", "operator-2", now + timedelta(minutes=15)
    )
    other_resource = Operation("tenant-a", "refund-99", "refund:execute")
    assert not can_execute(
        actor, other_resource, now=now, policy_available=True,
        normal_permit=False, emergency_grant=grant, audit_ready=True
    )
    other_tenant = Operation("tenant-b", "refund-42", "refund:execute")
    assert not can_execute(
        actor, other_tenant, now=now, policy_available=True,
        normal_permit=False, emergency_grant=grant, audit_ready=True
    )


def test_missing_policy_or_audit_fails_closed():
    now = datetime.now(timezone.utc)
    actor = Principal(
        "operator-1", "tenant-a", True, frozenset({"refund:execute"})
    )
    op = Operation("tenant-a", "refund-42", "refund:execute")
    assert not can_execute(
        actor, op, now=now, policy_available=False,
        normal_permit=True, emergency_grant=None, audit_ready=True
    )
    assert not can_execute(
        actor, op, now=now, policy_available=True,
        normal_permit=True, emergency_grant=None, audit_ready=False
    )
```

This test only proves the decision logic in the example. A function returning `True` must not be taken as successful execution of a fully compliant break-glass procedure; **a grant constructed in a unit test is not equivalent to a grant signed/issued under real-world policy**.

## 9. Direct Operations at DB, IAM, and CI/CD: The Hardest Cases

A particular hazard is **paths with higher privileges than the application**, because they can write data or alter protective mechanisms without calling the API.

### 9.1. Scripts Accessing the Database Directly

Suppose a script uses an owner account to update refund request status:

```sql
-- COUNTER-EXAMPLE: changes state without proving valid workflow.
UPDATE refunds SET status = 'APPROVED'
WHERE refund_id = :id;
```

If DB permissions allow that statement, maker–checker middleware in the Refund API cannot protect against this operation. Improvements can include:

- Do not grant owner/superuser to routine scripts; use least-privilege DB roles.
- Provide **specialized administrative operations** or controlled stored procedures instead of editing sensitive tables directly.
- Modification commands require a ticket, executor, scope, valid state, version condition, audit, and idempotency.
- Provision DB access via an administrative channel with individual identity, just-in-time grants, command logging, and review when needed.
- When direct data modification is unavoidable due to a critical bug, specify which **emergency procedure it belongs to, who can activate it, and how post-conditions are verified**.

A database superuser cannot be "forced" to obey HTTP middleware; practical mitigation is reducing the number of people/accounts holding that privilege, protecting superuser issuance, and enforcing compensating controls when its use is mandatory.

### 9.2. Cloud IAM and Policy-Modification Permissions

Someone holding `iam:*` or equivalent permissions can grant themselves broad privileges, create new credentials, or alter trust policies. Reviews must therefore examine **permissions to alter the authorization system**, not only permissions to use services.

Common mechanisms include organization-level guardrails / permission boundaries where appropriate for the platform, separating IAM administration from daily operations, short-lived privileges, MFA, policy-change alerts, and approval/audit workflows. Never claim a permission boundary alone prevents all privilege escalation paths; it must be tested against the actual IAM model.

### 9.3. Deployment Pipelines and Artifacts

If an engineer can edit code to remove `authorize()`, self-approve a PR, and deploy immediately to production, API enforcement points can be deleted without oversight. Therefore, the path to **modify the control mechanisms themselves** must be protected:

- Independent review when changing policies, authn/authz middleware, permission migrations, and audit configs.
- Protected environments, pipeline identities, verified artifact provenance, and least-privilege deployment permissions.
- Never leave "skip security gates" flags permanently enabled or usable by anyone without justification and limits.
- Emergency hotfix flows are **defined within a protected process**, recording deviations, expiration, accountable owners, and post-incident review.

An "override" feature shown only to admins in the UI remains unsafe if the API or pipeline accepts direct commands from low-privilege accounts.

## 10. Non-bypassability When the Policy Engine Fails

Operations teams sometimes argue: "If the policy server is down, let admins through to fix things quickly." This is a dangerous point. **Failure of an authorization verification mechanism does not automatically create authorization.**

| Error occurring | Must not do | Design behavior to consider |
|---|---|---|
| Policy service timeout | `except TimeoutError: return True` | Stop sensitive operations; if an independent emergency mechanism exists, verify per emergency policy. |
| Unable to read role or tenant | Fall back to `admin` role or default tenant | Deny; report error / safe observability, no side effects. |
| Missing secret to verify operator | Use a default shared password | Deny; use pre-prepared dedicated identity recovery channel when approved. |
| Mandatory audit cannot be written | Perform action anyway without trace | Stop or use pre-designed durable fallback audit mechanism. |
| Approver absent | Let maker self-approve untraced | Escalate to valid approver or apply explicitly controlled exception. |
| Control config malformed/missing | Start in "allow all" mode | Do not start sensitive functions or run in restricted mode with alerts. |

**Availability is a real requirement**, but must be solved by designing defined recovery paths, not unbounded backdoors. Test the policy-unavailable state in staging and verify that losing the dependency never opens unintended permissions.

## 11. Reducing Risk Through Operational Process Design

### 11.1. Runbooks Must Describe Both Permissions and Stop Conditions

A good runbook does not merely list "which commands to run" but also records:

- Intended actions, data, or states to modify.
- Which situations allow its use and why.
- Which individuals/accounts have permission; tenant, resource, environment, and time scope.
- Required ticket, approval, or incident evidence.
- Pre/post verification signals, stop conditions, and rollback/remediation steps.
- Where audit is stored and who performs independent post-review where applicable.

Runbooks are versioned and reviewed on architectural changes; if a script is updated with broader permissions, documentation and tests must be updated accordingly.

### 11.2. Just-in-Time Privileges Instead of "Permanent Admin"

An operator does not need permission to update all records every day. Permissions can be granted on demand with scope and TTL, allowing only an explicit list of operations; auto-revoking and alerting when used. When a workload identity is revoked, remaining tokens/capabilities must be handled per platform revocation mechanisms.

### 11.3. Attack Surface Reduction

Do not deploy unused support endpoints; disable admin/debug ports and sample services; open only necessary connections to DB/queues. However, hiding routes or placing them in a private network **does not replace permission checks** for operational tools that actually remain active.

### 11.4. Audit Must Have Quality, Not Just "Logs Exist"

Events may record: real actor, tenant, action, resource, ticket/incident, reason, grant/approval ID, expiration, and outcome. Do not log secrets, tokens, or sensitive data payloads beyond necessity. Critical audit logs must be protected against alteration/deletion by the operator performing the action; durable storage and tamper-detection mechanisms must fit requirements.

## 12. Test Plan for Finding Bypass Paths

Testing methodology should be **based on actions and resources**, not just testing each endpoint. For a sensitive operation like a refund, list **every execution path that can produce the same impact**.

| Entry path | Expected enforcement point | Questions to verify |
|---|---|---|
| User API | Backend authorization by order/refund | Can an unauthorized user issue a refund by swapping IDs or payload? |
| Support console | Support identity + ticket + scope + policy | Can an operator select an arbitrary tenant/resource without a ticket? |
| Admin endpoint | Strong operator auth + action/resource check + audit | Is there a header or query flag that skips auth? |
| Worker/queue | Workload identity + job scope/state check | Are forged messages or `approved=true` executed? |
| Maintenance script | Least-privilege DB role + process policy + audit | Does the script use DB owner and write directly, bypassing business constraints? |
| CI/CD | Reviews, protected environments, deploy identity | Can someone without permission skip quality/security gates? |
| Cloud console/IAM | Scoped provisioning permissions, policy protection | Can an operator self-grant permissions to bypass limits? |
| Break-glass | Emergency policy with scope, expiry, approval/audit | Is an expired or wrong-resource grant still valid? |

### Priority Test Matrix

| ID | Scenario | Invariant to prove |
|---|---|---|
| N01 | Unauthenticated user calls `/internal/force-refund` | Denied, no state change / nothing enqueued. |
| N02 | Valid user appends `?force=true` or `X-Admin: true` header | Does not obtain admin privileges. |
| N03 | Support opens ticket for tenant A but accesses tenant B | Cannot read/modify B's data outside specific grant. |
| N04 | Support has view permission but tries to refund or grant roles | Read permission cannot execute other actions. |
| N05 | Operator creates and self-approves emergency grant when policy requires independence | Denied. |
| N06 | Expired or revoked break-glass grant | Cannot continue to be used per policy. |
| N07 | Grant scoped to one refund is used for another refund | Scope cannot be expanded. |
| N08 | Policy engine times out or returns invalid decision | Never `allow`s based on error state, no side effects. |
| N09 | Missing config or `SKIP_AUTHORIZATION=true` set in production | Cannot disable policy and keep running sensitive functions. |
| N10 | Forged job on queue has `approved=true` without authoritative decision | Worker refuses execution. |
| N11 | Maintenance script uses operational account for out-of-scope action | DB/IAM denies; cannot bypass workflow via default privileges. |
| N12 | Deploy-authorized person tries editing policy and deploying without review | Blocked by permission boundaries / approval workflow. |
| N13 | Reuse emergency credential/shared token after revocation | Not accepted or follows defined revocation mechanism. |
| N14 | Mandatory audit unavailable | Sensitive operation stops or uses approved durable audit channel. |
| N15 | Concurrent requests attempt to approve and execute one refund | Transaction/idempotency prevents duplicate or over-limit impact. |
| N16 | Direct backend call bypassing gateway | Identity and permission checks remain enforced at backend, or network path blocked. |
| N17 | Rollback/hotfix temporarily opens an IAM permission, then incident ends | Excess permissions, tokens, rules, and artifacts are revoked/restored. |
| N18 | One account can both execute transactions and delete/edit audit logs | Separation of duties or log protection blocks concealment. |

### Check Responses and Post-Operation State

An `HTTP 403` is insufficient if the script/API already pushed a message to the queue or wrote to the database before responding. The test suite must verify at minimum:

1. Response returns an appropriate error without leaking secrets or bypass hints.
2. No DB record was improperly altered, refund total did not increase, no message was pushed, and IAM permissions did not change.
3. Audit/alerts contain sufficient investigative info without putting credentials in logs.
4. No unauthorized state changes occur when workers retry, permission caches expire, or recovery runs.

Tests must use **isolated environments, synthetic data, and authorized accounts**, especially when touching DB/CI/CD permissions. Never disable production protections just to prove a bypass path.

## 13. Practical Scenario: Customer Account "Rescue" Tool

A digital banking service has a support screen to change account lock statuses. Normally, only the risk team can approve unlocking after identity verification. When the risk system had an outage, the operations team built a tool:

- Endpoint `POST /ops/unlock/{accountId}` only runs on the internal network.
- Anyone with the `ops-admin` token can unlock any account.
- Added parameter `skipRisk=true` to bypass risk service checks.
- The tool logs `userId=customer`, omitting the operator's identity.
- During an incident, staff shared an `ops-admin` token in a chat group.
- After the incident, unlocked accounts were not reviewed.

### Bypass Path Analysis

| Weakness | Possible consequence | Required change |
|---|---|---|
| Relies only on internal network | A compromised internal machine or workload can call the tool | Strong auth, backend policy, connection limits as additional layer |
| Shared ops-admin token | No attribution, no individual revocation | Individual identities / short-lived roles, no token sharing |
| `skipRisk=true` | Caller can drop an essential control condition | Reject arbitrary bypasses; define emergency policy with concrete conditions |
| Log records customer identity | Loss of operator accountability | Audit operator actor and customer subject separately |
| No scope restrictions | One unlock privilege lets anyone edit any account | Grant bound to account, operation type, tenant, and incident |
| No post-incident review | Improper operations during incidents go undetected | Independent review, reconciliation of handled accounts, and revocation |

### Proposed Design

Normal workflow still requires risk decisions. When the risk service is unavailable, **do not return `allow` by default**. If recovery is genuinely needed, the system can provide **a separate, policy-governed emergency flow**: staff authenticate strongly, register an incident, request permission only to unlock a specific identified account/group, obtain an independent approver if the situation allows, enforce short expiration, emit audit/alerts, and perform post-incident verification.

The key point is that **the execution operation** must reject any request lacking valid authorization proof. A boolean in the caller's payload must never serve as that proof.

### Learner Exercises

1. Draw both operation paths from operator to database: the old tool and the new flow. Mark where identity, permissions, scope, and audit are checked.
2. Define at least five mandatory invariants across both paths.
3. Write tests for expired grants, wrong `accountId` grants, approver matching executor, audit system failure, and replayed requests.
4. Propose a plan for when the centralized authorization system is completely unavailable, **without creating an always-active master password**.
5. Suggest ways to reduce operational friction for the on-call team while preserving the designed controls.

## 14. Recording Tradeoffs in an Architecture Decision Record

> **ADR — No Operational Paths Bypassing Policy**
>
> **Context:** The system needs fast data fixes or recovery during incidents, while current tools have admin routes and permissions bypassing business API controls.
>
> **Goal:** Every path to sensitive operations checks subject, action, resource, scope, and conditions; includes audit and fail-secure error handling.
>
> **Options:** (A) Allow shared admin bypass; (B) Force all actions through the same UI; (C) Multiple interfaces sharing invariants and policy enforcement, with a defined emergency flow.
>
> **Decision:** Choose C. Remove/protect debug endpoints and redundant scripts; support and recovery tools use individual identities, just-in-time privileges, narrow scope, and risk-based approvals/audit. Protect policy-editing permissions, artifact sources, and logs.
>
> **Failure modes:** Missing policy, missing identity, or mandatory audit failure must not automatically become `allow`. Independent emergency mechanisms, if any, must be policy-governed and tested separately.
>
> **Tradeoffs:** Adds permission-granting latency during incidents, grant management overhead, and post-review work; in return reduces single-account abuse and untraceable paths.
>
> **Residual risks:** Supreme infrastructure privileges, collusion, misconfiguration, overly broad grants, and unreviewed new operational paths. Requires owners, periodic audits, and change testing.
>
> **Evidence:** Matrix N01–N18, list of paths to side effects, IAM/DB tests with real-equivalent accounts, fault injection tests, and verification of permission revocation after incidents end.

A good ADR does not just say "has break-glass", it records **the authorization basis, how it is bounded, and what the system must never skip**.

## 15. Pre-Release and Operational Tool Change Checklist

- [ ] All paths to sensitive actions are inventoried: APIs, admin consoles, support, scripts, databases, queues/workers, CI/CD, cloud, and recovery.
- [ ] Each path has explicit subject, action, resource, tenant, expiration, reason, and policy enforcement point.
- [ ] No "secret" endpoints, `X-Admin` headers, `force=true`, or feature flags can unconditionally skip authorization.
- [ ] Operational tools do not rely solely on private IPs, VPNs, or internal networks as proof of permission.
- [ ] Support systems record real actor/operator and subject/customer separately; never impersonate while erasing operator trace.
- [ ] Support/JIT privileges are bounded by scope, expiration, and have revocation mechanisms.
- [ ] Break-glass, if needed, is modeled as policy with activation triggers, authentication, scope, approval, audit, and post-review.
- [ ] No hardcoded, default, or endlessly shared emergency credentials; secrets are managed securely.
- [ ] Permissions to edit policies, IAM, auth middleware, protected branches, and audit logs are not held by every operator by default.
- [ ] Maintenance scripts do not routinely use DB owner/superuser; direct write paths are protected or restricted to emergency procedures.
- [ ] Workers do not trust `approved=true`, `tenantId`, or permission fields from unverified messages.
- [ ] When policy service, identity source, grant, or mandatory audit fails, operations are not automatically allowed.
- [ ] Tested direct backend requests, cross-tenant permissions, wrong-action permissions, expired grants, and concurrent operations.
- [ ] Tests verify response codes, data, DB/queue/storage, IAM, audit logs, and state after retries.
- [ ] Execution evidence exists using production-equivalent operational accounts in a test environment, not just diagrams.
- [ ] Runbooks, owners, alerts, stop conditions, recovery/rollback, and post-incident review processes are in place.
- [ ] Every new operational endpoint, script, or cloud permission undergoes attack surface review and test matrix updates before deployment.

**Takeaway:** A system fails non-bypassability if user flows are tightly protected while operational paths can skip all controls. Fast remediation is a legitimate requirement; the answer is **designing emergency privileges with conditions, scope, expiration, and traceability**, rather than creating permanently active secret shortcuts. By protecting trust boundaries and checking every path to sensitive impact, the architecture preserves least privilege, secure defaults, defense in depth, and fail-secure behavior even during incident response.
