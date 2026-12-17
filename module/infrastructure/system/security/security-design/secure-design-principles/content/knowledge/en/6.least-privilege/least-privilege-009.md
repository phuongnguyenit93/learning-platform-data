# Access Review and Permission Revocation

## 1. Are Permissions Granted Yesterday Still Needed Today?

**Least privilege** is not just granting minimal permissions at account creation. Over a system's lifecycle, users switch roles, projects conclude, contractors' contracts expire, services shift responsibilities, and APIs expand. Permissions once justified can become redundant. Without **access review** and **revocation/deprovisioning**, permissions accumulate over time, creating attack paths that no longer serve business goals.

For example: a support engineer is granted permission to export customer data to resolve a one-day incident. After the incident ends, the permission remains, old tokens stay valid, and a background job already queued the export request. Deleting the role from an admin screen may be **insufficient** to terminate actual access in practice. Secure designs must account for **effective permissions**, **sessions**, **tokens**, **service keys**, **policy caches**, and **pending jobs**.

This lesson belongs to the **Least privilege** chapter in module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**. Its goal is applying least privilege alongside **secure defaults, defense in depth, fail securely, defining trust boundaries, and minimizing attack surface**, and evaluating architectural decisions before shipping to production.

After this lesson, learners will be able to:

1. Inventory who or which component holds which permissions, on which resources, and from which grant sources.
2. Organize reviews based on risk, job evidence, and accountable approvers.
3. Distinguish **revoking a permission assignment** from **terminating actual access capability** across every path.
4. Design workflows for role transfers, offboarding, project expirations, security incidents, and emergency access.
5. Test revocation latency and uncover lingering access paths: sessions, tokens, groups, policies, service accounts, and queues.
6. Record decisions, residual risks, and acceptance evidence.

## 2. Viewing Permissions Through Resources and Execution Paths

To revoke accurately, first understand **which actions an identity can perform right now**. A role name is not the full picture.

| Concept | Example | Question to Answer |
| --- | --- | --- |
| **Principal** | Human user, service account, workload, integrated app | Who actually originates requests? |
| **Action** | Read, export, modify, delete, refund, mint token | What impact does the permission allow? |
| **Resource** | Order, tenant, data table, secret, bucket, API | Which exact object does the permission apply to? |
| **Scope** | One customer, one tenant, one environment, specific data fields | Can the permission spill elsewhere? |
| **Condition** | During shift, when assigned case, until expiry date | Do conditions still hold at permission usage time? |
| **Grant path** | Direct assignment, group, role, inheritance, delegation, cloud policy | Where does the permission come from and where must it be removed? |
| **Credential/session** | Web session, access token, refresh token, API key, certificate | Do already-issued artifacts still permit continued use? |
| **Owner** | Business manager, data owner, system owner | Who knows which permissions are still required? |

**Effective permissions** can arrive via multiple paths: direct grants, nested groups, organization roles, parent-organization policies, shared accounts, temporary grants, or service-to-service delegations. You cannot delete one row in a direct-assignment table and claim revocation succeeded.

Example: an employee is removed from the **SupportExporter** role yet remains in the **AnalyticsOperators** group, which holds permission to query the data warehouse across all tenants. Data export functionality can still work through that second path.

Conceptually:

~~~text
Capability to perform action at time T
  = current policy decision
    on identity + action + resource + context
    after evaluating all grant paths, constraints, and deny rules
    together with still-valid session/credential evidence.

Successful revocation
  = no path remains allowing the subject to perform the removed action
    within the committed scope and deadline.
~~~

Policy engines have differing permission-combination rules (conditional grants, explicit denies, rule precedence). Thus this is a **mental model**, not a formula to mechanically add/subtract roles. Verification must use the same semantics as the live system.

### Distinguishing three administrative actions

