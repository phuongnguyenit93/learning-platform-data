# Evaluating Specialized Strategies for StatefulSet, DaemonSet, and Job

> **Chapter:** Kubernetes Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing deployment strategies Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

## Learning Objectives

After this lesson, learners can:

1. Explain why StatefulSet, DaemonSet, and Job require deployment strategies distinct from standard Deployments.
2. Evaluate Rolling Update, Recreate, Blue-Green, and Canary in terms of identity, storage, quorum, node coverage, and run-to-completion semantics.
3. Design StatefulSet rollouts using ordinals, partitions, and readiness.
4. Roll out DaemonSets by node/ring while controlling `maxUnavailable`, `maxSurge`, and exclusive node resources.
5. Release Jobs/CronJobs by version while managing concurrency limits, retries, and idempotency.
6. Choose appropriate canary scopes: a single ordinal, a node group, a data partition, or a subset of inputs.
7. Plan rollback/forward recovery accounting for persistent data, side effects, and running tasks.
8. Use health checks, metrics, events, and rollout status to decide proceed, pause, or stop.
9. Build deployment runbooks and checklists tailored to each workload type.

## 1. Why Cannot the Same Strategy Be Applied to Every Workload?

Kubernetes provides multiple workload controllers because different applications have different lifecycles. Deployment fits stateless applications where replicas are largely interchangeable. StatefulSet, DaemonSet, and Job impose distinct constraints:

- **StatefulSet:** Pods have stable identities, ordinals, network identities, and typically dedicated persistent volumes.
- **DaemonSet:** aims to run one Pod on every eligible node; updates must account for node scope, OS, kernel, devices, and per-node resources.
- **Job:** creates Pods to finish finite work; what matters is outputs, retries, checkpoints, and whether side effects are safe on re-execution.

Consequently, "Rolling Update" does not mean the same operationally across all three. On StatefulSet, updates generally follow ordinal order while preserving identity/storage. On DaemonSet, updates sweep across nodes. On Job, there is no long-lived serving replica pool to replace gradually; you typically create a new Job per run.

| Workload | Unit to protect | Prominent rollout risks | Common strategies |
|---|---|---|---|
| StatefulSet | Pod identity, PVCs, quorum, node ordering | Quorum loss, incompatible data, volume attachment | Ordered RollingUpdate, `partition`, `OnDelete`, staged replacement |
| DaemonSet | Nodes, host resources, node coverage | Missing agents on nodes, hostPort/device conflicts, kernel incompatibility | Per-node RollingUpdate, node rings, `OnDelete` |
| Job | Single execution, inputs/outputs, side effects | Duplicate runs, partial outputs, unsafe retries | New Job per version/run ID, canary inputs, checkpoints |
| CronJob | Schedule and spawned Jobs | Overlapping runs, missed schedules, schedule changes mid-run | Versioned CronJobs, concurrency policies, controlled cutovers |

## 2. Start from Each Controller's Nature

### 2.1. Deployment: Interchangeable Stateless Replicas

Deployment manages ReplicaSets and Pods. Under RollingUpdate, Kubernetes scales up the new ReplicaSet and scales down the old ReplicaSet within `maxSurge` and `maxUnavailable`.

This model fits when:

- Replicas hold no unique identity requiring preservation.
- State lives externally or can be safely shared.
- Requests can shift freely to other Pods.
- Old and new versions can coexist during rollout.

Do not apply these assumptions to database nodes, host-level agents, or batch jobs with side effects.

### 2.2. StatefulSet: Identity and Storage Are Part of the Contract

StatefulSet creates Pods with stable ordinal names such as `db-0`, `db-1`, `db-2`. Pods may be replaced while keeping their identities; volume claims built from `volumeClaimTemplates` typically stay bound to matching ordinals.

A new `db-1` Pod can remount its matching PVC, yet that does not automatically make application data or protocols compatible with the new version.

### 2.3. DaemonSet: Per-Node Coverage

DaemonSet ensures a Pod runs on every node matching selectors, affinities, and tolerations. When new nodes join the cluster, the DaemonSet controller schedules corresponding Pods.

DaemonSet rollouts must answer:

- During update, will any nodes lose their agent?
- Is the candidate compatible with kernels, runtimes, CNI/CSI, or device plugins?
- Can two versions run concurrently on one node?
- Are there exclusive `hostPort`, `hostPath`, sockets, or hardware devices?
- If the update fails, how is coverage restored across all nodes?

### 2.4. Job: Run-to-Completion, Not Endpoint Maintenance

A Job creates Pods until desired completions succeed or failure limits hit. A Job has no traffic routing like an ordinary service.

Key considerations:

- Can work re-run without duplicating side effects?
- Are inputs partitioned?
- Are outputs published only after completion?
- Are checkpoints available for resuming?
- Are timeouts and retries bounded?
- Can the new Job run concurrently with the old Job?

