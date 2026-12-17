# Protecting Admin Paths and Maintenance Paths

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **admin paths** from **maintenance paths**, identifying the operations and resources they can affect.
2. Explain why an operational path marked "internal only" must still comply with **non-bypassability**: it must never bypass mandatory security constraints.
3. Draw trust boundaries from operators, management machines, APIs, pipelines, scripts, and workers down to databases, IAM, and audit systems.
4. Design strong authentication, action/resource-exact authorization, temporary privilege grants, separation of duties, and access channel controls.
5. Protect maintenance tasks under failures, concurrency, retries, rollbacks, state changes, or when the policy service is unavailable.
6. Build a test matrix and evidence proving admin/maintenance paths do not expand the attack surface beyond necessity.

## 1. Why Do Admin Paths and Maintenance Paths Need Dedicated Design?

In customer-facing systems, business APIs are usually thoroughly tested: users must log in, see only their own data, and cannot escalate privileges. However, the same system also has operational capabilities:

- Locking/unlocking accounts, changing roles, or resetting user sessions.
- Inspecting logs, configurations, metrics, queue health, and diagnostic data.
- Running migrations, fixing corrupted data, restoring from backups, or replaying failed jobs.
- Rotating keys, updating IAM configurations, editing access policies, deploying patches, and rolling back releases.
- Stopping or toggling features, clearing caches, adjusting quotas, and modifying task schedules.

These operations typically hold **greater privileges than end users**, broad blast radius, and hard-to-reverse impacts. If an endpoint like `POST /ops/requeue-all` skips tenant checks or a script uses a database superuser to modify state, authorization policies at the business API can become meaningless.

An **admin path** is a path for administrative users or services to perform management actions: portals, CLIs, management APIs, cloud consoles, or control planes. A **maintenance path** is a path for upkeep/remediation activities: scripts, migrations, rescue jobs, runbooks, backup/restore, reprocessing tools, deployment pipelines, and scheduled tasks.

The two groups can overlap: an admin portal may invoke a maintenance job, or a CLI may trigger an operational API. Do not classify merely by `/admin` or `/internal` names. Examine **who triggers it, how far its impact reaches, and the control mechanism at the execution point**.

**Core principle:** calling an operation "operational", "emergency", or "internal" does not turn it into a default exception to security policy.

## 2. Applying Non-bypassability to Operational Paths

**Non-bypassability** requires every path to sensitive resources and impacts to pass through authoritative security controls. It is closely tied to **complete mediation**: checking permissions on every protected action/resource at the time needed.

Suppose users can only read tenant A's reports. If the business API checks permissions properly, yet the admin console can download any file simply by knowing the object key, **the admin path has bypassed policy**. Similarly, a pipeline may run migrations under a high-privilege account and thus not be subject to the API's tenant filters; dedicated controls are required for that privilege type.

All flows do not have to call the exact same policy server. What is mandatory is:

1. **All entry points are identified**, with no "hidden" routes/scripts/listeners outside inventory.
2. **All sensitive impacts have an authoritative authorization decision** by subject, action, resource, context, and duration.
3. **Controls cannot easily be modified or bypassed** by the very subject using them.
4. **Authorization check failures never default to allow** (*fail secure*).
5. **High-privilege steps are bounded and traceable**, even during system recovery.

### Comparing Regular Paths and Administrative Paths

| Aspect | Business API | Admin path | Maintenance path |
|---|---|---|---|
| Subject | Users or client apps | Operators, administrators, support | Operators, automation, jobs, pipelines |
| Typical actions | View/edit resources per business permissions | Manage roles, tenants, quotas, configs | Migrations, replays, recovery, data fixes |
| Entry points | Public API, web app, mobile | Admin portal, management API/CLI | Scripts, scheduled jobs, workflows, control plane |
| Permission source | Session/token and resource policy | Operator identity, role, scope, approval requirements | Workload/operator identity and task-scoped grants |
| Prominent risks | IDOR, cross-tenant data, unauthorized writes | Privilege escalation, bulk data access, disabling controls | Broad blast radius, direct DB writes, duplicate jobs, faulty rollbacks |
| Evidence | Permission tests, responses, and side effects | Audits of actor, grant, scope, and actual action | Runbooks, task logs, transactions, post-conditions, and permission revocation |

Separating user-facing paths from admin paths can **reduce attack surface**, yet a route on a separate host is still not secure merely because it is "not public."

## 3. Draw Trust Boundaries Before Choosing Technology

Consider an order-management SaaS featuring failed-job requeuing and post-incident payment status adjustments:

