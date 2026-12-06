# Bulk Updating Shared Configurations While Containing Blast Radius

## 1. Why Can Updating Shared Configurations Cause Widespread Outages?

An **Internal Developer Platform (IDP)** helps developers self-create services, provision resources, and deploy through standardized paths. To keep workloads consistent, platforms commonly provide shared configurations such as runtime profiles, resource defaults, network policies, trust bundles, telemetry settings, deployment strategies, retry policies, autoscaling rules, and policy bundles. A small change in these configurations can impact hundreds of services, multiple clusters, or multiple tenants simultaneously.

For example, the Platform Team changes the default connection timeout from 2 seconds to 10 seconds across all HTTP workloads. Services with small connection pools hold connections open longer; retries and concurrency climb; and database connection saturation emerges. Or a new network policy blocks egress to an endpoint a group of services still relies on. The new configuration may be syntactically valid and roll out cleanly, yet production behavior degrades in unintended ways.

**A bulk configuration update is a change with a blast radius and must be managed like a release.** You must know which configuration is changing, who it applies to, who owns it, which versions are currently running, how to roll out by cohort, which signals authorize advancing, and which conditions force halting or recovery.

### Learning Outcomes

After this lesson, you will be able to:

1. Classify shared configurations and establish sources of truth.
2. Build workload, dependency, and owner inventories to estimate blast radius.
3. Design accurate selectors/cohorts with snapshot membership and exclusions.
4. Version config bundles, schemas, defaults, and references.
5. Validate, preview, and assess impact prior to applying.
6. Roll out in waves/canaries with rate limits, health gates, and stop conditions.
7. Control propagation, reloads/restarts, drift, and reconciliation.
8. Design rollbacks/roll-forwards, auditing, and emergency controls.

## 2. What Types of Shared Configurations Exist in an IDP?

Not all configs share the same semantics or rollout mechanics. Classifying them upfront helps choose the right validation and rollout strategy.

| Config group | Examples | Typical impact scope |
| --- | --- | --- |
| Runtime profile | CPU/memory defaults, probes, termination grace periods | Workloads using the profile |
| Deployment defaults | Surge, max unavailable, rollout timeouts | Deployments/controllers |
| Network | Egress allowlists, DNS, gateway routes, mesh policies | Namespaces, clusters, services |
| Identity/trust | CA bundles, issuers, audiences, workload identities | Clients/servers and workload bindings |
| Security policy | Admission rules, image verification, pod security | Create/update/runtime admission |
| Observability | Collector endpoints, sampling, log formats, metric labels | Instrumentation and telemetry pipelines |
| Resilience | Timeouts, retries, circuit breakers, concurrency | Request paths and dependencies |
| Scaling/capacity | HPA defaults, queue concurrency, node pool classes | Schedulers, providers, and downstream systems |
| Storage | Storage classes, mount options, backup policies | Stateful workloads and data |
| Feature flags | Rollout cohorts, feature behavior, kill switches | Application behavior |
| Build/template | Base image references, CI defaults, generated manifests | New projects and repository migrations |
| Provider integration | Region mappings, quota classes, adapter options | Provisioning operations |

The same field can be governed at multiple layers. For example, an app team declares a retry policy for a dependency while the platform sets a maximum retry ceiling to protect shared systems. Effective config must reflect both the requested value and enforced platform guardrails.

### Distinguish Configuration from Secrets

Secret values must be managed via a secret manager or identity provider. Configs should contain only the necessary references, versions, or bindings. Never put credentials into config bundles, diffs, audit logs, or preview outputs.

## 3. Distinguishing Global Defaults, Profiles, Tenant Overrides, and Workload Configs

A layered model helps the platform preserve shared standards while allowing legitimate variation.

| Layer | Examples | Owner | Rules |
| --- | --- | --- | --- |
| Global platform default | Default termination grace | Runtime Platform | Applies when no valid override exists |
| Capability/profile | `http-standard@4` | Runtime Platform | Versioned, tested, supported |
| Tenant/team policy | Quotas, approved regions | Platform/Tenant Ops | Scoped by tenant and governance |
| Service/workload config | Replica targets, timeouts | Service Owner | Within profile/policy bounds |
| Environment overlay | Production resource floors | Service + Platform | Controlled variation per environment |
| Emergency override | Temporary deny/allow rules | Incident/Security authority | Has owner, expiry, and audit trail |

Multiple layers should never write to the same field without explicit precedence rules. If a global default sets timeout to 5s, a profile sets 3s, the app sets 8s, and policy caps it at 6s, the system must determine the effective value deterministically and explain why.

### Effective Configuration

A config resolver can compute effective configuration from:
1. Platform defaults.
2. Pinned profile version.
3. Tenant/environment overlays.
4. Workload intent.
5. Mandatory policy constraints.

The resolver should return the final value, the source of each field, applied rules, and reasons why any override was rejected. Avoid implicit merge orders that prevent developers from explaining behavior.

## 4. Source of Truth and Ownership for Each Configuration

Before executing bulk updates, establish who holds authoritative control.

