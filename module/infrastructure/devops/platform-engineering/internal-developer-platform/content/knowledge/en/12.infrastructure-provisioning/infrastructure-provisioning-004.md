# Previewing Changes, Costs, and Destructive Operations Before Applying

> **Chapter:** Infrastructure Provisioning  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Context:** An Internal Developer Platform (IDP) is an internal product that enables developers to self-create services, provision resources, and deploy along standardized paths. Preview capabilities help developers and operators decide whether to apply an infrastructure change based on observable impact, cost, and risk.

## 1. Why Does Self-Service Need a Preview Step?

The **billing** development team wants to increase storage capacity for **invoice-api** and switch its compute tier from **small** to **medium** in production. In the developer portal, they simply adjust two parameters and click **Preview**.

At the infrastructure layer, however, those simple changes can lead to very different outcomes:

- Increasing CPU/RAM may only need a rolling update, or it may leave the workload unschedulable due to insufficient capacity.
- Changing a storage class may support in-place expansion, or require creating a new volume and migrating data.
- Changing a resource's name, region, or identifier attribute may cause IaC to plan a **resource replacement** (destroy then create, or create then destroy).
- Fixed costs may rise; actual operating costs also depend on autoscaling, network traffic, data volume, and usage.

If the IDP applies changes immediately upon receiving a request, developers may discover the consequences **after** service disruption or data impact occurs. A mature golden path must provide the ability to **preview expected outcomes, understand forecast limitations, and enforce controls before applying**.

In this lesson, a **preview** is a **structured change assessment**, comprising:

1. **Change plan:** which resources are expected to be created, updated, replaced, or deleted.
2. **Impact assessment:** impact on services, data, access permissions, availability, and dependencies.
3. **Cost estimate:** expected cost alongside assumptions and unestimated components.
4. **Policy decision:** whether the change is allowed, requires approval, or is denied.
5. **Approval/application contract:** who is authorized to approve, how long the plan remains valid, and mandatory preconditions before applying.

**A preview is not an absolute guarantee of future state.** Pricing, capacity, cloud state, and dependent resources can change. The platform must display confidence levels and unknowns, while protecting the apply flow from reusing stale assessments.

### Learning Objectives

After this lesson, learners can:

- Explain the differences among validate, plan, estimate, approve, apply, and verify.
- Classify create, update, replace, delete, and no-op actions and their corresponding impact levels.
- Build a unified preview model across IaC modules, Kubernetes, and managed service APIs.
- Design cost estimation with explicit assumptions, uncertainty, and before/after deltas.
- Design policies protecting data-destructive or privilege-expanding changes.
- Prevent scenarios where one plan is previewed and a different plan is applied.
- Measure developer experience and preview reliability.

## 2. Where Does Preview Sit in the IDP Journey?

A developer can self-serve infrastructure via the **service catalog**, **templates**, **portal**, **CLI**, **self-service API**, or **GitOps**. Regardless of entry point, critical decisions must route through a shared control plane.

~~~mermaid
flowchart TD
    A["Developer: portal / CLI / Git"] --> B["Request + identity + contract version"]
    B --> C["Validate schema, permissions, policy, quota"]
    C -->|Invalid| X["Rejected: field, reason, remediation"]
    C -->|Valid| D["Resolve capability -> provisioner"]
    D --> E["Read state and draft plan"]
    E --> F["Analyze diff + blast radius + cost"]
    F --> G["Policy gate: allow / approval / deny"]
    G -->|Deny| Y["Blocked: explain conditions"]
    G -->|Approval| H["Route decision to authorized approver"]
    G -->|Allow| I["Freeze snapshot and permit apply"]
    H -->|Approved| I
    H -->|Rejected| Y
    I --> J["Revalidate, lock, apply exact plan"]
    J --> K["Observe + verify actual state"]
    K --> L["Publish status, outputs, actual cost"]
~~~

Each step must be understood separately:

| Step | Outcome | Not Yet Concluded |
|---|---|---|
| **Validate** | Request is structurally valid, authorized for the sender, and passes input policy | That the backend can definitely provision it |
| **Resolve** | Selected capability implementation, version, and suitable region | That the actual plan has no dangerous actions |
| **Plan** | Predicts which resources and attributes the backend will change | That every predicted action will execute intact |
| **Estimate** | Projected cost and impact with transparent assumptions | Final invoice or zero-disruption guarantee |
| **Approve** | Authorized approver agrees to a **specific plan** | That the backend cannot encounter apply errors |
| **Apply** | Workflow executes actions under approved conditions | That final state has reached Ready |
| **Verify** | Observed required quality, safety, and output conditions | That application business logic is fully tested, unless corresponding tests run |

Separating these steps lets the IDP **reject early**, **review risks with evidence**, and **explain status** instead of merely showing "Creating…" followed by "Done."

### Distinguishing Application Preview from Infrastructure Preview

A template change can affect **application code**, **pipelines**, and **infrastructure** at the same time. For example, changing a runtime profile might open a pull request updating deployment manifests and generate an IaC plan modifying a node pool.

Infrastructure preview focuses on **resource state and operational contracts**. If application deployment is part of the workflow, the preview can include release impact, but must clarify what was planned accurately versus what remains an estimate. Never mix source-code lint results with safety evidence for a storage operation.

## 3. Defining Change Plans and Action Types

A good change plan must have consistent **semantics** across backends, whether raw data comes from Terraform/OpenTofu, cloud APIs, Kubernetes diffs, or an internal service provisioner.

### Fundamental Action Types

| Action | Meaning | Example | What to Assess |
|---|---|---|---|
| **Create** | Provision a resource that does not yet exist | Create a new bucket | Quotas, new costs, created permissions |
| **Update in-place** | Modify attributes on an existing resource | Increase `maxReplicas` | Restarts, drift, policy changes, capacity |
| **Replace** | Old resource is replaced by a new resource | Change an immutable volume attribute | Downtime, migration, backups, data, names/addresses |
| **Delete** | Retire or delete a resource | Delete an expired dev environment | Data retention, dependencies, recoverability |
| **No-op** | No changes needed according to the plan mechanism | Request matches existing state | Did the plan include refresh, drift checks, and full scope? |
| **Read/External** | Look up external resources or dependencies | Look up VPC, KMS key | Access permissions, source state, stability |