```mermaid
flowchart LR
    U["Internet user"] --> GW["Public gateway"]
    GW --> API["Order API: business permissions"]
    OP["Authorized operator"] --> ID["SSO / MFA / JIT"]
    ID --> MG["Management gateway"]
    MG --> MA["Maintenance API: action/resource policy"]
    MA --> Q[("Queue: scope-limited jobs")]
    MA --> DB[("Database: least DB privileges")]
    Q --> W["Worker: verifies job and idempotency"]
    W --> DB
    CI["Controlled pipeline"] --> DEP["Deploy / migration runner"]
    DEP --> DB
    MA --> AUD["Durable audit"]
    DEP --> AUD
```

The diagram highlights critical **trust boundaries**:

1. **Operator device → identity system:** accounts must authenticate strongly; devices or VPNs do not replace identity.
2. **Identity → management gateway:** protect tokens/sessions, prevent header spoofing, and enforce session lifetimes.
3. **Gateway → maintenance API:** API must verify trusted context, action, and scope; do not treat client-sent `X-Admin: true` as permission.
4. **Maintenance API → queue/DB:** reaching the API does not permit running arbitrary SQL or pushing arbitrary jobs; specific tasks must be constrained.
5. **Pipeline → migration runner → DB:** deployment privileges and data-modification privileges need distinct sources, scopes, and controls; do not rely on API HTTP policies.
6. **All impactful paths → audit:** evidence must bind real operator, reason, resource, permissions used, and outcome.

Most important point: **admin paths must not be treated as check-free zones merely because they sit behind a VPN/gateway layer**. A compromised internal machine or leaked operator credential can send requests directly to these paths.

## 4. Inventorying Admin Paths and Maintenance Paths

Before hardening, build a catalog based on **ability to cause impact**, not just searching for URLs containing `admin`.

| ID | Path type | Impact | Typical risk level | What must be proven |
|---|---|---|---|---|
| P01 | `GET /admin/users` | Bulk user data read | High for personal data | Tenant/field scope, audit, and view permissions |
| P02 | `POST /admin/roles/grant` | Grants new permissions | Very high | SoD, grantable permission limits, and anti-self-escalation |
| P03 | `POST /ops/jobs/{id}/retry` | Replays jobs | Medium–high | Job scope, state, retry count, idempotency |
| P04 | DB data-fix scripts | Alters business state | High | Operator, table/row scope, validity conditions, transactions |
| P05 | Migration runner | Alters schema or data | High | Artifact review, pipeline identity, backup/rollback plan |
| P06 | Backup/restore console | Bulk data read/write | Very high | Backup protection, keys, restore target, and access permissions |
| P07 | Admin metrics/debug | Views config/state | Depends on exposed info | No secret leaks, restricted access, or disabled if redundant |
| P08 | IAM/secret console | Grants permissions, reads/rotates secrets | Very high | Identity, JIT, policy protection, and audit trail |
| P09 | CI/CD hotfix | Pushes code/config to production | High | Protected environments, trusted artifact source, approvals |
| P10 | Scheduler/cron | Runs periodic tasks | Depends on scope | Workload identity, allowed action list, fail-secure config |

Each entry needs an **owner**, existing environments, access sources, activation conditions, allowed identities, and exception expiration. Paths no longer needed must be **removed or disabled at the source**, not merely hidden in the UI.

### Three Quick Review Questions

- If someone knows the full URL or script path, what stops them from using it?
- If a support account is compromised, what can it do **outside its assigned ticket and tenant**?
- If middleware or the policy engine fails, does the maintenance path **stop safely** or switch to full-privilege mode?

## 5. Layer 1: Restricting Reachability

Before considering business permissions, shrink the exposure surface of management systems.

### 5.1. Do Not Open Unnecessary Entry Points

- Do not deploy debug routes, web shells, database browsers, profilers, or demo interfaces in production when unnecessary.
- If an admin API is required, consider **a separate host/service or network segment** with independent routing, identity controls, and logging.
- Do not expose DB, cache, broker, admin HTTP, debugger, or backup console ports to the Internet without a reviewed business need.
- Check IPv4, IPv6, load balancers, DNS, container port mappings, ingress, and direct backend paths.

A `404` at the public gateway does not prove the backend has no admin routes left. Internal paths or other services can call them directly. Compare **runtime routers**, actual listeners, and remaining reachable network sources.

### 5.2. Network Restrictions Are Only One Layer

VPNs, private endpoints, firewalls, security groups, and Kubernetes NetworkPolicy reduce the number of subjects able to connect. However, they cannot replace:

- Operator and workload identity authentication.
- Specific operation permissions per resource/tenant.
- Protection against request tampering, replay, and concurrent state changes.
- Protecting permissions to modify IAM, policies, audit logs, or deployment paths.

For example, if the `maintenance-api` Pod holds broad DB permissions, an internal workload calling the API directly without the gateway remains a risk if the API skips permission checks.

### 5.3. Example NetworkPolicy Restricting Access to Maintenance API

