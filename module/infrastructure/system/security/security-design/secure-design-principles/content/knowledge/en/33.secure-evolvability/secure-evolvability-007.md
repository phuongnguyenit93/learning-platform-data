# Feature Flags and Security Defaults

A development team wants to ship a new version of a data export feature to production. They enable it for a small cohort to verify behavior, then expand gradually. Mid-rollout, the feature flag management service loses connectivity. If the application defaults to **allowing data export** when it cannot read configuration, an operational outage turns into an authorization bug or data leak. If the application defaults to **disabling everything** indiscriminately, the system may shut down essential operations—even viewing incident status.

This lesson in the **Secure evolvability** chapter of the `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES` module focuses on using *feature flags* to evolve system behavior incrementally while preserving **security defaults**. This is an architectural design decision tied to least privilege, defense in depth, trust boundaries, attack surface reduction, and fail-secure error handling. The goal is not merely toggling features on and off, but proving across every transition state that critical security invariants continue to hold.

## 1. Learning Objectives

After studying this lesson, learners will be able to:

1. Distinguish feature flags from authorization policies, security configurations, kill switches, and deployment version controls.
2. Determine fail-safe defaults for each flag category, including missing configurations, invalid values, stale configs, or flag service outages.
3. Design partial rollouts by user, tenant, or workload without letting clients decide their own access permissions.
4. Apply trust boundaries, least privilege, separation of duties, auditing, and approvals to the flag control plane.
5. Test state transitions, rollbacks, kill switches, network disconnects, and interactions across multiple flags.
6. Plan post-rollout flag removal to prevent technical debt and unmonitored execution paths.

## 2. Foundational Concepts

A **feature flag** is a configurable decision point selecting an application execution branch without requiring a new code deployment. Values may be booleans, enums, or controlled parameter sets. Flags are commonly used for canary releases, A/B experiments, cohort rollouts, blast-radius containment, and quickly disabling misbehaving features.

A **security default** is the behavior applied when no valid configuration exists or no explicit allow decision is available. A fail-safe design permits an action only once mandatory conditions are proven; when permission evidence is missing, the system never infers that the caller is allowed.

A **kill switch** is an emergency control to halt or restrict dangerous behavior. It can be implemented as a specialized feature flag, yet requires a reliable control path, clear propagation bounds, and pre-tested drills so it works during an active incident.

An **authorization policy** determines what a principal may do to which resource within a verified context. A feature flag may decide whether a capability is *offered*; it **never replaces** authentication and authorization.

| Mechanism | Question It Answers | Example | Key Limitation to Remember |
| --- | --- | --- | --- |
| Feature flag | Which rollout branch is active? | Use the new report export flow for 5% of tenants | Does not prove the user is authorized to export |
| Authorization | Is the principal permitted to perform this action? | User may export reports belonging to tenant A | Does not replace staged rollout management |
| Security configuration | How are mandatory controls applied? | Require step-up auth for sensitive actions | Must never become a client-selectable toggle |
| Kill switch | What behavior must be blocked or restricted immediately? | Disable export path showing signs of leakage | Cannot un-leak already exposed data |
| Deployment strategy | Which code version runs where? | Canary on 10% of pods | A single code build can still hold multiple flag branches |

## 3. Why Do Feature Flags Expand the Attack Surface?

Flags are useful because they alter runtime behavior rapidly. That very power turns the config store, admin UI, SDKs, caches, and flag-evaluation logic into a sensitive **control plane**. If an attacker gains permission to edit flags, they can enable unfinished features, revert requests to legacy handlers, or widen data exposure.

Common attack vectors and mistakes:

- **Confusing flags with permissions:** the API checks only `new_export_enabled` without verifying user and tenant export permissions.
- **Trusting client values:** URL parameters, local storage, or a `feature_enabled=true` header are accepted by the backend as approved decisions.
- **Unsafe defaults:** config read errors fall back to `allow` or skip step-up authentication.
- **Configuration drift:** production, staging, and specific data regions hold unintended differing values, causing inconsistent security policies for the same action.
- **Overly broad edit rights:** routine ops accounts can toggle payment or sensitive-data flags without approval.
- **Immortal legacy branches:** old execution paths lacking updated security controls remain toggleable indefinitely.
- **Flag interactions:** two flags appear safe individually, yet enabling both together bypasses a business constraint.
- **Missing audit trails:** inability to tell who changed a flag, from what value to what, when, or which config served a request.

