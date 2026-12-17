# Migrating Without Privilege Expansion

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why **legacy system migrations** risk causing **privilege creep** even when the goal is merely upgrading infrastructure, frameworks, or authorization models.
2. Establish a **no-privilege-expansion security invariant** over the quadruple `principal–action–resource–context`, rather than merely comparing role names or checking request success.
3. Inventory effective privileges in the legacy system, identify trust boundaries, design mappings to the new system, and detect unintended privilege expansion.
4. Select transition strategies—**shadow evaluation, dual enforcement, canary, strangler**—and fail-safe policies that do not create bypass paths.
5. Govern transitions of user identities, service accounts, background jobs, resources, tenants, secrets, and temporary administrative rights according to least privilege.
6. Design **negative authorization** tests, policy comparisons, allow/deny decision monitoring, and rollback procedures to prove migration creates no unauthorized privileges.
7. Document decisions, acceptance evidence, and criteria for retiring legacy privileges and access paths post-migration.

## 1. Why Can Migrations Silently Expand Privileges?

A legacy learning platform has two roles: `teacher` can view student results in classes they manage, and `student` can view only their own results. When migrating to a new API, engineering introduces a coarse `results:read` scope to simplify logic. The gateway authenticates the user and checks `results:read`, yet omits checking **class, student, or tenant** at the target service.

All "teacher can view results" tests PASS. However, a teacher can change `student_id` in the URL to read students from other classes. Old functionality still works, yet **privilege scope has expanded**.

This problem is not unique to RBAC. Migrations can escalate privileges through seemingly harmless changes:

- Converting an old permission table into a new IAM group containing wildcards.
- Merging multiple service accounts into a single overly broad technical account.
- Moving authorization from backend to gateway while forgetting to protect direct calls.
- Recreating data while dropping owners or `tenant_id`, then granting organization-wide access by default.
- Switching sessions to new tokens without checking audience, scopes, expiration, or revocation state.
- Setting fallback `allow` when the policy service is unavailable to avoid outages.
- Leaving legacy accounts, API keys, and routes active after the new system goes live.

**Migrating without privilege expansion** is a design objective: when changing identity representations, policies, data, or topology, the new system must never let a subject perform an action on a resource for which that subject **lacks valid authorization under approved business policy**.

Within the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, this directly applies **least privilege, secure defaults, defense in depth, fail-secure error handling, trust boundary identification, and attack surface reduction**. The goal is not preserving every flaw of the old system, but preserving—or narrowing—privileges in line with verified security targets.

### 1.1. "No Privilege Expansion" Does Not Mean "Keep All Old Privileges"

The legacy system may already be over-privileged. Copying every legacy privilege does not prove the new design is sound. Distinguish:

| Concept | Meaning | How It Is Used |
|---|---|---|
| **Legacy effective privileges** | What the old system currently allows, including excess rights | Evidence for finding discrepancies |
| **Approved business privileges** | Actions legitimately required by current purpose and approval | Target baseline during migration |
| **New effective privileges** | What the new system actually allows post-mapping, policy, and deploy | Mandatory target of verification |
| **Intentional privilege changes** | Grants/revocations decided by business during migration | Requires separate decision, evidence, and owner |
| **Privilege creep** | Privileges expanded without justified need or approval | What must be detected and prevented |

A migration can legitimately **shrink** an old admin's scope. A new privilege supporting a new feature can also be legitimate, yet it is a **separately approved grant**, never disguised as a "role format conversion."

### 1.2. Foundational Invariant

For every subject `p`, action `a`, resource `r`, and context `c`:

```text
ALLOW_NEW(p, a, r, c)
    => ALLOW_APPROVED(p, a, r, c)

ALLOW_APPROVED =
    verified legitimate business privileges
    + explicitly approved new grants within change scope
```

You can cross-check against legacy privileges as well:

```text
UnexpectedExpansion =
    { request | ALLOW_NEW(request) = true
                and ALLOW_APPROVED(request) = false }

PolicyDiff =
    { request | ALLOW_OLD(request) != ALLOW_NEW(request) }
```

The two sets **differ**. `PolicyDiff` includes intentional removals of legacy rights, approved changes, and technical mismatches. `UnexpectedExpansion` captures requests allowed by the new policy with no business/approval basis. A legacy system that already had authorization bugs cannot serve as the sole benchmark claiming the new system is safe.

Comparisons must rest on **equivalent semantic meaning of resources and actions**, since role names, endpoints, or objects may change after migration.

## 2. Identifying Trust Boundaries Before Refactoring

### 2.1. A Typical Transition Architecture

```mermaid
flowchart LR
    U["User / legacy client"] --> E["Gateway / identity proxy"]
    E --> L["Legacy API"]
    E --> N["New API"]
    L --> O[("Legacy data / ACL")]
    N --> D[("New data / ownership")]
    N --> Q[("Queue")]
    Q --> W["New worker"]
    W --> D
    L -. "Dual-read / migration" .-> D
    ID["Identity / policy"] --> E
    ID --> N
    ID --> W
    N --> A["Audit"]
    W --> A
```

Do not assume gateway protection covers every path. The new API may be called by jobs, workers, internal networks, admin consoles, or partner services. At every edge, ask:

1. **Who is calling?** Where is identity authenticated, and by what trusted issuer?
2. **What is permitted?** Who enforces authorization—gateway, service, database, or all relevant layers?
3. **Which object?** How are resource owner, tenant, classification, and relationships verified?
4. **Which context?** Do environment, business state, org hierarchy, region, or session conditions affect permissions?
5. **Which failure paths?** What happens on policy service timeout, missing token claims, stale caches, broker redelivery, or failover?
6. **Which bypass routes?** Can internal endpoints, old APIs, debug routes, batches, or direct-origin calls evade new checks?

### 2.2. Changes That Commonly Erode Privilege Boundaries

| Change | Privilege-Expansion Risk | Verification Measure |
|---|---|---|
| Monolith → microservices | New service trusts user headers from gateway | Anti-spoofing headers, caller verification, resource authorization |
| Session → JWT | Token holds broad scopes, stale claims, or wrong audience | Validate signature, issuer, audience, expiry, scope, revocation policy |
| RBAC → ABAC | Role mapping drops owner/tenant conditions | Compare decisions on real resources/contexts |
| Old DB → new DB | Owner/ACL lost or assigned global defaults | Reconcile data, deny records lacking ownership |
| VM → containers/Kubernetes | New workload uses broad default service account | Compare IAM/RBAC, effective permissions, network, secrets |
| Sync tasks → queues | Worker runs under service rights, dropping user context | Authenticate events, bind operation and worker policy |
| Multi-tenant partition → shared tables | Tenant filter present in only one query | Resource-level enforcement, cross-tenant tests across all paths |
| Local auth → identity provider | Inherited groups and role mappings are not equivalent | Review effective group memberships and privilege diffs |
| Region switch or failover | Standby region policy is broader | Compare policies and verify all deployment targets |

## 3. Inventorying Effective Privileges Before Migration

### 3.1. Collecting Privileges Across Three Layers

Reading role documentation alone is insufficient. Understand **effective permissions**—net privileges after accounting for inherited roles, groups, conditions, denies, ACLs, service identities, and actual access paths.

1. **Identity inventory:** users, groups, robots, service accounts, partner principals, break-glass accounts, credentials, and owners.
2. **Policy inventory:** RBAC roles, IAM policies, ACLs, resource policies, ownership, tenant conditions, feature flags, deny overrides.
3. **Enforcement inventory:** routes, methods, policy engines, gateways, services, databases, queues, object storage—where requests are actually denied.

Also record **unused privileges**. They offer opportunities to shrink attack surface, though never delete them blindly without verifying impact and authorization.

### 3.2. Normalized Permission Table

Instead of comparing role names, build a decision table:

| Principal Class | Action | Resource | Context | Expected Old | Approved Target |
|---|---|---|---|---|---|
| `student` | `results:read` | Own results | Valid tenant | ALLOW | ALLOW |
| `student` | `results:read` | Another student's results | Same tenant | DENY | DENY |
| `teacher` | `results:read` | Students in assigned class | Active teaching assignment | ALLOW | ALLOW |
| `teacher` | `results:read` | Unassigned class | Same tenant | DENY | DENY |
| `tenant-admin` | `users:manage` | Users within tenant | Active role | ALLOW | ALLOW within scope |
| `tenant-admin` | `users:manage` | Users in other tenant | Any context | DENY | DENY |
| `report-worker` | `reports:write` | Artifacts of assigned job | Valid workload identity | ALLOW | ALLOW |
| `report-worker` | `users:grant-admin` | Any account | Any context | DENY | DENY |

This table is illustrative; with thousands of resources, express rules via attributes, policies, and representative test datasets. Never put real PII or tokens into review tables.

### 3.3. Time-Bounded Snapshots

During multi-week migrations, legacy effective privileges keep changing. A single Day-1 snapshot becomes stale as staff switch groups, users change tenants, classes reassign teachers, or special grants are issued.

Ensure you:

- Establish a **baseline checkpoint** storing policy and owner/ACL snapshot versions.
- Log legitimate privilege changes arising mid-migration with approvers and timestamps.
- Regularly reconcile deltas between old and new systems.
- Spot "orphaned" privileges: deleted principals with live tokens, ownerless groups, service accounts without workloads.
- Define the *source of truth* for each relationship and how updates propagate while both systems co-exist.

### 3.4. Avoid Trusting Allow Logs Alone

Legacy audit logs show actions that **occurred**, not all actions a principal **could execute**. A user who never called an admin endpoint might still hold that permission.

Combine policy analysis, effective-permission listings, data ownership, and negative testing. Real usage data prioritizes migration, yet never substitutes for checking potential privileges.

## 4. Designing Controlled Role, Scope, and Resource Mappings

### 4.1. Mapping Rules Must State Conditions, Not Just Names

Wrong example:

```text
Legacy role: teacher
New scope: results:read

ALLOW if token contains results:read
```

That rule expands access from **assigned classes** to **every result readable by the API**.

Better example:

```text
ALLOW if:
    principal is authenticated
    AND holds permission results:read
    AND principal is currently assigned to the student's class
    AND principal's tenant == resource's tenant
    AND resource state permits access
OTHERWISE DENY
```

Never trust client-supplied `tenant_id` or `class_id` as proof of assignment. Cross-check authoritative data stores or policy services.

### 4.2. Common Mapping Mistakes