Suppose the maintenance API runs in namespace `operations`; only the management gateway Pod in namespace `management` is permitted to connect to port `9000`.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: maintenance-api
  namespace: operations
spec:
  type: ClusterIP
  selector:
    app: maintenance-api
  ports:
    - name: https-internal
      port: 9000
      targetPort: 9000
      protocol: TCP
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: maintenance-api-ingress
  namespace: operations
spec:
  podSelector:
    matchLabels:
      app: maintenance-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: management
          podSelector:
            matchLabels:
              app: management-gateway
      ports:
        - protocol: TCP
          port: 9000
```

**Example limitations:** actual labels, CNI support for NetworkPolicy, and gateway routing must be verified. Additive NetworkPolicies combine via **union of rules**, so another policy can open extra access sources. `ClusterIP` does not itself block internal Pods, and NetworkPolicy does not protect paths via the host/control plane. This is also not a TLS/mTLS example: naming a port `https-internal` does not enable TLS; protocol and service identity configurations must be implemented separately.

## 6. Layer 2: Operator Identity, Sessions, and Permissions

### 6.1. Individual, Accountable Identities

Every operator should use an individual identity via SSO or a managed identity provider; privileged operations require appropriate authentication such as MFA, plus step-up authentication when risk is high. Avoid shared `admin` accounts or fixed fallback passwords.

Especially when support staff operate "on behalf of a customer," audits must distinguish:

- **Actor:** the staff member or workload actually executing.
- **Subject:** the supported user/customer.
- **Resource:** the affected object.
- **Reason:** ticket, incident, or change request.

Do not issue a customer's token for an operator to use such that the system only logs "customer acted on their own." That hides the real executor and may grant privileges exceeding support needs.

### 6.2. Authorization by Action, Tenant, and Resource

An `admin` role should not mean "allowed to do everything" by default. Separate permissions:

| Permission | Scope example | Does not automatically include |
|---|---|---|
| `ops:jobs:view` | View job metadata for assigned tenant/organization | Retrying, altering payloads, reading content data |
| `ops:jobs:retry` | Retry one failed job with a valid ticket | Retrying all jobs or editing payment status |
| `support:customer:read` | View data fields needed to resolve ticket | Bulk export, changing roles, deleting records |
| `ops:config:update` | Change listed configuration keys | Disabling auth/audit or editing IAM |
| `ops:backup:restore` | Restore one system in an approved target environment | Reading org-wide backups or distributing data |
| `ops:iam:grant` | Grant exact delegated permission types | Self-granting higher permissions than allowed to manage |

Use **resource-level permissions** when needed: permission to retry `job-42` of tenant A does not mean permission for `job-43` of tenant B.

### 6.3. Just-in-Time and Separation of Duties

For rare or high-risk operations:

1. Operator states reason, ticket, action, scope, and needed duration.
2. System verifies **request eligibility** and approval conditions.
3. Independent approver reviews the request if risk level requires SoD.
4. Grant is issued with minimal scope, short expiration, and revocation mechanism.
5. Execution task verifies the grant **at the point of impact**, not only on the request UI.
6. Revoke/expire, re-verify state, and audit after completion.

One person may be both a developer and an operator, yet must not be allowed to **edit policy, self-approve, and push the change to production** without proper controls. Permission to modify the security mechanism itself is a **special privilege** requiring separate review.

## 7. Layer 3: Policy Enforcement at the Impact Point

Many systems check permissions at the gateway and then let the maintenance API call the database directly. This is where non-bypassability must be made concrete.

```mermaid
flowchart TD
    A["Operator / job / pipeline"] --> B{"Valid identity and request origin?"}
    B -- "No" --> X["Deny, no side effects"]
    B -- "Yes" --> C["Determine action, tenant, resource, ticket, version"]
    C --> D{"Current grant/policy PERMIT?"}
    D -- "DENY / UNKNOWN / UNAVAILABLE" --> X
    D -- "PERMIT" --> E{"Check business conditions and mandatory audit"}
    E -- "Fail" --> X
    E -- "Pass" --> F["Bounded, atomic/idempotent execution"]
    F --> G["Audit outcome and verify post-conditions"]
