# Feature Gating by Product Edition or Subscription Plan

A software product may offer multiple editions or service plans with different feature sets and usage quotas. For instance, a basic plan allows a fixed number of projects, a professional plan adds advanced analysis, and an enterprise plan includes custom governance and integration policies. When designing the system, these restrictions must be modeled as explicit policies, enforced consistently on the backend, and tested within continuous development workflows.

In a code quality inspection system, several capabilities can vary by plan: number of analyzed repositories, scan frequency, history retention window, advanced security rules, compliance reporting, governance integrations, or shared quality profile management. The architecture must ensure users only access features entitled to their organization while allowing developers to deploy, test, and extend the product safely.

## 1. Why Do Products Gate Features by Plan or Edition?

Feature gating is part of the product and operational model. It enables organizations to offer service tiers matched to differing needs, infrastructure costs, support commitments, and governance requirements.

Common reasons include:

- **Product value differentiation:** basic tiers cover core needs; higher tiers add automation, deep reporting, or specialized integrations.
- **Resource control:** repository counts, scan counts, user seats, report storage size, or retention duration directly impact infrastructure cost.
- **Service commitments:** tiers may differ in SLAs, priority support, dedicated deployment regions, or data retention policies.
- **Governance and compliance:** enterprise customers may require SSO, audit logs, centralized management, advanced RBAC, or data policies.
- **Packaging by deployment environment:** Community, Self-hosted, and Cloud editions may have different capabilities or operational models.

Restrictions must be reflected clearly in the product's functional contract. If the UI advertises a feature yet the API fails to communicate entitlement status or denial reasons, users get confused and support teams struggle to resolve requests.

A solid design must answer: which plan is the organization on, what is that plan allowed to do, how are quotas calculated, what happens when limits are exceeded, and when do plan changes take effect?

## 2. Distinguishing Software Version, Edition, Plan, Entitlement, Permission, and Feature Flag

These concepts frequently appear together yet carry distinct meanings. Conflating them easily introduces authorization bugs or makes releases hard to control.

| Concept | Meaning | Example | Decision Point |
|---|---|---|---|
| Software version | Technical release of the application | 4.2.1, 5.0.0 | Build and release pipeline |
| Edition or product edition | Packaged or deployed product variant | Community, Enterprise, Self-hosted | Product config or license |
| Service plan/package | Commercial bundle of benefits subscribed by a customer | Basic, Pro, Business | Subscription/entitlement system |
| Entitlement | Specific benefit granted to an organization or account | advanced_security_scan, history_retention_days=90 | Entitlement management service |
| Permission/role | User privileges within an organization scope | Admin can edit quality profiles | Authentication and authorization system |
| Feature flag | Toggle enabling/disabling or controlling rollout of a feature | Enable new analysis UI for 10% of orgs | Release control system |
| Quota/limit | Measurable and consumable allowance | Up to 20 repositories or 100 scans per month | Quota/usage service |

Example: the Pro plan may grant the advanced_security_scan entitlement. However, only users with an appropriate role may modify scan configurations. A feature flag may temporarily disable a new UI during rollout even though the customer holds contractual entitlement to the feature.

Access decisions can be framed as three independent questions:

1. Does the deployed product support this capability?
2. Does the current organization hold the appropriate entitlement or quota?
3. Does the current user have permission to perform the action?

Feature flags add an operational question: is the feature currently enabled for this organization or user group in this rollout wave?

Never use a UI flag to substitute for product entitlements or authorization. Hiding a button on the frontend does not prevent users from calling the API directly.

## 3. Entitlement Model for Capabilities and Limits

An entitlement is a structured representation of benefits granted to an organization. Rather than scattering plan-name checks across modules, the system should have a single place translating product plans into concrete entitlements.

### 3.1. Two Categories of Entitlements

**Capability entitlements** specify whether a feature is permitted:

- advanced_security_scan: advanced security analysis.
- shared_quality_profiles: sharing quality profiles organization-wide.
- audit_log_export: exporting audit logs.
- sso_integration: single sign-on integration.
- compliance_reports: generating compliance reports.

