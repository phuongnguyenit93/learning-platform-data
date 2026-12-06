# Displaying Permissions, Estimated Cost, and Blast Radius Before Execution

## 1. Why Must Developers See Impact Before Clicking Confirm?

An **Internal Developer Platform (IDP)** helps developers self-create services, request databases, spin up test environments, grant access, or deploy application versions. Self-service is only genuinely helpful when users **understand the decision they are about to make**, rather than merely seeing a **Create**, **Deploy**, or **Apply** button.

Consider three cases:

- A developer creates a preview environment without realizing the resources will continue incurring charges after the pull request closes.
- A developer increases production replicas without realizing the change impacts team quota, running pod count, and budget.
- A developer requests data read access for an app without noticing the generated permission spans the entire namespace, broader than intended.

All three requests may be schema-valid. The gap lies in **decision information**: the user has not yet seen permissions, cost, or blast radius before the action executes.

In **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, the IDP is designed as an **internal product** enabling developers to scaffold services, provision resources, and deploy via *golden paths* using a service catalog, templates, self-service APIs, and *guardrails*. Therefore, the self-service interface needs to provide an explainable **pre-action preview** for impactful operations.

A good preview answers five questions:

1. **What am I requesting?** Target, action, environment, and changing parameters.
2. **Do I have permission to do this?** Identity, permission scope, policy conditions, and required approvals.
3. **How much might it cost?** Incremental cost, expected total cost, duration, assumptions, and uncertainty.
4. **What might it affect?** Services, data, users, infrastructure, dependencies, availability, and recoverability.
5. **What happens after I confirm?** Starts an operation directly, opens a PR, awaits approval, or deploys; when is it truly considered complete?

**Important:** a "preview" is point-in-time decision support. Plan results can change when quotas, pricing, policies, identities, or infrastructure state shift. The backend must still revalidate at apply time.

### Learning Objectives

After this lesson, you will be able to:

- Design previews showing **effective permissions**, **assumption-based cost estimates**, and **blast radius**.
- Distinguish **user intent**, **proposed plan**, **policy decision**, and **observed post-apply state**.
- Combine role/attribute-based authorization, quotas, budgets, approvals, and policy-as-code with understandable interfaces.
- Present the same decision consistently across portal, CLI, API, and Git/PR.
- Design change controls, audit trails, and experience metrics without creating false security.

## 2. What Boundaries Does a Self-Service Operation Cross?

A "create database" request may pass through developer identity, service permissions, environment policies, quotas, budgets, and provisioning engines. To avoid mixing responsibilities, define:

| Concept | Question Addressed | Example |
| --- | --- | --- |
| **Intent** | What outcome does the user want? | "Create a database for `orders-api` in staging" |
| **Context** | Where does the operation take effect? | Service, team, environment, data, region |
| **Desired change** | How does desired state differ from current? | From no database to one `standard` database |
| **Authorization** | Is the actor allowed to perform this action? | Developer has permission to request resources on team's service |
| **Policy decision** | Does the action comply with guardrails? | Within quota, private network, internal data |
| **Approval** | Does another authority need to agree? | Production requires service owner review |
| **Cost estimate** | What is the expected cost and confidence level? | Incremental cost over 24 hours, excluding live traffic |
| **Impact analysis** | Which resources, dependencies, and users are affected? | New DB, secret reference, IAM binding, pipeline |
| **Execution plan** | What steps will the workflow execute? | Create DB → secret reference → binding → verify |
| **Observed result** | What did the system actually do? | DB `READY`, binding complete, connectivity test passed |

Do not collapse all of these into a single **PASS** status. A request can:

- Be validly proposed by a user yet require reviewer approval;
- Comply with policy yet exceed recommended budget;
- Have clear cost estimates yet unpredictable downtime;
- Be approved yet still have a chance of failing during provisioning.

The preview must specify **exactly what was checked, what remains uncertain, and what requires follow-up action**.

## 3. Ordering Information Around User Decisions

Presentation order shapes decision quality. For a typical operation, lay out sections in this order:

1. **What you are about to do:** action, service, environment, summary of changes.
2. **Eligibility:** permitted, denied, requires review, or pending checks.
3. **Critical impacts:** downtime, data loss, permission expansion, production impact, affected dependencies.
4. **Cost and quota:** increase, units, period, budget warnings.
5. **Plan details:** resources created/modified/deleted, manifest/plan diff, policy checks, and assumptions.
6. **Confirmation step:** whether action starts immediately or creates a PR; link to track status afterward.

For high-risk operations, **critical warnings must be visible before confirmation**, never buried inside an "Advanced" accordion.

### Sample Summary

Illustrative example for scaling a service's resources:

| Field | What the User Needs to See |
| --- | --- |
| Action | **Scale replicas** of `team-commerce/orders-api`: from **2** to **3** |
| Environment | **Production** |
| Identity | Requesting as `team-commerce/developer` |
| Permissions | Permitted to **propose change**; requires **review** to apply |
| Impact | Affects production workload; rollout may change running pod count |
| Incremental cost | **Approx. +36.50 USD/month**, under illustrative pricing assumptions below |
| Quota | Leaves 2 CPU quota remaining in this example |
| Next | **Create PR**; deploys only after review and required checks |

Never say "Deployed" in a preview. If the primary action only opens a PR, the button label should be **Create change request** or **Create pull request**, not **Apply to production now**.

## 4. Showing Permissions: Who Can Do What, on Which Target?

A common design flaw is simply enabling/disabling a button without explanation. Users need to know their **effective permissions for the specific action**, without reading the organization's entire ACL or policy suite.

### 4.1. Separating Identity, Roles, and Effective Permissions

- **Actor:** human, CI workload, or automated service submitting the request.
- **Role/group:** permission sets granted via IAM, RBAC, or IdP.
- **Resource scope:** service, namespace, project, cluster, environment, data class.
- **Action:** create, read, update, deploy, rotate, decommission, or grant-access.
- **Context/condition:** production environment, timing, account, data classification, tags, quota limits.
- **Effective decision:** allowed, denied, or may propose subject to review.

Holding a "developer" role does not imply access to all projects. Effective permissions must be evaluated across **actor + action + resource + context**.

