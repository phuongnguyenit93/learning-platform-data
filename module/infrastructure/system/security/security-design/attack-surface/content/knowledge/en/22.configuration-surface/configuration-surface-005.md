# Feature flag

A feature flag is a mechanism for enabling or disabling an application behavior branch through configuration evaluated at runtime. Development teams use flags to deploy code before publicly launching features, open features to specific user groups, limit rollouts, run experiments, quickly turn off malfunctioning features, or control behavior by environment. Flags are typically managed via config files, databases, control planes, or feature management services; SDKs inside the application retrieve values and choose which code branch to execute.

Feature flags alter the attack surface because they can expose endpoints, workflows, third-party integrations, administrative interfaces, or data operations that previously few users could reach. A misconfigured flag can inadvertently enable unfinished functionality, bypass checks, broaden accessible audiences, or trigger sensitive processing. If flag administration privileges are compromised, an attacker can alter the behavior of multiple services without releasing a new build.

Feature flags must be treated as part of the configuration control plane and as an input affecting security behavior. Flags control rollout, yet they never replace authorization, authentication, network policies, or server-side permission checks. Flag values sent to browsers or client apps can be observed and tampered with; never treat them as secrets or proof that a user is authorized to perform an action.

This lesson focuses on inventorying, designing, protecting, and operating feature flags across applications, APIs, cloud infrastructure, and deployment pipelines. Topics include flag classification, evaluation locations, targeting, tenant isolation, administrative privileges, configuration delivery, caching, rollouts, kill switches, lifecycles, auditing, testing, and incident response.

## 1. What is a feature flag?

A feature flag is a variable controlling behavior, typically holding a boolean, string, number, or rule structure. The application evaluates the flag at a point in the execution flow and selects the corresponding behavior.

Examples:

- Enabling a new checkout UI for a user cohort.
- Limiting an export feature to certain tenants during rollout.
- Disabling an integration with an external provider experiencing an outage.
- Routing a portion of traffic to a new processing algorithm.
- Enabling reading new data while keeping data writes disabled.
- Enabling internal features for QA or support teams.
- Pausing a background job when abnormal load is detected.

Flags can be evaluated on servers, workers, the edge, mobile apps, or browsers. Each location carries different trust levels and requires corresponding policies.

### 1.1. Common types of feature flags

| Flag type | Purpose | Risks to watch |
|---|---|---|
| Release flag | Hide or reveal features per release progress | Accidentally enabling unready capabilities |
| Operational flag | Control operational behavior or shed load | Accidentally disabling protections or losing data |
| Kill switch | Rapidly halt a feature or integration | Abused to cause disruption |
| Experiment flag | Cohort users for testing | Data leakage or mis-bucketing |
| Permission-related flag | Hide capabilities by group or service tier | Confused with authorization |
| Migration flag | Shift traffic or data between systems | Data skew, dual-write drift, or inconsistency |
| Entitlement flag | Control capabilities per contract/plan | Bypassing entitlements or cross-tenant access |

Naming does not determine sensitivity. A release flag might unlock data deletion or financial data access; when so, apply controls commensurate with its actual impact.

## 2. Feature flags in the configuration attack surface

Flags introduce an additional control layer between deployed code and active behavior. The attack surface includes:

- Flag administration control planes or dashboards.
- APIs for creating, reading, updating, archiving, and deleting flags.
- Identities and roles permitted to alter flags.
- SDKs and runtime configuration retrieval mechanisms.
- Config files, environment variables, and secret stores.
- Targeting rules, segments, tenant contexts, and user attributes.
- Caches, polling, streaming updates, and fallback values.
- Pipelines creating or syncing flags.
- Audit logs, approvals, and rollbacks.
- Client applications receiving flag values.
- Downstream services impacted by flags.

A single line in a dashboard for one flag can govern multiple services, regions, tenants, and workflows. Therefore, it is necessary to know where flags are declared, where they are evaluated, which principals can alter them, and which assets are affected.