**Limit entitlements** specify quantity or usage bounds:

- max_repositories: number of connected repositories.
- max_concurrent_scans: number of simultaneous scans.
- monthly_scan_credits: scan credits per billing cycle.
- history_retention_days: number of days history is retained.
- max_team_members: maximum number of members.

Separating these two categories lets APIs express constraints accurately. A capability can be granted while still subject to usage limits—for example, an organization may run advanced analysis yet be capped at 50 scans per month.

### 3.2. Example Entitlement Catalog

| Entitlement | Basic | Pro | Enterprise |
|---|---:|---:|---:|
| max_repositories | 3 | 20 | Per contract |
| max_concurrent_scans | 1 | 5 | 20 |
| advanced_security_scan | No | Yes | Yes |
| shared_quality_profiles | No | Yes | Yes |
| history_retention_days | 14 | 90 | 365 |
| audit_log_export | No | No | Yes |
| sso_integration | No | No | Yes |

The table above illustrates modeling only, not default pricing or policy. Actual values must come from the organization's approved product catalog and contracts.

Do not treat the plan name as the sole source of truth. When adjusting a limit or granting a custom override for a customer, store computed entitlements or controlled overrides along with grant source, effective timestamps, and change history.

### 3.3. Suggested Data Structures

A simple data model might look like:

~~~typescript
type EntitlementValue = boolean | number | string;

type Entitlement = {
  key: string;
  value: EntitlementValue;
  source: "plan" | "contract_override" | "trial";
  effectiveFrom: string;
  effectiveUntil?: string;
};

type OrganizationSubscription = {
  organizationId: string;
  planCode: string;
  status: "trialing" | "active" | "past_due" | "suspended" | "cancelled";
  periodStart: string;
  periodEnd: string;
  entitlements: Entitlement[];
};
~~~

In production systems, you can store plan catalogs separately, subscriptions separately, and computed entitlements separately. This avoids duplicating entire plan definitions into every organization while allowing entitlement snapshots to be preserved when contracts take effect.

Establish a clear source of truth. If a billing system manages subscriptions, the entitlement service should consume change events from it and update state securely. Business modules should read benefits solely from the entitlement service or synced data, never trusting a plan name sent by the client.

## 4. Architecture for Entitlement Enforcement

A common architecture includes these components:

- **Catalog service:** defines plans, capabilities, and limits.
- **Subscription service:** manages plans, billing cycles, payment status, and validity periods.
- **Entitlement service:** computes an organization's effective benefits, combining base plan and contract overrides.
- **Authorization layer:** combines entitlements with identity and roles to authorize specific actions.
- **Quota/usage service:** tracks usage, allocates quotas, and prevents exceeding limits.
- **Product API:** executes business logic after authorization checks.
- **Frontend:** displays available features, limit states, and upgrade paths.

### 4.1. Decision Flow

~~~mermaid
flowchart TD
    A[User invokes feature] --> B[API authenticates identity]
    B --> C[Load organization and roles]
    C --> D[Load effective entitlements]
    D --> E{Has capability?}
    E -- No --> F[Return feature unavailable error]
    E -- Yes --> G{Role permitted?}
    G -- No --> H[Return forbidden error]
    G -- Yes --> I{Quota remaining?}
    I -- No --> J[Return quota exceeded error]
    I -- Yes --> K[Execute business logic]
    K --> L[Record usage and audit]
~~~

Steps can be encapsulated in middleware or a policy service, but final enforcement must occur server-side. The frontend can call a capabilities API to decide what to render, while business APIs must independently enforce authorization.

### 4.2. Entitlement Inspection API

An endpoint returning entitlements might output normalized data:

~~~json
{
  "organizationId": "org_123",
  "plan": "pro",
  "capabilities": {
    "advanced_security_scan": true,
    "shared_quality_profiles": true,
    "audit_log_export": false
  },
  "limits": {
    "max_repositories": 20,
    "max_concurrent_scans": 5,
    "history_retention_days": 90
  }
}
~~~