**Replace** must be treated as a distinct impact class, even when a backend represents it as a delete/create pair. In Terraform/OpenTofu, machine-readable plans may show action sequences **["delete", "create"]** or **["create", "delete"]** depending on execution mechanics; never count it as a single "update" to hide that the old resource will be deleted.

Not every **delete** causes data loss: deleting a pod may be safely replaced by a controller, whereas deleting a bucket holding invoices may be irreversible. Conversely, an **update in-place** such as widening a firewall rule can carry greater security risk than deleting an ephemeral resource. Therefore, **action type and risk level must be evaluated separately**.

### Actual State and Plan Computation Scope

To produce a meaningful diff, the IDP needs to know:

- **Desired state:** resources and attributes the developer wants, plus platform-controlled baselines.
- **Recorded state:** latest state tracked by the provisioner.
- **Observed actual state:** real state read from cloud/cluster/service at planning time.
- **External dependencies:** resources outside managed scope that can affect outcomes.

For example, IaC state may claim a bucket is private while an operator accidentally opened public access via the console. If preview skips state refresh or compliance checks, a "No changes" diff does not prove the bucket is safe. Publish **scope, observation timestamp, and state-refresh limits**.

## 4. Shared Preview Contract for Self-Service

An IDP should not force developers to learn three separate output formats to inspect compute, network, and storage impacts. A backend-agnostic **preview contract** can be created.

The following illustrative example **is not a standard of any specific IDP or cloud provider**:

~~~yaml
apiVersion: platform.example.org/v1
kind: InfrastructureChangePreview
metadata:
  previewId: prev-invoice-prod-042
  resourceRef: environment://billing/invoice-api-prod
  requestedBy: user://billing/developer
spec:
  requestRevision: "git:9cf21d7"
  contractVersion: "v1"
  baselineVersion: "production-v4"
status:
  phase: AwaitingApproval
  generatedAt: "2026-12-01T09:00:00Z"
  expiresAt: "2026-12-01T09:30:00Z"
  planDigest: "sha256:example-digest-not-a-real-hash"
  actions:
    - resourceRef: compute://billing/invoice-api-prod
      action: update
      fieldsChanged: [profile]
      impact: rolling-update-expected
    - resourceRef: storage://billing/invoice-api-prod/invoices
      action: replace
      fieldsChanged: [storageClass]
      impact: data-migration-required
  risk:
    level: critical
    reasons:
      - STORAGE_REPLACEMENT
      - POSSIBLE_DATA_LOSS
  cost:
    currency: USD
    period: month
    currentEstimate: 120
    projectedEstimate: 168
    deltaEstimate: 48
    confidence: partial
    exclusions: [egress, backup-overage]
  policy:
    decision: approval-required
    requirements:
      - verified-backup
      - migration-plan
      - approval-from-service-owner
      - approval-from-platform-operator
~~~

Monetary figures, timestamps, IDs, and policy labels here are **examples only**. In practice, securing metadata requires authenticating callers, authorizing preview retrieval, and storing snapshots/digests server-side; never trust a client-supplied YAML declaring `approval-required` or `approvedBy`.

The contract should include these minimum field groups:

| Group | Information to Publish |
|---|---|
| **Identity** | Preview ID, operation/request ID, resource, owner, environment |
| **Snapshot** | Request revision, catalog/contract version, baseline/policy version, implementation version |
| **Data source** | Backend type, refresh timestamp, plan scope, missing data |
| **Actions** | Resources, action types, changed fields, masked sensitive attributes |
| **Risk** | Impact level, reasons, dependent resources, data/disruption risk |
| **Cost** | Currency, estimation period, current/projected/delta, assumptions, coverage, and unknowns |
| **Policy** | Allow, deny, or approval-required; applied conditions |
| **Integrity** | Plan ID/digest, expiration time, preconditions to re-verify before apply |
| **Outputs** | Predicted endpoints or resource references if possible; publish real outputs only after verification |

### Displaying for Developer Needs

The portal should provide a **readable summary** and **expandable details**. For example:

> **2 affected resources:** 1 compute update, 1 storage replace.  
> **Risk:** Potential service disruption and data migration required.  
> **Estimated cost:** +48 USD/month for estimated components; excludes egress and backup overage.  
> **Status:** Not yet permitted to apply; requires backup, migration plan, and two approvals under example policy.

Developers can drill into specific diffs and explanations of why replacement is triggered. For sensitive data, the UI should show only **field names, change type, blast area, and support links** rather than exposing tokens or raw state contents.

## 5. Building Previews from Terraform/OpenTofu Plans

Terraform and OpenTofu both support **plan first, apply later**, though version details, plugins, providers, and integration mechanics must be verified per deployment. Human-readable terminal output should not be treated as a stable machine interface; the IDP needs an adapter responsible for translating plans into the shared contract.

### Illustrative Workflow

~~~bash
# Executed inside a platform-controlled runner with configured state backend and permissions
terraform init -input=false
terraform plan -input=false -out=tfplan
terraform show -json tfplan > plan.json

# Only after validating policy, approval, and plan integrity:
terraform apply -input=false tfplan
~~~

These commands are an **illustrative workflow** and lack provider, backend, variable, workspace, and execution permission configs to run standalone. In a real system, the IDP must not automatically run the final command simply because a plan was generated; approval policies and pre-apply checks must complete first.

**Sensitive-data warning:** saved plan files, JSON plans, and Terraform state can contain sensitive values, even when interfaces mark some outputs as sensitive. Store them in controlled, encrypted storage with TTL and least privilege; never post full **plan.json** to pull requests, send it over chat, or return it directly to all developers.

### Interpreting Change Semantics

A simplified illustrative plan snippet:

~~~json
{
  "resource_changes": [
    {
      "address": "module.invoice_bucket.some_resource",
      "type": "some_resource",
      "name": "invoice_files",
      "change": {
        "actions": ["delete", "create"],
        "before": {
          "storage_class": "standard"
        },
        "after": {
          "storage_class": "archive"
        },
        "after_unknown": {}
      }
    }
  ]
}
~~~

This snippet illustrates only **how to read actions and before/after**. The resource name **some_resource** does not correspond to a real provider resource. Real JSON contains more attributes, unknown values, sensitive fields, and structures varying by tool/provider.

The adapter should normalize:

1. **Resource address and ownership:** map module/provider addresses to service-catalog resource references.
2. **Action kind:** create, update, replace, delete, no-op, and data-source reads.
3. **Changed fields:** extract changed attribute names; properly mask or hash restricted information.
4. **Reason/risk:** why replacement occurs, affected dependencies, and data protection implications.
5. **Unknown values:** attributes unknown at plan time must be reported as unknown, never filled with fake values.
6. **Plan identity:** link to securely stored artifacts, config revision, state/version, and policy version.

### Easy-to-Miss Subtle Details

- **"Plan: 1 to add, 0 to change, 1 to destroy"** may represent a single resource being replaced, not two independent resources.
- **No changes** may only hold within the plan's scope and what the tool observed; it does not prove the entire system is drift-free.
- **Known after apply** means a value is not yet determined; do not use it as a precise cost measurement.
- **Create-before-destroy** can reduce downtime for certain resources, but is not guaranteed to work if resource names must be unique, the backend lacks capacity, or data requires migration.
- **Targeted plan/apply** and skipping state refresh are special tools that can yield previews missing dependencies. If used, the UI must clearly state scope and rationale.

Policies should be evaluated on the **normalized plan** as well as relevant **actual-state layers**. Inspecting request YAML alone is insufficient to catch provider-driven replacements.

## 6. Previewing with Kubernetes and Managed Service APIs

Not every backend returns an IaC-style plan. Do not build a UI pretending all changes carry equal certainty.

### Kubernetes

For Kubernetes, a common pattern compares desired manifests with observed state, combined with dry-run/admission or appropriate diff tools. Changes to Deployments, Services, Ingresses, NetworkPolicies, or custom resources can be evaluated.

Keep in mind:

- Changing a Deployment field can trigger pod rollouts and affect availability even though the Deployment object is not deleted.
- A CRD may provision external cloud resources via an operator; diffing the CRD's YAML **is not enough** to infer total cloud impact.
- Validating/mutating admission can alter effective configuration; reflect post-defaulting/mutation values where possible.
- Server-side dry-run and client-side validation have different scopes. Do not treat dry-run success as a guarantee that all dependent controllers will succeed.
- Where controllers maintain custom status/conditions, the adapter needs to know when a change is truly Ready.

### Managed Service APIs

An API provisioning databases, queues, or buckets might offer **dry-run/validate/estimate**, yet many APIs only provide create/update endpoints without a reliable diff.

In that case, previews must use a **change model derived from the service contract**, for example:

- If increasing database size is an API-supported update, describe the known impact.
- If changing region requires creating a new instance, present it as migration/replace per service design.
- If a provider cannot return a downtime estimate, mark it **unknown** and trigger policy review when required.
- If the service provisions via asynchronous workflows, the plan must link to an operation the IDP can observe after apply.

One way to design the adapter interface:

~~~text
interface ChangePreviewProvider {
    validate(desired, identity, policy) -> ValidationResult
    preview(desired, observed, context) -> ChangePreview
    assessCost(changePreview, priceContext) -> CostEstimate
    apply(approvedPreviewRef, idempotencyKey) -> OperationRef
    observe(operationRef) -> ObservedState
}
~~~

This is pseudocode for an **internal contract**, not a standard product API. If an adapter only supplies a partial forecast, **coverage/confidence** fields must reflect that. Never return "safe" simply because data is insufficient to detect risk.

## 7. Understanding Destructive Impact: Delete, Replace, and Indirect Changes

The core purpose of preview is not merely catching the word **delete**, but answering: **what could users lose, disrupt, or unintentionally alter?**

### Impact Matrix

| Resource / Operation | Primary Risk | Critical Checks |
|---|---|---|
| Deleting temporary dev environment | Loss of compute, endpoints, connectivity permissions | TTL, owner, dependencies, retained data |
| Deleting data-bearing bucket | Loss of data and version history | Retention, object lock, backups, deletion authority |
| Replacing persistent volume | Downtime or data loss without migration | Snapshots, migration plan, attach capability |
| Replacing database instance | Downtime, loss of unsynced changes | RPO/RTO, backup restore, cutover, app connections |
| Updating ingress from internal to public | Expands attack surface | TLS, auth, WAF/gateway, security approval |
| Editing IAM policies | Opens or blocks resource access | Compare effective permissions, blast radius, least privilege |
| Changing routes or DNS | Dropped connections or wrong routing | Dependency tree, DNS TTL, fallback path |
| Shrinking quota/scale | Insufficient capacity for load | SLOs, autoscaling, current running state |
| Changing region | Latency, compliance, data movement | Data residency, replication, egress costs |
| Deleting shared resources | Affects multiple services/teams | Ownership, consumer inventory, reverse dependencies |

### Building Blast Radius from the Dependency Graph

A resource can be shared across multiple services. For example, **shared-egress-gateway** serves three services; deleting the gateway impacts more than one environment.

~~~mermaid
flowchart LR
    Gateway["Shared egress gateway"] --> A["billing-api"]
    Gateway --> B["report-worker"]
    Gateway --> C["partner-sync"]
    A --> D["Payment partner"]
    B --> E["Object storage"]
    C --> F["Sync partner"]
~~~

Previews need to query a **trusted service catalog and dependency graph** to list at least known consumers. If inventory coverage is incomplete, display **"there may be consumers outside recorded scope"** rather than claiming the change only affects the current service.

