# Setting Quotas, Cost Limits, and Permitted Service Catalogs

## 1. Why Do Multi-Team Policies Need Quotas, Budgets, and Permitted Catalogs Together?

An **Internal Developer Platform (IDP)** is an internal product that helps developers self-create services, provision resources, and deploy through **golden paths**. When an IDP serves only a single pilot team, letting everyone create environments feels convenient. However, once dozens of teams share cloud accounts, Kubernetes, CI/CD, managed databases, and external SaaS tools, that convenience must be paired with an explainable and enforceable control model.

Suppose two teams, **checkout** and **fulfillment**, both hold permissions to create staging PostgreSQL databases. A checkout developer opens multiple pull requests, each automatically creating a preview environment and database. Simultaneously, a buggy CI workload sends hundreds of repeated requests, the cloud provider approaches its instance quota, and this month's billing export is only current up to yesterday. If the IDP merely hides the "Create large database" button in the portal, it cannot stop scripts, bots, or workflows from generating unintended resources.

Three distinct mechanisms must be differentiated:

- **Quota:** limits the **quantity of resources or technical usage** by tenant, team, environment, service type, profile, or time window. For example, at most three active previews per team.
- **Cost limits and budgets:** constrain or regulate **actual, committed, or projected spending**, paired with alerting, approval, and threshold-breach policies. For example, a product's monthly staging budget.
- **Permitted service catalog (service allowlist/entitlement catalog):** defines **which capabilities, templates, resource kinds, providers, versions, and profiles** a tenant or actor is allowed to use in a specific context. For example, staging may only use `small`/`medium` PostgreSQL in approved regions, not high-capacity databases or unvetted experimental services.

A request may proceed only when **the catalog entitles the action**, **identity and permissions are valid**, **quotas have capacity**, and **cost/budget rules are satisfied**. These are related decisions, yet they should not be collapsed into a single `allowed=true` flag without a reason.

Within the **Multi-Team Policies** chapter of the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, this lesson covers end-to-end design from policy to enforcement: tenant hierarchy, atomic quota reservations, cost estimation, accounting, service entitlements, approvals, provider integration, and measuring developer experience.

> **Principle:** A quota/cost chart on the portal is only a **projection for visibility**. Limits that govern creating, modifying, or deleting resources must be checked and reserved on the **authoritative write path** before workers execute side effects, and reconciled against actual resources.

## 2. Vocabulary and Boundaries to Align On

| Concept | Meaning | Example | What Not to Infer |
| --- | --- | --- | --- |
| Tenant | Governance unit for permissions, resource ownership, and quotas | product `checkout` | Tenant does not necessarily equal team or cloud account |
| Resource quota | Limit on count/capacity of a resource type | 10 active managed DBs | Not an exact monetary limit |
| Rate limit | Limit on request frequency | 20 create attempts/hour | Does not replace active-resource quotas |
| Concurrency limit | Limit on simultaneously running jobs | 3 provisioning jobs/team | Does not cap total DBs created |
| Soft limit | Threshold triggering warnings or review | 80% of monthly budget | Does not necessarily block immediately |
| Hard limit | Enforced cap at evaluation time | 3 active previews/team | Does not guarantee provider has no out-of-IDP resources |
| Budget | Target spending cap for a period/scope | monthly staging budget | Does not mean cloud spending is hard-locked |
| Actual spend | Cost recorded by billing source | figures through end of prior day | Usually not real-time |
| Committed/allocated cost | Projected/reserved cost for active resources | capacity reservation for DB | Not identical to final invoice |
| Forecast | Estimated future spending | expected month-end spend | Subject to pricing, traffic, and discount variance |
| Service entitlement | Permission to use a capability/profile | tenant allowed `ManagedPostgres` small | Does not mean every tenant developer can create it |
| Catalog entry | Description of a service/template and guides | PostgreSQL golden path | Presence in catalog does not mean permitted in production |
| Approval | Decision granting an exception/action | approve `large` profile prod DB | Does not replace quota reservation or provider IAM |
| Reservation | Temporary capacity hold before provisioning | one preview slot | Requires TTL, state transitions, and reconciliation |
| Usage ledger | Ledger tracking resources occupying limits | active DBs, reserved CPU | Does not prove provider finished provisioning |
| Chargeback/showback | Recording or allocating costs to units | costs by product/cost center | Does not automatically grant admin rights over resources |

### 2.1. There Are at Least Three Types of "Insufficient"

1. **Insufficient permissions:** caller lacks a grant for the action/tenant/resource.
2. **Insufficient capacity:** tenant exhausted its quota, provider hit its limit, or worker queues are saturated.
3. **Insufficient budget:** projected or actual spend violates financial rules.

Returning "You do not have permission" for a request rejected due to quota is misleading. Conversely, a policy-violating request cannot be permitted merely because the user has plenty of budget remaining.

### 2.2. Separating Technical Limits from Financial Limits

A PostgreSQL instance may count as "1 DB" while varying vastly in cost by profile, region, storage, backups, HA, and traffic. Therefore, **a DB-count quota** cannot fully replace a budget. At the same time, a budget cannot protect a system from running out of IP addresses, provider API throttling, or CPU scheduler slots if resource limits are unmanaged.

## 3. Defining Scopes: Organization, Product, Team, Environment, and Resource

A company may organize scopes as follows:

- **Organization `retail`:** data residency guardrails, aggregate spending ceiling, cloud account permissions.
- **Product `checkout`:** dedicated budget, staging database quotas, and permitted services.
- **Team `checkout-backend`:** separate preview quotas, concurrency limits, and role grants.
- **Environment `staging`/`production`:** distinct profiles and approvals.
- **Service `checkout-api`:** owner, resource bindings, and specific requirements.
- **Provider/account/region:** actual capacity/quotas of cloud or SaaS, potentially shared across multiple tenants.

Not every organization needs all six dimensions. What is essential is that **every request carries a validated tenant context** to determine the relevant set of policies and quotas.

### 3.1. An Example Quota Tree

~~~mermaid
flowchart TB
    Org["Organization: retail | total budget / provider limits"] --> ProductA["Product: checkout | budget and DB quota"]
    Org --> ProductB["Product: fulfillment | budget and DB quota"]
    ProductA --> TeamA["Team: backend | previews and CI concurrency"]
    ProductA --> TeamB["Team: frontend | previews and CI concurrency"]
    ProductB --> TeamC["Team: logistics | previews and CI concurrency"]
    TeamA --> Env["Service/environment request"]
    Env --> Provider["Executing cloud account / region"]
    Policy["Global security & regional policies"] -. "Applies across hierarchy" .-> Org
    Policy -. "Restrictions" .-> Env
~~~

This diagram shows a **logical policy hierarchy**, not a guarantee that each team's cloud account is isolated. Provider quotas often sit along a **orthogonal dimension**: multiple products may share a cloud account, requiring total account usage control in addition to product quotas.

### 3.2. Parent Policies Cannot Be Arbitrarily Relaxed by Children

For example, the parent forbids unencrypted production resources; a product can choose a stricter profile, yet cannot disable the encryption requirement. A soft budget at the organization level does not automatically become a hard budget for every child unless explicitly specified. **Policy precedence**, how deny/allow combine, and approved exceptions must be defined.

### 3.3. Do Not Use Names as Authority Keys

Tenant IDs, team IDs, cost center IDs, and logical resource IDs should remain stable when a team is renamed. Aliases/display names serve the UI; the quota ledger and audits must bind to **immutable scope identifiers**. If renaming a team resets its quota, a tenant could accidentally or intentionally bypass prior limits.

## 4. Combining Three Decisions: Entitlement, Quota, and Cost

Treat a staging `ManagedPostgres` creation request as a conditional decision chain:

1. **Identity/ownership:** Does the caller hold permissions on the product/team/service?
2. **Service entitlement:** Is the product allowed to use `ManagedPostgres` and this profile/region?
3. **Security policy:** Do the environment and data classification require encryption/backups/networking?
4. **Quota:** Are DB count, storage capacity, active operations, and provider capacity available?
5. **Budget/cost:** Is expected spend within limits, or does it require a warning or approval?
6. **Commit intent:** Can the operation be persisted and the reservation durably held?
7. **Execute:** Worker uses the approved module/profile/provider identity without letting payloads alter scope.
8. **Verify/reconcile:** Actual resource reaches Ready conditions and is recorded in the ledger, inventory, and catalog.

~~~mermaid
flowchart TD
    User["Developer / CLI / CI"] --> API["IDP self-service API"]
    API --> Identity["Verify subject, tenant, owner, action"]
    Identity --> Ent["Service entitlement & profile allowlist"]
    Ent --> Guard["Security/region/environment policy"]
    Guard --> Quota["Atomic quota reservation"]
    Quota --> Budget["Cost estimate + budget decision"]
    Budget --> Decide{"Permit, approval, deny?"}
    Decide -->|"Deny"| Reject["Structured error + guidance"]
    Decide -->|"Needs approval"| Approval["Approval request + reservation policy"]
    Approval --> Ops["Durable operation + outbox"]
    Decide -->|"Permit"| Ops
    Ops --> WF["Workflow + provider adapter"]
    WF --> Provider["IaC / cloud / Kubernetes"]
    Provider --> Verify["Observe + verify Ready"]
    Verify --> Ledger["Usage, cost commitments, inventory reconciliation"]
    Ledger --> Status["Operation status + audit + UX"]