## 3. Strategy Selection Map

The terms Recreate, Rolling Update, Blue-Green, and Canary describe how versions or exposure transition. They are not four identical configuration knobs across all controllers.

| Strategy | StatefulSet | DaemonSet | Job |
|---|---|---|---|
| Recreate | Planned Pod stop/replace; can impact quorum and storage | Can leave agent gaps on nodes; needs maintenance window | Stop/cancel old run and launch new Job; handle checkpoints and side effects |
| Rolling Update | Controller replaces Pods by ordinal; `partition` limits scope | Controller replaces Pods per node; tunes `maxUnavailable`/`maxSurge` | No continuous rolling update in the service sense; create new versioned Job |
| Blue-Green | Two separate StatefulSets/environments; hardest around data replication and single-writer | Two DaemonSets or node pools; prone to host resource conflicts | Two pipelines/Job versions; typically stage outputs then promote results |
| Canary | Selected ordinals or replicas updated first; manage quorum and routing | Subset of nodes/rings receives candidate first | Subset of inputs/partitions runs candidate first; compare outputs and side effects |

Key rule: pick strategies around stateful identity, node coverage, or batch outputs—not merely controller names.

## 4. StatefulSet: Rolling Update, Partition, and Identity

### 4.1. StatefulSet Preserves Identity Across Pod Replacement

Example 3-replica StatefulSet:

- `ledger-0`
- `ledger-1`
- `ledger-2`

Each Pod has a stable ordinal. If `ledger-1` is replaced, the new Pod keeps the name `ledger-1` and mounts the same PVC. A Headless Service typically provides stable network identity per Pod.

These properties suit:

- Database clusters.
- Distributed logs/brokers.
- Search clusters.
- Coordination services.
- Stateful apps with shard or replica identities.

Stable identities let the system track active nodes, yet make replacement ordering far more critical than for stateless Deployments.

### 4.2. Ordinal RollingUpdate

StatefulSet defaults to `RollingUpdate`. When the Pod template changes, the controller normally updates from highest ordinal down to lowest, waiting for each new Pod to reach Ready before moving to the next lower ordinal.

Example with 3 replicas:

1. Update `ledger-2`.
2. Wait for `ledger-2` to become Ready and meet `minReadySeconds` if configured.
3. Update `ledger-1`.
4. Wait for Ready.
5. Update `ledger-0`.

This yields an ordered rollout, though it does not inherently understand database quorum or replication health. Readiness probes can verify only what they are explicitly written to check.

### 4.3. Using `partition` to Canary a StatefulSet

`spec.updateStrategy.rollingUpdate.partition` restricts which ordinals receive updates:

- Pods with ordinal ≥ `partition` use the new revision.
- Pods with ordinal < `partition` stay on the old revision.
- Lowering `partition` gradually expands the update scope.
- Setting `partition` to 0 lets RollingUpdate update all Pods.

For 3 replicas with ordinals 0, 1, 2: setting `partition: 2` updates only `ledger-2`. After verification, lower `partition` to 1 to update `ledger-1`, then to 0.

Example manifest:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
  namespace: production
