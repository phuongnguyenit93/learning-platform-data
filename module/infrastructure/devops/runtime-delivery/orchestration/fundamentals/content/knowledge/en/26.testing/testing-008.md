# Testing Upgrades, Partial Failures, and Version Rollbacks

## Why Test Both the Upgrade Process and Rollback Paths?

Upgrading Kubernetes or cluster components is a chain of interdependent changes. The control plane, kubelet, container runtime, node images, CNI, CSI, CoreDNS, admission webhooks, operators, and workloads can update at different times. During transitions, clusters frequently operate in mixed states: the control plane runs the new version while some nodes still run the old version; only part of the CNI agents updated; CRDs changed schemas before controllers updated; or database migrations completed while the new application failed to roll out.

Testing only the ideal "happy-path upgrade succeeded" case misses all these intermediate states. Real incidents typically happen when one step succeeds, the next fails, or orchestration commands time out while underlying operations keep running. Operators must know exactly what state the cluster is in, which parts changed, which stayed old, and how far back they can safely revert.

**Testing upgrades, partial failures, and version rollbacks** verifies three capabilities:

1. The upgrade procedure reaches the desired state under normal conditions.
2. When a component or batch fails, the system stays in a safe state and operators accurately see the blast radius.
3. Recovery succeeds via rollback, restore, or forward-fix per a verified plan, bringing data and services back to acceptable levels.

This lesson covers testing platform upgrades and workload rollouts in Kubernetes clusters. A valid test inspects Kubernetes state, application functionality, data integrity, networking, storage, and service metrics together.

## Distinguishing Upgrade, Rollback, and Recovery Testing

Related terms that are not synonymous:

| Activity | Goal | Question to Answer |
|---|---|---|
| Upgrade test | Verify the upgrade path from current to target state | Are components compatible and do workloads stay healthy after each step? |
| Partial-failure test | Verify behavior when only part of a change succeeds | Does the cluster detect skew and pause at a safe point? |
| Rollback test | Verify reverting to the prior version/configuration | Can the prior version be restored without corrupting data or dependencies? |
| Recovery test | Verify incident recovery | Do services and data return within required RTO/RPO? |
| Forward-fix test | Verify moving forward when downgrades are unsupported | Can the cluster move from a half-upgraded state to a supported state? |

Rollback is often one option in a recovery plan, yet not every recovery is a rollback. For example, Kubernetes control planes or CRD storage versions may not support downgrading; valid paths may involve fixing an add-on, completing the upgrade, or restoring via a vendor-supported procedure.

## Defining Scope and Success Criteria

Before writing test cases, specify the exact change under test:

- Current and target Kubernetes versions, plus intermediate minor versions if any.
- Cluster type: managed or self-managed, control plane topology, node counts, and failure domains.
- Current/target OS/node image, kernel, kubelet, and container runtime.
- CNI, CSI, CoreDNS, kube-proxy/dataplane, metrics server, ingress/gateway, and add-ons.
- CRDs, operators, admission webhooks, policy engines, and service mesh.
- Representative workloads: Deployments, StatefulSets, DaemonSets, Jobs, CronJobs, and GPU/local-storage workloads if present.
- External dependencies: databases, queues, object storage, identity providers, DNS, and load balancers.
- Source of desired state: Helm, Kustomize, GitOps controller, or direct pipelines.
- RTO, RPO, SLO/SLI, maintenance windows, and acceptable disruption bounds.

Success criteria must be measurable. Example:

| Area | Example Criteria |
|---|---|
| Control plane | API server healthy; controllers/scheduler active; API discovery and admission error-free |
| Node | All nodes in upgrade scope reach `Ready` at target version with no lingering unhealthy conditions |
| Workload | Ready/Available replicas match targets; zero `Pending`/`CrashLoopBackOff` Pods beyond baseline |
| Network | DNS, Pod-to-Pod, Pod-to-Service, egress, NetworkPolicies, and ingress routes function |
| Storage | PVC mount, read/write, detach/attach, snapshot/restore, and resize work per active features |
| Data | Schema/version valid; business invariants intact; zero lost or duplicated transactions outside policy |
| Service | Error rate, latency, queue lag, and saturation remain within agreed limits |
| Recovery | Rollback/forward-fix restores healthy state within RTO; data within RPO |
| Security | RBAC, admission, TLS, Secret access, and network policies remain intact post-upgrade |

