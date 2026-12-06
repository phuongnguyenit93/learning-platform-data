# Confirming Impact Scope Before Disruptive Operations

## Objectives and Context

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we design the **Internal Developer Platform (IDP)** as an **internal product**: developers self-create services, provision resources, deploy via golden paths, manage a service catalog, and use templates, self-service APIs, and policy guardrails throughout the operational lifecycle. Once a service has live users, data, and dependent systems, a small portal action can trigger consequences far larger than the button label suggests.

The topic **“Confirming Impact Scope Before Disruptive Operations”** belongs to the **Self-Service Operations** chapter. Users need to **know whom and what they are about to affect, where, for how long, and with what certainty** before confirming; the platform must reject or scale down impact exceeding safe thresholds.

A *disruptive operation* is any action that can reduce availability, reroute traffic, add latency, interrupt processing, lose or mutate data, alter permissions, affect dependencies, change costs, or impair recoverability. It does not have to be destructive: restarting a replica, scaling down, changing configuration, or shifting traffic can all cause disruption if a workload has only one healthy instance left or is executing critical work.

After this lesson, you will be able to:

1. Build an **impact model** representing services, environments, resources, dependencies, users, data, and time.
2. Use the service catalog, runtime inventory, dependency graph, and telemetry to produce **evidence-backed impact previews**.
3. Distinguish **confirmed facts, estimates, and unknowns** without fabricating blast-radius or downtime precision.
4. Design **preflights, policy gates, risk-based approvals, contextual confirmations, and limits**.
5. Prevent **time-of-check/time-of-use (TOCTOU)** issues when owners, resource revisions, replica counts, or dependencies change.
6. Organize **progressive execution, concurrency control, pause/abort, verification, and recovery**.
7. Test unauthorized access, stale previews, missing telemetry, and partial failures, and measure effectiveness by outcomes.

**Running scenario:** The **team-inventory** team owns production **inventory-api**, backed by a managed database and several upstream consumers. An on-call responder wants a rolling restart after a release; on another occasion, the team wants to scale **notification-worker** down to save cost. The IDP must show whether the operation affects a single instance, the entire production service, checkout paths, queues, or shared resources. When critical evidence is missing, the platform must never promise “no impact.”

Numbers, endpoints, action IDs, thresholds, and policies in this lesson are **hypothetical for design learning**, not live configuration. Replace them with verified organizational sources, rules, and figures.

## 1. An “Are You Sure?” Dialog Is Not Enough

### 1.1. Intent, Operation, Consequence, and Evidence Are Distinct Concepts

| Component | `inventory-api` Example | Question to Answer |
|---|---|---|
| **Intent** | Refresh processes to clear a pool issue | What problem is the user trying to solve? |
| **Operation** | Rolling restart of production Deployment | Which instances will the controller change? |
| **Consequence** | Instances cycle sequentially; requests/DB reconnects may rise | Who sees disruption or latency? |
| **Evidence** | Replica readiness, rollout strategy, capacity, and traces | What is known for certain vs. estimated? |
| **Verification** | Runtime convergence, healthy capacity, observed SLIs | How do we verify post-action state? |

A popup asking “Restart `inventory-api`? [Cancel] [Yes]” reduces accidental misclicks, yet fails to convey **impact scope**. Instead, a preview can explain:

~~~text
Target: inventory-api / production
Action: rolling restart of one managed deployment
Observed now: 3/3 ready instances
Declared rollout strategy: at most 1 unavailable instance
Direct impact: replacement of application instances
Potential indirect impact: increased latency/retry to upstream callers
Data impact: no planned direct mutation; in-flight operations may be affected
Verification: rollout, readiness, error rate, dependency health
Important unknown: external clients outside service catalog
Evidence captured at: 09:50 UTC
Decision: revalidate before execution; no guarantee of zero downtime
~~~

Numbers are illustrative. Resource names and readiness must come from verified runtime state, never hardcoded or trusted from client inputs. **A `maxUnavailable` limit is a rollout setting, not an absolute guarantee of real-world downtime.**

### 1.2. Categories of Potentially Disruptive Operations

| Category | Examples | Impact Mechanism |
|---|---|---|
| **Availability** | Restart, rollout, scale down, traffic switch | Instances unavailable, in-flight requests interrupted |
| **Capacity/performance** | Lower CPU/memory, worker concurrency | Latency, queue backlog, throttling/OOM |
| **Routing/network** | Edit ingress, network policy, rotate certificate | Lost connectivity, TLS/auth errors |
| **State/data** | Restore DB, purge queue, delete volume | Data loss/mutation, consistency, ordering |
| **Identity/security** | Revoke grant/secret, rotate trust root | Unmigrated consumers get rejected |
| **Scheduling** | Node drain, zone/cluster migration | Workloads relocate, capacity shifts |
| **Lifecycle** | Disable/decommission service | Consumers lose dependency, retention effects |

The same name “restart” affects a stateless HTTP API differently than a queue consumer holding message leases, a long batch job, or a stateful stream processor. **Evaluate the exact workload type and environment**, not just the action name.

### 1.3. Blast Radius Is a Bounded Forecast

*Blast radius* spans directly and indirectly affected components. Dependency graphs may miss uncatalogued consumers, traffic sampling is incomplete, and shared databases may serve undeclared batch jobs.

Distinguish:

- **Confirmed:** the resource the adapter plans to change, current state, verified actor/owner, and revision.
- **Evidence-backed inferred:** upstream/downstream links from catalog and telemetry, with timestamps.
- **Estimated:** traffic share, downtime, duration, cost, or SLO impact.
- **Unknown:** undiscovered consumers, missing metrics, data state, or unmapped network paths.

**Unknown does not equal zero impact.** When observability has gaps, the UI must display missing evidence and policies must decide when to block, require review, or narrow the scope.

## 2. Multi-Dimensional Impact Scope Model

### 2.1. Six Impact Dimensions

1. **Resource scope:** resource ID, deployment, cluster, namespace, environment, region, and exact mutated objects.
2. **Service/dependency scope:** upstream callers, downstream capabilities, shared resources, and owners.
3. **User/traffic scope:** tenants, user cohorts, API routes, business journeys, traffic splits, failure zones.
4. **Data/state scope:** transactions, data writes, backups, in-flight messages, state checkpoints, and consistency.
5. **Time/reliability scope:** maintenance windows, duration, active incidents, SLO/error budgets, and load timing.
6. **Security/cost/operations scope:** IAM/network/data policies, quotas/budgets, on-call coverage, recoverability, and auditing.

Risk scores can help prioritize, but never hide all dimensions behind an opaque “Low/Medium/High” label. **Hard constraints and unknowns must be surfaced explicitly.**

### 2.2. Direct vs. Indirect Scope

~~~mermaid
flowchart LR
    Web["Web checkout"] --> Gateway["API gateway"]
    Mobile["Mobile client"] --> Gateway
    Gateway --> Inventory["inventory-api production"]
    Inventory --> DB["Managed inventory database"]
    Inventory --> Pricing["pricing-api"]
    Inventory --> Queue["stock-events queue"]
    Worker["notification-worker"] --> Queue
    Reports["reporting batch job"] --> DB
~~~

Rolling-restarting `inventory-api` directly replaces its runtime instances; Web/Mobile may experience **indirect** impact. The action does not directly edit `pricing-api`/DB/queue, yet can alter load, retries, and connections. Conversely, restoring the DB can impact both the reporting job and `inventory-api` due to a **shared dependency**.

Scaling down queue consumers can grow backlogs and surface as stale data minutes later. **Delayed temporal impacts do not always show up immediately in HTTP error rates.**

### 2.3. Sample Impact Snapshot

~~~yaml
# Illustrative IDP-defined model, not a standard runtime manifest.
impactAssessment:
  actionId: service.restart.rolling
  target:
    serviceId: inventory-api
    environment: production
    deploymentId: dep-502
    resourceUid: deployment-uid-example
  directChanges:
    - rolling-replace-pods
  possiblyAffected:
    upstream:
      - web-checkout
      - mobile-client
    downstream:
      - managed-db/inventory-prod
      - pricing-api
  dataState:
    plannedDirectMutation: false
    inFlightRequests: potential-interruption
  time:
    plannedWindow: "2027-02-01T01:00:00Z/2027-02-01T01:30:00Z"
  evidence:
    runtimeRevision: rv-502
    dependencyGraphAsOf: "2027-02-01T00:55:00Z"
    metricsWindow: 15m
  uncertainty:
    - external-consumers-not-fully-discovered
  status: PREVIEW_ONLY
~~~

**`plannedDirectMutation: false`** only describes the plan; it does not guarantee zero side effects. In a real product, `possiblyAffected` must be populated from provenance-backed sources rather than guessed. Reverting desired state also **does not undo** failed requests, committed writes, or incurred costs.

### 2.4. Scope Tiers

| Direct Target | Containment Mechanism | What Must Be Proven Next |
|---|---|---|
| Single instance | Exact UID, max disruptions, cooldown | Remaining healthy capacity |
| Single Deployment | Rolling/canary strategy and readiness | Capacity, traffic drain, SLIs |
| Single environment | Environment binding and network scope | Shared dependencies do not cross environments |
| Multiple services | Graph and orchestration ordering | Failure propagation, recovery ordering |
| Production database | Isolated restore, backup, PITR, cutover | Data consistency, RPO/RTO, overwrite risk |
| Tenant/region traffic | Routing split, canary groups | Propagation, sticky sessions, fallbacks |
| Shared platform resource | Ownership and capacity reservation | Potential multi-tenant blast radius |
| Identity/network policy | Principal and rule scoping | Consumers still using old credentials/paths |

