# Providing Scoped Configuration Change, Scaling, and Restart Operations

## Lesson Objectives

In the **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** module, we design the **Internal Developer Platform (IDP)** as an **internal product**. Developers can self-create services from templates, register them in the service catalog, request resources via self-service APIs, deploy along golden paths, and operate within policy guardrails. However, services do not stop changing after their initial deployment. The very next day, users need to adjust configuration, scale capacity up or down, and occasionally restart workloads to restore operation.

These three seemingly simple tasks are frequent sources of incidents if an IDP merely exposes direct command-execution buttons:

- Misconfiguring production can cause outages or alter business behavior.
- Uncontrolled replica scaling can exceed quota, overload databases, or conflict with autoscalers.
- Simultaneous restarts can take down all healthy instances, interrupt in-flight work, or lose uncommitted state.
- Ad-hoc CLI changes can be overwritten by a GitOps controller, causing confusion about true state.
- Overly broad execution permissions can turn the portal into a bypass around environment controls.

This lesson focuses on **“Providing Scoped Configuration Change, Scaling, and Restart Operations”** in the **Self-Service Operations** chapter, rather than turning the IDP into an unrestricted infrastructure admin console.

After this lesson, you will be able to:

1. Precisely distinguish **configuration updates**, **horizontal/vertical scaling**, **autoscaling policy changes**, and **restarts** in terms of impact and verification.
2. Define **action contracts** for these three operation types with targets, parameters, supported scope, limits, permissions, preconditions, and desired outcomes.
3. Design safe **preview/dry-run, version checks, idempotency, locking, auditing, and asynchronous workflows**.
4. Identify **configuration ownership** in GitOps and keep declared state consistent with observed state.
5. Handle the specifics of stateless APIs, queue workers, batch jobs, and stateful workloads when scaling or restarting.
6. Add guardrails by environment, quota, reliability, security, cost, and operation frequency.
7. Test success, failure, and concurrent operation scenarios; measure **user outcomes** instead of button clicks.

**Running scenario:** The **inventory-api** service belongs to **team-inventory**, created from the HTTP API golden path. The team wants to adjust a processing batch size, increase replica limits before a traffic surge, and perform a controlled restart when an issue requires refreshing the runtime. Alongside it, a queue-consuming **notification-worker** illustrates why similarly named actions have different semantics than an HTTP API.

API names, configurations, and numbers in the examples are **hypothetical for design learning**. Replace them with profiles, policies, implementations, and limits verified within your organization.

## 1. From Action Buttons to User Operational Outcomes

### 1.1. Three User Jobs and Their Fundamental Differences

| What Users Say | What They Actually Want | Insufficient to Count as Success |
|---|---|---|
| “Change config” | Apply a valid value to the right service/environment, have the new behavior take effect, and retain a rollback option | The API saves the new value, but the workload still reads the old one |
| “Scale up” | Have enough capacity to handle load within quota and cost limits without destabilizing the service | Manifest shows `replicas=8` while only 3 instances are healthy |
| “Restart” | Refresh the runtime or recover from a diagnosed issue while minimizing user impact | Controller accepted the restart command, but all instances are unavailable |

**Technical operation success** and **business problem resolution** must be measured separately. Increasing replicas may be applied accurately while p95 latency stays high because the bottleneck is the database. The platform can confirm that capacity was provisioned accurately while surfacing signals showing the application has not improved so the user can continue diagnosing.

### 1.2. What Lies Outside These Three Operations

Do not implicitly turn config/scale/restart actions into backdoors for higher-risk tasks:

- **Secret rotation:** replace credentials via dedicated issuance, distribution, consumer verification, and revocation workflows.
- **Database restore:** recover data with RPO/RTO, consistency, and approvals; not equivalent to restarting a database.
- **Release rollback:** revert to an older artifact/config version while evaluating data schema compatibility.
- **Expanding IAM/network permissions:** an access-control change, not non-sensitive application configuration.
- **Upgrading runtime versions:** may require migrations and compatibility testing, not merely a restart.
- **Running arbitrary commands inside containers:** not a default self-service action.

The IDP can provide those tasks through **independent contracts** if supported, and should guide users toward the appropriate action rather than adding an uncontrolled “custom command” field.

### 1.3. Risk Classification Axes

| Dimension | Typically Lower Risk | Requires Stronger Controls |
|---|---|---|
| Environment | Isolated sandbox/dev | Production, critical systems |
| Resource type | Stateless API with multiple healthy instances | Singleton, stateful worker, database |
| Impact | Non-sensitive config flag within bounds | Network exposure, permissions, transactional behavior |
| Scope | One service/environment | Multiple services or shared dependencies |
| Reversibility | Restoring a previous config value | Operations producing side effects or data mutations |
| Signal quality | Clear health/metrics, tested rollback | Missing telemetry or unverified recovery |
| Load conditions | Spare capacity, normal traffic | Peak traffic, active incident, or near quota limit |

This classification is an **evaluation pattern**, not an automatic approval rule. Risk must be calculated from the actor, action, target, environment, live state, data, and scope of change.

## 2. Invariants Every Supported Operation Must Maintain

Even if the UI calls something a “Quick action,” the backend must uphold these baseline invariants:

1. **Right target:** target is verified via authoritative service ID, environment, and resource reference; never selected by non-unique display name.
2. **Right permissions:** requester identity, owning team, action, environment, and resource are checked; permissions are never inferred merely from catalog visibility.
3. **Right contract:** only actions, versions, and parameters within the runtime/path and environment support matrix are allowed.
4. **Right policies:** security limits, quotas, data classification, and change controls remain enforced across API and execution layers.
5. **No unintended double mutations:** requests carry idempotency keys, target revisions, and conflict handling for concurrent operations.
6. **Impact transparency:** users see before/after configuration, potential effects, and fallback paths on failure.
7. **Evidence:** actions return an operation ID and audit actor, timestamps, resolved resource, desired/effective state, and outcome.
8. **Diagnosability:** errors clearly indicate codes, blocked conditions, failed steps, and support contacts without leaking secrets.
9. **Trustworthy terminal state:** `SUCCEEDED` is recorded only when contract verification passes, not merely when a provider accepts the command.
10. **No hidden side effects:** adjusting capacity or restarting is never advertised as automatically undoing data, connection, or traffic side effects.

**Scoping an operation** is more than capping replica counts. It encompasses permissions, parameters, environments, frequency, timing, impact, execution conditions, and supportability.

## 3. Action Catalog and Self-Service Contracts for the Three Operations

### 3.1. Narrow-Semantic Actions

Actions should have distinct, explicit names:

| Illustrative Action ID | Intent | Primary Outcome |
|---|---|---|
| **app.config.update** | Change an allowed set of config keys on a defined scope | Config version/effective value matches; application loaded it |
| **app.capacity.adjust** | Change resource profile or min/max capacity within limits | Desired and actual capacity converge; health passes |
| **app.autoscaling.update** | Update autoscaling policy | Autoscaler spec is accurate; metrics are observable |
| **app.restart.rolling** | Gradually restart a supported deployment | All instances refreshed; availability meets guardrails |
| **worker.restart.graceful** | Restart consumers with drain/rebalance | No loss or duplication beyond accepted semantics |
| **job.retry-run** | Re-run a job within idempotency/data constraints | New job run completes per contract |

The final two actions highlight why **a single restart button must not be reused across all workload types**. The platform can support fewer variants if verification for some is not yet mature.

### 3.2. Minimum Action Contract

An action definition needs:

- **actionId + contractVersion**: versioned API and behavior.
- **Target kinds + path/runtime versions**: supported services/workers/managed resources, environments, and conditions.
- **Parameters**: typed schema, allowlists, bounds, cross-field constraints.
- **Eligibility & preconditions**: health/revision/quota/metrics checks, incident rules.
- **Authorization & approval**: role/owner, scoped permissions, risk-based approvals.
- **Preview**: current/effective diff, risk warnings, recovery guidance, and TTL.
- **Execution**: idempotency, consistency locks, timeout, retry, and cancellation semantics.
- **Verification**: `SUCCEEDED` criteria, observation window, error codes.
- **Recovery**: config rollback when possible, accountability on partial failure.
- **Support**: owner, runbook, tracing/auditing, and action lifecycle status.

Illustrative declaration example:

~~~yaml
apiVersion: platform.example/v1
kind: ActionDefinition
metadata:
  id: app.capacity.adjust
  version: "1.0"
