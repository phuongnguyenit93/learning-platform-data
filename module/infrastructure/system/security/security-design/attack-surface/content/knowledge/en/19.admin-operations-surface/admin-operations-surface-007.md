# Feature Flag Service

A feature flag service is a system that manages feature flags and rules deciding which features are enabled for specific users, user groups, tenants, or environments. Applications integrate SDKs or APIs to evaluate flags when handling requests or rendering interfaces. Product and operations teams can use flags for percentage rollouts, A/B testing, tenant-specific feature gating, quickly disabling failing features, or controlling application behavior without releasing a new image.

In managing the admin and operations attack surface, a feature flag service acts as a control plane capable of altering the runtime behavior of multiple applications. Anyone with permission to edit targeting rules can enable unready features, open experimental endpoints, alter payment flows, disable checks, or affect a specific tenant. If SDK keys, admin credentials, or pipeline tokens are exposed, attackers can read configurations or modify flags. If an application treats a flag as an authorization mechanism, users can manipulate client-side state to access features not yet protected on the server.

The goal is to inventory services, projects, environments, flags, rules, segments, SDKs, identities, and consumers; protect administrative permissions; separate client-side and server-side credentials; control targeting and rollouts; manage context data; monitor changes; and maintain safe rollback/kill switch procedures. The inventory must link each flag to its owner, purpose, application, environment, data classification, evaluation mode, rule scope, expiry, approval, and verification evidence.

## 1. What is a feature flag service?

A feature flag (also called a feature toggle) is a value or rule controlling application behavior at runtime. A flag can toggle a feature on/off, select an implementation, change display configuration, or bucket users for an experiment.

A feature flag service typically provides:

- **Flag registry:** where flag names, data types, descriptions, owners, and statuses are declared.
- **Targeting rules:** rules selecting eligible users, tenants, regions, accounts, or context attributes.
- **Segments:** groups of targets reused across multiple rules.
- **Rollout:** enabling flags by percentage or selected groups.
- **Experimentation:** assigning treatment/control groups and collecting metrics.
- **SDK/API:** libraries or endpoints for applications to evaluate flags.
- **Admin console:** management UI for flags, projects, environments, and permissions.
- **Audit/change history:** records who modified rules, when, and before/after values.

A flag can be evaluated on the server, in the browser, in mobile apps, on edge workers, or offline using cached configuration. Each model has different trust boundaries and risks; you must know where the flag value is computed, who can edit the source, and who can observe the outcome.

## 2. Where does a feature flag service sit in the admin/operations attack surface?

A feature flag service sits between the administrative control plane and application runtime:

| Component | Role | Risks to consider |
|---|---|---|
| Admin console | Create flags, rules, segments, and permissions | Account takeover, unauthorized changes |
| Management API | Automate configuration changes | Overprivileged tokens, pipeline compromise |
| Flag registry | Store definitions and metadata | Ownerless flags, stale flags, or misconfiguration |
| Environment/project | Separate dev, staging, and production | Cross-environment changes |
| Targeting engine | Evaluate rules and segments | Incorrect conditions, tenant exposure |
| SDK/API endpoint | Distribute configs or evaluate flags | Key leakage, endpoint abuse |
| Client SDK | Read flags in browser/mobile | Public config, tampering, stale state |
| Server SDK | Evaluate flags in backend | Secret key exposure, overprivilege |
| Context provider | Supply user/tenant attributes | PII leakage, identity spoofing |
| CI/CD/GitOps | Deploy flags or rules | Pipeline identity and config drift |
| Experiment/analytics | Collect exposures and outcomes | Data leakage, metric manipulation |
| Audit/monitoring | Track changes and status | Missing evidence, log exposure |

A single flag change can affect multiple services simultaneously. The inventory must show which applications read which flags, which SDKs are used, which environments are affected, and who holds modification rights.

## 3. Control plane and evaluation plane

Two planes should be distinguished:

- **Control plane:** admin console, management API, project/environment settings, flag definitions, targeting rules, segments, approvals, and auditing.
- **Evaluation plane:** SDKs, local evaluation engines, remote evaluation endpoints, cached configurations, and the flag results consumed by applications.

The control plane determines published configurations; the evaluation plane distributes or computes results at runtime. Protecting one plane does not automatically protect the other. For example, an admin console with MFA can still suffer flag data exposure if a server SDK key leaks; or a leaked read-only SDK key can reveal configurations the application did not intend to make public.

