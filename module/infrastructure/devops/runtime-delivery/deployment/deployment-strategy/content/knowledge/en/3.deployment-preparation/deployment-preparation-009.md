# Building a Pre-Deployment Checklist and Storing Verification Evidence

## 1. Objective: Release Only When Readiness Is Proven

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or cloud platforms. Before executing any strategy, the operations team needs a checklist clear enough to answer three questions:

1. **Have we prepared the exact right thing to release?** Correct source code, image, configuration, manifests, environment, and dependencies.
2. **Can we detect and contain an incident?** Health checks, metrics, logs, traces, stop thresholds, accountable owners, and a rollback path.
3. **Is there verifiable evidence supporting the decision?** Test results, state snapshots, command logs, version identifiers, timestamps, data sources, and named sign-offs.

A pre-deployment checklist is not a rubber-stamp form to check off mechanically. Every item must tie to acceptance criteria and verifiable evidence. If a mandatory condition fails, the proper decision is to postpone or narrow the release scope until the risk is addressed.

After this lesson, you can create a change record for a release, check application and platform readiness, select preflight steps tailored to Recreate/Rolling Update/Blue-Green/Canary, gather evidence safely, and make an evidence-based Go/No-Go decision.

## 2. Principles for Storing Deployment Evidence

Good evidence tells a reviewer **what was checked, where, when, with which version, what the result was, and who verified it**. A screenshot missing a timestamp or cluster identifier may be insufficient to prove a deployment precondition.

Apply these principles:

- **Traceable:** link evidence to release ID, commit, image digest, environment, namespace, change ticket, and operator.
- **Timestamped:** record timestamps in UTC or with explicit timezone offsets, especially for metrics, logs, backups, and test runs.
- **Sourced:** record the tool/command, pipeline job, dashboard, test system, or cloud source that produced the output.
- **Clear outcomes:** PASS/FAIL/BLOCKED, exit codes, expected thresholds, and observed values; never merely write "checked."
- **Re-verifiable:** preserve original files or links to storage with appropriate access and retention. Do not keep only screenshots when machine-readable logs or reports exist.
- **No secret leaks:** never record tokens, passwords, private keys, Secret values, cookies, PII, or sensitive payloads in logs/screenshots. Redact before sharing and restrict access using proper permissions.
- **Tamper-evident:** keep original artifacts in version control or audited storage; if annotations are needed, create separate commentary while leaving originals intact.
- **Sufficient context:** record environment, cluster/context, namespace, region/zone, tool versions, and query scope. An aggregate metric omitting release filters can mask regressions in the new version.

Not every item needs a screenshot. CI outputs, JSON test reports, deployment logs, image digests, metric queries, and change approval records are usually easier to trace and compare. Screenshots suit cases proving UI state or configurations lacking better structured export.

## 3. Creating a Release Record Before Checking

First, generate a unique identifier for the release—for example, `checkout-2026-11-30.2`. All checklists and evidence must reference this same identifier to avoid mixing results across two releases.

| Field | Required Information | Example |
| --- | --- | --- |
| Release ID | Unique identifier for the release | `checkout-2026-11-30.2` |
| Service | Service name and functional scope | `checkout-api` |
| Environment | Dev, staging, production; cluster, region, and namespace | `prod-ap-southeast-1 / checkout` |
| Source code | Repository and immutable commit SHA | `a1b2c3d4...` |
| Artifact | Image/container digest or package checksum | `registry.example.com/checkout@sha256:...` |
| Configuration | Manifest version, Helm chart, or IaC config | `chart 3.8.1`, commit `...` |
| Strategy | Recreate, Rolling Update, Blue-Green, or Canary | `Tenant-based Canary` |
| Timing | Planned window, start and end timestamps | ISO 8601 with timezone |
| Ownership | Release owner, observer, and stop authority | Designated team / on-call shift |
| Changes | Change summary, ticket, risks, and dependencies | API, schema, cache, queue |
| Rollback | Previous revision/image, trigger criteria, and runbook | `checkout:v41`, linked runbook |

Example header of a change record in YAML:

```yaml
release:
  id: checkout-2026-11-30.2
  service: checkout-api
  environment: production
  cluster: prod-ap-southeast-1
  namespace: checkout
  source_commit: a1b2c3d4e5f6
  image: registry.example.com/checkout@sha256:REPLACE_WITH_REAL_DIGEST
  deployment_strategy: canary
  change_ticket: CHG-12345
  owner: checkout-on-call
  planned_window: "2026-11-30T14:00:00+07:00"
  rollback_revision: checkout-v41
```

Values above are illustrative only. In real use, substitute confirmed digests, commits, tickets, and schedules. Prefer immutable image digests over mutable tags like `latest`, since tags can be repointed to different content.

## 4. General Pre-Deployment Checklist for Every Release

### 4.1. Defining Scope and Risk Level

- [ ] Describe changes in terms of user-facing behavior and affected technical components.
- [ ] List related APIs, databases, caches, queues/events, workers, CronJobs, mobile/web clients, and external systems.
- [ ] Determine whether changes break contracts, alter access permissions, process personal data, alter schemas, or create irreversible side effects.
- [ ] Classify failure blast radius: single endpoint, cohort, tenant, entire service, or shared data.
- [ ] Define maximum acceptable downtime, relevant SLOs/SLAs, and maintenance window if applicable.
- [ ] Document assumptions, residual risks, deferral criteria, and Go/No-Go authority.

**Evidence to store:** change ticket, diff summary, dependency diagram, list of affected components, and owner-signed risk assessment.

### 4.2. Verifying Source Code and Artifacts

- [ ] Target commit was reviewed and merged according to team workflow.
- [ ] Build/test pipeline ran on the exact commit and succeeded.
- [ ] Unit, integration, contract, and end-to-end tests relevant to the change passed.
- [ ] Image/package sourced from a trusted registry or artifact store; digest/checksum matches build output.
- [ ] Dependencies, base images, and artifacts passed mandatory security checks; residual findings remediated or risk-accepted per policy.
- [ ] SBOM, signatures, or provenance stored if required by organizational policy.
- [ ] Tags/releases pinned; no reliance on overwritable tags.

**Evidence to store:** commit SHA, pipeline/job URL, test reports, image digest, scan reports, SBOM/provenance, and signature verification results if applicable. Never write just "green pipeline"; link directly to the exact job.

### 4.3. Checking Environment, Permissions, and Configuration

- [ ] Confirmed target cloud account, subscription/project, cluster, region, namespace, and context.
- [ ] Confirmed operator or service account holds required permissions under least privilege.
- [ ] Confirmed quotas, policies, admission controllers, network policies, and guardrails will not block the new workload.
- [ ] Reconciled ConfigMaps, environment variables, runtime flags, dependency endpoints, and feature flags against the target environment.
- [ ] Verified Secrets exist and are referenced accurately; tested safely without printing secret values to logs.
- [ ] Checked certificates, DNS, TLS, firewalls, service discovery, IAM/identities, and external service access.
- [ ] Prepared a plan if configuration or Secrets must change concurrently with the image.

**Evidence to store:** confirmed context/region, permission check outputs, redacted configuration diffs, certificate status, and dependency connectivity checks. Never store Secret contents.

### 4.4. Checking Platform Health and Capacity

- [ ] Nodes/VMs are Ready; no resource exhaustion or regional incidents threaten the release schedule.
- [ ] CPU, memory, ephemeral storage, networking, IPs, quotas, and autoscalers have headroom for rollout.
- [ ] Pod requests/limits reflect real usage; new Pods won't stall Pending due to missing resources or bad node selectors/taints/tolerations.
- [ ] Checked current replicas, ready endpoints, Pod restarts, abnormal events, and concurrent rollouts.
- [ ] Checked PVCs, storage classes, capacity, and mountability for stateful workloads.
- [ ] Checked database connection pools, cache capacity, queue throughput, and external service rate limits under elevated load.
- [ ] Verified autoscaling works under expected load with sufficient scale-out lead time.
- [ ] Assessed impact of concurrent node drains, cluster maintenance, or infrastructure changes.