- **Downgrading permissions:** replacing org-wide access with a few resources, or switching from write to read-only.
- **Revoking specific permissions:** withdrawing one granted action, scope, or relationship; other legitimate permissions can stay.
- **Disabling an identity:** preventing the identity from logging in or running tasks, typically upon departure or suspected compromise. This does not replace revoking externally issued keys, sessions, or access paths.

Clear action naming enables accurate verification: withdrawing **orders.export** need not strip other order-reading rights, yet must terminate every data-export path using that identity.

## 3. Inventorying Permissions and Sources of Truth

A review process has value only if the inventory covers everything. An IAM role table can miss DB accounts, BI tool groups, direct shares in object stores, CI/CD credentials, cloud-provider rights, or secrets copied into processes.

Identify **authoritative sources** for each permission class:

| Scope | Suggested Inventory Source | Commonly Missed Permissions |
| --- | --- | --- |
| Staff identities | HR/IdP and contractor management systems | Transferred employees, unclosed accounts |
| Groups and roles | IdP, IAM, application systems | Nested groups, direct grants outside groups |
| Data | DB grants, row-level policies, file stores, BI | Personal DB accounts, export rights, share links |
| Infrastructure | Cloud IAM, clusters, secrets managers | Inherited roles, workload impersonation, temporary admin |
| Applications | Internal app rights, OAuth grants, API keys | Third-party integrations, active personal tokens |
| Tasks and machines | CI/CD, schedulers, queue consumers, service accounts | Jobs using old credentials, long-lived keys, ownerless workloads |
| Emergency access | Break-glass, rescue accounts | Exceptions lingering after incidents |

Each permission record for review should include at least these fields:

| Field | Purpose |
| --- | --- |
| principal_id, principal_type | Uniquely identifies human/workload |
| resource, action, scope | Expresses concrete execution capability |
| grant_source and grant_path | Traces where to remove rights, including inherited ones |
| business_justification | Whether the business need still exists |
| approver, owner | Someone understanding purpose and accountable for decisions |
| granted_at, expires_at | Grant timestamp and validity limit |
| last_used_at (if verifiable) | Supporting decision data, not sole proof |
| sensitivity, environment | Risk level and where permission applies |
| review_decision, reviewer, timestamp | Review trail and accountability |
| revocation_target, verified_at | Action items required and verification outcome |

**Recently unused permissions do not prove a permission is unneeded.** An emergency recovery right might rarely run yet still be needed under clear procedures. Conversely, frequently used permissions are not automatically appropriate. Reviewers must combine **current assigned duties**, **asset sensitivity**, **usage evidence**, **scope**, and **organizational policy**.

## 4. Choosing Review Cadence Based on Risk and Events

**Periodic reviews** catch accumulated permissions. **Event-driven reviews** react immediately when circumstances shift; the two complement each other.

| Permission Type or Event | Review Trigger | Action |
| --- | --- | --- |
| Production admin, sensitive data export | On org-defined high-risk cycle and immediately on duty change | Resource owner confirms scope, revokes excess |
| Routine read access | Cycle matching sensitivity and internal rules | Verify need and excess permissions |
| New hire onboarding | Before granting permissions | Assign minimal role for position and needed resources |
| Team transfer or duty change | At moment of transfer | Revoke old permissions, then grant approved new ones |
| Departure / contract end | At defined access-termination milestone | Disable identity, sessions, and related access paths |
| Project or integration ends | At project close | Revoke credentials, roles, share links, and machine permissions |
| Compromised account/key detected | Immediately on incident detection per playbook | Block access, revoke sessions/credentials, isolate tasks |
| Emergency elevation | At approved expiry and post-incident | Revoke, inspect behavior, and conduct post-review |

Intervals like "30/90 days" sometimes appear as internal examples, yet **no single number suits every system**. Classify by asset impact, revocation requirements, system availability, and real regulations; record who approves the review cadence.

**Temporary grants** should carry an expiration date from the outset, especially for production access, data exports, elevations, customer support, or emergency accounts. Extensions must be evidenced decisions, not silent indefinite retention simply because nobody objected.