```mermaid
flowchart TD
    A[Admin / Product Owner] --> C[Feature Flag Control Plane]
    P[CI/CD Identity] --> C
    C --> R[Flag Registry / Rules / Segments]
    R --> D[Config Distribution]
    D --> S[Server SDK]
    D --> B[Browser / Mobile SDK]
    S --> E[Backend Evaluation]
    B --> U[Client UI Evaluation]
    E --> API[Protected Application API]
    C --> L[Audit / Change Monitoring]
    S --> M[Evaluation Metrics]
    B --> M
```

Do not use flag-reading permissions to grant rule-administration privileges. Separate permissions for viewing configuration, evaluating flags, editing targeting, managing SDK credentials, and administering organizations/projects.

## 4. Flag types and security impact

Not all flags carry the same risk. Classify flags according to the behavior they control.

| Flag type | Examples | Impact if modified without authorization |
|---|---|---|
| Release flag | Enable new checkout UI | Releases unready features |
| Kill switch | Disable a failing flow | May disrupt service or bypass workflows |
| Permission-related flag | Display features by group | Risk of being confused with authorization |
| Operational flag | Select backend or algorithm | Can shift traffic or overload dependencies |
| Experiment flag | A/B bucketing | Skews metrics or affects experience |
| Tenant flag | Enable features for specific tenants | Cross-tenant exposure if targeting is wrong |
| Configuration flag | Control limits, endpoints, or modes | Can weaken controls or alter data flows |

Flags controlling payments, identity, exports, admin interfaces, data access, encryption, or security controls require stronger protection than flags merely changing UI colors. Every flag should carry an impact classification and an accountable owner.

## 5. Flags do not replace authentication and authorization

Feature flags are typically used to decide whether to display or enable a feature. They do not verify identity and do not guarantee a user is authorized to perform an action.

Principles:

- Backends must enforce authentication and authorization on all sensitive APIs.
- Never use browser/mobile flags as data access boundaries.
- Never treat values like `isAdmin`, `canExport`, or `premiumEnabled` in client state as proof of authorization.
- Flags may control UI rollout, but the server must enforce roles, ownership, tenants, and policies.
- Never send sensitive data to the client assuming the UI will hide it when a flag is false.
- Test APIs directly when flags are off and when users tamper with client state.

Example: the flag `invoice-export-ui-v2` may enable a new export button. The export endpoint must still verify export permissions, invoice scope, and tenant on the backend. If only the UI button is hidden, users can still call the endpoint directly.

## 6. Project and environment separation

Feature flag services typically support organizations, projects, environments, or SDK environments. This separation scopes configurations and credentials across development, staging, production, and different products.

Review:

- Does production have dedicated projects/environments aligned with the service model?
- Are SDK keys scoped to project and environment?
- Can dev/test identities modify production flags?
- Are shared flag names across environments managed consistently?
- Can rules and segments be promoted across environments through a review process?
- Are shared projects allowing multiple applications to read each other's flags?
- Do deployment pipelines hold permissions strictly on the target environment?
- Are there sandbox environments containing real data or production credentials?

Do not rely on environment names to create security boundaries. Verify actual permissions and API key scopes. If the service lacks sufficiently strict project separation, consider separate organizations or tenants for workloads of differing trust levels.

## 7. Admin identities and console protection

The admin console can alter application runtime behavior; thus, administrative accounts are high-impact identities.

Controls:

- Enforce SSO/federation and MFA for administrators.
- Require MFA or step-up authentication for sensitive production operations if supported by the platform.
- Separate roles: organization admin, project admin, flag editor, approver, viewer, and auditor.
- Use named accounts; never share administrative accounts.
- Revoke accounts when staff leave the team or change roles.
- Enforce session lifetimes, recovery flows, and trusted devices per policy.
- Monitor anomalous logins, MFA resets, and role changes.
- Review organization/project membership periodically.
- Use monitored break-glass accounts with post-use reviews.

Do not grant organization admin to someone who only needs to edit one flag or view experiments. Administrative privileges must be scoped by project/environment and reviewed like production infrastructure access.

## 8. RBAC and flag management permissions

Permissions in a feature flag service may include viewing, evaluating, creating, editing, archiving, deleting flags, managing segments, altering rules, promoting environments, managing keys, creating users, and altering organization settings.

Suggested permission model:

| Role | Appropriate permissions |
|---|---|
| Viewer | View flags, statuses, and history within scope |
| Developer | Create/edit dev flags or assigned flags |
| Release operator | Modify rollouts in approved environments |
| Approver | Approve high-impact production changes |
| Experiment analyst | View experiments and metrics; no editing security-sensitive rules |
| Security auditor | Read policies, access, and audit evidence |
| Project admin | Manage assigned projects, members, and configurations |
| Organization admin | Organization-wide administration, strictly limited headcount |

Principles:

- Separate flag creation permissions from production activation permissions.
- Separate rule-editing permissions from identity and credential management permissions.
- Restrict wildcards or project-wide administrative rights.
- Use resource ownership or team scoping when supported by the platform.
- Control delete/archive permissions as they affect rollback and auditing.
- Review automation and service account permissions just like human permissions.
- Verify IdP role mappings do not inadvertently grant admin to broad groups.

## 9. SDK keys, client IDs, and server secrets

Feature flag SDKs typically use keys to identify projects/environments and access configuration. Naming and permissions vary by product. Some client-side SDK keys are designed for embedding in browsers/mobile apps; they usually allow only fetching published client configurations. Server-side SDK keys or management API tokens can hold permissions to read sensitive data or alter configurations and must be protected as secrets.

Review:

- Is the key client-side/public, server-side/private, or a management token?
- What are the project/environment and action scopes of each key?
- Has a client key accidentally been granted server-side or admin permissions?
- Does a server key appear in browser bundles, mobile binaries, source maps, logs, or repositories?
- Are keys separated by application and environment?
- Can keys be revoked/rotated without disrupting all workloads?
- Who has permission to create, view, or revoke keys?
- Is auditing triggered when keys are used from anomalous sources?

Do not treat all SDK keys as equally secret. Rely on the documentation and actual permissions of the specific product. Even when a client key is designed to be public, restrict its scope to prevent it from reading server-only flags or unintended details.

## 10. Secret lifecycle and credential rotation

Server-side SDK keys, management API tokens, webhook secrets, and integration credentials require explicit lifecycles.

Measures:

- Store server keys in a secret manager or vault.
- Never commit secrets to repositories, Docker images, or build artifacts.
- Inject secrets via minimal-privilege runtime mechanisms.
- Use distinct keys per application, environment, and purpose.
- Restrict secret read permissions to workloads that genuinely need them.
- Rotate with short overlap and a rollout plan.
- Revoke old keys after verifying clients have transitioned.
- Revoke immediately upon detecting leaks or principal compromise.
- Never return full secrets via admin APIs after initial creation if the service supports one-time display.
- Scan source code, CI logs, artifacts, and mobile/browser bundles per policy.

If multiple services share one key, rotation can cause outages and obscure usage attribution. Separate keys per consumer to shrink blast radius and support incident response.

## 11. Targeting rules and rollout conditions

Targeting rules determine which users or contexts receive which flag values. Rules may evaluate user IDs, tenant IDs, account plans, regions, devices, app versions, or custom attributes.

Review:

- Which attributes are used in targeting and which source provides them?
- Can attributes be tampered with by the client without verification?
- Do rules have explicit priority ordering?
- Are default/fallthrough values safe?
- Are there overly broad wildcards or segments?
- Could rules inadvertently include unintended tenants or user groups?
- Is percentage rollout sticky per identity?
- Are rules tested with both positive and negative cases?
- Do targeting changes require approval and auditing?

If a flag controls server behavior, evaluation context must come from trusted sources. Never take tenant IDs, roles, or account statuses directly from request bodies without verifying against sessions/tokens or authoritative data.

## 12. Segments and group membership

Segments are target sets reused across multiple flags. Segments may rely on ID lists, attribute conditions, or synchronization from CRM/identity systems.

Risks:

- Misupdated segments enabling features for too many users.
- ID lists containing other tenants or revoked users.
- Sync jobs using overprivileged credentials or stale data.
- Segments exposing customer lists or account relationships.
- Large segments or complex rules degrading evaluation performance.

Controls:

- Assign an owner and business purpose to every segment.
- Restrict who can create/edit segments used in production.
- Verify group membership sources and freshness.
- Separate segments by tenant or data classification.
- Enforce allowlists/approvals for sensitive segments.
- Review segments with no remaining consumers.
- Avoid putting unnecessary PII into segments when opaque identifiers suffice.

## 13. Percentage rollouts and deterministic bucketing

Percentage rollouts typically select a subset of users based on a hash of identity/context and flag key. With stable bucketing, the same user receives the same treatment over time.

Points to understand:

- Is the bucketing key user, tenant, device, or session?
- Are hash salts/namespaces consistent across SDK versions?
- Could a single tenant be split unintentionally?
- How are unauthenticated users assigned temporary identities?
- Do rollouts behave consistently across browser, mobile, and backend?
- How does changing percentages shift users across treatments?
- Do exposure events accurately record assignments?

For features impacting data or business workflows, consider rolling out by tenant/account rather than by user to avoid one organization experiencing mixed behaviors simultaneously. Verify bucketing stability and data compatibility before raising percentages.

## 14. Kill switches and emergency flags

Kill switches allow rapidly disabling a feature when errors or risks appear. They are vital operational tools but can become outage triggers if permissions or logic are abused.