spec:
  serviceName: ledger
  replicas: 3
  podManagementPolicy: OrderedReady
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 2
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: ledger
          image: registry.example.com/ledger:v2
          ports:
            - name: peer
              containerPort: 7000
          readinessProbe:
            tcpSocket:
              port: peer
            periodSeconds: 5
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 20Gi
```

This example illustrates `partition`, identity, and PVCs; production requires application-aware readiness probes, matching storage classes, and full service/headless service definitions.

### 4.4. `partition` Is Not Weighted Traffic Routing

`partition` chooses which Pods run the new revision. It does not route 5% of requests or 5% of tenants to that Pod.

If a Service selects all Pods, the candidate ordinal receives traffic per normal endpoint distribution. To control request/tenant exposure, use a routing layer or app-level cohort logic. In database clusters, user traffic splitting per Pod may not even apply because leader/follower roles and replication protocols govern access paths.

### 4.5. `OnDelete`

`updateStrategy.type: OnDelete` updates the Pod template without automatically replacing running Pods. Old Pods update only when deleted; the StatefulSet controller then recreates them from the updated template.

`OnDelete` fits when:

- Operators or an operator controller need explicit node-by-node ordering.
- Replication/leader-election checks run manually before deleting the next Pod.
- Upgrades need per-ordinal manual procedures.
- Specialized workflows cannot be expressed by automatic RollingUpdate.

The downside is easily forgetting old Pods, leaving rollouts half-done and versions fragmented. Maintain clear inventory of updated Pods.

### 4.6. `OrderedReady` vs. `Parallel`

`podManagementPolicy` governs how StatefulSet creates/deletes Pods during scaling:

- `OrderedReady` is default, creating/deleting sequentially and waiting for readiness rules.
- `Parallel` allows creating/deleting multiple Pods concurrently during scaling.

`Parallel` does not turn all updates into parallel rollouts; RollingUpdate ordering must still be understood per StatefulSet semantics. Never enable `Parallel` just for speed if the application requires sequential quorum, leader election, or bootstrap ordering.

## 5. StatefulSet: Storage, Quorum, and Compatibility

### 5.1. PVCs Are Not Ephemeral Resources

StatefulSet Pods can be deleted and recreated while PVCs persist. PVC retention policies can control behavior upon StatefulSet deletion or scale-down; defaults normally preserve PVCs to protect data.

Verify:

- Which PVC maps to which ordinal.
- Whether the `StorageClass` supports attaching/mounting onto a new node.
- Whether volumes attach multi-node or single-node only.
- Whether snapshots/backups have verified restores.
- Whether scale-down preserves or deletes PVCs per policy.
- For Blue-Green, whether both environments are ever permitted to write the same volume.

Never assume deleting a StatefulSet deletes its data—or vice versa. Inspect PVC retention policies, PV reclaim policies, and storage provider behavior.

### 5.2. Blue-Green Is Difficult with StatefulSets Because of Data

Running a Green StatefulSet alongside Blue creates separate identities and PVCs. While helpful for testing or standing up a new cluster, data must stay synchronized.

Options:

- Snapshot/restore into Green and verify.
- Replication from Blue to Green.
- Change data capture or log shipping.
- Read-only validation before cutover.
- Single writer strictly enforced during transition.
- Cutover with checkpoints and reverse-replication capability if needed.

Never let Blue and Green write to the same PVC or act as dual leaders over one dataset unless explicitly supported by the engine. Split-brain/data corruption risks outweigh quick-rollback convenience.

### 5.3. Quorum and Update Ordering

For quorum-based systems, live voting members and replication state matter far more than Pod Ready counts.

For example, a 3-member voting cluster tolerates losing only one member under majority quorum. If two members go down together, quorum is lost. Sequential StatefulSet rollouts reduce risk, yet never replace checking membership and replication lag.

Before updating each Pod:

- Identify leader and followers.
- Check current quorum.
- Check replication lag.
- Confirm the node can rejoin using the new protocol.
- Wait for catch-up once the Pod returns.
- Proceed only when cluster health stabilizes.

PDB helps govern some voluntary disruptions via the eviction API, yet does not replace update strategies and app quorum logic. Never treat PDB as sole proof that a StatefulSet rollout is safe.

### 5.4. Schema and Protocol Compatibility

During RollingUpdate, old and new Pods run concurrently. Maintain compatibility across:

- Replication protocols.
- On-disk data formats.
- WAL/log formats.
- Snapshot formats.
- Network protocols.
- Client/driver versions.
- Schema migrations.
- Message/event schemas.

If the new version writes formats the old version cannot parse, image rollback may fail to recover the cluster. Prefer expand-then-contract:

1. Release a version able to read both old and new formats.
2. Transition writers as planned.
3. Upgrade all members.
4. Verify data and replication.
5. Drop old formats only after the rollback window ends.

## 6. StatefulSet: Handling Failures and Rollback

### 6.1. Readiness Failure Can Halt the Rollout

If the highest-ordinal Pod updates and fails to become Ready, StatefulSet stops updating lower ordinals. This limits blast radius, while leaving the rollout stalled.

Determine:

- Can the image start?
- Did the PVC attach/mount cleanly?
- Are schemas/data formats compatible?
- Are probes overly strict or pointed at the wrong port?
- Can the Pod join the cluster?
- Are quorum and network paths intact?

### 6.2. Image Rollback Does Not Guarantee Data Rollback

`kubectl rollout undo statefulset/ledger` reverts the Pod template to a previous revision, yet data written by the new version may be incompatible with old code.

Before rolling back:

- Halt further updates.
- Inspect which Pods already moved to the new revision.
- Identify which data format versions exist on disk.
- Check whether old code can read/write them.
- Choose image rollback, snapshot restore, or forward fix.
- Verify quorum and replication post-recovery.

### 6.3. StatefulSet Rollout Stuck After a Broken Revision

An important behavior to know: when a Pod updates to a broken revision and never becomes Ready, the controller halts the rollout. Reverting the Pod template back to an old revision may not automatically heal that broken Pod; you may need to delete the failing Pod so the controller recreates it using the reverted template. Execute this only per runbook after verifying PVCs and ordinals.

Inspection commands:

```text
kubectl get statefulset ledger -n production
kubectl get pods -n production -l app=ledger -o wide
kubectl rollout status statefulset/ledger -n production
kubectl rollout history statefulset/ledger -n production
```

Never delete Pods blindly as trial-and-error. Confirm ordinal, leader/follower role, volume state, and data health first.

## 7. DaemonSet: Per-Node Rollouts

### 7.1. The Unit of Deployment Is the Node

DaemonSet schedules Pods onto nodes matching selectors, affinities, and tolerations. Examples:

- Log/metrics agents.
- CNI/CSI node plugins.
- Security sensors.
- Node exporters.
- GPU/device plugins.
- Storage/network daemons.

An update can affect every node immediately. Losing agents across nodes can blind logging/metrics or disrupt networking and storage.

### 7.2. RollingUpdate

DaemonSet defaults to `RollingUpdate`. The controller replaces Pods across nodes bounded by `maxUnavailable` and `maxSurge`.

- `maxUnavailable` limits how many DaemonSet Pods can be unavailable during updates.
- `maxSurge` allows starting a new Pod before removing the old one on a node, when cluster/node resources permit.
- `maxUnavailable` typically defaults to 1 if omitted.
- `maxSurge` defaults to 0.
- Do not set both `maxUnavailable` and `maxSurge` to 0.

Verify your Kubernetes version and controller semantics before relying on DaemonSet surge behavior.

Example:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-agent
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  template:
    metadata:
      labels:
        app: node-agent
    spec:
      tolerations:
        - operator: Exists
      containers:
        - name: agent
          image: registry.example.com/node-agent:v2
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
```