```

### 7.1. Do Not Accept Permissions via Caller-Sent Booleans

Fields like `isAdmin=true`, `approved=true`, `force=true`, or `tenant_id` must not be treated as proof of permission just because they appear in a request. The server must verify **identity, permissions, and state** from authoritative sources; approval state fields must bind to the exact request content/version.

### 7.2. Backend Must Re-Check If Gateway Can Be Bypassed

If there is a direct call path from operator tools or workers to the maintenance API, the API must still enforce action policy. Successful authentication at the gateway can be part of the evidence, but does not replace business permissions. When service-to-service calls trust identity headers, channel and header origin must be protected, e.g., via mTLS or backend-verified tokens.

### 7.3. State and Version Are Part of the Decision

Suppose a job transitioned from `FAILED` to `SUCCEEDED` after an operator opened the screen. The displayed "Retry" button is no longer valid. Before pushing the job, the system must re-check state and prevent race conditions; the operation needs atomic conditions or appropriate locking/version checks.

### 7.4. Deny Is Not a Generic Error Result

Distinguish:

| Control result | Meaning | Action for sensitive tasks |
|---|---|---|
| `PERMIT` | Policy confirms valid permission, exact scope | Proceed after checking business conditions. |
| `DENY` | Policy confirms no permission | Do not execute; return appropriate error. |
| `UNKNOWN` | Missing context, anomalous data source, or malformed decision | Do not execute; emit diagnostic signal. |
| `UNAVAILABLE` | Policy service / identity service errored or timed out | Do not auto-allow; use policy-governed recovery workflow if needed. |

"Operator is logged in" or "ticket looks valid" is insufficient to convert `UNKNOWN` into `PERMIT`.

## 8. Python Example: Checking Grants for a Retry Operation

The code below is a **service-layer control model**, not a complete template for production deployment. It illustrates that an operator cannot expand action scope by swapping `job_id` or `tenant_id` in the request.

```python
from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True)
class Operator:
    operator_id: str
    authenticated: bool
    mfa_recent: bool
    permissions: frozenset[str]


@dataclass(frozen=True)
class RetryCommand:
    tenant_id: str
    job_id: str
    ticket_id: str
    expected_version: int


@dataclass(frozen=True)
class ScopedGrant:
    grantee_id: str
    tenant_id: str
    resource_id: str
    action: str
    ticket_id: str
    approved_by: str
    expires_at: datetime
    revoked: bool = False


def may_retry_job(
    operator: Operator,
    command: RetryCommand,
    grant: ScopedGrant | None,
    *,
    now: datetime,
    policy_available: bool,
    audit_available: bool,
) -> bool:
    # Audit is assumed to be a mandatory precondition for this task.
    if not policy_available or not audit_available:
        return False
    if not operator.authenticated or not operator.mfa_recent:
        return False
    if not operator.operator_id or "ops:jobs:retry" not in operator.permissions:
        return False
    if not command.tenant_id or not command.job_id or not command.ticket_id:
        return False
    if command.expected_version < 0 or grant is None or grant.revoked:
        return False
    if now >= grant.expires_at or not grant.approved_by:
        return False
    if grant.approved_by == operator.operator_id:
        return False

    return (
        grant.grantee_id == operator.operator_id
        and grant.tenant_id == command.tenant_id
        and grant.resource_id == command.job_id
        and grant.action == "ops:jobs:retry"
        and grant.ticket_id == command.ticket_id
    )
```

Invariants expressed in code:

- The operator must have verified identity, recent MFA, and `ops:jobs:retry` permission.
- The grant must **match user, tenant, job, action, ticket, expiration**, and not be revoked.
- The grant user must not be the same person as the approver in this model.
- If mandatory policy/audit is down, permissions never open automatically.
- Expected version accompanies the command so the executor re-checks state, **not as independent proof that the job is still retryable**.

In real products, `Operator` must come from a verified session, `ScopedGrant` loaded from an authoritative store rather than accepting client-submitted grant objects. The system must also verify **the approver has approval authority**, account relationships belonging to the same person, ticket integrity, job state, audit durability, and quotas.

### Illustrative Test Suite

```python
from datetime import timedelta


def fixture():
    now = datetime.now(timezone.utc)
    operator = Operator("ops-1", True, True, frozenset({"ops:jobs:retry"}))
    command = RetryCommand("tenant-a", "job-42", "INC-200", 5)
    grant = ScopedGrant(
        "ops-1", "tenant-a", "job-42", "ops:jobs:retry",
        "INC-200", "ops-2", now + timedelta(minutes=10)
    )
    return now, operator, command, grant


def test_valid_scoped_retry():
    now, actor, command, grant = fixture()
    assert may_retry_job(
        actor, command, grant,
        now=now, policy_available=True, audit_available=True
    )


def test_cannot_change_job_or_tenant():
    now, actor, _, grant = fixture()
    wrong_job = RetryCommand("tenant-a", "job-99", "INC-200", 5)
    wrong_tenant = RetryCommand("tenant-b", "job-42", "INC-200", 5)
    for command in (wrong_job, wrong_tenant):
        assert not may_retry_job(
            actor, command, grant,
            now=now, policy_available=True, audit_available=True
        )


def test_expired_grant_is_rejected():
    now, actor, command, grant = fixture()
    assert not may_retry_job(
        actor, command, grant,
        now=now + timedelta(hours=1),
        policy_available=True, audit_available=True
    )