Therefore, before adding a flag, document **the protected asset**, **decision point**, **authorized editors**, **impact of misconfiguration**, and **recovery path**. Consider these requirements at design time, not post-release.

## 4. Classify Flags Before Choosing Defaults

You cannot apply a single `false` rule to every flag, because a flag may mean "enable feature" or "enable protection." The safe default depends on the **semantics** and **impact** of the value, not its boolean type.

| Flag Category | Example | Default When No Valid Decision Exists | Reason |
| --- | --- | --- | --- |
| Enable sensitive new feature | `export_v2_available` | Do not offer the new feature; use proven-safe path or deny | No proof the new path is safe yet |
| Enforce mandatory control | `require_step_up_for_payout` | Continue requiring step-up per mandatory policy | Losing flag config must never drop a control |
| Relax limits | `allow_bulk_download` | Do not relax; keep strict limits | Broad access requires an explicit allow decision |
| Read-only mode | `write_operations_paused` | Follow operation risk policy; ensure writes never silently open while block holds | Inverted flag names are error-prone |
| Route between two versions | `use_new_validation_engine` | Select pre-verified safe version; if unavailable, deny sensitive action | Never pick an unvalidated branch by default |
| Non-sensitive UI experiment | `new_dashboard_layout` | Stable UI | Introduces no new data risk |
| High-risk kill switch | `disable_external_export` | Never treat `false` as safe when decision is missing; back with independent blocker if needed | Kill switch must hold even if control plane fails |

Every flag needs explicit **security semantics**: what `ENABLED` permits, what `DISABLED` selects, and how `UNKNOWN` is handled. Even names like `disable_auth_check` or `skip_policy` are architectural red flags: never build toggles capable of disabling core authorization invariants in production.

### 4.1. Three States for Reasoning About Failures

Even if an SDK returns a boolean, your design model should distinguish:

1. **Valid enabled decision:** authenticated config, unexpired, matching environment and subject.
2. **Valid disabled decision:** authenticated config explicitly keeping the behavior off.
3. **No trusted decision:** unreachable service, signature/schema failure, expired cache, or missing evaluation context.

Never silently merge the third state into the first. For sensitive operations, keep mandatory permission gates and policies active, or deny/defer the operation if a safe path cannot be determined.

## 5. Define Security Invariants Before Adding Branches

A **security invariant** is a condition that must hold across every allowed execution path. It must hold when a flag is on, off, expired, toggled mid-flight, or rolled back.

Example for a customer data export feature:

1. Every request carries a valid authenticated identity.
2. Tenant derives from trusted context; users cannot self-select another tenant to escalate access.
3. The API verifies `export` permission against the target resources before enqueueing a job.
4. Row limits, file TTLs, and storage locations are enforced regardless of processing branch.
5. Sensitive exports produce minimum audit records without logging raw data.
6. If mandatory policy cannot be verified, the action never defaults to allow.

Place these checks on the **shared execution path** at the authoritative component, rather than duplicating them haphazardly across both flag branches. If the new branch can skip an invariant just because "it's in canary," the design is insecure.

```mermaid
flowchart TD
    A[Request arrives at API] --> B[Authenticate identity]
    B -->|Invalid| D[Deny and audit]
    B -->|Valid| C[Verify permissions, tenant, data, and quotas]
    C -->|Invalid| D
    C -->|Valid| E{Trusted feature flag decision?}
    E -->|New version enabled| F[Run new version handler]
    E -->|Disabled or unknown| G[Safe stable path / defer per policy]
    F --> H[Validate output and record audit]
    G --> H
```

This diagram assumes the stable path still meets current policy. If the old version has a known vulnerability, it cannot serve as a safe default merely because it is "stable." In that case, halt the affected capability or add a verified protective layer.

## 6. Trust Boundaries of a Feature Flag System

A flag system typically includes an admin dashboard, config API, storage, distribution channel, application SDKs, and local caches. Each layer carries a different trust model:

```mermaid
flowchart LR
    O[Authorized operator] --> P[Change and approval workflow]
    P --> CP[Flag control plane]
    CP --> S[(Versioned config store)]
    S --> DP[Authenticated distribution channel]
    DP --> SDK[Service SDK / cache]
    C[Client] --> API[API]
    API --> ID[Identity + Authorization]
    ID --> E[Server-side flag evaluation]
    SDK --> E
    E --> X[Select approved execution path]
    X --> AU[(Audit and observability)]
```