~~~

**Note:** The ordering between *reservation* and *approval* may vary depending on lock-in duration, TTL, and product needs; a request awaiting approval for a long time should not hold quota indefinitely. The diagram illustrates logical checkpoints, **not a claim that quota and operation databases automatically share a transaction**. When in separate stores, a protocol ensuring consistency/compensation is required.

## 5. Designing the Permitted Service Catalog

An IDP's **service catalog** may list available services and usage documentation. However, the **entitlement catalog** must answer a different question: **which capabilities, profiles, and conditions** are a specific tenant, actor, and environment allowed to request?

### 5.1. Versioned Capability Definitions

A capability should describe:

- Stable capability ID, name, and purpose.
- Resource kind and golden path/template version.
- Supported profiles and technical attributes.
- Supported environments/regions/providers.
- SLO or completion contract: accepted, provisioned, Ready, smoke tests.
- Data classification, networking, retention, and backup requirements.
- Cost model or unit-cost reference.
- Owner/on-call, docs, and lifecycle (`experimental`, `supported`, `deprecated`, `retired`).
- Executable create/update/delete/observe actions.
- Approval and exception conditions.

For example, the `checkout` product may see "Managed PostgreSQL" in the catalog, while the backend only permits `postgres-small` in staging. The UI should show restricted options with explanations rather than hiding information and forcing users to guess.

### 5.2. Allowlists Must Follow Contextual Combinations

Do not write a generic rule like "checkout may use databases" when production, regions, and data classifications carry different risks.

| Capability | Environment | Permitted Profiles | Additional Conditions |
| --- | --- | --- | --- |
| HTTP API template | Development/staging | `basic`, `hardened` | Valid owner team |
| ManagedPostgres | Development | `small` | TTL and storage cap |
| ManagedPostgres | Staging | `small`, `medium` | Quotas, backup policy |
| ManagedPostgres | Production | `medium`, `ha-approved` | Approval, encryption, DR profile |
| Preview environment | PR sandbox | `small` | Max TTL, per-team quota |
| Object storage | Staging | `internal-only` | Encryption, bucket ownership |
| External SaaS integration | By tenant | `approved integrations` | Data classification and contract |
| Experimental managed service | Production | None | Not provisioned in production by default |

Profile names are **examples**. Allowlists must not rely solely on provider marketing names: they must map to modules/versions/regions and control actual configurations so users cannot upgrade classes via another field.

### 5.3. Catalog Visibility and Entitlement Are Two Lifecycles

A capability can be:

- **Discoverable**, yet not yet permitted due to beta status or missing approval.
- **Permitted for new creation**, with approved profiles.
- **Deprecated**, where existing resources operate normally while new creates are blocked.
- **Retired**, rejecting creates with a migration/decommission plan.
- **Production-restricted**, even while staging works normally.

Separating **visibility** from **create eligibility** lets developers see what options exist and how to request access, rather than seeing "service unavailable" when the service actually exists.

## 6. Modeling Entitlements as Verifiable Policies

A logical YAML example:

~~~yaml
# Illustrative service entitlement, not a standard schema for a specific product.
entitlement:
  id: checkout-postgres-staging-v3
  version: 3
  tenantId: tnt-checkout
  capabilityId: managed-postgres
  permittedActions: [create, observe, resize-request]
  environments: [development, staging]
  allowedProfiles:
    - postgres-small
    - postgres-medium
  allowedRegions:
    - approved-region-1
  constraints:
    encryptionRequired: true
    backupPolicy: staging-standard
    publicEndpointAllowed: false
    storageGiBMax: 200
  governance:
    approvalRequiredFor:
      - resize-beyond-medium
    ownerTeamId: team-checkout-backend
    expiresAt: "2027-06-30T00:00:00Z"
  status: ACTIVE
~~~

An **entitlement** like this must not be self-granted by users sending a different profile. The backend must load the authoritative record, verify **version, status, and expiry**, and combine it with actor permissions, quotas, and budgets.

### 6.1. Deny by Default for Sensitive Capabilities

For new services, beta providers, high-cost/high-risk profiles, or data-impacting resources, defaulting to **forbidding creation until approved** is generally safer than "anything in the catalog can be used by anyone."

However, default deny must come with **a clear path to request permissions/quotas**. If every minor action requires filing a ticket, the IDP fails its self-service goal.

### 6.2. Parent Policies and Exceptions

Suppose the organization prohibits unencrypted databases. Product `checkout` cannot expand its allowlist to permit `unencrypted-large`. If exceptions are allowed, they must carry **approvals, scopes, reasons, expirations, and audits**, and must never override non-waivable organizational guardrails.

### 6.3. Avoid Fragmented Policies

Do not maintain three independent lists:

- Portal holding one profile list.
- CLI holding a different hard-coded enum.
- Workers picking profiles via cloud provider defaults.

A **versioned capability registry** paired with policy evaluation should drive form options, CLI validation, and server-side enforcement. The frontend may cache for UX, yet the server must verify at write time.

## 7. Classifying Quotas: What Needs to Be Capped?

A well-designed quota policy spans multiple dimensions, not just resource counts.

### 7.1. Existing Resource Counts

- Active databases, preview environments, repositories, or buckets.
- Production services, public endpoints, or domain records.
- Shared resources by owner/consumer allocation.

### 7.2. Capacity and Performance

- Kubernetes CPU/memory requests or limits.
- Storage GiB, IOPS tiers, network egress allowances.
- Concurrent builds/jobs or runner minutes.
- Connection pools, API tokens, message topics, partitions.

### 7.3. Rate and Concurrency

- Rate limits on create/update calls per minute/hour.
- Concurrent provisioning operations.
- Workflow steps simultaneously calling a single provider account.
- Catalog/query API read rates when a tenant generates abnormal traffic.

### 7.4. Lifecycle Duration

- TTLs for previews, dev DBs, or sandboxes.
- Maximum duration for holding an incomplete reservation.
- Backup/log retention per policy.
- Maximum time a resource without a valid owner may exist before review.

### 7.5. Hard and Soft Limits

| Type | Typical Behavior | Example |
| --- | --- | --- |
| Hard count | Reject creates when exceeded | 3 active previews/team |
| Hard capacity | Reject or require smaller profile | 16 vCPU requested/team staging |
| Hard concurrency | Queue or stop accepting extra jobs | 2 concurrent DB provisionings |
| Rate limit | Return 429/backoff or queue | 10 create attempts/minute |
| Soft budget | Warn, require review | 80% of monthly budget |
| Hard budget admission | Block new requests per forecast rules | Projected spend exceeds policy ceiling |
| Provider quota | Provider rejects when exceeded | Cloud account instance cap |
| Governance limit | Deny if outside allowlist | No public endpoints in staging |

A hard budget admission **does not guarantee the actual bill will never exceed the ceiling**, because already-running resources continue accruing charges, prices shift, and billing data lags. Communicate this limitation directly in the product model.

## 8. Quota Hierarchy and Usage Accounting

For example, organization **retail** allows up to 40 active previews, product **checkout** up to 12, team **checkout-backend** up to 4, and the staging cloud account allows up to 50 namespaces under internal management limits.

One preview from `checkout-backend` occupies:

- 1 unit in the team quota.
- 1 unit in the product quota.
- 1 unit in the organization quota.
- 1 slot in the relevant capacity/account pool.

**That is not erroneous double-counting:** the same resource is counted **once in each distinct quota scope**. Double-counting bugs occur when a resource is counted twice **within the same scope** due to having two team maintainers or duplicate events.

### 8.1. Usage States

Distinguish at least:

- **RESERVED:** slot held for an operation not yet provisioned.
- **ACTIVE:** resource exists and continues occupying quota.
- **RELEASING:** deletion requested, provider deletion not yet verified.
- **RELEASED:** quota freed after meeting verification conditions.
- **UNCERTAIN:** unclear whether the provider created/deleted it; reconciliation required.
- **EXEMPT/LEGACY:** resources with exceptions or incomplete ledger onboarding; must not be silently ignored in capacity planning.

Do not release a slot the moment a user clicks Delete if the cloud resource still exists and consumes capacity. Counting failed resources depends on policy: if a real DB/bucket still exists, it generally must **occupy usage** until cleanup is proven.

### 8.2. Quotas by Resource Class and Metric

~~~yaml
# Illustrative QuotaPolicy across scopes.
quotaPolicies:
  - scope: organization
    scopeId: org-retail
    metric: preview.active_count
    hardLimit: 40
  - scope: product
    scopeId: tnt-checkout
    metric: preview.active_count
    hardLimit: 12
  - scope: team
    scopeId: team-checkout-backend
    metric: preview.active_count
    hardLimit: 4
  - scope: product
    scopeId: tnt-checkout
    metric: managed_postgres.storage_gib
    hardLimit: 700
  - scope: team
    scopeId: team-checkout-backend
    metric: provision.concurrent
    hardLimit: 3
~~~