Never collapse impact into “one environment” if resources span environments or one database serves multiple consumers.

## 3. Gathering Evidence from Catalog, Inventory, and Telemetry

### 3.1. Different Questions Require Different Sources of Truth

| Question | Appropriate Source | Limitations |
|---|---|---|
| Who is the service/owner? | Service catalog/ownership registry | Metadata can be stale |
| What is the live resource? | Cloud/runtime inventory | UID/revision can change |
| Who manages desired state? | GitOps/config/reconciliation system | May not yet be reconciled |
| How healthy is runtime and capacity? | Controller/readiness/metrics | Point-in-time snapshot and lag |
| Where does traffic come from and go? | Gateway/mesh/tracing | Sampling, missing instrumentation |
| Are there shared dependencies? | Declared graph + traces + inventory | Uncatalogued consumers |
| Does the queue have in-flight jobs? | Broker/consumer lease/offset metrics | Changes rapidly |
| Are backups/recovery ready? | Backup service + restore test evidence | Having a snapshot does not prove restore |
| What are current SLOs/incidents? | Observability/incident systems | Missing/stale metrics |
| Is the action permitted? | Policy engine + owner + approval | Policy versions can update |

No single backend is the source of truth across every dimension. The impact assessor must display **source, timestamp, and confidence**, never inferring runtime health from catalog graphs alone.

### 3.2. Resolve the Exact Resource Before Forecasting

~~~mermaid
flowchart TD
    User["Developer selects service and action"] --> Catalog["Catalog service/owner/env"]
    Catalog --> Resolver["Resource resolver: UID/revision/cluster"]
    Resolver --> Graph["Dependency and traffic graph"]
    Resolver --> Runtime["Runtime health/capacity snapshot"]
    Graph --> Impact["Impact assessor"]
    Runtime --> Impact
    Impact --> Policy["Policy, SLO, quota, data controls"]
    Policy --> Preview["Preview facts, estimates, unknowns"]
    Preview --> Decision{"Guardrails pass?"}
    Decision -- "No" --> Block["Block or remediation"]
    Decision -- "Yes" --> Confirm["Confirm and approve by risk"]
    Confirm --> Recheck["Revalidate right before execution"]
~~~

The backend must verify **service ID + environment + resource identity + owner + action permission**. If a resource is recreated, never match by old name or label to authorize acting on a new UID. Workload-self-reported resource labels can be spoofed; check authoritative sources.

### 3.3. Dependency Graphs Need Semantics and Confidence

An edge “A calls B” should additionally record, where observable:

- Direction, owner, and data classification on each side.
- Synchronous HTTP, async queue, shared DB read/write, batch/stream.
- Mandatory vs. optional dependency or fallback; has the fallback been tested?
- Traffic share, tenant, route, region, business journey.
- Timeouts, retries, circuit breakers, and backpressure.
- Whether declared in metadata or observed in traces (and any sampling rate).
- Timestamp, support owner, confidence level, and unknown gaps.

A graph listing only service names cannot forecast **traffic amplification**: if an upstream API retries aggressively, losing a single instance can amplify load onto dependencies even during a well-behaved rolling restart.

## 4. Impact Preview: Clearly Stating What Is Known and Unknown

### 4.1. Anatomy of a Preview

A useful preview for the operator includes:

1. **Intent and target:** action ID/version, purpose, service/env, owner, resource UID, and revision.
2. **Current state:** desired/effective config, health, instance count, release, and resource conditions.
3. **Proposed change:** typed diff, directly mutated resources, execution method.
4. **Likely impact:** upstream users, downstream dependencies, traffic cohorts, data/state, security, and grounded cost notes.
5. **Guardrails:** policy/permissions, quota, maintenance window, SLO/error budget, healthy capacity, workload-specific checks.
6. **Confidence and missing evidence:** data sources/ages, estimates, unverified consumers.
7. **Execution plan:** ordering, batch size, pause/abort, timeouts, monitoring, and accountable owner.
8. **Recovery:** reversible steps, point of no return, and rollback limitations.
9. **Confirmation:** risk tier, confirmer identity, approvals, TTL, re-preview triggers.

Previews must be **concise enough to read**, with expandable layers. In production, never bury a dangerous dependency behind “+5 more” below several screens of scrolling.

### 4.2. Sample Portal Confirmation Content

~~~text
ACTION IMPACT REVIEW
Service: inventory-api                Environment: PRODUCTION
Owner: team-inventory                  Runtime: HTTP API
Action: Rolling restart               Reason: investigate connection pool
Target: Deployment dep-502             Revision: rv-502
Preflight snapshot: 2027-02-01 00:55:12 UTC

DIRECT CHANGE
  Replace application instances in a controlled rollout.
  Planned concurrency: at most 1 unavailable instance.
  Current ready instances: 3 / desired 3.

POSSIBLE INDIRECT EFFECTS
  Upstream: web-checkout, mobile-client (catalog + traffic evidence)
  Downstream: inventory-db and pricing-api may see reconnect/retries
  Data: no planned data mutation; in-flight requests may fail or retry

RISK AND VERIFICATION
  Authorization: PASS
  Runtime healthy capacity: PASS (time-bound snapshot)
  Error budget check: PASS according to configured policy
  Deployment conflict: NONE at snapshot time
  Unknown: callers outside captured dependency graph
  Zero downtime: NOT GUARANTEED

RECOVERY
  Can pause future rollout batches if controller supports it.
  Cannot undo request failures already experienced.
  Escalation: inventory on-call + platform runtime owner

CONFIRMATION
  Revalidate all hard checks immediately before execution.
  A new preview is required if target revision or scope changes.
~~~

This is illustrative. In reality, a rolling restart might not support pausing batches if the controller lacks that capability; the system **must never render a non-functional Abort button** just because UX prefers having one.

### 4.3. Previews Must Separate Evidence from Forecasts

| Topic | Poor Phrasing | Appropriate Phrasing |
|---|---|---|
| Availability | “Zero downtime” | “Planned max 1 instance unavailable per step; no guarantee against dropped requests” |
| Affected services | “No downstream impact” | “No direct downstream edits; may increase retries/connection churn” |
| Traffic | “Only 5% of users affected” (without data) | “Canary targets 5% of traffic; actual exposure is measured and may vary” |
| Data | “Completely safe” | “No planned writes; state/in-flight effects still require verification” |
| Cost | “+12% cost” (single-assumption guess) | “Estimated from pricing/profile; excludes load swings and autoscaling” |
| Recovery | “Everything can be rolled back” | “Reverts desired config only; side effects do not auto-reverse” |
| Dependency map | “All callers detected” | “Graph shows 4 confirmed callers; uncaptured telemetry sources remain unverified” |

**Surfacing uncertainty is a hallmark of a safe tool, not unprofessionalism.** If a high-risk decision hinges on missing data, block or escalate review rather than hiding the unknown so the user can proceed.

### 4.4. Time-Limited Evidence

An impact preview is a point-in-time snapshot. Moments later, a deployment might roll, an autoscaler may scale replicas, an incident may open, a database may fail over, or a policy may change. Every preview needs:

- **previewId** and expiration TTL.
- **Request fingerprint** binding actor, action version, normalized parameters, and target.
- **Resource revision / ETag** from an authoritative source.
- **Dependency graph version/asOf** and telemetry time window.
- **Policy decision/version**, approval requirements, and conditions.
- **Warnings/unknowns** and traceable evidence sources.
- **Invalidation rules:** changes to target, risk class, owner, action/input, or preconditions invalidate the preview.

TTL only **bounds preview lifetime**, without guaranteeing state stayed frozen during the TTL. Apply must still **revalidate**; version checks and policy evaluation at execution time are essential.

## 5. Controlling Disruption by Risk Layer

### 5.1. Hard Stops, Conditional Gates, and Warnings

**Hard stop:** cannot proceed due to policy violation or unenforceable mandatory boundaries—e.g., wrong permissions, unowned service, production database lacking an approved restore plan, retention conflict, or below minimum healthy capacity.

**Conditional gate:** may proceed once conditions are satisfied, such as approval, maintenance window, canary first, incident context, or backup preparation.

**Warning:** advisory information without masquerading as a hard policy—e.g., potential latency increase while all hard checks pass.

~~~yaml
# Illustrative IDP risk policy, not a Kubernetes standard.
rules:
  - id: deny-out-of-scope
    when:
      ownerAuthorization: false
    decision: DENY
  - id: protect-minimum-availability
    when:
      healthyCapacityBelowThreshold: true
    decision: DENY
  - id: stateful-restore-prod
    when:
      actionCategory: data-restore
      environment: production
    decision: REQUIRE_DATA_OWNER_APPROVAL
    additionalChecks: [recovery-plan, backup-evidence, write-quiescence]
  - id: large-rollout-prod
    when:
      actionCategory: deployment
      environment: production
      targetTrafficPercentageAbove: 20
    decision: REQUIRE_STAGED_ROLLOUT
  - id: missing-critical-metrics
    when:
      verificationSignalsAvailable: false
    decision: BLOCK_OR_EXPLICIT_EMERGENCY_PROCEDURE
~~~