## 3. Threat model and attack paths via feature flags

Common scenarios:

- An attacker compromises a flag admin account and enables sensitive features.
- A user modifies flag values client-side to reveal hidden functionality.
- An API merely hides a UI button without checking server-side permissions.
- Targeting rules rely on a caller-supplied tenant ID.
- A flag is enabled across all of production due to wrong rollout percentage or environment.
- An SDK pulls configuration from an unauthenticated endpoint or without integrity verification.
- Flag admin tokens are stored in browser bundles, logs, or repositories.
- A forgotten legacy flag still controls an exploitable code path.
- An attacker turns off a kill switch to re-enable an isolated integration.
- Caches retain stale values after a flag is revoked.
- Unaudited flag changes make it hard to trace who unlocked a feature.
- The flag service fails and the application uses an unsafe fallback.

~~~mermaid
flowchart TD
    A[Admin account or automation] --> C[Flag control plane]
    C --> R[Flag rules and configuration]
    R --> D[SDK / configuration delivery]
    D --> E[Application evaluation]
    E --> F[New endpoint or behavior]
    F --> G[Data, identity or downstream service]
    U[Untrusted client context] --> E
    U --> H[Client-side flag value]
    H --> I[UI visibility]
    I -. must not grant access .-> F
    C --> L[Audit and monitoring]
~~~

Evaluate every path: who changes flags, who supplies context, which sources SDKs trust, how long values are cached, and which server enforces final permissions. Never assume restricting dashboard access to admins suffices; pipelines, service accounts, API tokens, and vendor permissions also lie inside the trust boundary.

## 4. Inventorying feature flags and owners

Organizations need a centralized inventory or discovery mechanism to find active flags, stale flags, and ownerless flags.

Discovery sources:

- Source code and SDK call sites.
- Flag management dashboards and APIs.
- Configuration repositories.
- Environment variables and deployment manifests.
- CI/CD pipelines and automation.
- Mobile/web client bundles.
- Runtime telemetry and flag evaluation logs.
- Service catalogs and ownership registers.
- IaC or policy-as-code repositories.

Inventory fields should include:

| Field | Content |
|---|---|
| Flag key | Stable identifier |
| Description | Behavior controlled by the flag |
| Type | Release, operational, kill switch, experiment, migration |
| Owner | Technical team and business owner |
| Service / component | Application or workload evaluating the flag |
| Environment | Development, staging, production |
| Evaluation location | Server, worker, edge, browser, or mobile |
| Default value | Value when configuration is absent |
| Targeting | User, tenant, region, cohort, or attribute |
| Data sensitivity | Associated context or data |
| Privilege impact | Capabilities or actions that can be unlocked |
| Dependencies | APIs, databases, providers, and downstreams |
| Change approver | Approving individual or role |
| Expiry / review date | Expiration or review date |
| Rollback behavior | Behavior when disabled or config is lost |
| Audit source | Where changes and evaluations are stored |

Never put tokens, passwords, private keys, or raw personal data into the inventory. Use references, data classifications, and descriptions of required attributes.

## 5. Classifying flags by security impact

Classify based on what the flag actually lets code execute, not merely by its name.

Suggested categories:

- **Low impact:** non-sensitive UI or content changes.
- **Operational:** affects load, retries, caches, queues, or integrations.
- **Data access:** opens read, export, or sync paths.
- **Write/action:** creates, updates, deletes, or executes transactions.
- **Identity/security control:** affects authentication, authorization, logging, or policies.
- **Migration:** switches read/write paths or data sources.
- **Emergency kill switch:** halts features or connections for containment.

Flags controlling authentication, authorization, encryption, auditing, or access control must be treated as sensitive security configuration. They need narrow modification permissions, explicit approvals, fallback testing, and independent monitoring.

Never lump all flags under a single `feature-admin` role authorized to modify everything. Separate permissions by project, environment, flag type, and impact.

## 6. Distinguishing feature flags from authorization