Policies can include **effectiveFrom, version, owner, and exceptions**. When lowering a limit below current usage, choose explicit behavior (grandfathered, deny new creates, usage-reduction plan) instead of automatically deleting resources.

## 9. Atomic Quota Reservations Under Concurrent Requests

The hardest part is **concurrently checking and reserving quotas**. Two developers or CI jobs may read "one slot left" at nearly the same instant and both proceed to create.

### 9.1. The Classic Race Condition

If the flow is:

1. Query current usage.
2. If less than limit, return Permit.
3. Send create to provider.
4. Increment counter afterward.

Then two requests can both observe usage below the limit and both succeed. The result is an exceeded quota, even though each request individually "checked."

### 9.2. Reserve-if-Capacity

A **quota ledger** can provide an atomic operation:

**Reserve(scope set, demand vector, request key) → reservation ID or QUOTA_EXCEEDED**

Requirements:

- Enforce uniqueness by semantic request/operation key.
- Account for active usage plus unreleased reservations.
- Compare limits across all impacted scopes.
- Atomically record the reservation and increment counters in a single transaction or equivalent mechanism.
- Never hold a partial reservation when another scope lacks capacity.
- Store TTL, state, logical resource ID, and version for reconciliation.
- Return the same reservation ID on request retries without deducting quota again.

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant API as IDP API
    participant Policy as AuthZ + catalog entitlement
    participant Ledger as Quota ledger
    participant DB as Operation store
    participant WF as Workflow
    participant Cloud as Resource provider

    Dev->>API: POST create preview with idempotency key
    API->>Policy: Verify actor, tenant, target, profile
    Policy-->>API: Permit + effective quota scopes
    API->>Ledger: Reserve atomically at org/product/team
    alt Quota available
        Ledger-->>API: reservationId
        API->>DB: Persist operation + outbox
        DB-->>API: operationId
        API-->>Dev: 202 Accepted + operationId
        DB-->>WF: Durable workflow event
        WF->>Cloud: Ensure preview by stable logical ID
        Cloud-->>WF: provider reference + status
        WF->>Ledger: Convert reservation to active usage
        WF->>DB: Save verified outputs and status
    else Quota exceeded
        Ledger-->>API: QUOTA_EXCEEDED
        API-->>Dev: Structured denial + next action
    end
~~~

**Design point requiring dedicated handling:** if the ledger and operation store are two separate databases, reserve-then-persist is **not atomic across both systems**. Use a single transaction in shared storage, or **TTL-bound reservations + saga/compensation + reconciliation**, ensuring a slot is not held forever if the API crashes between steps. Do not claim exactly-once effects.

### 9.3. SQL Simulating a Quota Counter

~~~sql
-- Illustrative DDL; production requires proper transaction isolation, locks,
-- tenant scoping, auditing, and a unique request table.
CREATE TABLE quota_counters (
    scope_type TEXT NOT NULL,
    scope_id TEXT NOT NULL,
    metric TEXT NOT NULL,
    hard_limit BIGINT NOT NULL,
    used_units BIGINT NOT NULL DEFAULT 0,
    reserved_units BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (scope_type, scope_id, metric),
    CHECK (used_units >= 0),
    CHECK (reserved_units >= 0),
    CHECK (hard_limit >= 0)
);

CREATE TABLE quota_reservations (
    reservation_id TEXT PRIMARY KEY,
    semantic_request_key TEXT NOT NULL UNIQUE,
    tenant_id TEXT NOT NULL,
    logical_resource_id TEXT NOT NULL,
    metric TEXT NOT NULL,
    units BIGINT NOT NULL,
    state TEXT NOT NULL,
    expires_at TIMESTAMPTZ,
    operation_id TEXT,
    CHECK (units > 0)
);
~~~

Example reservation for **one scope**:

~~~sql
-- Runs inside a transaction alongside a unique semantic request key
-- and insertion into quota_reservations in the same transaction.
UPDATE quota_counters
SET reserved_units = reserved_units + 1
WHERE scope_type = 'team'
  AND scope_id = 'team-checkout-backend'
  AND metric = 'preview.active_count'
  AND used_units + reserved_units + 1 <= hard_limit
RETURNING scope_type, scope_id, reserved_units;
~~~

If no row is returned, the request fails to reserve in this scope. **For multiple scopes**, lock/update all involved rows in a consistent order within **one transaction**, verify everything before commit, and record the reservation. The SQL example above **does not by itself solve atomic multi-scope reservations**, idempotency replay, stale usage, or transitioning `RESERVED` to `ACTIVE`; those require additional design.

### 9.4. Never Use a Dashboard as a Quota Ledger

A dashboard refreshed every five minutes may show "1 left" while three `PENDING` operations have already claimed slots. The backend must return **reservation-aware** numbers, and clicking Create must reserve at the authoritative source.

## 10. From Reservation to Usage: A Consistent State Machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> RESERVED: Policy and capacity pass
    REQUESTED --> DENIED: Policy/quota denial
    RESERVED --> PROVISIONING: Operation persisted / worker claims
    RESERVED --> EXPIRED: Request abandoned / safe expiry
    PROVISIONING --> ACTIVE: Provider resource verified
    PROVISIONING --> UNKNOWN: Provider timeout after possible side effect
    PROVISIONING --> FAILED_CLEANUP: Provision failed / cleanup needed
    UNKNOWN --> PROVISIONING: Provider state verified pending
    UNKNOWN --> ACTIVE: Provider resource exists and passes checks
    UNKNOWN --> FAILED_CLEANUP: Resource exists but cannot be used
    ACTIVE --> RELEASING: Delete or TTL authorized
    RELEASING --> RELEASED: Absence verified
    FAILED_CLEANUP --> RELEASING: Cleanup approved
    EXPIRED --> [*]
    DENIED --> [*]
    RELEASED --> [*]
~~~

This is a **reference model**, not an out-of-the-box tool state machine. In real designs, expiry may safely release only if no side effect occurred or the provider was verified. If an operation is `UNKNOWN` after a timeout, do not automatically mark it `EXPIRED` and free quota to recreate a new resource.

### 10.1. Reservation Lifecycle

- **Create:** hold capacity after policy passes and before provider side effects.
- **Renew/heartbeat:** if a valid workflow takes longer, renew the reservation within bounds.
- **Commit to active:** provider resource exists and meets usage-counting conditions.
- **Release:** when creation is rejected before side effects or deletion is verified.
- **Reconcile:** compare the quota ledger against operations and resource inventory.
- **Manual intervention:** when provider state is unknown or records mismatch, keep records with an owner and reason.

### 10.2. What Happens When an Operation Fails?

| Outcome | Safe Quota Handling |
| --- | --- |
| Validation/policy reject before side effect | Do not reserve, or release valid reservation |
| API crashes after reserve before operation commit | Compensate/TTL after reconciliation |
| CI test fails before resource creation | Release if no real resource exists |
| Cloud create times out, unknown whether DB created | Keep `UNKNOWN` and query provider first |
| DB created yet Deployment fails | DB keeps occupying usage until cleanup is confirmed |
| Preview deletion requested while provider resource remains | Keep `RELEASING`/active usage per policy |
| Resource deleted outside IDP | Reconcile inventory, verify, then adjust ledger |
| Tenant transfer | Controlled transfer of usage/reservations between scopes |

No accounting scheme is accurate if it ignores **side effects outside the IDP**. That is why quota policies must pair with resource inventory and lifecycle management.

## 11. Budget Policy: Cost Is a Delayed and Imprecise Quantity

Resource-count quotas can be enforced near creation time; **cost accounting** is typically more complex:

- Billing data may lag by hours or days depending on the provider.
- Costs depend on region, storage, requests, network egress, backups, data transfer, redundancy, and duration.
- Discounts, commitments, credits, support fees, or taxes may be recorded under varying rules.
- Previews surviving past TTL due to cleanup failures accrue unexpected charges.
- Managed service pricing and consumption shift over time.
- Shared resources may have costs allocated post-consumption.

Consequently, an admission-time **hard cost limit** should be understood as **"blocking or requiring approval for new actions based on a published cost model,"** not a promise that actual invoices will never exceed it.

### 11.1. Quantities to Separate

| Quantity | Meaning | Source |
| --- | --- | --- |
| Actual billed cost | Spend recorded in billing dataset | Provider billing/cost system |
| Accrued estimated cost | Estimated spend accrued to date | Usage telemetry + pricing model |
| Committed cost | Estimated obligation/active resources | Resource inventory + pricing |
| New action projected cost | Incremental spend from new request | Template/profile/pricing |
| Month-end forecast | Projected end-of-period spend | Actuals + usage trend + commitments |
| Allocated/shared cost | Portion allocated to tenant | Cost allocation policy |
| Budget remaining | Policy-measurable headroom | Budget source + forecast/commitments |

Never label UI figures "current cost" when billing data only covers up to the previous day. Explicitly show **as-of timestamp**, currency, accounting period, and estimate type.

### 11.2. An Illustrative Admission Formula

For a budget period, consider:

**Projected period exposure = billed-to-date + unbilled estimate + remaining commitments + incremental request estimate + safety margin**