~~~mermaid
flowchart LR
    Actor["Actor / workload identity"] --> PDP["Authorization + policy decision"]
    Action["Action + target"] --> PDP
    Context["Team, environment, data class"] --> PDP
    PDP --> Allow["ALLOWED"]
    PDP --> Deny["DENIED"]
    PDP --> Review["REQUIRES_APPROVAL"]
    PDP --> Unknown["UNKNOWN / check failed"]
~~~

`UNKNOWN` must be presented differently from `DENIED`: a failing permission check is different from a policy confirming the user lacks access. For sensitive actions, if permissions cannot be verified, the backend must **fail closed (deny execution safely)** while returning a clear message.

### 4.2. Permission Content to Display

Example in the portal:

> **Permissions for this request:** You can create a `standard` database for `orders-api` in staging within quota. Default access is restricted to `orders-api`'s workload identity. To share the database with another service, submit a separate access change request.

If unauthorized:

> **Cannot submit request:** Your current account lacks permission to provision production resources for `orders-api`. You can select staging or open an access request. Policy code: `PROD_RESOURCE_PERMISSION_REQUIRED`.

If review is needed:

> **May propose, approval required:** Production changes require a PR and service owner review. You can create the PR; resources will not change until all checks complete.

In all three cases, **the backend must re-enforce permissions** upon receiving the request, even if the form hid invalid choices.

### 4.3. Highlighting Granted or Expanded Permissions

For access-granting actions, the crucial question is not only "can the actor grant?" but also **what the new permission allows whom to do**.

| Detail to Preview | Example |
| --- | --- |
| Grantee principal | Workload identity of `payments-worker` |
| Target resource | Topic `orders-events` |
| Actions | `publish`, excluding `consume` or `admin` |
| Scope | Single topic in staging |
| Duration | Persistent until revoked per policy |
| Expansion delta | From no access → `publish` |
| Risks | May emit unintended events; requires audit and quota |
| Approval | Topic service owner if policy requires |

Do not dump complex raw policy documents and expect users to parse them. Provide **business-language explanations** alongside technical details for verification when needed.

### 4.4. Protecting Sensitive Info in Previews

Never let a "view permissions" feature leak:

- The existence, names, or owners of another team's resources when the user lacks visibility.
- Sensitive IAM groups, unpublished internal policies, or credentials.
- Secret values, password-bearing connection strings, or access tokens.
- Full network topologies or deployment zones outside the user's authorized scope.

Show **what is sufficient for the user to decide** and provide links to docs or access-request workflows instead of dumping raw authorization data to the UI.

## 5. Cost Estimates: Supporting Decisions Without Promising Exact Invoices

Projected costs are usually **assumption-based estimates**, not guaranteed bills. An operation can incur both continuous runtime charges and variable charges from traffic, storage, backups, egress, or events that the platform cannot predict ahead of time.

### Cost Questions to Answer

1. **What is the current cost?** Where reliable data exists.
2. **If applied, what is the projected cost?**
3. **What is the projected delta (+/−)?** Often the most actionable figure.
4. **Over what time period?** Hourly, daily, monthly, TTL duration, or yearly.
5. **Where do prices and configs come from?** Refresh date, currency, discount model.
6. **What does the estimate include and exclude?**
7. **Does it exceed quota/budget/thresholds?** Hard caps differ from budget alerts.
8. **Which choices can the user adjust to lower cost?** Profile, size, TTL, replica count, or environment.

### 5.1. Basic Cost Breakdown

| Cost Component | Examples | How to Display |
| --- | --- | --- |
| **Time-based compute** | CPU, RAM, VMs, nodes | Assumed unit price, quantity, runtime hours |
| **Storage** | Volumes, DB storage, snapshots | Capacity, retention period, expected growth |
| **Network/egress** | Internet/cross-region traffic | If data missing, mark variable or unestimated |
| **Managed services** | Databases, queues, load balancers | Fixed/tiered fees, billable usage dimensions |
| **Usage-based** | Requests, events, queries, log ingestion | Estimated from history or scenario ranges |
| **One-time/change cost** | Migrations, temporary backups, data transfer | Separate one-off charges if present |
| **Shared overhead** | Shared clusters/observability | State whether internal allocation applies |
| **Savings/credits** | Discounts, reserved capacity, internal credits | State calculation method and certainty |

Never roll everything into one neat number while omitting major unestimated components.

### 5.2. Incremental Cost, Total Cost, and Lifecycle

Suppose workload `orders-api` currently runs **2 replicas**, scaling to **3**. Using **illustrative assumptions**: each replica carries an allocated cost of 0.05 USD/hour; one month is 730 hours; all replicas run continuously and other charges are excluded.

~~~text
Current:  2 replicas × 0.05 USD/hour × 730 hours = 73.00 USD/month
Projected: 3 replicas × 0.05 USD/hour × 730 hours = 109.50 USD/month
Delta:    109.50 − 73.00 = +36.50 USD/month
Change:   +50% for this illustrative compute component
~~~

This is an **illustrative calculation using hypothetical pricing**, not real cloud rates. In real billing, replicas may share nodes, autoscale, use committed discounts, vary in uptime, or scale non-linearly; publish your methodology instead of claiming bills will rise by exactly 36.50 USD.

For a 24-hour preview environment, **total cost through TTL expiration** is more useful than a monthly rate. If a resource has no TTL, state "continues accruing cost until decommissioned."

### 5.3. Estimate Ranges and Confidence Levels

Not all forecasts carry equal accuracy. Use clear confidence tiers:

| Estimate State | When Used | How to Communicate |
| --- | --- | --- |
| **Calculated from relatively fixed config** | E.g., known replica count and unit rates | "Approx. X/month assuming continuous runtime" |
| **Based on historical usage** | Recent log/network/request telemetry exists | "Approx. X–Y based on the last 30 days" |
| **Scenario-based** | No traffic yet; low–high usage profiles exist | "Estimated X–Y assuming traffic A–B" |
| **Cannot estimate reliably** | Missing rates, usage data, or complex resource | "No reliable estimate yet; review required" |

When data is missing, **never display 0** as if free. "Unable to estimate" is a state that must be managed, especially for production or high-budget resources.

### 5.4. Verifiable Cost Breakdown