**Do not judge risk solely by resource count.** A single change to a shared production routing table can be far riskier than creating dozens of new dev buckets.

### Data and Deletion Policies

Before a replace or delete on a data-bearing resource, verify clearly:

1. **Is there data that must be retained?** By contract, ownership, and regulations.
2. **Is there a valid backup?** Know the latest backup, status, and retrievability.
3. **Has recovery been verified?** Restore drills may be required; "backup job succeeded" does not guarantee recoverable data.
4. **Can RPO/RTO targets be met?** Where specific targets are committed, the migration plan must be checked against them.
5. **Who is authorized to approve residual risk?** Distinguish service owner, data owner, platform operator, and security approver.
6. **Is the timing appropriate?** Change windows, business events, and operations team availability.
7. **What is the recovery path?** Reversible and irreversible steps before and after switching data sources.

Setting a flag `destroyAllowed: true` in a developer manifest is insufficient proof of these conditions.

## 8. Risk Classification and Enforcing Policy Gates

A good risk engine uses **explainable, versioned rules**. Illustrative internal example:

| Level | Example | Control |
|---|---|---|
| **Low** | Creating a dev namespace with a standard profile | Auto-apply after policy checks |
| **Medium** | Upgrading staging compute profile with notable cost | Preview and owner confirmation; thresholds may apply |
| **High** | Opening production public ingress or sensitive IAM changes | Review by policy-authorized approver |
| **Critical** | Deleting production database, replacing data-bearing storage | Block until backup/migration plan and appropriate approvals exist |
| **Unknown** | Backend cannot determine impact on shared data | Do not default to Low; route to review or block |

Levels and actions are **illustrative rules**, not universal laws. An organization may require multi-level approvals for production while automating changes proven safe.

### Factors Determining Risk Level

- **Environment:** production, staging, dev; do not automatically assume every dev resource is unimportant.
- **Resource criticality:** irreplaceable data, admin privileges, shared networking, customer-facing services.
- **Action severity:** create/update/replace/delete, permissions added or revoked.
- **Blast radius:** consumer count, dependencies, degree of sharing.
- **Reversibility:** rollback vs. migration/restore; certainty of recovery.
- **Compliance:** data residency, retention, encryption, audit, mandatory approvals.
- **Cost impact:** cost delta, budget overruns, contractual commitments.
- **Evidence quality:** plan source, refresh timestamp, observation scope, unknown data.

Policy pseudocode example:

~~~text
evaluate(preview, context):
    if preview.containsUnapprovedPublicExposure:
        return DENY("PUBLIC_EXPOSURE_POLICY")

    if preview.deletesDataBearingProductionResource:
        require("data-owner-approval")
        require("verified-restore-evidence")
        require("approved-migration-or-deletion-plan")

    if preview.unknownCriticalImpact:
        return REVIEW_REQUIRED("INSUFFICIENT_IMPACT_EVIDENCE")

    if preview.projectedCostAboveAuthorizedBudget:
        require("budget-owner-approval")

    if anyRequiredEvidenceMissing:
        return APPROVAL_REQUIRED(missingRequirements)

    return ALLOW
~~~

Production rules must be defined by **resource type and data classification**, not merely by environment name strings. Approval evidence must be stored in a trusted system, bound to a specific **plan ID/digest**, and invalidated whenever the plan changes.

### Authorization and Separation of Duties

A developer may have permission to generate a preview without permission to apply. A team admin may approve budgets without authority to waive security policies. For destructive changes, an organization may require an **independent approver** separate from the requester to manage risk.

Never take an `approvedBy` field from a user request as proof of approval. Decisions must come from an authenticated workflow verifying **right person, right permission, right resource, right plan, right validity window**.

## 9. Cost Estimation: Forecasting Deltas, Not Just Totals

For developers, the most useful information is typically **"how much more per month will this change cost and why?"** rather than a long infrastructure price sheet.

A minimal cost preview should include:

- **Current estimate:** projected cost of keeping the current configuration over the comparison period.
- **Projected estimate:** projected cost of the new configuration under the same assumptions.
- **Delta:** projected minus current; positive means increase, negative means decrease.
- **Cost dimensions:** compute, storage, requests, data transfer, backups, managed-service fees, licenses if applicable.
- **Time horizon:** hourly, daily, or monthly; specify hours/month assumptions clearly.
- **Price context:** region, pricing tier, whether discounts are factored in, currency, price-sheet effective date.
- **Coverage and unknowns:** unestimated line items or missing usage data.
- **One-time cost:** migration, data transfer, snapshots, parallel resources running during cutover.

### Basic Formulas

For resources billed linearly by the hour:

~~~text
monthlyComputeEstimate
  = hourlyPricePerReplica * averageActiveReplicas * assumedHoursPerMonth

monthlyStorageEstimate
  = unitStoragePricePerGiBMonth * averageStoredGiB

deltaEstimate
  = projectedTotalEstimate - currentTotalEstimate
~~~

This is a learning model; not all cloud billing is linear or replica-based. Some services bill per request, actual CPU consumed, data versions, IOPS, provisioned throughput, geographic region, or commitment tiers.

### Concrete Numerical Cost Example

Suppose a **hypothetical price table** for illustration, corresponding to no real provider:

- CPU: **0.04 USD/vCPU/hour**.
- Memory: **0.005 USD/GiB/hour**.
- Each **small** profile replica requests **0.5 vCPU and 1 GiB**.
- Each **medium** profile replica requests **1 vCPU and 2 GiB**.
- Service runs continuously; use **730 hours/month** for simplicity.
- Object storage: **0.02 USD/GiB/month**; assume 100 GiB average during the month.

With **two small replicas**:

~~~text
Price per replica/hour
  = 0.5 * 0.04 + 1 * 0.005
  = 0.025 USD

Compute/month
  = 2 * 0.025 * 730
  = 36.50 USD

Storage/month
  = 100 * 0.02
  = 2.00 USD

Estimated total
  = 38.50 USD/month
~~~

Switching to **two medium replicas** while keeping storage unchanged:

~~~text
Price per replica/hour
  = 1 * 0.04 + 2 * 0.005
  = 0.050 USD

Compute/month
  = 2 * 0.050 * 730
  = 73.00 USD

Storage/month
  = 2.00 USD

Estimated total
  = 75.00 USD/month

Delta
  = 75.00 - 38.50
  = +36.50 USD/month
~~~

This example **excludes** networking, storage requests, backups, logging, monitoring, snapshots, cluster overhead, discounts, taxes, and load-driven fluctuations. If the autoscaler scales from two to four replicas, compute cost changes substantially. The IDP should provide **scenarios** or ranges when usage varies.

### Displaying Forecast Ranges for Autoscaling

If **2 to 4 medium replicas** are expected assuming stable replica utilization over the period:

| Illustrative Scenario | Average Replicas | Compute/Month | Plus 2 USD Storage |
|---|---:|---:|---:|
| Low load | 2 | 73.00 USD | 75.00 USD |
| Medium load | 3 | 109.50 USD | 111.50 USD |
| High load | 4 | 146.00 USD | 148.00 USD |

These are **scenario bounds**, not statistical confidence intervals. For better-grounded forecasts, the platform team can use historical telemetry, scaling frequency, peak hours, and seasonality, while stating the model and input data explicitly.

### Also Estimate Temporary Migration Costs

If replacing a database means creating a new instance and syncing data, for hours or days you may pay for **both old and new instances**, plus snapshots and data-transfer bandwidth. The preview plan should show:

- Steady-state operating cost after the change.
- One-time incurred costs.
- Parallel-run cost during cutover.
- Potential for temporary costs to keep rising if migration stretches out.

Do not compare only the **monthly price of the target resource** and ignore transition costs.

## 10. Limitations of Cost Estimates and How to Communicate Them

Not every pricing source can be summed cleanly into an exact total. Portions of usage data may be unknown at plan time.

| Source of Variance | Example | How to Present |
|---|---|---|
| **Unknown usage** | Future request counts or egress | Scenario-based estimates; mark excluded/unknown |
| **Autoscaling** | Average replicas varying with load | Min/expected/max cost range with assumptions |
| **Region or config pricing** | Region, storage tier, throughput | Use context-accurate pricing and record effective date |
| **Discounts/commitments** | Reserved capacity, enterprise agreements | Distinguish list price from net estimate if data exists |
| **One-time fees** | Migration, data transfer, snapshots | Separate one-time from recurring |
| **Shared resources** | Clusters, NAT, observability | State allocation method or uncalculated portion |
| **Data growth** | Storage after 3 months larger than today | Forecast based on growth and retention |
| **Provider price updates** | Unit rates changing between preview and apply | Store price catalog version; refresh as needed |
| **Actual billing** | Usage-based billing and custom rules | Compare estimate vs. actual; never promise exactness |

A cost preview missing prices for a major resource must display **partial** or **unknown**. Never set an unknown price to **0 USD**, as that misleads budget decisions.

**Cost estimates and budget policies are distinct.** A preview may show a +36.50 USD/month delta, yet spending authorization is decided only after checking budgets/team allowances and approval policies. A forecast below threshold still needs independent checks for destructive risks.

## 11. Approval Semantics: Approving the Exact Change

A severe bug occurs when a preview is generated in a pull request and approved, yet when the pipeline runs it **generates a new plan** with a different diff without requesting re-review.

The workflow should bind:

1. **Identity:** who requested it, and for which team/environment/resource.
2. **Input revision:** commit SHA or request generation; template, capability, and baseline versions.
3. **Resolved implementation:** IaC module, provider/adapter version, and mapping revision.
4. **Observed state version:** snapshot or state marker sufficient to detect stale plans.
5. **Plan artifact identity:** immutable digest of the exact reviewed content.
6. **Policy/approval decision:** approver, rationale, conditions, and expiration bound to the plan digest.
7. **Apply preconditions:** plan unexpired, permissions still valid, state unchanged against assumptions, and key quotas/policies still met.

### Time-of-Check / Time-of-Use (TOCTOU)

Suppose:

- 09:00: developer previews scaling from 2 to 4 replicas with refreshed current state.
- 09:05: SRE edits autoscaling config directly during incident response.
- 09:10: developer receives approval on the 09:00 preview.
- 09:20: pipeline applies.

Without detecting differences between **check time** and **use time**, apply can overwrite the emergency change or cause unintended effects.

The system should **reject stale plans** and require a fresh preview whenever input revision, state/version, or mandatory policies have changed materially. For workflows with saved plans, apply the exact approved artifact and use state locking/stale-plan detection while still checking live conditions that a plan cannot guarantee.

### Example Plan-Handling Rule

~~~text
apply(previewId, actor):
    preview = loadTrustedPreview(previewId)

    require(actor.hasPermission("apply", preview.resourceRef))
    require(preview.isApprovedOrAutoAllowed())
    require(preview.approvalBoundTo(preview.planDigest))
    require(now < preview.expiresAt)
    require(currentRequestRevision == preview.requestRevision)
    require(currentPolicyAllows(preview.resourceRef))

    lock(preview.resourceRef)
    try:
        require(statePreconditionsStillHold(preview))
        executeApprovedPlanArtifact(preview.planDigest)
        observeAndVerify()
    finally:
        unlock(preview.resourceRef)
~~~

Pseudocode illustrates **principles** only and does not guarantee atomic transactions across multiple cloud APIs. To prevent race conditions with multiple workers, locks and state preconditions must be managed by backends with appropriate synchronization; APIs themselves also need idempotency.

### Plan Expired While Approval Remains?

If a plan is invalidated, the old approval **does not automatically carry over** to a new plan with different content. A streamlined re-approval flow can be permitted when changes are insignificant, but that must still follow **verifiable rules** rather than blindly reusing the old decision.

## 12. Preview Workflows in GitOps and Pull Requests

Suppose the manifest for **invoice-api-prod** is managed in Git. A developer opens a pull request increasing the compute profile and changing the storage class.