These rules are illustrative; production engines need protection against spoofed inputs and deterministic policy conflict resolution. **The 20% threshold is hypothetical**, not a universal canary percentage.

### 5.2. Impact Classification by Workload and Environment

| Scenario | Typically Lower Risk | Requires Strong Review |
|---|---|---|
| Non-sensitive dev config | Valid schema, isolated, reversible | Key affecting security or shared data |
| Restart stateless service | Multiple healthy replicas, graceful drain | Production singleton, zero spare capacity |
| Scale down worker | Zero queue lag, tested handlers | In-flight messages, partition rebalance, high backlog |
| Binary rollback | Old artifact valid, schema compatible | Incompatible migration with mutated data |
| Rotate credential | Dual-credential overlap, verified consumers | Single-credential provider, unmigrated clients |
| Restore database | Isolated copy, test restore | Overwriting production, RPO/RTO, data owner |
| Decommission env | No active consumers, retention met | Shared resources, legal hold, unknown owner |

The same action may require different approvals across dev, staging, and production. **Do not make the `production` label the sole variable**: criticality, user count, data classification, concurrent changes, and recoverability all matter.

### 5.3. Reliability Constraints and Error Budgets

An action can be technically valid yet **ill-timed**:

- SLOs are actively degrading or an incident is open.
- Error budget is low per policy or metric sources are unreliable.
- Fewer healthy instances exist than expected.
- An availability zone lost capacity.
- The database is mid-failover, backup/restore, or migration.
- A conflicting rollout or config change is in flight.
- Unscheduled peak traffic is occurring.
- On-call/support owners are unavailable to intervene.

Avoid a blanket rule like “error budget below X bans all changes.” A **controlled recovery action** during an incident may be urgent, unlike a non-urgent cost optimization. Policies must weigh **change intent, incident severity, scope, and evidence**.

### 5.4. Availability Math and Forecasting Limits

For rollouts, check:

- Current ready instances and minimum required capacity.
- `maxUnavailable`/`maxSurge` or equivalent controls.
- Quota/capacity for replacement instances.
- Per-instance load when capacity dips.
- Probes/readiness/graceful termination and traffic drain time.
- HPA/autoscaler ownership and current state.

For example, **4 replicas** with **`maxUnavailable=1`** plans for at most one replica unavailable due to rollout at a time; yet if another replica crashes unexpectedly, available capacity drops further. **Never treat “4 minus 1 = 3 always healthy” as an operational guarantee.**

In Kubernetes, **PodDisruptionBudget** primarily governs voluntary disruptions via the Eviction API and cannot by itself guarantee that a Deployment rolling update preserves expected availability. Check **rollout strategy and live runtime signals**; PDBs are only a supplementary control in applicable scenarios.

### 5.5. Quota, Cost, and Dependency Saturation

Scaling up may fit within quota yet lack node capacity; scaling down saves money yet grows queue lag; adding API replicas can exhaust database connection limits.

Previews should surface **capacity headroom, downstream constraints, resource profiles, and cost estimates** when backed by reliable sources. Without trustworthy cost models, label estimates explicitly as **assumption-based**. Never turn a cost preview into a budget guarantee.

## 6. Risk-Based Confirmation: Clarity Without Bureaucracy

### 6.1. Confirmation and Approval Are Different Mechanisms

**Confirmation:** the requester inspects the impact scope and confirms their intent before the action starts.

**Approval:** an independent authorized person or system approves the action per policy. The requester may **lack authority to self-approve**, even after entering service name and justification.

**Authorization:** ensures the user is allowed to request/apply an action on the target. Viewing a catalog page **never implies** permission to execute actions.

**Preflight:** checks technical/system conditions. Approval does not replace having healthy runtime capacity; conversely, passing preflight does not replace approval.

### 6.2. Appropriate Confirmation Levels

| Impact Level | Suitable UI Mechanism | What Backend Must Still Do |
|---|---|---|
| Low, easily reversible in dev | Diff view and standard confirm button | Authz, validation, audit |
| Medium in staging | Impact summary, warnings, rollback options | Revision check, quota, conflict detection |
| Potentially disruptive in production | Review service/env, scope, timing, owner, recovery | Risk policy, change window, revalidation |
| Production with many dependent consumers | Impact map, top affected callers, risk approval | Evaluate graph evidence, owners, dependencies |
| Data-destructive | Confirm exact resource and overwritten/lost data, risk approval | Backup/retention/hold checks, separation of duties |
| Incident emergency | Incident ID, audited fast-lane policy | Scoped on-call authz and post-use review |

There is no need to make users type the full resource name for tiny changes. For deleting a production database, **confirming the exact target and data loss** beats a generic Yes/No dialog—yet typing a name only reduces misclicks and **never replaces backend scope enforcement**.

### 6.3. Designing Confirmations to Prevent Environment Confusion

Every production screen should prominently display:

- **Environment and region/tenant** inside the confirmation dialog itself, not just in breadcrumbs.
- **Resource identity** and real owner; distinguish display names from UIDs.
- **Operation semantics:** rolling restart vs. full stop, exact scale-down target.
- **Impact magnitude:** instances, service consumers, queue partitions, data scope.
- **Current vs. planned state** and snapshot timestamp.
- **Consequences:** potential effects, irreversible aspects, unknowns.
- **Monitoring/rollback/escalation** and on-call requirements.
- **Approval and schedule:** satisfied vs. pending gates.

If a user switches an environment selector from dev to production, **any prior preview/confirmation must be invalidated**, never leaving the Apply button active.

### 6.4. Illustrative Confirmation Example

~~~text
CONFIRM A HIGH-IMPACT OPERATION

Action: Scale down notification-worker production
From: 8 active consumers
To: 2 active consumers
Queue lag observed: 14,000 messages (snapshot)
Unacked/in-flight work: Present
Shared downstream: notifications-provider
Potential effect: backlog growth, delayed notifications
Unknown: processing time distribution for current in-flight jobs

Result: BLOCKED BY POLICY
Reason: current queue lag and in-flight work exceed safe-downscale gates

Suggested next steps:
  - Inspect consumer health and queue lag trend
  - Use graceful drain policy and choose a smaller staged reduction
  - Retry preview after required conditions are met
  - Request on-call review only through approved exception workflow
~~~

A good confirmation screen can conclude **you may not proceed**. Making users acknowledge impact only to click “Force” past policy creates an illusion of control.

### 6.5. Separating Hard Policies from UX Explanations

Platform teams can streamline UI copy, yet **must never allow bypassing hard constraints via API or CLI**. Preflights must run backend-side close to execution. Previews must be versioned so portal, CLI, and automation share identical semantics.

## 7. Authorization, Approvals, and Separation of Duties

### 7.1. Policies Must Evaluate Full Context

~~~text
decision = evaluate(
  verified_actor_identity,
  verified_service_owner,
  requested_action_and_version,
  resolved_resource_uid_and_environment,
  desired_change_and_effective_diff,
  data_classification_and_service_criticality,
  dependency_and_traffic_exposure,
  change_or_incident_context,
  maintenance_and_reliability_conditions,
  approval_status_and_policy_version
)
~~~

This is **illustrative pseudocode**. Permissions must rely on identity/ownership/resources from authoritative sources—never client-submitted `teamName` or `riskLevel`.

### 7.2. Scope-Bound Approvals, Not Blank Checks

An approval record should bind:

- Actor/requester, role, and approval authority.
- Service/environment/target UID/revision.
- Action ID/version and normalized parameters.
- Impact preview ID/hash, risk assessment, and acknowledged warnings.
- Change window, incident ID, expiry/TTL, and support contact.
- Required approvers and separation of duties when policy dictates.
- Conditions that invalidate the approval.

If an action changes from **scale 8→6** to **scale 8→1**, the old approval cannot be reused. If the target changes owner or environment, re-evaluate.

### 7.3. Emergency Operations and Break-Glass

During incidents, standard approval queues may be too slow, yet dropping all policies risks a second outage. A pre-designed emergency lane can:

- Restrict eligibility to authorized on-call/incident responders.
- Require incident ID, reason, narrow resource/action scope, and TTL.
- Issue appropriate JIT access with full auditing.
- Use staged execution and recovery plans wherever feasible.
- Notify accountable owners and enforce post-use review.
- Refuse bypassing mandatory legal/data boundaries unless policy grants an explicit exception.

**Break-glass is not an “ignore all checks” button.** It is a **policy-governed path** with explicit risk rules and evidence.

### 7.4. Approvals Can Become Invalid When Live State Shifts

Suppose an owner approves a rollback when 5 replicas are healthy; 10 minutes later only 2/5 remain healthy. At start, the platform must **revalidate**. Approval may still be valid from an authority standpoint, yet execution must block or adapt technically if health/capacity gates fail.

In other words, approval authorizes **intent within scope**, not blind execution after physical preconditions change.

## 8. Impact Preview Architecture and Safe Workflows

### 8.1. Responsible Components

~~~mermaid
flowchart TD
    UI["Developer portal / CLI"] --> API["Operations API"]
    API --> Catalog["Catalog + ownership"]
    API --> Resolver["Runtime resource resolver"]
    Resolver --> Graph["Dependency and traffic graph"]
    Resolver --> Signal["Health / capacity / SLO / data evidence"]
    Graph --> Impact["Impact assessor"]
    Signal --> Impact
    Impact --> Policy["Policy + approval engine"]
    Policy --> Preview["Bound preview ID + revision + TTL"]
    Preview --> Workflow["Durable operation workflow"]
    Workflow --> Recheck["Fresh policy / resource preflight"]
    Recheck --> Adapter["Typed action adapter"]
    Adapter --> Verify["Observed outcomes / health gates"]
    Verify --> Audit["Impact history and audit"]
    Audit --> API