Design:

- Assign an owner and authorized activators.
- Identify the exact disabled behavior and impacted dependencies.
- Define clear default behavior when the flag service is unreachable.
- Separate security-control kill switches from UI flags.
- Record audit events and send alerts whenever switch state changes.
- Maintain verification, recovery, and post-incident review procedures.
- Periodically test kill switches in staging or approved drills.
- Avoid a global switch unnecessarily impacting all tenants/services.

Never use a kill switch to disable authentication, authorization, auditing, or encryption during troubleshooting unless governed by an explicitly approved emergency procedure. If a flag can disable a security control, restrict edit rights and require higher approval.

## 15. Default values and failure behavior

SDKs may fail to fetch configs due to network failures, timeouts, DNS issues, revoked keys, or provider outages. In those cases, SDKs may fall back to cached values, bootstrap values, or defaults/fallbacks.

Choose fallbacks by impact:

- For non-sensitive UI features, falling back to the most recent stable behavior may fit.
- For experimental features, fallbacks should typically revert to tested default behavior.
- For features with cost or side effects, fallbacks should constrain behavior to avoid generating load.
- For security-sensitive operations, never let flags replace authorization; server-side policies must operate independently.
- For kill switches, evaluate whether cached values could keep dangerous features running after the switch flips.

Review:

- How long does the SDK cache values?
- Does config refresh via polling, streaming, or per-request?
- On connection failure, does the SDK keep the last known value or use a fallback?
- What default does a newly added, never-fetched flag take?
- Can configs be force-refreshed or revoked?
- Are metrics emitted for stale configs and evaluation failures?

Do not pick a single global default for every flag. Define failure modes per flag and test service disconnection behavior.

## 16. Client-side and server-side evaluation

Client-side evaluation runs in browsers/mobile apps and typically uses a client key alongside publicly permissible configuration. Server-side evaluation runs on backends with private keys, can evaluate rules using trusted context, and keeps flags internal.

| Criterion | Client-side | Server-side |
|---|---|---|
| Evaluation location | Browser/mobile/edge client | Backend/service |
| Key | Typically client/public SDK key scoped to product | Server-side key/private credential |
| Context | May be client-supplied or collected | Can pull from verified identity and authoritative data |
| Flag visibility | Client values/configs are observable | Flags and rules can remain internal |
| Primary risks | Key exposure, tampering, PII, and UI-only gating | Secret leakage, overprivilege, server-side misconfiguration |
| Use cases | UI, presentation, and client experience | Workflows, auxiliary data-access decisions, and backend behavior |

Never ship server-side secrets to browsers/mobile apps. Never include internal rules or values in client configs unnecessarily. Even when evaluation runs on the backend, flags still do not replace authorization.

## 17. Context attributes and privacy

SDKs often transmit context to evaluate flags: user ID, tenant ID, account tier, region, device type, or custom attributes. This data may be sent to the feature flag vendor and appear in evaluation events or analytics.

Principles:

- Send only attributes required for targeting.
- Prefer opaque identifiers over emails, phone numbers, or full names.
- Never send passwords, tokens, session cookies, payment details, or sensitive data.
- Classify fields and define processing purposes.
- Verify data residency, retention, subprocessors, and provider access.
- Disable or restrict unnecessary event capture.
- Do not log full contexts into application logs.
- Maintain procedures to delete or update identities upon user/tenant deletion.
- Verify contexts are not cached or leaked across requests.

If context is used in security-sensitive targeting, verify attribute sources and integrity. A client asserting `plan=premium` or `is_staff=true` is not proof of privilege.

## 18. Evaluation events and experiment analytics

Feature flag platforms may collect exposure events, assignments, conversion metrics, or diagnostics. Analytics data aids feature evaluation but adds another data store and sharing path.

Review:

- Which events are sent and do they contain user/tenant identifiers?
- Can capture be disabled or restricted to needed fields?
- Are exposure events recorded exactly once per semantics?
- Can metrics be spoofed or duplicated by clients?
- Who has permission to view and export experiment data?
- Are data retention and deletion appropriate?
- Can personal behavior be inferred from metrics or segments?
- Do analytics integrations have separate tokens and network destinations?

Never rely on experiment metrics as sole evidence for security behavior. Client events can be forged; critical authorization and audit decisions must rely on server-side evidence.

## 19. Flag values and remote configuration

Some platforms allow flags to hold strings, numbers, JSON, or structured configurations. In that case, the feature flag service becomes a remote configuration service, controlling far more runtime parameters than a boolean toggle.

Risks:

- URLs or endpoints changed to out-of-allowlist hosts.
- Timeouts, retries, or concurrency set dangerously high.
- Authentication modes or TLS verification weakened.
- Queries/filters/templates configured unsafely.
- Oversized JSON configs or pathological nesting.
- Secrets embedded inside string/JSON values.
- A single change affecting multiple services simultaneously.

Measures:

- Enforce schemas and versions for each configuration type.
- Validate types, ranges, enums, URL schemes/hosts, and sizes.
- Prohibit secrets inside remote configs.
- Never interpret values as code or shell expressions.
- Separate sensitive configs from ordinary flags.
- Require review and approval for configs controlling networks, identity, data exports, or security controls.
- Verify compatibility and rollback in staging.

## 20. Change management and approvals

Feature flag changes can roll out immediately without traditional release pipelines. This accelerates response times but reduces review time without proper governance.

A production change should record:

- Flag ID/name and affected applications.
- Owner, purpose, and impact classification.
- Environment, targeting rules, and rollout percentage.
- Segments/contexts used.
- Expected behavior and fallbacks.
- Test evidence and rollback plan.
- Requester and approvers matched to risk level.
- Expiration or completion criteria for temporary flags.

Developers may freely toggle dev flags, while high-impact production flags should require approval. Emergency changes must be audited immediately and reviewed post-incident. Approvals should not be rubber stamps; reviewers must understand the scope of users, tenants, and behaviors enabled.

## 21. Audit logs and change history

Audits must show who modified flags, rules, segments, keys, roles, or environments, and identify the affected targets.

Events to record:

- Flag creation, updates, archiving, and deletion.
- Targeting rule and percentage rollout changes.
- Segment creation/updates/membership changes.
- Environment/project setting changes.
- SDK key/API token creation, rotation, revocation, and access.
- User invitations/removals, role grants/revocations, and SSO/MFA setting changes.
- Approvals, promotions, and emergency overrides.
- Flag evaluation/config distribution failures.
- Experiment starts/stops and analytics exports.
- API calls from automation identities.

Audit records should capture actor, timestamp, source identity, project/environment, flag ID, before/after state or secure diff reference, request ID, and approval reference. Never include secrets or full PII in audit events.

Ship audits to centralized storage with separate permissions, appropriate retention, and tamper resistance. Alert when sensitive production flags change outside change windows, keys are created anomalously, or an identity grants itself admin privileges.

## 22. CI/CD, GitOps, and management APIs

Feature flags may be managed via console, API, Terraform providers, GitOps, or pipelines. Each method has its own identity and desired-state source.

Review:

- Are management API tokens scoped minimally?
- Do pipelines modify only assigned projects/environments?
- Are tokens stored in a secret manager and rotated?
- Are branch protection, code reviews, and approvals enforced on flag configs?
- Do pipelines log tokens or secret-bearing responses?
- Is drift detected between Git and runtime?
- Are console mutations recorded and reconciled?
- Do rollbacks pinpoint the prior version?
- Are environment promotions controlled rather than manually copied?

Never grant org-wide admin tokens to pipelines that only update one group of flags. Separate tokens by project and environment, and use policies to prevent dev pipelines from modifying production.

## 23. SDK lifecycle, dependencies, and supply-chain security

SDKs run in backends, browsers, mobile apps, or edge runtimes. Outdated or tampered SDKs can leak keys, mis-evaluate flags, or impact applications.

Controls:

- Use official SDKs from trusted sources on supported versions.
- Monitor CVEs, release notes, and deprecations.
- Pin versions and verify integrity via package managers/lockfiles.
- Review transitive dependencies and build artifacts.
- Never copy SDK scripts from uncontrolled URLs into production.
- Restrict SDK permissions and network access.
- Test behavior when the service is unavailable, keys are revoked, and configs are stale.
- Update SDKs via standard release workflows.
- Verify SDKs do not log context or keys unintentionally.

For browser SDKs, check Content Security Policy, script sources, source maps, and how client keys are embedded. For mobile SDKs, verify keys hold properly scoped public permissions and no server credentials reside in binaries.

## 24. Webhooks, integrations, and automation around flags

Feature flag platforms can integrate with chat, ticketing, incident management, analytics, data warehouses, or webhooks. These integrations can read events or trigger flag modifications.

Review:

- Which integrations have permission to read or edit flags?
- Do webhook events contain sensitive contexts, user IDs, or flag values?
- Where are signing secrets and OAuth tokens stored?
- Are destination URLs verified and restricted?
- Can automation toggle production flags?
- Do bot identities hold admin-equivalent permissions?
- Do chat callbacks or commands verify actor and approval?
- Do revoked integrations still retain active tokens or subscriptions?

