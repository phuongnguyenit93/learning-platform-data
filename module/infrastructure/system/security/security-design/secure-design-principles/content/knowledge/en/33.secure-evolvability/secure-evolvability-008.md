# Properly Deprecating Security Controls

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **deprecate**, **disable**, **retire**, and **remove** for a security control; explain why turning off a configuration does not equal completing a replacement.
2. Inventory the scope, dependencies, threat model, and safety guarantees an old control provides—including undocumented side benefits.
3. Design a transition path to a replacement control upholding least privilege, fail-safe defaults, defense in depth, and explicit trust boundaries.
4. Plan a phased transition with entry/exit criteria, telemetry, failure-mode tests, time-bound exceptions, and halt mechanisms.
5. Determine when rollback is safe, when deny policies must stay active, and what evidence justifies removing the old control from the system.

## 1. Why Is Retiring a Security Control an Architectural Change?

An internal system originally protected an API using an allowed IP address list (`IP allowlist`). After migrating workloads to Kubernetes and adding service-identity authentication via mTLS, engineering wants to delete the allowlist to cut maintenance overhead. They verify new service requests succeed, delete the old firewall rules, and finish deploying.

Two weeks later, an unmigrated batch tool still calls the API through a legacy proxy; the proxy rule still permits the legacy route or skips identity checks. The team deleted a network-layer barrier before proving **every access path** was enforced at the identity layer.

This demonstrates the core point: **a security control is part of a set of safety assumptions**, not merely an on/off toggle. Replacing it must preserve required protective properties along every affected path—including error paths, legacy paths, background tasks, and partner integrations.

In the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module, control deprecation is a **secure evolvability** problem: evolving architecture while preserving least privilege, fail-safe defaults, defense in depth, fail-secure error handling, trust boundaries, and the smallest viable attack surface.

### 1.1. Terms Not to Conflate

| Term | Meaning in Control Lifecycle | Example |
| --- | --- | --- |
| **Deprecated** | Announced as phased out for new designs; carries a timeline and migration path | Stop issuing new long-lived API keys; require new workloads to use short-lived identities |
| **Disabled** | Mechanism still exists yet is temporarily inactive in some scope | Disable a check suite's feature flag in a test environment |
| **Retired** | Control formally ends its protective role after meeting verified criteria | A workload group no longer relies on the IP allowlist |
| **Removed** | Delete related code, configs, permissions, routes, secrets, or infrastructure | Remove legacy auth code path, revoke old keys, and delete unused listeners |
| **Compensating control** | Alternative control reducing risk while the old protection goal is not yet fully met | Network restrictions and short access windows while migrating to mTLS |

A control may be **marked deprecated while still actively enforcing** to protect legacy clients. Conversely, being disabled does not prove it is safe to remove. Deleting code while leaving old secrets, network ports, or IAM permissions behind is also not a complete removal.

### 1.2. When Is Deprecation Needed?

Common drivers include:

- Algorithms or protocols no longer meet required security levels (e.g., retiring an outdated TLS version per policy).
- A control is hard to operate, error-prone to configure, relies on broad privileges, or defaults unsafely.
- Architecture shifts: moving from static network perimeters to workload identity, static secrets to short-lived credentials, or gateway checks to resource-level policies.
- Controls overlap, conflict with newer protections, or no longer guard any valid access path.
- Product requirements, security obligations, or threat profiles evolved, demanding better auditability and maintainability.

Deprecation aims to **reduce future risk without introducing unintended new risks**. "Nobody seems to use it" is a hypothesis to test with telemetry and architectural analysis, never hard proof.

## 2. Inventory the Old Control Before Touching Configs

### 2.1. Ownership and Protection-Purpose Record

Each control needs a minimum record:

| Field | Questions That Must Be Answered |
| --- | --- |
| `control_id` and owner | Which control is it, and which team owns it? |
| Protection purpose | Which threats does it stop, and which assets/data flows does it guard? |
| Enforcement scope | Which apps, environments, regions, APIs, service accounts, clients, and tenants? |
| Enforcement point | Does it run at WAF, gateway, mesh, application, database, or endpoint? |
| Active policy | What are allow/deny conditions, defaults, and exceptions? |
| Dependents | Which clients, batches, webhooks, devices, SDKs, third parties, or support tools rely on it? |
| Usage evidence | Which audits, logs, metrics, config inventories, and tests prove actual scope? |
| Criticality | How does losing this control impact security, integrity, availability, and forensics? |
| Related obligations | Contractual commitments, internal policies, standards, or compliance duties to assess? |
| Replacement and cutoff | Which control takes over, and what criteria gate each phase? |