Preview table example:

| Component | Current | After Change | Delta | Notes |
| --- | ---: | ---: | ---: | --- |
| Allocated compute | 73.00 USD/mo | 109.50 USD/mo | +36.50 USD/mo | Example assumption `0.05 USD/replica-hour` |
| Storage | Not included | Not included | Unknown | No storage change requested, though behavior may shift |
| Network egress | Variable | Variable | Unknown | Depends on live traffic |
| **Estimable portion** | **73.00** | **109.50** | **+36.50** | Not total invoice |

**UX rule:** the headline figure can read `+36.50 USD/month (estimable portion)`; excluded items must sit nearby, not hidden inside a tooltip. If the organization uses VND or internal chargeback units, specify the currency and conversion policy where applicable.

## 6. Quota, Budget, and Permissions Are Three Separate Questions

On a "Resource size" form, a user may be permitted to provision 4 CPUs while the team has only 2 CPUs of quota left, and monthly budget is already past its warning threshold.

| Control | Purpose | Example Feedback |
| --- | --- | --- |
| **Authorization** | Is the actor permitted to request this resource? | "You can submit requests in staging" |
| **Quota** | Does the resource fit technical limits? | "2 CPU quota remaining; 3 additional CPUs requested" |
| **Budget** | Does forecasted spend exceed financial targets? | "Estimate exceeds team warning threshold by 12%" |
| **Policy/guardrail** | Do attributes meet standards? | "Production requires backups and encryption" |
| **Approval** | Does an authority need to sign off? | "Requires service owner and FinOps review" |

Do not lump all five under "Permission denied." Each has a **different remediation path**: request access, shrink resources, shorten TTL, review budget, or open an approval request.

### Current Quota Differs From Actual Capacity

"2 CPUs of quota remaining" does not guarantee cluster nodes have room to schedule the workload. A plan may say **within quota**, while the scheduler or cloud provider can still fail due to capacity. Distinguish **limits**, **current capacity**, and **final outcomes**.

### Hard Limits and Soft Warnings

Policies may specify an estimated cost threshold that **cannot be exceeded** without approval (hard guardrail), whereas a budget warning is a prompt to reconsider. Previews should label clearly:

- **BLOCKED:** cannot proceed under current conditions.
- **REQUIRES_APPROVAL:** can submit request, not yet applied.
- **WARNING:** can proceed, should weigh impact.
- **INFO:** informational reference.
- **UNKNOWN:** could not verify; follow missing-data policy.

Never distinguish solely by color; include text and next steps.

## 7. Blast Radius: What Could Actually Change?

**Blast radius** is the scope of resources, services, users, or processes that could be affected if an operation applies changes or fails. Fewer lines in a diff do not guarantee a small blast radius.

For example, editing one service's secret config might touch a single manifest yet break database connections for multiple dependent workloads. Conversely, spinning up an isolated preview environment may create many resources with nearly zero production impact if properly isolated.

### Impact Dimensions to Describe

| Dimension | Specific Question |
| --- | --- |
| **Direct resources** | Which services, deployments, DBs, secrets, IAM roles, or queues are created/modified/deleted? |
| **Downstream/upstream dependencies** | Which consumers, API clients, queue subscribers, or systems depend on it? |
| **Environment scope** | Dev, staging, production, multi-cluster, or multi-region? |
| **Affected users** | Which internal teams, staff, external customers, or automations? |
| **Data** | Any risk of data loss, schema changes, retention, replication, or backup shifts? |
| **Availability** | Potential downtime, added latency, restarts, failover, or reduced capacity? |
| **Security** | Permissions broadened/narrowed, network exposure changed? |
| **Cost and operations** | Which shared resources/quotas/budgets/alerts are impacted? |
| **Reversibility** | Instant rollback, partial recovery, or requires data restore? |
| **Unknown scope** | Where are unregistered dependencies or incomplete data? |

An **impact graph** helps the platform automate forecasts:

~~~mermaid
flowchart LR
    Change["Change: orders-api production"] --> App["Deployment / pods"]
    App --> Ingress["Ingress / API endpoint"]
    App --> Database["Orders database"]
    App --> Queue["Order events"]
    Ingress --> Clients["API clients"]
    Queue --> Consumers["Downstream consumers"]
    Database --> Data["Persistent data / backup"]
~~~

Edges in the diagram represent **illustrative dependency relationships**. Distinguish "discovered in catalog/telemetry" from "confirmed impacted." An incomplete service catalog cannot produce a complete impact estimate.

### Use Appropriate Certainty Language

- **Known:** "Modifies the deployment manifest of `orders-api` in production."
- **Likely:** "Rolling update may restart up to a portion of pods under the current strategy."
- **Unknown:** "Insufficient data on external consumers behind the API gateway."
- **Conditional:** "If readiness fails and no healthy pods remain, requests may error."

Avoid claiming "zero downtime" solely because `RollingUpdate` is configured; actual results depend on readiness probes, capacity, dependencies, and rollback settings.

## 8. Techniques for Determining Blast Radius From Multiple Data Sources

No single source suffices to predict every impact. A mature IDP combines multiple signals:

1. **Desired-state diff:** Terraform plan, Kubernetes manifest diff, Helm template diff, or GitOps preview.
2. **Service catalog:** ownership, environment, dependencies, lifecycle.
3. **Runtime state:** active workloads, replicas, health, active connections, traffic.
4. **Policy & IAM:** grantee principals, resources, and allowed actions.
5. **Telemetry:** traces, service maps, event flows, permitted logs/metrics.
6. **Cost/quota engine:** resource types, projected rates, budgets, and historical usage.
7. **Deployment strategy:** rolling, blue/green, canary, migrations, database schema changes.
8. **Operational knowledge:** runbooks, backups, recovery objectives, maintenance windows, and incident history.

Each source may lag or have gaps. Previews should attach **observation timestamps**, **analysis scope**, and **key limitations**.

### Change Categories: Create, Update, Delete, Replace

A readable diff must distinguish:

| Type | Meaning | Risks to Highlight |
| --- | --- | --- |
| **CREATE** | New resource will be provisioned | Accrued cost, owner, permissions, TTL |
| **UPDATE_IN_PLACE** | Updates existing resource | Restarts, downtime, config/runtime drift |
| **REPLACE** | Deletes and recreates because field is immutable in-place | Identity loss, downtime, data loss, and migration |
| **DELETE** | Resource is removed | Data, dependencies, retention, rollback |
| **NO_CHANGE** | No desired-state difference | Drift or observed-state divergence may still exist |
| **UNKNOWN** | Engine lacks data to determine | Must state limitation; may require review |

**REPLACE** must stand out in summaries. A "rename" request can trigger resource replacement and data loss if the IaC tool implements it via recreate; users must know before approving.

## 9. Previews Must Clarify Risk Levels

Changes can be grouped by risk tier to calibrate detail density and confirmation controls. This is a **reference framework**, not a rigid taxonomy.

| Change Tier | Examples | Suggested Visibility/Control |
| --- | --- | --- |
| **Low risk, easily reversible** | Creating TTL-bound preview env within quota | Brief summary of permissions, TTL cost, and cleanup link |
| **Moderate risk** | Scaling staging replicas | Clear diff, quota impact, projected cost delta, and health checks |
| **High risk** | Modifying production, expanding IAM access | Prominent impact analysis, policy, approval, rollback plan |
| **Potentially destructive** | Deleting a database, change forcing replacement | Explicit target confirmation, retention/backup, data-loss risk, proper review |
| **Unknown impact** | Changing network topology, missing dependency data | Shows `UNKNOWN`, triggers extra policy checks |

Approvals must follow **actual risk and permissions**, not how many fields appear on a form. An "I understand the risks" checkbox never replaces authorization, reviews, tests, or guardrails.

### Proportional Confirmation

For a small dev DB, a **Create database** button and short summary suffice. For deleting a production database, require explicit confirmation of resource ID/environment and consequences, plus independent review per policy. Never reuse the same "Are you sure?" modal for every action, or users will develop click-through fatigue.

## 10. Designing the Plan → Review → Execute → Verify Flow

A clear journey can look like:

~~~mermaid
flowchart TD
    Intent["Request from portal / CLI / API / Git"] --> Normalize["Normalize input and context"]
    Normalize --> Plan["Generate plan + auth/policy + cost + impact"]
    Plan --> Decision{"Can proceed?"}
    Decision -- "Blocked" --> Fix["Show reasons and fix paths"]
    Decision -- "Approval required" --> Review["Review, PR, required checks"]
    Decision -- "Executable" --> Confirm["Intentional confirmation"]
    Review --> Recheck["Revalidate before apply"]
    Confirm --> Recheck
    Recheck --> Execute["Provision / deploy / reconcile"]
    Execute --> Verify["Verify + health + audit"]
    Verify --> Status["Operation and observed outcome"]
    Recheck -- "Plan stale" --> Refresh["Refresh plan and show changes"]
    Refresh --> Plan
~~~

### Key Control Points

- **Plans must be read-only if advertised as dry-run.** If checking requires reserving quota or creating temporary objects, disclose side effects and lifecycle; do not label it "view-only."
- **Reviews approve exact content.** If payload changes post-review, re-evaluate approvals.
- **Apply binds to a valid plan.** Never apply an old plan when cost, permissions, or impact have shifted meaningfully.
- **Verify uses observed state.** A merged PR or `202 Accepted` does not mean the resource is ready.
- **Cross-channel audit.** Record actor, request, plan/manifest version, policy decision, review, operation, and outcome.

When decisions rely on volatile data, use `planId` and `expiresAt`. Even an unexpired plan does not guarantee quota/capacity remains unless backed by an explicit reservation.

## 11. Data Contract for a Preview

Define **one plan/preview contract** so portal, CLI, API, and Git present consistent meaning. Example request for `orders-api`:

~~~yaml
apiVersion: idp.example.internal/v1
kind: DeploymentChangeRequest
metadata:
  name: scale-orders-api
spec:
  serviceRef: team-commerce/orders-api
  environment: production
  action: scale
  desired:
    replicas: 3
  delivery: gitops
~~~

This model is **hypothetical for learning design**, not a specific IDP schema.

A preview response could be structured as:

~~~json
{
  "planId": "plan-4301",
  "serviceId": "team-commerce/orders-api",
  "environment": "production",
  "action": "deployment.scale",
  "baseVersion": "git:abc123",
  "desiredVersion": "git:def456",
  "expiresAt": "2026-12-01T09:30:00Z",
  "authorization": {
    "actorType": "human",
    "decision": "MAY_REQUEST",
    "scope": "team-commerce/orders-api:production",
    "requiresApproval": true,
    "reviewReason": "PRODUCTION_CHANGE"
  },
  "cost": {
    "currency": "USD",
    "period": "month",
    "estimatedDelta": 36.5,
    "estimateType": "ILLUSTRATIVE",
    "assumptions": [
      "1 replica = 0.05 USD/hour",
      "730 runtime hours/month",
      "excludes network and shared infrastructure"
    ]
  },
  "impact": {
    "knownChanges": [
      {
        "kind": "Deployment",
        "id": "orders-api",
        "action": "UPDATE_IN_PLACE",
        "before": {"replicas": 2},
        "after": {"replicas": 3}
      }
    ],
    "affectedEnvironment": "production",
    "potentialRisks": ["rollout may restart pods"],
    "unknowns": ["external client dependency mapping incomplete"]
  },
  "checks": [
    {"code": "SCHEMA_VALID", "status": "PASS"},
    {"code": "POLICY_REVIEW_REQUIRED", "status": "REVIEW"},
    {"code": "QUOTA_AVAILABLE", "status": "PASS"}
  ],
  "nextAction": "CREATE_PULL_REQUEST"
}
~~~

**Note:** timestamps, prices, IDs, statuses, and risk strings are purely illustrative. In a real product, responses must be generated from live policy/pricing/state systems and filtered by permissions. The `estimateType` field must indicate whether data is illustrative or a production estimate.

### Essential Contract Fields