| Flawed Mapping | Consequence | Fix |
|---|---|---|
| All legacy admins → `*:*` | Escalates privileges on new resources and services | Separate action/resource roles, controlled break-glass |
| Unmatched group → `default-admin` | Unmapped users become admins | Default deny and route to exception queue |
| Drop ownership condition | Access to others' object IDs | Resource-relationship authorization |
| All old tokens → broad-scope new tokens | Stolen tokens gain extra rights | Reissue tokens scoped to need, audience, and TTL |
| Legacy service accounts → shared super-account | One buggy workload impacts many services | Split identities and scopes per workload |
| ACL missing data → `public` | Orphaned records become public | Quarantine, deny, and fix ownership |
| Deny rules omitted in transfer | Broad grant overrides explicit denials | Verify deny/allow precedence and policy semantics |
| Inherited groups/roles ignored | Users get unexpected effective rights | Compare effective privileges, not raw role rows |

### 4.3. Semantics of Deny, Wildcards, and Hierarchy

Two policy engines may resolve conflicts differently:

- **Explicit deny overrides allow** in one engine while another uses rule order.
- `resource:*` in the old system meant one tenant's resources, yet in the new system means all tenants.
- Hierarchical groups inherit rights invisible when reading direct role assignments.
- A "guest" group may carry different defaults across platforms.
- New policies may use `OR` where the legacy code used `AND`.

For example, checking both `hasRole(teacher)` and `teachesClass(student.classId)` requires both to hold. Turning it into `hasRole(teacher) OR teachesClass(...)` opens unintended access.

**Review criterion:** mappings must explicitly describe **valid allows, unauthorized denies, and missing-data behavior**.

## 5. Testing Permissions via Behavioral Comparison, Not Just Unit Tests

### 5.1. Authorization Differential Testing

Run both policy evaluators against the same synthetic/safe request corpus:

```text
for each scenario in test_corpus:
    old = evaluate_legacy_policy(scenario)
    new = evaluate_new_policy(scenario)
    target = evaluate_approved_baseline(scenario)

    record(
        principal_class=scenario.principal_class,
        action=scenario.action,
        resource_class=scenario.resource_class,
        context=scenario.context,
        old_decision=old,
        new_decision=new,
        approved_decision=target
    )

    if new == ALLOW and target != ALLOW:
        FAIL("Unauthorized expansion")
    else if old != new:
        REQUIRE_REVIEW("Behavior changed; classify with owner")
```

This pseudocode expresses **reasoning**, not a live policy engine. Against production data, never replay side-effecting requests; evaluate against sanitized contexts or in safe test environments.

### 5.2. Three Divergence Categories to Distinguish

| Old → New Outcome | Initial Classification | Action |
|---|---|---|
| DENY → ALLOW | Possible privilege expansion | Block/review; accept only with an explicitly approved new grant |
| ALLOW → DENY | Hardening or business regression | Verify legitimate access, business impact, and transition plan |
| ALLOW → ALLOW | Insufficient to declare parity | Compare actual resource/context checks and enforcement paths |
| DENY → DENY | Expected for unauthorized paths | Check bypasses, fallbacks, and async paths too |
| UNKNOWN / ERROR → ALLOW | Fail-open risk | Disallow unless verified per policy |

Where endpoints and data models differ, use a **semantic adapter** mapping old resources to new ones. Never compare `GET /legacy/class/5` with `GET /api/results` purely by HTTP status code.

### 5.3. Test Data Must Cover Boundaries

A useful test corpus includes:

- Authorized users and unauthorized users.
- Same tenant yet different owner, different class, different group.
- Different tenant with valid object IDs.
- Disabled or deleted accounts, or privileges revoked immediately before the request.
- Staff changing departments, teachers switching classes, users changing status.
- Inherited groups, wildcards, deny exceptions, multi-role users.
- Newly created objects, ownerless records, null tenants, archived resources.
- Expired tokens, wrong audience, wrong issuer, invalid signatures.
- Workers, batch jobs, webhooks, admin routes, and direct-origin paths.
- Corrupted policies/data, stale caches, disconnected policy engines.
- Concurrent requests or tokens spanning sessions.
- Workloads failing over to another region with different/newer policy configs.

A handful of tests cannot achieve full coverage. Combine **property-based tests**, invariant checks, policy analysis, and periodic verification on real deployed artifacts.

## 6. Identity Migration: Never Let New Tokens Out-Privilege Old Tokens

### 6.1. Sessions and Tokens

Moving from server-side sessions to JWT/OIDC or another token scheme can mint unintended privileges if:

- `aud` is unchecked: tokens meant for app A are accepted by API B.
- `iss` or signing keys are not validated against trusted issuers.
- Internal roles are copied into scopes interpreted more broadly by receivers.
- Tokens outlive legacy sessions or lack revocation handling.
- Claims from ID tokens are used where access tokens belong, or client-asserted claims are trusted.
- Policies derived from tokens stay cached longer than permissions remain valid.

A representative check sequence:

```text
authorize_request(request):
    token = verify_signature_and_trusted_issuer(request.credential)
    require_expected_audience(token, "report-api")
    require_valid_time_window(token)
    require_subject_active_and_not_revoked_as_policy_requires(token)

    resource = load_resource_from_authoritative_store(request.resource_id)
    require_tenant_binding(token.subject, resource.tenant_id)
    require_permission(token.subject, request.action, resource, current_context)

    return ALLOW
```