~~~

The Operations API normalizes actions and inputs; the resource resolver pins the true target; the impact assessor compiles facts/estimates/unknowns with sources; policy evaluates permissions/risk; the orchestrator enforces ordering and recovery; adapters mutate the runtime; verification checks real systems. These blocks may live in one application, yet **responsibility boundaries must stay clear**.

### 8.2. Support Only Actions with Schema and Impact Contracts

| Action | Key Parameters | Knowable Impact |
|---|---|---|
| `service.restart.rolling` | Service/env, rollout profile | Instance replacement, readiness, upstream traffic |
| `service.capacity.scale-down` | Target, capacity, drain policy | Replicas/concurrency and potential backlog growth |
| `deployment.rollback` | Artifact/config revision | Version delta and data compatibility |
| `traffic.shift` | Route, cohort, traffic %, rollout steps | Consumer exposure and health gates |
| `database.restore-isolated` | Backup/PITR and isolated target | Newly created data scope, permissions, and cost |
| `database.restore-in-place` | Managed DB + restore point | Overwritten data and potential downtime |
| `environment.decommission` | Environment/resource inventory | Dependencies, retention, and irreversible deletion |
| `identity.credential.rotate` | Credential ref + cutover strategy | Consumers still on old version |

An endpoint taking arbitrary shell commands or SQL and emitting a generic risk score **cannot offer a credible blast-radius contract**. Unverified actions should remain Unsupported/Preview rather than promoted for production self-service.

### 8.3. Pre-Execution Revalidation Sequence

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant A as Operations API
    participant I as Impact and policy
    participant W as Workflow
    participant R as Runtime
    U->>A: Preview action,target,parameters
    A->>I: Resolve target and evaluate evidence
    I-->>A: Impact, warnings, unknowns, revision, TTL
    A-->>U: Preview and required gates
    U->>A: Confirm preview + request fingerprint
    A->>W: Accept bounded operation
    W->>I: Revalidate scope, ownership, health, policy
    alt State changed or gate failed
        I-->>W: STALE_PREVIEW or DENIED
        W-->>U: New preview / remediation
    else Eligible
        W->>R: Apply one bounded step
        R-->>W: Observed state
        W->>I: Verify health / data / impact
        W-->>U: Verified outcome or remediation
    end
~~~

The core issue is **TOCTOU**: a review valid at 09:00 does not prove the resource, owner, data, or error budget stayed identical at 09:12. Version/ETag checks and fresh preflights must run right before execution, requiring a new review whenever scope shifts materially.

### 8.4. Durable Operation States and Avoiding Premature Success

A sound state model:

- **ACCEPTED:** request persisted, not yet running.
- **AWAITING_APPROVAL:** waiting for approval within scope/TTL.
- **PREPARING:** revalidation, locking, quota/capacity checks, execution plan.
- **RUNNING:** adapter executing step by step.
- **OBSERVING:** runtime and SLI/data metrics monitored.
- **SUCCEEDED:** action contract DoD achieved.
- **PAUSED/REMEDIATION_REQUIRED:** hard gate failed or partial apply.
- **ROLLED_BACK/MANUAL_INTERVENTION:** verified recovery or escalated to an owner.

An HTTP 202, a controller HTTP 200, or a merged config PR **does not prove** the outcome succeeded. The workflow must record actual state evidence alongside remaining unknowns.

### 8.5. Idempotency, Concurrency, and Compatibility

**Idempotency** prevents network-loss client retries from triggering multiple restarts or restores. Keys must bind actor, target, action/version, and normalized payload within contract scope; reusing a key with a different payload must return a conflict.

**Optimistic concurrency** detects newer resource revisions so stale previews never overwrite newer state.

**Locks/leases** per resource/service/env block conflicting operations; leases need crash-recovery mechanisms. For instance, restarting during a release rollback must be serialized or rejected, whereas two read-only metric queries can run concurrently.

**Action compatibility matrices** must check shared desired-state fields, shared dependencies, and data state—never assuming two differently named actions are independent.

## 9. Illustrative APIs: Preview, Confirmation, and Operation Status

### 9.1. Preview Request

~~~http
POST /platform/v1/services/inventory-api/impact-previews
Content-Type: application/json

{
  "actionId": "service.restart.rolling",
  "actionVersion": "1.0",
  "environment": "production",
  "parameters": {
    "targetScope": "deployment",
    "rolloutProfile": "controlled",
    "maxConcurrentDisruptions": 1
  },
  "reason": "INC-321: investigate recurrent connection-pool failures"
}
~~~

This is a **hypothetical IDP API**, not a standard Kubernetes or Backstage API. Inputs must be validated, targets/owners/roles resolved from trusted sources, and effective bounds enforced by the backend.

### 9.2. Preview Response Expressing Confidence

~~~json
{
  "previewId": "impact-prev-580",
  "status": "ELIGIBLE_WITH_WARNINGS",
  "expiresAt": "2027-02-01T01:05:00Z",
  "actionId": "service.restart.rolling",
  "target": {
    "serviceId": "inventory-api",
    "environment": "production",
    "resourceUid": "deployment-uid-example",
    "revision": "rv-502"
  },
  "impact": {
    "direct": [{"id": "dep-502", "change": "rolling-restart"}],
    "possiblyAffected": [
      {"serviceId": "web-checkout", "relation": "upstream", "evidence": "observed"},
      {"serviceId": "mobile-client", "relation": "upstream", "evidence": "declared"}
    ],
    "dataState": {"plannedDirectWrite": false, "inFlightRequestsAtRisk": true},
    "downtimeEstimate": {
      "value": null,
      "reason": "insufficient-reliable-traffic-model"
    },
    "unknowns": ["unregistered-external-callers"]
  },
  "checks": [
    {"id": "authorization", "status": "PASS"},
    {"id": "runtime-ready", "status": "PASS", "observed": "3/3"},
    {"id": "operation-conflict", "status": "PASS"},
    {"id": "dependency-coverage", "status": "WARN"}
  ],
  "evidence": {
    "resourceRevision": "rv-502",
    "graphAsOf": "2027-02-01T00:55:00Z",
    "healthAsOf": "2027-02-01T00:56:00Z"
  },
  "approval": {"required": true, "policy": "production-risk-review"}
}
~~~

**When downtime lacks evidence, return unknown/`null`, never `0`.** Distinguish runtime-observed facts from declared relationships. The backend should sign/bind the preview record to actor, target, parameters, policy, TTL, and revision so it cannot be replayed on another request.

### 9.3. Submitting with Idempotency and Expected Revision

~~~http
POST /platform/v1/services/inventory-api/operations
Idempotency-Key: inventory-prod-restart-req-580
If-Match: "rv-502"
Content-Type: application/json