**Evidence to store:** snapshots of `kubectl get nodes/pods`, `kubectl top`, quotas/limits, relevant events, capacity dashboards, and dependency health at preflight time.

Note: PodDisruptionBudgets (PDBs) help govern voluntary disruptions such as evictions during node maintenance. Do not assume PDBs guarantee availability during a Deployment Rolling Update; unavailable Pods during rollout are controlled by `maxUnavailable` and `maxSurge`. Verify both mechanisms for their intended purposes.

### 4.5. Checking Health Checks and Pod Lifecycle

- [ ] Startup probe allows enough time for initialization under real load and dependency latency.
- [ ] Readiness probe succeeds only when the Pod can genuinely accept and process requests.
- [ ] Liveness probe detects hung applications without triggering cascading restarts over brief downstream slowdowns.
- [ ] Probes use exact paths/ports/protocols with appropriate timeouts, periods, and thresholds.
- [ ] Application handles SIGTERM, `preStop`, and `terminationGracePeriodSeconds` matched to in-flight request durations.
- [ ] Service/Ingress/Gateway routes only to eligible endpoints; session affinity and long-lived connections checked.
- [ ] Tested slow-starting Pods, probe failures, and graceful draining of old Pods.

**Evidence to store:** probe configuration, smoke test outputs, Ready statuses, startup times, restart events, and endpoint checks. Pod Ready is an infrastructure signal, not a substitute for business testing.

### 4.6. Checking Data and Dependency Compatibility

- [ ] New version reads existing data cleanly, including legacy rows, null/default values, and unbackfilled records.
- [ ] Old version can read data written by the new version during overlap or post-rollback, if rollback to old code is planned.
- [ ] Old clients still call new APIs under committed contracts; checked enums, required fields, error codes, and response semantics.
- [ ] Queue producers/consumers share compatible event schemas; retries, duplicates, idempotency, and dead-letter handling verified.
- [ ] Cache keys/serializers, sessions/tokens, jobs, and CronJobs remain safe for running versions.
- [ ] Migrations reviewed for runtime duration, locking, storage growth, backward compatibility, and recovery.
- [ ] Backups or snapshots match RPO/RTO; restore verified via approved workflow.
- [ ] External side effects (payments, emails, webhooks) and reconciliation/compensation paths identified.

**Evidence to store:** migration plan, schema/contract tests, restore test results, backfill reports, consumer checks, and v1/v2 compatibility matrix. Never treat existence of a backup file as sufficient proof; confirm backups are complete, consistent, and restorable.

For schema changes, prefer **Expand → Migrate → Contract**: expand schema so old code keeps running; deploy code supporting both formats and run controlled backfills; drop old fields only once no runtimes/clients/jobs or rollback needs depend on them. Avoid destructive migrations simultaneous with traffic shifts without a tested recovery plan.

### 4.7. Preparing Observability and Stop Conditions

- [ ] Dashboards filter by service, environment, version/release, route, and cohort/tenant where needed.
- [ ] Logs and traces include release ID or version; system clocks synchronized for event correlation.
- [ ] Pre-release baselines recorded for error rate, p95/p99 latency, throughput, saturation, and business metrics.
- [ ] Concrete alert/stop thresholds defined from SLOs and normal variance.
- [ ] Sufficient traffic volume and observation duration planned; avoid drawing conclusions from tiny samples.
- [ ] Shared resources monitored: database, cache, queue, workers, external APIs, and cluster.
- [ ] Dashboard watchers, internal coordination channel, and pause/rollback authorities assigned.

**Evidence to store:** dashboard links with release filters, baseline snapshots, metric queries, alert rules, and documented stop thresholds. Screenshots must show time ranges and active filters.

### 4.8. Preparing Rollback and Recovery