**Client → server boundary:** clients may receive UI display flags, yet client values never grant permissions. Even if the "Export" button is visible to only 5% of users, the API must evaluate feature eligibility itself and always enforce authorization. Never ship server-side secrets or sensitive rules in browser bundles.

**Control plane → runtime boundary:** services accept configuration only from authenticated sources matching environment and schema. Protect transport; separate config read rights from edit rights. Treat received config as untrusted-until-validated data, never arbitrary executable code.

**Operator → control plane boundary:** authoring and approving high-risk flag changes should follow separation of duties when impact warrants. App deployment accounts do not automatically need permission to edit production flags; CI accounts may alter only authorized scopes.

**Runtime → data store boundary:** flag decisions never alter database access privileges. Even when a new branch activates, the service uses least-privilege credentials and scoped resources.

## 7. Least Privilege for Flag Operators and Workloads

Flag permissions should be scoped by **environment**, **application**, **flag group**, and **operation type**. Product managers might adjust rollout percentages for UI experiments without being able to disable anti-fraud checks. Incident responders may trigger pre-defined kill switches without deleting audit logs or altering identity policies.

| Example Role | Needed Permissions | Permissions to Restrict |
| --- | --- | --- |
| Developer | Create dev/test flags, view permitted configs | Cannot edit sensitive production flags directly |
| Product owner | Select cohorts for low-risk UX experiments | Cannot alter authentication/authorization controls |
| Release operator | Adjust rollouts per approved plan | Cannot arbitrarily grant privileges in the policy engine |
| Security reviewer | Approve risky changes, inspect edits and audits | Does not need daily edit access across all flags |
| Incident responder | Trigger pre-defined mitigation switches | Cannot bypass logging, verification, or post-review |
| Application service | Read-only access to its own service/environment flags | Cannot create or edit production flags |

Changes directly affecting sensitive data, permissions, payments, financial transactions, or production require an owner, rationale, change ticket, approval flow, expiration if temporary, and actor attribution. The flag control plane requires MFA, centralized SSO where appropriate, session revocation, audit trails, and anomalous-change alerts.

## 8. Evaluate Flags at Authoritative Decision Points

### 8.1. UI Flags Improve UX Only

Showing or hiding a button in a browser never protects data. Users can call APIs directly via another client, script, or HTTP tool. The backend must verify:

- The user/workload is authenticated with a valid session.
- The principal holds authorization for the action, target resource, and tenant.
- The feature is enabled for that principal and context via a trusted flag decision.
- Business security constraints hold: export limits, rate limits, step-up requirements, and data scope.

### 8.2. Safe Evaluation Pseudocode

```text
handle_sensitive_export(request, verified_session):
    actor = require_valid_session(verified_session)
    target = load_authoritative_resource(request.target_id)

    if not authorize(actor, "export", target):
        return deny_and_audit("EXPORT_NOT_AUTHORIZED")

    if not enforce_export_limits(actor, target):
        return deny_and_audit("EXPORT_LIMIT_EXCEEDED")

    decision = feature_flags.evaluate(
        key = "export_v2_available",
        subject = server_verified_subject(actor, target),
        require_valid_signature = true,
        require_fresh_config = true
    )

    if decision == ENABLED:
        handler = export_v2
    else if decision == DISABLED:
        handler = known_safe_export_v1
    else:
        handler = approved_failure_fallback_or_deny

    revalidate_required_conditions_before_commit()
    return handler.run_with_scoped_identity(actor, target)
```

This pseudocode uses abstract names rather than a real SDK. It highlights three rules: **authorization runs independently**, flag evaluation uses verified context only, and failure branches are explicitly defined. If `export_v1` is no longer safe, replace that fallback with denial/deferral or another verified path.

### 8.3. Cohorts and Tenants

Percentage canaries can hash a trusted `tenant_id` or `subject_id` consistently so users do not bounce between versions. Cohort hashing seeds/salts are not authorization proof. If clients can supply their own cohort ID, they can place themselves into unapproved branches.