## 5. A Verifiable Access Review Workflow

A clear workflow lets resource owners actually evaluate permissions instead of rubber-stamping "Approve" in bulk:

1. **Scope and snapshot:** choose systems, principals, permissions, environments, sensitivity levels, and timestamp. Must read both effective permissions and grant paths.
2. **Cross-check current duties:** pull trusted data from direct managers, data owners, work tickets, and grant history.
3. **Require accountable decision:** keep, narrow scope, revoke, set expiration, or escalate for investigation. Reviewers must not self-approve their own sensitive permissions if policy requires separation of duties.
4. **Record concrete justification:** which task, duration, and scope the permission serves; avoid vague notes like "needed for work" without resource or action.
5. **Execute changes:** target every valid grant path and active access artifact; assign execution owners.
6. **Verify independently:** re-query effective permissions and run appropriate access tests; check sessions, tokens, credentials, APIs, and background tasks.
7. **Close review cycle:** record outcomes, reviewers, execution/verification timestamps, anomalies, and remediation plans for backlog items.

Sample decisions:

| Situation | Decision | Evidence |
| --- | --- | --- |
| Support agent handles customer A yet can view all tenants | **Downgrade scope** | Keep only assigned cases; verify other cases blocked |
| Employee transferred to another team | **Revoke old permissions**, review new request separately | Manager confirms duties; IAM and app reflect new permissions |
| Service account has no owner and no documented purpose | **Isolate/investigate by risk level** | Find dependencies, confirm impact, and revoke safely |
| Production right still needed for on-call duty | **Keep conditionally** | Owner, scope, expiry, monitoring controls, and approval |
| Data export right granted for a finished task | **Revoke** | Jobs/tokens/keys can no longer run exports |

Never automatically "keep" all permissions when reviewers fail to respond. Define overdue-review policy upfront: remind, escalate authority, temporarily restrict, or revoke by risk level, avoiding both security gaps and unexpected outages.

### Meaningful review differs from checkbox clicking

A superficial review just shows a role name and an approve button. Reviewers cannot tell which data that role covers. Display **sensitive actions**, **actual scope**, **grant paths**, **expirations**, **relevant usage trails**, and **risk levels**; name permissions clearly so reviewers judge accurately.

## 6. Joiner–Mover–Leaver Workflow

Personal permissions shift with staff lifecycle. Connecting HR/IdP to applications cuts manual effort, yet requires watching source data quality and sync failures.

~~~mermaid
flowchart TD
    E[HR or verified change source]
    E --> T{Event type}
    T -->|Joiner| J[Grant minimal role per task]
    T -->|Mover| M[Revoke old scope, evaluate new rights]
    T -->|Leaver / contract end| L[Block identity and revoke access paths]
    J --> V[Reconcile effective permissions]
    M --> V
    L --> V
    V -->|Evidence passes| A[Close task and store audit]
    V -->|Remaining rights / sync error| R[Alert, remediate, re-verify]
~~~

**Joiner:** new accounts do not automatically receive production, data export, or secret rights. Grant by actual role and scope with owner approval; accounts not yet assigned a valid position stay in a safe state.

**Mover:** revoke permissions from old duties on time, then grant approved new permissions. Stacking new rights atop all old rights expands privilege over time. Check old groups, direct grants, app groups, and personal credentials. Where a handoff requires an approved overlap window, bind it with clear duration and scope.

**Leaver:** locking login is just one step. Handle active sessions, refresh tokens, API keys, SSH keys, device access, OAuth grants, secret usability, and app delegations. For offline systems, previously generated share links, or already-downloaded data copies, recognize technical limits of revocation and address them through appropriate processes.

**HR data feeds can lag or err:** an identity should not automatically receive sensitive rights purely from an unverified HR field. Define event effective timestamps, stable identity mapping, duplicate event handling, and rehires returning under new IDs or roles.