- [ ] Exact image digest, manifest/chart revision, and configuration of the prior stable release identified.
- [ ] Confirmed old artifact still exists and pulls cleanly from registry.
- [ ] Rollback runbook specifies operators, commands/actions, trigger criteria, expected duration, and verification steps.
- [ ] Determined whether workload can roll back independently of schema or requires forward-fix/data restore.
- [ ] Mechanism ready to revert traffic to old version, disable feature flags, or halt Canary.
- [ ] Accounted for queue backlogs, emitted events, active jobs, caches, sessions, and external side effects.
- [ ] Backup/restore plan and authorized operator available if needed; never blindly restore a database if doing so wipes valid new writes.
- [ ] Rollback completion criteria cover business and data health, not just Pod Ready.

**Evidence to store:** runbook link, previous revision, rollback drill results, backup/restore evidence, measured recovery duration, and list of side effects requiring reconciliation.

## 5. Strategy-Specific Checklists

Section 4 applies to every release. Add the checks below based on the chosen strategy.

### 5.1. Recreate

Recreate terminates old workloads before starting new ones. It is simple and requires minimal parallel capacity, but explicitly accepts a service interruption.

- [ ] Expected downtime measured in an equivalent environment and within approved limits.
- [ ] Maintenance window, affected user groups, and operational notices confirmed per process.
- [ ] Clients configured with appropriate timeouts/retries; queues or buffers hold incoming work during downtime if needed.
- [ ] No in-flight writes or critical jobs require completion before stopping the old version.
- [ ] New version has sufficient capacity to start; startup and cache warm-up durations accounted for.
- [ ] Old image/config preserved and restart procedure tested.
- [ ] Data migrations will not prevent the old version from restarting on rollback.

**Strategy-specific evidence:** stop/start duration drill results, endpoint disappearance/reappearance timestamps, post-startup smoke tests, and old-version restoration plan.

### 5.2. Rolling Update

Rolling Update replaces Pods incrementally. It suits well-compatible changes capable of concurrent execution while needing less extra capacity than Blue-Green.

- [ ] Replica count, `maxSurge`, and `maxUnavailable` align with SLOs and real capacity.
- [ ] Cluster has headroom for maximum surge Pods; quotas and autoscalers won't block scheduling.
- [ ] v1 and v2 can concurrently read/write databases, caches, queues, sessions, and dependent APIs.
- [ ] Readiness probes reliably ensure new Pods receive traffic only when ready.
- [ ] Old Pod shutdown/draining allows sufficient time for in-flight requests.
- [ ] Rollout can be paused or stopped on bad metrics; rollback revision known.
- [ ] Error rates and latency tracked separately per version so aggregate metrics don't mask v2 errors.

**Strategy-specific evidence:** strategy manifest, surge capacity calculations, v1/v2 compatibility test results, ReplicaSet/Pod rollout statuses, and previous rollout history.

For example, with 5 replicas, `maxSurge: 1` lets the controller create at most one Pod above desired replicas during rollout; `maxUnavailable: 0` aims to keep all desired Pods available per rollout policy. Neither guarantees zero downtime if nodes fail, probes misreport, dependencies break, or the application drops connections improperly.

### 5.3. Blue-Green

Blue is the live serving environment; Green is provisioned alongside and validated before cutover. Benefits include a clean traffic-switch point and fast reversion to Blue while Blue remains healthy.

- [ ] Capacity exists to sustain Blue and Green simultaneously, including quotas, nodes, IPs, DB connections, and cost.
- [ ] Green matches production across configuration, policies, dependencies, and required data; differences documented.
- [ ] Smoke tests and business checks executed against Green without inadvertently generating unintended production transactions.
- [ ] Cutover rules for Service, Gateway, Ingress, load balancer, or DNS verified.
- [ ] DNS propagation, connection draining, sticky sessions, WebSockets, and in-flight requests accounted for.
- [ ] Blue retained long enough without config drift invalidating rollback.
- [ ] Schema and data written by Green remain compatible with Blue if switchback is needed.
- [ ] Criteria to switch to Green, criteria to revert to Blue, and authorized operators defined.

**Strategy-specific evidence:** Blue/Green parity report, Green smoke test results, pre/post routing configs, backend endpoint checks, cutover rehearsal results, and proof Blue remains ready.