A sensible workflow:

1. CI validates schema, ownership permissions, policies, and input constraints.
2. Resolver selects the right implementation version and builds a plan in a protected environment.
3. Adapter analyzes diffs, pricing, risks, and the dependency graph.
4. A bot posts a **filtered summary** on the pull request with an authorized link to view the detailed preview; never post raw plans/state containing secrets.
5. Policy gate determines required approvers; **plan** review and **source code** review can be separate permissions.
6. Upon merge or clicking Apply, the workflow verifies commit/plan/version and preconditions; on mismatch, it runs a new preview and requests approval per rules.
7. Apply with an operation ID, observe status, and publish results to portal and pull request.
8. Post-apply, run drift/compliance checks and update catalog/cost allocation.

Crucially, **source-code approval status is insufficient for destructive operations** if backend changes have not been evaluated. Conversely, avoid forcing developers through redundant approvals for low-risk changes already permitted for auto-apply by policy.

### Pull Request Comment: What Should Be Displayed?

~~~text
Infrastructure Preview — invoice-api-prod

Input revision: git:9cf21d7
Plan ID: prev-invoice-prod-042
Status: APPROVAL_REQUIRED

Compute: UPDATE small -> medium
Storage: REPLACE standard -> archive
Potential impact: DATA_MIGRATION_REQUIRED, SERVICE_DISRUPTION_POSSIBLE
Estimated recurring delta: +48 USD/month (partial)
Unknown costs: egress, backup overage
Required evidence: verified backup, migration plan
Required approvers: service owner, platform operator

Apply permission: BLOCKED until conditions are satisfied
Preview expires: 2026-12-01 09:30 UTC
~~~

This is an **illustrative notice template**, not an actual system plan. If certain costs cannot be calculated, never omit that line just to make the total cost appear lower.

## 13. Lifecycle and API for a Preview

Many IDPs expose previews as **finite-lived operations**. An illustrative API:

~~~http
POST /v1/environments/invoice-api-prod/previews
Content-Type: application/json
Idempotency-Key: invoice-prod-preview-042

{
  "desiredRevision": "git:9cf21d7",
  "reason": "Upgrade capacity and storage tier"
}

HTTP/1.1 202 Accepted
Location: /v1/previews/prev-invoice-prod-042

{ "previewId": "prev-invoice-prod-042", "phase": "Planning" }
~~~

~~~http
GET /v1/previews/prev-invoice-prod-042

HTTP/1.1 200 OK
Content-Type: application/json

{
  "previewId": "prev-invoice-prod-042",
  "phase": "AwaitingApproval",
  "actionSummary": {
    "create": 0,
    "update": 1,
    "replace": 1,
    "delete": 0
  },
  "cost": {
    "monthlyDeltaEstimate": 48,
    "currency": "USD",
    "coverage": "partial"
  },
  "risks": ["STORAGE_REPLACEMENT", "POSSIBLE_DATA_LOSS"]
}
~~~

### States to Keep Distinct

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Planning
    Planning --> PlanFailed: Failed to build plan
    Planning --> PolicyReview: Plan has evaluation data
    PolicyReview --> Denied: Policy violation
    PolicyReview --> Approved: Auto-allow / approved
    PolicyReview --> AwaitingApproval: Missing approval
    AwaitingApproval --> Approved: Exact plan approved
    AwaitingApproval --> Rejected: Rejected
    AwaitingApproval --> Expired: Timed out
    Approved --> Applying: Apply preconditions met
    Approved --> Expired: Plan stale
    Applying --> Verifying: Backend executed
    Applying --> ApplyFailed: Apply failed
    Verifying --> Completed: Conditions met
    Verifying --> ApplyFailed: Conditions not met
    Denied --> [*]
    Rejected --> [*]
    Expired --> [*]
    PlanFailed --> [*]
    Completed --> [*]
    ApplyFailed --> [*]
~~~

Not every IDP must use those exact state names. What matters is that **a successfully generated preview** does not mean **approved**, and **an API-successful apply** does not mean **the resource is Ready**.

The API must document how new previews for the same request are handled, cancelling old previews, idempotency keys, retries, TTL, data visibility permissions, error codes, and behavior if a requester leaves the organization or loses permissions before apply.

### Helpful Error Codes

| Illustrative Code | Situation | Feedback for Users |
|---|---|---|
| PREVIEW_UNAVAILABLE | Provisioner could not generate a sufficiently reliable plan | Note unsupported backend; retry or route to review |
| POLICY_DENIED | Action violates a mandatory guardrail | State constraint and how to adjust configuration |
| APPROVAL_REQUIRED | Missing required approval | State approval type and where to obtain it |
| PLAN_EXPIRED | Preview exceeded TTL | Prompt user to generate a new preview |
| PLAN_STALE | Request/state changed | State changed revision and prompt re-comparison |
| COST_ESTIMATE_PARTIAL | Missing pricing for major items | Publish uncalculated portions; may require review |
| REPLACEMENT_REQUIRES_MIGRATION | Replacing data-bearing resource | Require migration plan, backup, and confirmation |
| SHARED_DEPENDENCY_IMPACT | Resource affects multiple services | List known consumers and owners required to approve |
| PROVIDER_APPLY_FAILED | Backend errored during execution | Operation ID, partial state, and support channel |

Do not return a generic **"Permission denied"** error when the system actually needs an authorized person to approve; specific messages help users move forward. However, never expose topologies, secrets, or another team's data outside authorized scope.

## 14. Destructive Operations: Confirmation, Backups, Migration, and Rollback

**Approval for destructive operations is necessary in many environments, but it cannot replace a technical plan that preserves data.**

### Case 1: Deleting Resources Without Critical Data

For instance, a dev workload processing mock data, with a TTL and reproducible from a template. The IDP can allow self-service deletion after verifying ownership, dependency status, and policies. If storage resources are attached, class and retention must still be checked: ephemeral compute does not imply all data is ephemeral.

### Case 2: Replacing a Data-Bearing Volume