## 7. Revocation at Control Plane and Data Plane

A common mistake is reporting "revoked" after updating only authorization management data (**control plane**), while request-handling paths (**data plane**) continue accepting stale credentials or allow decisions.

| Layer to Check | Revocation Step | Risk if Missed |
| --- | --- | --- |
| **Directory/IdP** | Disable account, remove groups, roles, and delegations | User retains login paths or inherited rights |
| **Application/PEP** | Refresh permission decisions; reject invalid sessions | UI blocks access while direct endpoints still respond |
| **Web sessions** | Invalidate server-side sessions, block refresh, require re-auth where needed | Old session cookies still perform actions |
| **Access tokens** | Consider short lifetimes, revocation checks, or suitable invalidation | Unexpired self-contained tokens keep getting accepted |
| **Refresh tokens / OAuth grants** | Revoke refresh tokens and corresponding grants | User can mint fresh access tokens |
| **API keys / certs / SSH keys** | Disable keys, revoke or rotate affected credentials | Scripts and services keep using old keys |
| **Policy cache** | Invalidate cache by subject, resource, scope, version, or epoch | Stale Permit decisions keep applying |
| **DB/IAM/storage** | Withdraw direct and indirect grants, share links, data policies | Direct access paths bypass the API |
| **Background tasks/queues** | Re-check authorization at execution or validate still-valid authz proof | Queued jobs run after rights were withdrawn |
| **Devices / data copies** | Block sync and managed access; enforce data policies | Previously downloaded data cannot always be remotely wiped |

In real systems, **revoking credentials and revoking business permissions differ**: keys shared across systems may require rotation and migration plans; stripping one user's rights should not require rotating global token-signing keys. Pick rightly scoped mechanisms that protect assets without breaking other legitimate users.

### Self-contained tokens and revocation lag

A self-contained signed token (e.g., JWT) can be verified locally until expiry without querying the IdP. If roles are embedded in the token, **removing a role in the IdP may not affect already-issued tokens immediately**. Options to consider:

- **Short-lived access tokens** and revocable refresh tokens, within an accepted stale-permission window.
- **Introspection or session status checks** at enforcement points for operations needing near-immediate revocation.
- **Permission version / revocation epoch** checked against a trusted source; older tokens or sessions fail validation.
- **Time-bounded revocation lists** or appropriate push invalidation, accounting for sync behavior and failures when the list source is unavailable.

Regardless of choice, network, cache, and clock lag exist. Designs must publish an **effective revocation SLA** for critical permission tiers rather than promising "instant revocation" while using long-lived tokens. If revocation verification fails, sensitive operations need a **fail-secure** path instead of defaulting to stale allow decisions.

## 8. Revocation Must Be a Stateful Process

Never treat one successful grant-deletion call as completion of all steps. The workflow must tolerate sync failures, retries, duplicate events, and unavailable subsystems.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Approved: Verify authority and request
    Approved --> Revoking: Block at source and dispatch revoke commands
    Revoking --> Verifying: Subsystems respond
    Verifying --> Completed: Effective permissions blocked per criteria
    Verifying --> Remediation: Remaining path or missing evidence
    Remediation --> Revoking: Fix error, sync, and retry
    Completed --> [*]
~~~

Separate **request timestamp**, **source-block timestamp**, **subsystem-applied timestamp**, and **verified-success timestamp**. If one subsystem fails to respond, status must stay "unverified" or "needs remediation"; never mark complete automatically.

Workflows can use **idempotent operations**: sending the same revocation repeatedly must not re-grant permissions or destroy unrelated resources. For concurrent requests (e.g., revoke and re-grant arriving together), use ordering rules or state version checks so stale events cannot restore rights after revocation.

For accounts suspected of compromise, **immediate entry-point blocking** may be needed while slower grant-cleanup steps finish. Early blocking shrinks exposure yet still requires completing independent grant and credential cleanup.