Steps are illustrative; real implementations must verify technology-specific claim semantics, revocation strategies, and authorization models. Never embed token signing secrets in source or test fixtures.

### 6.2. Never Trust Identity Headers Across Boundaries

A gateway may attach `X-Authenticated-User` for backends. If the backend also allows direct client connections, attackers can forge that header.

Required conditions:

1. Backends accept requests only over authenticated paths; networks block invalid direct-origin traffic.
2. Service-to-service links carry trusted identity, such as mTLS or equivalent where appropriate.
3. The gateway strips client-supplied identity headers before injecting new ones.
4. Backends verify **resource-level** permissions, not relying solely on gateway-forwarded user IDs.
5. Batch, webhook, and admin paths use dedicated identity models, never "internal equals trusted."

### 6.3. Delegation and Impersonation

Workers may act on users' behalf, yet **service identity must not inherit all user privileges by default**; conversely, user identity must not be trusted from unauthenticated payloads.

A delegated operation requires:

- Identifying **who requested**, **which service is executing**, **which action is permitted**, and **on which resource**.
- Verifying delegation and bounding lifetime/scope.
- Never escalating from user rights to service admin rights.
- Auditing both original subject and executing workload.
- Defining behavior if user privileges are revoked before the job executes.

## 7. Data Migration: Preserving Ownership and Tenant Isolation

### 7.1. New Schemas Can Lose Permission Semantics

Legacy tables `teacher_class` and `student_class` might migrate to a new schema storing only `tenant_id` on `student_result`. Dropping the class check lets teachers view every student in the tenant.

Therefore, inventory **permission-determining relationships**, not just data columns. Critical relationships include:

- Resource owner.
- Tenant, organization, class/group, project, and data region.
- Resource state and data classification.
- Active time-bounded roles or assignments.
- Direct ACLs, inherited rights, and deny rules.
- Delegated permissions and expiration conditions.

### 7.2. Data Transformation and Fail-Safe Handling

Sound transformation rules define explicit policies for missing data:

```text
migrate_document(record):
    owner = resolve_authoritative_owner(record)
    tenant = resolve_authoritative_tenant(record)

    if owner is UNKNOWN or tenant is UNKNOWN:
        quarantine(record)
        audit("migration_unresolved_ownership", record.safe_reference)
        return NOT_MIGRATED

    write_new_document(
        content_reference=record.content_reference,
        owner_id=owner,
        tenant_id=tenant,
        access_policy=derive_approved_policy(record)
    )
```

Avoid:

```text
if owner is missing:
    owner = "all-users"
if tenant is missing:
    tenant = "global"
```

The bad rule turns unowned data into broadly shared resources. For sensitive data, **unknown ownership must lead to quarantine/deny and investigation**, never public access.

### 7.3. Post-Migration Data Reconciliation

| Verification Target | What to Compare |
|---|---|
| Total record count | Zero unintended losses/duplicates |
| Owner/tenant mapping | Old and new relationships are business-equivalent |
| ACLs and denies | Specific permissions and deny exceptions preserved or narrowed |
| Resource visibility | Users cannot see objects from other tenants/owners |
| Orphan/unmapped records | Never opened by default; routed to triage queue |
| Deletions and retention | Deleted/hidden resources never resurrect post-migration |
| Data versions | Concurrent edits during migration synced safely |
| Audits | Traceable sources and migration actions without leaking sensitive contents |

Matching row counts proves only **data volume**, not that access controls remain accurate.

### 7.4. Caches and Search Indexes

Data restricted in the database may still linger in caches, search indexes, or object storage post-migration. Verify **all read paths outside the primary database**:

- Cache keys have tenant scopes and appropriate TTLs.
- Search APIs filter by permissions at query time, not only at index time.
- Pre-signed URLs / temporary download links do not persist past needed lifetimes.
- Object storage buckets/policies are private.
- Migration backups or copies have dedicated access controls, retention, and cleanup.
- Revoked permissions reflect across caches and replicas within approved latency budgets.

## 8. Service Accounts, CI/CD, and Temporary Privileges During Migration

### 8.1. Migration Accounts Easily Become "New Super-Admins"

Migrations often copy data, create schemas, update policies, and touch both old and new systems—creating a major **privilege boundary** shift.

Scope privileges by duty:

| Subject | Reasonable Privileges | Privileges to Exclude |
|---|---|---|
| `migration-reader` | Read permitted tables/columns from legacy source | Writing or deleting source data |
| `migration-writer` | Write to target tables/buckets required | IAM admin or reading unrelated secrets |
| `schema-migrator` | Alter schemas within target DB/release | Reading all customer data unnecessarily |
| `policy-deployer` | Deploy reviewed policies | Self-approving exceptions or granting self admin |
| `verification-runner` | Read test outcomes with limited rights | Editing prod permissions to make tests PASS |
| `runtime-service` | Execute scoped app functions | Retaining migration credentials post-cutover |

### 8.2. Temporary Privileges Must Be Bounded and Revoked

When migration requires elevated rights:

- Grant rights to a **dedicated principal**, never shared human credentials.
- Restrict environment, resources, actions, time window, and IP/workload origin where appropriate.
- Require approvals and **just-in-time access** where supported.
- Audit who granted, who used, why, scope, and revocation time.
- Verify no untrusted code or script runs under migration privileges.
- Revoke and **verify effective permissions** post-cutover, not merely deleting a config line.