Avoid looking solely at the old control's own dashboard. A control may block traffic **before** requests reach the app, so application logs never show those blocks. In multi-layered architectures, cross-reference firewalls/gateways, service meshes, apps, IAM, and independent audit logs.

### 2.2. Map Paths and Trust Boundaries

```mermaid
flowchart LR
    C["Client / partner / batch"] --> E["Edge / firewall"]
    E --> G["API gateway"]
    G --> M["Service mesh"]
    M --> A["Business service"]
    A --> D[("Data store")]

    E -. "Legacy network rules" .-> G
    M -. "New mTLS / workload identity" .-> A
    A -. "Resource authorization" .-> D
    G --> Q["Audit / telemetry"]
    A --> Q
```

Mark primary paths, exception paths, retries, fallbacks, and admin paths. For every edge, answer:

1. Who initiates the request, and where is identity verified?
2. Who authorizes resource access, under which policy and context?
3. If one control fails, which other controls remain genuinely active?
4. Do any paths bypass the intended enforcement point (direct service access, admin endpoints, proxies, webhooks, background tasks)?
5. Which signals distinguish an **unmigrated path** from a **migrated-but-failing path**?

A service protected by mesh mTLS yet exposing a direct internal debug port still harbors an attack path. Review the entire surface, not just the main route.

## 3. Define Security Guarantees That Must Remain Intact

### 3.1. From Controls to Security Invariants

A control is an implementation; a **security invariant** is a mandatory truth. For example:

> Only workloads authenticated and authorized for order processing may call the order-status write API across all production environments and supported access paths.

This invariant does not depend exclusively on IP allowlists or mTLS. When swapping controls, verify the protective outcome rather than matching technology names.

Common invariant categories:

- **Authentication:** caller identity cannot be self-asserted; credentials are verified and revocable.
- **Authorization:** least privilege by principal, action, resource, condition, and tenant; default deny at appropriate boundaries.
- **Confidentiality:** data and secrets reach authorized recipients only; transport meets required protection levels.
- **Integrity:** mutations verify source and permissions; data is protected from invalid tampering.
- **Availability:** failures in the new control never cause deadlocks or budget-breaching outages; safe fallback plans exist.
- **Accountability:** allow/deny decisions and privileged actions retain verifiable audit trails.
- **Isolation:** a compromised or failing tenant, environment, or service never grants access to another scope.

### 3.2. Change-Based Risk Analysis

| Scenario | What Was the Old Control Doing? | What Must the New Control Prove? |
| --- | --- | --- |
| External clients connect directly | Firewall filtered by source network | Edge boundary remains clear; clients carry valid identity and permissions |
| Workload compromised | IP allowlist might miss lateral movement inside allowed subnet | Short-lived identity, narrow policy, anomaly detection, and revocation |
| Token/credential leaked | May previously have been network-bound | Replay protection where needed, short TTLs, revocation, no log leaks |
| Un-updated helper service | Legacy flow may rely on old control | Identify via owner and migrate or issue time-bound exception |
| Policy service outage | Old control still constrained ingress | Authn/authz failures must not widen permissions |
| Partner un-upgraded | Old control shielded shared endpoint | Contract migration schedule or isolated compatibility gateway |

Tailor analysis to assets and environments. Not every old control is weak; keeping an independent defensive layer after deploying a new one can add value. However, an unmaintained redundant layer creates operational risk and false assumptions about coverage.

### 3.3. Avoid Gaps During Replacement

The greatest danger is a window where **the old control stopped enforcing before the new control covered everything**. Typically, confirm the replacement enforces across the target scope prior to removing the legacy layer.

```text
Before transition:
  Request -> [Old control] -> [Application]

During transition:
  Request -> [Old control] -> [New control] -> [Application]
             (defense)        (under validation)

Once criteria pass:
  Request -> [New control] -> [Application]
```

This diagram is simplified. Chaining two controls can change semantics, cost, latency, and availability; test both **allow paths** and **deny paths**. When a new control runs only in shadow mode, it provides zero active protection.

## 4. Deprecation Lifecycle with Clear Gates