spec:
  purpose: "Adjust capacity within approved limits"
  targets:
    kinds: [http-service]
    environments: [dev, staging, production]
  parameters:
    profile: [small, medium, large]
    minReplicas:
      type: integer
      minimum: 1
      maximum: 10
    maxReplicas:
      type: integer
      minimum: 1
      maximum: 20
  validation:
    requireMinLessOrEqualMax: true
    requireQuotaHeadroom: true
    requireCompatibleAutoscaler: true
    requireNoConflictingOperation: true
  safety:
    previewRequired: true
    targetRevisionRequired: true
    approvalByRiskPolicy: true
  execution:
    mode: async
    idempotency: required
    verification: runtime-and-health
  support:
    owner: team-platform-runtime
    runbookRef: /docs/day2/adjust-capacity
~~~

**This is not a standard schema of any specific IDP or Kubernetes.** Validation depends on workload type and real values in each environment. Allowing `maxReplicas=20` in the schema **does not mean** every team has enough quota; quota must be checked against the target at execution time.

### 3.3. Shared Envelope, Action-Specific Payload

A self-service API can use a unified envelope:

~~~json
{
  "serviceId": "inventory-api",
  "environment": "staging",
  "actionId": "app.config.update",
  "actionVersion": "1.0",
  "targetRevision": "cfg-rv-48",
  "parameters": {
    "changes": [
      {"key": "INVENTORY_SYNC_BATCH_SIZE", "value": 200}
    ]
  },
  "reason": "Improve staging batch throughput"
}
~~~

However, each action needs its **own schema and DoD** rather than accepting an arbitrary object and forwarding it directly to infrastructure. Using the same envelope across CLI, portal, and automation prevents behavioral divergence across surfaces.

## 4. Scoped Configuration Changes

### 4.1. Classifying Configuration Before Enabling Self-Service

| Category | Examples | Recommended Mechanism |
|---|---|---|
| **Non-sensitive business config** | Batch size, bounded timeouts, safe verbosity | Typed parameters, preview, and validation |
| **Feature flags** | Enable an experimental flow, feature traffic share | Flag management with targeting/versioning and audit |
| **Runtime resource config** | CPU/memory, resource-dependent pool sizes | Capacity action/profile; cross-constraint checks |
| **Environment integration** | Dependency endpoints, routing profiles | Capability reference; policy/network/dependency review |
| **Secrets/credentials** | API tokens, passwords, certificates | Secret references and dedicated rotation workflow |
| **Security/platform-owned config** | IAM, network policies, scan gates, auditing | Disallowed via app config; specialized action or prohibited |
| **Code/binary behavior** | Framework version, compiled modules | Release/migration, not treated as a variable edit |

A free-form **key/value form** for any variable can become a policy bypass or cause drift. Use a **configuration registry** with schemas, owners, valid values, defaults, and application semantics.

### 4.2. Per-Key Schema: Type, Range, and Relationships

Example application-meaningful configuration:

~~~yaml
# IDP-defined schema table; not a deployment manifest.
service: inventory-api
configContractVersion: "2"
allowedKeys:
  INVENTORY_SYNC_BATCH_SIZE:
    type: integer
    minimum: 10
    maximum: 500
    default: 100
    allowedEnvironments: [dev, staging, production]
    propagation: rolling-redeploy
    ownedBy: team-inventory
  REQUEST_TIMEOUT_MS:
    type: integer
    minimum: 100
    maximum: 30000
    default: 3000
    propagation: rolling-redeploy
    crossConstraints:
      - "must not exceed upstream deadline policy"
  INVENTORY_DEBUG_LOGGING:
    type: boolean
    default: false
    propagation: dynamic-if-supported
    maxEnableDurationMinutes: 60
    restrictedInProduction: true
denyUnknownKeys: true
~~~

Numbers are illustrative; real values depend on downstream limits, memory, throughput, and policy. A 30-second timeout may be inappropriate if an upstream API only waits 5 seconds. **Single-field schemas do not replace cross-field constraint checks and real performance evaluation.**

**Do not rely on a portal allowlist as the sole protection:** direct CLI and API calls must also reject out-of-contract keys, insufficient permissions, or policy violations.

### 4.3. Effective Configuration Differs from Requested Configuration

The IDP must distinguish:

- **Requested:** what the user submitted.
- **Defaulted:** which profile defaults the system applied.
- **Desired:** configuration recorded as the control target.
- **Observed/effective:** configuration the runtime is actually using.
- **Verified:** application loaded the new value and required checks passed.

For instance, the portal must not report “config applied” merely when a config repository PR merges. If the application only reads environment variables at startup, it may still be running the old value. Conversely, feature flags can update dynamically but require verifying propagation through the corresponding capability.

### 4.4. Hot Reload or Rolling Redeploy?

| Mechanism | When to Use | Verification Criteria |
|---|---|---|
| **Dynamic update** | App/SDK supports runtime updates with a contract | Effective version/flag updated across intended consumers |
| **Rolling redeploy** | App reads env/config at startup | New release/config revision active, instances healthy |
| **Canary config rollout** | High-impact config on supported workloads | Canary group passes health/SLIs before expanding |
| **Scheduled change** | Change window or approval timing needed | Scope, time, timezone, and permissions verified at execution |
| **GitOps reconcile** | Repo is the source of truth | Commit/version applied and drift handled |

**Never set `propagation=dynamic` unless the application supports it.** Updating a ConfigMap or secret reference does not guarantee running processes pick up the new configuration; a verified loader/watch or restart/redeploy is required.

### 4.5. GitOps: A Single Authoritative Writer

If a Git repository is chosen as **desired state**, the portal must not patch the live workload only for the GitOps controller to overwrite it moments later. Distinguish two models:

1. **PR-based change:** the action opens a pull request updating declared config; policy/tests/reviews run per policy, then the reconciler applies it. Action states should separate **PR_CREATED → APPROVED/MERGED → RECONCILING → VERIFIED**.
2. **Managed configuration API:** the platform owns a config store/API referenced by the controller; API changes have explicit audit and reconciliation. Git does not concurrently manage those exact fields in a conflicting way.

Temporary emergency changes outside the source of truth are only valid if the organization has an **override process with TTL, auditing, approvers, and reconciliation back to standard state**. “Force update runtime” must never become the routine self-service path.

### 4.6. Config Rollback Does Not Undo Side Effects

Reverting batch size from 200 back to 100 does not undo already-processed messages. Enabling a flag that alters database writes can create data that an older version cannot read. Contracts must document:

- Whether the previous **configuration value** can be restored.
- Which application/versions are compatible with the old value.
- Any data, cache, queue, or traffic effects that cannot be undone.
- Whether in-flight requests/jobs must drain or changes apply immediately.
- How to verify behavior after reverting.

## 5. Scoped Capacity Scaling: Horizontal, Vertical, and Autoscaling

### 5.1. Choosing the Right Scaling Lever

**Horizontal scaling:** changes replica/worker count or min/max bounds. Typically increases parallelism for stateless or partitionable workloads.

**Vertical scaling:** changes CPU/memory/profiles. May force pod/process recreation; requires checking quota, capacity, and startup/shutdown behavior.

**Autoscaling policy:** updates target metrics, min/max bounds, or scale-up/down rate limits. This differs from requesting “add 2 replicas immediately.”

**Managed capability scaling:** databases/storage/queues have their own mechanisms; an API capacity action does not automatically scale a database or broker.

| Workload | Common Levers | Technical Conditions to Prove |
|---|---|---|
| Stateless HTTP API | Replicas, CPU/memory, autoscaling target | Load balancer, readiness, downstream saturation |
| Queue worker | Consumers/concurrency, partition awareness | Handler idempotency, queue lease/ack, retry/DLQ |
| Scheduled batch | Memory/CPU, job parallelism, concurrency policy | Output integrity, quota, scheduler capacity |
| Stateful stream | Operators/parallelism and state rebalance | Checkpoint/recovery/ordering semantics |
| Managed DB | Provider instance/storage class | Backups, I/O, maintenance windows, availability |

### 5.2. Min/Max Constraints and Quota Checks

At both preview and execution time, the platform needs to check:

- `minReplicas` must not exceed `maxReplicas`.
- All values fall within profile/path limits and team permissions.
- CPU/memory quotas and managed budget limits if applicable.
- Node/region capacity and scheduling constraints when observable.
- Which fields an HPA/autoscaler owns; whether conflicts with manual scaling exist.
- Availability: whether enough healthy instances remain during rollout/resource updates.
- Dependency constraints: database connections, queue partitions, API rate limits, licenses.
- Production conditions: change windows, risk-based approvals, and health signals.

**Passing quota does not prove physical capacity exists to schedule immediately.** Outcomes must therefore be verified after controller reconciliation, and timeouts must report specific status.

### 5.3. Autoscalers and Manual Scaling Actions

In Kubernetes, when a Horizontal Pod Autoscaler (HPA) controls a Deployment's scale, manually editing `replicas` can be quickly overridden by the HPA. The IDP must not create the illusion that a “Scale to 8” button produces a lasting change when an HPA is active.

Better options include:

- **Adjust autoscaling bounds:** update min/max within effective limits via the source of truth.
- **Temporary capacity floor:** raise the floor with a TTL if supported by the capability and reversible.
- **Adjust scaling signals:** update target metrics only with owner oversight, verification, and guardrails.
- **Manual fixed replicas:** only for workloads not managed by an autoscaler or where the contract explicitly defines a dedicated mode.

Never allow two controllers to write the same field without clear ownership. With event-driven autoscalers, capabilities may add constraints around queue lag, activation thresholds, scale-to-zero, or grace periods; these parameters are **not identical across all workload types**.

### 5.4. Kubernetes Example to Clarify Boundaries

~~~yaml
# Technical example for illustration; must be tested on real clusters and versions.
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: inventory-api
  namespace: inventory-staging
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: inventory-api
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

HPA relies on metrics and appropriate resource requests. **Do not assume creating an HPA guarantees functioning CPU metrics:** verify the metrics pipeline, CPU requests, controller permissions, scaling conditions, and behavior when metrics are missing.

To raise min/max, the IDP should update the **desired HPA values through the published management mechanism**, rather than simply sending a Deployment scale command while HPA owns `replicas`. Changing resource profiles may require updating the Deployment and triggering a rollout; both impacts must be clearly reflected in the preview.

### 5.5. Scaling Up Does Not Automatically Solve Bottlenecks

Suppose `inventory-api` has 4 replicas at 90% CPU, while the database is also near its connection pool limit. Scaling to 10 replicas could:

- Increase total database connections and accelerate overload.
- Increase cost and CPU/memory contention across the cluster.
- Improve throughput if the true bottleneck is application CPU.
- Fail to improve latency if a downstream dependency or lock is the bottleneck.

Good UX surfaces relevant signals and warns **“This limit should be evaluated alongside dependencies”**, rather than claiming scaling will automatically cut latency.

### 5.6. Proving Scaling Success Across Layers

1. **Accepted:** request valid, authorized, within quota.
2. **Desired updated:** new config/autoscaler/profile recorded accurately.
3. **Observed reconciled:** controller/runtime observes the effective values.
4. **Healthy:** new instances are ready; availability guardrails are not violated.
5. **Workload outcome:** service continues meeting key metrics; business outcomes may require longer observation.

Depending on the action contract, `SUCCEEDED` may require the first three or four conditions; publish the verification scope to avoid implicitly promising resolution of all performance issues. An optional **POST_CHANGE_OBSERVING** state can track post-change SLIs.

## 6. Scoped Restarts: A Last Resort After Diagnosis

### 6.1. What Restart Is For—and Not For

Restarting can help when a process needs to reload startup-only configuration, refresh connections, or reset an instance after a diagnosed condition. However, **restarting does not fix underlying code bugs, invalid secrets, missing capacity, or broken dependencies**.

Before putting a restart button in the portal, ask:

1. Which symptom is the user trying to recover from; is there evidence that restarting is appropriate?
2. Is the workload a stateless API, consumer, singleton, or stateful processor?
3. Does the action need to restart **one instance, an entire deployment, or a task group**?
4. How many instances can remain serving traffic during replacement?
5. Are there in-flight requests, jobs, messages, or state needing drain/checkpointing?
6. Does recent restart history indicate repeated restarts?
7. If restarting fails to help, does the user have a release rollback path or investigation runbook?

The **outcome** of a restart is not “the process has a new PID,” but that the workload is refreshed within scope, passes health verification, and stays within published disruption limits.

### 6.2. Rolling Restart for Stateless HTTP APIs

For multi-replica workloads with a rolling-update controller, instance replacement can be triggered using the active deployment strategy. In Kubernetes, mechanisms like Deployment **rollout restart** trigger a rollout by updating the pod template. This is a technical mechanism to understand, not a reason to let developers run direct commands in production.

Factors requiring verification:

| Condition | Why It Matters |
|---|---|
| Proper readiness/liveness/startup probes | New instances receive traffic only when truly ready |
| RollingUpdate `maxUnavailable`/`maxSurge` | Bounds how many pods may be unavailable and how many extra can spin up |
| Capacity/quota headroom | Replacement instances can be scheduled when surging |
| Graceful termination and drain | Minimizes disruption to in-flight requests |
| Dependency health | Restarting does not fix a broken database or queue |
| Replica count and failure domains | Singletons or low-replica services lack the same availability guarantees |
| Current rollout state | Do not restart on top of an active rollout |
| Error budget and incident policy | May require deferral or approval |
| Audit + cooldown | Prevents multiple responders from repeatedly restarting without improvement |

**Technical note:** PodDisruptionBudget (PDB) governs voluntary disruptions using the Eviction API, and must not be relied upon as the mechanism guaranteeing rolling updates of a workload controller stay within disruption bounds. For Deployment rollouts/restarts, control the rollout strategy itself, probes, capacity, and live health; PDBs complement applicable eviction scenarios.

### 6.3. Manifest Example Related to Restart

~~~yaml
# Simplified for explanation; not a complete production manifest.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: inventory-staging
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: inventory-api
  template:
    metadata:
      labels:
        app: inventory-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example/inventory-api@sha256:EXAMPLE_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            failureThreshold: 24
            periodSeconds: 5
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
~~~

Image digests and resource values are placeholders and cannot be deployed verbatim. **`maxUnavailable: 0` does not guarantee zero downtime** without sufficient capacity, accurate readiness probes, load balancer propagation, and graceful handling. A 1-replica Deployment without enough quota for a surge pod still may not replace as expected.

If GitOps owns the Deployment, the restart action must have an execution path that **does not cause persistent drift**, such as a controller integrating approved actions with reconciliation, or a revision update in GitOps-managed configuration.

### 6.4. Restarting a Queue Worker Differs from an HTTP API

A consumer may hold message leases, process long-running tasks, or write downstream side effects. Restarting without draining can cause:

- Unacked messages to be redelivered, causing duplicate processing.
- Downstream writes to succeed before offset commit, requiring idempotency.
- Consumer count changes triggering partition rebalances and processing pauses.
- In-flight jobs losing progress without durable checkpoints.
- DLQ/retry spikes from transient errors amplifying downstream load.

Therefore, a worker restart action should require:

1. Runtime support for **graceful stop**, stopping new message intake while draining.
2. Handlers with explicit idempotency, retry, and ack/commit contracts.
3. Limits on **max concurrent disruptions** or sequential restarts by partition/instance.
4. Health signals for queue lag, processing errors, message throughput, and restart completion.
5. Timeouts if tasks fail to drain, with compensation or manual handling guidance.
6. Never using mass restarts to mask a poison message or broken dependency.

**Never promise exactly-once processing merely because restarts are controlled.** True semantics depend on the broker, transaction boundaries, handler, and downstream systems.

### 6.5. Batch Jobs and Stateful Workloads

A **scheduled job** is not a continuously running deployment. “Restart” may mean **retry-run**, starting a new execution, or resuming from a checkpoint. If the job writes data, you must know whether rerunning causes double writes and what data has already committed.

A **stateful stream processor** may require checkpoints/savepoints, state rebalancing, state schema compatibility, and ordered stop/start sequencing. If the platform lacks a verified adapter and runbook, production restart for this workload type should be **omitted from the supported actions catalog** rather than gated only by a small warning.

### 6.6. Cooldowns and Rate Limits

Repeated restarts can worsen an incident and destroy forensic evidence. Use:

- **Per-service/environment cooldown** after a restart.
- **Maximum restart count** within a time window.
- **Operation locks** while rollouts, restores, or migrations are active.
- **Health prechecks** to prevent restarting when healthy capacity is already too low.
- **Incident context and escalation** if users request overriding standard limits.