Separate notification-reading permissions from config-editing permissions. Bots may send alerts when flags change without needing permission to update flags. If automation is allowed emergency actions, restrict specific flags, actors, scopes, and auditing.

## 25. Flag lifecycle, stale flags, and cleanup

Temporary flags often outlive their original intent, accumulating operational debt and complicating code branches. Stale flags may also retain outdated targeting rules or segments containing invalid users.

Lifecycle process:

1. When creating a flag, declare owner, purpose, type, environment, and expected removal date.
2. Classify flags as permanent or temporary.
3. Monitor rollouts, experiments, and dependencies.
4. Once rollout completes, confirm default behavior and remove obsolete code branches.
5. Archive/delete flags after verifying zero remaining consumers.
6. Remove unused segments, rules, SDK keys, or integrations.
7. Retain audit history per retention policy.

Do not delete flags merely because no traffic was seen briefly. Check consumers, offline/mobile apps, delayed jobs, and older app versions before cleanup.

## 26. Monitoring and operational safeguards

Feature flag services must be monitored as critical operational dependencies. Useful metrics:

- SDK initialization and evaluation error rates.
- Config fetch latency, refresh intervals, and stale age.
- Cache hit/miss rates and fallback usage.
- Flag change counts by project/environment.
- Count of production flag changes without approval.
- Admin login failures, MFA resets, and role changes.
- SDK key usage by source/application.
- Targeting rule/segment size changes.
- Experiment exposures and event ingestion rates.
- Service availability and API rate limits.

Alerts should align with impact. For instance, a server-side SDK failing to fetch configs can disrupt workflows; a kill switch flipping may require immediate alerting; a client-side UI flag changing during an approved rollout may only need audit logging.

Never send sensitive flag values, context PII, or credentials into metric labels. Use controlled flag IDs, environments, and outcome codes.

## 27. Inventory for feature flag services

Inventories must record both flags and their relationships to applications, SDKs, identities, and rules. A single service may hold hundreds of flags, multiple environments, and numerous consumers.

| Field group | Suggested fields | Purpose |
|---|---|---|
| Identification | Provider, organization, project, environment, flag ID | Identify assets |
| Ownership | Business owner, technical owner, team | Assign accountability |
| Purpose | Release, kill switch, experiment, config, permission-related | Classify impact |
| Application | Service, repo, SDK, version, runtime | Identify consumers |
| Evaluation | Client/server, local/remote, fallback, cache | Understand data paths |
| Targeting | Attributes, segments, rollout percentage, default | Define scope |
| Sensitivity | Impact level, data classification, security dependency | Prioritize protection |
| Identity | Admin roles, automation identities, SDK key scope | Manage permissions |
| Lifecycle | Created, expiry, permanent/temporary, stale status | Cleanup |
| Change control | Approval, change ticket, Git source, rollback version | Trace changes |
| Privacy | Context attributes, analytics, retention | Manage data |
| Evidence | Audit reference, test date, `observed_at`, review date | Verification |

Sample record:

```yaml
feature_flag_id: invoice-export-v2
provider: approved-feature-flag-service
project: billing-platform
environment: production
owner: billing-product-team
purpose: release
impact: high
consumers:
  - application: billing-api
    evaluation: server_side
  - application: billing-web
    evaluation: client_side
targeting:
  default: disabled
  attributes:
    - tenant_tier
  segment: approved-enterprise-pilot
authorization_dependency:
  server_enforced: true
  flag_is_authorization_boundary: false
credentials:
  client_key_scope: client_environment_read
  server_key_reference: vault://billing/feature-flags/prod
change_control:
  production_approval: required
  rollback_version: tracked
lifecycle:
  temporary: true
  review_date: recorded-in-evidence
audit:
  enabled: true
  destination: central-audit-store
```

Values are illustrative only. Never store server SDK keys, management tokens, or PII-bearing contexts in the inventory; store only references and required metadata.

## 28. Scoped feature flag service testing

Testing must define organization/project, environment, flags, user contexts, SDK identities, and permitted operations. Use mock tenants/users and test flags to avoid altering production behavior unintentionally.

Test plans should record:

- Provider/service, organization, project, and environment.
- Flag ID/name, owner, and consumers.
- Test user/tenant contexts and attribute sources.
- Which SDK key types and scopes are permitted for use.
- Permitted API actions: read, evaluate, update test flag, or admin read-only.
- Targeting rules/segments and rollout ranges in scope.
- Excluded security-sensitive or production flags.
- Request rate, duration, and modification limits.
- Stopping criteria, contacts, and rollback.
- Audit references and how evidence is stored without secrets/PII.

Safe verification steps:

1. Reconcile the flag inventory with runtime projects/environments and source of truth.
2. Inspect SSO/MFA, member lists, role mappings, and admin permissions.
3. Verify client keys lack server/admin privileges and server keys do not appear in client artifacts.
4. Verify pipeline tokens can modify only assigned environments.
5. Test targeting with positive/negative mock tenant and user contexts.
6. Verify backend authorization still blocks APIs when client flags are manually forced on.
7. Test defaults/fallbacks upon SDK timeouts, network loss, or key revocation.
8. Verify rollout bucketing is stable and does not inadvertently mix tenants.
9. Verify audits record actor, before/after, approval, and timestamp.
10. Test rollbacks/kill switches in staging per runbooks.
11. Verify contexts and analytics contain no out-of-policy PII/secrets.
12. After remediation, repeat tests and update the inventory.

Do not alter production flags, toggle payment/export features, or activate kill switches during routine testing. Use test projects/environments and synthetic data; emergency changes require separate owners and approvals.

## 29. Responding when a feature flag is modified without authorization

When unexpected production flag toggles, leaked SDK keys, or cross-tenant mistargeting occur, determine affected configurations, consumers, and exposure windows.

Response process:

1. Identify provider, organization/project, environment, flag ID, and timestamp.
2. Preserve audit history, management API events, CI/CD runs, and identity logs.
3. Identify affected actors, keys/tokens, rules, segments, rollouts, and consumers.
4. If needed, roll back to a verified configuration version or pause the flag per runbook.
5. Revoke exposed sessions, management tokens, or SDK credentials; rotate related keys.
6. Verify backend authorization and data access were not bypassed via the flag.
7. Inspect business logs to determine which users/tenants received which behaviors.
8. Check whether experiment/analytics events were spoofed or lost.
9. Restore approved rules/segments and verify server/client evaluation.
10. Update RBAC, approvals, alerts, inventory, and lifecycle records.

Do not merely roll back a flag if a pipeline or automation still holds the erroneous change; controllers may reapply it. Remediate the desired-state source, compromised identities, and all affected environments.

## 30. Risk prioritization and management metrics

Prioritize based on flag impact, consumer scope, modification permissions, context sensitivity, and failure behavior.

| Factor | Evaluation questions |
|---|---|
| Impact | Does the flag control UI, payments, identity, data export, or security controls? |
| Scope | How many applications, tenants, and users are affected? |
| Identity | Who can modify production rules, segments, and keys? |
| Credentials | Do server keys/management tokens have appropriate scopes and rotation? |
| Evaluation | Is the flag evaluated on client or server, and is context trustworthy? |
| Authorization | Does the backend enforce permissions independently of the flag? |
| Targeting | Could rules/segments include unintended subjects? |
| Failure mode | Do caches/fallbacks maintain safe behavior on service errors? |
| Change control | Do production changes have approval, auditing, and rollback? |
| Lifecycle | Do temporary flags have owners, expirations, and cleanup? |

High-priority scenarios typically include:

- Flags capable of disabling authentication, authorization, auditing, or security validation.
- Production targeting changes lacking an owner/approval.
- Management tokens or server keys inside client artifacts/repositories.
- Client-side flags used as API/data access controls.
- Segments or contexts spoofable by clients to unlock features for other tenants.
- Dev pipelines holding permissions to edit production.
- Kill switches activatable by many uncontrolled users.
- Fallbacks or cached configs continuing risky features after a kill switch flips.
- Contexts/analytics containing PII or secrets beyond intended scope.

Trackable metrics:

| Metric | Meaning |
|---|---|
| Percentage of flags with owner, purpose, and expiry | Measures governance |
| Number of security-sensitive production flags | Identifies high-protection scope |
| Percentage of admins using SSO/MFA | Measures identity protection |
| Number of principals with production edit rights | Tracks blast radius |
| Percentage of keys separated by app/environment | Measures credential isolation |
| Count of management/server keys found in client artifacts | Detects secret leakage |
| Percentage of production changes with approval and audit | Measures change control |
| Percentage of sensitive APIs with independent authorization | Measures separation of flags from access control |
| Percentage of SDKs with tested fallback/cache behavior | Measures resilience |
| Count of stale/expired flags | Tracks lifecycle debt |
| Percentage of context fields classified and minimized | Measures privacy |

Each metric needs a defined scope, denominator, data source, and cadence. Do not gauge security solely by managed flag counts or rollout counts; evaluate permissions, consumers, and actual behavior.

## 31. Practical example: rolling out an invoice export feature

A billing platform uses the feature flag `invoice-export-v2` to enable a new export UI and API for enterprise customers. The flag is evaluated in both the browser and backend. During review, the team found the UI hides the export button when the flag is false, but the API only checks the flag without verifying tenant export permissions; a developer holds rights to edit production targeting; and the server SDK key sits in frontend build variables.