Never invent thresholds after seeing results. Lock down baselines and acceptance limits before testing so degraded upgrades are never rationalized as passing.

## Establishing a Baseline Before Upgrading

A baseline is a snapshot of state and performance before changes begin. Without one, new regressions cannot be separated from preexisting bugs.

Capture at minimum:

- Kubernetes/control plane versions, node versions, OS/kernel, runtime, and node images.
- Workload image digests and rollout configurations.
- Desired, Ready, Available replicas, restart counts, and Pod distribution across nodes/zones.
- PDBs, topology spread, affinity/anti-affinity, taints/tolerations, and resource requests/limits.
- CNI/CSI/CoreDNS, `APIService`, CRD, and admission webhook status.
- DNS resolution, service connectivity, ingress/TLS, and NetworkPolicies.
- PVCs/PVs, `VolumeAttachment`s, storage latency, error rates, and snapshot status.
- Database replication lag, connection counts, transaction latency, queue depth/lag, and consumer throughput.
- Request rates, error rates, p95/p99 latency, saturation, HPA behavior, and node capacity.
- Existing events, logs, traces, and active alerts.

Baseline inspection commands:

```bash
# Cluster and nodes
kubectl config current-context
kubectl version
kubectl get nodes -o wide

# Workloads and PDBs
kubectl get deployments,statefulsets,daemonsets,jobs -A
kubectl get pods -A -o wide
kubectl get pdb -A

# Add-ons, APIs, and CRDs
kubectl get pods -n kube-system -o wide
kubectl get apiservices
kubectl get crd

# Storage
kubectl get storageclasses,pv,pvc -A
kubectl get volumeattachments

# Recent events
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Store outputs in the organization's test/evidence store with timestamps, cluster identity, and release ID. Never store Secrets or sensitive data in test logs.

## Building a Representative Test Environment

Staging should mirror traits that affect upgrades, though not necessarily at full production scale. If staging has a single node while production spans multiple zones, staging cannot fully test node drains, quorum, topology, or node replacement.

The test environment should represent:

- Control plane count and HA topology matching production when testing control plane upgrades.
- At least two nodes in node pools undergoing drain/rolling updates; multiple failure domains if production uses multi-zone.
- Same CNI/CSI, node images, runtimes, kernels, and add-ons as production.
- Representative stateless and stateful workloads, PDBs, PVCs, topology spread, and autoscalers.
- Admission policies, CRDs, operators, service mesh, and observability agents.
- Traffic or workload replay mirroring production patterns, scrubbed of sensitive data.
- Simulated or isolated test database/queue copies authorized for testing.

Never connect test workloads to production databases or queues without explicit approval and strict isolation. Rollback, migration, and fault-injection tests can mutate or delete data.

## Testing Levels

A thorough plan combines multiple testing layers:

| Level | Scope | Outcomes to Observe |
|---|---|---|
| Static/preflight | Manifests, API versions, images, CRDs, and compatibility matrices | Zero removed APIs, invalid schemas, or out-of-support versions |
| Component | Isolated tests for CNI, CSI, runtime, CoreDNS, webhooks, and operators | Components healthy and core capabilities intact |
| Integration | Workload communication over Services, DNS, storage, queues, and identity | Cross-component flows function |
| Upgrade rehearsal | Full end-to-end upgrade sequence in staging | Zero unplanned steps; transition timings and intermediate states measured |
| Resilience/fault injection | Controlled fault at a single component or node | Failures detected cleanly, blast radius contained, recovery verified |
| Rollback/recovery | Revert revision/image/node pool or execute forward-fix | Services and data meet recovery criteria |
| Performance | Measure latency, throughput, resources, and queues post-change | Within regression budget |
| Security | Verify RBAC, admission, TLS, Secrets, and policies | No unintended privileges or traffic paths opened |

Do not run smoke tests only at the end. Place component and integration checks between upgrade stages so failures localize immediately.

## Testing Compatibility and Upgrade Paths

Before executing changes, verify current versions, target versions, and mixed intermediate states during upgrades.

Scenarios to verify:

1. New control plane operating with older nodes/kubelets within supported version skew.
2. New kubelets/runtimes operating with the target control plane per compatibility matrix.
3. New CNI compatible with kernel, CRDs, and dataplane during per-node agent rollouts.
4. CSI controller, node plugins, and sidecars compatible while Pod/volume operations are in flight.
5. New operators reading/writing legacy custom resources; conversion webhooks and CRD storage versions healthy.
6. Admission webhooks, policy engines, and `APIService`s functioning as the control plane upgrades.
7. Workload manifests free of removed APIs.
8. Node autoscalers, scheduler, and cloud provider integrations still provisioning appropriate node types.

Include source version, target version, intermediate state, result, and evidence columns in the test matrix. If a vendor does not support a specific mixed-version state, never use staging to "see if it happens to work" for production—follow official upgrade guides.

## Testing Workloads After Each Step

### Deployments and Stateless Applications

Check:

- New Pods run exact expected image digests and configurations.
- Readiness, liveness, and startup probes function accurately.
- Rolling updates do not drop Available replicas below floors.
- Services/EndpointSlices expose new endpoints and retire old ones timely.
- Request success, latency, error rates, and core business paths pass.
- Image rollback to the prior revision succeeds when schemas are compatible.

Reference commands:

```bash
kubectl rollout status deployment/orders-api -n staging --timeout=5m
kubectl get deployment orders-api -n staging -o wide
kubectl get rs -n staging -l app=orders-api
kubectl get pods -n staging -l app=orders-api -o wide
kubectl get endpointslice -n staging -l kubernetes.io/service-name=orders-api
```

### StatefulSets and Stateful Applications

Check:

- Pod ordinals, stable identities, and PVCs retain exact bindings.
- Pod rescheduling does not lose or misattach volumes.
- Database replication, quorum, leader election, and failover work properly.
- Data remains readable after restarts/rollouts; checksums and business invariants hold.
- Snapshot/restore genuinely restores data within target durations.
- Schema migrations remain compatible with both previous and new app versions.

Never treat `kubectl rollout undo` as sufficient verification for stateful workloads. Rolling back a Pod template does not revert written data or committed schema migrations.

### DaemonSets and Node Agents

Verify agents run on expected nodes at target versions without breaking networking, storage, or security telemetry. For CNI/CSI/security agents, roll out to one node first, verify functionality, and only then expand.

## Testing Partial Failures

Partial failure occurs when some steps succeed while others fail or never start. Tests must deliberately create these states to prove orchestration never falsely marks a release successful or rolls back the wrong layer.

| Scenario | How to Reproduce in Test | Expected Result |
|---|---|---|
| Control plane upgraded, nodes not yet upgraded | Pause workflow after control plane step | API and workloads keep running within supported skew; node versions clearly surfaced |
| Node pool partially replaced | Pause after canary or first batch | Old and new pools coexist per matrix; scheduler places Pods properly |
| New nodes fail to provision | Cap quotas or supply invalid test pool config | Workflow halts; no more old nodes drained; capacity shortfall and reason reported |
| CNI agent rollout partially complete | Use canary/test rollout supporting rollback | Non-upgraded nodes keep networking; new agent does not break dataplane; remaining batches held |
| CSI controller upgraded while node plugin fails | Use staging driver/version with simulated fault | Existing PVCs remain untouched; attach/mount errors surfaced; new operations controlled |
| CRDs updated while new operator fails | Pause after CRD migration or deploy broken image in staging | Custom resources stay readable; controller fix or restore runbook available |
| Migration Job finishes, app rollout fails | Let migration pass then intentionally fail readiness | Pipeline blocks release success; app can roll back if schema is compatible |
| App rollout partially succeeds | Crash one new replica or fail readiness | Old replicas stay serving per strategy; stalled rollout detected |
| GitOps reconciles stale state back | Revert desired state or induce controlled drift | System converges to authoritative source; no prolonged conflicting writers |
| Collector/monitoring temporarily drops | Block telemetry in staging | Missing telemetry triggers alerts; silence is not mistaken for health |

Induce only one primary failure condition per partial-failure test. Breaking CNI, CSI, and the API server simultaneously makes it impossible to tell which test proved what behavior.

## Testing Node Failures and Draining

Node maintenance arises whenever patching OS, kernels, runtimes, and kubelets. Test both planned drains and abrupt node loss since they trigger distinct Kubernetes paths.

### Voluntary Disruption

In staging, select a node hosting representative workloads, verify PDBs and capacity, then run:

```bash
kubectl get pods -A -o wide --field-selector spec.nodeName=<node-name>
kubectl get pdb -A
kubectl cordon <node-name>
kubectl drain <node-name> --ignore-daemonsets
```

Confirm controller-managed Pods recreate elsewhere, PDBs are honored, volumes re-attach cleanly, and requests stay within error bounds. If drain blocks due to `disruptionsAllowed: 0`, record the exact blocker instead of passing `--force` to make the command finish.

### Abrupt Node Loss

Simulate node loss by powering off a test node or using controlled fault injection. Measure time to detect `NotReady`, eviction/taint actions, Pod replacement times, and impacts on StatefulSets/databases. Never arbitrarily power off a production node as a substitute for testing.

PDBs primarily govern voluntary evictions; they do not stop node crashes. For stateful workloads, test fencing, quorum, and failover behavior separately.

## Testing CNI, DNS, and Network Paths

After upgrading a CNI or dataplane, a `Running` Pod does not prove networking works. Use a test Pod in an authorized namespace to verify:

- Pod-to-Pod connectivity on the same node and across nodes.
- Pod-to-Service connectivity via ClusterIP and endpoint selection.
- DNS queries for Service FQDNs and external names.
- Egress to allowlisted dependencies.
- NetworkPolicies allowing and blocking intended flows.
- Ingress/Gateway, TLS termination, and health checks.
- MTU, packet loss, connection resets, and latency after dataplane changes.

Example:

```bash
kubectl run netcheck --rm -it -n staging \
  --image=busybox:1.36 --restart=Never -- sh