Illustrative rule: in production, a service may not self-serve rolling restarts more than **once every 30 minutes**, except via an approved policy-governed incident workflow. This illustrates a rate-limiting mechanism, not a universal threshold for every system.

## 7. Designing Guardrails by Actor, Environment, Timing, and Risk

### 7.1. Permission Matrix by Action

| Action | Dev | Staging | Production |
|---|---|---|---|
| View secret-redacted config | Owning team or authorized reader | Per policy | Per data policy |
| Edit allowlisted config | Owning team within scope | Owner + validation | Change policy and risk-based approval |
| Change capacity profile | Owner within quota | Owner within quota | Owner/on-call within limits and conditions |
| Change HPA min/max | Owner if capability supported | Owner and metric health | Risk-based approval, quota, and SLO checks |
| Rolling restart HTTP API | Self-service with guardrails | Must pass preflight | On-call or authorized role, rate-limited |
| Restart singleton/stateful | Not enabled via generic button | Via runbook/capability | Disabled without verified recovery contract |
| Modify secret/IAM/network | Dedicated workflow | Separate policy | Mandatory policies and scoped approvals |

This table is a **mental model**, not a concrete organization's RBAC. Real policies may be stricter. Authorization must rely on verified identity and current resource ownership, never on a client-supplied owner field.

### 7.2. What Must a Policy Decision Evaluate?

An evaluation can be modeled as:

~~~text
authorize_operation(
  actor_identity,
  verified_team_membership,
  action_id_and_version,
  service_id,
  resolved_resource_id,
  environment,
  current_resource_revision,
  requested_change,
  data_classification,
  service_criticality,
  active_incident_or_change_context
)
~~~

This is **pseudocode**, not a standard security function. RBAC/ABAC and policy-as-code can work together, but **final enforcement must occur at the layer authorized to mutate resources**. Hiding portal buttons does not protect direct API/CLI access.

### 7.3. Hard Constraints vs. Soft Guidance

**Hard constraints** must block execution: unauthorized access, schema violations, exceeded hard limits, security policies, target mismatch with service, missing approvals, or revision conflicts.

**Soft guidance** can warn the user: app CPU is not the primary bottleneck, change may increase cost, telemetry is incomplete, peak traffic window, or recommend testing in staging first.

Never let users click “Ignore warning” to bypass **hard constraints**. Valid exceptions must go through a dedicated governance workflow with scope, owner, expiration, and auditing—not a `skipValidation` parameter.

### 7.4. Maintenance Windows, Incidents, and Emergency Operations

For production, some changes may:

- Only be permitted during published change windows.
- Be allowed immediately if they are recovery actions for an incident with a valid ID and authorized role.
- Be blocked while a rollout or database migration is in progress.
- Require extra confirmation if SLOs are degrading or error budgets are nearly exhausted.
- Be blocked from automatic execution when required telemetry is missing, except via approved recovery workflows.

**Break-glass**, if allowed by the organization, must have narrow scope, TTL, auditing, alerts, and post-use review; it never turns forbidden requests into valid ones or grants platform-wide admin access.

### 7.5. Quota and Budget Are Two Different Boundaries

A request may fit within technical quota yet push costs past allocated budgets. If the IDP has cost allocation data, previews should display estimates with uncertainty notes and applicable policies. Without reliable cost calculation, state clearly that **no accurate estimate is available** instead of creating false certainty.

Quota also does not guarantee available scheduling capacity. **Accepted**, **reconciled**, and **healthy** remain distinct states.

## 8. The Flow: Preview → Confirm → Execute → Verify

### 8.1. A Unified Flow Across Portal, CLI, and API

~~~mermaid
flowchart TD
  User["Developer selects service, env, and action"] --> Resolve["Resolve target from service catalog + inventory"]
  Resolve --> Validate["Schema, permissions, support matrix, quota, concurrency"]
  Validate --> Preview["Preview diff, health, impact, rollback"]
  Preview --> Decision{"Allowed to proceed?"}
  Decision -- "No" --> Reject["Specific error message and remediation"]
  Decision -- "Approval needed" --> Approval["Policy-based approval"]
  Decision -- "Eligible" --> Accept["Submit with idempotency and revision"]
  Approval --> Accept
  Accept --> Revalidate["Revalidate right before execution"]
  Revalidate --> Engine["Durable workflow / adapter"]
  Engine --> Observe["Reconciliation + health verification"]
  Observe --> Result{"DoD met?"}
  Result -- "Yes" --> Success["SUCCEEDED + evidence + audit"]
  Result -- "No" --> Recover["REMEDIATION / feasible rollback / escalation"]
~~~

Users must always know **which step they are on**; a spinner lasting several minutes without an operation ID is inadequate for operational tasks.

### 8.2. Previews Must Be Bound to Target Revision

A safe preview returns:

- Resolved service/environment, target resource, and permissions.
- Action ID/version, normalized parameters, defaulted/effective values.
- Current configuration revision and desired diff.
- Policy, quota, dependency, and health check results.
- Impact level, grounded duration estimates if available, rollback limitations.
- Preview ID, TTL, and required approvals.

If the preview expires or target revision changes, the system must return **STALE_PREVIEW** and require re-reviewing rather than applying a stale plan. Never use predictable preview tokens or tokens reusable against another target.

### 8.3. Idempotency Differs from Optimistic Concurrency

**Idempotency** protects against client timeouts and retries of the **same intent**: repeated calls return the same operation/result (within published scope and TTL) without creating duplicate mutations.

**Optimistic concurrency** protects against another actor changing the target after preview: requests referencing an old revision are rejected or must rebase/re-preview.

For example:

- Developer A previews `minReplicas=3 → 4` at revision 52.
- Developer B updates `minReplicas=3 → 5`, advancing revision to 53.
- A submits apply with revision 52. The API must report a conflict rather than overwriting 5 with 4.
- If A resends the exact same accepted request using the same idempotency key due to network loss, the API does not run the action a second time.

Reusing the same key with a different payload must return **IDEMPOTENCY_CONFLICT**, preventing idempotency keys from becoming silent mutation bypasses.

### 8.4. Durable Workflows and Concurrent Operations

Workflows must survive process restarts, provider retries, and network timeouts. For actions with side effects, retries are **only safe when the step has deduplication or state reconciliation**.

Conflict groups can be defined:

| Active Operation | Incoming Operation | Suggested Handling |
|---|---|---|
| Config rolling redeploy | Rolling restart | Block/queue until rollout completes |
| HPA bounds update | Capacity update on same fields | Optimistic concurrency or serialize |
| Rolling restart | Release rollback | Prioritize incident/recovery per policy; avoid parallel execution |
| Dynamic config not affecting rollout | Edit a different config key | May run in parallel if contract proves non-conflicting |
| Stateful restore | Resource restart/scale | Block due to risk and dependencies unless in specialized recovery workflow |
| Two read-only actions | View metrics and deployment history | Usually safe to run concurrently within quota |

**Compatibility cannot be inferred solely from action names.** Evaluate whether they write the same desired state, mutate the same runtime, or have ordering dependencies.

### 8.5. Operation State Machine

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Denied/invalid/conflict
    VALIDATING --> WAITING_APPROVAL: Approval required
    VALIDATING --> QUEUED: Eligible
    WAITING_APPROVAL --> QUEUED: Approved and rechecked
    WAITING_APPROVAL --> REJECTED: Denied/expired
    QUEUED --> RUNNING: Acquired lock/lease
    RUNNING --> VERIFYING: Adapter applied desired state
    RUNNING --> NEEDS_ATTENTION: Partial failure
    VERIFYING --> SUCCEEDED: Evidence passes
    VERIFYING --> NEEDS_ATTENTION: Timeout/failed health
    NEEDS_ATTENTION --> COMPENSATING: Safe rollback available
    NEEDS_ATTENTION --> MANUAL_INTERVENTION: Escalate
    COMPENSATING --> ROLLED_BACK: Recovery verified
    COMPENSATING --> MANUAL_INTERVENTION: Recovery uncertain
    REJECTED --> [*]
    SUCCEEDED --> [*]
    ROLLED_BACK --> [*]
    MANUAL_INTERVENTION --> [*]
~~~

State names are illustrative; there is no single universal standard across platforms. What matters is that **each state tells the truth**: “desired state applied” differs from “verified healthy”; “config rolled back” differs from “application fully recovered.”