| Configuration | Suggested source of truth | Owner |
| --- | --- | --- |
| Runtime profile definition | Platform config registry/Git | Runtime Platform |
| Workload intent | Git or self-service API per team policy | Service Owner |
| Tenant quotas | Tenant registry/policy service | Platform/Tenant Ops |
| Admission policies | Policy-as-code repository | Security/Platform |
| Secret values | Secret manager | Secret owner |
| Secret references/versions | Workload spec | Service Owner |
| Network baseline | Network policy repository/controller | Network Platform |
| Feature flag state | Flag service | Application/Product Owner |
| Observed config revision | Controller/runtime inventory | Platform controller |

A configuration may be rendered in many places, yet only one authority may edit the canonical value. Generated manifests, cached portal views, and runtime projections are copies that must track their source revision.

### Never Use "Last Write Wins" as an Ownership Model

If two systems write to the same config, the newest timestamp does not prove authorization. Enforce ownership, expected revisions, approvals, and conflict detection. When conflicts occur, transition operations to `CONFLICT` or `REVIEW_REQUIRED` rather than silently overwriting.

## 5. Inventory Before Updating

You cannot contain blast radius without knowing where a configuration is used.

### Inventory Sources

- Service catalog: services, owners, criticality, environments, and dependency graphs.
- Runtime inventory: observed profile/config revisions, clusters, namespaces, and providers.
- GitOps/deployment state: declared configs and source revisions.
- Config registry: profile consumers and version pins.
- Policy engine: bindings, exemptions, and evaluation results.
- Telemetry: request paths, network destinations, feature usage.
- Job/queue inventory: worker concurrency, schedules, and retry behavior.
- Provider inventory: regions, quotas, resource classes, and capabilities.

### Consumer Inventory Record

~~~yaml
apiVersion: idp.example/v1
kind: ConfigConsumer
metadata:
  consumerRef: component:default/orders-api
spec:
  ownerRef: group:default/team-checkout
  environment: production
  clusterRef: cluster:prod-a
  configRef: http-standard
  currentVersion: "3.2.0"
  criticality: high
  dependencies:
    - resource: database/orders-primary
    - component: inventory-api
  observedAt: "2026-12-01T10:00:00Z"
~~~

This schema is illustrative. Inventory must maintain declared and observed versions separately. A workload declaring profile 3.2 while the controller still enforces 3.1 indicates drift requiring attention before the change.

### Identifying Orphan Consumers

A workload lacking a clear owner should not automatically be swept into broad cohorts. Route it to orphan review, assign an owner, or decommission it before applying risky configurations.

## 6. Estimating Blast Radius

Blast radius is more than workload count. Factor in criticality, dependency fan-out, topology, data paths, and recoverability.

### Assessment Dimensions

- **Count:** number of services, pods, tenants, clusters, and regions.
- **Criticality:** payment, identity, customer-facing, internal batch.
- **Dependency fan-out:** number of downstream services or shared dependencies.
- **Topology:** zones, clusters, providers, network segments.
- **Behavior:** reload, restart, reconnect, reschedule, or data migration.
- **Reversibility:** can config revert instantaneously or does it leave side effects?
- **Observability:** do metrics/traces break down by config revision?
- **Recovery:** rollback time, capacity, and operator availability.

### Blast Radius Matrix

| Level | Scope | Suggested rollout approach |
| --- | --- | --- |
| Low | Dev/test, single service, stateless | Direct apply after validation |
| Medium | Single team or low-criticality service group | Service canary, followed by team wave |
| High | Multiple teams, production, shared dependencies | Small canary, cluster/tenant waves, approvals |
| Critical | Identity, network baseline, security enforcement, storage | Dedicated change, staged cohorts, incident-ready rollback |

Do not rely solely on percentages. A 1% canary might encompass the entire payment service if the selector is flawed. Cohorts must be evaluated on both count and criticality.

## 7. Selectors and Cohorts Must Be Accurate and Stable

Selectors determine which workloads receive a configuration. Overly broad selectors are a leading cause of unintended rollouts.

### Properties of a Good Selector

- Based on stable identities or governed labels.
- Explicit namespaces/tenants/environments.
- Accounts for owners and criticality.
- Supports explicit include/exclude lists.
- Can preview into a concrete target list.
- Takes a snapshot/revision so membership does not shift unexpectedly between waves.
- Enforces count and region caps.
- Policy prevents selecting workloads outside authorized scope.

### Example Selector

~~~yaml
target:
  environments:
    - staging
  clusters:
    - cluster:staging-a
  labels:
    runtimeFamily: http
    profileChannel: standard
  include:
    - component:default/catalog-api
    - component:default/search-api
  exclude:
    - component:default/payment-api
  maxConsumers: 25
~~~

This selector is illustrative. In production, validate labels managed by an authoritative system so users cannot self-apply labels to bypass scope.

### Snapshot Membership

Upon change approval, freeze the list of consumer refs and inventory revision. If a new service is created later, it is not automatically injected into an active wave unless policy explicitly states so. This guarantees full visibility into exactly who the change impacted.

## 8. Do Not Target Using Uncontrolled Wildcards

Patterns like `all`, `*`, or "every namespace" easily create oversized blast radii.

### Guardrails