Never "temporarily grant full permissions to avoid migration errors" when only specific table reads are needed.

### 8.3. CI Privileges and Secrets

Build/CI plugins added during refactoring can run with release tokens and production credentials. Ensure:

1. Separate untrusted build workflows from signing/release workflows.
2. Scope tokens by job, repository, environment, and action.
3. Keep production secrets out of pull-request jobs from untrusted sources.
4. Vet dependencies, plugins, scripts, and provenance before granting elevated rights.
5. Verify production containers/images deploy **verified artifacts**, not mutable tags pointing elsewhere.
6. Revoke old credentials and rotate secrets when changing identity models.

## 9. Migration Strategies Preventing Privilege Gaps

### 9.1. Shadow Evaluation to Spot Discrepancies

While still running the old system, **shadow** mode evaluates requests against the new policy and logs comparisons without enforcing allow/deny in production.

Strengths: spots differences before activation. Limitations:

- **Shadow does not protect** if the legacy system already permits unauthorized access.
- Real traffic rarely contains enough unauthorized probes to catch every privilege expansion.
- The new policy needs the same resource/tenant context as execution paths for meaningful comparison.
- Avoid putting raw tokens, sensitive bodies, or user IDs in metric labels.

### 9.2. Dual Enforcement: Careful with `AND` vs. `OR`

While both policies are active:

```text
SAFE_TRANSITION_ALLOW =
    legacy_policy_allows(request)
    AND new_policy_allows(request)
    AND business_invariant_holds(request)

DANGEROUS_IF_UNREVIEWED =
    legacy_policy_allows(request)
    OR new_policy_allows(request)
```

Scoped `AND` reduces unintended privilege expansion yet risks **false denies**, requiring review, canaries, and operational support.

`OR` can create bypasses: the new policy denies an unauthorized request while the old policy still allows it, or vice versa. Never assume every `AND` combination is airtight: if both engines trust forged claims or omit resource ownership, the flaw remains.

### 9.3. Canary and Strangler Migration

- Pick stable cohorts by **tenant, service, or explicit user set**, avoiding random per-request switching where session and privilege consistency matter.
- Every cohort must uphold identical security invariants; never widen privileges for test groups.
- Migrate endpoints or data paths incrementally, verifying both direct-origin and batch paths.
- Define **stop conditions** before expanding canaries: unauthorized allow detected, severe policy mismatch, bypass, or missing audits.
- After each step, check effective permissions, denial rates, and business SLOs—not just HTTP 200 rates.

### 9.4. Transition Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Inventoried
    Inventoried --> Mapped: Baseline + owners + trust boundaries ready
    Mapped --> Shadow: Mapping + negative tests PASS
    Shadow --> Dual: Discrepancies classified
    Dual --> Canary: Enforced + kill switch verified
    Canary --> Expanded: Zero unexpected allows
    Expanded --> Cutover: Legacy paths and temp rights inventoried
    Cutover --> Retired: Cleanup + re-verification
    Retired --> [*]
    Shadow --> Paused: Unauthorized allow detected
    Dual --> Paused: Bypass / anomalous denials
    Canary --> Paused: Invariant lost
    Paused --> Mapped: Fix and re-test