Cancellation should only be exposed at **safe stopping points**. Cancelling an in-flight operation does not automatically undo side effects already produced.

## 9. Sample APIs for Scoped Actions

### 9.1. Capacity Adjustment Preview

~~~http
POST /platform/v1/services/inventory-api/actions/preview
Content-Type: application/json

{
  "actionId": "app.capacity.adjust",
  "actionVersion": "1.0",
  "environment": "staging",
  "parameters": {
    "profile": "medium",
    "minReplicas": 3,
    "maxReplicas": 8
  }
}

HTTP/1.1 200 OK
Content-Type: application/json

{
  "previewId": "preview-619",
  "target": {
    "serviceId": "inventory-api",
    "environment": "staging",
    "resourceId": "managed-deployment-76",
    "revision": "rv-57"
  },
  "expiresAt": "2027-01-15T10:15:00Z",
  "actionId": "app.capacity.adjust",
  "validation": "PASS",
  "requiredApproval": false,
  "effectiveDiff": {
    "profile": {"from": "small", "to": "medium"},
    "minReplicas": {"from": 2, "to": 3},
    "maxReplicas": {"from": 6, "to": 8}
  },
  "warnings": ["Observe database connections during rollout"]
}
~~~

Both schema and endpoints are **illustrative for a custom-designed IDP**. A production API requires authentication, quota validation, policy checks, rate limiting, and resource read authorization before returning details.

### 9.2. Submit and Poll Status

~~~http
POST /platform/v1/services/inventory-api/actions
Idempotency-Key: inventory-staging-scale-req-619
If-Match: "rv-57"
Content-Type: application/json

{
  "previewId": "preview-619",
  "actionId": "app.capacity.adjust",
  "actionVersion": "1.0",
  "environment": "staging",
  "parameters": {
    "profile": "medium",
    "minReplicas": 3,
    "maxReplicas": 8
  },
  "reason": "Prepare for planned load test"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/operations/op-619
Content-Type: application/json

{
  "operationId": "op-619",
  "state": "QUEUED",
  "statusUrl": "/platform/v1/operations/op-619"
}
~~~

If the server accepted the request and the client disconnected, the client should retry with the **same idempotency key and payload**, or poll the known operation ID. Never auto-generate a new key after each timeout.

~~~http
GET /platform/v1/operations/op-619

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "op-619",
  "state": "SUCCEEDED",
  "actionId": "app.capacity.adjust",
  "serviceId": "inventory-api",
  "environment": "staging",
  "desiredRevision": "rv-58",
  "verification": {
    "effectiveProfile": "medium",
    "minReplicas": 3,
    "maxReplicas": 8,
    "runtimeReconciled": true,
    "healthPassed": true
  },
  "evidence": {
    "deploymentRef": "dep-619",
    "policyEvaluationRef": "policy-eval-619"
  }
}
~~~

This status **does not prove business throughput increased**; it confirms scope per action contract: effective config matches and runtime/health verification passed. If SLIs must pass under real load, the action needs additional observation criteria or separate tracking.

### 9.3. Config Updates and Restarts Also Require Versioning and Targets

Config update request example:

~~~json
{
  "actionId": "app.config.update",
  "actionVersion": "1.0",
  "environment": "staging",
  "parameters": {
    "configContractVersion": "2",
    "changes": [
      {"key": "INVENTORY_SYNC_BATCH_SIZE", "value": 200}
    ],
    "rollout": "controlled"
  }
}
~~~

Restart request example:

~~~json
{
  "actionId": "app.restart.rolling",
  "actionVersion": "1.0",
  "environment": "staging",
  "parameters": {
    "targetScope": "deployment",
    "reasonCategory": "reload-static-config",
    "maxConcurrentDisruptions": 1
  }
}
~~~

Clients must not choose arbitrary commands, pod names, or `maxConcurrentDisruptions` beyond valid bounds. **The backend must independently verify** supported workflows, configuration sources, and actual revisions.

## 10. Telemetry and Auditing: Proving Real Impact

### 10.1. Operation History as a Structured Log

Each operation should produce an immutable record or event history containing:

- Operation ID, action ID/version, service ID, environment, resource ref/revision.
- Actor identity/role, owning team, approval/change/incident context when applicable.
- Requested parameters (sensitive data redacted), preview ID/version, idempotency scope.
- Policy decisions and runtime adapter/version.
- Before/after desired/effective state and step timestamps.
- Verification evidence, error codes, and recovery/escalation owner.
- Correlation with deployments, config revisions, metrics, logs, and incidents.

**Never log plaintext secrets, credentials, tokens, or sensitive request bodies in audit logs.** Store minimal references and metadata; control access to history by service/environment and security policy.

### 10.2. Sample Outcome Event

~~~json
{
  "eventType": "platform.operation.verified",
  "schemaVersion": "1",
  "operationId": "op-619",
  "actionId": "app.capacity.adjust",
  "actionVersion": "1.0",
  "serviceId": "inventory-api",
  "environment": "staging",
  "actorTeamId": "team-inventory",
  "desiredRevision": "rv-58",
  "outcome": "SUCCEEDED",
  "checks": {
    "effectiveConfigMatches": true,
    "runtimeReconciled": true,
    "healthVerified": true
  },
  "verificationCompletedAt": "2027-01-15T10:17:05Z"
}
~~~

Internal event schemas must be versioned and producer-authenticated; a client-emitted event is insufficient proof that an action succeeded. When observability loses data, represent **UNKNOWN/VERIFICATION_UNAVAILABLE** instead of reporting false success or guessing failure.

### 10.3. Signals by Operation Type

| Action | System Signals | Business Signals to Monitor |
|---|---|---|
| Config change | Config revision, rollout/reload status, instances running new value | Error rate, data correctness, user-facing behavior |
| Resource profile change | CPU/memory requests/limits, scheduling, readiness | Latency, saturation, cost/throughput |
| HPA min/max change | Desired bounds, current replicas, autoscaler decisions, metric freshness | Latency, backlog, downstream capacity |
| Rolling API restart | Replaced instance count, ready/unavailable, rollout status | 5xx, p95 latency, active connections |
| Graceful worker restart | Drain progress, partition assignment, retries, consumer health | Queue lag, duplicates/idempotency, DLQ |
| Batch retry | Job start/finish, attempt ID, output location | Output validity, deduplication, freshness |

“No errors observed” may simply mean observability is down. DoD should require **sufficient signals for confidence** or mark verification incomplete; never equate missing telemetry with a healthy system.

### 10.4. Presenting Results to Developers

A final operation view should show:

~~~text
Service: inventory-api
Environment: staging
Action: adjust-capacity / v1
Operation: op-619
State: SUCCEEDED

Requested:
  profile=medium, min=3, max=8

Verified:
  effective config matches request
  desired resource revision=rv-58
  runtime reconciled
  workload health PASS

Still worth checking:
  database connection saturation during load test
  application p95 latency and error rate

Links:
  operation log, deployment event, metrics, support runbook
~~~

The copy must be **honest about outcome scope**, never using a success badge to imply latency or cost is optimal if unmeasured.

## 11. End-to-End Walkthrough: Three Requests from `team-inventory`

### 11.1. Request A — Changing Batch Size in Staging

**Context:** `inventory-api` processes a batch data sync job; the team wants to raise the batch size from 100 to 200 to test reducing backlog.

**Supported path:**

1. Open the service catalog, choose `inventory-api/staging`; portal resolves the right resource and config contract.
2. Choose **app.config.update**, locate the allowlisted key and current value.
3. Preview checks type/range, permissions, memory/timeout limits, and notes that updating requires a rolling redeploy.
4. If GitOps is the source of truth, the workflow opens a PR/versioned config change for review or merge per policy instead of editing runtime directly.
5. Once desired config changes, the controller reconciles and performs a bounded rollout.
6. Verification confirms new instances loaded the config version, health/smoke checks pass, and telemetry is intact.
7. The team runs a load test comparing throughput and dependency saturation, and can revert config if needed.

**What not to do:** change batch size and simultaneously force-restart every replica “just to be sure,” ignoring traffic; or write values directly to a runtime file only for the GitOps controller to revert it.

### 11.2. Request B — Adjusting Autoscaling Bounds

**Context:** the team anticipates higher traffic; the HPA currently has `min=2, max=6` and they plan to raise it to `min=3, max=8`.

**Supported path:**