This is the most critical boundary: feature flags control code paths; authorization determines whether a principal is permitted to perform an action on a resource.

Unsafe example:

~~~javascript
if (flags.newAdminExport) {
  exportCustomerData();
}
~~~

If the flag is evaluated on the client or the API skips checking caller permissions, enabling the flag can expose functionality without proper authorization.

Correct design checks permissions on the server:

~~~javascript
if (flags.newAdminExport && authorization.canExport(user, tenant, dataset)) {
  exportCustomerData();
} else {
  denyRequest();
}
~~~

This is illustrative pseudocode. Authorization must verify the authenticated identity, role/permission, tenant ownership, resource, and request context. Flags may add rollout conditions or disable capabilities, but never grant privileges in place of the policy engine.

A useful test: if a user forces the flag to `true` in their browser or calls the endpoint directly, does the server still deny them when unauthorized? If not, the flag is being misused as a security boundary.

## 7. Client-side flags and server-side flags

### 7.1. Client-side evaluation

Flags are sent to browsers or mobile apps to control UI display or client behavior.

Characteristics:

- Values can be observed via network, memory, or bundles.
- Users can modify JavaScript, local state, or requests.
- Client-supplied contexts can be spoofed.
- Secrets cannot be kept inside public clients.
- UI visibility must never be relied upon to protect APIs or data.

Client-side flags suit presentation, UX, and UI rollouts. If a flag affects sensitive actions, the server must evaluate policies independently.

### 7.2. Server-side evaluation

Flags are evaluated inside backends, workers, or trusted services. Context should come from verified server-side identities and data.

Controls:

- SDK uses server-dedicated credentials.
- Credentials are never bundled into clients.
- Flag read permissions are scoped per project/environment.
- Context is built from authenticated principals and resource lookups.
- Servers never accept permission decisions from clients.
- Explicit timeouts, caching, and fallbacks exist.
- Evaluation logs omit unnecessary sensitive data.

A system may use both client-side and server-side evaluation for the same feature, yet neither side may treat the other's flag result as authorization proof.

## 8. Never store secrets in flags or client configuration

Feature flags are frequently distributed to many runtimes and sometimes to clients. Therefore, never use flag values to store secrets.

Never store in flags:

- Passwords, API keys, access tokens, or refresh tokens.
- Private keys, signing keys, or certificate private material.
- Connection strings containing credentials.
- Recovery codes or session secrets.
- Encryption keys.
- Personal data or customer information unnecessary for targeting.

If a flag must control secret usage, the flag should only toggle a code path; the secret is fetched from a secret manager using workload identity and least privilege. Never put secrets in descriptions, targeting rules, experiment metadata, or audit notes.

Client-side flag values must be considered potentially public. Obfuscated strings or light encoding do not turn flags into secrets.

## 9. Naming, descriptions, and metadata

Flag keys and descriptions should help operators understand impact, owners, and lifetimes.

Recommended conventions:

- Stable key, unique within the project.
- Prefix or namespace by service/domain.
- Behavioral description rather than merely "new feature".
- Technical owner and business owner.
- Ticket or release reference.
- Creation date, review date, and planned removal date.
- Environment and flag type.
- Default/fallback behavior.
- Impact level and approval requirements.
- Link to runbook or rollback procedure.

Avoid names like `temporary`, `test2`, or `new-feature-final` without context. Never include usernames, emails, or personal data in flag keys. Metadata must suffice to locate the accountable owner when an anomalous flag appears.

## 10. Targeting rules and evaluation context

Targeting rules determine who or which workload receives a flag value. Conditions may depend on user, tenant, region, plan, app version, device, or cohort.

Risks:

- Callers supplying their own tenant ID or role to satisfy rules.
- Rules containing wildcards or overly broad conditions.
- Segments still containing users who left the organization.
- Stale attributes cached after permissions changed.
- IP-based rules affected by NAT, proxies, or VPNs.
- Syntax errors causing rules to match everyone.
- Rule ordering unintentionally enabling a sensitive group.