def test_no_policy_or_audit_never_auto_allows():
    now, actor, command, grant = fixture()
    assert not may_retry_job(
        actor, command, grant,
        now=now, policy_available=False, audit_available=True
    )
    assert not may_retry_job(
        actor, command, grant,
        now=now, policy_available=True, audit_available=False
    )


def test_missing_mfa_cannot_use_grant():
    now, _, command, grant = fixture()
    actor = Operator("ops-1", True, False, frozenset({"ops:jobs:retry"}))
    assert not may_retry_job(
        actor, command, grant,
        now=now, policy_available=True, audit_available=True
    )
```

These are **predicate unit tests** and do not prove migrations, queues, and databases enforce policy correctly. Integration tests with real-equivalent identities/permissions are required to prove no bypass paths exist.

## 9. When Operations Affect Data: Transactions, Idempotency, and Impact Limits

A maintenance job may receive a valid request yet produce the wrong impact if it fails to check **current state**. For example, an operator is permitted to retry a `FAILED` job, but the job already completed by execution time.

One way to reduce TOCTOU is checking conditions directly inside the state update, using parameters from authoritative sources:

```sql
-- Illustrates state update AFTER authorization succeeds.
UPDATE jobs
SET status = 'QUEUED',
    version = version + 1
WHERE job_id = :trusted_job_id
  AND tenant_id = :trusted_tenant_id
  AND status = 'FAILED'
  AND version = :expected_version