1. Check CPU/memory, database connections, HPA metrics, quota, and team permissions.
2. Preview the HPA bounds diff and resource profile; clarify this differs from “forcing 8 replicas.”
3. Check for conflicting operations: active rollouts, config changes, or other HPA updates.
4. Save the desired change through the supported contract/GitOps path.
5. Verify the new HPA spec and runtime reconciliation; monitor healthy replica count.
6. Run the load test or monitor production during the appropriate window.
7. If the database saturates, stop raising max indefinitely and instead address the bottleneck and protect downstream services.

**Action DoD:** new min/max bounds take effect accurately, policy/quota pass, workload is healthy. **Business outcome:** latency/throughput improves under load—which may require separate measurement and is not always achieved.

### 11.3. Request C — Rolling Restart After Investigation

**Context:** some processes show stuck connection pools after a transient downstream issue that has since been resolved. On-call checked logs, releases, and dependencies before proposing a restart.

**Supported path:**

1. Catalog shows version/replica/health, recent errors, and active operations.
2. Preview requires a reason; verifies role, incident context if production, cooldown, and current rollout state.
3. Runtime has multiple healthy replicas, valid readiness probes, rolling strategy, and verified drain capability.
4. Execute a rolling restart via the authorized action controller; do not issue unbounded commands.
5. Monitor gradual replacement, healthy instance counts, 5xx errors, connections, and overall traffic.
6. Upon completion, verify workload health and confirm the initial symptom cleared; record events/audit.
7. If the error recurs, stop repeating restarts and open a root-cause investigation.

**What not to do:** restart all instances simultaneously, use shared cluster-admin privileges, or click repeatedly because traffic metrics haven't improved yet.

### 11.4. Contrasting with `notification-worker`

If `notification-worker` is processing unacked messages, a **restart** must not use the same rules as `inventory-api`. Workers require draining, ack/lease/partition controls, and idempotency; teams must track queue lag, retries, duplicate handling, and DLQ growth. If the IDP lacks a supported adapter, the portal should hide or disable the action and link to an authorized runbook/procedure rather than running a command and leaving users with the risk.

### 11.5. Expected Outcomes Table

| Action | Initial API Status | `SUCCEEDED` Evidence | When It Must Not Count as Success |
|---|---|---|---|
| Change batch size | `ACCEPTED`/`QUEUED` | New config revision, rollout/reload, and health pass | Repo changed but processes still read old value |
| Change HPA bounds | `ACCEPTED`/`QUEUED` | HPA spec effective, runtime healthy | HPA overwritten by another controller or missing metrics |
| Rolling restart | `ACCEPTED`/`QUEUED` | Instances replaced sequentially, health and SLIs pass | Controller accepted command, but insufficient capacity leaves instances unavailable |
| Worker graceful restart | `ACCEPTED` if supported | Consumer drained/resumed, processing and lag valid | Uncontrolled message side effects, DLQ spikes |

Results must include **source, timestamp, and observation scope**, not just an unsubstantiated status string.

## 12. Testing Boundaries, Not Just Happy Paths

An action may work with demo data yet become dangerous upon client retries, lost runtime metrics, GitOps drift, or concurrent edits. Before enabling production self-service, the platform team needs a **contract/integration/negative/failure test suite** scaled to risk.

### 12.1. Test Matrix for the Three Operations

| Scenario | Config Update | Scale | Restart |
|---|---|---|---|
| Valid input | Applies right value/propagation | Valid profile/bounds | Supported scope/strategy |
| Invalid schema | Blocks unknown keys, wrong types, out-of-range | Blocks `min > max`, out-of-bounds | Blocks arbitrary target scope |
| Unauthorized | Other team cannot edit prod config | Cannot scale unowned service | Cannot restart prod outside scope |
| Policy/approval | Blocks security keys, missing approval | Blocks over-quota, data/region rules | Blocks during maintenance/incident conflicts |
| Stale revision | Does not overwrite teammate's config | Does not overwrite new HPA bounds | Does not restart after unreviewed release change |
| Idempotent retry | Does not create two PRs/commits | Does not create duplicate capacity ops | Does not repeat restart on client timeout |
| Conflicting action | Waits/locks during active rollout | Prevents multiple HPA/replica writers | Blocks restart during active rollback |
| Runtime failure | Desired config never reaches workload | HPA fails to reconcile, insufficient capacity | Pod not ready, drain timeout |
| GitOps drift | Controller does not silently overwrite | Bounds live in source of truth | Restart action compatible with controller |
| Missing telemetry | Reports verification unknown | Does not claim success without health check | Does not declare restart healthy without signals |
| Recovery | Valid config revert available | Reapply previous profile if eligible | Runbook available if recovery fails |
| Audit | Actor, revision, non-secret keys | Quota/desired/effective, reason | Target scope, timestamp, health, incident |

### 12.2. Mandatory Negative Tests

1. **Unauthorized:** actor from `team-A` requests changing `inventory-api` config belonging to `team-inventory` → blocked **before the adapter receives any command**.
2. **Disallowed key:** sending a network admin key via `app.config.update` → returns disallowed-key error, writes no config.
3. **Invalid bounds:** requesting `min=12` and `max=8` → validation fails, no operation created.
4. **Over quota:** profile permitted by schema but team lacks quota → rejected with clear reason.
5. **Autoscaler conflict:** requesting fixed replicas when HPA owns that field → reports incompatible action or routes to supported HPA action.
6. **Stale preview:** target revision changes before submit → conflict requiring a new preview.
7. **Idempotency:** sending the same key/payload twice → one logical operation; same key with different payload → conflict.
8. **Concurrent operations:** config rolling rollout and restart on the same service → queued/denied per conflict matrix.
9. **Provider timeout:** command applied but response lost → workflow queries real state before retrying side effects.
10. **Runtime unhealthy:** config applied but readiness fails → action never reaches `SUCCEEDED`; surfaces recovery info.
11. **Worker not drained:** requesting consumer restart while non-drainable state exists → blocked or routed to supported recovery workflow.
12. **Cooldown:** user restarts the same target repeatedly within the window → policy enforces limit without adding disruption.
13. **Telemetry unavailable:** required health metrics missing → does not guess workload is healthy.
14. **GitOps overwrite:** simulate reconciler overwriting a direct change → test detects drift or blocks invalid path upfront.
15. **Partial rollout:** one replica fails to start due to resource shortage → operation reports accurate state, never “completed.”

Destructive/failure-injection tests must run in **sandboxes or representative test environments**, never causing production incidents.

### 12.3. End-to-End Test on a Reference Service

A reference service scaffolded from a golden path can execute this sequence:

~~~text
1. Create service + staging environment + authorized owner.
2. Read effective config version and deployment revision.
3. Preview/apply config update with allowlisted key.
4. Verify live process uses the new value.
5. Preview/apply HPA min/max change within quota.
6. Verify autoscaler spec and workload health.
7. Ensure no conflicting rollout, then preview rolling restart.
8. Execute restart; monitor rollout, health, and audit.
9. Submit duplicate, stale revision, and unauthorized role requests.
10. Verify final states, event history, and recovery paths.
11. Restore initial config/capacity values with verification.
12. Clean up test environment via appropriate lifecycle workflow.
~~~

A simple test checking “HTTP 202, operation ID exists” is never enough. DoD requires **post-change state**, telemetry, and verifying that policies were actually enforced.

### 12.4. Workflow Fault-Tolerance Testing

Infrastructure faults to simulate under control:

- Workflow worker crashes after provider accepts command but before recording result.
- API crashes after persisting operation but before returning HTTP response.
- Resource resolver returns stale reference; target was recreated.
- Approval expires while operation is waiting.
- GitOps controller fails to reconcile or lacks permissions.
- Metrics pipeline outage makes verification inconclusive.
- Two actors apply opposing changes within a short window.

**Expected outcome:** workflow resumes/reconciles cleanly, avoids blindly re-sending duplicate side effects, reports honest status, and escalates to an owner if it cannot conclude safely.

## 13. Documentation and UX: Actions Must Be Understandable and Trustworthy

Self-service fails when the backend works well yet users cannot tell what happened or fear causing outages. Interfaces for config/scale/restart should prioritize **clarity of scope and impact** over sheer feature count.

### 13.1. Required Information Before Confirmation