- Require explicit confirmation for broad selectors.
- Set `maxConsumers`, `maxClusters`, and `maxRegions`.
- Block targeting critical production without additional approval.
- Require preview prior to apply.
- Require at least one exclusion review for critical groups.
- Reject selectors referencing unmanaged labels.
- Revalidate membership right before each wave.
- Document justification whenever a selector expands beyond the snapshot.

Even if the real target is the entire fleet, still break execution into waves. "All at once" should only be used for changes proven safe, with clear propagation semantics and matching recovery capacity.

## 9. Immutable Config Bundle Versioning

Never modify the contents of an already published version. Every config bundle must have a version and digest so every consumer knows exactly what is applied.

### Bundle Metadata

- Config ID and semantic version.
- Immutable content digest.
- Schema version.
- Owner.
- Supported runtime/provider matrix.
- Defaults and constraints.
- Dependency references.
- Release notes.
- Validation evidence.
- Lifecycle/support status.

### Illustrative Manifest

~~~yaml
apiVersion: idp.example/v1
kind: ConfigBundle
metadata:
  name: http-standard
  version: 4.0.0
  ownerRef: group:default/runtime-platform
spec:
  schemaVersion: http-runtime/v3
  defaults:
    terminationGraceSeconds: 60
    requestTimeoutSeconds: 5
    maxUnavailable: 1
  constraints:
    maxRequestTimeoutSeconds: 30
    supportedWorkloads:
      - http
  compatibility:
    kubernetes: ">=1.30 <1.33"
  digest: sha256:CONFIG_BUNDLE_DIGEST
~~~

This schema is illustrative. The registry must compute digests over canonical content and reject payload edits if the version/digest is already published.

### Avoid Dynamic Aliases in Production

References like `latest` or `stable` can cause workloads to change behavior whenever the resolver updates the alias. Production should pin versions or record resolved digests in operation/release records. If using dynamic channels, require notifications, approvals, and clear promotion semantics.

## 10. Schema Evolution and Configuration Validation

Every config bundle has a schema. Changing schemas requires evaluating consumer and controller compatibility.

### Validation Layers

1. Syntax: YAML/JSON parsing.
2. Schema: types, required fields, enums, formats.
3. Semantic: ranges, units, mutually exclusive fields.
4. Policy: security, tenancy, regions, quotas.
5. Capability: does the provider/runtime support the field?
6. Dependency: do referenced configs and version constraints exist?
7. Behavior: representative workload tests.

### Validation Example

~~~yaml
requestTimeoutSeconds: 5
retry:
  maxAttempts: 2
  backoffSeconds: 1
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
~~~

Validation must verify that combined timeout/retry durations do not exceed downstream deadlines, resources fit within quotas, and units are valid. A schema-valid config can still cause retry storms or spike costs.

### Unknown Fields

Strict controllers reject new fields from producers; permissive controllers silently ignore them. The contract must state the behavior explicitly. For fields affecting security or behavior, failing closed and returning a reason code is better than silently ignoring.

## 11. Defaults Are Part of the Contract

Changing defaults alters behavior without leaving any diff in consumer repositories.

Examples:
- Increasing default replicas from 2 to 3 raises capacity/cost.
- Increasing default retries from 1 to 5 increases downstream load.
- Changing default ingress exposure from internal to public creates security impact.
- Reducing default termination grace periods can drop in-flight requests/jobs.

### Managing Defaults

- Version defaults alongside profiles.
- Display old and new values in diffs.
- Record effective values and their sources.
- Never silently change defaults for pinned production workloads.
- Create migration plans for defaults with breaking behavior changes.
- Test workloads relying on implicit values.
- Provide explicit opt-ins or version bumps when necessary.

## 12. Secret and Certificate References in Config Rollouts

Secret rotation carries different semantics from pure configuration because a new version can break client/server authentication.

### Principles

- Config bundles hold only secret references/versions, never secret values.
- Provision new secrets/certificates before switching consumers.
- Support overlapping old/new trust when safe.
- Transition by cohort and monitor auth failures.
- Ensure processes can reload/reconnect.
- Revoke old secrets after confirming consumers have switched.
- For compromises, Security may require immediate revocation, accepting controlled disruption.

### Never Log Secrets in Diffs/Audits

Previews should show only that a reference changed from version A to B, without revealing credentials. Audits store the actor, secret reference, operation ID, and timestamp—never the secret payload.

## 13. Dry-Run and Impact Preview Before Apply

Bulk changes must produce a reviewable plan prior to execution.

### What Previews Should Display

- Current and target config versions/digests.
- Selector and snapshot membership.
- Workload counts by owner, environment, cluster, and criticality.
- Include/exclude lists and unresolved consumers.
- Field-level diffs and effective values.
- Policy/capability validation results.
- Restart/reload requirements.
- Expected resource/cost impacts.
- Dependencies and downstream risks.
- Wave plan, rate limits, and duration estimates.
- Rollback support and known limitations.

### Example Diff

~~~text
http-standard@3.2.0 -> http-standard@4.0.0

terminationGraceSeconds: 30 -> 60
requestTimeoutSeconds: 10 -> 5
maxUnavailable: 2 -> 1
retry.maxAttempts: 3 -> 2