### 5.4. Canary

Canary routes a percentage of traffic or a defined cohort to the new version and ramps up while signals stay within bounds. This requires intentional routing and granular observability.

- [ ] Routing layer genuinely supports weighted routing or segmentation by header, cookie, user, tenant, or region.
- [ ] Actual traffic share and sticky session/retry behavior verified; never infer traffic percentage from Pod counts.
- [ ] Initial cohort clearly defined with a fast path to exclude or revert to stable.
- [ ] Ramp steps, observation windows, minimum request counts, and stop thresholds defined per step.
- [ ] Dashboards and alerts isolate v1/v2, cohorts, and business metrics.
- [ ] Side effects on databases, caches, queues, and external services assessed; small traffic does not automatically bound data side effects.
- [ ] Fast action available to drop v2 weight to 0 or remove the Canary cohort.
- [ ] Delayed-defect detection checked for batch jobs, queue consumers, cache TTLs, or webhooks.

**Strategy-specific evidence:** applied routing configs, live request counts per version/cohort, ramp milestones, dashboards across each observation window, and signed proceed/halt decisions.

Kubernetes note: default Deployments and Services do not provide general weighted HTTP routing between two Deployments. Percentage-based Canary requires specific Ingress controllers, Gateway API implementations, service meshes, or cloud load balancers. Record the exact routing component name/version and configuration used.

## 6. Kubernetes Preflight: Checks Before Changing Anything

The commands below illustrate evidence gathering. Substitute namespaces, workload names, and manifest paths per your lab. Verify context first and execute under an appropriately scoped account. Read-only status checks do not replace release approval workflows.

```bash
# Confirm target cluster/context and namespace.
kubectl config current-context
kubectl get namespace

# Inspect workloads, Pods, nodes, and current rollout state.
kubectl -n checkout get deployments,statefulsets,daemonsets
kubectl -n checkout get pods -o wide
kubectl get nodes -o wide
kubectl -n checkout rollout history deployment/checkout-api

# Check resources and relevant limits.
kubectl top nodes
kubectl -n checkout top pods
kubectl -n checkout get resourcequotas,limitranges,poddisruptionbudgets

# Check Services and endpoints capable of receiving traffic.
kubectl -n checkout get services
kubectl -n checkout get endpointslices

# Inspect recent events and Deployment status.
kubectl -n checkout get events --sort-by=.metadata.creationTimestamp
kubectl -n checkout describe deployment checkout-api

# Verify required permissions without altering resources.
kubectl auth can-i get deployments -n checkout
kubectl auth can-i patch deployments -n checkout
```

Store outputs in the release record per organizational policy. If exporting YAML/JSON as evidence, inspect contents before saving since some resources or annotations may hold sensitive data. Never export Secret values. When proving a Secret exists, save only check status and redacted reference names per policy.

### 6.1. Validating Manifests Before Applying

Use server-side dry-run to ask the API server to validate manifests without persisting changes:

```bash
# Validate manifests against API server; dry-run persists nothing.
kubectl apply --dry-run=server -f ./k8s/

# Preview expected diffs between manifests and cluster state.
kubectl diff --server-side -f ./k8s/
```

`kubectl diff` may return exit code `1` when differences exist; distinguish "diff found" from execution errors. Dry-run does not prove the application works, does not test business flows, and does not replace testing in a production-like environment. Save the manifest commit, dry-run/diff output, timestamp, and context used.

### 6.2. Checking Resources and Rollout Behavior

Reconcile Pod `resources.requests` and `resources.limits` against real usage. For Rolling Update, compute maximum concurrent Pods using `replicas` and `maxSurge`; for Blue-Green, account for both environments; for Canary, add new workloads and routing/telemetry overhead. Check namespace quotas, node capacity, autoscalers, and database connection limits. Never look at average CPU alone: memory, ephemeral storage, IPs, connection pools, or cloud quotas can become bottlenecks.

For a Deployment, review:

```yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
```