- **Service/environment/resource:** always fully displayed, with production clearly highlighted.
- **Current revision/health:** users see what is currently running and pre-action status.
- **Effective diff:** includes defaults/profiles and affected fields.
- **Reason & intent:** why the user needs the action; used for auditing and support.
- **Policy/quota/permissions:** pass/fail with reason codes and resolution steps.
- **Blast radius:** instances, dependencies, traffic, or data potentially affected.
- **Health/rollback limitations:** what is verified, what cannot be undone.
- **Approval/time window:** next steps, approver, and expiration when applicable.

### 13.2. Designing Actionable Errors

Example capacity rejection error:

~~~json
{
  "error": {
    "code": "RESOURCE_QUOTA_EXCEEDED",
    "actionId": "app.capacity.adjust",
    "serviceId": "inventory-api",
    "environment": "staging",
    "requested": {"maxReplicas": 12},
    "allowed": {"maxReplicas": 8},
    "message": "Requested capacity exceeds the team's remaining quota.",
    "resolution": "Choose a lower bound or request quota review.",
    "documentationRef": "/docs/day2/capacity"
  }
}
~~~

Error contracts should be consistent across portal, CLI, and API. Avoid exposing stack traces, secrets, and internal resource names users are not authorized to see. If blocked by mandatory policy, **never offer a “Force” button to bypass it**.

### 13.3. Short Practical Documentation per Action

A guide for **Adjust autoscaling bounds** should cover:

1. When to use it, and when not to use it due to downstream bottlenecks.
2. Required permissions and supported profiles/environments.
3. How to open the service, select the right environment, and read current HPA/capacity.
4. How to preview, confirm, and track the operation ID.
5. How to verify desired bounds, actual replicas, health, and live load.
6. How to revert to previous configuration when valid.
7. Common error codes: insufficient quota, unsupported profile, missing metrics, stale preview, conflicting operation.
8. Links to dashboards, runbooks, and support owner.

**Docs-as-code** helps tie documentation to action versions and test quickstarts. A guide that only applies to a prior version while still linked by the portal is a platform product defect.

## 14. Measuring Effectiveness of the Three Operations by Outcomes

**Do not simply count config changes, scales, or restarts.** A strong self-service product may actually *reduce* restarts thanks to better diagnostics, rather than increasing them.

### 14.1. Per-Action Metric Set

| Metric | Suggested Definition | What to Interpret |
|---|---|---|
| **Verified completion rate** | Valid actions reaching DoD / actions with full observation window | Are tasks actually completing? |
| **Self-service resolution** | Jobs reaching outcome without platform operator intervention / eligible jobs | Is manual dependency decreasing? |
| **Time to verified outcome** | From accepted to verification success; median/p90 | Technical and approval-wait friction |
| **Preview rejection reasons** | Config schema, quota, auth, conflict errors by category | Is UX or policy confusing? |
| **Reconciliation delay** | Desired update to observed effective/healthy | Are controllers or capacity bottlenecked? |
| **Restart effectiveness** | Restarts achieving health/incident goal over observation window | Do restarts help or act as a reflex? |
| **Repeat action rate** | Repeated config/scale/restart within a short window | Persistent bugs or confusing UX? |
| **Manual intervention** | Rate of actions requiring operators to step in | Where are automation contracts lacking? |
| **Post-change incidents** | Incidents/rollbacks following actions by workload | Are guardrails strong enough? |
| **Quota/cost impact** | Before/after resources and cost | Is capacity used purposefully? |
| **Policy conformance** | Actions checked against right permissions and baselines | Is speed being optimized at the expense of safety? |
| **Developer confidence** | Post-task feedback on previews, statuses, recovery | Do users trust using it? |

**Do not directly compare median restart time against resource-changing rollout duration**, as each operation has a different duration and health contract. Segment by action ID/version, environment, workload, risk, prior state, and reason.

### 14.2. Formulas and Denominators

~~~text
verified_completion_rate =
  valid_actions_reaching_verified_outcome
  / valid_actions_with_full_observation_window

self_service_resolution_rate =
  user_jobs_reaching_outcome_without_platform_operator_intervention
  / total_eligible_user_jobs_with_full_observation_window

repeat_restart_rate =
  service_environments_with_repeated_restarts_in_defined_window
  / service_environments_with_restarts_in_same_period
~~~

One **user job** can generate multiple HTTP requests and retries. Never count each retry as a separate completed job. Pending operations lacking full observation time should be displayed separately; policy rejections should be tracked as guardrail/UX signals, not conflated with runtime failures.

### 14.3. Hypothetical Scorecard Example

In a period with 100 eligible jobs across supported actions with sufficient observation time:

| Outcome | Job Count |
|---|---:|
| Achieved outcome via self-service, no operator | 72 |
| Achieved outcome, but required operator intervention | 12 |
| Failed to achieve outcome | 16 |
| **Total** | **100** |

Completion rate is **84%**; self-service completion is **72%**, and manual-assisted success is **12%**. If a dashboard only shows 96 requests accepted by the Operations API, that figure does not answer whether users solved their problem.

Investigate deeply by action: were the 16 incomplete jobs caused by quota limits, unhealthy rollouts, stale previews, permission denials, missing telemetry, or targeting the wrong goal? Metrics must drive **specific improvements**, not reward high API call volume.

### 14.4. Correlating Signals with Behavior Without Assuming Causality

If latency drops after increasing `maxReplicas`, scaling may have helped—or traffic may have subsided or a dependency recovered. Observe:

- Deployment/config timelines, scaling timestamps, and traffic volume.
- CPU/memory saturation, database connections, and queue lag.
- Before/after SLIs and comparable environments/cohorts if available.
- Concurrent incidents or changes.

Never claim “the Scale button cut latency by 30%” from correlation alone. Sometimes **the right action is not to scale**, and the UI helps users identify the real bottleneck.

## 15. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Responsible Alternative |
|---|---|---|
| “Edit any environment variable” button | Bypasses config schemas, leaks secrets, causes drift | Key/type/version allowlists, dedicated secret actions |
| Direct runtime edits under GitOps management | Overwritten by controller, unclear source of truth | PR-based or managed config contract |
| Single Scale button for all workloads | Ignores autoscalers, state, downstream limits | Typed capacity actions per path/capability |
| Changing Deployment replicas when HPA controls them | Overwritten by autoscaler | Update HPA bounds or supported temporary floor |
| Treating `maxReplicas=20` as automatic quota | Insufficient resources or surprise bills | Scoped quota and budget checks |
| Restarting all instances at once | Outages, message or state loss | Rolling/graceful actions with preflight and health gates |
| Relying on PDB to promise zero-downtime rollouts | Misunderstands disruption conditions | Check rollout strategy, probes, drain, and capacity |
| Hiding Restart button via frontend RBAC only | Direct API calls remain exposed | Enforce permissions at API and execution adapter |
| Preview without revalidation | Acts on stale state | Revision/TTL and re-check before apply |
| No idempotency | Retries cause duplicate changes/restarts | Scoped idempotency + payload binding |
| Blindly retrying every provider command | Repeated side effects, unknown state | Reconcile actual state before retrying |
| Returning `SUCCEEDED` on command submission | Users falsely assume system is healthy | Verify observed state + health |
| Ignoring unknown/missing telemetry | Falsely green dashboards | Explicit Unknown state and diagnostic guidance |
| “Force” button bypassing policy on error | Opens IAM/quota bypasses | Formal exception workflow with owner/expiry/audit |
| No cooldown or conflict lock | Overlapping restarts/scales | Rate limits and operation serialization |
| Assuming every change is reversible | Data/queue side effects left unrecovered | Document rollback limits and recovery runbooks |
| Using click counts as the sole KPI | High activity without solving user problems | Verified outcomes + self-service + quality guardrails |

## 16. Roadmap for Implementing the Three Actions in an IDP

### Phase 1 — Pick Real Use Cases and Define Contracts

1. Analyze tickets/runbooks for config, scale, and restart across each golden path.
2. Choose verifiable workloads, such as stateless HTTP APIs in dev/staging.
3. Document supported scope, non-goals, permissions, and configuration limits.
4. Agree on config ownership: GitOps repository vs. managed config API.
5. Define DoDs, rollback limitations, and error taxonomy.
6. Finalize action IDs/versions and accountable support owners.

**Outcome:** three narrowly scoped, clear action definitions—without rushing production enablement.

### Phase 2 — Build Workflows and Preflights