Affected consumers: 42
Production: 18
Staging: 12
Development: 12
Requires restart: 18
Dynamic reload: 24
Blocked by policy: 0
Unknown owner: 0
~~~

Figures are illustrative. Previews must record the inventory revision and timestamp when data was fetched. If membership shifts prior to apply, the plan must be revalidated.

## 14. Risk Reviews and Approvals by Blast Radius

Approvals should match risk and ownership.

| Change | Suggested approval |
| --- | --- |
| Dev-only config, single-service scope | Service Owner |
| Team-wide profile update | Team Owner + Platform Owner |
| Multi-team production config | Platform Change Owner + affected service representatives |
| Network/identity/security baseline | Domain Platform + Security |
| Secret/certificate rotation | Identity/Security Owner |
| Global default change | Platform Product Owner + risk approver |
| Emergency enforcement | Incident/Security authority |

Reviewers must inspect diffs, target lists, exclusions, test evidence, rollout plans, stop conditions, and recovery options. An approve button does not replace impact verification.

### Separation of Duties

The config author does not necessarily approve production rollouts. For critical changes, separate author, approver, and executor, or explicitly document emergency authority.

## 15. Wave-Based Rollouts Instead of Updating Everything at Once

Waves break the fleet into manageable cohorts. Each wave begins only after the previous wave clears health gates.

~~~mermaid
flowchart TD
    A[Build immutable config bundle] --> B[Validate and preview]
    B --> C[Approve target snapshot]
    C --> D[Wave 0: sandbox]
    D --> E[Wave 1: internal canary]
    E --> F{Health gates pass?}
    F -->|Yes| G[Wave 2: low-risk production]
    F -->|No| H[Pause and investigate]
    G --> I{Health gates pass?}
    I -->|Yes| J[Wave 3: critical cohorts]
    I -->|No| H
    J --> K[Verify fleet convergence]
    K --> L[Close change]
~~~

### Example Wave Plan

| Wave | Cohort | Goal |
| --- | --- | --- |
| 0 | Sandbox/synthetic workloads | Verify schema, controller, and basic behavior |
| 1 | Internal services, low traffic | Observe propagation and reload behavior |
| 2 | One team/cluster or 5% of workloads | Confirm bounded production impact |
| 3 | Next teams/regions | Expand based on dependencies and capacity |
| 4 | Critical services | Only after evidence and owner sign-off pass |

There is no fixed wave percentage. On a small cluster, select 1–2 specific services. On large fleets, segment by zone, tenant, or provider. Cohorts must be small enough to recover within the error budget.

## 16. Canaries Must Represent Failure Modes

Canaries are not arbitrary workloads. Pick services representing all patterns in which the configuration is used.

### Canary Selection

- One stateless HTTP service.
- One queue-consuming worker.
- One service holding long-lived connections.
- One workload with critical database/service dependencies.
- One service using custom overrides.
- One workload in another provider/region if semantics differ.

Do not pack the entire canary into a single team or node pool if testing topology differences. Conversely, avoid overly critical services until recovery plans are verified.

### Canary Success Criteria

- Observed config revision matches target.
- Readiness and restart behavior stay healthy.
- Errors/latency remain within thresholds.
- Dependency saturation does not spike abnormally.
- Queue lag/job completions remain normal.
- Policies/auth/network incur no unexpected denials.
- Cost/resource usage stays within bounds.
- Owners confirm business behavior.

## 17. Rate Limits and Concurrency to Prevent Thundering Herds

A config update can trigger hundreds of controllers to reconcile, pods to restart, clients to reconnect, or caches to refresh simultaneously.

### Propagation Limits

- Max operations per minute.
- Max concurrent workloads.
- Max restarts per cluster/zone.
- Delay/jitter across consumers.
- Per-provider API rate limits.
- Queue backpressure.
- Retries with exponential backoff and jitter.
- Circuit breakers when error rates climb.
- Capacity headroom for surge.

### Example Rollout Budget

~~~yaml
rollout:
  maxConcurrentConsumers: 5
  maxRestartsPerCluster: 2
  minDelayBetweenWavesSeconds: 300
  maxOperationsPerMinute: 20
  pauseOnErrorRatePercent: 2
  pauseOnUnknownStatus: true
~~~

Parameters are illustrative; calculate based on real capacity and SLOs. Never allow automated retries to override an operator-set pause state.

## 18. Propagation and Consistency Models

Once a config is published, workloads do not receive it simultaneously. Define clear propagation semantics.

### Statuses

- `PUBLISHED`: bundle accepted by the registry.
- `RESOLVED`: target config resolved for a consumer.
- `APPLYING`: controller actively applying.
- `OBSERVED`: runtime/provider reflects target revision.
- `VERIFIED`: health gates and postconditions passed.
- `BLOCKED`: policy/capability/dependency blocks applying.
- `DRIFTED`: observed state diverges from desired state beyond the allowed convergence window.
- `FAILED`: apply failed and requires recovery.

### Desired vs. Observed Config

The portal must not report "updated" immediately when the API accepts a request. Separate desired revision, observed revision, and last successful verification. A controller may write desired state before the provider finishes applying it.