The frontend uses this data to render UI state. Never accept a client-supplied field such as plan=enterprise in a request and trust it. The server must resolve the organization from the authenticated session, then look up authoritative entitlements.

The API can return stable error codes such as:

- FEATURE_NOT_ENTITLED: the organization has not been granted the capability.
- QUOTA_EXCEEDED: usage limits are exhausted.
- PLAN_INACTIVE: subscription is not in an allowed state.
- FORBIDDEN: the user lacks permission.
- FEATURE_TEMPORARILY_DISABLED: a feature flag is temporarily off.

Keep error codes distinct so the UI can provide accurate guidance. For instance, FEATURE_NOT_ENTITLED can display relevant plan upgrade info; FORBIDDEN should direct the user to an organization administrator.

### 4.3. Backend Capability Checking

The example below illustrates a policy guard:

~~~typescript
type FeatureContext = {
  organizationId: string;
  userId: string;
  roles: string[];
};

type EntitlementReader = {
  hasCapability(
    organizationId: string,
    capability: string
  ): Promise<boolean>;
};

async function requireCapability(
  context: FeatureContext,
  entitlementReader: EntitlementReader,
  capability: string
): Promise<void> {
  const allowed = await entitlementReader.hasCapability(
    context.organizationId,
    capability
  );

  if (!allowed) {
    throw new Error("FEATURE_NOT_ENTITLED");
  }
}
~~~

This only illustrates capability checking. A real endpoint also needs user authentication, membership checks, role permissions, account status checks, and quota checks. Organize these steps into explicit policies so no endpoint accidentally bypasses them.

## 5. Applying Limits in a Continuous Inspection Product

In a continuous inspection platform, plan limits can apply across multiple points in the workflow:

| Capability | Example Entitlement or Limit | Enforcement Point |
|---|---|---|
| Connect repositories | max_repositories | Repository connection and sync APIs |
| Advanced security analysis | advanced_security_scan | Scheduler and scan launch API |
| Concurrent scans | max_concurrent_scans | Queue or worker dispatcher |
| Shared quality profiles | shared_quality_profiles | Profile creation, edit, and sharing APIs |
| Result history | history_retention_days | Archival jobs and report query APIs |
| Compliance reports | compliance_reports | Report generation and export APIs |
| Audit logs | audit_log_export | Log query and export APIs |
| SSO integration | sso_integration | Configuration and login flows |

Limits must be enforced right where the impact occurs. For example, checking max_concurrent_scans only in the UI is insufficient because concurrent API requests can slip past simultaneously. A worker dispatcher or atomic quota allocator must guarantee admitted tasks never exceed limits.

### 5.1. Repository Count Limits

When an organization adds a repository, the backend must count active connections against max_repositories. The check must be safe when two repository creation requests arrive simultaneously. Reading the count and writing separately without a transaction or proper lock lets both requests see free capacity and exceed the limit.

A reliable design can use a transaction with an organization-level lock, appropriate unique constraints, or quota reservation. If repository syncing takes time, distinguish pending, active, and failed states to count quotas consistently.

### 5.2. Scan Counts and Concurrency Limits

Scans can be counted upon initiation, upon completion, or by consumed compute resources. Policy must clearly define counting semantics to prevent customer disputes.

- **Periodic quota:** scan allowances reset on each billing cycle.
- **Concurrency limit:** number of tasks allowed to run simultaneously.
- **Rate limit:** number of API requests allowed within a time window.
- **Usage-based billing:** charging or metering based on actual consumed resources.

These mechanisms are not interchangeable. An organization may have plenty of scan credits remaining yet still wait because it hit its concurrent scan limit.

When allocating quota to workers, use reservations with a refund path if the task never executes. Handle retries and duplicate events idempotently so quotas are never deducted twice.

### 5.3. Gating Advanced Rules or Reports

If a higher plan unlocks a security rule pack or compliance reports, enforce entitlements both during configuration and during analysis execution. Merely hiding rule options in the UI lets users call APIs directly or submit previously saved configs.