Principles:

- Sensitive contexts are sourced from verified server origins.
- Never trust client-asserted roles, tenants, `isAdmin`, or entitlements.
- Use allowlists for privileged groups.
- Review rules prior to production rollout.
- Check defaults and fallthrough rules.
- Limit attribute counts and context sizes.
- Record rule versions and evaluation outcomes.
- Check updates when users or tenants are disabled.

Targeting decides flag values, not resource-level authorization. Even when a user matches a rule, individual requests must still undergo permission checks.

## 11. Tenant isolation and data partitioning

In multi-tenant applications, flags may enable capabilities per tenant or service tier. If context is wrong, one tenant may receive features, data, or routes belonging to another tenant.

Controls:

- Tenant context comes from authenticated sessions or verified tokens.
- Server verifies user membership in the tenant before evaluating.
- Flag keys and rules are properly namespaced.
- Never let callers pick tenants merely via query parameters.
- Separate projects/environments when strong isolation is required.
- Test that tenant A cannot influence evaluations for tenant B.
- Never put PII or sensitive identifiers in targeting logs.
- Handle tenant merges, splits, suspensions, and deletions.
- Review segments when entitlements or contracts change.

If the flag service supports shared projects, policies must restrict who can create rules and read evaluation data by tenant. Never treat a tenant ID in client context as a source of truth.

## 12. Control plane and flag administration permissions

Administrative dashboards and APIs form a control plane capable of altering the behavior of many workloads. Protect them like production management systems.

Controls:

- SSO and MFA for admins.
- RBAC/ABAC scoped by project, environment, and action.
- Separate read, create, edit, approve, archive, and delete permissions.
- Restrict service accounts and API tokens.
- Prohibit shared admin accounts.
- Protect sessions and recovery methods.
- Review project memberships and vendor support access.
- Restrict permissions to create targeting segments or edit security-sensitive flags.
- Require approvals for high-impact production changes.
- Enable audit logging and ship logs to an independent system.

Flag admin privileges can equal modifying production application behavior. Include them in privileged access reviews and identity lifecycles.

## 13. API tokens, SDK keys, and credential scopes

Flag platforms typically distinguish multiple key types: client SDK keys, server SDK keys, API tokens, and service credentials. They differ in privileges and secrecy levels.

Review:

- Which keys may read evaluation configs?
- Which keys can modify or delete flags?
- Are keys scoped to projects and environments?
- Are client keys designed to be public?
- Are server keys accidentally bundled into browser/mobile artifacts?
- Do API tokens have narrow scopes and expirations?
- Do rotation and revocation procedures exist?
- Do logs or telemetry leak keys?
- Are CI/CD secrets restricted to release workflows?
- Do old tokens persist after owners/services are deleted?

Calling something a client key does not automatically make it safe when public; read the SDK/vendor documentation. Only embed keys designed for public use in clients. API tokens with write access must remain in a secret manager.

## 14. Configuration delivery, integrity, and transport

SDKs may fetch flags via polling, streaming updates, bootstrap payloads, or config files. Protect config sources and integrity during distribution.

Controls:

- Use TLS with certificate verification.
- Connect only to trusted, configured endpoints.
- Authenticate SDKs via supported mechanisms.
- Restrict config read permissions by environment.
- Verify signatures or integrity metadata if supported by the platform.
- Protect config files in repositories and deployments.
- Never allow arbitrary requests to specify config URLs.
- Control DNS, proxies, and egress.
- Maintain versions or revisions to detect config rollbacks.
- Monitor config sources and last successful updates.

TLS protects transport, yet does not prevent a valid admin or compromised token from modifying configuration. Combine transport security with authentication, authorization, approvals, and auditing at the control plane.

## 15. Caching, stale values, and consistency

SDKs commonly cache flags to lower latency and survive temporary flag service outages. Caching introduces risk when revoked values remain active in stale runtime configurations.

Define:

- Cache TTL and refresh intervals.
- Behavior when streaming/polling is interrupted.
- Handling of stale configurations.
- Maximum propagation time for kill switches to take effect.
- Whether caches persist across restarts.
- Whether invalidation can target individual flags or projects.
- Presence of versions/revisions and timestamps.
- How clock skew affects expiration.
- How long different instances may hold differing values.
- Metrics for last updates and stale states.

For flags controlling security or dangerous actions, explicitly design fail-safe behavior. Sensitive actions may need to be blocked when fresh policy cannot be verified, while lower-risk features can use last-known-good for a bounded window. Do not apply one blanket fallback across every flag.

## 16. Default values and fail-open/fail-closed

Default values are used when a flag does not exist yet, has not loaded, or fails evaluation. This is part of security design.

Choose fallbacks by impact:

- New features that alter data: default off.
- Misbehaving external integrations: kill switches require a defined safe state.
- Security protections or permission checks: never default to bypassing.
- UI experiments: can use control/default cohorts.
- Migration write paths: avoid enabling dual writes or switching sources unverified.

Do not assume `false` is always safe. If `false` disables logging or security monitoring, that fallback can be dangerous. Nor should `true` be defaulted just to keep systems running; fail-open can grant access or skip controls. Every sensitive flag must document its failure mode, owner, and test cases.

## 17. Rollout percentages and cohorts

Percentage rollouts enable features incrementally. However, percentages are not security boundaries and can create inconsistent behavior.

Controls:

- Assign cohorts using stable identifiers, not sensitive data.
- Constrain environments and tenants.
- Assess blast radius at each rollout step.
- Monitor errors, latency, data integrity, and security signals.
- Define automatic halt or rollback thresholds.
- Never use rollout percentages to decide access rights.
- Test distribution when changing salts or hashing strategies.
- Avoid random rollouts for operations with irreversible side effects.
- Record each percentage change and timestamp.

For migrations or data-writing features, ensure compatibility and idempotency between old and new cohorts. Rollouts need plans to handle data written by the new branch if rolling back becomes necessary.

## 18. Kill switches and emergency disablement

Kill switches allow rapidly stopping a feature, integration, or workflow when bugs or risks arise. They reduce blast radius, yet are themselves sensitive controls.

Design:

- Clearly identify which behavior stops and which must continue working.
- Maintain on-call owners and activation runbooks.
- Restrict toggle permissions to designated roles.
- Alert independently when state changes.
- Measure propagation time and set targets.
- Verify caches and instances that have not yet received updates.
- Provide local fallback mechanisms if the flag service loses connectivity.
- Verify disabling a flag does not lose in-flight data.
- Maintain recovery and approval processes for re-enabling.
- Record incident references and reasons.

Kill switches must not be the sole mechanism preventing dangerous operations. High-impact actions need independent authorization and controls at the server or downstream layers.

## 19. Changing flags via CI/CD and configuration-as-code

Some organizations manage flags via APIs, pipelines, or version-controlled config files. This enables code review while adding privileged permissions to CI/CD.

Controls:

- Store configs in protected repositories.
- Require review and approval for production changes.
- Pipelines use dedicated identities with narrow scopes.
- Never store API tokens in source.
- Deploy configs only from protected branches/tags.
- Validate schemas, environments, and allowed flag keys.
- Detect out-of-pipeline changes.
- Record commit SHA, pipeline run, and config revision.
- Separate config read permissions from apply permissions.
- Maintain rollbacks to verified revisions.

Never let untrusted pull request pipelines access production API tokens. If dashboards allow direct edits, detect drift and sync actual states back to repositories or inventories.

## 20. Flags in database migrations and data changes

Flags often govern transitions from old schemas or data paths to new ones. Flag errors can cause incorrect writes, data loss, or inconsistent states.

Patterns needing control:

- Expand-and-contract schema migrations.
- Dual reads or dual writes.
- Shadow traffic.
- Backfills and reconciliation.
- Per-tenant or per-cohort cutovers.
- Rollbacks and forward-fixes.