```mermaid
stateDiagram-v2
    [*] --> Inventoried
    Inventoried --> Planned: Owner, invariants, and risk assessment ready
    Planned --> Parallel: Replacement ready with plan
    Parallel --> Enforced: Canary and tests pass
    Enforced --> Deprecated: New scope defaults to replacement
    Deprecated --> Retired: Zero dependent clients + sufficient evidence
    Retired --> Removed: Delete code/config/credentials and verify
    Parallel --> Paused: Discrepancy detected
    Enforced --> Paused: Discrepancy detected
    Paused --> Parallel: Fix and retry
    Removed --> [*]
```

State names serve as a reference model. An organization may announce deprecation earlier; what matters is that **each gate has explicit criteria and accountable owners**.

| Phase | Required Output | Transition Gate |
| --- | --- | --- |
| **Inventory** | Path map, clients, owners, active configs, logs, and risks | No primary paths remain unidentified |
| **Plan** | Replacement, invariants, metrics, deadlines, exceptions, and runbook | Security review and ops agree on criteria |
| **Parallel / shadow** | New control runs alongside or evaluates silently; compare decisions | Divergences explained; no unresolved critical errors |
| **Enforce/canary** | Enable enforcement for small safe-to-revert cohort | Allow/deny tests and SLOs pass |
| **Deprecated** | Stop onboarding onto old path; drive scheduled migration | Every client and exception has an owner and cutoff date |
| **Retire** | Confirm no required dependencies remain; approve removal | Long enough observation window and emergency plan ready |
| **Remove** | Revoke legacy permissions, secrets, configs, code, and docs | Re-verify no legacy access paths still work |

**Never treat "target date passed" as the sole criterion to remove.** Schedules drive completion; security relies on real evidence.

## 5. Choosing a Control Replacement Strategy

### 5.1. Dual Enforcement, Shadow, and Progressive Enforcement

| Strategy | Mechanism | Best When | Caveats |
| --- | --- | --- | --- |
| **Dual enforcement** | Both controls evaluate; allow only when policy criteria pass | Must retain old guard while validating new one | Risk of false denies, extra latency, or new dependencies |
| **Shadow evaluation** | New control evaluates and logs without blocking | Measuring decision drift prior to enforcement | Shadow provides **zero real protection**; protect evaluation data |
| **Canary** | Only a subset of clients/workloads uses the new policy | Impact can be segmented and measured | Pick diverse cohorts; maintain clear shutoff/bounds |
| **Strangler migration** | Shift endpoints, clients, or flows gradually from old to new | Multi-party dependent systems | Tightly govern transition routes and remaining legacy paths |
| **Hard cutoff** | Stop supporting a protocol/credential at a fixed instant | Urgent risk, mandatory security mandate, or mutual incompatibility | Requires communication, outage planning, and executive sign-off |

Never pick a strategy based on preference alone. Dual enforcement works well for authorization, yet may be impossible for incompatible encryption protocols on one connection. When hard cutoffs are required, state outage risks explicitly and avoid insecure fallbacks.

### 5.2. Watch Allow and Deny Ordering

When old and new controls run together:

- Under **deny if either layer denies**, protection is stricter, requiring false-deny handling and recovery paths.
- Under **allow if either layer allows**, the old control risks keeping open paths the replacement intends to block.
- Under **shadow**, new-control outcomes are comparison data only—never claim they blocked threats.
- Under policies with exceptions, clarify precedence, subjects, scopes, resources, and how policy versions apply.

Seeing "both systems have the same allow rate" does not prove safety: two rules can allow identical percentages on completely different resources. Compare on **(principal, action, resource, context)** tuples using negative and boundary test cases.

### 5.3. Fail-Safe Defaults When the Replacement Fails

Suppose the new policy service stops responding. For APIs modifying permissions or critical data, allowing all requests to "preserve uptime" creates a severe vulnerability. Pre-define **fail closed** behavior or controlled degraded operation.

Conversely, failing closed across the entire product because an unrelated secondary flow broke causes unnecessary outages. Draw boundaries precisely: **deny actions lacking verified authorization**, while independent actions follow their own policies.

## 6. End-to-End Example: Replacing IP Allowlists with Workload Identity

### 6.1. Before and After Architecture

**Before:** an internal API allowed requests from configured source networks; service A, batch B, and webhook C had routes. Caller identity relied largely on source IP; the app layer checked data permissions when properly built.

**Target:** only valid workloads with verified identity (e.g., mTLS certificates or workload identities from the right trust domain) may invoke specific methods and resources. Policies attach at non-bypassable enforcement points.