# Run inside test Pod
nslookup orders-api.staging.svc.cluster.local
wget -S -O- http://orders-api.staging.svc.cluster.local/health/ready
```

Test images and tools must be approved in the organization's registry. Avoid running privileged or `hostNetwork` test Pods unless specifically required by the test.

## Testing CSI and Persistent Data

Storage tests must cover the full lifecycle rather than stopping at PVC creation:

1. Provision a PVC using the target StorageClass.
2. Mount the volume into a Pod and write checksummed data.
3. Restart or reschedule the Pod; read back data and verify checksums.
4. Drain the node or move the Pod to another node if topology permits.
5. Test snapshot/restore if supported by the driver.
6. Test volume expansion or attach/detach for active features.
7. Verify no improper concurrent attachments or filesystem corruption occur.

Use reproducible synthetic datasets for business-like records. Never format volumes, delete PVCs, or force-detach real volumes to simulate failures. Document snapshot consistency guarantees and any required application quiescing.

## Testing Migrations and Data Compatibility

Database migrations are among the highest rollback risks. Test at least these scenarios:

- Migration completes cleanly before application rollout.
- Migration fails before committing.
- Migration fails after partial commits.
- Migration Job is deleted or its Pod restarts mid-run.
- Two releases attempt concurrent migrations.
- Migration finishes yet the new application fails to start.
- New application runs before backfill finishes.
- Old application rolls back against an expanded schema.

Prefer the expand-and-contract pattern: add backward-compatible structures, deploy code supporting both old and new schemas, backfill in batches, switch reads/writes, and drop legacy structures in a subsequent release. Rollback tests must prove the prior app version runs safely on the expanded schema.

For non-transactional migrations, verify checkpoints and safe re-entrancy. If a migration introduces irreversible side effects, define forward-fix or data-repair procedures rather than assuming `Deployment` undo restores prior data.

## Testing Rollback by Layer

There is no single cluster-wide undo command. Each layer has distinct rollback paths and constraints.

| Layer | Potential Rollback Path | What to Verify |
|---|---|---|
| Application Deployment | `kubectl rollout undo`, Git revert, or deploy prior image digest | Readiness, SLIs, schema compatibility, and running image |
| Helm/GitOps | Revert commit/values or select supported revision | Reconciler converges to right desired state without overwriting back |
| Node image | Keep old node pool or replace nodes from prior image if platform supports | Scheduling, capacity, local data, and compatibility with current control plane |
| Container runtime/kubelet | Use prior node image or vendor-supported downgrade procedure | Legacy runtime remains compatible with kubelet/control plane |
| CNI/CSI | Vendor-guided rollback or forward-fix | CRD/dataplane state and mixed versions supported |
| CRD/operator | Restore controller/CRD per upgrade guide, conversion, and stored version | Custom resources remain readable/writable with zero object loss |
| Control plane | Usually forward-fix; restore only via provider/distribution procedure | Whether downgrade is supported; impact on etcd state and workloads |
| Database/schema | Forward migration, data repair, or planned restore | RPO, consistency, post-backup transactions, and compatibility |

### Testing Deployment Rollback

```bash
# Inspect current revisions and images
kubectl rollout history deployment/orders-api -n staging
kubectl get deployment orders-api -n staging -o yaml