Risks:

- Divergent write branches creating skewed data.
- Flag enabled before schemas are ready.
- Rolling back code without rolling back data.
- Caches leaving some instances on the old path and others on the new path.
- Targeting rules missing tenants.
- Re-running backfills creating duplicates.

Define deployment order across schema, code, and flags; test idempotency; record reconciliation metrics; and plan how to handle altered data before reverting.

## 21. Experiment flags, privacy, and targeting data

Experiments group users and collect events to compare behavior. Targeting and analytics data may contain personal information or sensitive attributes.

Principles:

- Collect only necessary attributes.
- Never use sensitive data as targeting attributes without proper legal basis and controls.
- Prefer pseudonymous identifiers or cohort IDs.
- Restrict permissions to view audiences and experiment results.
- Set retention and deletion policies.
- Never record PII in flag keys or event labels.
- Account for data residency and vendors/subprocessors.
- Check whether SDKs transmit context or telemetry externally.
- Provide opt-out or consent mechanisms when required.
- Never use experiment assignments as authorization.

Experiments must not inadvertently enable sensitive data processing for out-of-scope participants. Verify both assignment rules and server-side permissions.

## 22. Observability, auditing, and drift detection

Distinguish two types of evidence:

- **Configuration audit:** who created, modified, enabled, disabled, or deleted a flag and which rules changed.
- **Evaluation telemetry:** which flags the runtime evaluated, under which config revision, and with what outcome.

Audits should record:

| Field | Purpose |
|---|---|
| Timestamp | Time of change |
| Actor / principal | Executing user or service |
| Action | Create, update, enable, disable, archive |
| Flag key | Target object changed |
| Project / environment | Scope |
| Old/new revision | Config comparison |
| Rule/targeting diff | Controlled content of change |
| Approval / ticket | Justification for change |
| API / client identity | Request origin |
| Result | Succeeded or denied |

Evaluation telemetry can include flag key, config revision, service, environment, evaluation reason, and fallback status. Avoid logging sensitive user attributes or full payloads.

Drift detection should catch dashboard edits outside pipelines, ownerless flags, off-hours production flag changes, new tokens, overly broad rules, and flags un-evaluated for long periods.

## 23. Monitoring and alerting

Useful signals:

- Sensitive flag flipped from off to on.
- Targeting changed from small cohort to all users/tenants.
- Environment or project scope altered.
- New principal or unfamiliar service account modifying flags.
- API tokens created, rotated, or used from unexpected runners.
- Flag service unavailable or SDK using stale configs.
- Kill switch failing to propagate within target time.
- Rising evaluation errors or fallback rates.
- Client and server showing abnormal flag discrepancies.
- Sharp rise in errors or side effects within one cohort.
- Legacy flags still controlling ownerless code paths.
- Config revision changed without approval/ticket.

Alerts must link to owners and runbooks. For flags controlling security controls, alerts must reach security operations over channels capable of operating independently of the flag platform.

## 24. Flag lifecycle and retiring stale flags

Temporary flags often outlive expectations. Stale flags increase code branching, create untested states, and make runtime behavior unpredictable.

Recommended lifecycle:

1. Create flag with owner, purpose, type, and review date.
2. Define default, targeting, and fallback.
3. Review code paths and security impact.
4. Deploy code with the flag in a safe state.
5. Enable in development/staging.
6. Roll out to cohorts under monitoring.
7. Confirm feature stability.
8. Transition flag to its final state.
9. Remove flag from code and config.
10. Archive metadata and retain audits per retention.

Do not merely archive a flag in the dashboard if conditional branches remain in code. Remove call sites, rules, segments, SDK configs, and obsolete tests. Security-sensitive flags or kill switches may have longer lifecycles yet still require owners and periodic reviews.

## 25. Scoped feature flag testing

Testing must cover states and transitions, not merely `true`/`false` values.