If projected exposure exceeds the threshold, policy may block, require approval, or allow under an exception.

**Beware of double-counting:** billed-to-date and unbilled/remaining commitments must be defined over **non-overlapping** time windows or resource charges. This formula is a **mental model**, not an accounting calculation to apply verbatim on unnormalized data sources.

### 11.3. Cost Estimation by Resource Profile

A DB creation estimate should consider:

- Compute class and expected duration.
- Provisioned/actual storage and growth.
- Backups/snapshots/retention.
- High availability and read replicas.
- Network/data egress.
- Region, provider account, and pricing plan.
- TTL, environment, and cleanup policy.
- Ancillary costs: DNS, logging, metrics, secret management if material.

Estimates should record **price-model version and assumptions**, rather than returning an unexplained number. When cloud provider pricing changes, historical operations must still be auditable against the conditions in effect at the time.

## 12. Soft Budgets, Hard Admissions, and Approval Decisions

Suppose product `checkout` has a staging budget of **5,000 currency units/period**, with actuals and forecasts normalized to the same currency and accounting period.

An illustrative policy:

| Condition | Behavior |
| --- | --- |
| Under 70% of budget | Permit per normal quotas/entitlements |
| 70–85% | Permit + show warning/suggestion |
| 85–100% projected exposure | Require cost-estimate confirmation or review by profile |
| Over 100% for new resources | Deny or require approval under exception policy |
| Production incident/critical mitigation | Audited emergency approval route, never silent bypass |
| Stale billing source or missing pricing | Do not auto-permit sensitive resources; apply unknown-cost policy |

Thresholds are design illustrations; organizations must tune them using operational data and expectations. A "hard budget" can halt beneficial actions and increase support tickets; define **which operations are blocked** (create/resize) and which **remain permitted** (read, cleanup, downsize).

### 12.1. Allow Cost-Reducing Actions Even When Over Budget

If a tenant exceeds its budget, generally **permit or facilitate** actions such as:

- Deleting expired resources after verifying retention/ownership.
- Downsizing profiles/scaling down within safe bounds.
- Pausing unnecessary resources per policy.
- Viewing usage and exporting reports.

A design saying "out of budget → block all APIs" prevents developers from **cleaning up** resources that continue racking up charges.

### 12.2. Actions Requiring Approval

Approvals must capture:

- Actor, tenant, service, environment, and target logical ID.
- Requested capability/profile and rationale.
- Cost estimate and assumptions/version.
- Monetary scope or duration of the exception.
- Authorized approver, with separation of duties where needed.
- Expiry, single-use or multi-use limit, and audit trail.
- **Re-evaluation** conditions when executed after waiting.

An approval is not an "indefinite free pass"; if quota/provider capacity runs out or the profile becomes disallowed due to a new security rule, workers must still enforce effective policy.

## 13. Defining a Service Catalog with Actionable Cost Information

The catalog describes capabilities and lets developers choose appropriate paths. **What the portal displays should help users make responsible decisions**, rather than merely hiding expensive profiles.

### 13.1. Metadata per Capability

~~~yaml
# Illustrative capability metadata for a golden path.
capability:
  id: managed-postgres
  lifecycle: supported
  version: 4.1.0
  ownerTeam: platform-data
  serviceClass: stateful
  providerAdapter: cloud-postgres-adapter-v2
  profiles:
    - id: postgres-small
      environments: [development, staging]
      defaultTtlHours: 168
      quotaUnits:
        managed_postgres.active_count: 1
        managed_postgres.storage_gib: 50
      costEstimate:
        priceModel: postgres-cost-v5
        basis: 7-days-standard-usage
        requiresLivePricingCheck: true
    - id: postgres-ha
      environments: [production]
      approvalPolicy: prod-database-change
      quotaUnits:
        managed_postgres.active_count: 1
        managed_postgres.storage_gib: 200
      costEstimate:
        priceModel: postgres-cost-v5
        requiresLivePricingCheck: true
  security:
    encryptionRequired: true
    publicNetworkDisabledByDefault: true
~~~

Do not hardcode a single universal price in the file if pricing varies by account/region/discounts. Profiles can simply provide **reference costs and how to retrieve live estimates**.

### 13.2. Recommended UX for Resource Creation Forms

Forms should display:

- Allowed/disallowed capabilities by tenant/environment.
- Profiles, features, limits, and reasons why any profile is unavailable.
- Estimated period cost and key assumptions.
- Active/reserved usage and remaining quota (with freshness).
- Budget exposure and when data was last updated.
- TTL/default cleanup and owner responsibilities.
- Required approvals and how to request quota increases or exceptions.
- Status/operation ID while creation is running.

**Yet displayed numbers do not grant provisioning rights.** Upon submission, the API must re-evaluate and reserve at the authoritative source; races can happen between opening the form and submitting.

### 13.3. Actionable Rejection Messages

Instead of returning "Forbidden," return:

~~~json
{
  "error": {
    "code": "TENANT_QUOTA_EXCEEDED",
    "reason": "PREVIEW_ACTIVE_LIMIT",
    "scope": {
      "type": "team",
      "id": "team-checkout-backend"
    },
    "metric": "preview.active_count",
    "limit": 4,
    "used": 4,
    "reserved": 0,
    "retryable": false,
    "suggestedActions": [
      "delete-expired-preview",
      "request-quota-increase"
    ]
  },
  "correlationId": "corr-718"
}
~~~

This is an academic API response example. Ensure **sensitive quotas/budgets of other tenants are never leaked** via error responses. Error codes should distinguish `QUOTA_EXCEEDED`, `BUDGET_APPROVAL_REQUIRED`, `SERVICE_NOT_ENTITLED`, `PROVIDER_CAPACITY_UNAVAILABLE`, `POLICY_DENIED`, and `TEMPORARY_POLICY_FAILURE`.

## 14. API Contract: Combining Entitlement, Quota, and Cost Policies

A self-service action can use a contract like:

~~~http
POST /v1/tenants/tnt-checkout/resources HTTP/1.1
Authorization: Bearer <verified-access-token>
Idempotency-Key: checkout-staging-postgres-rev3
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "capabilityId": "managed-postgres",
  "profileId": "postgres-small",
  "environment": "staging",
  "region": "approved-region-1",
  "desiredRevision": "resource-spec-v3"
}
~~~

The backend does not treat `tenantId` in the URL as proof of permission. It verifies principal, membership, tenant grants, service ownership, entitlements, provider/region policies, quotas, and costs.

**Async response**:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-718
Content-Type: application/json

{
  "operationId": "op-718",
  "status": "PENDING",
  "tenantId": "tnt-checkout",
  "targetLogicalResourceId": "tnt-checkout/checkout-api/staging/postgres",
  "quotaReservationId": "qr-203"
}
~~~

**202 should only be returned after the operation is durably persisted per contract.** Reservations and operations must have coordination rules so intents are not lost and slots are not held forever. Workers execute with the pinned profile/region, never accepting a new unchecked profile from subsequent steps.

### 14.1. Operation State and Quota State Are Not Identical

An operation may be `WAITING_EXTERNAL` while the quota reservation is `RESERVED`. Once the cloud resource is created and awaiting Ready, usage can transition to `ACTIVE` per resource-existence policy, even if the operation is not yet `SUCCEEDED` due to failing smoke tests. Never assume **operation FAILED means quota was automatically released**.

### 14.2. Request Idempotency

- Same key + same payload in scope → same logical operation or result.
- Same key + different payload → conflict.
- Two clients using different keys for the same target → uniqueness/claim on logical resource ID.
- Provider timeout after side effect → observe-before-create, retain external reference.
- Webhook/event retries → deduplicate by event/operation/version.

Idempotency rules prevent both quotas and costs from doubling due to double-clicks or pipeline retries.

## 15. Policy Engine: Decision Semantics and Obligations

A policy engine should return a **structured result**, not just a boolean.

### 15.1. Input Example

~~~json
{
  "subject": {
    "principalId": "user-741",
    "type": "human",
    "verifiedTeamIds": ["team-checkout-backend"]
  },
  "action": "managed_postgres.create",
  "resource": {
    "tenantId": "tnt-checkout",
    "serviceId": "checkout/checkout-api",
    "environment": "staging",
    "profile": "postgres-small",
    "region": "approved-region-1"
  },
  "requestContext": {
    "templateVersion": "managed-postgres@4.1.0",
    "costEstimateRef": "estimate-159",
    "requestedTtlHours": 168
  }
}
~~~

### 15.2. Output Example

~~~json
{
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "policyVersion": "tenant-resource-policy-v9",
  "reason": "PROFILE_ENTITLED_WITH_CAPACITY",
  "obligations": [
    {"type": "RESERVE_QUOTA", "metrics": ["managed_postgres.active_count", "managed_postgres.storage_gib"]},
    {"type": "APPLY_ENCRYPTION", "value": true},
    {"type": "LIMIT_TTL", "maxHours": 168},
    {"type": "TAG_RESOURCE", "fields": ["tenantId", "serviceId", "environment"]},
    {"type": "AUDIT_ESTIMATE", "estimateRef": "estimate-159"}
  ],
  "effectivePolicyExpiresAt": "2026-12-01T11:00:00Z"
}
~~~