A preview shows a storage-class change leading to volume replacement. The workflow should require:

- Identifying which workloads use the volume, attach mode, and expected downtime.
- Identifying the latest snapshot/backup and verifying restore capability against commitments.
- Provisioning the target volume, transferring data, and verifying checksums or appropriate integrity checks.
- Testing application connectivity to the new storage and establishing a cutover window.
- Retaining the old volume for an agreed protection period if permitted.
- Deleting the old resource only under an approved **deletion policy**.

**Never assume** create-before-destroy alone is safe if the application writes concurrently, relies on immutable IDs, or requires consistency guarantees.

### Case 3: Switching a Production Database

A plan may display create new instance + modify DNS + delete old instance. Multiple dependencies, active writes, and RPO/RTO make this a **migration workflow**, not merely a Terraform apply.

Write freeze/unfreeze windows, data synchronization, health checks, rollback windows, connection switching, and old-instance deletion rules must all be designed. If new data has already been written to the new database, falling back to the old instance can lose data without a reverse-sync strategy. **Rollback is not by default the inverse of apply.**

### Case 4: Changing Network Policies or Permissions

Changing from private to public or widening an IAM policy may contain no delete action yet still require a security impact review. The preview must show the **delta in effective permissions** and access scope, especially when changes affect shared resources.

## 15. Post-Apply Reconciliation and Managing Drift

Every preview is point-in-time. After apply, the IDP should **reconcile predicted vs. actual**:

| Aspect | Preview Forecast | Post-Apply Measurement |
|---|---|---|
| Resources | Which create/update/replace/delete will occur | Actual resource inventory and executed actions |
| Status | Resources expected Ready | Conditions, endpoints, permissions, backups, health |
| Data | Zero data loss per migration plan | Restore evidence, integrity, replication if applicable |
| Access permissions | Private, restricted callers and egress | Effective network/IAM policies |
| Cost | Current/projected/delta | Actual billing/usage after an observation window |
| Risk | Expected disruption, consumer impact | Incidents, rollbacks, changes outside plan scope |
| Audit | Who approved which plan | Approval logs and executed implementation/version |

If apply fails partway through, status must state **which resources currently exist** and which steps need retry or compensation. Never automatically delete data for a "clean rollback" without an appropriate policy.

### Drift and Out-of-Band Changes

When an administrator modifies a resource outside the IDP, subsequent previews can detect drift. The system must distinguish high-risk drift (exposing a bucket publicly), intentional break-glass changes, and provider-generated values. Depending on severity, the workflow can alert, require review, or auto-reconcile.

For severe security changes, appropriate **runtime** controls are necessary; you cannot rely solely on the next preview to catch issues that have already occurred.

## 16. Preview UX: Concise First, Details on Demand

Most developers just want to know **can this be applied and why**. The interface should prioritize information that changes decisions:

1. **Conditional conclusion:** Allowed, Approval required, Blocked, or Preview incomplete.
2. **Change summary:** counts of create, update, replace, delete; affected resources.
3. **Key risks:** data loss, downtime, widened access, dependency impacts.
4. **Costs:** current, projected, delta, and unestimated items; show scenarios when usage varies.
5. **Required actions:** revise request, provide migration plan, verify backups, obtain approvals, or refresh preview.
6. **Detailed information:** resource/field diffs, versions, timestamps, plan conditions, logs, and links to service catalog/runbooks.

Colors and icons help spot impact, but must not be the sole indicator. Terms like **Replace** and **Possible data loss** must appear explicitly as text so users can read them in CLI and APIs.

### Distinguishing Unknown from Zero Risk

When a backend cannot forecast an action, the interface must use an **Unknown impact** label, stating the limitation and who owns the assessment. Never show "0 resources impacted" just because an adapter returned an empty list due to an error.

A **no-op** plan must also describe what was checked. Desired state might match recorded state while an external dependency is broken; preview does not replace health checks and compliance scans.

## 17. Testing Preview Capabilities

The preview layer must be tested as a **product contract and safety mechanism**.

### Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Valid creation request | Preview lists creates, cost estimate, policies |
| Increasing replicas within quota | Update is not misclassified as replace |
| Changing immutable attribute | Replace detected with corresponding warning |
| Deleting data-bearing storage | Policy requires appropriate evidence and approvals |
| Deleting stateless dev workload | Evaluated under published owner/TTL and policies |
| Expanding IAM / opening public ingress | Security impact clearly surfaced even on update |
| Unknown cost dimension | Coverage partial/unknown, never treated as 0 |
| Multiple consumers of shared resource | Preview lists known dependencies and blast radius |
| Terraform plan contains sensitive values | API/comment preview filters data; raw artifact protected |
| Preview done but Git commit changes | Apply blocks stale plan, requires re-preview |
| Approval bound to old digest | Does not apply a different plan |
| Preview TTL expired | Apply does not proceed |
| Backend apply fails midway | Operation reports partial state, safe retry |
| API retry with same idempotency key | No duplicate operation/resource created |
| Plan shows no-op despite drift | System is not declared safe based solely on no-op |
| Portal, API, and GitOps | Consistent risk/approval results for identical input and context |

### Test Layering

- **Unit tests:** action normalization, cost math, risk classification, policy conditions, error messages.
- **Contract tests:** backend adapters accurately return action definitions, unknown fields, outputs, and stale-state handling.
- **Integration tests:** in a sandbox, run real create/update/replace/delete and confirm preview reflects impacts.
- **Failure-injection:** provider timeouts, state lock conflicts, changed input revisions, lost approvals, unresponsive cost providers.
- **Security tests:** attempting to access another team's plan, bypass approvals, submit forged plan digests, or leak sensitive data in logs/PRs.
- **Data safety tests:** deletions with retention, failed backups, migrations without rollback, and shared dependencies.

Do not write tests that merely assert the string "Approved" without verifying **right resource, right plan revision, and right approver**.

## 18. Operations and Measuring Developer Experience

Strong preview capabilities reduce incidents, yet if simple requests take hours to generate a plan, self-service UX remains poor. The IDP must balance reliability with speed.