| Group | Minimum Required |
| --- | --- |
| **Identity & target** | Permitted actor/effective role, service ID, environment, action |
| **Plan version** | `planId`, payload hash or source revision, generated timestamp, expiration |
| **Permissions** | Allowed/denied/may-request/needs-review and disclosable reasons |
| **Costs** | Currency, billing period, baseline, estimate, delta, breakdown, assumptions, freshness |
| **Impacts** | Change types, viewable resource IDs, dependencies, risks, unknowns |
| **Policies** | Pass/block/warn/review rules and remediation |
| **Next action** | Create PR, submit request, apply, request access, or revise |
| **Traceability** | Correlation/request ID and link to subsequent operation |

The API should not return only a pre-rendered text blob. Separating structured data from display prose allows CLI, portal, and PR checks to present consistent information.

## 12. Presenting Previews by Channel

Same information contract, tailored to each channel's context.

| Channel | Preferred Presentation | Confirmation Mechanism |
| --- | --- | --- |
| **Portal** | Summary, permission badge, cost delta, impact highlights, expandable diff | Button matching exact action (create PR, submit request, apply) |
| **CLI** | Concise text, clear exit codes, JSON mode, versioned plan file | `--plan-id` or explicit confirmation flags |
| **API** | Structured JSON, error codes, decisions, cost/impact metadata | Request bound to plan/version and idempotency key |
| **Git/PR** | Diff, plan summary, required checks, per-file comments/annotations | Review/approval and merge; reconciler revalidates |

### 12.1. Portal: Quick Summary First, Details on Demand

A preview page should use **progressive disclosure**:

- Top row: action + target + environment + permission/approval result.
- Highlight box: any `DELETE`, `REPLACE`, IAM expansion, downtime, or production data impact.
- Cost: period delta, baseline, range/unknowns, and assumptions.
- Expandable section: plan details, diff, policy codes, resource dependencies, and audit.
- Bottom: accurately labeled action button, alongside links to edit form or view policies.

Do not flood the screen with 100 lines of Terraform plan while a destructive replacement hides on line 76.

### 12.2. CLI: Scriptable Summary

~~~bash
# Hypothetical commands, not an actual CLI
idp deploy plan --service orders-api --environment production --replicas 3
idp deploy plan --service orders-api --environment production --replicas 3 --output json
idp deploy request --plan-id plan-4301
~~~

Terminal output example:

~~~text
Plan: plan-4301
Service: team-commerce/orders-api
Environment: production
Change: replicas 2 -> 3

Permission: MAY_REQUEST (production review required)
Estimated compute delta: +36.50 USD/month (example pricing)
Impact: Deployment/orders-api UPDATE_IN_PLACE
Risk: rolling update; external dependencies not fully mapped

Next: create a pull request for review
~~~

The CLI must separate read-only `plan` from state-changing `request`; in CI, use `--output json` and exit/decision codes instead of parsing localized text. Never print tokens, secrets, or sensitive IAM details.

### 12.3. API: Stable Data for Automation

Can follow a two-step pattern:

~~~http
POST /v1/changes:plan
Authorization: Bearer <token>
Content-Type: application/json

{"serviceRef":"team-commerce/orders-api",
 "environment":"production",
 "action":"deployment.scale",
 "desired":{"replicas":3}}
~~~

Response returns `planId`, cost, impact, authorization, and policy checks. When confirmed by user/CI:

~~~http
POST /v1/change-requests
Authorization: Bearer <token>
Idempotency-Key: orders-scale-prod-4301
Content-Type: application/json

{"planId":"plan-4301","expectedVersion":"git:abc123"}
~~~

An asynchronous request can return `202 Accepted` + `operationId` or created PR info. Endpoints, methods, and fields here are **examples** to define explicitly in your live contract. If `planId` is no longer valid, return `PLAN_STALE` with guidance to regenerate the plan.

### 12.4. Git/PR: Bringing Decisions Into Review

PRs should surface:

- Summary of "what changes, where" and catalog link.
- Plan/diff: `CREATE`/`UPDATE`/`REPLACE`/`DELETE`; highlight destructive changes.
- Applicable policies and permissions; required reviewers/approvals.
- Cost estimate and assumptions where available.
- Blast radius: affected services, data, potential downtime.
- Variance against previous plan if the branch changed.
- Post-merge link to the operation and reconciliation status.

A **merged PR** does not mean the resource changed successfully. The GitOps controller must report apply/health status back where developers can observe it.

## 13. Scenario A: Creating a TTL-Bound Preview Environment

A developer needs a preview environment for `orders-api` pull request `#184` for 24 hours. Scope is smaller than production, yet still carries cost and access implications.

### Intent Input

~~~yaml
serviceRef: team-commerce/orders-api
source:
  pullRequest: 184
environmentType: preview
profile: standard
ttlHours: 24
access:
  visibility: team-only
testData: synthetic
~~~

### Preview to Display

| Dimension | Sample Information |
| --- | --- |
| Permissions | Developer is permitted to create previews for team repositories |
| Resources | Temporary namespace/workload/endpoint; optional test DB per template |
| Cost | Total estimate for 24 hours with breakdown; variable traffic noted as unestimated |
| Limits | `standard` profile and max TTL per quota |
| Data | Synthetic data; never copies production data |
| Security | Team-scoped URL, service identity, and secret reference |
| Lifecycle | Auto-reclaimed at TTL expiry; cleanup failure alerts/assigns owner |
| Risks | Consumes shared cluster quota; no production impact expected |
| Action | **Create preview environment**, receives operation ID |

**Must state explicitly:** whether TTL is enforced automatically and who owns cleanup failures. "24 hours" without reliable reclamation causes ongoing charges if developers forget the resource.

If pricing lacks network egress data, say **"compute/storage costs estimated; network unestimated."** Never display zero due to missing data.

## 14. Scenario B: Potentially Disruptive Production Change

A service uses a production database, and the developer proposes increasing storage or upgrading the database engine version.

### Items Required Before Apply

1. **Exact target:** database ID, environment, owner, consumer services.
2. **Change type:** update in place, restart, maintenance, or replacement per live plan.
3. **Data:** retention, latest backup, target RPO/RTO if verified.
4. **Availability:** expected downtime or not; if unknown, explicitly state unverified risk.
5. **Cost:** incremental storage cost, backup/snapshot/migration or temporary storage fees.
6. **Permissions and approval:** who may request, who reviews, mandatory checks.
7. **Rollback:** whether reverting config works, requires restore, or involves irreversible migration.
8. **Execution timing:** immediate, post-merge, during maintenance window, or scheduled.