In multi-service workflows, consider cohort consistency. Placing a tenant on the new branch at the gateway while a downstream backend handles legacy formats can break or bypass validation. Propagate decisions over trusted internal context, signed/bound where required, or evaluate consistently at enforcement points—never trust external self-asserted headers.

## 9. Choosing Safe Defaults When Flag Systems Fail

Design upfront for these failure modes:

| Scenario | Risk | Recommended Handling |
| --- | --- | --- |
| SDK lacks config at startup | Toggle state unknown | Apply pre-reviewed default; never default to allow for sensitive actions |
| Timeout reaching control plane | Decision may be missing | Keep authorization policies independent; use bounded valid cache or block actions needing fresh checks |
| Expired cache | Config may have been revoked | Never treat stale data as valid forever; set risk-based TTLs and stale policies |
| Invalid signature or schema | Forged or malformed config risk | Reject decision, emit alert, use safe fallback |
| Unknown/missing enum value | Unverified handler branch | Never fall into higher-privilege branches; log selectively |
| Wrong environment config | Unintended feature activation | Enforce environment binding and app identity checks |
| Rollout toggles mid-transaction | Two steps run mismatched branches | Pin snapshot/config version for workflow or revalidate at commit |
| Control plane down during security incident | Unable to push kill switch | Maintain independent feature-throttling path or rehearsed infra-level block |

**Fail secure** means critical constraints hold during faults. It does not automatically mean halting the entire site: public read paths may continue on a stable branch, while privilege edits or sensitive exports pause if mandatory policies cannot be verified.

### 9.1. Watch Kill Switch Default Polarity

Names like `disable_exports` vs. `allow_exports` invert boolean meaning; getting the default backward causes serious mistakes. Instead of raw booleans, a design can use structured capability modes:

```yaml
# Illustrative only, not executable config for a specific platform
capability: bulk_export
default_mode: restricted
modes:
  - restricted
  - enabled_with_limits
  - paused
required_controls:
  - server_side_authorization
  - tenant_scope
  - audit
  - export_quota
```

If leakage occurs and mode flips to `paused`, services must receive and confirm enforcement promptly. When distribution fails, local deny policies, gateway rules, or independent guards must preserve the restricted state per tested design; never assume a kill switch holds merely because the dashboard says saved.

## 10. Progressive Rollouts with Security Guardrails

Percentage rollouts bound blast radius, yet **5% of users** does not equal **5% of risk**. One large enterprise tenant may hold most of the data; enabling a high-privilege API for even one user can impact the whole platform.

### 10.1. Consequence-Driven Cohort Selection

Teams should evaluate:

- **Unit of isolation:** user, tenant, session, workload, data region, or service; avoid randomizing mid-transaction on sensitive flows.
- **Impact severity:** data volume, privileges, money, cross-service side effects, and recoverability.
- **Observability:** can you measure authz errors, policy drift, cross-tenant attempts, and anomalies per variation?
- **Cohort entry rules:** who approves cohort targeting and verifies grouping attributes; never group by unverified client fields.
- **Pause criteria:** which concrete metrics or evidence halt rollout or trigger the kill switch?

Reference rollout flow:

```mermaid
flowchart TD
    D[Define invariants and threat model] --> T[Test, check policies, and rehearse failures]
    T --> I[Deploy code with fail-safe default flag]
    I --> C[Internal canary with controlled data]
    C --> G{Guardrails satisfied?}
    G -->|No| S[Halt expansion, investigate, block faulty branch]
    G -->|Yes| P[Expand to approved cohorts]
    P --> M[Monitor outcomes per variation / tenant]
    M --> H{Remaining risk or drift?}
    H -->|Yes| S
    H -->|No| F[Complete rollout and schedule flag removal]
```

### 10.2. Set Guardrails Before Expanding

Do not watch only HTTP 5xx, CPU, or conversion rates. For sensitive capabilities, guardrails should cover:

| Guardrail Group | Illustrative Signal | Response |
| --- | --- | --- |
| Access control | Unexpected spike in `deny`, or cross-tenant data returned | Halt expansion immediately; investigate correctness |
| Data protection | Exports exceed quota or leak fields outside API contract | Block capability; preserve evidence |
| Authentication | Step-up skipped or low-assurance session performs privileged action | Disable offending branch; review policies |
| Integrity | Old/new branches diverge on business invariants | Freeze rollout; inspect transition logic |
| Responsiveness | Audit logs dropped or kill switches failing to propagate | Halt expansion before proceeding |
| Performance & availability | Errors, timeouts, or latency climb | Shrink cohort or roll back per runbook |