Desired invariants:

1. Clients lacking verified identity are denied.
2. Authenticated workloads lacking action/resource permission are still denied.
3. All internal endpoints, debug/admin ports, batches, and third-party routes are governed or isolated.
4. Never default to allow when the mesh, CA, policy engine, or identity lookup fails.
5. Audits capture principal, action, resource class, decision, and policy version without logging secrets.

### 6.2. Illustrative Policy Definition (Not Product-Specific Syntax)

```yaml
# Illustrative policy for discussion, not exact syntax for any specific engine.
policy_id: order-write-workload-v2
effect: allow
principals:
  - spiffe://prod.example.invalid/ns/orders/sa/payment-worker
actions:
  - orders:update-payment-status
resource_scope:
  service: order-api
  environment: prod
conditions:
  workload_identity_verified: true
  tenant_boundary_enforced: true
default_decision: deny
audit:
  include: [principal_id, action, resource_class, decision, policy_version]
  exclude: [access_token, credential, request_body]
```

`default_decision: deny` is an architectural requirement; production also needs proof the policy binds at the right enforcement point with no side doors. Service identity alone does not grant access across all tenants; resource-level authorization must still execute.

### 6.3. Illustrative Roadmap

1. **Inventory:** trace paths from A, B, and C; verify which proxies, ingresses, jobs, and network rules are actually used.
2. **Issue identities:** provision short-lived identities and appropriate TLS channels for organization-controlled workloads. For partners lacking mTLS, deploy an appropriate gateway rather than indefinite exceptions.
3. **Shadow:** feed the new policy full principal and resource context; compare allow/deny against expectations and investigate drift without treating shadow as blocking.
4. **Dual enforcement:** for cohort A, require both network boundary and identity/policy checks; test unauthorized requests.
5. **Expand:** migrate B and C by owner with schedules and guides. Track both missing-identity errors and business errors.
6. **Close legacy paths:** reject new clients lacking identity; retire exceptions one by one per exit gates.
7. **Retire and remove:** once no path needs the old allowlist, remove redundant rules, secrets, and proxy routes; retest direct access, debug routes, and batch jobs.

Keeping firewalls/network segmentation as an independent defense-in-depth layer can still be smart. Deprecating **dynamic IP-based allowlists** does not mean deleting all network segmentation.

### 6.4. Transition State Control Pseudocode

```text
function authorize_order_update(request):
    identity = verify_workload_identity(request.channel)
    if identity.invalid:
        return DENY

    resource = load_authorized_resource_context(request.order_id)
    decision = evaluate_new_policy(
        identity.principal,
        "orders:update-payment-status",
        resource
    )
    if decision != ALLOW:
        audit_decision(identity.principal, "deny", policy_version)
        return DENY

    # Dual phase: must still satisfy legacy layer at its enforcement point.
    if rollout_state == "dual":
        if not legacy_network_control_satisfied(request.connection):
            return DENY

    # rollout_state comes from trusted server/config, never the client.
    require_tenant_and_business_invariants(request, resource)
    return ALLOW
```

This pseudocode shows check ordering only. In real systems, enforce prior to side effects and avoid races where resource permissions shift between check and update. Audits must never log credentials or sensitive data. Never let clients control `rollout_state` via headers or queries.

## 7. Phased Rollout and Measuring What Matters

### 7.1. Selecting Safe Cohorts

Rollouts should segment by **service, environment, region, or defined client group** with owners and reversible blast radius. Avoid random 1% per-request sampling when decisions must remain consistent across sessions, resources, or tenants. Migrating per workload prevents one caller from getting conflicting outcomes on consecutive calls.

Test in representative staging environments with realistic behavior before production; isolate and protect test data accordingly.

### 7.2. Security and Operational Metrics

| Category | Example Indicators | Interpret Carefully |
| --- | --- | --- |
| **Replacement coverage** | Share of known-path requests passing through new enforcement | Does not prove unknown paths are protected |
| **Legacy dependency** | Unmigrated clients, hits to legacy routes, last-seen timestamps | "0 requests today" does not prove monthly batch jobs stopped using it |
| **Decision quality** | Allow/deny diffs, policy mismatches, verified false denies | Do not optimize allow rates alone; verify true denies |
| **Responsiveness** | Auth latency p95/p99, error rates, timeouts, failed connections | Rising denials can mean tighter valid policy or migration bugs |
| **Integrity** | Requests lacking identity reaching business handlers | Must trend to zero; verify directly |
| **Investigatability** | Share of decisions with proper principal/policy version and audit | Audits can drop on pipeline faults; track event loss |
| **Exceptions** | Active waivers, remaining TTL, owners, and justifications | Growing exception lists signal stalled migration |