### Example Impact Table

| Item | Before | Projected | Assessment |
| --- | --- | --- | --- |
| Engine major version | PostgreSQL 15 | PostgreSQL 16 | May require compatibility testing and migration |
| Storage | 100 GiB | 150 GiB | Storage cost rises per applicable unit price |
| App connections | Production | Production | May experience interruption during upgrade |
| Backup | Per current policy | Must verify restore capability beforehand | Blocked if policy requires unverified check |
| Rollback | Old version | Direct downgrade not supported by default | Requires realistic rollback/restore plan |

This is an **illustrative scenario**; do not infer specific engine upgrade/downgrade capabilities or downtime durations from this table. Real platforms must reflect published service capabilities and runbooks.

**Specifically for data:** an **I accept** button cannot substitute for backup verification or a recovery plan. If an operation is irreversible, policy may require independent review.

## 15. Scenario C: Granting Broader Access Than Intended

A user wants workload `reporting-job` to read data from object storage `sales-reports`.

The initial intent may be "allow reading reports," yet the generated policy accidentally grants `storage:*` across the entire bucket or project.

### Permission Preview Should Show

~~~text
Principal: workload/reporting-job
Target: bucket/sales-reports
Requested actions: read objects
Effective grant: read, write, delete objects   <-- EXPANDS BEYOND INTENT
Scope: entire bucket
Duration: indefinite
Policy check: LEAST_PRIVILEGE_VIOLATION
Next action: narrow grant before submitting
~~~

This model is illustrative only. When the platform detects an effective grant wider than requested, it can:

- Block and suggest a read-only golden-path role.
- Require a time-bound exception and review if justified.
- Explain **what the principal can actually do**, rather than listing only an IAM role name.
- Show who can approve and how to revoke the grant later.

An IAM policy can involve multi-layer denies/conditions. Compute **effective grants** via the policy engine or real analyzer rather than guessing from one statement; mark anything uncomputable as `UNKNOWN`/partial.

## 16. Incomplete Data and Unpredictable Impacts

This occurs regularly in platform engineering. Service catalogs may lack dependencies; cost engines may lack pricing for a managed service; usage metrics may lack sufficient history.

A trustworthy preview states limitations unambiguously.

| Missing Data | Suggested Handling |
| --- | --- |
| Resource price unavailable | Show **unable to estimate**, failure source, and next action; never display 0 |
| Traffic unknown | Show scenario-based ranges or mark unestimated portion |
| Catalog dependencies incomplete | State "analysis based on registered dependencies only"; raise review level by risk |
| Stale runtime status | Show `observedAt`, require refresh for significant changes |
| Authorization service down | Never interpret as "allowed"; block sensitive actions and notify clearly |
| Volatile quota | Note status as of plan time; revalidate before execution |
| Provider plan returns `UNKNOWN` resource | Pinpoint unpredicted items, require review or extra checks |

**Never use a blanket "safe"** when checks are partial. Say "No destructive changes detected in analyzed existing resources; external dependencies unverified" if that reflects true limits.

### Transparency on Sources and Freshness

Attach metadata such as:

~~~yaml
preview:
  generatedAt: "2026-12-01T09:00:00Z"
  planSourceRevision: "git:abc123"
  pricing:
    source: internal-cost-catalog
    updatedAt: "2026-11-30T00:00:00Z"
    confidence: scenario-estimate
  runtime:
    observedAt: "2026-12-01T08:58:00Z"
  dependencyGraph:
    source: service-catalog
    completeness: partial
~~~

This is an example structure, not a mandatory schema. Metadata helps users distinguish verified facts from projections.

## 17. Plans Go Stale: Controlling Confirmation and Execution Timing

A user may open a preview at 9:00, leave it open for 20 minutes, and click Apply after quotas, prices, or policies shifted. That is **time-of-check to time-of-use**.

### Design Principles

1. Bind plans to **request hash**, **template/profile version**, **source revision**, and critical context.
2. Include **creation and expiration timestamps** when data is volatile.
3. Editing inputs or branches/manifests must **regenerate the plan**; never apply stale outputs.
4. Prior to execution, backend **revalidates permissions, policies, quotas, and versions/preconditions**.
5. If cost/impact/risk changes meaningfully, **have the user or reviewer re-inspect** per policy.
6. For reviewed plans, changing the manifest must **invalidate prior approvals** when required by workflow.
7. Provisioning actions need **idempotency** so network retries do not create duplicates.

Helpful error response:

~~~json
{
  "code": "PLAN_STALE",
  "message": "Preview no longer matches latest state.",
  "planId": "plan-4301",
  "changedFactors": [
    "sourceRevision",
    "quota"
  ],
  "nextAction": "REGENERATE_PLAN"
}
~~~

If pricing shifts slightly without triggering re-review under policy, still record both the estimate shown at confirmation and actual post-run figures for later reconciliation.

### Separating Confirmation From Execution

- **Submit request:** system records intent, possibly awaiting review.
- **Approve:** reviewer endorses intent within inspected bounds.
- **Apply/Reconcile:** orchestrator updates infrastructure state.
- **Verify:** runtime meets readiness conditions.
- **Audit:** records what was approved, applied, and any variance.

Never claim success at the Submit step when the user expects a `READY` resource.

## 18. Preview Errors Must Also Be Actionable

Pre-execution errors should never be a bare "Failed to calculate plan."

| Example Error Code | Meaning | Suggested Action |
| --- | --- | --- |
| `PERMISSION_DENIED` | Actor unauthorized on target | Pick permitted target or request access |
| `APPROVAL_REQUIRED` | Can submit request, cannot apply directly | Open PR/review per policy |
| `QUOTA_EXCEEDED` | Resource exceeds limits | Reduce size, TTL, or request quota |
| `BUDGET_THRESHOLD_EXCEEDED` | Forecast exceeds budget threshold | Adjust config or request approval |
| `IMPACT_UNKNOWN` | Insufficient data for impact analysis | Supply dependencies / perform review |
| `DESTRUCTIVE_CHANGE` | Plan includes `DELETE`/`REPLACE` | Check backups, impact, and confirm per policy |
| `PLAN_STALE` | Inputs, source, or conditions changed | Generate a new plan |
| `PRICING_UNAVAILABLE` | No reliable pricing source | State estimate limits, follow next step |
| `PROVIDER_UNAVAILABLE` | Cannot compute part of plan due to dependency outage | Controlled retry or wait for recovery |