Thresholds depend on product and consequence. On **evidence of unauthorized access**, do not wait for statistical sample sizes—trigger incident response immediately.

### 10.3. Design Realistic Rollbacks

Rolling back a flag changes execution flow only; it does not undo side effects already committed. If the new branch wrote new data formats, altered schemas, emitted messages, published files, or granted permissions, flipping the flag off leaves those effects behind. Determine:

1. Can the old version run safely without corrupting newly written data?
2. Can both versions read/write compatibly during transition?
3. Under what contract do async jobs spawned by the new branch finish?
4. In an emergency stop, should new job creation pause while in-flight jobs drain or cancel safely?
5. Is there confirmation that the flag-off state propagated to every instance?

## 11. Feature Flags During Schema, API, and Policy Changes

Safe evolution often requires multiple steps: backward-compatible schema updates, dual-format code, batched data migration, write-path cutover, validation, and legacy cleanup. Flags help orchestrate steps without replacing migration engineering.

### 11.1. Expand–Migrate–Contract

- **Expand:** add compatible fields, schemas, or APIs without deleting old structures. Secure both formats.
- **Migrate:** move or sync data, checking permissions and derived-data integrity; support resuming failed jobs.
- **Switch:** shift read/write flows under scoped cohort flags; watch discrepancies without leaking sensitive data in diff logs.
- **Contract:** once dependencies hit zero, delete old branches and schemas, and revoke obsolete credentials, routes, and rules.

An unsafe migration happens when the old branch filters by `tenant_id` while the new branch filters only by `customer_id`. Sending 1% of traffic to the new branch does not make cross-tenant exposure small in consequence. Test authorization invariants before activation.

### 11.2. Consistency Within a Workflow

In multi-step workflows—such as onboarding, document issuance, or data exports—toggling a flag mid-flow can produce invalid states. Options include:

- **Pinned configuration version:** bind config version to an initiated workflow where policy and risk allow.
- **Revalidation at commit:** re-check permissions, quotas, and invariants before irreversible steps.
- **Versioned messages:** tag jobs/events with data contract versions so workers pick matching logic.
- **Idempotency and transactions:** prevent retries from duplicating transactions or exports.

Pinning workflow flags **must never pin revoked permissions**. When access is revoked or a risky action is blocked, current security policy must override stored rollout decisions.

## 12. Relationship Between Flags and Security Controls

A helpful rule: **flags select feature implementation; policies determine what is allowed**. Mandatory controls—token verification, object-level authorization, tenant checks, resource limits, and audit requirements—must never sit inside `if flag then validate else skip`.

### 12.1. When Rolling Out a New Security Control Itself

Sometimes security teams gradually roll out a **new policy** or authorization engine. Flags can select the evaluation engine, provided:

1. No flag state skips authentication or fundamental permission invariants.
2. Transitional policies define clear source of truth, ownership, and precedence.
3. `Shadow mode` only **compares decisions** and records minimal telemetry—never enforcing `allow` from the experimental engine.
4. Disagreements between old and new engines are triaged by risk; for high privilege, enforce the approved behavior rather than defaulting to the more permissive decision.
5. Switch over only after testing both legitimate access paths and privilege-escalation probes.

For example, a new policy engine may evaluate in parallel to compare `allow/deny` against the active engine. Diffs help spot authorization bugs, yet never dump full personal records into logs or grant access just because the candidate says `allow`.

### 12.2. Precedence and Configuration Conflicts

Designs need an intuitive precedence hierarchy, such as:

```text
1. System security invariants and mandatory legal/policy rules
2. Active, verified incident containment blocks
3. Subject, action, resource, and context authorization checks
4. Capability readiness and safety preconditions
5. Feature flag selecting version or cohort
6. Client display preferences
```

This is a conceptual model; real decision points need consistent checks so conditional ordering never opens a bypass. `export_v2_available=true` only offers the new export path to principals **who already satisfy** policies and active blocks.

## 13. Protecting the Flag Control Plane and Update Pipeline

A flag platform can impact all of production. Manage changes with the same rigor as other high-risk configs:

- **Authenticated config origin:** TLS, mutual auth, or signing/verification; validate version, environment, app ID, and schema.
- **Least privilege:** read-only tokens for apps scoped to app/environment; separate edit, approve, publish, and delete rights.
- **Risk-based approvals:** flags touching PII, exports, API protection, or payments require review—never rely solely on operator promises.
- **Immutable auditing:** who changed what, old/new values, reason, ticket, approver, timestamp, rollout scope, and distribution status.
- **Bulk-change guardrails:** restrict editing hundreds of flags without review; provide diffs and impact confirmations.
- **Admin API protections:** defend against leaked credentials, abuse, and unauthorized edits; monitor anomalous logins or privilege changes.
- **Emergency paths:** on-call operators have defined, logged containment actions followed by mandatory post-incident review.

Crucially, never confuse **confidential flags** with **secrets**. Many SDKs push configs down to clients for UI rendering. Flag keys exposing internal codenames, architecture, or sensitive launch plans can leak through those payloads. API keys, passwords, and private keys belong in dedicated secret managers—never inside feature flag values.

## 14. Observing and Auditing Flag Decisions

To investigate a bug affecting 3% of tenants, responders need to know which **code version**, **config version**, **flag variation**, and **context** served a request. Storing only the current dashboard state fails once flags change after the incident.

Illustrative structured event (example data):

```json
{
  "event_type": "feature_flag.evaluated",
  "timestamp": "2026-12-03T06:10:00Z",
  "service": "report-api",
  "environment": "production",
  "flag_key": "export_v2_available",
  "flag_version": 17,
  "variation": "disabled",
  "decision_source": "verified_cache",
  "evaluation_status": "valid",
  "request_id": "req_93f1",
  "tenant_ref": "tenant_pseudonymous_3c",
  "code_version": "release-2026-12"
}
```

You do not need detailed events for **every single request** if that causes overload or data exposure; combine aggregate metrics, selective tracing, and audits on sensitive decisions. Limit, mask, or pseudonymize subject identifiers where appropriate; logs must omit customer payloads, tokens, secrets, or full cohort user lists.

Useful metrics:

| Metric | What It Detects | Caveat |
| --- | --- | --- |
| Enabled/disabled ratio by service, environment, cohort | Whether rollout matches intended scope | Never put user IDs in unbounded-cardinality metric labels |
| `UNKNOWN`/fallback rate | Whether SDK or config service is failing | Safe fallbacks can still degrade availability |
| Flag propagation lag | Whether kill switches spread fast enough | Distinguish dashboard save time from instance enforcement time |
| Permission divergence across variations | Whether the new branch alters policy invariants | Reconcile per request and authoritative principal |
| `deny` rates and sensitive accesses by cohort | Bypass signals or false positives | Never draw conclusions from raw counts alone |
| Expired flags and orphaned owners | Technical debt and stale code paths | Attach removal plans, not just alerts |

### 14.1. Monitoring the Monitoring System

If telemetry stops receiving flag evaluations or config audit events, treat it as a coverage loss signal. Alert on missing data from critical sources rather than mistaking silence for healthy operations. Document latency and reliability bounds for incident-response signals.

## 15. Thoroughly Testing States and Failure Paths

A test toggling a flag on and off twice is inadequate. Test `ENABLED`, `DISABLED`, and `UNKNOWN` alongside identities, roles, tenants, session expirations, permission states, and infrastructure faults.

| Test Scenario | Expected Outcome |
| --- | --- |
| Flag enabled but user lacks API permission | Request denied by authorization |
| Flag disabled yet user calls new-branch endpoint directly | Cannot bypass capability gating or authorization |
| Client injects `flag=true` or tampers with cohort | Server ignores untrusted inputs and evaluates authoritatively |
| Config fails to load at startup | Uses approved fallback; mandatory controls stay active |
| Invalid signature, schema, or environment in config | Rejects decision; emits appropriate error/telemetry |
| Cache expired and control plane unreachable | Honors TTL and stale rules; never keeps allow indefinitely |
| Flag toggles between request and commit | Permission and action invariants revalidated at execution |
| Tenant A in new cohort, tenant B in old cohort | Zero cross-tenant data leaks or permission shifts |
| Flag turned off while background jobs remain queued | Jobs obey designed state, version, and block conditions |
| Kill switch triggered while an instance is network-partitioned | Architecture-verified detection/blocking takes effect |
| Two differing config versions distributed | Drift detected; no permissive path opened |
| Read-only account attempts to edit production flag | Blocked and audited |
| Two flags interact inside a sensitive data flow | Authentication, quotas, and tenant filters stay intact |
| Rollback after data written in new format | Old path stays compatible or risky action pauses |
| Flag cleanup post-rollout | Old paths unreachable and mandatory controls intact |