{
  "previewId": "impact-prev-580",
  "actionId": "service.restart.rolling",
  "actionVersion": "1.0",
  "environment": "production",
  "parameters": {
    "targetScope": "deployment",
    "rolloutProfile": "controlled",
    "maxConcurrentDisruptions": 1
  },
  "acknowledgedImpact": true,
  "reason": "INC-321: controlled restart after diagnostics"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-580
Content-Type: application/json

{
  "operationId": "op-580",
  "state": "AWAITING_APPROVAL",
  "statusUrl": "/platform/v1/operations/op-580"
}
~~~

**`acknowledgedImpact: true` only records UX intent**; it never replaces authorization, approval, health gates, or execution permissions. The backend must verify the request fingerprint, valid preview, hard checks, and execution permissions.

### 9.4. Transparent Operation Result

~~~json
{
  "operationId": "op-580",
  "state": "VERIFYING",
  "target": "inventory-api/production",
  "steps": [
    {"name": "revalidate", "state": "SUCCEEDED"},
    {"name": "rolling-replace", "state": "SUCCEEDED"},
    {"name": "runtime-health", "state": "RUNNING"},
    {"name": "sli-observation", "state": "PENDING"}
  ],
  "observedImpact": {
    "maxUnavailableInstances": 1,
    "requestErrorsAttributableToChange": "UNKNOWN"
  },
  "evidenceRefs": ["deployment/dep-503", "metrics/window-580"],
  "recoveryRef": "/docs/day2/restart-recovery"
}
~~~

**`VERIFYING` must never be rendered as `SUCCEEDED`.** An overall 5xx increase is not necessarily caused solely by the operation; use proper causal/evidence attribution. Some business effects take longer than the rollout window to surface.

### 9.5. Actionable Error Taxonomy

| Error | Meaning | Next Step |
|---|---|---|
| `TARGET_CHANGED` | UID/revision changed | Re-preview on new target |
| `PREVIEW_EXPIRED` | Snapshot exceeded TTL | Generate new preview |
| `POLICY_DENIED` | Blocked by permissions/risk | Choose valid action or request approval |
| `DEPENDENCY_GRAPH_INCOMPLETE` | Critical evidence missing | Gather evidence, manual review |
| `HEALTH_GATE_FAILED` | Too little healthy capacity | Restore health first |
| `CONFLICTING_OPERATION` | Another rollout/restore active | Wait or coordinate with owner |
| `QUOTA_OR_CAPACITY_INSUFFICIENT` | Not enough resources safely available | Adjust profile/window |
| `APPROVAL_EXPIRED` | Approval lapsed | Request re-review |
| `IMPACT_VERIFICATION_UNAVAILABLE` | Required signals unmeasurable | Pause/escalate; never fake PASS |
| `RECOVERY_REQUIRED` | Unresolved partial apply | Runbook, support owner, and incident |

Never let error responses leak resource names, customers, or sensitive internal policies of other teams to unauthorized actors.

## 10. Progressive Execution Contains Real Blast Radius

### 10.1. Accurate Previews Are Not Enough Without Bounded Executors

Include:

- **Canary/limited batches:** change instances or traffic in small increments.
- **Concurrency ceiling:** maximum targets disrupted simultaneously.
- **Readiness/SLI gates:** expand scope only after verification passes.
- **Graceful drain:** complete/drain in-flight requests/messages per workload semantics.
- **Timeout/retry budgets:** prevent hung workflows or retry storms.
- **Pause/abort where runtime supports it:** halt future steps without pretending to undo applied ones.
- **Conditional rollback/compensation:** restore desired state and verify runtime and business outcomes.
- **Owner/on-call escalation:** when partial failures cannot self-heal.

~~~mermaid
flowchart TD
    A["Fresh preflight / policy"] --> B{"Canary eligible?"}
    B -- "No" --> X["Block or approved alternative"]
    B -- "Yes" --> C["Apply small bounded step"]
    C --> D["Observe readiness, SLI, dependencies"]
    D --> E{"All critical gates pass?"}
    E -- "Yes" --> F{"More steps?"}
    F -- "Yes" --> G["Next bounded batch"]
    G --> D
    F -- "No" --> H["Final verification and audit"]
    E -- "No / Unknown" --> I["Pause future steps"]
    I --> J["Recovery / compensation if safe"]
    J --> K["Escalation, residual impact report"]
~~~

Never promise that a 5% canary hits exactly 5% of end users when traffic skew, sticky sessions, or routing propagation alter actual exposure. Gates need reasonable observation windows and reliable telemetry checks.

### 10.2. Observe Business Signals Too

Depending on workload, monitor:

- Availability, error rate, p95/p99 latency, and saturation.
- Business transaction success, conversions, payments, or data freshness.
- Queue backlog/lag, retries, DLQ, and in-flight work.
- Database connections, locks, replication lag, storage/capacity.
- Container readiness, OOM/restart loops, scheduling.
- Data reconciliation/checksums for stateful actions.
- Metrics freshness/sampling/coverage to gauge evidence completeness.

**Missing telemetry is not `PASS`.** Under very low traffic, measurements may lack statistical confidence; risk policies decide whether to `PAUSE`, extend observation, or require human review.

### 10.3. Do Not Run Conflicting Actions in Parallel

Example matrix:

| Active Action | Incoming Action | Decision |
|---|---|---|
| Rolling restart | Release rollback on same Deployment | Serialize/reject; prioritize incident per policy |
| Worker scale-down | Queue repartitioning | Block if state/assignments can interact |
| Database restore | Application writes/cutover | Coordinated workflow, never independent |
| Credential rotation | Network rule change on same identity | Review ordering and compatibility |
| Traffic canary | Emergency abort | Single orchestrator coordinates and audits |
| Read-only log query | Read-only metric query | Usually safe concurrently within quota |

Locks require leases and failure recovery so a workflow worker crash never leaves a deployment permanently locked.

## 11. Recovery and Points of No Return

### 11.1. Three Recovery Layers

1. **Desired state rollback:** revert manifest/config/release to prior version.
2. **Runtime recovery:** controllers/processes return to genuine health.
3. **Business/data recovery:** data, request, and message outcomes verified.

An image rollback may succeed at layer 1 without reverting a database schema; reversing a scale-down does not erase the queue lag spike that accumulated. Previews must state **which layers are supported and what evidence is missing**.

### 11.2. Point of No Return

Steps such as overwriting a database, purging a queue, deleting a volume past its retention grace period, revoking an old credential, applying a backward-incompatible migration, or cutting traffic over to a new schema may **not be easily reversible**. Require confirmation/approval right at the **irreversible boundary**, not only at the start of a long workflow.

A recovery plan should detail triggers, scope, approver/owner, action window, artifact/backup availability, steps, verification, residual impacts, communication, and auditing. Saying “if it fails, roll back” is worthless if backups cannot restore or old artifacts are incompatible.

### 11.3. When Rollback Cannot Be Verified

If the controller reports revert succeeded yet application errors remain elevated or data is inconsistent, the operation must never be marked **ROLLED_BACK_VERIFIED**. Transition to **REMEDIATION_REQUIRED** naming the accountable responder and runbook. Similarly, a timeout does not prove rollback failed completely; the workflow must reconcile live state before retrying.

## 12. State, Data, and Delayed Impacts Over Time

### 12.1. Scaling Down a Queue Worker

Reducing consumers from 8 to 2 can grow backlog and alter message leases/retries. Before confirmation:

- Inspect arrival/processing rates, queue lag trend, and in-flight tasks.
- Check partition assignments, ack/commit behavior, graceful drain, and idempotency.
- Check retries/DLQ, priority tasks, and message freshness SLOs.
- Model catch-up feasibility from evidence, noting assumptions and limits.
- Plan staged reductions, stop thresholds, and capacity rollback.
- Check shared queue consumers and downstream owners.

Without verified in-flight work and state semantics, **never offer production scale-down as a default low-risk button**.

### 12.2. Database Restore: Isolated Copy vs. Overwrite

Restoring into an **isolated recovery environment** has a completely different blast radius than overwriting production in place. Previews require:

- Database ID, owner, classification, region, and consumer graph.
- Backup/PITR timestamp, integrity evidence, encryption, and retention.
- **RPO:** data written after the restore point may be absent in the restored copy.
- **RTO:** estimated time including verification; never guaranteed if untested.
- In-flight writes, quiesce/cutover steps, and replication dependencies.
- Exactly which data is overwritten, plus data owner approval.
- Plan for consistency checks, query/transaction tests, and pre-operation backup.
- Cleanup policy for the temporary recovery environment.

“A snapshot exists” does not prove safe recovery. For production overwrites, never use a generic checkbox like a staging restart.

### 12.3. Decommissioning a Service or Environment

An environment thought “unused” may still host nightly batch jobs, webhooks, data retention/legal holds, shared buckets, backups, or uncatalogued consumers. Impact analysis needs resource inventory, usage evidence, dependency/ownership reviews, retention checks, soft-delete/grace periods where supported, and explicit irreversible cleanup steps. You can stage **disable → observe → delete** to minimize unknown impact rather than hard-deleting when policy/consumer coverage is incomplete.

### 12.4. Credential and Network Changes

Rotating secrets, trust roots, certificates, or network policies affects consumers **asynchronously**. Previews must identify who uses old versions, transition state, dual-credential overlap availability, TLS/auth verification sources, and cutover/revocation timing. If a provider supports only one active credential, prepare a maintenance/recovery plan. When emergency revocation is mandatory due to a leak, explicitly record the security-vs.-availability trade-off under incident rules rather than claiming no impact.

## 13. Case Study A — Rolling Restart of Production `inventory-api`

### 13.1. Context

**inventory-api** (`team-inventory`) runs a production HTTP API across three ready instances, using a managed database and serving web checkout clients. After a release, the team notices periodic connection pool degradation. On-call wants a rolling restart.

Before enabling the action, the system needs:

- Service owner, incident/change reference, and on-call permissions.
- Deployment ID, revision, artifact digest, and runtime UID.
- Rolling strategy, `maxUnavailable`/`maxSurge`, probes, and graceful drain support.
- CPU/memory/quota headroom and replacement scheduling capacity.
- Error/latency/availability metrics, error budget, and incident state.
- Upstream traffic, database connections, retry policies, and shared dependencies.
- Restart support contract, recovery path, and accountable owner.

A golden path with good defaults **does not replace live runtime verification at preview time**.

### 13.2. Direct and Indirect Effects Matrix

| Subject | Effect | Evidence | Uncertainty |
|---|---|---|---|
| Deployment `inventory-api` | Replaces instances via rollout | Runtime UID, replicas/strategy | New instances might fail readiness |
| Web checkout | Some requests may retry/error | Gateway/tracing | Attribution of every error uncertain |
| Database | Reconnects and connection pool churn | Connection metrics | Could approach connection limits |
| Pricing API | Outbound traffic pattern may shift | Dependency graph | Traces are sampled |
| Business data | No planned overwrite | Application contract | In-flight transactions may commit before timeout |
| On-call/owner | Monitors and recovers if failed | Runbook/incident | Telemetry may drop |

Never write “Database unaffected” merely because the operation doesn't call a DB admin API. Cycling client runtimes alters connection patterns and downstream load.

### 13.3. Sample Preview and Decision

~~~text
Target: inventory-api / PRODUCTION
Action: service.restart.rolling
Revision: rv-502
Current healthy instances: 3 of 3
Proposed batch: at most 1 disruption per step

PASS: actor/owner permission
PASS: resource revision and rollout capability
PASS: sufficient runtime capacity at snapshot time
PASS: no conflicting deployment
WARN: database connection headroom near threshold
WARN: unknown external consumers outside observed graph
REQUIRES: on-call approval + staged monitoring
NO CLAIM: zero downtime or no in-flight request failures

Decision: REVIEW_REQUIRED
Revalidate health, permissions and resource state at apply.
~~~

This scenario is hypothetical. If healthy instances drop while awaiting approval, the executor must reject or require a re-preview rather than running the stale plan.

### 13.4. Controlled Execution

1. Save preview, evidence, and approval bound to the request fingerprint.
2. Revalidate target/resource UID, policy, health, and quota/capacity.
3. Apply one restart step using the supported strategy.
4. Observe readiness, error rate, and database connection saturation.
5. If gates pass, proceed to remaining instances.
6. If `FAIL`/`UNKNOWN` exceeds policy, **halt further replacements**, update state, and notify owner.
7. Run recovery when feasible; verify actual state rather than just calling a rollback command.
8. Save impact history: predicted vs. observed, incident link, residual risks.

**Halting future steps does not undo already-failed requests.** Action DoD may cover rollout/reconciliation and an SLI window; declaring the incident “recovered” is a separate business conclusion.

## 14. Case Study B — Reducing Consumer Capacity and Delayed Effects

### 14.1. Situation

The notifications team wants to cut **notification-worker** from 8 to 2 consumers to save resources. The queue has a large backlog, active message leases, and a rate-limited downstream provider. A “Replicas=2” button checking only schema/quota drastically misjudges the risk.

### 14.2. Minimum Evidence

| Question | Evidence Source | If Missing |
|---|---|---|
| Backlog and trend? | Broker queue depth/lag | Cannot forecast delay |
| Incoming rate? | Producer/broker metrics | Unknown whether backlog will grow or shrink |
| Processing rate per consumer? | Worker runtime metrics | Cannot estimate post-scale capacity |
| In-flight/leased messages? | Broker/consumer metadata | Unknown safe drain |
| Handler idempotency? | Golden path/workload contract | Risk of duplicate processing |
| Partition assignment? | Consumer group state | Rebalance/singleton effects |
| DLQ/retries? | Broker metrics | Could hide poison messages |
| Message freshness SLO? | Service/business contract | Unclear acceptable delay |
| Shared queue consumers? | Dependency ownership graph | Could impact multiple teams |
| Recovery? | Profile/adapter/runbook | Unsure if capacity can scale back up fast enough |

### 14.3. Bounded Simple Estimate

Suppose queue arrivals average **160 messages/minute**, each consumer averages **40 messages/minute**, and throughput scales linearly (a strong assumption). With 8 consumers, nominal capacity is 320 messages/minute; with 2 consumers, only 80 messages/minute. At constant arrival rates, backlog **could grow by roughly 80 messages/minute** after scaling down, before factoring in retries or skew.

**This is not a verified production forecast.** Throughput can be constrained by partitions, I/O, downstreams, uneven processing durations, and retries. The platform must state assumptions, observation windows, and confidence levels.

~~~text
Action: scale-down notification-worker / production
Current consumers: 8
Requested consumers: 2
Observed backlog: 14,000 messages
Incoming rate: 160 msg/min over 15 minutes
Estimated new processing rate: 80 msg/min (assumption)
In-flight messages: present
Message freshness SLO: at risk
Graceful drain contract: not verified

Decision: BLOCKED_BY_POLICY
Reason: backlog and in-flight constraints fail safety gates
Next: inspect lag, verify drain, stage smaller reduction if eligible
~~~

An acknowledgement checkbox must never turn a hard `DENY` into permission.

### 14.4. Evaluating Delayed Consequences

When cutting consumer counts, HTTP health can remain green while messages wait minutes longer to deliver. Therefore check **queue freshness, lag trends, DLQ, and processing errors** over a sufficiently long observation window—never merely confirming `replicas=2`. Measure cost savings alongside true SLO impacts.

## 15. Testing Preflights and Impact Confirmation

### 15.1. Test Matrix

| Layer | Positive Test | Negative/Failure Test |
|---|---|---|
| Schema | Valid typed action/params | Arbitrary commands, invalid profiles |
| Identity | Valid owner/action/env | Cross-team or spoofed role |
| Target resolution | Accurate UID/revision | Namespace collision, recreated resource |
| Dependency graph | Provenance-backed links | Missed shared dependency |
| Impact semantics | Direct/indirect/data scope clear | “No mutation” labeled “no impact” |
| Evidence freshness | Timestamped telemetry | Missing/stale/sampled data |
| Hard constraints | Quota, health, data policies pass | Gate fails yet Apply still succeeds |
| Preview binding | Actor/params/target match | Using preview for another action/env |
| TOCTOU | Current revision | Ownership/health/revision changed |
| Approval | Scope and approver valid | Replayed, expired, or self-approval |
| Concurrency | Independent ops allowed | Restart and rollback running concurrently |
| Progressive gate | Canary passes before expanding | Rising errors/missing metrics |
| Recovery | Safe rollback when feasible | Point of no return, partial failure |
| Audit | Full actor, scope, evidence, outcome | Missing history or leaked secrets |
| UX | Users distinguish prod vs. dev | Generic confirmation encourages misclicks |
| Aftercare | Observed impact recorded | Runtime succeeded while business still broken |

### 15.2. Priority Negative Tests

1. Actor from another team tries to mutate production `inventory-api` → **ACCESS_DENIED**, no provider calls.
2. Staging preview submitted against production → **TARGET_MISMATCH**.
3. Previewed scale-down 8→6 but submitted 8→1 → **REQUEST_FINGERPRINT_MISMATCH**.
4. Deployment UID/revision changes after preview → **STALE_PREVIEW**.
5. Preview showed 3/3 ready, apply sees 1/3 ready → health gate fails.
6. Policy version updates to forbid action → revalidation blocks.
7. Dependency graph stale or critical telemetry missing → never displays zero-impact.
8. Client retries on network loss with same key/payload → does not create two destructive actions.
9. Same idempotency key reused with different payload → conflict.
10. Active DB restore running while client requests dependent app restart → conflict policy blocks.
11. Approval granted to user A reused by user B → denied.
12. Approval/maintenance window expires before operation starts → re-evaluates.
13. Queue in-flight messages exceed limit during scale-down request → blocked.
14. In-place production DB restore without data owner and backup evidence → blocked.
15. Canary fails after first step → does not expand blast radius, reports partial outcome.
16. Old artifact incompatible with new migration → does not advertise auto-rollback.
17. Metrics source lacks canary samples → **INCONCLUSIVE**, never false `PASS`.
18. Adapter reports success while runtime fails readiness → workflow stays out of `SUCCEEDED`.
19. Mandatory audit fails → fails closed or follows separate emergency policy.
20. Unregistered consumer discovered post-action → records unexpected impact to improve the graph.

Run fault injection and destructive tests **in authorized sandboxes with synthetic data**—never break prod for demonstration.

### 15.3. Testing Architecture, Not Just API Schemas

A reference service test should include:

~~~text
1. Scaffold service with catalog owner/env/dependency/telemetry.
2. Preview a disruptive action, inspect impact sources and unknowns.
3. Mutate UID/revision and confirm old apply is rejected.
4. Send duplicate request and conflicting request with altered payload.
5. Submit valid request with bound approval.
6. Execute canary step in test runtime.
7. Inject health failure, verify halting of future steps.
8. Reconcile actual state before retrying on timeout.
9. Verify recovery and persist residual effects.
10. Compare predicted vs. actual affected resources/metrics.
11. Confirm audit contains no secrets and accurate owner.
12. Restore test environment per lifecycle contract.
~~~

A test checking only HTTP 202 and a green button proves nothing about impact control.

### 15.4. Control-Plane Fault Injection

Simulate orchestrator crashes right after provider apply, runtime timeouts where side effects already occurred, delayed approvals, resource resolvers returning stale UIDs, missing graph sources, delayed metrics pipelines, and failed compensations. Expected outcomes: **durable state, no blind side-effect retries, never marking impact verified without evidence, and clear escalation**.

## 16. Measuring Confirmation Quality by Outcomes and Real Impact

### 16.1. Counting Confirmations Is Not a Success KPI

An interface where 99% of users click Confirm may simply prove everyone ignores warnings. Conversely, policies accurately blocking unsafe operations represent positive safety outcomes. Measure **comprehension, forecast accuracy, safe completion, and unexpected harms**.

| Metric | Meaning |
|---|---|
| Preview coverage | Share of high-impact actions with valid bound previews |
| User impact comprehension | Users accurately grasp target, dependencies, data risk, and recovery in task studies |
| Re-preview rate | Requests forced to refresh due to scope/health/revision changes |
| Unexpected affected components | Consumers/resources affected outside predictions |
| Post-change SLO incidents | Incidents with evidence linked to the change |
| Progressive abort effectiveness | Halting before blast radius expands |
| Correct hard blocks | Unsafe requests stopped by policy |
| Recovery verification | Desired/runtime/data recovered per DoD |
| Time to safe outcome | From intent to verified completion, including approval wait |
| Manual intervention | Jobs requiring operators to step in |
| Data/policy incidents | Risk never traded away for speed |
| Developer confidence | Does the preview help make sound decisions? |

**Never optimize for “fewer warnings”**: hiding unknowns makes UIs look cleaner while breeding false confidence.

### 16.2. Denominators and Categorization

~~~text
preview_coverage_rate =
  eligible_high_impact_operations_with_valid_previews
  / eligible_high_impact_operations

verified_safe_completion_rate =
  eligible_operations_that_reach_outcome_without_policy_breach
  / eligible_operations_with_full_observation_window

unexpected_impact_rate =
  completed_operations_with_significant_unpredicted_impact
  / completed_operations_with_sufficient_observation

repreview_rate =
  requests_requiring_new_preview_due_to_state_or_scope_change
  / requests_submitted_with_previews
~~~

Never count multiple previews or retries as multiple user jobs. Segment by action, risk tier, workload, production/staging, incident vs. routine, and criticality. Pending cases lacking full observation windows must be tracked separately.

### 16.3. Hypothetical Scorecard Example

Out of 100 valid high-impact requests with complete observation windows:

| Outcome | Count |
|---|---:|
| Completed safely, meeting DoD | 66 |
| Rightfully blocked by policy prior to impact | 18 |
| Required re-preview/approval due to state shift, unexecuted | 8 |
| Executed, required recovery due to unmet outcome | 6 |
| Caused significant unpredicted impact | 2 |
| **Total** | **100** |

Do not call 66% the overall safety rate; the 18 valid blocks and 8 re-previews can be **successful control behaviors**. Dashboards should separate **safe completion**, **correctly blocked**, **deferred**, **partial/recovery**, and **unexpected harm**, with clear cohort definitions.

### 16.4. Checking User Comprehension

In task studies, ask developers before confirming:

- Which service, environment, and resource are affected?
- How do direct and indirect impacts differ here?
- Which dependencies or user flows could be affected?
- What is confirmed, estimated, and unknown?
- If a gate fails, where does execution halt and who handles it?
- What cannot be undone, even after rollback?
- How will you verify the outcome succeeded?

UX should prioritize **verifiable answers**, not long popups stuffed with generic warnings.

## 17. Anti-Patterns That Undermine Impact Confirmation

| Anti-Pattern | Consequence | Better Practice |
|---|---|---|
| Only showing an “Are you sure?” popup | Users don't know who/what is impacted | Impact summary with facts, scope, recovery |
| Trusting target/environment from client | Cross-team or accidental production impact | Catalog + authoritative resource resolver |
| Treating one resource as the entire scope | Misses upstreams/downstreams and shared DBs | Provenance-backed dependency graph and unknowns |
| Showing “0 users affected” when telemetry is missing | Creates false confidence | `UNKNOWN`, coverage, and source timestamps |
| Treating every action as the same risk | Too many trivial approvals or too few critical checks | Risk by action/resource/environment/data |
| Letting requesters self-approve restricted actions | Nullifies separation of duties | Role- and policy-backed authoritative approvals |
| Reusing approvals across different requests | Scope altered post-approval | Bind approval to actor, target, params, revision, TTL |
| Running previews only when opening the UI | State drifts before apply | Revalidate right before execution |
| No optimistic concurrency | Overwrites another user's changes | ETag/revision and `STALE_PREVIEW` |
| No idempotency | Retries cause repeated restarts/deletes | Scoped idempotency and payload fingerprints |
| No operation locking | Conflicting changes run concurrently | Compatibility matrix and leases/locks |
| Assuming canaries hit exact configured percentages | Traffic skew, routing/sticky session issues | Measure real exposure and disclose assumptions |
| Treating `maxUnavailable` as zero-downtime guarantee | Other instances fail, capacity lacks | Check availability, rollout strategy, health |
| Treating PDB as controlling all rollouts | Inaccurate across disruption types | Apply controls by runtime and disruption type |
| Auto-retrying every failure | Can duplicate side effects | Reconcile actual state before retrying |
| Ignoring downstream signals | Local rollout green while DB overloads | Dependency SLI/lag/connection gates |
| Counting missing telemetry as `PASS` | Expands blast radius blindly | `INCONCLUSIVE`/`PAUSE` and review |
| Advertising rollback as undoing everything | Data/message/request side effects linger | Separate desired/runtime/business recovery |
| Failing to mark points of no return | Irreversible data deletion/overwrite | Explicit irreversible-step review |
| Blocking all changes during incidents | Unreasonably delays recovery actions | Audited incident-specific risk policies |
| Break-glass acting as “ignore all checks” | Disables security/data controls | Scoped emergency policy + TTL + post-use review |
| Measuring only confirmed-action counts | Proves nothing about impact understanding | Usability studies + observed impact metrics |
| Never comparing expected vs. actual impact | Forecast accuracy never improves | Audit evidence + post-operation reviews |
| No owner on partial failure | Users stranded mid-workflow | Clear escalation and support boundaries |
| Arbitrary admin command instead of typed actions | Unpredictable limits and side effects | Typed adapters and support matrix |

### 17.1. Guardrails Are Not Absolute Guarantees

Three common misconceptions:

- **“We have backups”** does not guarantee restoring to the right point in time with full consistency.
- **“We have autoscaling”** does not guarantee capacity headroom or downstream protection.
- **“We have rollback”** does not guarantee prior request or data side effects are undone.

Previews must clearly state **what is verified, what is estimated, and what falls outside guarantees**. A confident wrong promise is far riskier than a clearly explained unknown.

### 17.2. User Confirmation Does Not Shift Platform Accountability

Users can acknowledge transparently presented risks, yet the platform **remains accountable for designing and enforcing policies/guardrails** within its published scope. Never use an “I accept all responsibility” checkbox to permit unauthorized actions, bypass data retention, or skip hard safety constraints.

## 18. Roadmap for Implementing Impact Confirmation in an IDP

### Phase 1 — Identify High-Blast-Radius Operations

1. Analyze incidents/postmortems, support tickets, and high-frequency day-2 operations.
2. List actions causing availability, capacity, routing, data, security, or lifecycle impacts.
3. Classify by golden path/runtime, environment, criticality, data sensitivity, and consumer count.
4. Pick one clear-scope action, e.g., rolling restart of staging HTTP APIs.
5. Define **Definition of Done** for both impact preview and execution outcome.
6. Document non-goals: e.g., in-place restores or destructive queue actions remain unsupported until controlled.

**Output:** disruptive-action backlog, risk taxonomy, support scope, and owner.

### Phase 2 — Standardize Data and Contracts

1. Audit the service catalog: owners, environments, resource references, data classifications.
2. Connect runtime/cloud inventories with UIDs/revisions and live states.
3. Standardize the dependency graph with provenance, timestamps, confidence, and shared resources.
4. Connect telemetry for health, SLOs, queue lag, database connections, and capacity.
5. Design the impact schema: facts/estimates/unknowns, `evidenceRefs`, rollback limitations.
6. Define action IDs/versions and a workload support matrix.
7. Define error taxonomy, TTLs, preview binding, idempotency, and ETag/revisions.

**Output:** an impact preview generated from verifiable data sources.

### Phase 3 — Policy and Confirmation UX

1. Enforce authorization on resolved targets using authoritative roles/teams.
2. Separate hard `DENY`, conditional gates, approvals, and warnings.
3. Design confirmations displaying target/env/resource alongside direct/indirect effects.
4. Surface sources, freshness, assumptions, and missing evidence.
5. Enforce approvals bound to scope, actor, risk, parameters, TTL, and separation of duties.
6. Test dev→production switches and parameter edits post-preview.
7. Run usability tests: can users accurately explain the risks?

**Output:** preview/confirmation for one action backed by both UX and backend enforcement.

### Phase 4 — Durable Workflows and Execution Guardrails

1. Use an orchestrator persisting state, idempotency, and operation locks.
2. Revalidate UID/revision/health/policy immediately before apply.
3. Connect typed runtime adapters, staged rollouts, and capability-appropriate graceful drain.
4. Build per-step SLI/data/dependency gates.
5. Test pause/abort/rollback semantics without promising full undo.
6. Persist actual impact, verify outcomes, and escalate partial failures.
7. Test crashes/timeouts, stale previews, missing telemetry, and overlapping operations.

**Output:** an end-to-end controlled action in a test environment.

### Phase 5 — Production Pilot and Iteration

1. Roll out to a small cohort with service owners/on-call having runbooks and recovery paths.
2. Track preview completeness, re-previews, denials, impact incidents, and outcomes.
3. Compare expected vs. actual affected components/metrics; refine graphs or models.
4. Onboard further actions by risk tier, from restarts/config to routing/stateful operations.
5. Maintain versioned APIs, support windows, and changelogs for the impact engine itself.
6. Assign owners for dependency graph maintenance, telemetry gaps, and policy updates.
7. Periodically review overrides/break-glass uses and residual risks.

**Output:** impact confirmation becomes a **core platform capability**, not a dialog bolted onto commands.

### 18.1. Responsibility RACI

| Role | Primary Responsibility |
|---|---|
| Platform product owner | User journeys, transparency standards, action prioritization |
| Platform runtime team | Resolver, typed adapters, execution/rollback, control plane |
| Service owner | App semantics, SLOs, in-flight work, health verification |
| Dependency/capability owner | Shared DB/queue/network impacts and support |
| Security/IAM owner | Authz, policies, approvals, data classification |
| SRE/on-call | Incident context, reliability gates, escalation, runbooks |
| Data owner | Restores/deletions/retention, data impact, consistency |
| Developer/actor | Purpose, target, confirming presented impact, post-action checks |

One person may hold multiple roles, yet **authority and accountability** must stay clear—especially who approves irreversible steps and who responds to unpredicted impact.

## 19. Pre-Support Readiness Checklist for an Action

### 19.1. User Goal and Target

- [ ] Action has ID/version, clear intent, and typed parameters.
- [ ] Service/environment/region/tenant clearly visible in UI.
- [ ] Resource resolver verifies UID/revision/owner from authoritative sources.
- [ ] Support matrix specifies allowed workloads/runtimes/environments.
- [ ] Actions lacking reliable containment or verification are marked Unsupported.
- [ ] Developers are guided to recovery/diagnostic actions instead of arbitrary commands.

### 19.2. Impact Model and Evidence

- [ ] Lists direct targets and planned state changes.
- [ ] Dependency graph includes evidenced upstream/downstream/shared resources.
- [ ] Categorizes availability, capacity, data, traffic, security, cost, and timing effects.
- [ ] Facts/estimates/unknowns separated clearly; unknowns never replaced with 0.
- [ ] Sources, timestamps, metrics windows, and confidence recorded.
- [ ] Catalog reconciled against runtime inventory rather than trusting stale metadata.
- [ ] Warns about in-flight requests/messages and side-effect risks.
- [ ] Accounts for partially observed or unregistered consumers.
- [ ] Monitoring and recovery plans tailored to workload characteristics.

### 19.3. Safety, Policy, and UX

- [ ] Actor/owner/action/resource authorization enforced on the backend.
- [ ] Hard stops cannot be bypassed via UI, CLI, or API.
- [ ] Confirmation displays resource, env, changed values, blast radius, and recovery.
- [ ] Preview ID/TTL and request fingerprint bind actor, target, and params.
- [ ] Switching environment or params invalidates old previews/approvals.
- [ ] Optimistic concurrency and pre-execution revalidation implemented.
- [ ] Approvals bound by risk, scope, TTL, approver role, and separation of duties where required.
- [ ] Maintenance/error budget/incident conditions evaluated per policy.
- [ ] Workload-specific quota/capacity/health gates enforced.
- [ ] Never promises zero downtime or full reversibility unless guaranteed.

### 19.4. Execution, Verification, and Aftercare

- [ ] Durable operation ID, idempotency, timeouts, retries, and conflict locks implemented.
- [ ] Staged execution/canary supported where controllers allow.
- [ ] Readiness/SLI/dependency/data gates run over defined observation windows.
- [ ] Missing telemetry treated as unknown, never auto-passing.
- [ ] Pause/abort semantics behave accurately; residual effects documented.
- [ ] Points of no return have risk-appropriate approvals/confirmations.
- [ ] Recovery plans carry artifact/backup evidence and owners.
- [ ] Operations reach `SUCCEEDED` only when DoD has evidence.
- [ ] Partial failures surface explicit states, runbooks, and escalation.
- [ ] Expected vs. actual impact, incident links, and audit trails persisted.
- [ ] Negative/fault tests cover TOCTOU, graph gaps, retries, and data impact.
- [ ] KPIs track outcomes, forecast accuracy, policy conformance, and developer confidence.

## 20. Practical Exercises and Self-Check Questions

### Exercise A — Previewing a Safe Rolling Restart

Production `inventory-api` has 4 replicas: 3 are ready and 1 is crash-looping. The team wants an immediate rolling restart because logs show rising connection resets.

Do the following:

1. Write an impact model covering direct/indirect effects, upstreams, downstreams, and data state.
2. List evidence needed from runtime, catalog, and telemetry.
3. Separate confirmed facts, estimates, and unknowns.
4. Design a policy decision to allow or block when only 3/4 replicas are ready.
5. Describe a preview displaying rollout strategy, healthy capacity, and limitations.
6. Explain why `maxUnavailable` and PDBs do not guarantee zero downtime.
7. Design staged execution, health gates, and a recovery plan.
8. Write two negative tests: state changing before apply, and an unauthorized actor.

**Passing criteria:** never promise a safe restart without sufficient evidence; always revalidate at execution.

### Exercise B — Scaling Down a Worker with Backlog

`notification-worker` has 8 consumers; the queue receives an average of 160 messages/minute, each consumer processes roughly 40 messages/minute under hypothetical conditions, and the current backlog is 14,000 messages. The team wants to cut down to 2 consumers.

Do the following:

- Calculate nominal throughput before/after and backlog growth rate under linear assumptions.
- Explain why those figures are not a guaranteed production forecast.
- Propose evidence for leases, acks, idempotency, partitions, DLQs, and freshness SLOs.
- Draft a preview with a risk decision and safer alternatives.
- Specify scale steps and lag/error thresholds where the controller allows staged scaling.
- Distinguish technical replica DoD from user-facing notification freshness.
- Propose three negative tests and one fault-injection test.

*Hypothetical hint:* 8-consumer capacity could be 320 messages/minute; 2 consumers would be 80; at 160 arrivals/minute, backlog could grow ~80 messages/minute before accounting for variance and retries.

### Exercise C — Confirming a Database Restore

A managed database is shared by `inventory-api` and a nightly reporting job. An operator wants an in-place restore to the 02:00 backup; the system accepted writes between 02:00 and 02:30.

Create a plan covering:

1. Resource/owner/consumer impacts and shared dependencies.
2. RPO/RTO, backup integrity, and data consistency.
3. Recent transactions at risk of loss and write-quiescence procedures.
4. Approvals/data owner, separation of duties, and maintenance windows.
5. Why “having a snapshot” does not prove a complete recovery plan.
6. An isolated-restore-first alternative instead of overwriting in place.
7. The point of no return and its dedicated confirmation.
8. Post-restore/cutover evidence required to declare success.
9. Statuses returned if restore partially runs or verification fails.

**Passing criteria:** never use a generic checkbox to legitimize an irreversible data overwrite.

### Exercise D — Designing APIs and Preventing TOCTOU

Design a preview/submit API contract for `traffic.shift` with a target canary percentage:

- Preview ID, expiration, resource revision, and request fingerprint.
- Impact evidence by route/tenant/region and traffic confidence.
- Fields separating expected vs. unknown affected services.
- Approval scope and invalidation triggers if actor, target, or parameters change.
- Submit with idempotency key and `If-Match`/expected revision.
- Revalidation before each traffic-shift batch.
- State machine when health metrics fail or telemetry drops.
- Outputs and audits comparing observed exposure against target percentage.
- Negative tests when a preview is replayed against another service.

You may illustrate with JSON/YAML, noting that the API is an IDP design rather than a standard vendor API.

### Exercise E — Analyzing Outcomes and Valid Blocks

In one period there were 100 valid high-impact requests: 66 completed safely, 18 were rightly blocked by policy, 8 required re-preview due to state changes, 6 executed but needed recovery, and 2 caused significant unpredicted impact.

Do the following:

1. Distinguish completion, correctly blocked, deferred, recovery, and unexpected impact.
2. Calculate percentages out of 100 and explain why 66% is not the overall safety rate.
3. Identify two data sources that could improve blast-radius accuracy.
4. Choose a metric measuring “user impact comprehension” instead of counting Confirm clicks.
5. Describe how to review the 2 unpredicted-impact cases.
6. Propose one verifiable UX improvement and one verifiable execution guardrail change.

### Self-Check Questions

1. How do direct and indirect impacts differ within a blast radius?
2. What impacts can an unmodified resource still experience?
3. Why can a dependency graph be incomplete?
4. Why must confirmed facts, estimates, and unknowns be kept distinct?
5. Which sources and timestamps make a preview trustworthy?
6. Why does a preview TTL not replace revalidating right before apply?
7. How does user confirmation differ from approval and authorization?
8. When are separation of duties or data-owner approvals required?
9. Why don't staging/canary percentages guarantee exact user exposure ratios?
10. How do HPA, quotas, and headroom affect impact forecasts?
11. When should a health gate `PAUSE` instead of `PASS`?
12. How does desired-state rollback differ from data recovery?
13. What is a point of no return and why does it need a dedicated gate?
14. When scaling down a queue worker, why is HTTP health insufficient?
15. How do you prevent retries from creating duplicate destructive operations?
16. Why must a preview's resource revision bind to action parameters?
17. If service ownership changes after preview, how should the system respond?
18. Why can a policy-enforced denial be a positive outcome?
19. Which KPI helps surface unexpected affected services?
20. Why does adding more confirmation popups fail to prove a safer experience?

**Completion criteria:** answers must connect **intent → verified target → impact facts/estimates/unknowns → policy and approval → revalidation → staged execution → observed outcome → recovery and auditing**.

## Conclusion

**Confirming impact scope before disruptive operations** is far more than adding a dialog before the Apply button. It is a cross-cutting capability combining **service catalog, resource inventory, dependency graphs, telemetry, policies, self-service APIs, and orchestration** to help developers make informed decisions and protect production users.

A sound system always distinguishes directly modified resources from indirectly affected consumers, data, and business flows. It explicitly separates **facts, estimates, and unknowns**; binds previews to actor/target/revision/TTL; enforces risk-based authorization and approvals; revalidates before execution; limits blast radius progressively; and marks success only when runtime and outcome evidence confirm it. Irreversible steps must be clearly identified and gated separately.

When an IDP measures **forecast accuracy, rightfully blocked unsafe requests, unexpected incidents, time to safe outcomes, and recoverability** rather than counting confirmation clicks, the platform truly becomes an internal product enabling **self-service yet accountable operations**.