| Observation | Risk | Remediation direction |
|---|---|---|
| API relies solely on the flag | Users can call the API directly or forge client state | Enforce role/tenant authorization on the backend |
| Developer edits production directly | Can enable features for tenants outside the pilot | Separate roles and require approval |
| Server SDK key in frontend build | Can leak a high-privilege credential | Revoke key, rotate, and use properly scoped client key |
| Targeting uses client-sent tenant ID | Can spoof tenant context | Derive tenant from authenticated identity/session |
| Flag lacks expiration | Accumulates stale flags and old rules | Assign owner, review date, and cleanup plan |

The team revoked the server key, issued a new backend key, used a client-side key matching the product's public scope, updated the API to enforce export permissions independently, and switched targeting context to authoritative sources. Production flags were protected with approvals; auditing and rollback were tested in staging. Testing confirmed toggling the client flag cannot grant export rights to unauthorized tenants.

This example shows that feature flags manage rollouts but do not replace security policies. When a flag simultaneously controls the UI and serves as proof of authorization, a configuration change becomes privilege escalation.

## 32. Common mistakes

- **Treating feature flags as authorization:** clients can tamper with state or call APIs directly.
- **Sharing admin accounts:** eliminates traceability and widens blast radius.
- **Granting project admin to all developers:** opens production edit rights broader than needed.
- **Putting server keys in browsers/mobile apps:** exposes high-privilege credentials.
- **Treating all SDK keys as equally secret or equally public:** ignores actual permissions and product scopes.
- **Using client-sent tenant IDs:** allows targeting the wrong subjects.
- **Omitting fallbacks:** service outages can cause unpredictable behavior.
- **Using one default for every flag:** ignores feature-specific impact.
- **Flipping kill switches without auditing:** can cause outages or conceal activity.
- **Not reviewing segments:** group membership edits can expose features unintentionally.
- **Leaving temporary flags forever:** increases complexity and stale rule risk.
- **Not protecting management API tokens:** pipelines or scripts can alter production flags.
- **Sending PII into contexts/analytics:** expands data processing beyond purpose.
- **Not testing caches and stale configs:** kill switches may not take effect uniformly.
- **Assuming provider audits are sufficient:** correlate with IdP, CI/CD, and application evidence.

## 33. Feature flag service management checklist

- [ ] Organizations, projects, environments, flags, rules, segments, and consumers are inventoried.
- [ ] Every flag has an owner, purpose, impact classification, and lifecycle date.
- [ ] Control plane and evaluation plane are distinguished and protected separately.
- [ ] Admins use SSO/MFA, named accounts, and least-privilege RBAC.
- [ ] Permissions for viewing, editing rules, enabling production, managing keys, and org admin are separated.
- [ ] Dev/staging identities cannot edit production outside approved workflows.
- [ ] Client SDK keys and server SDK keys are classified by actual permissions.
- [ ] Server keys and management tokens reside in a secret manager, never in client artifacts.
- [ ] Keys are separated by app/environment with rotation/revocation.
- [ ] Flags are not used as authentication/authorization boundaries.
- [ ] Targeting contexts come from trusted sources; tenants/roles are never client-asserted.
- [ ] Segments have owners, scopes, freshness checks, and reviews.
- [ ] Rollout bucketing is stable and tested under the user/tenant model.
- [ ] Kill switches have owners, approvals, auditing, and runbooks.
- [ ] Default/fallback/cache behaviors are defined per flag impact.
- [ ] Client-side configs contain no unnecessary internal rules or data.
- [ ] Contexts/analytics are minimized and free of out-of-policy secrets/PII.
- [ ] Remote configs enforce schemas, validation, allowlists, and versioning.
- [ ] Production changes require approval, before/after evidence, and rollback.
- [ ] CI/CD/GitOps tokens are minimally scoped with drift detection.
- [ ] SDKs/dependencies have pinned versions, CVE tracking, and updates.
- [ ] Integrations/bots lack flag-edit rights beyond need.
- [ ] Stale flags, segments, and keys are reviewed/cleaned up.
- [ ] Auditing covers admins, flags, rules, segments, keys, approvals, and automation.
- [ ] Testing is scoped, uses synthetic data, and avoids unapproved production changes.
- [ ] Inventory maintains evidence, review dates, exceptions, and lifecycle statuses.

A feature flag service is a control plane capable of changing running application behavior. When organizations restrict administrative privileges, classify SDK keys, verify targeting contexts, keep authorization on the backend, control rollouts/kill switches, protect analytics data, and monitor every change, feature flags support agile operations without becoming privilege bypass paths or unauthorized production changes.