Validate examples against your Kubernetes version and real node resources. If an agent binds `hostPort`, `hostPath`, Unix sockets, or exclusive devices, surge Pods on the same node may fail to schedule or collide.

### 7.3. `maxUnavailable` and `maxSurge`

Keep `maxUnavailable` small when:

- The agent is vital for observability or networking.
- Coverage must stay high across nodes.
- Updates can disrupt host-level functionality.

Use `maxSurge` when:

- Two agent versions can coexist on a node.
- CPU/memory headroom exists.
- No conflicts exist on `hostPort`, sockets, mounts, or devices.
- You want the new Pod Ready before removing the old Pod.

If a plugin permits only a single instance accessing hardware or mount paths, surge will not work. Test on a canary node pool first.

### 7.4. `OnDelete`

With `OnDelete`, template changes do not automatically replace running Pods. Operators or automation delete Pods on nodes per schedule, and the DaemonSet controller recreates them.

Use when:

- Drivers/kernel modules need per-node maintenance steps.
- Nodes need draining or inspection before/after updates.
- Hardware devices or exclusive plugins exist.
- You want explicit per-node compatibility sign-off.

The trade-off is requiring manual procedures or external automation so no nodes are missed.

## 8. DaemonSet: Canary via Node Rings

### 8.1. Why Group Nodes into Rings?

A DaemonSet can span tens to thousands of nodes. Canarying via node rings limits blast radius:

- Ring 0: a handful of test nodes.
- Ring 1: a subset of nodes in one zone/pool.
- Ring 2: the majority of nodes.
- Ring 3: the entire fleet.

Rings should sample diverse node attributes: kernel versions, architectures, instance types, zones, GPUs/accelerators, OS images, and workloads.

### 8.2. Two Ways to Implement Rings

**Method A: Node labels and separate DaemonSets**

Label a canary node group and point a candidate DaemonSet solely at nodes carrying that label. Once validated, expand selectors to subsequent rings or update matching DaemonSets.

**Method B: `OnDelete` on a single DaemonSet**

Update the template, then delete Pods sequentially on chosen nodes. The controller spawns new Pods on those nodes. This gives explicit ordering, though requiring exact inventory and automation.

Method A separates stable/candidate more cleanly while requiring care to prevent host resource contention. Method B keeps one controller, though manual rollouts scale poorly.

### 8.3. Example Node Ring via Label

Candidate DaemonSet Pods schedule only onto nodes labeled `rollout-ring=canary`:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-agent-canary
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-agent
      track: canary
  template:
    metadata:
      labels:
        app: node-agent
        track: canary
    spec:
      nodeSelector:
        rollout-ring: canary
      tolerations:
        - operator: Exists
      containers:
        - name: agent
          image: registry.example.com/node-agent:v2