### Eventual Consistency

If a config controller reconciles periodically, document the convergence SLO. For security revocations, slow eventual consistency may be unacceptable; provide a faster enforcement path. For description/tag metadata, several minutes of propagation delay may be acceptable.

## 19. Dynamic Reload or Restart?

Some configs can reload without restarting; others require restarts or full rollouts.

| Change type | Typical apply method | Risks |
| --- | --- | --- |
| Log level | Dynamic reload | Sudden spike in telemetry volume |
| Feature flag | Poll/stream update | Divergent cohort behavior |
| CA trust bundle | Reload trust store/reconnect | Existing connections retain old trust |
| Connection pool | Recreate pool | Connection spike |
| Environment variable | Process restart | Downtime and surge |
| Runtime resource request | Pod replacement/reschedule | Capacity shortage |
| Network policy | Data plane reconcile | Connection resets / blocked traffic |
| Storage mount option | May require remount/recreate | I/O disruption |
| Admission policy | Immediate enforcement on create/update | Deployments denied |

### Decisions Must Be Declared in the Config Schema

Every field should document:
- Dynamic vs. restart-required.
- Atomicity semantics.
- Propagation target.
- Maximum convergence time.
- Whether old and new values can coexist.
- Post-apply health checks.
- Rollback behavior.

Never assume a file update on disk means the running process has loaded the new values.

## 20. Atomic Config Updates and Safe Reloads

Applications reading a config file mid-write can observe partial contents.

### Safe Pattern

1. Render new config to a temporary file.
2. Validate syntax/semantics.
3. Set proper permissions/ownership.
4. Flush/fsync if durability is required.
5. Perform atomic rename/symlink switch.
6. Notify process to reload.
7. Process parses the entire config into memory.
8. Swap active config only if parsing and validation succeed.
9. Emit observed revision.
10. On failure, retain old config and report reason.

### Process Reload

Applications should support:
- Validate-before-activate.
- Atomic in-memory swap.
- Request draining if pools/clients must recycle.
- Metrics/logs reporting the active config digest.
- Fallback to previous config if reload fails.
- Never expose secrets in error messages.

Controllers need to know which revision the application actually activated, not merely that a file on disk holds the new revision.

## 21. Restart Strategies and Disruption Budgets

When configs require restarts, rollouts must respect capacity and availability.

### Checks

- Replicas and topology spread.
- PodDisruptionBudgets / availability budgets.
- Startup/readiness/liveness behavior.
- Surge capacity and node headroom.
- Long-running request/worker draining.
- Stateful leaders/quorums.
- Connection pool warm-up.
- Autoscaler behavior.
- Zone/region failure domains.

### Stateful Workloads

Never restart multiple replicas concurrently if quorum is at risk. Use ordered rollouts and verify replication/leader health between steps. For workers, stop intake, drain in-flight work, and ack/nack per contract. For scheduled jobs, avoid launching duplicate runs during rollout.

## 22. Health Gates and Stop Conditions

Rollout controllers must know when to stop. Thresholds must be defined beforehand—never relaxed mid-rollout after errors appear just to push forward.

### Health Signals

- Error rate by service/revision/config digest.
- p95/p99 latency.
- CPU/memory/thread/connection saturation.
- Restarts/OOMs/CrashLoops.
- Readiness failures and time-to-ready.
- Queue lag, retries, DLQs, and job deadlines.
- DNS/network/TLS/auth failures.
- Database/provider saturation.
- Policy denies and admission errors.
- Business transaction success.
- Config convergence and drift.
- Telemetry freshness.

### Stop Conditions

- Error budget burn exceeds threshold.
- Canary health unknown/stale.
- Abnormal spike in restart counts.
- Dependency saturation exceeds limits.
- Observed config revision fails to converge within deadline.
- Policy denies exceed baseline.
- Data/business invariants fail.
- Sustained provider rate limits or API errors.
- Owner/on-call fails to confirm critical cohorts.

When health signals disappear, transition to `UNKNOWN`/`PAUSED`—never treat missing data as pass.

## 23. Rollback and Roll-Forward for Configs

Config rollback is safe only when the old config remains valid with current code, runtimes, and data.

### Recovery Matrix

| Scenario | Recovery |
| --- | --- |
| New config not yet applied | Cancel operation, keep current revision |
| Partial cohort applied | Pause, roll back successful cohorts if compatible |
| Dynamic reload causes errors | Restore previous bundle, verify active digest |
| Restart rollout causes outage | Halt wave, restore capacity, roll back by cohort |
| Schema changed incompatibly | Roll forward or migrate code/config; do not just revert files |
| Old secret already revoked | Never restore compromised secrets; issue new credentials |
| New policy creates security exposure | Apply emergency policy fix, preserve audit |
| Network rule breaks connectivity | Recover via controlled management plane / break-glass path |

### Rollback Plan

- Previous immutable config digest.
- Target consumer snapshot.
- Which cohorts already changed.
- Whether old config works with current app versions.
- Provider/runtime compatibility.
- Revert rate and concurrency limits.
- Stop conditions and decision owner.
- Verification and post-recovery observation.