### 15.1. Testing Invariant Properties

Instead of testing only fixed examples, assert always-true properties:

```text
For every flag_state in {ENABLED, DISABLED, UNKNOWN}:
  For every actor without permission "customer.export":
    For every target tenant:
      export(actor, target, flag_state) must be DENIED

For every valid export:
  returned_records belong to authorized_scope(actor, target)
  security_audit records required decision context
```

This specifies conceptual property-based or matrix tests, not runnable code. Cover API routes, background workers, event consumers, and caches; UI-only tests do not suffice.

### 15.2. Incident Drill Testing

In controlled environments, simulate control plane outages, slow config propagation, stale caches, incompatible rollbacks, and operator kill-switch activation. Measure time from decision to enforcement across all affected components while verifying no sensitive tasks slip past controls.

## 16. Lifecycle Governance to Avoid Accumulating Risky Flags

Every flag adds a branch needing review, testing, and operations. If a service has $n$ independent flags affecting one flow, up to $2^n$ boolean combinations can theoretically arise; not all combinations occur in practice, yet cognitive and testing overhead grows rapidly.

### 16.1. Minimum Flag Record

| Field | What to Record |
| --- | --- |
| `flag_key` | Stable name indicating capability clearly; avoid double negatives |
| Owner | Accountable technical and business owners |
| Type and risk | Release, experiment, ops, kill switch; low/high impact |
| Value semantics | Behavior for enabled, disabled, and unknown |
| Safe default | Default per environment and failure mode |
| Scope | Services, tenants, environments, data classes, or permissions involved |
| Transition gates | Approvers, required tests, and guardrails |
| Telemetry | Events, metrics, dashboards, and alerts |
| Review/removal date | Flag expiration window and legacy code retirement plan |
| Runbook | How to toggle, verify enforcement, and recover |

### 16.2. Flag Removal Is Part of Feature Completion

Once rollout finishes and the new branch is proven safe, pick **one canonical code path**, delete obsolete branches, configs, and tests for retired behavior, and revoke permissions, routes, credentials, schemas, or background jobs tied exclusively to the old branch once unreferenced.

Do not prematurely delete kill switches intended as permanent containment controls. Review long-lived operational flags periodically as part of the attack surface, with clear owners and policies.

## 17. End-to-End Example: Rolling Out a Report Export System

### 17.1. Scenario

A multi-tenant SaaS platform runs `export_v1` inside the main API and builds `export_v2` using background jobs and object storage for large reports. Product wants to enable `export_v2_available` for 10% of tenants and expand. Exports may contain personal and financial data.

**Risks:** the worker's service account might read multiple tenants; download links could be shared with wrong recipients; long-running jobs could finish after the requester's access is revoked; if the flag service disconnects, the system might fall into an unthrottled branch.

### 17.2. Invariants and Architecture

1. Requesters are authenticated and hold `export` permission for the exact tenant, report type, dataset, and quota.
2. Backend checks authorization before enqueueing; worker verifies job origin and required permissions before exporting.
3. Every job carries trusted `tenant_id`, scope, initiator, purpose, schema version, and correlation ID.
4. Worker DB permissions are functionally restricted; every query binds tenant and object scope.
5. Output files are protected by object storage policies, TTLs, download-time authorization checks where appropriate, and deletion mechanisms.
6. Every export path enforces auditing and quotas; toggling flags never skips them.
7. If leakage is suspected on the new path, emergency `paused` mode halts new job creation while in-flight jobs follow the runbook.

### 17.3. Rollout Plan

| Phase | Scope | Exit Criteria |
| --- | --- | --- |
| Prepare | Deploy code, new branch defaults to off | Authz, tenant, queue, storage, and fallback tests pass |
| Internal canary | Pilot tenant with controlled data | Complete audits, scoped download links, verified recovery |
| Small tenant cohort | Approved pilot tenants | Zero permission violations; errors and latency within bounds |
| Expand | Incrementally grow cohorts | Guardrails, monitoring, and fast shutoff remain functional |
| Complete | New branch becomes primary | Plan exists to delete v1, revoke old credentials/routes, remove flag |