```

The stable DaemonSet's selector and node placement must avoid running two competing agents on the same node if multi-instance coexistence isn't supported. Audit node ring labels carefully; adding or removing labels immediately creates or deletes Pods on nodes.

### 8.4. Promoting Between Rings

Before expanding:

- Confirm candidate Pods are Ready across all canary nodes.
- Verify agent heartbeats and telemetry ingestion.
- Measure CPU/memory overhead.
- Check for dropped logs, metric gaps, and network/storage errors.
- Confirm kernel/driver compatibility.
- Check for host resource conflicts.
- Observe across at least one relevant workload cycle.

Never inspect only DaemonSet desired/current/ready counts. A `Running` Pod does not prove the agent collects or ships data properly.

## 9. DaemonSet: Blue-Green and Rollback

### 9.1. Blue-Green Using Two DaemonSets

Blue and Green DaemonSets can run across two node pools or controlled node sets. This helps when:

- New agent versions need validation on a dedicated pool.
- Nodes can be isolated.
- Host resources support coexistence.
- Ownership of traffic/telemetry/agents can switch cleanly.

However, DaemonSets lack Service-style traffic switches like API services. Cutover may involve flipping node labels, agent endpoints, configs, routes, or shifting which node pool runs workloads.

### 9.2. Host Resource Conflicts

Two DaemonSets can contend over:

- `hostPort`.
- Unix domain sockets.
- `hostPath` files/directories.
- Device plugin registration paths.
- Kernel modules.
- eBPF attachments.
- `iptables`/`nftables` rules.
- CNI/CSI sockets or mounts.
- Process locks or singleton daemons.

If two versions cannot coexist, Blue-Green on the same node is unsafe. Use separate node pools or sequential maintenance windows.

### 9.3. Rolling Back a DaemonSet

Rollback normally entails:

1. Halting ring expansion.
2. Reverting image/template to the previous revision.
3. Waiting for the controller to replace Pods per `maxUnavailable`/`maxSurge`.
4. Confirming coverage across all eligible nodes.
5. Verifying telemetry/network/storage recovery.
6. Recording any nodes that failed to converge.

Inspection commands:

```text
kubectl get daemonset node-agent -n observability
kubectl rollout status daemonset/node-agent -n observability
kubectl rollout history daemonset/node-agent -n observability
kubectl get pods -n observability -l app=node-agent -o wide
```

For CNI/CSI or agents affecting cluster connectivity, rollback plans need out-of-band node recovery. A node that loses networking or storage may be unable to pull the reverted Pod image on its own.

## 10. Job: Deploying a Finite Run, Not a Service

### 10.1. Jobs Are Run-to-Completion

A Job represents finite work. Examples:

- Data migrations.
- Backfills.
- Reconciliation.
- Exports/imports.
- Batch scoring.
- Cleanup tasks.
- Partition computations.
- Batch notifications.

There is no concept of replacing 10% of live request-serving Pods like in a Deployment. For Jobs, Canary means processing a small slice of inputs/partitions or running a bounded trial before scaling out.

### 10.2. Create a New Versioned Job Instead of Editing Running Jobs

A Job's Pod template is generally not meant for live image updates like a Deployment. Many fields on an existing Job are immutable, with narrow exceptions depending on Kubernetes version and suspended state. The safest, most traceable approach is creating a new Job with a fresh name/version/run ID.

Example:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: invoice-reconcile-v3-run-20261201
  namespace: batch
  labels:
    app: invoice-reconcile
    version: v3
spec:
  completions: 20
  parallelism: 4
  backoffLimit: 3
  activeDeadlineSeconds: 3600
  ttlSecondsAfterFinished: 86400
  template:
    metadata:
      labels:
        app: invoice-reconcile
        version: v3
    spec:
      restartPolicy: Never
      containers:
        - name: reconcile
          image: registry.example.com/invoice-reconcile:v3
          args:
            - "--run-id=20261201"
            - "--input-prefix=s3://example/input/20261201/"
```

Names, images, buckets, and run IDs are illustrative. Production requires immutable artifact digests, least-privilege permissions, controlled output paths, and immutable input manifests.

### 10.3. `completions` and `parallelism`

- `completions` defines how many successful runs are desired.
- `parallelism` caps concurrently running Pods.
- `backoffLimit` governs retries after failures before marking the Job Failed.
- `activeDeadlineSeconds` caps total active Job duration.
- `ttlSecondsAfterFinished` enables cleanup of finished Jobs after a delay.
- Pod `restartPolicy` in Jobs is normally `Never` or `OnFailure`.

Increasing `parallelism` raises throughput while amplifying database, API, queue, and storage load. Never max out workers without respecting downstream rate limits.

### 10.4. Retries and Idempotency

Jobs can retry Pods or tasks after failures. A task may therefore re-run after having already executed partial side effects.

Design for idempotency:

- Use unique run IDs and item IDs.
- Write checkpoints after completed work units.
- Enforce unique constraints or idempotency keys.
- Track explicit `processing`/`completed` states.
- Separate staging outputs from published outputs.
- Support resuming without duplicating payments, events, or records.
- Handle worker crashes occurring after committing a side effect yet before saving a checkpoint.

Never assume Kubernetes Jobs provide exactly-once execution. Design for safe at-least-once processing at the application and data layers.

## 11. Job: Batch Canary, Blue-Green, and Recreate

### 11.1. Canary by Input or Partition

Select a small slice of data:

- One partition.
- One test tenant.
- One day of data.
- One deterministic record subset.
- One stable sample.