Every error should include **code, target/field/step, message, severity, retryability, requestId, and remediation** when available. Some codes are **warnings** if policy allows proceeding; blocking behavior is dictated by policy, not error code name alone.

### Good Message Example

> **Cannot apply immediately:** Production preview includes replacing the existing database. Replacement can cause data loss without a migration or restore path. Review the migration plan, backups, and request approval before continuing. Plan ID: `plan-4301`.

Messages must not promise "will lose data" if uncertain, nor conceal risk merely because an IaC tool outputs `replace`.

## 19. Protecting the Experience: From Information to Intentional Action

Buttons, status labels, and confirmation dialogs are safety design components.

### Name Actions After Their Immediate Result

| Actual Action | Recommended Label | Misleading Label |
| --- | --- | --- |
| Generate forecast | **Preview plan** | **Deploy** |
| Submit request for review | **Submit for approval** | **Complete** |
| Generate PR | **Create pull request** | **Apply now** |
| Start provisioning | **Start provisioning** | **Created successfully** |
| Request resource deletion | **Request decommission** | **Delete now** when approval remains |
| Direct apply (authorized) | **Apply changes** | **Preview** |

### Post-Confirmation Experience

Even with a complete preview, applying remains an asynchronous workflow. After submit, the status page should display:

- Operation/request ID, actor, and creation time.
- Status (`RECEIVED`, `WAITING_APPROVAL`, `RUNNING`, `READY`, `FAILED`, etc.) per contract.
- Links to PR, resource, dashboard, and runbook.
- Actually created/updated parts and differences from the plan if any.
- Actual cost or usage estimates after runtime observation if tracked.
- Valid rollback/retry/cleanup paths.

**Previews must be persisted for comparison** with actuals: investigating "the system promised zero downtime before I clicked" is impossible if the plan's promises and data were never stored.

## 20. Accessibility and Feedback Language

A thorough preview that is hard to read or keyboard-inaccessible still leads to bad decisions.

- Provide **text summaries** for critical warnings; never rely solely on red/green colors.
- Place destructive/permission-expansion alerts in logical reading order for assistive tech.
- Use clear labels for all buttons and checkboxes; never rely on icons alone.
- Include **units, periods, and time zones** on monetary amounts, durations, and timestamps.
- Distinguish `0 USD` from `unavailable` and `estimated range`.
- For long resource diff tables, include a summary and links to highest-risk items.
- Use consistent vocabulary: **May request**, **Approval required**, **Denied**, **Executing**, **Ready**.
- When the browser refreshes cost/authorization asynchronously, announce that data updated and prompt re-review of affected sections.
- Avoid forcing users to scroll down a long page just to discover why the confirm button is disabled.

In the CLI, support a no-color mode and structured output; in PRs, use check annotations and summaries; in APIs, maintain stable machine-readable status codes and fields.

## 21. Measuring Preview Effectiveness in the IDP Product

A clean-looking preview does not automatically lead to better developer decisions. Measure **from need to outcome** and avoided mistakes.

| Metric | Suggested Measurement | Issues Revealed |
| --- | --- | --- |
| **Plan completion rate** | Ratio of eligible requests generating previews successfully | Are plan API, cost engine, and policies stable? |
| **Time to informed decision** | From plan ready to meaningful decision | Is content confusing or overly long? |
| **Plan revision rate** | Ratio of users editing inputs after seeing cost/impact | Does preview catch issues early? |
| **Blocked change recovery** | Ratio of blocked changes resolved properly via edit/approval | Do messages provide next steps? |
| **Unexpected cost complaints** | Incidents/complaints where actual cost diverged sharply from forecast | Are assumptions, sources, and limits clear? |
| **Destructive change near misses** | Plans with `REPLACE`/`DELETE` caught before apply | Are guardrails and impact analysis working? |
| **Approval wait time** | Review duration by risk level | Where are process bottlenecks? |
| **Time to usable resource** | From start to resource `READY` | Does preview aid outcomes without excessive delay? |
| **Plan vs. actual variance** | Forecast vs. observed gap per resource/window | Do cost models and impact estimators need tuning? |
| **Developer confidence** | Short survey after risky operations | Do users understand permissions, cost, and impact? |

Segment metrics by capability, environment, team, action type, and channel. "Users still applied after seeing a warning" **does not prove the warning worked**; users may be ignoring it out of habit. Combine telemetry with interviews and incident reviews.

### Illustrative Event Model

~~~json
{
  "event": "platform.change.preview.confirmed",
  "planId": "plan-4301",
  "serviceId": "team-commerce/orders-api",
  "environment": "production",
  "channel": "portal",
  "decision": "CREATE_PR",
  "costEstimateType": "SCENARIO",
  "riskLevel": "HIGH",
  "hasUnknownImpact": true,
  "requiredApproval": true
}
~~~

Avoid logging sensitive data like secrets, tokens, full personal policies, or unnecessary details. When events fire repeatedly, use consistent IDs to deduplicate and link to subsequent operations.

## 22. Scenario-Based Testing and Acceptance

Some bugs are hard to spot from UI specs alone. Verify **preview, backend decision, and actual outcome** together for each scenario.