Never use "zero 5xx errors" alone as a pass gate. An overly permissive policy runs smoothly while leaving a vulnerability wide open.

### 7.3. Pre-Retirement Acceptance Gate

Express criteria in testable form:

```text
RETIRE_GATE(control_id):
  1. Replacement enforces across all confirmed in-scope paths.
  2. Valid-allow and unauthorized-deny tests both PASS.
  3. Zero legacy clients remain without an owner and shutdown plan.
  4. Observation window covers full operational cycles, including rare batches.
  5. Zero expired exceptions or unresolved policy bypasses remain.
  6. Audits/telemetry prove decisions and enforcement health.
  7. Operations owners and security reviewers accept residual risk.
  8. Incident runbook and post-removal closure plan exist.

  If any mandatory criterion fails: DO NOT RETIRE.
```

This checklist guides decisions; percentages, window lengths, error budgets, and approvers must fit organizational risk tolerances.

## 8. Rollbacks and Emergency Changes Must Stay Safe

### 8.1. "Re-Enabling the Old Control" Is Not Always a Safe Rollback

Suppose you are replacing a weak cipher or password-only login with stronger authentication. If the replacement errors out, turning the weak protocol back on can reopen a known vulnerability. Therefore, **rollbacks must weigh availability and security together**, never assuming older states are safe defaults.

Illustrative decision table:

| Incident | Preferred Response | What Never to Do |
| --- | --- | --- |
| New control breaks canary cohort; old layer still protects adequately | Halt expansion, revert cohort to old path within approved bounds, fix and retry | Allow requests to bypass both layers |
| New policy engine stops responding | Fail closed for privileged actions; use degraded mode or tested fallback | Add "allow all on timeout" |
| Legacy protocol already deemed critically insecure | Keep blocking insecure access; use safe recovery or alternate secure channel | Re-enable weak protocol across all of production |
| Partner client misses migration deadline | Isolate compatibility zone, restrict scope/permissions, time-box if risk accepted | Permanent, unowned, unmonitored exceptions |
| Removal leaves unused routes/certificates behind | Close routes, revoke secrets, test for lingering backdoors | Assume deleting source code removes all exposure |

### 8.2. Rollout Stop Conditions

Before each expansion step, define automatic or manual **halt triggers**, such as:

- Any unauthenticated request succeeds on a protected endpoint.
- Unexplained policy divergence appears on privileged actions or cross-tenant resources.
- False-deny rates, auth timeouts, or latencies breach SLO limits.
- Security decision audits drop or enforcement status becomes unknown.
- An unexpected bypass fallback path activates.
- A new security incident directly affects the migration strategy.

When halting, run the playbook: contain cohort, restore a **proven-safe state**, contact owners/security, preserve audits, and investigate before resuming. Never invent unreviewed manual bypasses under uptime pressure.

### 8.3. Feature Flags Can Be Part of the Attack Surface

Protect enforcement feature flags as security configuration: narrow write permissions, approved/audited edits, versioning, reversibility, and fail-safe defaults when config stores fail. Never take flag inputs from client-controlled sources; never automatically disable permission checks on config read failures.

## 9. Exceptions and Technical Debt During Transitions

In practice, some clients cannot switch immediately: legacy devices, monthly jobs, lagging partners, or un-upgraded libraries. Exceptions may be granted only when **bounded, governed, and time-limited**.

An exception record should capture at minimum:

- Requester, asset owner, and risk acceptor.
- Specific asset/path, principal, action, environment, and tenant covered.
- Why the replacement cannot apply yet; impact and residual risk.
- Compensating controls and how abuse of the exception will be detected.
- Expiration date, renewal terms, and migration plan.
- Revocation procedure, incident runbook, and immediate cutoff triggers if new risk emerges.

For example: a partner batch uses a compatibility gateway for 14 days, restricted to one read-only endpoint in one environment, with a dedicated identity and rate limit; traffic is monitored and the gateway hard-blocks after expiration. **14 days is illustrative**, not a universal standard.

Exceptions must never become forgotten "temporary" IP lists or privileged accounts living forever.