Never rely on a mutable `previous` alias. Store the exact immutable digest.

## 24. Rollbacks Can Leave Side Effects

Some config updates cannot be reversed merely by restoring an old file:
- Higher retries may have generated duplicate requests.
- Network policies may have dropped connections and triggered client retries.
- Secret rotations may have revoked old credentials.
- Storage policies may have moved data.
- Autoscaling changes may have launched or terminated nodes.
- Enabled feature flags may have triggered business side effects.

You therefore need compensation or reconciliation for side effects. Rollback restores configuration/behavior; it does not automatically undo transactions, emails, payments, or provisioned resources.

## 25. Drift Detection and Reconciliation

Post-rollout, workloads can drift from desired configs due to manual changes, controller errors, provider mutations, or stale caches.

### Drift Types

- **Declared drift:** Git differs from registry.
- **Desired drift:** workload spec differs from target config.
- **Observed drift:** runtime/provider does not reflect desired revision.
- **Policy drift:** effective config no longer complies with policy.
- **Version drift:** consumer uses a config version outside the support matrix.

### Reconciliation

- Detect drift and classify severity.
- Determine the source of truth.
- Never overwrite unrecorded emergency manual mitigations automatically.
- Create remediation operations with owners.
- Reapply or quarantine per policy.
- Record reasons, revisions, and observed evidence.
- Update the catalog upon convergence.

### Never Auto-Heal Blindly

If an operator intentionally tweaks a config to mitigate an incident, aggressive auto-reconciliation can immediately overwrite the fix. Support freezes/holds or temporary overrides with expirations, owners, and audit logs.

## 26. Config Updates in GitOps and Controller Reconciliation

GitOps stores desired state in Git while controllers reconcile clusters. Config rollouts must correlate commits, bundle digests, and observed state.

### Workflow

1. PR updates a config bundle or workload reference.
2. CI validates schema, policy, and compatibility.
3. Review diff and impact preview.
4. Merge creates an immutable revision.
5. Controller picks up desired revision.
6. Rollout engine applies by cohort.
7. Controller records observed revision/conditions.
8. Health gates confirm.
9. Catalog displays convergence and drift.

### Avoiding Reconcile Loops

If a controller writes generated defaults back to Git or another controller keeps editing the same field, the system can oscillate. Define field ownership clearly using managed fields/field managers or explicit merge policies. Never give two controllers write authority over the same field.

## 27. Broad-Scope Policy and Network Config Changes

Policy and network config updates can affect admission or live traffic immediately upon reconciliation.

### Policy Bundles

- Audit/report before enforcement.
- Measure affected workloads.
- Provide reason codes and remediation.
- Canary enforcement.
- Monitor deny rates and exceptions.
- Enforce by tenant/cluster cohort.
- Maintain emergency rollback/roll-forward options.

### Network Policies

- Inventory egress/ingress flows.
- Check DNS, service discovery, and external endpoints.
- Run connectivity tests.
- Apply in sandbox and canary namespaces.
- Monitor dropped packets, DNS errors, and connection failures.
- Preserve management/break-glass access per policy.
- Never remove old allow rules before new traffic paths are verified.

### Never Use Allow-All as a Default Rollback

An overly permissive policy might stop an outage while opening security holes. Recovery requires narrow, reviewed rules or scoped, time-bound temporary exceptions.

## 28. Feature Flags and Shared Behavior Rollouts

Feature flags enable rolling out new behavior without altering the entire config/runtime simultaneously.

### When to Use Flags

- Behavior can toggle independently.
- Targets can select by tenant/cohort.
- Canarying business behavior is needed.
- A kill switch must mitigate impact rapidly.
- Old and new behaviors safely coexist.

### Flag Governance

- Owner, purpose, and change ID.
- Default state.
- Allowed environments/cohorts.
- Expiry/removal date.
- Metrics and alerts.
- Authorization boundaries.
- Dependencies/data migrations.
- Kill-switch semantics.

Flags never replace authorization, network policies, or security enforcement. If a flag controls side-effecting behavior, ensure idempotency and compensation.

## 29. API and Operation Model for Bulk Config Rollouts

An IDP should model bulk updates as operations with explicit plans, target snapshots, and state.

### Illustrative API

~~~text
POST /v1/config-changes
GET  /v1/config-changes/{changeId}
POST /v1/config-changes/{changeId}/preview
POST /v1/config-changes/{changeId}/validate
POST /v1/config-changes/{changeId}/approve
POST /v1/config-changes/{changeId}/apply
POST /v1/config-changes/{changeId}/pause
POST /v1/config-changes/{changeId}/resume
POST /v1/config-changes/{changeId}/rollback
GET  /v1/config-changes/{changeId}/consumers
~~~

### Operation Contract

- Idempotency key.
- Expected config digest/revision.
- Immutable consumer snapshot.
- Authorization and approvers.
- Dry-run report.
- Wave schedule and rate limits.
- State transitions and progress.
- Pause/resume/cancel semantics.
- Health gate definitions.
- Rollback target digest.
- Audit/evidence references.

HTTP 202 confirms only request receipt. Clients must track every wave until `VERIFIED` or terminal failure. Partial success must be represented explicitly rather than returning a single boolean success flag.