## 9. Defining and Measuring Effective Revocation Time

"Clicked revoke" and "revoked permissions can no longer be used" are two different milestones. If sensitive access must terminate within a defined window, design that requirement in from the start.

Example milestones to log:

| Milestone | Symbol | Meaning |
| --- | --- | --- |
| Revocation-triggering event confirmed | T0 | Offboarding effective, duty lost, account compromise detected |
| Revocation command received and authenticated | T1 | System registers authoritative request |
| Primary permission source updated | T2 | Group, policy, or session state updated at source |
| Enforcement points apply update | T3 | Affected APIs, caches, sessions, DB, and workloads receive update |
| Unauthorized access verified blocked | T4 | Evidence confirms status no longer permits access |

The key latency is typically **T4 − T0** for revocation events with a clear effective time; also track T2 − T1 and T3 − T2 to isolate bottlenecks. Another system might measure from valid request receipt; state the exact definition when measuring.

Do not apply one target time to all permissions. Production admin, refunds, or sensitive exports may need tighter revocation targets than reading low-sensitivity docs. Targets depend on threat risk, token limits, cache updates, protocols, and operations; they require **accountable owner approval**, testing, and observability.

**Risk window analysis example:** if an access token has a maximum 15-minute lifetime, with no revocation check, no invalidation mechanism, and services always accept unexpired tokens, removing a role in the IdP may fail to block already-issued tokens for the remaining window. The 15-minute number here is purely illustrative; real targets must match system security requirements. Never label this workflow "instant revocation".

For **Permit caches**, cache keys must include all authorization-relevant factors (subject, action, resource, tenant, policy version, and relevant attributes). Revoking permissions must invalidate or expire matching decisions. If cache validity cannot be confirmed, sensitive operations must re-verify or deny per **fail secure**.

## 10. Technical Example: Checking Current Permissions at Execution Time

An order management app uses roles to mark support staff able to process refunds. Yet actual permission also depends on tenant, assigned cases, order status, monetary limits, and whether the agent's permissions were just revoked.

~~~python
# Conceptual pseudocode, not a complete production API/SDK.

def can_refund(actor, order, amount, authorization_service):
    if actor is None or not actor.authenticated:
        return False
    if order is None or actor.tenant_id is None:
        return False
    if actor.tenant_id != order.tenant_id or amount <= 0:
        return False

    try:
        # Must evaluate against currently active permission state.
        # Decision service also checks disabled accounts,
        # grant paths, expirations, assignments, and revocations.
        decision = authorization_service.evaluate_current(
            subject_id=actor.id,
            action="orders.refund",
            resource_id=order.id,
            context={
                "tenant_id": order.tenant_id,
                "amount": amount,
                "order_status": order.status,
            },
        )
    except (TimeoutError, ConnectionError, ValueError):
        # Never infer permission when the policy system errors.
        return False

    return decision == "Permit"


def refund_handler(request, order_id, amount):
    actor = authenticate_request(request)
    order = repository.load_trusted_order(order_id)
    if not can_refund(actor, order, amount, authz_service):
        return error_response_without_exposing_sensitive_data()

    # Execution layer must uphold invariants under concurrent changes:
    # consistency, state conditions, duplicate protection, and never
    # issuing payment commands if permissions are no longer valid per chosen model.
    return execute_refund_with_transactional_checks(order_id, amount, actor.id)
~~~

Only a **valid Permit reflecting current state** may authorize the task. Permissions embedded in old tokens or stale caches cannot prove access remains valid. Real implementations also need policy-source authentication, DB authorization controls, proper error types, and transactional guarantees.

### Avoid checking upfront then acting on stale permissions

In update flows, **time-of-check/time-of-use (TOCTOU)** can occur: the app checks permissions, permissions are revoked or the resource changes state, and then the app writes data. Clearly define decision validity timestamps, consistency levels, and operation guards.

Risk-aligned techniques:

- Enforce permission and resource conditions inside the **same transaction** or use conditional/version checks where possible.
- For async tasks, verify permissions **at job consumption time** or rely only on authorization proofs with explicitly bounded scope, expiry, and revocation rules.
- Where duplicates can happen, use idempotency keys and state-transition rules to avoid repeated side effects.
- For high-sensitivity actions, ensure execution points detect revocation within the committed SLA.

Requiring "revocation to take effect mid-flight inside an executing transaction" is a separate requirement that must be designed and verified; never assume distributed systems can halt an already-completed operation. Specify handling for in-flight transactions and compensating actions if business rules require.

## 11. Workload, Integration, and Emergency Access Permissions

Access reviews must not focus solely on human staff. **Machine identities** can retain rights for years because they lack natural employee offboarding events.

### Workloads and service accounts

Every workload needs **its own identity, owner, environment, resource scope, purpose, and lifecycle**. Limit shared accounts because it becomes unclear which service still needs access and rotating secrets breaks all consumers.

When a service retires or changes purpose:

1. Identify all processes, deployments, cron jobs, pipelines, and integrations still using the identity.
2. Document IAM roles, DB grants, secret-read permissions, OAuth grants, API keys, certificates, and partner accounts.
3. Identify replacement paths if workloads still depend on it; roll out scoped migration access.
4. Revoke unneeded roles/keys/grants, disable sessions or related access artifacts.
5. Verify from the old workload's perspective: sensitive actions fail while valid new workloads keep working.

Do not simply **rotate keys** while keeping overly broad scopes intact. Rotation addresses credential lifecycle; access reviews must address **allowed actions** and **allowed resources** too.

### Third-party integrations and delegations

A third-party app may hold an OAuth grant reading user data. When a contract ends, withdraw consent/grants, revoke refresh tokens or credentials, block API keys, inspect webhook subscriptions, and close data-sharing pipes. Stopping new access does not always delete data the third party already received; governance of previously transferred data must be handled separately.

### Just-in-time access and emergency access

**JIT (just-in-time access)** reduces how long high rights are held: granted only on valid request, within approved scope and duration, then auto-revoked. It fits production admin or incident handling when paired with monitoring.

**Break-glass** is a pre-designed emergency access mechanism. It requires an accountable owner, strong authentication, minimal scope, explicit purpose, time bounds, audit logs, and post-use review. A shared emergency account lacking individual attribution or a system-wide authorization bypass switch can pose greater risk than the incident itself.

## 12. Testing Permissions After Review and Revocation

Tests must traverse **real access paths**, rather than just asserting a permission record was deleted. A `403` response is insufficient if the system already emitted events or altered data before checking permissions.

| Case ID | Scenario | Must Verify |
| --- | --- | --- |
| R01 | Valid user with right role and scope | Exact permitted operation succeeds; returns only permitted data |
| R02 | Direct permission removed from user | Cannot perform revoked action |
| R03 | Role removed while group still grants same right | Detects effective permission remains; never closes status as "revoked" |
| R04 | User transfers to another tenant/team | Old data/duty access blocked; new rights match approval |
| R05 | User disabled while web session remains open | Session can no longer run operations beyond revocation SLA |
| R06 | Refresh token revoked | Cannot mint new access tokens via revoked refresh grant |
| R07 | Unexpired self-contained access token | Behavior matches published revocation mechanism and lag; never claim instant revocation if unsupported |
| R08 | Cache holds stale Permit | Revoked permission rejected past approved validity limit |
| R09 | Revocation checked while authz service times out | Sensitive action never defaults to open due to missing info |
| R10 | Job queued before permission revoked | Permission or authz proof re-evaluated per design prior to execution |
| R11 | Offboarded integration's API key | Cannot call protected APIs; cannot self-recreate access from old grants |
| R12 | Service account retains direct DB rights after API role removed | Detects lingering direct path, fixes it, and re-tests |
| R13 | JIT permission expires | Elevated rights stop working |
| R14 | Break-glass ends | Emergency session/credentials and scope closed; complete audit |
| R15 | "Re-grant" and "revoke" events arrive out of order | Stale event never unintentionally restores rights; version/ordering enforced |
| R16 | Subsystem fails to respond to revoke command | Status stays incomplete, alerts fire, retry/remediation runs |
| R17 | New user with no role | Zero sensitive permissions by default |
| R18 | Review based on last-used timestamp with unknown owner | Never auto-approved; escalated per risk process |