### 25.1. Test matrix

| Scenario | Check | Expected outcome |
|---|---|---|
| Default | Flag missing or unloaded | Safe fallback behavior |
| Enabled | Flag enabled within permitted scope | Feature works per policy |
| Disabled | Flag disabled | New code path is not executed |
| Client tampering | Alter flag value in browser/request | Server still enforces authorization |
| Tenant isolation | Alter tenant context | Does not receive another tenant's flags or data |
| Targeting | Rule match/non-match | Correct cohort and correct fallback |
| Admin authorization | Unauthorized principal modifies flag | Rejected |
| Production approval | Sensitive change lacks approval | Not applied |
| Stale cache | SDK loses connection after flag changes | Behavior within TTL/fallback bounds |
| Kill switch | Disable feature in simulated incident | Propagates within target |
| Rollback | Revert to previous revision | Causes no data skew |
| Migration | Switch read/write paths | Reconciliation passes |
| SDK failure | Timeout or malformed config | Security controls are not bypassed |
| Secret exposure | Inspect client bundle/config | No secret credentials present |
| Audit | Toggle and denied update | Logs actor, diff, and result |
| Cleanup | Remove flag from code/config | No evaluation call sites remain |

### 25.2. Methodology

- Use test projects and environments.
- Use mock tenants/users and non-sensitive data.
- Test server-side authorization independently of flags.
- Inspect clients, backends, workers, and caches.
- Simulate flag service unavailability or malformed configs.
- Test rollouts, pauses, rollbacks, and kill switches.
- Verify audit logs and alerts.
- Record flag keys, config revisions, environments, and outcomes.
- Clean up test flags and credentials upon completion.

### 25.3. Safety boundaries

- Never toggle production flags capable of causing real transactions or data mutations merely for testing.
- Never attempt to modify another tenant's flags outside approved environments.
- Never use production API tokens in test clients.
- Never disable authorization or auditing to test flags.
- Never trigger large rollouts causing unplanned load.
- Stop if test flags risk impacting production workloads.

## 26. Responding when feature flags are abused

When detecting a misenabled flag, tampered targeting, or a compromised control plane:

1. Identify flag key, project, environment, and config revision.
2. Identify the actor, API token, session, or pipeline that made the change.
3. Assess the behaviors and assets unlocked by the flag.
4. Pause rollouts or engage kill switches per runbook if appropriate.
5. Revoke sessions/tokens and lock compromised principals.
6. Restore verified revisions or apply containment configs.
7. Check caches, SDK instances, and propagation times.
8. Verify server-side authorization remains intact.
9. Inspect requests, data accesses, transactions, and downstream side effects.
10. Preserve audits, evaluation telemetry, and incident evidence.
11. Rotate credentials and review trust policies.
12. Identify affected tenants/users/workloads.
13. Post-mortem, fix rules, and add tests to prevent recurrence.

Do not simply toggle the flag off and declare the incident resolved. Verify all instances have received the updated config, stale caches have expired, and occurred side effects are reconciled.

## 27. Common mistakes

**Using flags as authorization.** Users can modify client-side values. Check server-side permissions on every sensitive request.

**Putting secrets into flags.** Flags can be distributed to many clients and logs. Store secrets in a secret manager.

**Allowing every developer to edit production flags.** One small change can unlock features broadly. Restrict roles and require approvals by impact.

**Using client-asserted targeting attributes.** Users can spoof tenants or roles. Build contexts from verified server identities and data.

**Not defining fallbacks.** SDK outages can cause applications to take unintended branches. Set failure modes per flag.

**Using identical fallbacks for all flags.** `false` can turn off security monitoring; `true` can unlock sensitive actions. Evaluate by impact.

**Assuming kill switches take effect instantaneously.** Caches and polling delays can preserve old flags. Measure propagation and maintain independent controls for dangerous actions.

**Not auditing flag changes.** Makes it difficult to identify who unlocked a capability. Record actor, diff, revision, and approval.