# Roll back to previous revision in test environment
kubectl rollout undo deployment/orders-api -n staging
kubectl rollout status deployment/orders-api -n staging --timeout=5m

# Verify Pods, image, and endpoints
kubectl get pods -n staging -l app=orders-api -o wide
kubectl get endpointslice -n staging -l kubernetes.io/service-name=orders-api
```

In GitOps setups, direct `rollout undo` commands may be overwritten by the reconciler. Rollback tests must act through the authoritative desired-state source owning the workload, typically reverting a commit or updating release references in Git.

### Testing Node Pool Rollback

With blue-green node pools, retain the old pool throughout canary verification while shifting workloads onto the new pool and validating. If errors surface, confirm the old pool remains compatible with the upgraded control plane and holds sufficient capacity before shifting workloads back. Never delete the old pool the instant new nodes reach `Ready`.

### Testing Control Plane and CRD Recovery

Never attempt control plane downgrades or CRD deletions in routine tests unless explicitly supported by the vendor. Instead, rehearse forward-fix or restore procedures in an isolated environment per official documentation, including verifying etcd snapshots and custom resource data.

## Testing RTO, RPO, and Data Recovery

RTO is the target duration to restore service; RPO is maximum acceptable data loss measured in time or data volume. Both targets must be validated with hands-on recovery drills.

Example recovery test:

1. Record incident start timestamp and data state.
2. Trigger failover or restore per runbook.
3. Measure time for databases, queues, storage, and apps to resume.
4. Confirm latest recovered data stays within RPO bounds.
5. Run invariant checks and transaction reconciliation.
6. Measure time until full business requests pass SLIs, not merely Pod `Ready`.

A `Ready` database Pod does not prove safe traffic handling. Verify leader/primary election, replication lag, quorum, connection pools, read/write tests, and consistency. For queues, inspect consumer groups, offsets/acks, and message redelivery.

## Controlled Fault Injection and Chaos Testing

Fault injection verifies error handling under strict bounds and guardrails.

Safe test faults include:

- Deleting one stateless Pod to test self-healing and endpoint updates.
- Cordoning/draining one node to test rescheduling and PDBs.
- Slowing or blocking one test dependency to test timeouts, retries, and circuit breakers.
- Stopping one service replica or worker to test continued processing.
- Capping test quotas/capacity to verify behavior when new nodes cannot provision.
- Making a test Collector or telemetry endpoint unreachable to verify telemetry-loss alerts.
- Exiting a migration Job mid-run to test tracking and retry safety.

Every experiment requires:

- Clear hypothesis and proving signals.
- Dedicated namespace, cluster, and synthetic data.
- Bounded blast radius and execution window.
- Automatic or operator-monitored abort triggers.
- Recovery plan and designated owner.
- Measurements captured before, during, and after the fault.

Never inject faults in production without approved processes, tight blast radius, stakeholder notice, and tested abort/recovery controls. Never simulate quorum loss, delete data, or block the control plane casually.

## Automating Tests in Upgrade Pipelines

Pipelines can enforce sequential gates:

```mermaid
flowchart TD
    A[Preflight and compatibility check] --> B[Backup / verify restore]
    B --> C[Upgrade staging]
    C --> D[Component and integration tests]
    D --> E[Partial failure / recovery rehearsal]
    E --> F[Canary production]
    F --> G{SLIs and health pass?}
    G -->|No| H[Stop rollout and recovery runbook]
    G -->|Yes| I[Proceed to next batch]
    I --> J[Post-upgrade verification]
    J --> K[Update inventory and close release]