### 17.4. Hypothetical Incident

Suppose monitoring detects that certain new download URLs fail to verify the recipient when forwarded. Responders must block link creation and unauthorized downloads at storage/API layers, identify accessed files, revoke active links, preserve evidence, and remediate potentially exposed data. **Merely setting `export_v2_available=false` is insufficient**: previously issued URLs and queued jobs still exist. This is why kill switches must be designed alongside permission boundaries and data lifecycles, not just code-branch selection.

## 18. Practice Exercise

### Prompt

A payment service uses two flags:

- `new_payout_flow`: enables a new payout pipeline, initially for 5% of tenants.
- `skip_step_up_on_trusted_device`: skips step-up auth if the client sends `trusted_device=true`.

When the flag service times out, the SDK returns `true` for both flags to protect availability. Any ops account can edit any production flag without approval. No dedicated audit log records flag edits. Both payout flows enforce different transaction limit checks, and queued jobs can run after a flag flips.

**Tasks:**

1. List at least **six design flaws or attack vectors**, separating authorization bugs, flag semantics, control plane flaws, and rollout errors.
2. Write security invariants for payouts, covering permissions, session assurance, transaction limits, tenants, replay protection, and auditing.
3. Choose safe defaults for each flag; specify `UNKNOWN` handling and explain why.
4. Propose cohort grouping and handling for long-running workflows/jobs so behavior stays consistent mid-flight while still supporting revocation or emergency blocks.
5. Design role-based flag management permissions, approval workflows, and production change audit logs.
6. Write at least eight negative test cases, covering canarying, timeouts, header spoofing, queue delays, replays, rollbacks, and limit check failures.
7. Specify kill switch triggers and actions needed beyond flipping the flag if unauthorized payouts occur.

### Reference Guidance

Weaknesses include trusting client-supplied `trusted_device`, using flags to bypass mandatory controls, defaulting to `true` on errors, divergent limits across branches, broad edit rights without audits, and mid-flight job drift. Payouts require authentication, account/tenant authorization, and enforced limits; step-up relies on server-verified signals and policy, never client self-exemption. When step-up evidence is insufficient, block sensitive operations. New-feature flags default off until approved; config failures never allow legacy branches to drop controls. During incidents, pause transactions, gate pending jobs, revoke sessions/permissions as needed, preserve audits, and reconcile executed payouts.

## 19. Architecture Review Checklist

- [ ] Every flag has an owner, type, value semantics, scope, risk rating, and review/removal date.
- [ ] Authentication, authorization, tenant, data, and audit invariants enforce independently of rollout branches.
- [ ] Defaults for `ENABLED`, `DISABLED`, `UNKNOWN`, and malformed configs are explicitly defined.
- [ ] No client-supplied flag can elevate privileges or disable server-side policies.
- [ ] Control plane enforces authentication, least privilege, environment isolation, and change auditing.
- [ ] High-risk edits require approvals, accountable owners, and incident response plans.
- [ ] SDKs verify config origin, schema, environment, version, and cache limits.
- [ ] Multi-service workflows and background jobs maintain consistent data, permissions, and semantics under flags.
- [ ] Kill switches and emergency blocks are tested while the flag service is unavailable.
- [ ] Rollouts use controlled cohorts, security guardrails, and clear stop/rollback criteria.
- [ ] Cross-tenant, missing-permission, direct API bypass, stale cache, and flag interaction cases are tested.
- [ ] Rollbacks account for persisted data, queues, files, links, schemas, and committed side effects.
- [ ] Logs/metrics pinpoint the active flag version during incidents without leaking PII or secrets.
- [ ] Post-rollout plans exist to delete legacy branches, routes, permissions, and retired configs.

## 20. Takeaways

Feature flags are **change-control tools**; security defaults are the commitment that systems preserve essential boundaries and protections when data is missing, configs fail, or versions shift. Safe design begins with security invariants, classifies flag semantics, defines safe defaults for unknown states, locks down control-plane access, and tests every state transition. Rollouts and rollbacks must account for data, jobs, caches, permissions, and committed side effects. A feature only achieves true secure evolvability when operators can **enable, constrain, disable, verify, and eventually remove legacy paths** without weakening foundational guardrails.