Run the candidate on that slice, compare outputs against baseline or the old version, and check duplicates/omissions/errors and resource usage. Expand only when checks pass.

Never run two versions against the same production input concurrently if both write production side effects without isolation. Use shadow/dry-run modes or isolated namespaces/buckets for comparison.

### 11.2. Blue-Green for Batch Processing

Blue and Green can represent two separate pipelines or Job versions:

- Blue produces official outputs.
- Green runs the candidate on samples or staging inputs.
- Green writes outputs to an isolated area.
- Compare results, checksums, row counts, and business invariants.
- Promote Green by switching manifest/output pointers or enabling publishing.
- Retain Blue artifacts and checkpoints for recovery.

Never let both publish results for the same batch without explicit deduplication and ownership controls.

### 11.3. Recreate for Jobs

For batch jobs that cannot run concurrently, Recreate means stopping the old run and launching a new run. However, stopping Pods does not reverse committed side effects.

Before replacing:

- Persist checkpoints.
- Identify already-processed items.
- Stop accepting new inputs.
- Let active workers finish or halt safely.
- Inspect partial outputs.
- Launch the new version with a resume token or audited input manifest.

### 11.4. New Jobs and Versioned Outputs

A safe pattern gives every run:

- A distinct Job name.
- A distinct Run ID.
- An image digest.
- An input manifest version.
- A staging output path.
- A checkpoint store.
- A validation report.
- A publish marker applied upon completion.

Promote outputs only after validation passes. This enables logical rollback by retaining old outputs and refusing to publish faulty candidate results.

## 12. CronJob: Schedules and Concurrency Policy

CronJob creates Jobs on a schedule. `concurrencyPolicy` governs relationships among Jobs spawned by the same CronJob:

- `Allow`: permits concurrent Jobs; this is the default.
- `Forbid`: skips creating a new Job if the previous Job is still running.
- `Replace`: replaces the currently active Job with a new Job per CronJob semantics.

This policy applies solely to Jobs created by that same CronJob; it does not coordinate across different CronJobs or manually created Jobs.

Example:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: daily-reconcile
  namespace: batch
spec:
  schedule: "0 2 * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 5400
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: reconcile
              image: registry.example.com/reconcile:v3