## 10. Evidence, Communication, and Complete Cleanup

### 10.1. Who Needs to Know What?

| Stakeholder | Minimum Information |
| --- | --- |
| Control owner | Invariants, scope, cutover milestones, exit gates, incident escalation |
| Client developers | Replacement APIs/protocols, credential acquisition, error messages, deadlines |
| SRE / on-call | Dashboards, alerts, stop triggers, runbooks, SLOs, contacts |
| Security / IAM | Threat model, policy diffs, audits, residual risks |
| Partners | Deprecated support levels, test sandboxes, migration guides, sunset dates, support channels |
| Governance/QA | Change decisions, approval evidence, exceptions, post-removal verification |

Notices must clearly distinguish **"discouraged for new integrations"** from **"hard-blocked starting on date X,"** avoiding confusion that clients are already shut off. For user-facing shifts, product teams must clarify new behavior and timing.

### 10.2. Don't Miss the "Tail" of the Control

After retiring a control, systematically remove leftover artifacts:

1. Enforcement code paths and transition feature flags.
2. Redundant firewall/routing rules, listeners, ingresses, proxies, ACLs, and IAM roles/policies.
3. API keys, secrets, certificates, service accounts, and special privileges serving only the legacy path.
4. Retired SDKs/endpoints, client configs, schedulers, and batch jobs.
5. Obsolete runbooks, dashboards, and alerts while preserving needed historical records.
6. Telemetry and audit stores retaining evidence per policy; never delete valid incident evidence under retention.

Do not delete controls that still serve as independent defensive layers without evaluation. Redundant access privileges and credentials are what must be revoked once unneeded.

### 10.3. Concise Architecture Decision Record (ADR)

A deprecation ADR might follow this structure:

```text
Title: Retire legacy IP allowlist for order-write API
Context: IP allowlist ill-suited for dynamic workloads; mTLS and new policy deployed.
Security invariant: only authenticated, authorized principals may write orders.
Options: keep allowlist; run in parallel; replace by cohort.
Decision: migrate by cohort; retain independent network segmentation.
Evidence: inventoried paths, deny/allow tests, legacy client counts, audits.
Risks: unmigrated batches/partners, identity provider outage.
Mitigations: time-bound compatibility gateway, fail closed, runbook.
Retirement gate: all Section 7.3 conditions met with owner sign-off.
Post-removal: revoke leftover credentials/routes, bypass tests, update docs.
```

An ADR should record **rationale and evidence at decision time**, not just "completed" post-deploy. Future operators need to know why a control stayed or went away.

## 11. Practical Testing: Proving Both Allow and Deny

### 11.1. Minimum Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Valid principal, matching action/resource | Request succeeds and audit logs right policy |
| Unauthenticated or unverifiable principal | Denied at enforcement point |
| Valid principal, wrong tenant or resource | Denied; zero data leakage |
| Unmigrated legacy client | Detected, routed to controlled valid path or blocked per schedule |
| Direct access via secondary port/route | Does not bypass identity and authorization |
| Policy service timeout or missing config | Never defaults to allow; error handled per policy |
| Old and new rules disagree | Diff logged, root cause investigated before expansion |
| Revoked key/certificate | Rejected beyond permitted propagation window |
| Long-running batch, retries, delayed messages | Cannot use closed legacy path or resurrect permissions |
| Regional outage and traffic failover | Backup region enforces equivalent policy; never widens access |
| Unauthorized rollout flag toggle | Denied; valid edits audited |
| Legacy control removed | Zero leftover routes/secrets/permissions; valid operations meet SLOs |
| Audit collector stops | Alert fires; silence never interpreted as "zero anomalies" |

Tests must cover **negative paths**, because critical security bugs are requests that *should be denied yet succeed*. Passing 200 OK or p95 latency tests never replaces negative testing.

### 11.2. Fault Injection Testing

In controlled environments, simulate CA issuance failures, slow policy engines, IAM disconnects, stale decision caches, backed-up audit pipelines, client DNS errors, gateway failovers, and delayed revocation events. For each fault, verify:

- Which invariants must hold?
- Which actions does the application actually allow or deny?
- Is audit evidence lost or do unexpected fallbacks activate?
- Is blast radius contained to the intended cohort/feature?
- Does recovery follow the runbook without risky temporary bypasses?

Destructive tests need not run directly in production. Validate in representative staging, then confirm matching signals and stop conditions during production canaries.