## 30. Auditing and Change Records

Every bulk config change must be traceable across who changed what, where, when, and with what evidence.

### Illustrative Change Record

~~~yaml
apiVersion: idp.example/v1
kind: ConfigChange
metadata:
  changeId: http-profile-rollout-2026-12
  ownerRef: group:default/runtime-platform
spec:
  sourceDigest: sha256:OLD_CONFIG_DIGEST
  targetDigest: sha256:NEW_CONFIG_DIGEST
  selectorSnapshot: inventory-revision-882
  strategy: progressive-waves
  waves:
    - name: sandbox
      maxConsumers: 5
    - name: production-canary
      maxConsumers: 3
    - name: production-general
      maxConsumers: 20
  healthGateRef: runtime-config-gates
  rollbackDigest: sha256:OLD_CONFIG_DIGEST
status:
  phase: VERIFIED
  observedConsumers: 28
  failedConsumers: 0
~~~

This schema is illustrative. Status must be updated by the orchestrator/controller with evidence; never accept `VERIFIED` directly from a caller.

### Audit Fields

- Actor/requester/approver/executor.
- Change ID and rationale.
- Old/new config digests.
- Target selector and membership snapshot.
- Validation/approval evidence.
- Per-consumer operation IDs.
- Wave timestamps.
- Observed revisions and health results.
- Rollbacks/overrides/exceptions.
- Final outcome and post-change review.

## 31. Observability by Config Revision and Cohort

Dashboards showing only service-level aggregates can hide issues within a single cohort or config version.

### Useful Dimensions

- Service/environment/tenant/cluster/region.
- Config ID/version/digest.
- Desired/observed revisions.
- Wave/cohort.
- Apply method: reload/restart/reconcile.
- Operation state/reason code.
- Application release ID.
- Dependency class.

Do not place raw secrets, customer IDs, or arbitrary high-cardinality labels into metrics. Use access-controlled logs/traces for operation details.

### Metrics

- Consumers targeted/applied/verified/blocked/failed.
- Config convergence latency.
- Per-wave success/error rate.
- Restart and forced termination counts.
- Readiness and time-to-ready.
- Error rate/latency by config digest.
- Dependency saturation and queue lag.
- Policy/network deny rates.
- Drift counts/age.
- Rollback duration and success.
- Manual override/exception counts.
- Developer support tickets and toil.

### Alerting

Alert when:
- Canary gates fail.
- Config fails to converge within SLO.
- Drift persists.
- Consumers with unknown owners appear in production scope.
- Rollout exceeds rate/capacity budgets.
- Telemetry goes stale or lacks cohort dimensions.
- Rollback cannot complete.

## 32. Emergency Updates and Freeze Controls

Sometimes configurations must change urgently: blocking a malicious endpoint, revoking trust, throttling concurrency when downstream nears collapse, or disabling a feature causing data loss.

### Emergency Workflow

1. Incident/Security authority defines the target and minimal scope.
2. Record an emergency change ID and owner.
3. Preview targets and affected consumers if time allows.
4. Pick an enforcement path that is fast enough yet audited.
5. Apply to priority cohorts by risk.
6. Monitor health/security signals.
7. Pause/freeze related rollouts to avoid config conflicts.
8. Verify observed state and business impact.
9. Replace emergency overrides with reviewed standard configs.
10. Conduct post-incident review and retire overrides.

### Freeze Controls

- Freeze config changes per service/cluster/tenant.
- Keep emergency paths narrowly permissioned.
- Never block necessary security revocations.
- Record override owners, reasons, and expiries.
- Auto-alert when overrides approach expiration.
- Reconcile once freezes are lifted.

Freezes must never become a way to dodge remediation indefinitely.

## 33. Case Study: Updating a Runtime Profile Across 500 Workloads

**Context:** Runtime Platform wants to replace `http-standard@3.2` with `http-standard@4.0`. The new version lowers request timeouts, adjusts retry defaults, and increases termination grace periods. There are 500 workloads across 4 clusters and 12 teams, including 40 production-critical workloads.

### Step 1 — Inventory

Catalog and runtime inventory identify 500 consumers, owners, criticality, clusters, dependencies, and observed digests. Eight workloads lack owners and three show drift from declared profiles. These are routed to pre-rollout review.

### Step 2 — Version and Diff

Platform publishes an immutable bundle 4.0. The diff shows:
- Request timeout drops from 10s to 5s.
- Retry max attempts drop from 3 to 2.
- Termination grace rises from 30s to 60s.

The team evaluates downstream impact and checks capacity for pod restarts.

### Step 3 — Preview and Approval

The selector snapshot captures 492 workloads with valid owners and observed state. The 8 orphan workloads are excluded. Production-critical workloads receive explicit approval. Preview estimates 160 workloads require restarts while the rest support dynamic reload.

### Step 4 — Canary

Wave 0 runs in sandbox. Wave 1 selects 5 internal services representing HTTP, workers, long-lived connections, and database dependencies. Telemetry monitors latency, retries, database connections, restarts, readiness, and business success.

### Step 5 — Progressive Waves