For verification, combine **effective-permission inspection tools** with **test calls from the revoked identity** in an authorized environment. In refund flows, check ledgers, order states, queues, and third-party calls; in export flows, confirm no export files or share links are created.

Store test results with timestamp, config/policy version, test identity, action, resource, expected decision, observed decision, and business side effects. Never store real tokens or secrets in reports.

## 13. Practice Exercise: Proper Downgrading and Revocation on an Order Platform

### Context

A multi-tenant e-commerce system has:

- Employee **Minh**, previously in `SupportExport` to help export orders, now transferred to warehouse operations.
- The `SupportExport` role was removed in the app, yet Minh remains in `AnalyticsOperators`, which can query aggregate data and sometimes access order details.
- Minh still holds an active login session and a self-contained access token issued prior to the transfer.
- A data-export job queued yesterday has not run yet.
- Integration **LegacyReporting** uses a long-lived API key; its project has ended.
- An on-call engineer received temporary admin access during yesterday's incident and has not been reviewed post-incident.

Operations claims "removing `SupportExport` finishes it" because the dashboard shows the user no longer holds that role.

### Tasks

1. **Map effective permissions:** list principals, actions, resources, tenants, grant paths, and credentials/sessions. Highlight rights coming from nested groups or other systems.
2. **Build a review decision table:** for each permission, record current job need, resource owner, keep/downgrade/revoke decision, and reason.
3. **Design the mover event:** describe the order of revoking Support rights and granting warehouse rights, plus handling if the two sync events drift in timing.
4. **Design effective revocation:** address sessions, access tokens, refresh tokens, Permit caches, `AnalyticsOperators`, queued jobs, `LegacyReporting` API key, and overdue JIT rights.
5. **Choose revocation bounds:** distinguish normal order viewing from sensitive data export; specify how to measure and verify revocation latency.
6. **Handle failure modes:** a subsystem temporarily disconnects; define tracking states, retry logic, and early PEP blocking.
7. **Design at least eight test cases**, covering valid rights, revoked role, group retaining rights, old session, unexpired token, queued job, old API key, and authz source outage.
8. **Write an Architecture Decision Record** including latency, availability, sync mechanism, residual privileges, and pre-deployment evidence trade-offs.

### Sample assessment table

| Principal / Permission | Proposed Decision | Post-Action Verification |
| --- | --- | --- |
| Minh / SupportExport | Revoke | No export access via direct API or UI |
| Minh / AnalyticsOperators | Review scope, remove detail-read path if unneeded | Cannot read order details outside new role |
| Minh / old sessions and tokens | Apply invalidation mechanism per revocation SLA | Cannot use old artifacts to call revoked actions |
| Queued export job | Re-check permissions at execution or verify valid proof per policy | Produces no unauthorized export file |
| LegacyReporting / API key | Revoke key and integration permissions | Requests with old key denied |
| Overdue JIT admin rights | Revoke and run post-use audit | Cannot run admin actions via old path |

**Pass criteria:** learners must prove all **grant paths** are removed or narrowed as required, all **old usage paths** are invalidated within committed limits, and no jobs or integrations still use revoked permissions. Retained permissions have clear owners, purposes, scopes, and expirations.

## 14. Architecture Decision Record (ADR) Template

~~~text
ADR-SEC-REVOCATION-01 — Data export access review and revocation