| Metric | Suggested Definition | Improvement Question |
|---|---|---|
| **Preview latency p50/p95** | From valid request to plan, cost, and policy output | Which resolver or provider causes delays? |
| **Preview completion rate** | Share of valid requests producing an adequately informed preview | Which backends lack preview adapters? |
| **Cost coverage** | Share of line items with estimates rather than unknown | Which pricing/usage data is missing? |
| **Estimate accuracy** | Variance between forecast and actual over a measurement period | Are scale/egress assumptions too optimistic? |
| **Destructive changes caught** | High-risk replaces/deletes flagged and handled pre-apply | Are guardrails working? |
| **Approval cycle time** | Time from preview awaiting approval to decision | Which approval types are blocking self-service? |
| **Stale-plan rejection rate** | Share of applies blocked due to stale previews | How should TTL, concurrency, and UX be tuned? |
| **Unexpected change rate** | Actual actions differing from forecast within controlled scope | Which conditions are adapters/previews missing? |
| **Change failure rate** | Share of applies causing resource/service errors | Do plans, tests, or rollbacks need improvement? |
| **Developer satisfaction** | Clarity of risks, costs, and block reasons | Are summaries and docs clear enough? |

Separate **rejected by policy**, **preview unavailable**, **approval waiting**, and **apply failed**. They point to different improvements. For example, long approval waits may indicate a golden path needs further automation, while low cost coverage points to improving pricing and usage data.

An SLO like **95% of previews for standard dev requests ready within 60 seconds** is only an **illustrative way to set targets**, not a universal standard for every platform. Actual values must reflect resource complexity, backend timings, protection requirements, and developer needs.

## 19. Practical Scenario: Changing Compute Profile and Deleting Storage

The **analytics** team owns a production worker and a bucket holding aggregated data. They want to:

- Upgrade compute profile from **small** to **medium**.
- Replace an active bucket with a new bucket in another region.
- Delete the old bucket immediately after creating the new bucket.
- Keep existing internal connectivity permissions.

The preview shows:

~~~yaml
# Illustrative preview data
environment: prod
resourceChanges:
  - resource: analytics-worker
    action: update
    impact: rolling-update-possible
  - resource: analytics-results-old
    action: delete
    impact: contains-data
  - resource: analytics-results-new
    action: create
    impact: new-region
costEstimate:
  recurringDelta: "+32 USD/month"
  oneTimeMigration: unknown
  exclusions:
    - cross-region-data-transfer
    - temporary-dual-storage
policy:
  decision: approval-required
  reasons:
    - PRODUCTION_DATA_DELETE
    - CROSS_REGION_MIGRATION
    - INCOMPLETE_MIGRATION_COST
~~~

### Questions

1. Which preview findings carry higher risk than the compute upgrade?
2. What is missing from the "+32 USD/month" estimate, and is it sufficient for a budget decision?
3. Why does successfully creating the new bucket not mean the old bucket can be deleted?
4. When must the target region be evaluated for data residency and data transfer?
5. If the developer changes the target region after approval, how must the IDP handle the plan and approval?
6. Which conditions must be met before marking the new resource Ready?
7. Post-apply, how do we verify data and access permissions moved correctly?

### Analysis Guidance

The primary risks are **deleting a bucket holding production data**, **moving data across regions**, and **ensuring the service can read/write the new data**, not merely the compute increase. Backup/restore capability, data integrity, retention policies, residency constraints, cutover strategy, and permission controls must all be verified. Migration costs, cross-region bandwidth, dual storage, and backups remain unknown.

If the region changes after approval, the old plan loses integrity against the request and must be regenerated and re-approved per policy. Ready should be published only once the target resource, permission bindings, required data, endpoints, and operational conditions are verified. The old bucket may be deleted only after committed steps and protection windows expire.

A strong solution delivers a **reasoned decision**, an action checklist, and safety verification criteria. Merely saying "click Apply after reviewing the Terraform plan" is insufficient.

## 20. Acceptance Checklist for Preview Capabilities

- [ ] Every provisioning/change request can generate a preview before apply, or clearly communicates its capabilities and limits.
- [ ] Previews link to resource, owner, environment, contract version, and request revision.
- [ ] Action taxonomy distinguishes create, update, replace, delete, no-op, and unknown.
- [ ] Replace and delete evaluate data, downtime, permissions, dependencies, and recoverability.
- [ ] New permissions or high-risk network changes are highlighted even when the backend only reports an update action.
- [ ] Cost estimates include current, projected, delta, currency, billing period, assumptions, coverage, and one-time costs.
- [ ] Unknown costs are never coerced to 0, nor are estimates promised to equal actual bills.
- [ ] Policy gates output allow/deny/approval-required with actionable reasons.
- [ ] Approvals bind to the exact plan digest, resource, authorized approver, and expiration window.
- [ ] Apply checks for stale plans, revisions, state, policies, and critical preconditions right before execution.
- [ ] Saved plans, state, and raw JSON are protected because they may contain sensitive details.
- [ ] API, portal, and GitOps present consistent results with appropriate access controls.
- [ ] Operations are idempotent; retries, partial failures, compensation, and rollbacks follow resource-specific policies.
- [ ] Post-apply includes observe/verify, stores predicted-vs-actual evidence, audits, and updates the service catalog.
- [ ] Contract, security, migration, and failure-injection tests cover destructive flows.
- [ ] Metrics track preview latency, cost coverage, approval delays, unexpected changes, and developer experience.

### Conclusion

Previewing changes, costs, and destructive operations is a **product capability** of an Internal Developer Platform. It helps developers understand what actions a self-service request will translate into, what will be affected, and roughly how much it may cost before exercising permissions to create, modify, or delete resources.

A trustworthy preview must **clearly state what is known and unknown**, separate config changes from data impacts, bind approvals to the exact plan version, and verify post-apply state. In doing so, IDP golden paths can move fast on safe operations while retaining control over costly, destructive, or multi-service changes.