**Not removing flags after rollout.** Untested code paths and states linger. Set expirations and cleanup owners.

**Using rollout percentages as access controls.** Cohorts are not security boundaries. Authorization must remain independent.

**Testing only UI.** APIs may still expose direct code paths. Test backends, workers, and downstreams.

**Ignoring migration side effects.** Rolling back a flag does not automatically undo data changes. Maintain reconciliation and recovery plans.

## 28. Feature flag review checklist

- [ ] Flags, owners, services, environments, and evaluation locations inventoried.
- [ ] Every flag has a purpose, type, impact, and review date.
- [ ] Sensitive flags have explicit owners and approval policies.
- [ ] Feature flags are never used in place of authentication or authorization.
- [ ] Server checks permissions independently of client flag values.
- [ ] Client bundles contain no secrets or server API tokens.
- [ ] Targeting contexts come from verified server identities and data.
- [ ] Tenant isolation is tested.
- [ ] Control planes use SSO/MFA and appropriate RBAC.
- [ ] Read, edit, approve, archive, and delete permissions are separated.
- [ ] API tokens have narrow scopes, rotation, and revocation.
- [ ] Config delivery uses TLS and trusted endpoints.
- [ ] Cache TTL, stale values, and fallbacks are defined.
- [ ] Security-sensitive flags have reviewed failure modes.
- [ ] Rollouts have cohorts, blast-radius limits, and rollbacks.
- [ ] Kill switches have owners, runbooks, and propagation tests.
- [ ] CI/CD config changes use protected workflows and approvals.
- [ ] Migration flags have data reconciliation and recovery plans.
- [ ] Experiment contexts minimize personal data.
- [ ] Audits record actor, config diff, revision, and outcome.
- [ ] Monitoring detects sensitive changes and drift.
- [ ] Old flags have expirations, cleanup owners, and removal evidence.
- [ ] Tests cover client tampering, tenant isolation, stale caches, and SDK failures.
- [ ] Incident playbooks exist for control plane/token compromise.

## 29. Required deliverables

A feature flag review should produce:

1. **Feature flag inventory:** keys, types, owners, services, environments, defaults, and expirations.
2. **Flag impact matrix:** unlocked behaviors, data, permissions, and downstream effects.
3. **Evaluation architecture:** client/server/worker, SDKs, config sources, and cache paths.
4. **Authorization boundary map:** flag conditions, server-side permission checks, and resource ownership.
5. **Targeting policy:** trusted contexts, tenant isolation, segments, and rule reviews.
6. **Control-plane access matrix:** principals, actions, projects, environments, and approvals.
7. **Credential register:** client/server/API key classifications, scopes, owners, and rotation.
8. **Fallback standard:** defaults, stale values, timeouts, and fail-open/fail-closed decisions.
9. **Rollout and kill-switch runbook:** cohorts, thresholds, pauses, rollbacks, and propagation targets.
10. **Lifecycle register:** creation, reviews, expirations, archives, and code cleanup.
11. **Audit/monitoring plan:** config changes, evaluations, drift, alerts, and retention.
12. **Test evidence:** flag keys, revisions, environments, principals, scenarios, and outcomes.
13. **Incident playbook:** containment, token revocation, config restoration, cache verification, and side-effect reconciliation.
14. **Exception register:** legacy flags, broad admin roles, missing owners, and remediation deadlines.

Deliverables must link each flag to code paths, owners, modification permissions, evaluation contexts, affected runtimes, and recovery paths. Whenever a new flag is added or a production rule changes, teams can pinpoint exactly which behavior opens, who is authorized to change it, and how access continues to be enforced independently.

Feature flags enable rapid, controlled changes to application behavior, yet also establish a control plane that can widen the attack surface. When flags are classified by impact, governed by identities and narrow privileges, evaluated with verified contexts, configured with clear fallbacks, audited on change, constrained in rollouts, and paired with server-side authorization, organizations can leverage feature flags without turning them into security bypasses.