RETURNING job_id, version;
```

Only when the exact row is updated is the task eligible to continue. If zero rows match, assume conditions changed or the target is invalid and do not enqueue work. If a message must subsequently be sent to a queue, design a **transactional outbox** or equivalent reliable mechanism to avoid the DB changing state while the queue misses it, or the queue receiving it before DB commit.

### Rules to Record in Runbooks

- **Idempotency key** bound to job/tenant/action so retries do not cause dangerous duplicate impacts.
- **Batch scope limits:** operate on one tenant, an approved set of IDs, a maximum record count, and an execution budget.
- **Dry-run/preview** where appropriate: display targets slated for modification, before/after changes, and check permissions—though dry-run never replaces re-checking at execution time.
- **Stop conditions:** affected objects exceed scope, policy source errors, unexpected states, or mandatory audit unavailable.
- **Recovery:** backups/snapshots, reviewed undo commands, and post-condition verification; never promise rollback if impacts were sent to external systems and cannot be recalled.

**Running a script as a DBA account does not make an operation valid.** Technical database privileges and business action permissions must be managed at their respective boundaries.

## 10. Maintenance Paths via Database: Do Not Turn Owner Privileges into Workflow

Direct database updates are sometimes needed when the application breaks. However, a script like:

```sql
-- Counter-example: bypasses all business and tenant constraints.
UPDATE refunds SET status = 'APPROVED'
WHERE refund_id = :refund_id;
```

does not prove the requester is permitted to approve, that the state allows it, or that the transaction passed SoD. If the DB role holds owner privileges or `BYPASSRLS`, tenant policies may have no effect on that account.

A safer process:

1. **Prefer dedicated admin APIs** or defined, reviewed stored procedures/operations with strictly bounded actions.
2. If a script is mandatory, establish an approved list of IDs and conditions; verify scope and state before execution.
3. Use **restricted DB roles** per task type, avoiding superuser/owner except for tasks genuinely needing them.
4. Execute through an administrative channel with individual identity, time-bounded grants, command auditing, and post-conditions.
5. Embed tenant, state, version, and atomicity conditions into mutation queries.
6. If supreme privileges must be used, treat it as a **policy-governed, approved exception with recorded risk**, not a routine backdoor.

Moving SQL into stored procedures is not automatically safe either: inspect `EXECUTE` permissions, procedure owner, `SECURITY DEFINER` usage, input validation, and tenant rules. An overly broad procedure may merely replace an old backdoor with a new one.

## 11. Maintenance Paths via CI/CD, Migrations, and Automation

A deployment pipeline typically holds a machine identity capable of writing to production. If someone who edits code can simultaneously:

1. Modify authorization middleware or policy;
2. Skip security checks in the pipeline;
3. Self-approve changes;
4. Deploy using a broadly privileged identity;

then **policy enforcement points in the API can be replaced or removed** without independent oversight.

### Protecting the Pipeline

| Step | Recommended condition | Risk if omitted |
|---|---|---|
| Code/config changes | Risk-based review, especially when editing auth, IAM, migrations, audit | One person pushes control-removing changes to production |
| Artifact creation | Build from verified sources, protect artifact provenance and version records | Deploying an artifact different from what was reviewed |
| Deploy privileges | Dedicated workload identity, scoped to exact environment/service | Pipeline can alter entire infrastructure |
| Migrations | Review schema/data-permission changes, test on sample data, rollback plan | Drops tenant filters, deletes data, overly broad DB permissions |
| Release approval | Protected environment / policy-defined approval conditions | Anyone can `skip checks` |
| Post-deploy verification | Audit runtime versions, rules/policies, and reachability | Config drift, leftover admin ports, or missed new policies |

### Automation Without a Direct Human Subject

A scheduled job must still hold its own **workload identity**, least privilege, allowed function list, and data boundaries. "Cron runs automatically" is no reason to use shared admin credentials. For jobs needing human approval decisions, store **grants with clear origin and expiration**, rather than stuffing `approved=true` into messages and skipping worker checks.

### Separate Policy Administration from Policy Usage

People authorized to use administrative functions should not automatically hold permissions to alter **the definition of what is administratively allowed**. Inspecting permissions to edit IAM roles, policy engines, control-disabling feature flags, audit configs, and branch protections is core to non-bypassability.

## 12. Behavior During Incidents and Break-Glass

During critical incidents, waiting for normal approvals may not be feasible. However, recovery must not rely on a **default root password**, unauthenticated routes, or `DISABLE_POLICY=true` flags in production.

An appropriate **break-glass** flow may include:

- Activation triggers based on a concrete incident and assessed recovery need.
- Strong authentication or pre-prepared fallback identification mechanisms.
- Grants scoped strictly to the needed operator, action, resource, environment, and duration.
- Independent pre-approval where feasible; otherwise, defined exception controls with real-time alerting and independent post-review.
- Audit/alerting capable of operating when regular services fail, or explicit policy on which operations must stop when audit cannot be guaranteed.
- Permission revocation, change inventory, and exception closure after the incident.

If the central identity provider or policy service is down, the emergency mechanism can use a pre-prepared, protected **independent decision source**. That source must still enforce **a concrete emergency policy**, not default to `allow all`. Post-incident review cannot undo data leaks or wrong fund transfers, so irreversible operations require special restrictions.

### Comparison Table

| Option | Assessment |
|---|---|
| Sharing root password via chat, no expiration | High-risk backdoor; lacks individual identity and personal revocation. |
| API accepts `force=true` when operators hit policy errors | Unsuitable: callers can toggle the flag to bypass permissions. |
| Scoped, expiring JIT permissions with authentication and audit | Suitable for infrequent high-privilege tasks. |
| Break-glass with emergency policy, independent authz source, alerts, and post-review | Potentially suitable if tested and does not strip core invariants. |
| Stopping operations risking data leaks when permissions cannot be verified | Appropriate fail-secure behavior, despite reduced availability. |

## 13. Logging, Auditing, and Monitoring Admin Paths

Admin and maintenance operations need **audits usable for investigation**, not just a `job completed` line.

| Audit field | Example | Notes |
|---|---|---|
| `actor_id` / `workload_id` | Executing operator or service identity | Never replace with supported customer's name |
| `action` | `ops:jobs:retry` | Distinguish read, retry, delete, restore, grant |
| `resource` / `tenant` | Affected job, table, or resource | Avoid logging personal data beyond necessity |
| `ticket_id` / `incident_id` | Basis of request | Verify existence, valid scope, and state |
| `grant_id` / `policy_version` | Applied authorization decision | Supports tracing when permissions change |
| `approval_actor` | Approver if required | Evaluates SoD constraints |
| `requested_at` / `executed_at` | Request and execution timestamps | Helps confirm whether permission was still valid |
| `outcome` / `affected_count` | Succeeded, denied, errored, affected object count | Detects out-of-scope modifications |

Do not log tokens, passwords, secrets, unnecessary sensitive content, or full signed URLs. For tasks with mandatory audit, design **durable recording prior to or synchronous with confirming the operation** as required, or stop safely if unguaranteed. Logging after data has already been modified without fault tolerance can allow operations to succeed while audit trails disappear.

### Anomaly Monitoring

Monitor signals such as: out-of-hours grants, prolonged high-privilege usage, audit policy changes, multi-tenant access, scripts running as DB owner, newly opened admin ports, or maintenance jobs affecting more records than expected. Alerts need **owners**, priority levels, and verification steps; unhandled alerts do not by themselves form an effective protective layer.

## 14. Security Testing for Admin and Maintenance Paths

Positive tests prove a valid operator can perform an action; **negative tests** prove admin paths do not expand permissions for unauthorized actors.

### Recommended Test Matrix

| ID | Scenario | Expected evidence |
|---|---|---|
| A01 | External client calls admin route without session | No access, no data modified or jobs created |
| A02 | Regular user guesses exact admin URL | No permissions granted; never trust obscure paths |
| A03 | Caller appends `X-Admin: true` or `force=true` | No privilege escalation from header/flag |
| A04 | Valid operator lacks `ops:jobs:retry` | Cannot retry, even from inside management network |
| A05 | Operator has tenant A grant, tries changing `tenant_id` to B | Denied; no impact on tenant B |
| A06 | Grant only for `job-42` used for `job-99` | Denied, no message created |
| A07 | Expired/revoked grant while token/session persists | Does not execute past revocation point per policy |
| A08 | Proposer self-approves grant when SoD is required | Does not create valid privilege |
| A09 | Operator fails required MFA/step-up | Cannot execute high-risk task |
| A10 | Policy server times out or returns malformed decision | Error does not turn into `PERMIT` |
| A11 | Mandatory audit unavailable | Stops operation or uses approved durable mechanism |
| A12 | Call maintenance API directly from another Pod, bypassing gateway | Network-restricted or backend still verifies full permissions |
| A13 | Worker receives forged message with `approved=true` | Does not execute without trusted authorization source |
| A14 | Retry already-succeeded job or modified version | No duplicate impact or invalid state transition |
| A15 | Two operators concurrently retry one failed job | Atomic/idempotent result per policy |
| A16 | Script attempts to update out-of-scope records using maintenance DB role | Denied by DB or restricted operation |
| A17 | Deploy pipeline tries bypassing protected environment | Unauthorized users cannot self-deploy |
| A18 | Policy/IAM edited or audit deleted by executor | Restrictive controls or independent step blocks concealment |
| A19 | Break-glass lacks valid incident or targets wrong resource | Does not activate / does not execute |
| A20 | Recovery ends, yet grants, ports, or temporary roles remain unrevoked | Drift detected; approved privilege state restored |

### Do Not Assert Only HTTP Status

A `403` response can occur **after** a service pushed a message to a queue. A CLI command can return an error yet have already modified half the records. Therefore verify at minimum:

1. Response/exit status is safe and leaks no secrets.
2. DB, queue, cache, storage, IAM, or infrastructure resources have no unauthorized changes.
3. Audit/alerts contain events with exact subject, ticket, grant, scope, and outcome.
4. On job retries, worker restarts, or permission expiration, no delayed unauthorized side effects occur.
5. On rollback, no temporary accounts, tokens, listeners, policies, or temporary files are left behind.

Execute cases modifying policies, databases, networks, or privileges only in **authorized environments and resources**, using synthetic data and recovery plans. Never turn off production protections merely to generate test evidence.

## 15. Practical Scenario: Maintenance Console for a Multi-Tenant SaaS

A team deploys a console for customer support:

- `GET /ops/tenant/{tenantId}/jobs` lists processing jobs.
- `POST /ops/tenant/{tenantId}/jobs/{jobId}/retry` replays a job.
- `POST /ops/tenant/{tenantId}/cache/clear` clears cache.
- Script `repair_failed_orders` allows fixing order statuses in the DB.
- The console sits inside a VPN, so the team **did not check authorized tenants** in the backend.
- Shared account `support-admin` holds full DB privileges.
- Audit records only `operator=admin`; the script lacks `--dry-run` or batch limits.

### Risk Analysis

| Component | Bypass path | Improved design |
|---|---|---|
| Console inside VPN | Assumes anyone able to connect has access to all tenants | Operator identity, strong auth, and backend resource authorization |
| Retry route | Takes arbitrary ID without checking scope or state | Tenant/job/action grant, conditional update, idempotency |
| Cache clear | Clears entire cache causing availability loss | Restrict scope, impact warnings, rate and permission controls |
| DB repair script | Bypasses API validation and workflow | Restricted DB role, script verifies state/version, scope, and audit |
| Shared support account | No accountability or individual revocation | Individual identities; JIT permissions and SoD when needed |
| Lacking audit details | Unknown who modified which tenant/job | Record actor, tenant, resource, ticket, grant, outcome, and record count |

### Viable Architectural Approach

1. Place the maintenance console behind a restricted management network channel using SSO/MFA and appropriately short sessions.
2. Every route checks **operator, action, tenant, object, and ticket** at the service, not just the frontend.
3. Separate `view`, `retry`, `clear-cache`, `repair`, and `grant-role` permissions by scope and risk.
4. High-risk tasks require just-in-time grants, change previews, and independent approvals when policy requires.
5. Admin API issues jobs with server-derived scope; workers verify jobs and use only appropriate IAM/DB roles.
6. For scripts, prefer controlled operations; if direct DB intervention is unavoidable, follow a dedicated runbook with restricted permissions and post-review.
7. Durable auditing, bulk-impact alerts; revoke permissions and restore configs immediately upon completion.

### Self-Check Questions

- If support staff has view permission for jobs, are they automatically allowed to retry or edit payloads? **No.** Each action requires separate permission.
- If a script resides on a bastion accessible only to admins, must the data it modifies still be restricted? **Yes.** Machine identity and network location do not replace business permissions.
- If the policy engine fails right when the system needs rescuing, can `--force-no-auth` be used? **Policies must not be arbitrarily dropped**; a pre-designed and tested policy-governed recovery flow must be used.
- If a job retry returns `500` after the message already entered the queue, does the test PASS? **No**; real impact and deduplication must be evaluated.
- If an operator holds both policy-modification and audit-editing permissions, does any independent control remain? **Administrative permissions over the protective system itself** must be re-evaluated.

## 16. Recording the Architecture Decision (ADR)

> **ADR-SEC-ADMIN-MAINT-005 — Protecting Admin and Maintenance Paths**
>
> **Context:** The SaaS needs a support console and data-fix scripts during incidents, yet new paths risk bypassing authorization, creating broad privileges, and losing audit trails.
>
> **Goal:** No execution path to sensitive operations lacks a permission decision by operator/workload, action, tenant/resource, context, and expiration.
>
> **Options:** (A) VPN + shared admin; (B) Force all operations through customer APIs; (C) Separate management channel, permission checks at impact, scoped grants, and controlled maintenance workflows.
>
> **Decision:** Choose C. Do not deploy unnecessary debug/maintenance endpoints; admin console uses SSO/MFA, private network, resource-level permissions, and JIT/SoD for high risk. Scripts and migrations use dedicated identities/permissions, auditing, and post-review.
>
> **Failure modes:** Missing permissions, grants, tickets, policy, or mandatory audit never produce `PERMIT`. Break-glass, if present, is a separate policy with conditions, authority source, and traceability.
>
> **Tradeoffs:** Adds grant-request steps and maintenance prep time; reduces the chance a single account or script causes unintended large-scale changes.
>
> **Evidence:** Matrix A01–A20, permission tests from external/internal networks, IAM/DB tests with production-equivalent roles, idempotency/TOCTOU tests, post-deploy verification, and post-incident permission revocation.
>
> **Residual risks:** Infrastructure misconfiguration, supreme DBA privileges, collusion, stale permission caches, and uninventoried new execution paths. Assigned owners and review schedule.

An ADR must specify **enforcement points and how non-bypassability is proven**. Writing "admin API is safe because it is on a VPN" is not a sufficient rationale.

## 17. Checklist Before Releasing Admin/Maintenance Paths to Production

- [ ] Admin APIs, consoles, CLIs, scripts, migrations, cron jobs, workers, backup/restore, CI/CD, and cloud control planes are inventoried.
- [ ] Each path has a documented purpose, owner, environment, resource/tenant, trust boundary, and rationale to exist.
- [ ] Unnecessary debug/maintenance endpoints, ports, and services are removed or disabled at the source.
- [ ] Management channels are network-restricted; IPv4/IPv6, direct backends, ingress, listeners, and runtime policies are inspected.
- [ ] Operators and workloads use individual identities with appropriate auth; no default shared admin accounts exist.
- [ ] Permissions distinguish `view`, `retry`, `repair`, `delete`, and `grant`, bound to concrete tenants/resources.
- [ ] Users cannot append flags/headers to become admin or skip policy.
- [ ] Sensitive tasks have ticket/incident-bound grants with expiration, scope, and SoD when policy requires.
- [ ] Permissions to edit IAM/policy, audit logs, and deployment pipelines are protected against a single subject disabling controls.
- [ ] Maintenance APIs and workers verify permissions at the execution point, not only in the UI or gateway.
- [ ] DB scripts hold least privilege and verify tenant, state, version, batch limits, and transactions; not routinely run as owner/superuser.
- [ ] Retries/migrations/restores have idempotency or atomic conditions, blast-radius limits, and realistic rollback plans.
- [ ] Missing policy, credentials, tickets, grants, or mandatory audit cause tasks to stop safely.
- [ ] Break-glass, if present, is modeled as policy with conditions, identity source, expiration, alerts, and post-review.
- [ ] Audits record real actor, action, resource, tenant, ticket, decision, outcome, and impact magnitude; contain no secrets.
- [ ] Tests cover regular users, under-privileged operators, wrong tenants, direct backends, expired grants, retries, and dependency failures.
- [ ] Tests verify DB/queue/storage/IAM side effects, not just HTTP status or exit codes.
- [ ] Evidence exists for runtime configs, reviewers, revoked temporary grants, and post-maintenance verification.
- [ ] Every new admin path or maintenance path undergoes attack surface review and updates the test matrix.

**Takeaway:** Admin paths and maintenance paths are not security-exempt zones. They typically carry **greater privileges, broader impact potential, and entry points more easily overlooked than business APIs**. Proper protection simultaneously requires reducing attack surface, identifying operators/workloads, enforcing policy right before impact, bounding permissions by scope and expiration, failing securely on errors, and preserving audit evidence suitable for recovery and investigation. When operational paths are designed around these principles, the system can still handle incidents without trading security for an off-policy backdoor.