Previously generated results also need clear access rules. When an organization downgrades, define whether they can still view historical results, export old reports, or keep accessing previously generated data. Permission to use new features and permission to access existing assets are two separate decisions.

## 6. Designing Quotas and Handling Over-Limit Scenarios

Quotas should have explicit units, cycles, and calculation rules. Avoid publishing a generic number without specifying whether it applies per user, organization, project, or time window.

| Limit Category | Example Unit | Policy Questions to Answer |
|---|---|---|
| Resource count | Repositories, projects, members | Do deleted or inactive resources count? |
| Frequency | Requests/minute, scans/day | Is the window sliding or fixed? |
| Storage | GB stored, MB artifacts | Do backups and expired data count? |
| Concurrency | Running scans, active jobs | At limit, are new tasks rejected or queued? |
| Retention | Days | Which data is purged, cold-archived, or just hidden from UI? |
| Consumption | Credits, compute minutes | How are retries, failed tasks, and canceled tasks counted? |

### 6.1. Behavior Upon Reaching Limits

Common options include:

- **Reject new operations:** suitable when limits cannot be exceeded while preserving resource guarantees.
- **Queue requests:** suitable for background tasks, if the product clearly communicates wait times and queue ordering.
- **Controlled overage:** apply only when contracts permit overage or corresponding billing exists.
- **Switch to read-only mode:** suitable when an organization loses creation rights yet still needs to view existing assets and results.
- **Pre-threshold alerts:** notify admins when usage nears exhaustion so they can act proactively.

Never automatically delete data or terminate service simply because an organization crossed an unspecified limit. Behavior must be predictable, logged, and paired with clear remediation steps.

### 6.2. Atomic Quota API

The example below illustrates a server-side quota reservation operation. In real implementations, incrementing counters and checking limits must run inside the same transaction or an atomic command in an appropriate data store.

~~~typescript
type QuotaResult =
  | { allowed: true; reservationId: string }
  | { allowed: false; code: "QUOTA_EXCEEDED" };

interface QuotaService {
  reserve(
    organizationId: string,
    quotaKey: string,
    amount: number
  ): Promise<QuotaResult>;
}

async function startScan(
  organizationId: string,
  quotaService: QuotaService
) {
  const result = await quotaService.reserve(
    organizationId,
    "monthly_scan_credits",
    1
  );

  if (!result.allowed) {
    throw new Error(result.code);
  }

  // Create scan with reservationId to support reconciliation and refunds.
  return createScan({
    organizationId,
    reservationId: result.reservationId
  });
}
~~~

If scan creation fails after reservation, release the reservation or reconcile so quotas are not unfairly lost. If the task is retried, requests should carry an idempotency key so one logical request never triggers multiple deductions.

## 7. Upgrades, Downgrades, and Benefit Changes

Plan transitions are business events impacting usage rights and data. The system must specify effective timing and how over-limit resources are handled.

### 7.1. On Upgrade

When an organization upgrades, new entitlements may take effect immediately or at the next billing cycle depending on contract. Typical workflow:

1. Confirm the transaction or contract change is recorded by the authoritative billing system.
2. Recompute effective entitlements.
3. Emit a plan-change event and update caches.
4. Enable new capabilities once entitlements take effect.
5. Record an audit event and notify administrators of the new status.

Never grant privileges merely because the frontend received a payment success callback. The backend must verify events and subscription status against the authoritative source of truth.

### 7.2. On Downgrade or Trial Expiration

Downgrading can leave repository counts, scan usage, or history retention exceeding the new limits. The product needs explicit policies, such as:

- Blocking new resource creation until counts drop within limits.
- Letting administrators choose which resources stay active.
- Switching certain features to read-only.
- Halting new tasks while letting in-flight tasks finish within a grace period.
- Retaining historical data during a transition window before applying the new retention policy.

Never arbitrarily pick resources to delete unless the contract permits it. If data is scheduled for deletion under retention policy, send advance notifications and log timing, scope, and justification.