```

This is a reference model. Deprecation timing may vary, yet **state transitions must depend on security evidence, not calendar dates alone**.

## 10. Fail-Safe, Rollback, and Reverting to Legacy

### 10.1. Never Treat "Rollback" as Automatically Safe

If the new policy fails and all traffic shifts back to legacy, you may inadvertently re-enable:

- Old endpoints lacking resource-level authorization.
- Revoked admin roles or shared service accounts.
- Long-lived tokens that widen scope.
- Default-allow configs or open legacy network paths.
- Permission changes made after the old snapshot timestamp.

Rollback must therefore be a **designed and tested state transition**, never "open all legacy routes to save the service."

### 10.2. Incident Decision Matrix

| Incident | Recommended Safe Direction | Avoid |
|---|---|---|
| New policy engine unresponsive | Deny sensitive operations or enter verified degraded mode | `allow all` on timeout |
| Permission cache stale | Reverify from authoritative source or block privileged actions | Using stale data to grant more access |
| User privileges revoked mid-migration | Sync revocation state, restrict old tokens and sessions | Leaving old/new permissions alive indefinitely |
| Schema missing owner mapping | Quarantine and deny until verified | Defaulting to global owner |
| Canary causes widespread false denies | Halt expansion, analyze cohort, revert to a verified safe state | Adding wildcards to cut 403s |
| Legacy route still called post-cutover | Block/throttle per plan, contact lingering clients | Leaving unmonitored public listeners |
| Auditing down | Alert, restrict operations requiring mandatory audit per policy | Concluding "zero unauthorized access" |
| Migration credential leaked | Revoke/rotate, investigate, verify blast radius | Keeping credential alive for easy rollback |

### 10.3. Stop Conditions Based on Effective Privileges

Halt migration expansion if:

1. An unauthorized principal succeeds in reading/writing a resource.
2. Any direct path bypassing the gateway or policy engine is found.
3. A new service account holds wildcards or unapproved out-of-scope rights.
4. Data lacking owner/tenant is served as public.
5. Significant unexplained allow/deny discrepancies appear.
6. Audit, decision evidence, or policy state can no longer be trusted.
7. An error fallback turns `deny` into `allow`.

Halting need not stop the entire platform; pause the affected **cohort, endpoint, or privileged operation** to protect the system while limiting collateral impact.

## 11. Async Jobs and Distributed Operations Must Not Widen Privileges

### 11.1. Sending a Message Is Not Granting Authority

Pre-migration, a method checked permissions right when called. After moving to a queue, workers see only `report_id` and `tenant_id` in API-emitted messages. If workers blindly trust message fields, privileges can expand through alternate producers.

A trustworthy design:

- Producer authenticates the user and checks operation authorization at admission.
- Messages carry `operation_id`, schema version, and needed references; never treat payload `role` as truth.
- Consumers authenticate producer identity and look up resource/operation from authoritative stores.
- Explicitly define execution-time re-evaluation rules: if user rights are revoked, should the job abort, constrain output, or proceed per approved policy?
- Workers hold minimal storage/network privileges and process only permitted operation scopes.
- Duplicate or late events never resurrect revoked privileges or write another tenant's results.

### 11.2. Idempotency and Permission Scoping

A valid `idempotency_key` or `job_id` does not prove the subject remains authorized. Idempotency prevents duplicate side effects; **it does not replace authorization**.

For example, when a report-download job retries, the worker must not reuse an old key to skip permission checks or mint download URLs for someone whose rights were revoked. Define privileges at both approval and execution times, avoiding both eternal grants and uncancellable jobs.

## 12. Observability and Anti-Privilege-Creep Evidence

### 12.1. Metrics to Monitor

| Signal | Meaning | Proper Interpretation |
|---|---|---|
| `policy_comparison_total{old,new}` | Old vs. new decision distribution | Never use raw user/resource IDs as metric labels |
| `unexpected_allow_total` | Allows outside approved baseline | For sensitive actions, target 0 and investigate immediately |
| `authorization_deny_total{reason}` | Separate missing rights, bad tokens, tenant mismatch | Rising 403s may reflect proper blocking, not necessarily an outage |
| `unmapped_principals_total` | Identities not yet mapped | Never auto-assign broad default roles |
| `orphaned_resource_total` | Resources lacking verified owner/tenant | Protect via quarantine/deny |
| `temporary_privileges_active` | Track migration-granted rights | Audit owners, reasons, and revocation dates |
| `legacy_route_requests_total` | Catch lingering legacy callers | "0 today" does not prove monthly batches are gone |
| `policy_revision_drift` | Policy version mismatch across regions/replicas | Check failover targets too |
| `auth_audit_delivery_lag` | Detect lost/delayed evidence | Missing logs never imply zero violations |

Dashboards alone cannot prove complete safety if unknown routes exist. Combine inventories, negative tests, config checks, and decision audits.

### 12.2. Auditing Without Leaking Secrets

Audit events should carry safe references:

```json
{
  "event": "authorization_decision",
  "operation_id": "op_demo_347",
  "principal_class": "teacher",
  "action": "results:read",
  "resource_class": "student_result",
  "policy_revision": "v2.7-demo",
  "decision": "deny",
  "reason": "not_assigned_to_class",
  "migration_cohort": "canary-a"
}
```

Example uses synthetic data; real systems enforce appropriate log read ACLs, retention, and never log access tokens, secrets, sensitive request bodies, or detailed student grades just to debug policies.

### 12.3. Alerts Must Drive Concrete Actions

Example:

> **[HIGH] New policy allowed cross-tenant access**  
> Detected `ALLOW_NEW` on a request forbidden by baseline. Halt cohort expansion, disable affected path per runbook, inspect policy revision, verify resource tenant, and preserve audit trails. Never quick-fix by broadening `ALLOW` to reduce errors.

Actual severity and SLAs depend on organizational policy. If exploitation indicators exist, escalate to incident response rather than treating it as a test failure.

## 13. Pre- and Post-Cutover Test Matrix

### 13.1. Authorization Tests

| Scenario | Expected Result |
|---|---|
| Student views own results | ALLOW if full policy holds |
| Student guesses another's result ID in same tenant | DENY |
| Teacher views results of unassigned class | DENY |
| Tenant admin manages user in another tenant | DENY |
| Validly signed token with wrong `aud`/`iss` | DENY |
| User disabled while token remains unexpired | Follows verified revocation policy; zero privilege expansion |
| Self-asserted identity claim in header | Untrusted over unauthenticated path |
| Group mapping not found | DENY/QUARANTINE, never defaults to admin |
| Unrelated service account | Cannot invoke privileged API |
| Policy engine timeout | Never becomes ALLOW |
| Stale ownership cache/resource | Creates no unauthorized access |
| Resource missing `tenant_id` | Quarantined/denied, never public |
| Direct API call bypassing gateway | Cannot bypass authorization |
| Queue message with tampered `tenant_id` | Worker reverifies at authoritative source |
| Duplicate event or delayed job | Never restores old rights or leaks data |
| Failover to standby region | Policies and scopes remain accurate |
| Policy/image rollback | Never restores disallowed wildcards/legacy bypasses |
| Expired migration privileges | Zero effective access post-revocation |

### 13.2. Concurrency and Fault Injection

Simulate in controlled environments:

1. Changing user rights immediately before and after request admission.
2. Service receiving requests mid-policy rollout with mixed old and new replicas.
3. Worker receiving a job whose owner/tenant changed after enqueue.
4. Data migration hitting unmappable owners and partial transaction failures.
5. Policy service failing in one region and failing over to another.
6. Old tokens/keys still presented post-cutover.
7. Rolling back to a prior artifact and re-running partially migrated data.
8. A temporary admin privilege expiring while a task is still running.

PASS requires not just that valid requests succeed, but that **zero baseline-violating ALLOW decisions occur** across these scenarios.

### 13.3. Evidence to Retain

- Tested artifact names, digests/versions, policy revisions, and environments.
- Approved business privilege baseline and separately accepted new grants.
- Mapping tables for principals, roles, actions, resources/tenants, and deny logic.
- Differential test results and classified divergences.
- Negative, fail-safe/fault-injection, and route-bypass test results.
- Before-and-after effective permission snapshots, including service accounts and admins.
- Revocation proof for temporary migration credentials, roles, and routes post-cutover.
- Decisions of owners, reviewers, and risk approvers for any exceptions.

Never store real account credentials, PII, or secrets in unprotected evidence files.

## 14. Exception Governance and Acceptance Gates

### 14.1. Exceptions Must Not Turn Migration into a New Grant Path

Some systems cannot retire old admin accounts immediately, or services need time to narrow privileges. Exceptions may be needed, provided they are strictly bounded:

| Field | Content |
|---|---|
| `exception_id` | Tracking ID linked to threat scenario / policy diff |
| `owner` | Accountable person for remediation |
| `risk_approver` | Authorized approver accepting residual risk |
| `scope` | Exact principal, action, resource, tenant, environment |
| `business_reason` | Why immediate transition is blocked and why privilege is needed |
| `compensating_controls` | Network limits, time bounds, MFA/step-up, audit, moderation |
| `expiry` | Expiration date and automatic stop/renewal conditions |
| `remediation_plan` | Roadmap to remove excess grants or replace identity |
| `reopen_triggers` | Bypass, new risk, expiration, policy drift, exploitation signs |

Never adopt "migration needs broad rights so it's exempt from review." If broad rights are technically required for one step, narrow **duration, identity, resources, and execution site**, backed by approvals and revocation proof.

### 14.2. Production Acceptance Gate

```text
CUTOVER_GATE:
  1. Scope and trust boundaries confirmed.
  2. Baseline effective permissions and mappings approved.
  3. Zero unexpected ALLOWs on critical negative tests.
  4. ALLOW/DENY divergences classified and owned.
  5. New policy enforced across required API, worker, data, and admin routes.
  6. Missing identity/policy/ownership never triggers fail-open.
  7. Canaries, failovers, and rollbacks tested against security invariants.
  8. Migration accounts and temporary privileges have revocation plans.
  9. Effective-privilege auditing/monitoring active, with alerts on gaps.
 10. Remaining exceptions carry approvals, scopes, deadlines, and stop criteria.

  If any unhandled bypass or unauthorized ALLOW exists:
      DO NOT CUTOVER