This contract is illustrative; it is not the API of a specific engine. Obligations such as `RESERVE_QUOTA` must be **genuinely enforced**, not merely logged. If a required step fails, the workflow must halt or enter an appropriate state.

### 15.3. Policy Ordering and Composition

A pipeline can order checks as:

1. Identity and tenant authorization.
2. Resource ownership.
3. Security/data residency guardrails.
4. Capability entitlement/profile/version.
5. Technical quota admission.
6. Cost/budget policy and approval.
7. Durable operation and provider execution.

A parent deny or higher-priority safety rule must never be reversed by a child permit. For multi-rule policy engines, explicitly specify **deny precedence, exception semantics, and testing**.

### 15.4. Unknown Does Not Equal Permit

If the budget API suffers an outage or the price estimator lacks regional pricing, the IDP must not silently turn "unknown" into "cheap" or "permitted." Depending on risk level:

- Minor actions in restricted environments may use an approved **conservative fallback cap**.
- Production/high-cost actions may fail safely or require approval.
- Read-only catalogs can still serve cached data with staleness labels.
- Cleanup/scale-down can proceed under risk-reduction policies.

The choice must be **documented by action and environment**, never decided by callers.

## 16. Cost Policies and Authoritative Data Sources

Do not let a "product budget" live in three spreadsheets or three services without a clear source of authority.

| Data | Appropriate Authoritative Source | IDP Projection |
| --- | --- | --- |
| Approved budget | Finance/budget service or governed registry | Budget policy card |
| Cost actuals | Cloud billing exports/cost source | Period billed spend |
| Price estimates | Versioned pricing model/service | Estimated action cost |
| Resource footprint | Cloud inventory/IaC/Kubernetes | Active resources and capacity |
| Quota policies | Quota policy registry | Remaining limits/labels |
| Quota reservations | Transactional quota ledger | Active/reserved usage summary |
| Tenant/cost allocation | Resource ownership registry + finance rules | Showback/chargeback dashboard |
| Operation history | IDP operation store | Timeline, approvals, outcomes |
| Entitlements | Service policy registry | Capability choices and disabled reasons |

### 16.1. Freshness/Provenance

A cost summary payload should include:

~~~json
{
  "tenantId": "tnt-checkout",
  "currency": "USD",
  "period": "2026-12",
  "budgetAmount": 5000,
  "actualBilledAmount": 0,
  "actualsThrough": "2026-12-01T08:00:00Z",
  "forecastEndOfPeriod": 4450,
  "forecastModelVersion": "forecast-v4",
  "pricingReference": "provider-price-snapshot-2026-11",
  "generatedAt": "2026-12-01T10:00:00Z",
  "quality": "ESTIMATED"
}
~~~

**These are standalone illustrative numbers**, not for real budget math; furthermore, the actuals source must clearly identify which **period** figures belong to. If `period` is `2026-12` while `actualsThrough` only reaches late November, that is **prior-period data** and must not be displayed as December actuals. In production designs, fields must align to the same period or clearly separate opening balance, period-to-date, and prior-period reference.

### 16.2. Never Mix Currencies or Billing Periods

If multiple providers report spend in different currencies, include **FX rate sources, effective dates, and conversion rules**. Similarly, calendar months and custom billing cycles must be normalized before comparing against budgets. Never sum values with different units just because both fields are named "cost."

### 16.3. Usage Estimation and Billing Lag

Spend can be forecasted from resource duration/usage metrics when invoices lag, while preserving **confidence/assumptions**. For cost-sensitive actions, policies may require an estimate fresh within a window or take a conservative approach to limit cost overrun.

## 17. Provider Quotas, Shared Capacity, and Reconciliation Loops

IDP quotas do not replace **physical quotas** in Kubernetes/cloud/SaaS. For instance, a provider may allow 50 database instances in a staging account while the IDP allocates 20 to Product A and 20 to Product B. Legacy or out-of-IDP resources can consume the remaining capacity.

### 17.1. Three Sources of Truth

1. **Declared allowance:** approved quota policies.
2. **Ledger usage/reservations:** resources known to the IDP and pending holds.
3. **Provider observed inventory/capacity:** actual resources and provider limits.

These three can diverge due to:

- Provider create timeout after creating the resource.
- Users modifying/deleting resources directly in the cloud console.
- Resources created by another Terraform pipeline.
- Lost or delayed events.
- Unsynchronized catalog/indices.
- Policy/limit changes.
- Shared resources misallocated in cost or quota.

### 17.2. Periodic Reconciliation

~~~mermaid
flowchart LR
    Policy["Quota policies / entitlement registry"] --> Reconcile["Periodic reconciler"]
    Ledger["Reservations + active usage ledger"] --> Reconcile
    Inventory["Cloud/Kubernetes actual inventory"] --> Reconcile
    Ops["IDP operations / resource bindings"] --> Reconcile
    Reconcile --> Issues{"Mismatch?"}
    Issues -->|"No"| Metrics["Health + capacity metrics"]
    Issues -->|"Yes"| Classify["Classify missing / orphan / duplicate / unknown"]
    Classify --> Safe["Safe state correction or NEEDS_ATTENTION"]
    Safe --> Audit["Audit + owner / cleanup workflow"]
~~~

**Never conclude a resource was deleted when a provider returns 503 or times out.** Distinguish *authoritative not found* from *unknown due to connection error*.

### 17.3. If Provider Quota Is Lower Than Summed IDP Quotas

The IDP should manage **effective capacity**. Pre-allocate provider caps to tenants, or use a global/provider-account pool for concurrent reservations. Otherwise, summed product quotas can exceed account capacity when multiple teams provision simultaneously.

### 17.4. Out-of-IDP Resources

Organizations need policies for resources created outside the IDP:

- Block/restrict out-of-policy creation paths via IAM where possible.
- Import inventory and assign owners/cost centers.
- Report unmanaged/unattributed resources.
- Never auto-delete before verifying retention and accountable owners.
- Reconcile quotas/provider capacity against real usage.
- Onboard critical resources into IaC/GitOps ownership when appropriate.

## 18. Separating Technical Quota Levels and Budget Caps by Workload Type

Resource types have distinct cost and operational shapes. Governance models can be tailored by **resource class**:

| Resource Class | Suggested Quotas | Cost Controls | What to Verify |
| --- | --- | --- | --- |
| Preview environment | Count, TTL, concurrent active | Cost/day estimate, auto-cleanup | URL, health, cleanup age |
| Managed PostgreSQL | Instance count, size, storage GiB | Instance-hours, storage, backups | Provider availability, connectivity |
| Object storage | Bucket count, storage/requests by scope | Storage class, egress, lifecycle | Policy/encryption/access |
| Kubernetes workload | CPU/memory, pods, namespaces | Node pool allocation, utilization | Scheduling/Ready |
| CI/CD pipelines | Runner minutes, concurrency | Runner cost, artifact storage | Build/test results |
| API gateway / DNS | Routes/records, rate limits | Request/traffic fees | Resolution/route reachability |
| Messaging service | Topics, partitions, throughput | Capacity and request charges | ACLs, broker/quota conditions |
| SaaS seats | Seat count, enabled features | Subscription/licensing | Approved users/seat allocation |
| External ML/AI API | Requests/tokens/cost estimate | Budget, rate limit, data classification | Provider access and data policy |

If each service has its own quota units, **units** must be explicitly defined: GiB vs. GB, vCPU requests vs. limits, active vs. allocated seats, API calls vs. successful calls. Never compare numbers with different semantics as if they shared a metric.

### 18.1. Profiles Instead of Arbitrary Parameter Inputs

Golden paths work best when offering **a few standardized profiles with measured cost/security**. For example, `postgres-small` and `postgres-medium` specify module versions, backup/network defaults, quota units, and cost models.

If "custom sizes" are permitted, add policies defining vCPU/storage/HA/region bounds, plan approvals, and cost estimates. Profiles must not be mere labels; adapters must genuinely enforce them in provider configurations.

## 19. Threshold-Breach Behavior: Notify, Block, and Remediation Paths

A good IDP does not just say "no."

### 19.1. Handling Paths by Reason

| Reason | Appropriate Response | Guidance for Developer |
| --- | --- | --- |
| `SERVICE_NOT_ENTITLED` | Deny or request access | Pick an allowed capability or request entitlement |
| `PROFILE_NOT_ALLOWED` | Deny | Use a profile on the allowlist |
| `TENANT_QUOTA_EXCEEDED` | Deny new creates | Clean up old resources or request quota increase |
| `PROVIDER_CAPACITY_UNAVAILABLE` | Queue/wait or deny with retry guidance | Wait for capacity, pick an approved scope |
| `BUDGET_SOFT_THRESHOLD` | Permit with warning if policy allows | Review usage and optimize resources |
| `BUDGET_APPROVAL_REQUIRED` | Create approval request, do not provision yet | Provide justification and owner/budget code |
| `BUDGET_HARD_DENIED` | Block spend increases, support cost cuts | Scale down/cleanup or request exception |
| `POLICY_SERVICE_UNAVAILABLE` | Block sensitive actions fail-safely | Check status/runbook, do not retry infinitely |
| `COST_ESTIMATE_UNAVAILABLE` | Classify unknown per risk tier | Pick smaller approved profile or await review |
| `RESOURCE_OWNERSHIP_CONFLICT` | Do not overwrite another target | Investigate owner/resource binding |