- Wave 2: 20 staging workloads.
- Wave 3: 30 low-criticality production workloads on cluster A.
- Wave 4: subsequent teams/clusters.
- Wave 5: 40 critical workloads with owner sign-offs and dedicated rollout windows.

Concurrency limits and inter-wave delays prevent restart storms. Every wave clears health gates before advancing.

### Step 6 — Handling Failures

One service sees rising timeout errors because its downstream needs more than 5s; rollout halts for that cohort. The Service Owner tunes the app-specific timeout within policy limits and re-runs validation. Unrelated workloads proceed through approved waves.

### Step 7 — Verification

Controllers confirm observed digest 4.0 across all 492 consumers. The 8 orphan workloads get owner resolution plans. Dashboards do not just report "bundle published"—they distinguish verified, blocked, and pending consumers. Post recovery window, profile 3.2 is blocked for new deployments and retired per lifecycle policy.

## 34. Anti-Patterns When Bulk Updating Configurations

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Applying global wildcards immediately | Uncontrolled blast radius | Selector snapshots and progressive waves |
| Counting workloads only | Ignores criticality/dependencies | Blast radius matrix |
| Using `latest` alias in production | Config changes without release records | Pin versions/digests |
| Editing published bundles | Non-reproducible state | Immutable versions |
| Validating YAML syntax only | Behavior can still break | Semantic/policy/capability tests |
| Skipping target list previews | Hits unintended tenants/services | Dry-runs and explicit exclusions |
| Restarting everything simultaneously | Capacity/reconnect storms | Rate limits, jitter, disruption budgets |
| Treating file updates as process reloads | Misleading dashboards | Active digests / observed statuses |
| Auto-reconciling over incident mitigations | Reverts emergency fixes | Freezes / time-bound temporary overrides |
| Rolling back aliases instead of digests | Unclear which config was restored | Immutable rollback targets |
| Bundling unrelated changes | Hard to isolate root causes | Separate changes with dependency links |
| Ignoring drift | Long-term workload divergence | Reconciliation and owners |
| Ignoring secret rotation semantics | Authentication outages | Overlap, staged switching, revocation |
| Missing stop conditions | Rollout continues despite bad telemetry | Predefined health gates |
| Reporting one overall success status | Masks partial failures | Per-wave / per-consumer status |

## 35. Shared Configuration Update Checklist

### Pre-Change

- [ ] Identify config type, source of truth, and owner.
- [ ] Publish immutable target version/digest.
- [ ] Inventory consumers, dependencies, criticality, and observed state.
- [ ] Build selectors with includes/excludes and snapshot membership.
- [ ] Assess blast radius across count, topology, behavior, and recovery.
- [ ] Validate schema, semantics, policies, and provider capabilities.
- [ ] Generate dry-run diffs, impact previews, and cost estimates.
- [ ] Define approvers, wave plan, rate limits, and health gates.
- [ ] Define rollback digest and side-effect compensation.

### During Rollout

- [ ] Revalidate cohorts before each wave.
- [ ] Apply sandbox/internal canaries before production.
- [ ] Bound concurrent operations/restarts.
- [ ] Monitor desired and observed revisions.
- [ ] Measure error/latency/dependency/business metrics by cohort.
- [ ] Pause when gates fail or telemetry is unknown.
- [ ] Record per-consumer states, reasons, and operation IDs.
- [ ] Never let automated retries bypass pause/freeze states.

### Post-Rollout

- [ ] Verify convergence and active config digests.
- [ ] Resolve blocked/failed/orphan consumers.
- [ ] Check drift and manual overrides.
- [ ] Update service catalog and release records.
- [ ] Monitor SLOs throughout the recovery window.
- [ ] Retire old configs per deprecation policy.
- [ ] Revoke temporary permissions/overrides.
- [ ] Record post-change review and lessons.

### Self-Check Questions

1. Why must a bulk config update be managed like a release?
2. How do global defaults, runtime profiles, and workload overrides differ?
3. What factors make blast radius larger than consumer count alone?
4. Why do selectors need snapshot membership and explicit exclusions?
5. Why should production pin config digests rather than using a `latest` alias?
6. In what ways can a schema-valid config still cause behavioral failures?
7. How do you prevent restart storms when many workloads receive a new config simultaneously?
8. Distinguish `PUBLISHED`, `APPLYING`, `OBSERVED`, and `VERIFIED`.
9. When is dynamic reload appropriate versus requiring a restart?
10. Why does rolling back a config not automatically undo side effects?
11. How can auto-reconciliation cause harm during an incident?
12. What evidence authorizes advancing to the next wave?

**Conclusion:** Safely bulk updating shared configurations requires controlling both content and scope of impact. An IDP needs clear sources of truth and ownership, immutable config bundles, consumer inventories, snapshotted selectors, dry-runs, risk-based approvals, wave rollouts, rate limits, health gates, observed-state verification, and recovery plans. Post-rollout, continue detecting drift, governing time-bound overrides, and retiring old configs only after consumers converge. When every change has an explicit target, owner, digest, cohort, and stop condition, the platform can standardize configurations across large fleets while keeping blast radius observable and recoverable.