```

Pipelines must distinguish:

- Successful `apply` command vs. completed rollout.
- Created migration Job vs. `Complete` migration Job.
- Provisioned node vs. `Ready` schedulable node.
- `Running` Pod vs. `Ready` traffic-serving Pod.
- Returned rollback command vs. recovered service.

Every gate requires timeouts, failure states, archived logs/evidence, and explicit next actions. Client command timeouts do not mean controllers canceled in-flight work. After a pipeline timeout, query cluster state before retrying to avoid duplicate migrations or competing releases.

## Sample Upgrade Test Matrix

| ID | Test Case | Preconditions | Expected Result |
|---|---|---|---|
| UPG-01 | Preflight version/API | Inventory and target version chosen | Supported upgrade path; deprecated APIs resolved |
| UPG-02 | Control plane upgrade | Backups and staging ready | API/control plane healthy after every stage |
| UPG-03 | Mixed node versions | Supported version skew | Workloads stay functional during transition |
| UPG-04 | Node pool rolling | PDBs/capacity met | Each batch drains and reschedules within disruption budget |
| UPG-05 | CNI upgrade | Test namespace and representative nodes | Pod networking, Services, policies, and DNS work |
| UPG-06 | CSI upgrade | Test PVC and checksummed data | Provision/mount/read/write/restore pass |
| UPG-07 | CRD/operator upgrade | CRD backup and conversion tests | Custom resources read/write and reconcile cleanly |
| UPG-08 | App rollout | Image digest and baseline locked | Available replicas and SLIs within thresholds |
| FAIL-01 | Node creation fails | Capped test quotas/capacity | Workflow halts; old nodes stop draining |
| FAIL-02 | Partial CNI rollout | Canary node | Fault detected; blocked from spreading to next batch |
| FAIL-03 | Migration succeeds, app fails | Expand-compatible schema | Prior app rolls back safely onto new schema |
| FAIL-04 | Job interrupted | Test database | Migration state clear; safe retry or controlled stop |
| RB-01 | Deployment rollback | Previous revision retained | Old Pods Ready, traffic and SLIs recover |
| RB-02 | GitOps revert | Git authoritative for desired state | Reconciler converges to reverted revision |
| RB-03 | Node pool recovery | Old pool still viable | Workloads shift back with zero data loss |
| REC-01 | Backup restore | Pre-test backup taken | Data restored within RTO/RPO and invariants pass |
| OBS-01 | Telemetry interruption | Test Collector stoppable | Telemetry gap triggers alert; avoids false green health |

Tailor the test matrix to each cluster. Not every cluster runs a service mesh, GPUs, multi-zone topologies, or in-cluster databases; mark items `N/A` with justification instead of silently skipping them.

## Rollout Stop Criteria and Recovery Decisions

Define crisp stop thresholds before starting. Examples:

- Error rate breaches error budget or agreed release limits.
- p95/p99 latency exceeds regression budget over the observation window.
- Available replicas fall below minimum floors.
- `Pending` Pods, `CrashLoopBackOff`, or `NotReady` nodes exceed allowed counts/durations.
- CNI/CSI/`APIService`/admission webhooks turn unhealthy.
- Database replication lag, queue lag, or storage errors breach thresholds.
- Signs of data loss, checksum mismatches, or broken invariants appear.

When a stop condition trips:

1. Halt expansion to subsequent batches or promotions.
2. Record release ID, versions, timestamps, and completed steps.
3. Determine blast radius and which components changed.
4. Choose pause, rollback, forward-fix, or restore per the failing layer's runbook.
5. Verify both service behavior and data after recovery actions.
6. Resume upgrading only after root cause is understood and resume criteria pass.

Do not trigger automatic rollbacks on brief single-metric blips unless threshold rules explicitly specify them. Conversely, never continue a rollout solely because Kubernetes objects report `Ready` while SLIs or business data deteriorate.

## Evidence and Test Reporting

Each test case should archive:

- ID, objective, cluster/environment, release ID, and operator.
- Source/target versions and compatibility matrix used.
- Preconditions, execution steps, and injected faults (if any).
- Timestamps, commands/outputs, events, logs, traces, and metrics.
- Actual outcome versus pass/fail criteria.
- Data impact, outage duration, and measured RTO/RPO.
- Rollback/forward-fix actions and post-recovery verification.
- Defects, owners, severities, and go/no-go decision.

Never record Secrets, tokens, PII, or sensitive payloads in evidence bundles. Use synthetic IDs and redact logs before sharing.

## Common Misconceptions

- **Passing staging upgrades is enough:** Staging may lack production topology, quotas, volumes, and traffic patterns.
- **Testing only the end state suffices:** Failures strike most often in mixed intermediate states.
- **Rollback is a single cluster-wide undo button:** Every layer has separate rollback paths and constraints.
- **Rolling back a Deployment restores the database:** Pod templates do not undo migrations or committed transactions.
- **Node `Ready` means everything works:** Still check CNI, CSI, DNS, admission, and workloads.
- **PDBs shield against every node failure:** PDBs govern voluntary evictions, not node crashes.
- **A pipeline timeout means the operation stopped:** Controllers may continue reconciling after the client times out.
- **Retrying Jobs is always safe:** Migrations require idempotency, state tracking, and locks.
- **No alerts means a healthy system:** The telemetry pipeline itself might be broken.
- **Every component can downgrade:** Control planes, CRDs, and storage states often reject downgrades.

## Self-Check Questions

- How do upgrade tests, partial-failure tests, rollback tests, and recovery tests differ?
- Why is a baseline required before starting an upgrade?
- Which metrics and states must be verified before promoting from canary to the next batch?
- When the control plane is upgraded but nodes are not yet upgraded, what conditions must be checked?
- Why must partial CNI/CSI rollouts be tested independently?
- How do PDBs protect against voluntary disruptions, and what do they fail to stop?
- Why do application rollbacks require backward-compatible database schemas?
- When a migration Job is interrupted mid-run, what must you verify before retrying?
- When should you roll back versus forward-fix?
- How do you verify RTO/RPO instead of relying solely on Pod `Ready` status?
- Why does a pipeline timeout not mean a Kubernetes operation stopped?
- What evidence must be preserved to reconstruct a failed upgrade?

Upgrade testing delivers value when it covers normal progression, partial-failure states, and recovery paths. Baselines expose regressions; compatibility testing verifies version combinations; fault injection uncovers orchestration weak spots; and rollback/recovery drills prove services and data return consistently. With explicit stop criteria, archived evidence, and rehearsed recovery runbooks per stage, operations teams keep cluster platform and application changes under tight risk control.