Codes and behaviors must align across **portal, CLI, CI/CD, and self-service APIs**. Headless bots rely on machine-readable error codes and links to runbooks/approval APIs.

### 19.2. When Is an Exception Needed?

A project needing a temporarily larger database for a migration can get an exception specifying:

- Specific tenant/product/environment.
- Profile and max capacity.
- Expiration and budget cap.
- Authorized approver.
- Non-waivable security/data protection obligations.
- Auto-expiry and review.
- Audit trail and mechanism to restore default policy upon completion.

Exceptions must not be represented by granting developers indefinite global admin roles.

### 19.3. Avoid Overly Heavyweight Escalation

If crossing 50% of quota requires filing a ticket, developers lose self-service. Design **self-service tiers**:

- Clear profiling before creation.
- Soft-limit notifications.
- Self-service cleanup and scale-down.
- Automated approvals for low-risk exceptions within guardrails.
- Owner reviews when crossing hard limits or affecting production.
- Auditing and accountable policy owners.

## 20. Multi-Team Fairness and Anti-Noisy-Neighbor Protections

Quotas do not only save money; they protect **shared platform capacity**.

### 20.1. How One Tenant Can Impact Other Teams

- Creating many previews, exhausting Kubernetes namespace/node capacity.
- Submitting hundreds of provisioning jobs, saturating the entire worker pool.
- Running excessive CI pipelines, delaying production release queues.
- Triggering provider 429s, throttling every tenant sharing that account.
- Issuing heavy queries against catalog/search or metrics backends.
- Holding IaC state locks too long, stalling other jobs in the same workspace.

### 20.2. Technical Mechanisms Complementing Quotas

- Rate limits by tenant/principal/action.
- Per-tenant active jobs caps.
- Weighted-fair queues or partitioning by environment/tier.
- Per-provider/account concurrency limiters.
- Bulkheads separating staging vs. production where needed.
- Admission control/backpressure when capacity is scarce.
- TTL auto-cleanup with owner and retention checks.
- Query cost limits, pagination, and caching for read APIs.
- Capacity forecasting and alerts before provider quotas run dry.

A **quota count** of 3 previews/team does not prevent a bot from firing 10,000 rejected create requests per minute. Rate limiting and abuse protection remain essential.

### 20.3. Distinguishing Fairness from Priority

Production incident recovery may take priority over preview sandboxes in certain scenarios. However, do not use that as a pretext for giving one team unbounded privileges. Maintain a priority model with owners, guardrails, and per-tenant fairness telemetry.

## 21. Managing Shared Resource Costs and Showback/Chargeback

Many IDP resources belong to the platform team yet serve multiple products: Kubernetes control plane, CI runners, artifact registries, Kafka clusters, monitoring, NAT gateways, or DNS. Charging 100% to the owning team hides impact from consuming products; arbitrary splits destroy chargeback trust.

### 21.1. Three Distinct Roles

- **Resource owner:** team authorized to modify lifecycle and configuration.
- **Cost sponsor/allocator:** unit bearing all or part of the cost.
- **Consumer:** tenant permitted to use the resource per contract.

Separate these relationships in the catalog/resource registry. A consumer may pay for Kafka usage without holding rights to delete the cluster.

### 21.2. Allocation Methods

| Method | Suitable When | Limitations |
| --- | --- | --- |
| 100% to owner | Shared baseline infra, small cost | Consumers do not see consumption |
| Usage-based allocation | Bytes/requests/minutes metrics exist | Requires instrumentation and reliable usage |
| Fixed percentage split | Stable sharing, few metrics | Can be unfair as load shifts |
| Base cost + variable usage | Both fixed and variable costs exist | More complex accounting model |
| Internal showback (no billing) | Transparency and optimization goals | Lacks direct financial incentive |

### 21.3. Never Infer Permissions from Cost

The `checkout` cost center paying a share of a cluster may view cost reports as authorized, yet **must not automatically receive `cluster-admin`**. If a product wants to change shared service config, it must go through the capability API and owning team's approval.

### 21.4. Preventing Internal Double Billing

A shared resource must not be simultaneously billed 100% to Product A and 100% to Product B, reporting 200% of actual cost. When allocating, rule weights must sum to the total shared cost (after handling unallocated/overhead). Usage ledgers and cost allocation can stay separate because **quotas and chargeback serve different purposes**.

## 22. Security and Auditing Across Every Execution Path

Quotas and allowlists are meaningless if a bypass path exists using privileged credentials.

### 22.1. Principals and Technical Permissions

| Principal | Can Do | Should Not Have by Default |
| --- | --- | --- |
| Developer | Request resources within granted tenant | Cloud admin or permission to modify other tenants |
| Portal/CLI | Collect intent, call IDP API | Direct IaC/DB execution using admin secrets |
| CI bot | Create previews/staging per repo/job scope | Production deploys or out-of-tenant DB creation |
| IDP API | AuthN/AuthZ, policy, operation persistence | Admin across all cloud accounts |
| Quota/budget service | Reserve/check capacity and policies | Direct deletion of app databases |
| Workflow/adapter | Side effects per approved operation | Changing account/region via arbitrary payloads |
| IaC runner | Plan/apply in correct workspace/account | Org-wide shared cloud root credentials |
| GitOps controller | Reconcile target namespace/cluster | Managing out-of-scope namespaces |
| Finance/cost viewer | View budgets/actuals in scope | Reading secrets/resource payloads |
| Platform operator | Audited investigation/intervention | Skipping policies/retention for routine operations |

### 22.2. Defense in Depth

- **IDP API:** verify tenant/service/action/entitlement/quota/cost.
- **Policy registry:** versioned guardrails, parent-child inheritance, and audits.
- **Quota ledger:** atomic reservations/unique semantic request IDs.
- **Provider adapter:** verify resource bindings, account/region, and template/module versions.
- **Cloud IAM/Kubernetes admission:** least privilege and technical enforcement at write time.
- **CI/CD:** artifact trust, release approvals, workload identities.
- **Read APIs:** data classification, row/field permissions, no cross-tenant cost leakage.
- **Operations:** auditing, tracing, secret redaction, and eventual reconciliation.

A portal policy check cannot compensate for overly broad worker IAM. **Nor should a quota ledger be treated as data security**: capping resource counts differs from preventing secret reads.

### 22.3. What Must Audits Record?

An operation should record:

- Verified subject, actor type, tenant, owner team, and environment.
- Action/capability/profile/template version and target logical resource ID.
- Entitlement version and policy decision/reason.
- Quota scopes, requested units, reservation ID, and state transitions.
- Cost estimate reference, pricing model version, budget policy/approval.
- Provider account, external job/resource IDs per permission.
- Idempotency key scope/digest, correlation ID, and timestamps.
- Completion conditions, errors, cleanup, and operator interventions.

Never log tokens, DB passwords, secret contents, full Terraform state, or unnecessary personal billing details.

## 23. Drift and Policy Changes While Operations Are Running

A workflow may wait for hours: approvals take time, cloud DB provisioning is slow, or providers suffer outages. While waiting:

- A user may leave a team.
- A tenant may be suspended.
- Budgets may cross new thresholds.
- Quota policies may change.
- A capability may be deprecated or receive a security advisory.
- A product may switch organizations/cost centers.
- Resources may be created outside the IDP or profiles retired.

### 23.1. Pin and Re-evaluate

**Pin** items needed for operation consistency: template/profile/module version, desired spec, logical resource ID, request intent, and approval reference.

**Re-evaluate** before sensitive steps: current actor/tenant grants, security prohibitions, quota reservation validity, approval expiry, region/provider IAM, and destructive-action conditions. Which rules stay pinned from request time and which must be freshly evaluated must be **explicitly defined**; never hold permits indefinitely.

### 23.2. Tenant Suspension

When a tenant is suspended for security/budget reasons:

- Block new resource creations/resizes per policy.
- Allow catalog/operation reads as authorized.
- Evaluate whether in-flight provisioning workflows can pause/cancel/complete safely.
- Never auto-delete serving production databases just because budget is exhausted.
- Allow cleanup/scale-down and cost reporting under appropriate permissions.
- Provide controlled operator/break-glass paths if production incidents demand them.

### 23.3. Policy Rollback and Canaries

A buggy global quota policy can block all golden paths. Version policies, run tests, canary by tenant/environment, monitor denial spikes, and prepare rollbacks. However, rolling back a policy does not undo already-executed resource changes; run inventory and cleanup where needed.

## 24. Observing Quotas, Costs, and the Service Catalog as a Product

Good policies must be both **safely enforced** and **understandable to developers**. Signals to measure:

| Metric | Goal | Source |
| --- | --- | --- |
| Quota reservation success/denial | Measure real limits and experience | Quota ledger |
| Reservation leak/age | Detect slots held indefinitely | Ledger + operation state |
| Overquota incidents | Verify invariants | Ledger + provider inventory |
| Budget exposure vs. actual | Evaluate forecasts and financial control | Cost pipeline |
| Cost estimate error | Improve per-profile models | Estimated vs. observed billing |
| Unattributed spend | Find resources missing tenant/cost tags | Billing + inventory |
| Catalog entitlement denial | Identify profiles causing friction | Policy decision logs |
| Policy evaluation latency | Control API impact | AuthZ/policy SLIs |
| Provider 429/quota exhaustion | Forecast real capacity | Provider telemetry |
| Cross-tenant policy failures | Protect boundaries | Audit/security monitoring |
| Time-to-first-resource | Measure onboarding | Operation store |
| Submit-to-ready p95 | Measure golden-path outcomes | Operation + verification |
| Approval queue age | Spot human-wait bottlenecks | Approval system |
| Cleanup/TTL lag | Reduce orphans/cost leakage | Resource reconciler |
| Noisy-neighbor queue time | Ensure fairness | Worker/queue telemetry |
| Quota increase ticket rate | Check if guardrails are too restrictive | Support/helpdesk |
| Default-profile adoption | Are golden paths easy to use? | Catalog/action telemetry |

### 24.1. Policy and Admission SLOs

**Illustrative** targets:

- 99% of valid requests receive policy/quota evaluation within an agreed latency threshold when dependencies are healthy.
- Zero resource creations exceed hard quotas due to **race conditions in the IDP ledger**.
- 95% of TTL-bound previews are verified deleted within the policy cleanup window.
- 95% of new spend is attributed to a tenant/cost center within the defined accounting window.
- When provider quotas run critically low, the IDP warns ahead of time and avoids infinite retry storms.

These are not universal benchmarks. Choose targets based on tenant scale, providers, and product needs. **Do not optimize denial rates by removing policies**: distinguish legitimate denials from system errors or catalog confusion.

### 24.2. Dashboards for Three Audiences

**Developer:** remaining quota, active resources, TTLs, estimated costs, restricted actions, and remediation paths.

**Tenant/product owner:** budgets/forecasts, active resources, approval requests, growth trends, cost allocation, and exceptions.

**Platform/FinOps/security operator:** provider capacity, orphan resources, over-quota states, policy violations, leakage, high-cost anomalies, and audit/reconciliation.

Each dashboard must filter data by tenant/resource scope; cost data can be even more sensitive than service metadata.

## 25. Testing Policies Before Opening Self-Service

### 25.1. Core Acceptance Test Suite

1. Tenant A submits a profile off the allowlist: rejected before calling the provider.
2. Profile allowed in staging but not production: production blocked.
3. Organization prohibits region X: product exception cannot self-override.
4. Team A developer changes `tenantId` in URL/body to B: AuthZ denies.
5. Staging CI bot requests a large production DB: blocked at IDP and provider IAM.
6. Exactly one quota slot remains, two concurrent requests: only one reservation succeeds.
7. Request retried with same idempotency key: does not deduct quota or create resource twice.
8. Two different keys for same logical target: conflict/idempotent ensure.
9. API crashes after reserve before persist: reservation safely rolled back/expired.
10. Worker crashes after provider create before checkpoint: reconciles external resource, no duplicate creation.
11. Provider returns 429 or times out: budgeted backoff, no request storm.
12. Delete resource in pending state: does not prematurely release quota without proper evidence.
13. Resource deleted outside IDP: ledger reconciles after provider verification.
14. Pricing service returns unknown: high-risk actions do not permit by default.
15. Billed actuals lag: UI shows as-of and forecast, never claims "real-time actual."
16. Profile cost exceeds budget: approval/deny follows rules; downsizing path still works.
17. Approval expires before execution: re-evaluates, does not use stale permit.
18. Tenant suspended mid-operation: workflow applies freeze/cancel semantics cleanly.
19. Catalog is stale: backend uses authoritative entitlement/source version, ignores UI cache.
20. New global policy rollout fails: canary/rollback protects the tenant fleet.
21. Shared Kafka cluster: consumer creates topics only within prefix/quota, cannot delete broker.
22. Logs/search/cost dashboards: zero leakage of other tenants' quotas/budgets/operations.
23. Multi-scope quota: resource occupies team/product/org units accurately, zero double-counting within a scope.
24. Post-TTL preview cleanup: handles external resource and releases reservation/usage with audit.
25. Cost allocation: total allocated shares of a shared resource do not double the original bill.
26. Quota policy lowered below current usage: follows defined behavior, never auto-deletes data DBs.
27. Distinguish 403 policy deny, 409 quota exhausted, and 429 rate limit per chosen contract.
28. IaC plan contains unapproved destroy: stops without running apply.
29. Provider account cap below summed tenant budgets: admission provider-capacity guard enforces cap.
30. Operator break-glass: grants carry scope/expiry/reason/audit and never bypass non-waivable boundaries.

### 25.2. Contract and Fault-Injection Tests

- **Policy contract:** versioned request/decision schemas, stable reason codes, and precedence.
- **Quota concurrency:** parallel requests to expose races and deadlocks; proper DB transaction isolation.
- **Budget freshness:** simulate 24–72 hour billing lag and forecast drift; observe UX.
- **Provider faults:** 429, 503, timeouts after side effects, duplicate webhooks, eventual-consistency 404s.
- **State recovery:** restore operation DB/checkpoints and reconcile provider inventory.
- **Security:** cross-tenant scope, forged approvals, CI forks/untrusted tokens, RLS/metadata leakage.
- **UX:** from denial to actionable resolution; CLI/automation also receive clear reasons.
- **Lifecycle:** TTLs, decommissioning, tenant transfers, resource sharing, and retention.

**Testing that policy returns `DENY` is insufficient** if workers can still alter provider resources. Acceptance tests should verify the **absence of unauthorized side effects** in provider/cloud inventory or equivalent sandboxes.

## 26. Game Day: Last-Slot Quota Contention and Lagging Billing

### 26.1. Context

Tenant `checkout` has limits of 4 previews/team and 12 previews/product. Two developers and one CI bot create previews nearly simultaneously while billing exports lack today's spend and the cloud provider returns 429s. Each preview has a 72-hour TTL.

### 26.2. Hypotheses

- Hard quotas are never exceeded despite parallel requests.
- Duplicate events/retries never create two resources or deduct quota twice.
- Billing lag is represented honestly without claiming real-time spend accuracy.
- Provider 429s only slow affected actions without triggering a retry storm impacting other tenants.
- Expired previews are cleaned up and quotas released upon provider confirmation.
- Developers understand why requests were denied/queued for approval and what to do next.

### 26.3. Drill Steps

1. Use a staging/test account with small quotas and zero production data.
2. Seed the ledger near the hard limit; confirm resource bindings match inventory.
3. Send two concurrent requests competing for the last slot, plus one duplicate key.
4. Inject provider 429s and one create timeout after side effect.
5. Disconnect the cost source so actuals become stale while retaining forecasts/assumptions.
6. Submit a profile request exceeding the hard budget to verify approval/denial.
7. Restore provider; observe backoff retries and non-duplicated resource IDs.
8. Simulate TTL expiration; run cleanup respecting retention.
9. Compare ledger, operations, cost commitments, catalog, and provider inventory.
10. Record metrics, incident timeline, rule exceptions, and fixes.

**Stop criteria:** any cross-tenant resource modification, duplicate destructive actions, spend exceeding test budget, production impact, or audit loss. Never run game days against production data without a safe, approved plan.

### 26.4. Passing Evidence

| Requirement | Evidence |
| --- | --- |
| Quota not exceeded | Ledger transaction history and inventory |
| Idempotency | Single logical binding/operation per target |
| Safe provider rate limiting | Retry counts, jitter, queue age, no storm |
| Honest cost UI | As-of timestamp, forecast version, and warnings |
| Accurate approvals | Audited policy decisions and approved scopes |
| Proper cleanup | Provider absence, ledger release, and TTL history |
| No noisy neighbors | Other tenants' SLOs within drill thresholds |
| Developer guidance | Error codes, doc links, and remediation paths |

## 27. Design Exercise: Golden Paths for Three Product Teams

**Context:** **Northstar Retail** has an organization with three products:

- **Checkout:** teams `checkout-api` and `checkout-web`.
- **Fulfillment:** teams `fulfillment-core` and `logistics-data`.
- **Customer Insights:** teams `analytics-platform` and `recommendations`.

The IDP provides an HTTP API template, managed PostgreSQL, preview environments, object storage, and Kafka topics. Staging uses a shared cloud account; production separates accounts by security tier. Staging budgets are managed per product, with an org-wide total cap. Team `data-platform` owns the Kafka cluster, and products consume topics under grants.

### 27.1. Requirements

- Max 3 active previews per team; max 10 per product; max 25 per organization.
- Staging PostgreSQL allows only `small`/`medium`; production allows only approved profiles with backups/encryption.
- Preview TTL is 72 hours with automatic cleanup.
- Product `checkout` has a monthly staging budget; 80% triggers a warning, and projected overruns require approval.
- Kafka consumers only create topics within prefix/partition caps, never manage the cluster.
- CI bots only create previews within their associated repository/tenant.
- When cloud provider quotas run low, Tenant A must not consume Tenant B's capacity.
- Developers can view quotas/costs/entitlements in portal/CLI without seeing sensitive budgets of other tenants.
- If billing exports lag or the cost model lacks pricing for a new region, sensitive actions must fail safely.
- Global policy and template changes require versioning, tests, and canaries.