Context:
  Permissions originate from app roles, IAM groups, tokens, caches, and async jobs.
Assets:
  Order data and customer data per tenant.
Trust boundaries:
  IdP -> API/PEP -> PDP -> DB / export store / job processor.
Threat:
  Role removed yet stale Permits, old tokens, other groups, or queued jobs persist.
Decision:
  Review periodically by risk and immediately upon user role change.
  Revoke across all grant paths, sessions, credentials, and related tasks.
  Enforcement points evaluate currently active rights within committed SLA.
  For data export jobs, re-check permissions at execution time.
  Verify effective permissions and test access after synchronization.
Trade-offs:
  Higher authz-source call cost and multi-system revocation complexity.
Residual risks:
  Cache/event propagation delay; already-downloaded data cannot be
  guaranteed revoked; in-flight operations require dedicated policy.
Evidence:
  Before/after effective-permission reports, role/group/token/job tests,
  revoke step logs, effective timestamps, and data-owner sign-off.
Owners:
  IAM team, data owners, app owners, and system operations.
Release gate:
  Unauthorized access tests pass and revocation latency meets requirements.
~~~

A template has value only when quantitative targets, permission sources, verification steps, and approvers are filled in for the real system. A "revocation succeeded" status alone is insufficient without effective-permission check results.

## 15. Pre-Deployment and Operations Checklist

- [ ] Every principal, including humans and workloads, has an owner, documented purpose, and scope.
- [ ] Permission inventory covers direct grants, groups, inherited roles, delegations, and direct data access paths.
- [ ] Reviewers see exact actions/resources and evidence of current business need.
- [ ] Sensitive permissions have expirations, review triggers, and approved extension workflows.
- [ ] Joiner–mover–leaver events synchronize with effective permission states.
- [ ] Revocation workflows cover sessions, access/refresh tokens, OAuth grants, API keys, secrets, SSH keys, and caches per permission tier.
- [ ] Queued or running tasks have explicit authorization and revocation rules.
- [ ] No secondary group or auxiliary account re-grants permissions after the primary role is removed.
- [ ] Every enforcement point denies sensitive operations when current valid allow evidence is missing.
- [ ] Duplicate, out-of-order events, retries, and subsystem failures are handled without marking revocation complete unverified.
- [ ] Published revocation time bounds are monitored and tested for critical permissions.
- [ ] Real side effects are checked: DB, export files, queues, payment systems, and direct APIs.
- [ ] Break-glass/JIT access has scope, expiry, audit trail, and post-use revocation.
- [ ] Backlog permissions, ownerless accounts, and exceptions have remediation owners.
- [ ] ADR records residual risks, trade-offs, and accepted pre-deployment evidence.

## 16. Self-Check Questions

1. Why does deleting one role from an account not prove permissions were revoked if nested groups or direct DB grants exist?
2. Which permissions should be event-reviewed immediately when a user changes duties instead of waiting for periodic cycles?
3. An account is disabled in the IdP, yet self-contained access tokens remain valid. Which design options shorten actual revocation time?
4. What is the difference between revoking a refresh token and blocking already-issued access tokens?
5. A data export job was queued while the user held permissions, yet runs after permissions were withdrawn. What must be considered at execution time?
6. Why is "revoke API returned 200" insufficient to close a revocation request?
7. How can you verify permissions were withdrawn without exposing sensitive data in logs or test reports?
8. Why should rarely used permissions not automatically be deleted immediately, and frequently used permissions not automatically be kept?
9. If the authorization system times out after a revocation request was created, how should the PEP handle sensitive operations?
10. What risks persist even after revoking all system access—such as downloaded data copies or in-flight transactions?

**Takeaway:** **Least privilege is a continuous process.** Reviews uncover permissions no longer appropriate; revocation completes only when all paths using old permissions are blocked within designed time limits and scope. Tie every permission to a resource, task, accountable owner, and verification evidence, while keeping **deny when permissions cannot be verified**.