```

`Forbid` fits when overlapping executions of the same logic must be prevented. `Replace` risks losing progress if the old Job is mid-write; use it only with safe checkpointing/cancellation semantics. `Allow` fits only when runs are independent or data is partitioned/idempotent.

Suspending a CronJob stops new scheduled Jobs from starting while suspended; it does not terminate already-running Jobs. Updating a CronJob leaves previously spawned Jobs running with the Pod template they received at creation.

## 13. Deep Comparison by Workload

### 13.1. StatefulSet Decision Matrix

| Condition | Suggested approach | What to verify |
|---|---|---|
| Quorum-based cluster | Ordered RollingUpdate, one ordinal at a time | Quorum, leader, replication lag |
| Canary a single member | High `partition`, update highest ordinal | Is that member representative and safe? |
| Manual control required | `OnDelete` | Old/new Pod inventory |
| On-disk format change | Staged compatibility or separate migration | Data format rollback |
| Standing up a new cluster | Blue-Green via replication/snapshot | Single-writer and cutover |
| Mixed versions disallowed | Recreate/maintenance plan | Downtime, restore, quorum |

### 13.2. DaemonSet Decision Matrix

| Condition | Suggested approach | What to verify |
|---|---|---|
| Stateless node-compatible agent | RollingUpdate with small `maxUnavailable` | Coverage and heartbeats |
| Trial on a few nodes | Node ring / canary DaemonSet | Kernel/architecture mix |
| Cannot coexist on one node | `maxSurge=0` or `OnDelete` | HostPort/socket/device conflicts |
| Fast rollback needed | RollingUpdate back to old artifact | Which nodes updated |
| Upgrading CNI/CSI/kernel plugin | Node pools/rings and maintenance | Out-of-band recovery |
| Fleet-wide simultaneous swap | Only with maintenance and recovery plan | High blast radius |

### 13.3. Job Decision Matrix

| Condition | Suggested approach | What to verify |
|---|---|---|
| Small batch, idempotent side effects | New versioned Job, bounded retries | Deduplication/checkpoints |
| Large batch, partitionable | Canary partition then increase parallelism | Input ownership |
| Need to compare two outputs | Shadow/dry-run, isolated output | No duplicate production writes |
| Old Job still running | Suspend/cancel with checkpoint or wait to finish | Partial side effects |
| Risk of schedule overlap | CronJob `Forbid` | Can runs exceed schedule interval? |
| Hard-to-reverse logic change | Versioned outputs and publish gate | Validation/reconciliation |

## 14. Observability and Health Gates

### 14.1. StatefulSet

Monitor:

- Ready/Current/Updated replicas.
- `CurrentRevision` and `UpdateRevision`.
- Pod ordinals, restarts, and readiness duration.
- PVC/PV attach, mount, and storage latency.
- Quorum/member health.
- Replication lag and leader elections.
- Error rate, latency, and connection saturation.
- Data consistency, checksums, and recovery events.

Do not rely solely on `kubectl rollout status`. A StatefulSet can have all Pods Ready while a database cluster remains degraded or replication lag climbs.

### 14.2. DaemonSet

Monitor:

- `DesiredNumberScheduled`.
- `CurrentNumberScheduled`.
- `NumberReady`.
- `NumberAvailable`.
- `NumberUnavailable`.
- Pod distribution by node, zone, and node pool.
- Agent heartbeats/telemetry ingestion.
- CPU/memory overhead.
- Host resource conflicts.
- Kernel/driver errors.
- Network/storage errors.

Measure coverage against the actual target node set, not merely total cluster nodes.

### 14.3. Job and CronJob

Monitor:

- Active/Succeeded/Failed Pods.
- Job duration and completion rate.
- Retry counts and backoff.
- Input records vs. output records.
- Checkpoint age.
- Duplicate/failed item counts.
- Queue lag and dependency rate.
- Cost/resources per completed item.
- Output validation/checksums.
- CronJob schedule delays and missed runs.

Job `Complete` only indicates the controller's completion criteria were met. It does not prove output data is business-correct.

## 15. Sample Deployment Runbooks

### 15.1. StatefulSet Runbook

1. Identify members/ordinals, leader/followers, and quorum.
2. Verify backups, restore points, and PVC mappings.
3. Confirm the new app version is protocol/data-format compatible.
4. Set `partition` to update a single canary ordinal.
5. Wait for Pod Ready and cluster member health.
6. Check replication lag, data integrity, and client errors.
7. Lower `partition` incrementally to expand.
8. On error, stop promotion and choose image rollback or forward recovery based on data compatibility.
9. Contract old schemas/data formats only after the rollback window closes and separate approval passes.

### 15.2. DaemonSet Runbook

1. Divide nodes into rings by zone, OS, kernel, and hardware type.
2. Verify resource/`hostPort`/socket/device requirements.
3. Choose a canary node pool or `OnDelete`.
4. Deploy the candidate to a small ring.
5. Verify Pod Ready, heartbeats, log/metric ingestion, and host health.
6. Expand rings step-by-step.
7. Track node coverage and unavailable counts.
8. On error, stop rollout, revert the template, and confirm the old agent operates across all target nodes.
9. For CNI/CSI, keep out-of-band recovery ready in case nodes lose network/storage.

### 15.3. Job Runbook

1. Pin image digest, run ID, and input manifest.
2. Verify idempotency, checkpoints, and output isolation.
3. Run a dry-run or canary partition.
4. Compare outputs against baseline and business invariants.
5. Increase parallelism/partitions within capacity budgets.
6. Monitor retries, failed items, duplicates, and dependency load.
7. Publish outputs only after validation passes.
8. On error, halt new side effects, checkpoint, and inspect partial outputs.
9. Resume, compensate, or launch a new versioned Job per runbook; preserve old run evidence.

## 16. Common Mistakes

1. **Applying stateless Deployment assumptions to StatefulSets.** Pod identity/PVCs/quorum get ignored; plan around ordinals and data lifecycles.
2. **Canarying one StatefulSet member and calling it 5% user traffic.** `partition` only selects Pod revision; traffic routing needs separate mechanisms.
3. **Updating multiple database members simultaneously.** Risks quorum loss; verify member health and roll sequentially.
4. **Believing PVCs roll data back to older versions.** PVCs keep current data; require backups/restores or compatibility.
5. **Enabling `Parallel` to speed up StatefulSet updates.** Does not alter ordinal update semantics and can jeopardize scaling/bootstrapping; understand the policy.
6. **Forgetting old Pods under `OnDelete`.** Fleets stay on mixed revisions indefinitely; track inventory and completion gates.
7. **Letting Blue and Green write to the same volume.** Risks corruption/split-brain; enforce single-writer or supported replication.
8. **Updating DaemonSets across the whole fleet at once.** Critical agents vanish across many nodes; use small `maxUnavailable` and rings.
9. **Using `maxSurge` when agents lock exclusive `hostPort`/sockets/devices.** New Pods cannot coexist; test on canary nodes or use `OnDelete`.
10. **Watching only DaemonSet Pod Ready status.** Agents may fail to ingest telemetry or misbehave; check heartbeats and functionality.
11. **Ignoring kernel/architecture/node pools.** Candidates can fail on specific node types; build representative rings.
12. **Treating Jobs like Deployments with rolling updates.** Jobs are finite runs; spawn new versioned Jobs and manage outputs/checkpoints.
13. **Retrying Jobs without idempotency.** Side effects duplicate; enforce idempotency keys and deduplication.
14. **Running Blue and Green over the same production inputs.** Outputs or side effects duplicate; use dry-run/staging outputs.
15. **Using CronJob `Replace` without checkpoints.** Active Jobs get cut off mid-flight; build safe cancellation/resume.
16. **Assuming suspending a CronJob stops active Jobs.** Suspend only halts new scheduled Jobs; manage active Jobs separately.
17. **Raising parallelism without checking dependency capacity.** Databases/queues overload; enforce rate limits and capacity budgets.
18. **Rolling back images while ignoring created data/outputs.** Old versions may fail to read new state; check compatibility and compensation.

## 17. Pre-Deployment Checklist

| Item | StatefulSet | DaemonSet | Job/CronJob |
|---|---|---|---|
| Rollout unit | Ordinal/member | Node/ring | Run/input partition |
| Identity/state | Pod identity, PVC | Node identity, host resources | Run ID, checkpoint |
| Canary | `partition`/ordinal | Node ring | Sample/partition |
| Readiness | Member + quorum | Agent function + heartbeat | Job progress/output validation |
| Capacity | Quorum and storage | Node resources/coverage | Parallelism/dependency budget |
| Compatibility | Protocol/data format | Kernel/driver/host interface | Input/output schema |
| Rollback | Image + data recovery | Template + node recovery | Resume/compensate/new Job |
| Blue-Green | Replication/single-writer | Node pool/resource coexistence | Staging output/publish gate |
| Concurrency | Member update order | Node rollout limits | Idempotency/overlap policy |
| Evidence | Replication/integrity | Coverage/telemetry | Completion/output correctness |

Before starting, confirm:

- Immutable artifact/image digest.
- Reviewed manifests and controller strategy.
- Health gates reflecting real workload state.
- Assigned owner and on-call responder.
- Rollback or forward recovery plan.
- Capacity headroom.
- Way to inspect actual active revision per Pod/node/Job.
- Explicit pause/abort criteria.
- Appropriate backups/checkpoints/output staging.
- Audit record for promotion decisions.

## 18. Self-Check Questions

**Question 1.** Why do StatefulSet RollingUpdates typically update by ordinal?

*Answer hint:* StatefulSets preserve identity and usually attach dedicated storage per Pod. Ordering helps control member updates and readiness, while still requiring app-level quorum/replication checks.

**Question 2.** What does `partition: 2` mean on a 3-replica StatefulSet with ordinals 0, 1, 2?

*Answer hint:* Pods with ordinal ≥ 2 run the new revision; only `pod-2` updates. Lowering `partition` gradually expands how many Pods update.

**Question 3.** Does `partition` guarantee 10% of requests hit the candidate?

*Answer hint:* No. `partition` selects Pod revisions. Traffic share depends on Services, routing layers, connections, and the application.

**Question 4.** When might DaemonSet `maxSurge` be inappropriate?

*Answer hint:* When two agents cannot coexist on the same node due to `hostPort`, sockets, `hostPath`, kernel modules, or exclusive hardware devices.

**Question 5.** Why should DaemonSet Canaries be divided into node rings?

*Answer hint:* Limits blast radius and tests differences across kernels, OSes, architectures, zones, instance types, and devices before rolling fleet-wide.

**Question 6.** Why shouldn't Jobs be treated like Deployments with rolling updates?

*Answer hint:* Jobs run until finishing a finite task; they need versioned runs, input/output handling, checkpoints, retries, and idempotency rather than swapping traffic-serving Pods.

**Question 7.** How do CronJob `Forbid` and `Replace` differ?

*Answer hint:* `Forbid` skips launching a new Job while the previous one remains active; `Replace` replaces the active Job with a new one per CronJob semantics. `Replace` requires safe cancellation/checkpointing in the application.

**Question 8.** Why might rolling back a Job require compensation rather than just re-running the old image?

*Answer hint:* The prior Job may have written partial data or triggered side effects. Outputs/checkpoints must be inspected and repaired or compensated before re-running.

## Conclusion

StatefulSets require strategies protecting identity, PVCs, quorum, and compatibility; ordinal RollingUpdates with `partition` work well when mixed versions can run safely. DaemonSets require protecting per-node coverage, tuning `maxUnavailable`/`maxSurge`, node rings, and exclusive host resources. Jobs require managing each execution as an isolated unit with run IDs, inputs/outputs, retries, checkpoints, and idempotency; Canary runs on an input slice or partition rather than a percentage of request-serving Pods.

Select strategies based on workload semantics. Before promoting, validate actual health, capacity, compatibility, and side effects. When rolling back, recover associated data/host/output states rather than merely swapping images. Controllers provide reconciliation and rollout mechanics; ultimate safety rests on how applications manage state, quorum, node capabilities, and repeatable work.