### 27.2. Tasks

1. Build an **entitlement matrix** by tenant, capability, profile, environment, and region.
2. Define **team/product/org/provider-account quota scopes** and metric units per capability.
3. Design the quota ledger and atomic reserve-if-capacity; explain multi-scope concurrency handling.
4. Design an IDP operation schema storing reservations, estimates, entitlement/policy versions, and external bindings.
5. Propose period budgets, actuals sources, forecast models, and freshness markers.
6. Distinguish soft budget warnings, hard admission policies, and time-bound approval exceptions.
7. Design service catalog UX for **allowed profiles, remaining quotas, and cost estimates**.
8. Draft an API contract for PR-triggered preview creation and duplicate prevention between portal/CI.
9. Define profile mappings for IaC/cloud and least-privilege provider IAM.
10. Design post-TTL cleanup and quota transitions `RESERVED → ACTIVE → RELEASING → RELEASED`.
11. Explain how shared Kafka topic quotas differ from the owning tenant's admin rights.
12. Write acceptance tests for last-slot races, billing lag, provider 429s, and cross-tenant access.
13. Set SLOs for provisioning, quota correctness, approval wait, and orphan cleanup.
14. Analyze what happens when quota is reserved yet the operation DB commit fails.
15. Propose a migration when a product changes organizations/cost centers mid-budget-period.

### 27.3. Reference Solution Hints

A solid design uses **product tenants**, organization as policy/budget parent, and teams as principals/owners with child quotas:

- Capability registry holds versions, profiles, and mappings evaluated for entitlements.
- API verifies actor→tenant→service, security guardrails, and approved environments.
- Ledger reserves quotas across all scopes in a transaction/coordinator; reservations carry request keys, TTLs, and audits.
- Budget source holds budget definitions; pricing service returns estimates with assumptions; billing actuals include as-of timestamps.
- Expensive or unpriced requests route to approval or denial by risk tier, never fail-open by default.
- Workers use scoped provider identities per account/environment, pinned IaC module versions, and logical resource IDs.
- Provider resources still existing despite failed operations remain counted in ledger usage until verified cleanup.
- Kafka grants scope by topic prefix/quota with `data-platform` as owner, never granting cluster admin.
- Quota/cost dashboards are projections and never used for admission decisions.
- Observability links operation IDs, reservations, provider runs, resource bindings, and forecast/actual variance.
- Product org migrations review policies, quotas, budgets, cost allocations, resource accounts, and history — not merely editing `tenantId`.

## 28. Common Pitfalls

### 28.1. One Quota Count for All Resource Types

Three small DBs and three HA DBs do not share the same cost or capacity. **Fix:** multi-metric/resource-class quotas, profile units, plus cost budgets.

### 28.2. Only Checking Quotas Before Calling the Provider

Two concurrent requests both pass and create resources beyond the cap. **Fix:** stateful atomic reservations with unique semantic keys.

### 28.3. Assuming 202 Accepted Means Quota Active / Resource Ready

Providers may be pending or timing out. **Fix:** separate operation state, reservation state, and actual resource lifecycle.

### 28.4. Releasing Quota Immediately Upon Clicking Delete

The resource still exists or holds pending data/retention. **Fix:** `RELEASING` state and provider verification before release.

### 28.5. Treating Lagging Billing Spend as a Real-Time Hard Spend Guarantee

Actuals lag and usage shifts. **Fix:** forecasts and reservations/cost commitments with uncertainty bounds and explainable admission limits.

### 28.6. Assuming Presence in the Service Catalog Means Permitted Use

An experimental capability listed for discovery does not mean production creation is permitted. **Fix:** server-side enforced entitlements by tenant/action/env/profile/version.

### 28.7. Letting High-Budget Tenants Freely Create Dangerous Resources

Money does not replace security, regional policies, or approvals. **Fix:** independent gates and non-waivable guardrails.

### 28.8. Blocking All APIs Including Cleanup When Out of Budget

Resources keep burning money and users cannot fix it. **Fix:** allow cost-reducing actions per policy.

### 28.9. A CI Bot or Worker Holding a Global Cloud Admin Token

Quota APIs may block one path while scripts bypass it. **Fix:** least-privilege IAM, workload identities, and provider-level guardrails.

### 28.10. Counting Resources Only from the Catalog

Delayed projections or out-of-IDP resources artificially undercount usage. **Fix:** authoritative quota ledger and provider inventory reconciliation.

### 28.11. Billing 100% of Shared Resources to Every Consumer

Total chargeback exceeds the real invoice. **Fix:** separate resource owners, consumer grants, and allocation rules.

### 28.12. Changing Global Allowlists/Profiles Without Canaries

A policy bug can halt provisioning for all teams or generate bad configs. **Fix:** version pinning, contract tests, progressive rollouts, and controlled rollbacks.

## 29. Pre-Release Checklist for Quota, Cost, and Entitlement Policies

1. **Tenant scope:** Are org/product/team IDs immutable with valid relationships?
2. **Capability registry:** Do services/templates/profiles/versions have owners and lifecycles?
3. **Entitlements:** Do allowlists evaluate actor/tenant/action/environment/provider/region rather than a UI flag?
4. **Security guardrails:** Can data residency, encryption, networking, and deletion policies not be overridden by budget?
5. **Resource metrics:** Do quota units have unambiguous semantics/units (count, vCPU, GiB, requests)?
6. **Multi-level quotas:** Does one resource count accurately per scope without duplicating within a scope?
7. **Atomic reservations:** Are last-slot races and request retries handled?
8. **Reservation lifecycle:** Are TTL, renewal, commit, release, uncertain states, and reconciliation clear?
9. **Operation durability:** Is 202 returned only after commit, with reliable outbox/checkpoints and idempotency?
10. **Provider scope:** Are account/project/region/namespace/credential mappings controlled?
11. **Budget source:** Do period definitions, currencies, approvers, and cost centers have clear authority?
12. **Cost estimates:** Do they include price-model version, usage assumptions, TTL, backup/egress, and uncertainty?
13. **Billing freshness:** Are `actualsThrough`/as-of timestamps and data periods presented accurately?
14. **Forecasts:** Do they avoid double-counting billed, unbilled, and remaining commitments?
15. **Budget actions:** Are soft warnings, hard admissions, approvals, and allowed cleanup actions defined?
16. **Exceptions:** Do they have scope, expiry, owner, audit, and avoid breaking parent guardrails?
17. **Catalog UX:** Do unavailable profiles show reasons and paths to request permissions/quotas?
18. **Provider quotas:** Does IDP capacity account for out-of-IDP resources and shared accounts?
19. **Resource inventory:** Do logical/external IDs, tags, owners, operations, and usage match?
20. **Shared costs:** Does cost allocation avoid double-billing and never automatically grant admin rights?
21. **Policy evaluation:** Do backend/workers/providers all enforce, not just the portal?
22. **Security:** Do CI bots and workers lack global admin tokens for routine tasks?
23. **Data access:** Are other tenants' costs/quotas/operations/logs protected from leakage?
24. **Fairness:** Do rate limits, concurrency caps, and queue/cell isolation prevent noisy neighbors?
25. **Reconciliation:** Do orphans, unknown creates/deletes, and quota leaks have owners and runbooks?
26. **Change control:** Are policy/profile versioning, canaries, and rollbacks tested?
27. **Testing:** Have races, billing lag, provider 429s, unknown outcomes, and TTL cleanups been tested?
28. **Observability:** Are completion/submit-to-ready, quota overruns, budget variance, and approval lag tracked?
29. **DevEx:** Are denial codes clear, and are usage-reduction and quota-increase requests self-service?
30. **Incident recovery:** When the ledger or policy service is unavailable, do sensitive actions fail safely?

## 30. Summary

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, establishing **quotas, cost limits, and permitted service catalogs** balances **self-service, multi-team fairness, cost predictability, and resource protection**. Three mechanisms must complement one another:

- **Entitlement catalog:** decides which capabilities, templates, profiles, providers, and regions are valid per tenant/action/environment.
- **Quota ledger:** reserves technical capacity atomically, tracks reserved/active/releasing usage, and reconciles against actual resources.
- **Budget/cost policy:** evaluates cost actuals, estimates/forecasts, and approval thresholds with explicit freshness, periods, assumptions, and uncertainty.

A standard flow moves from **verified identity/tenant → service entitlement → security policy → atomic quota reservation → cost/budget decision → durable operation → provider/IaC execution → readiness verification → usage/inventory/cost reconciliation**, with checkpoints and audits at key steps. When providers fail or cost data is uncertain, the IDP must adopt risk-appropriate fail-safe behavior rather than dropping all limits.

Success does not mean "blocking as much as possible." A great platform helps developers **know which services they can use, how much capacity remains, what costs are projected, why an action was blocked, and how to resolve it within guardrails** — while enabling the platform team to contain each tenant's blast radius and operate the system verifiably.