This is an example rollout policy, not a universal optimal default. With `maxSurge: 1`, the cluster needs capacity for an extra Pod while old Pods remain. With `maxUnavailable: 0`, the rollout can wait indefinitely if new Pods fail to become Ready; monitor Pending/NotReady causes and set pipeline timeouts appropriately.

## 7. Reusable Evidence Storage Structure

Create a directory or record per release using an agreed team structure. Example:

```text
evidence/
  checkout-2026-11-30.2/
    00-release-record.yml
    01-change-and-risk-review.md
    02-ci-test-report.json
    03-image-digest-and-scan.txt
    04-config-diff-redacted.txt
    05-cluster-preflight.txt
    06-capacity-and-health.png
    07-data-compatibility.md
    08-observability-baseline.md
    09-rollback-plan.md
    10-go-no-go.md
```

Filenames are suggestions. Organizations may use ticketing systems, CI artifact stores, object storage, or change management tools instead of directories. What matters is that every link stays accessible with proper permissions and retention.

Each check should have a record following a template:

| Field | Example |
| --- | --- |
| Check ID | `PRE-HEALTH-04` |
| Description | All current replicas ready |
| Environment | `production / cluster-a / checkout` |
| Timestamp | `2026-11-30T07:00:00Z` |
| Operator/tool | `release-bot` or responsible person |
| Pass condition | `readyReplicas = desiredReplicas` |
| Result | `PASS` |
| Observed value | `4/4 Ready` |
| Evidence source | Link to log/pipeline/dashboard |
| Notes | Zero abnormal restarts during selected window |

Never record PASS without supporting data. If unable to check, record `BLOCKED` with reason and assigned owner; if unmet, record `FAIL` and remediation actions. Never flip FAIL to PASS simply because a remediation ticket was opened.

### 7.1. Example Checklist Results Table

| ID | Condition | Result | Evidence | Sign-Off |
| --- | --- | --- | --- | --- |
| PRE-ART-01 | Image digest matches approved pipeline build | PASS | Artifact registry + pipeline job | Release owner |
| PRE-TEST-02 | Contract tests with old clients pass | PASS | Test report URL | QA/Dev |
| PRE-CAP-03 | Capacity sufficient for max surge | PASS | Capacity dashboard + quotas | Platform on-call |
| PRE-DATA-04 | v1 reads data written by v2 | BLOCKED | Missing new-enum test | Service owner |
| PRE-OBS-05 | Dashboard separates errors by release | PASS | Dashboard URL | On-call |
| PRE-RB-06 | Workload and data rollback rehearsed | FAIL | Runbook exists, no restore test | Database owner |

In this example, the decision is **No-Go** because the data check is BLOCKED and data rollback hasn't been rehearsed. Evidence pinpoints the exact items to complete before re-evaluating.

## 8. Making the Go/No-Go Decision

Before starting, the release owner reviews the checklist, residual risks, and evidence. Apply the following rules:

<table>
  <thead>
    <tr><th>Status</th><th>Meaning</th><th>Action</th></tr>
  </thead>
  <tbody>
    <tr><td>PASS</td><td>Condition met with verifiable evidence</td><td>Allow advancing to the next step within approved scope</td></tr>
    <tr><td>FAIL</td><td>Condition unmet</td><td>Remediate and re-check; do not release if mandatory</td></tr>
    <tr><td>BLOCKED</td><td>Missing permissions, data, or dependency to verify</td><td>Clear blocker or request policy exception approval</td></tr>
    <tr><td>N/A</td><td>Condition not applicable with explanation</td><td>Document rationale; never use N/A to skip a difficult check</td></tr>
  </tbody>
</table>

**Go** only when all mandatory conditions PASS or have properly authorized, time-bound exceptions with mitigations. **No-Go** when critical defects remain, rollback paths are missing, data compatibility is unproven, observability is insufficient, or capacity is lacking. Any risk acceptance must be documented with its approver and exact scope.

Minimal decision flow diagram:

```mermaid
flowchart TD
    A[Lock release ID and scope] --> B[Run preflight checklist]
    B --> C{Any mandatory condition FAIL or BLOCKED?}
    C -->|Yes| D[No-Go: record blockers and owners]
    D --> E[Remediate and collect fresh evidence]
    E --> B
    C -->|No| F{Remaining exceptions approved?}
    F -->|Not yet| D
    F -->|Approved or none| G[Go: record sign-off and timestamp]
    G --> H[Execute release per runbook]
    H --> I[Monitor, store evidence, and verify post-deploy]
```

## 9. Post-Deployment: Closing the Evidence Loop

Pre-deployment checklists must connect directly to post-deployment verification. Upon release completion:

- [ ] Record the actual deployed image digest, commit, revision, and configuration.
- [ ] Confirm desired/ready/available replicas, Pods, Services, EndpointSlices, and load balancer backends.
- [ ] Run smoke tests and verify critical business flows.
- [ ] Compare error rate, latency, throughput, and saturation against baseline, filtered specifically for the new release.
- [ ] Check databases, caches, queues, workers, event backlogs, and delayed tasks.
- [ ] Confirm traffic shifted to exact target percentages/cohorts or cut over to the right environment.
- [ ] Log incidents, pause/continue/rollback decisions, and decision makers.
- [ ] Once stable, record completion timestamp, observation-end criteria, and sign-off.
- [ ] Delete old environments or drop compatibility mechanisms only once rollback need expires and no dependent clients/jobs remain.

For Canary, save results at each traffic increment. For Blue-Green, save cutover time and when Blue is retained/deleted. For Rolling Update, save revision and final status. For Recreate, save downtime duration and service restoration timestamp. If a rollback occurs, open a separate incident record linked to the original release and preserve before, during, and after evidence.

## 10. Hands-On Lab: Preparing the Checkout Release on Kubernetes

You own releasing `checkout-api` v2. The service runs 4 replicas in namespace `checkout`, using PostgreSQL, Redis, and a payment-processing queue. v2 adds an `EXPRESS` delivery method enum value, changes cart cache structure, and may alter request processing latency. Old mobile clients remain active for two months. The cluster has spare capacity for at most 2 additional application Pods during peak hours. The Gateway supports weighted routing; dashboards filter by release.

Prepare the pre-deployment package:

1. Create a release record with commit, image digest, environment, strategy, owner, and rollback revision.
2. List dependencies and highlight components affected beyond the v2 traffic slice.
3. Check quotas/capacity; compute max Pods in Rolling Update with `maxSurge: 1` and `maxSurge: 2`; assess Blue-Green capacity.
4. Check contracts with old clients, v1's ability to read the `EXPRESS` enum, cache keys/serializers, and event consumers.
5. Write checklists for health probes, routing, dashboards, baselines, stop thresholds, and observation windows.
6. Plan rollback for workload, database, cache, and events; specify which actions cannot automatically reverse.
7. Gather preflight outputs, test reports, routing configs, restore test results, and runbooks into the evidence folder.
8. Issue a Go/No-Go decision grounded in results rather than assumptions.

A sound candidate strategy is cohort- or weight-based Canary after proving v1/old clients are compatible with the new data and events. Gateway support and per-release dashboards are enablers; they do not replace cache/database testing. If v1 cannot read the new enum or cache format, finish compatibility changes before opening Canary traffic. If restore/rollback remains untested, mark BLOCKED/No-Go per system criticality.

### Completion Criteria

- [ ] Release record traces to an immutable commit and image digest.
- [ ] General and strategy-specific checklists have explicit pass criteria.
- [ ] Every critical check carries result, timestamp, evidence source, and sign-off.
- [ ] No Secret values or sensitive data appear in shared records.
- [ ] Evidence exists for capacity, health checks, routing, observability, and data compatibility.
- [ ] Rollback covers both workload and data/event consequences with runbooks and appropriate drill evidence.
- [ ] Go/No-Go decision clearly explains blockers and residual risks.

A release is ready when the team can prove the artifact is accurate, the environment has capacity, new and old versions remain compatible as needed, health signals are observable, traffic is controllable, and the recovery plan is verified. Checklists paired with evidence turn those conditions into clear, handoff-ready, and auditable decisions.