### 7.3. Subscription States and Product Behavior

| Status | Behavior to Define |
|---|---|
| Trialing | Trial capabilities and limits, end date, data handling after trial expires |
| Active | Plan benefits and active contract overrides currently in effect |
| Past due | Grace period, which actions are restricted, how to restore |
| Suspended | Access rights, data export, and handling of running tasks |
| Cancelled | Exact end of access, data retention policy, and reactivation |
| Expired | Post-expiration behavior and re-subscription conditions |

Status names may differ across billing providers. What matters is mapping external states into a consistent, tested, auditable entitlement policy.

## 8. Caching, Synchronization, and Entitlement Consistency

Querying a remote entitlement service on every request increases latency and introduces a runtime dependency. Caching cuts load, yet entitlement updates must propagate promptly.

Common strategies include:

- Caching by organizationId and entitlement version.
- Using short TTLs for rapidly updated data.
- Emitting EntitlementsChanged events to invalidate or refresh caches.
- Tagging snapshots with versions or revisions to detect stale data.
- Providing explicit fallback behavior when the entitlement service is unreachable.

Define policy when the entitlement service fails. For sensitive actions like exporting security data or changing admin roles, fail closed when entitlements cannot be verified. For low-risk reads, the product might honor a valid cached snapshot within bounded windows. Never apply blanket fail-open or fail-closed rules across all features without risk classification.

Plan-change events must carry unique event IDs and be processed idempotently. If a webhook is redelivered, the system must never duplicate entitlements, double quotas, or unintentionally extend validity periods.

## 9. Security and Auditability

Plan gating is part of access control. Common bugs can allow customers to access unpurchased features or read another organization's data.

Principles to enforce:

- **Enforce on backend:** every API and worker executing a feature must validate entitlements server-side.
- **Tenant binding:** look up entitlements by the authenticated organization, never by an arbitrary organization ID passed in the request.
- **Separate entitlements from roles:** plans decide which capabilities an organization purchased; roles decide which users can perform actions.
- **Protect internal APIs:** workers, webhooks, and scheduled jobs must also validate appropriate entitlement status.
- **Audit logging:** record plan changes, entitlement overrides, actor, event source, and effective timestamps.
- **Minimize info leakage:** error responses must not leak subscription details or contract data from other organizations.

An authorization check may be enforced at the submission API yet skipped in background workers. Decide whether entitlements are checked at request time, execution time, or both. For long-running tasks, policy must clarify whether mid-flight entitlement revocation lets the task finish, pauses it, or cancels it.

## 10. Testing the Plan Matrix in CI

As a product adds tiers, test paths multiply rapidly. A change might work on Pro while accidentally unlocking a feature on Basic, or strip a committed capability from Enterprise.

Build a test matrix covering:

- Plan or edition.
- Capabilities toggled on/off.
- Limits below threshold, at threshold, and over threshold.
- User roles.
- Subscription status.
- Feature flags and rollout states.
- Resource-owning tenant or organization.

### 10.1. Example Matrix

| Test Case | Plan | Role | Status | Expected Result |
|---|---|---|---|---|
| Run basic scan | Basic | Member | Active | Allowed if quota remains |
| Run advanced security scan | Basic | Admin | Active | Denied due to missing entitlement |
| Run advanced security scan | Pro | Member | Active | Allowed if role and quota permit |
| Edit shared quality profile | Pro | Member | Active | Denied if lacking permission |
| Export audit log | Enterprise | Admin | Active | Allowed |
| Create repository at limit | Basic | Admin | Active | Denied with QUOTA_EXCEEDED |
| Run feature when subscription expired | Pro | Admin | Expired | Follows published expiration policy |
| Access another tenant's data | Enterprise | Admin | Active | Denied due to tenant isolation |

Convert test tables into automated tests for policies and critical APIs. Running every combination on every commit is unnecessary. Split tests into:

- Unit tests for entitlement calculation and policy evaluation.
- Integration tests for APIs, quotas, and transactions.
- Contract tests between subscription and entitlement services.
- E2E tests for key upgrade/downgrade flows.
- Regression tests for past authorization or quota bypass bugs.

### 10.2. Quality Gate Checks for Entitlement Code

In PRs modifying plan logic, quality gates can require:

1. Tests for both entitled and unentitled cases.
2. Tests verifying roles independently of plans.
3. Tests for quota exhaustion and concurrent requests.
4. Tests for tenant isolation.
5. Tests for expired or suspended subscriptions.
6. Tests for duplicate webhooks and cache invalidation.
7. No critical API or worker path bypassing policy enforcement.

Read coverage alongside assertion quality. Executing an access-denied branch is not enough; tests must verify the exact error code, confirm zero side effects, and prove data stays untouched when access is denied.

### 10.3. Post-Release Monitoring

After rollout, teams can monitor:

- Denials due to missing entitlements.
- Quota exceeded counts and queued request rates.
- Entitlement read latency and cache hit ratio.
- Retried or failed subscription events.
- Active custom entitlement overrides.
- Cross-tenant access errors or workers running without valid entitlements.

These metrics highlight overly strict policies, slow syncs, or enforcement gaps. Never log secrets, tokens, or sensitive contract values inside metric labels or public logs.

## 11. Common Mistakes When Gating Features

| Mistake | Consequence | Fix |
|---|---|---|
| Only hiding UI buttons | API can still be invoked directly | Enforce entitlements and permissions on the backend |
| Scattering plan names across code | Hard to change plans; inconsistent logic | Use entitlement keys and centralized policies |
| Mixing entitlements with roles | Plans and user permissions cannot be managed independently | Evaluate organization capabilities and user permissions separately |
| Checking quotas with separate read-then-write | Concurrent requests can exceed limits | Use transactions, atomic counters, or reservations |
| Using feature flags as product entitlements | Toggling rollouts accidentally grants or revokes paid rights | Separate feature flags, entitlements, and authorization |
| Ignoring caches on plan changes | Customers keep old access or get wrongly blocked | Invalidate via events, versioning, and TTLs |
| Lacking downgrade policies | Over-limit data or resources lack consistent handling | Define transition windows, read-only modes, retention, and deletion rules |
| Testing only one plan | Bugs leak features across plans | Test a matrix of plans, roles, statuses, and quotas |
| Omitting audit logs for entitlement changes | Hard to trace who granted access and when | Record source, actor, revision, and effective timestamps |

## 12. Feature Gating Design Checklist

- [ ] Distinguished software version, edition, plan, entitlement, permission, and feature flag.
- [ ] Every capability and quota has an explicit key, meaning, unit, and policy.
- [ ] Authoritative data source established for catalog and subscriptions.
- [ ] Entitlements computed per organization and validity window.
- [ ] Backend checks entitlements before executing actions.
- [ ] Frontend uses entitlements strictly for presentation, never as a security boundary.
- [ ] Roles and entitlements are evaluated independently.
- [ ] Quotas allocate safely under concurrent requests and retries.
- [ ] Clear policies exist for upgrades, downgrades, expiration, and past-due states.
- [ ] Caches use versions, TTLs, and sync mechanisms when benefits change.
- [ ] Webhooks and subscription events are processed idempotently.
- [ ] Audit logs capture plan changes and entitlement overrides.
- [ ] CI tests the matrix of plans, roles, states, quotas, and tenants.
- [ ] Quality gates inspect critical APIs and worker paths.
- [ ] Metrics track entitlement denials, quota exhaustion, caching, and sync health.
- [ ] Policies for historical data and resources upon downgrade are clearly published.

Feature gating by edition or plan is an architectural decision tying together access control, resource limits, and service commitments. When the entitlement model is centralized, the backend enforces it consistently, quotas are managed safely, and plan transitions are handled explicitly, a product can scale across multiple tiers while preserving security and operability. Testing matrices in CI alongside operational metrics catch privilege leaks, quota bypasses, and cross-tier regressions early.