| Scenario | Pre-Confirmation Expectation |
| --- | --- |
| User authorized to create dev DB within quota | Shows `ALLOWED`, profile, cost estimate, access rights, and outputs |
| User may propose but not self-apply production | Shows `MAY_REQUEST`/approval, Create PR button, not "deploy now" |
| Actor lacks permission on another service | Backend denies; UI leaks no unauthorized metadata |
| Change expands IAM from read to write | Displays before/after effective permissions, risks, and review |
| Change involves resource `REPLACE`/`DELETE` | Prominent warning, dependencies/data/backup, and guardrails |
| Cost unknown due to missing rates | Never shows 0; shows `UNKNOWN` and policy-defined handling |
| Quota suffices at plan yet exhausts at apply | Revalidates and returns `QUOTA_EXCEEDED`, blocks unauthorized provisioning |
| Payload/PR changes after reviewer approval | Approval/plan rechecked per policy |
| Incomplete catalog dependencies | States analyzed scope and unknowns, avoids zero-impact claims |
| TTL-bound preview environment | Displays expiration timestamp, total estimated cost, and cleanup mechanism |
| Submit hits network timeout | Idempotent, operation queryable, no duplicates |
| PR merged while rollout not ready | Status separates reviewed/applied/healthy |
| Same request across portal, CLI, API, Git | Consistent authorization, cost assumptions, and impact codes |
| Source data stale or policy engine failing | Reflects freshness and unverified status; guardrails never bypassed |

### Given–When–Then Criteria

**Given** a user may propose but not self-deploy to production, **when** viewing a plan, **then** the portal shows "Review required" with reviewer policy and a "Create PR" button—offering no direct apply bypass.

**Given** a plan triggers a `REPLACE` on a production database, **when** previewing, **then** the page highlights data risk, dependencies, backup/migration requirements, and review prior to proceeding.

**Given** the system lacks egress pricing, **when** generating a cost estimate, **then** the preview notes egress is unestimated and makes no guaranteed total claim.

**Given** the user alters replica count or commit after viewing a plan, **when** submitting, **then** the stale plan is flagged mismatched and regenerated/revalidated.

**Given** an operation is accepted while provisioning continues, **when** returning to portal/CLI, **then** the user sees the operation ID and non-`READY` status rather than a "usable resource" notice.

**Given** cost estimates in portal and CLI are generated at the same time from the same plan, **when** both channels display cost, **then** currency, period, assumptions, and included items match.

## 23. Practical Exercise: Designing a Preview for Opening a Public Endpoint

A developer wants to enable public Internet access for an API currently accessible only internally. Available context:

- Service: `team-commerce/orders-api` in **production**.
- Current: private-only endpoint.
- New intent: enable public ingress with HTTPS.
- Capability: platform can provision a public gateway, WAF policy, rate limits, and certificate.
- Permissions: developer can propose; security review is mandatory.
- Cost: gateway carries base fee plus traffic-dependent request/egress charges.
- Dependencies: internal database/queue; existing consumers are mostly internal.

### Proposed Preview Design

| Dimension | What to Display |
| --- | --- |
| **Action** | Private → Public endpoint for `orders-api` production |
| **Actor/permissions** | `MAY_REQUEST`, requires security approval |
| **Network scope** | Internal-only → Internet; access exposure widens |
| **Default protections** | HTTPS, auth, WAF, rate limiting, and logging per policy |
| **Created/modified resources** | Public gateway, certificate, ingress, policy rules |
| **Blast radius** | API can receive external traffic; backend dependencies may see higher load |
| **Cost** | Fixed gateway fee + uncertain request/egress; traffic scenarios |
| **Risks** | Internet attacks, traffic spikes, auth misconfiguration, traffic bills |
| **Rollback** | Disable public route per procedure; assess impact on dependent clients |
| **Next step** | Create PR/change request, await review and post-apply verification |

### Self-Assessment Questions

1. How does permission to "create PR" differ from permission to "enable public ingress"?
2. Which costs can be shown as relatively fixed vs. placed in scenario ranges?
3. How can blast radius extend beyond the resources listed in the manifest?
4. Why does "Enable HTTPS" alone not ensure endpoint security?
5. If external consumers are unknown, how should the uncertainty statement be worded?
6. If the reviewer modifies the WAF policy after the user saw the plan, what needs revalidating?
7. After PR merge while the certificate is not ready yet, which milestone should the status page show?

A strong design helps reviewers evaluate all three axes: **effective permissions**, **assumption-based cost**, and **blast radius plus unknowns**.

## 24. Pre-Release Checklist for Self-Service Operations

- [ ] Preview accurately describes action, target, service owner, and environment.
- [ ] Actor identity and **effective** permissions by action/target/context are verified on the backend.
- [ ] Distinguishes `ALLOWED`, `DENIED`, `MAY_REQUEST`, `REQUIRES_APPROVAL`, and `UNKNOWN` per contract.
- [ ] For IAM/network grants, displays **before/after permission changes** and principal/resource scope.
- [ ] Cost estimates include currency, period, baseline, delta, assumptions, freshness, and exclusions.
- [ ] Unestimated costs are never presented as 0.
- [ ] Quotas, budget warnings, hard guardrails, and approvals are clearly separated.
- [ ] Impact analysis distinguishes `CREATE`/`UPDATE`/`REPLACE`/`DELETE`; destructive risks take priority.
- [ ] Surfaces production, data, dependency, downtime, rollback, and unknowns where relevant.
- [ ] Freshness and limits of impact/cost/policy sources are disclosed when they affect decisions.
- [ ] Previews are genuinely read-only as promised, or explicitly disclose reservation side effects.
- [ ] Plans bind to input/source revisions, policy context, and handle staleness.
- [ ] Reviews/approvals bind to exact inspected changes; post-review edits trigger rechecks.
- [ ] Backend revalidates permissions, policies, and quotas appropriately before execution.
- [ ] Portal, CLI, API, and Git share domain contracts, error codes, cost assumptions, and impact semantics.
- [ ] Confirmation buttons state the immediate action; followed by operation ID and progress tracking.
- [ ] Never leaks credentials or unauthorized metadata in plans/diffs/logs.
- [ ] Tests cover impact, cost errors, permissions, race conditions, stale plans, and destructive actions.
- [ ] Telemetry, developer feedback, and processes exist to calibrate forecasts against actuals.

## 25. Conclusion

A good self-service interface must empower developers to **make informed decisions before changing systems**. A trustworthy "Preview" screen clearly answers: **what I am permitted to do, how costs may rise or fall, which resources/services/users may be affected, and how certain the forecast is**.

When the IDP standardizes this information inside the plan contract, service catalog, policy engine, cost model, and impact analysis, portal, CLI, API, and Git become tailored presentations for each journey. Users self-serve within clear guardrails, while the platform team maintains traceability, risk management, and continuous improvement of **developer experience as an internal product**.