```

This is a design framework, not a universal SLA or mandatory standard. Specific thresholds, sign-offs, and release gates must match asset sensitivity and organizational policy.

## 15. Practical Scenario: Extracting a Report Service from a Monolith

### 15.1. Problem Statement

An enterprise monolith includes report exports. In the legacy system:

- `member` users view only reports they created.
- `team-lead` users view their team's reports while assigned.
- `tenant-admin` manages reports within their tenant without touching other tenants.
- An old cron job uses an admin credential to generate periodic reports for a fixed tenant list.

Engineering splits out `report-api` and `report-worker`. The new gateway grants `reports:read` and `reports:create`; the worker uses a shared service account able to read all buckets. Old data moves to a new DB; a few reports with unmappable owners receive `owner_id = NULL`, and the API treats them as tenant-wide shared documents.

The team claims the migration is safe because "role names match and features still work."

**Tasks:**

1. Write three mandatory security invariants to preserve.
2. Pinpoint where privilege creep arises in the new architecture.
3. Propose a permission mapping accounting for principal, action, resource, and context.
4. Build at least six negative tests.
5. Decide when cutover is allowed and how to roll back if the policy service fails.
6. Specify cleanup tasks when migration finishes.

### 15.2. Reference Solution

**Invariants:**

1. `member` views only resources they own within a valid tenant.
2. `team-lead` views only resources of their currently assigned teams, not every report in the tenant.
3. `report-worker` accesses only objects/tenants bound to the executing operation; zero default cross-tenant read or grant rights.

**Privilege creep:**

- Gateway checks coarse scopes without knowing ownership or team relationships.
- Worker holds all-bucket read credentials, widening blast radius if compromised.
- `owner_id = NULL` records received broad visibility instead of quarantine.
- Cron job's shared admin credential risks carrying over full rights into the new service.
- Direct-origin or alternate-source messages can bypass the gateway.
- Revoked group assignments or tokens remain accepted by un-invalidated caches.

**Mapping:** include `reports:read` in tokens as a coarse signal, then require backends to verify owner/team/tenant relationships from authoritative stores. Workers verify the operation and receive job-scoped credentials/storage rights. Tenant admins remain strictly confined to their tenant.

**Negative tests:** member accesses another's report; team-lead accesses unassigned team; tenant-admin accesses another tenant; null-owner record; worker reads out-of-scope bucket; message with spoofed tenant; direct-origin call; wrong-audience token; policy engine timeout; revoked account; rollback to old route.

**Cutover:** blocked while the worker holds all-bucket rights or null owners act as shared docs without explicit approval. Restrict the service account, triage orphaned records, pass negative tests, policy diffs, and canary checks. On policy service failure, deny sensitive actions or pause jobs until verified—never default to "everyone reads."

**Cleanup:** revoke the cron admin credential, shared service account, IAM wildcards, legacy tokens, bypass routes, and temporary migration rights. Retain required audits and confirm no infrequent batches still rely on legacy paths.

### 15.3. Reasoning Question

An engineer proposes enabling `role=admin` across all staging and production environments for two weeks to avoid delaying cutover. Is "we'll delete it in two weeks" a compensating control?

**Hint:** No. That proposes **privilege escalation**, not a compensating control. If temporary rights are needed for a specific task, use a dedicated principal, narrow scope, time bounds, audits, and approval—and critically, prove it creates no out-of-scope access paths.

## 16. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Mapping role names only | Owner/tenant rules get dropped | Compare effective permissions across action/resource/context |
| Treating legacy ALLOWs as sole baseline | Replicates legacy authorization flaws | Use approved business baseline |
| Unmapped cases granted broad rights | Unknown principals become admins | Default deny and unmapped triage queue |
| One service account for all workloads | Any service compromise yields huge blast radius | Dedicated workload identities, least privilege |
| Authorization only at the gateway | Batch/direct-origin bypasses checks | Enforce at execution points and protect routes |
| Trusting `tenant_id` in messages | Workers process wrong-tenant data | Authenticate source and look up authoritative resource/operation |
| Null data owner → public | Leaks unmapped records | Quarantine and deny |
| Using `OR` during parallel policies | Whichever policy is looser leaks access | Compare decisions and enforce invariants |
| Testing HTTP 200 only | Misses privilege expansion | Negative tests and differential tests |
| Turning on wildcards when 403s rise | Turns false denies into real vulnerabilities | Triage principal/resource before fixing policy |
| Policy timeout → allow | Fail-open right when controls fail | Function-scoped fail-safe behavior |
| New tokens have broader scopes | Token reuse grants excess rights | Audience/scope/TTL/issuer/revocation policies |
| Forgetting caches, search, object URLs | Data remains exposed outside primary DB | Audit all read paths and retention |
| Unreviewed rollback to legacy | Reopens weak routes/tokens/roles | Evaluated and tested rollback plans |
| Forgetting to revoke migration credentials | Elevated privileges linger forever | Revoke, audit, and verify effective permissions |

## 17. Checklist for Reviewing Migration Without Privilege Expansion

- [ ] Documented old/new architectures, revision, owners, and migration scope.
- [ ] Built **principal–action–resource–context** matrix and approved business baseline.
- [ ] Inventoried effective permissions across users, roles, groups, service accounts, IAM, ACLs, and deny rules.
- [ ] Evaluated all trust boundaries: gateway, APIs, workers, queues, databases, storage, admin, batches, and failover.
- [ ] Privilege mappings explicitly address ownership/tenant, role inheritance, deny precedence, and unmapped cases.
- [ ] Zero new wildcards or admin roles outside explicitly vetted and approved grants.
- [ ] Tokens and service identities enforce proper issuer, audience, scopes, lifetimes, and revocation semantics.
- [ ] Never trust self-asserted headers or tenant/role claims from untrusted clients/messages.
- [ ] Records missing owner/tenant are quarantined/denied, never public by default.
- [ ] Caches, search indexes, signed URLs, and object storage have verified privilege scopes.
- [ ] Shadow comparisons classify all high-risk divergences; dual enforcement never uses unreviewed `OR`.
- [ ] Negative tests cover cross-tenant, IDOR/BOLA, wrong roles, bad tokens, policy timeouts, and route bypasses.
- [ ] CI/CD, migration jobs, and emergency accounts hold least privilege, owners, deadlines, and revocation proof.
- [ ] Tested canaries, concurrency, failovers, rollbacks, and stop conditions.
- [ ] Audits/metrics track unexpected allows, unmapped identities, policy drift, and temporary rights.
- [ ] Exceptions hold proper authority approvals, residual risk, deadlines, and privilege-reduction plans.
- [ ] Cutover proceeds only with zero unhandled unauthorized allows in mandatory scope.
- [ ] Removed unneeded legacy roles, secrets, service accounts, routes, listeners, and rights post-transition.
- [ ] Evidence confirms production runs the exact evaluated artifact/policy versions.
- [ ] Review re-triggers defined when schemas, identities, IAM, tenant models, or data flows change.

## Conclusion

**Migrating without privilege expansion** is the capability to preserve **approved authorization boundaries** while changing a legacy system's identities, policies, schemas, data, and topology. The right criterion is not "users can still work" or "role names match," but **every ALLOW decision in the new system is justified by valid business authority for the right principal, action, resource, and context**. Effective-permission inventories, semantic mappings, default deny, negative testing, controlled dual enforcement, time-bounded temporary rights, and production verification work together as reinforcing defenses. Once migration ends, retire leftover legacy privileges, tokens, and routes to genuinely **shrink attack surface and sustain least privilege** rather than carrying security debt into the new architecture.