1. Catalog/resource resolver binding service ID to real resources and environments.
2. API validation, actor/owner authorization, policy/approvals.
3. Effective diff previews with target revision, TTL, and warnings.
4. Idempotency, concurrency locks/leases, durable operation history.
5. Typed adapters for config/HPA/restart; no arbitrary commands accepted.
6. Action- and runtime-health verification, with fallbacks when verification is unavailable.

**Outcome:** developers can use the same contract across portal/CLI/API in a sandbox.

### Phase 3 — Failure Testing and Safety Review

1. Run negative tests for schemas, permissions, quotas, stale previews, and duplicate retries.
2. Test HPA conflicts, GitOps drift, and restarting during an active rollout.
3. Test worker crashes/provider timeouts and state reconciliation.
4. Test health failures and handling partial states.
5. Conduct task studies with real developers to catch confusing areas.
6. Review support/runbooks, release readiness, and data privacy.

**Outcome:** clear evidence before promoting to **Supported** for eligible environments.

### Phase 4 — Risk-Based Production Rollout and Outcome Measurement

1. Start with a small cohort and representative services with monitoring and rollback plans.
2. Enable actions per environment, role, quota, and risk tier.
3. Monitor completion, assisted actions, errors, repeat restarts, and incidents.
4. Refine error messages, docs, guardrails, and adapters.
5. Version action contracts and publish deprecations when behavior changes.
6. Only onboard stateful workloads once drain/recovery semantics are verified.

**Outcome:** a lifecycle-supported day-2 self-service product, not unmanaged scripts.

## 17. Checklist for Promoting Config/Scale/Restart to Supported

### Contracts and Permissions

- [ ] Defines user goal, target kind, action ID/version, and environment scope.
- [ ] Input schemas separate config, capacity, autoscaling, and restart.
- [ ] Keys/values are allowlisted with type/range/relationship validation.
- [ ] Secrets/IAM/network and data restores are not lumped into generic config actions.
- [ ] Catalog/resource resolver verifies service, owner, and resource ID.
- [ ] Both API and execution layers enforce permissions by actor/environment/target.
- [ ] Quota, risk tiers, approvals, and production scoping are enforced.
- [ ] Cooldowns/rate limits for restarts and conflict limits for concurrent operations exist.

### Execution Safety

- [ ] Previews include effective diffs, TTL, and revision without promising absolute outcomes.
- [ ] Submissions enforce idempotency and reject stale previews/conflicting operations.
- [ ] Desired state is written via the rightful GitOps or managed API owner.
- [ ] Retry/timeout/recovery semantics and durable operation history are implemented.
- [ ] Scaling does not conflict with HPA/KEDA or other controllers.
- [ ] Restarts enforce readiness/graceful drain/availability checks suited to the workload.
- [ ] API prohibits arbitrary commands or resource IDs outside the contract.
- [ ] Clear error codes exist and plaintext secrets never appear in logs/audits.
- [ ] Procedures exist for non-rollbackable changes or verification failures.

### Verification and Product

- [ ] DoD measures live state and health, not just provider acceptance.
- [ ] Positive, negative, concurrency, failure, and integration tests pass.
- [ ] Reference service runs end-to-end on supported runtimes/versions.
- [ ] How-to guides, troubleshooting, and runbooks match the action version.
- [ ] Support owner and escalation channel exist for partial failures.
- [ ] Tracks completion/self-service/time-to-outcome metrics, not merely clicks.
- [ ] Schedule exists for version reviews, support windows, feedback, and deprecation.

## 18. Practical Exercises and Self-Check Questions

### Exercise A — Typed Configuration Change and GitOps

The **order-api** service uses versioned configuration in Git and reads environment variables at startup. The team wants to change **ORDER_RETRY_LIMIT** from 3 to 8 in production.

Design:

1. Config schema with defaults, type/range, and downstream-aware constraints.
2. Preview of current/effective values and side-effect warnings.
3. GitOps write workflow avoiding drift, plus review conditions.
4. Rolling application strategy, health/smoke checks, and verification that processes loaded the new value.
5. How to revert configuration if impact is negative, noting what cannot be undone.
6. Three negative tests covering permissions, stale revisions, and disallowed fields.

**Passing criteria:** never edit runtime outside the source of truth; outcome verified at the application level, not just PR merge.

### Exercise B — Scaling an HPA-Managed API

Staging `inventory-api` has an HPA with `min=2, max=6`, CPU target 70%. A developer wants to **run 10 replicas immediately** before a load test.

Analyze:

- Why changing Deployment `replicas` directly may not stick when HPA is active.
- Whether to allow adjusting HPA bounds, a temporary capacity floor, or another action.
- How to check quota, metrics freshness, scheduling, readiness, and downstream systems.
- What roles idempotency and expected revisions play if two people submit concurrently.
- How to verify the new config took effect without promising throughput will always rise.
- What states and errors the operation should show if node capacity is insufficient.

### Exercise C — Restarting a Stateful Worker

A **payment-worker** consumes messages with retries and may write database transactions. Several consumers hold unacked in-flight messages. An on-call engineer suggests restarting the whole consumer group as queue lag grows.

Create a table covering:

1. Signals/evidence to inspect before deciding to restart.
2. Drain, ack, idempotency, and checkpoint/partition preconditions to check.
3. Concurrency limits on simultaneous restarts and timeouts.
4. How to avoid amplifying duplicate side effects and DLQ volume.
5. Conditions under which restart must be denied and escalated.
6. DoD and telemetry for this operation, and how it differs from an HTTP API rolling restart.

**Passing criteria:** never confuse “process restarted” with “transactions processed safely.”

### Exercise D — Building an Action API Test Matrix

For **app.config.update**, **app.capacity.adjust**, and **app.restart.rolling**, propose at least:

- Four positive tests across appropriate paths/environments.
- Six negative tests covering schema/owner/quota/policy/stale revision/duplicate requests.
- Two fault-injection tests covering workflow crashes and lost telemetry.
- How to reconcile catalog, operation history, and actual runtime state.
- Expected outcome if an operation cannot be verified due to missing signals.
- Three outcome metrics and two safety metrics to monitor post-GA.

### Exercise E — Interpreting Operational Data

In one period there were **100 valid user jobs**: 72 completed via self-service, 12 completed after manual assistance, 16 did not complete. Yet the portal reports 96 HTTP 2xx responses.

Calculate the completion rate and self-service resolution rate. Explain why 96 2xx responses do not mean 96 users achieved their outcomes. Identify what missing information is needed to decide whether to fix config validation, the HPA adapter, or the restart policy.

### Self-Check Questions

1. Why shouldn't config, scale, and restart share the same DoD?
2. How do requested, desired, effective, and verified configurations differ?
3. Why is updating a ConfigMap insufficient to prove the process loaded the new value?
4. How does a GitOps source of truth affect configuration update actions?
5. Why can an HPA overwrite a manual replica scale command?
6. Does passing quota guarantee the cluster will schedule all pods?
7. When does adding replicas worsen a database issue?
8. What preconditions does a rolling API restart need to minimize disruption?
9. Why cannot a PDB alone guarantee zero-downtime rolling restarts?
10. What drain and idempotency preconditions does a queue worker need before restarting?
11. How does an idempotency key differ from a resource revision?
12. Why must previews have a TTL and be revalidated before apply?
13. Is a provider returning 202 enough to mark `SUCCEEDED`?
14. What status should an accepted operation report when telemetry is missing?
15. How do you balance self-service with permissions, rate limits, and risk-based approvals?
16. When configuration is reverted, what side effects may persist?

**Exercise completion criteria:** clearly connect **user need → typed action → permissions and limits → preview/version → execution → evidenced outcome → recovery and accountability**, rather than merely describing technical commands.

## Conclusion

**Providing scoped configuration change, scaling, and restart operations** is a core part of the **Self-Service Operations** chapter in an Internal Developer Platform. Its value lies not in putting three buttons on a portal, but in enabling developers to **change the right state, on the right service, within the right authority, with clear risk limits and verifiable outcomes**.

Configuration updates require schemas, ownership, versioning, and runtime propagation rules; scaling requires understanding profiles, autoscalers, quotas, dependencies, and health; restarts must be scoped by workload type, availability, graceful drain, and frequency limits. **Service catalog, self-service APIs, policy engine, durable workflows, GitOps/reconcilers, and telemetry** must work together so every action is traceable and recoverable.

An IDP operates as an internal product when it does more than accept commands—it helps users understand impact, provides actionable errors, and lets them **achieve operational goals safely without out-of-contract manual admin work**.