## 12. Practice Scenario: Retiring Long-Lived API Keys

**Context:** a learning platform uses non-expiring API keys letting workers export documents to storage. Keys live in environment variables, and some were copied into legacy jobs. Security wants to migrate to workload identities and short-lived tokens. Developers propose immediately deleting the API key check since "new tokens exist."

### 12.1. Tasks

1. State the security invariants that must hold throughout the transition.
2. Inventory API key usage paths and gather evidence without exposing secrets.
3. Design the roadmap from shadow/dual enforcement to deprecation and removal.
4. Handle an unmigrated monthly job and a scenario where new token issuance fails.
5. Define final acceptance criteria and post-removal cleanup.

### 12.2. Reference Guidance

**Invariants:** only authenticated workloads holding `documents:export` for the right store/resource may export data; privileges stay bounded to required scope; exports are audited and revocable.

**Inventory:** trace by client identity, owner, endpoints, and usage metadata without logging key values; cross-check API gateways, workers, schedulers, restricted secret inventories, and audits. Accounts/jobs idle all week may still run monthly, requiring full-cycle windows or direct owner confirmation.

**Migration:** issue workload identities to known clients, verifying identity and scopes; measure shadow decisions where appropriate; run dual enforcement per cohort while legacy keys stay restricted. Once new enforcement is proven, stop issuing new long-lived keys, set cutover deadlines, and remove scoped by owner.

**Unmigrated job:** if business continuity requires it, assess a time-bound exception on one narrow endpoint/permission with monitoring and a hard expiration. If the new token service fails, never "allow document exports without auth"; use bounded backoff, safe queueing, or pause exports per runbook.

**Completion:** prove valid clients migrated, unauthenticated requests fail, out-of-scope actions fail, audits are complete, and zero expired exceptions remain. Revoke all API keys, delete key-checking code paths and legacy secrets/configs/routes, and retest. If key leakage is suspected, trigger incident response immediately rather than waiting for deprecation dates.

### 12.3. Self-Practice Question

One day after deleting a legacy firewall rule, HTTP 403 rates jump while 5xx stays zero. The project lead wants to roll back everything immediately to "turn the dashboard green." What must you check before deciding?

Hint: identify which principals are getting denied, separate legitimate vs. unauthorized requests, check for bypassed routes, cross-check mTLS/policy versions, check rare batch jobs, and assess user impact. If 403s represent previously invalid traffic now properly blocked, lowering 403s by reopening access is insecure. If 403s are proven false denies, choose an evaluated remediation path rather than "allow all."

## 13. Pre-Sign-Off Checklist for Retiring a Control

- [ ] Old control has an owner, protection purpose, and inventoried scope.
- [ ] Security invariants are documented by principal, action, resource, and context.
- [ ] All entry points, exception paths, admin paths, batches, webhooks, and trust boundaries are mapped.
- [ ] Security, operational, compliance, and dependency risks are assessed prior to change.
- [ ] Replacement is verified actively enforcing at the right enforcement points, not merely shadow mode.
- [ ] Valid allows, unauthorized denies, policy/identity outages, replays, bypasses, and multi-tenant cases are tested.
- [ ] Cohorts, metrics, stop thresholds, decision-makers, and runbooks are defined.
- [ ] No fail-open `allow` logic or undocumented policy fallbacks exist.
- [ ] Exceptions list owner, scope, justification, compensating controls, expiration, and monitoring evidence.
- [ ] Observation window covered rare cycles and known clients.
- [ ] Operational rollback is separated from reopening insecure protocols/permissions.
- [ ] Audits and telemetry prove the new control works without exposing credentials.
- [ ] Role-based decisions/approvals, ADRs, and communication plans are complete.
- [ ] Legacy code paths, routes, secrets, keys, IAM policies, and configs are removed.
- [ ] Post-removal tests pass; ongoing monitoring watches for missed access paths and dependencies.

## Conclusion

**Properly deprecating a security control** means preserving system security guarantees while evolving technologies and configurations. The process starts from protective intent, threat models, and trust boundaries, introduces verifiable replacements, rolls out in stages, and retires controls based on evidence. A control is truly removed only once dependent paths are resolved, leftover privileges and secrets are revoked, failure modes stay fail-safe, and operators know how to respond to issues. That is how least privilege, fail-safe defaults, defense in depth, and attack surface reduction apply to architectural evolution.
