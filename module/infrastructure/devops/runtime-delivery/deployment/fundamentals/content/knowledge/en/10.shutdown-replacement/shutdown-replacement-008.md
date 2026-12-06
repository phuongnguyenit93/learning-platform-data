# Replacement Ordering to Avoid Losing All Serving Replicas

## 1. Why does replacement ordering determine availability?

When upgrading applications, replacing servers, restarting processes, or swapping nodes in a cluster, operations teams often need to stop old replicas and bring new replicas online. Stopping too many replicas at once can leave the service without enough capacity to handle requests, lose quorum, or cause a complete outage.

**Replacement sequence** is the coordinated order of withdrawing a replica from service, stopping it, creating or starting the replacement, verifying the new state, and only then moving to the next replica. The goal is to maintain enough healthy replicas throughout the process, keep them distributed across failure domains, and preserve processing capacity to meet load.

A replica is only considered ready after finishing initialization, passing readiness checks, and proving able to handle the traffic routed to it. A running process or powered-on server alone does not prove the service can still serve traffic.

For example, an API has five replicas. Stopping all five to update and then starting them again causes downtime. Replacing one replica at a time, waiting for the replacement to pass readiness before moving to the next, allows the remaining four replicas to keep serving. However, one-by-one replacement is only safe if the remaining four replicas have enough capacity, do not share an impaired failure domain, and do not rely on a shared dependency that is unavailable.

Replacement ordering must answer these questions:

- What is the minimum number of ready replicas the service must maintain?
- How many replicas can be unavailable concurrently?
- Are there enough resources to create new replicas before stopping old ones?
- Which replica should be chosen first to avoid concentrating risk in one zone or host?
- When must new requests stop arriving and in-flight requests be waited on?
- What criteria prove a replacement is healthy enough to proceed?
- If a step fails, where must replacement halt and in what sequence should recovery happen?

## 2. Defining the availability budget before replacement

Before choosing an order, determine the service's minimum availability level. Start with the count of currently healthy replicas, minimum replicas required, and replicas planned to be withdrawn in a wave.

Let:

- `H` be the number of currently healthy and ready replicas.
- `M` be the minimum number of replicas needed to meet serving policy.
- `B` be the number of replicas planned to be temporarily unavailable simultaneously.

The basic condition is:

\[
H - B \ge M
\]

The simple arithmetic limit on concurrent unavailable replicas is:

\[
B_{\text{safe}} \le H - M
\]

This is merely a replica count limit. It does not yet account for load capacity, fault domain placement, shared dependencies, or quorum. If remaining replicas must absorb traffic from withdrawn replicas, CPU, RAM, connection pools, and downstream limits must also suffice.

For example, a service has 6 healthy replicas and requires at least 4 ready replicas. By count alone, at most 2 replicas can be down at once. Yet if each remaining replica can only handle 20% of peak load, keeping 4 replicas may still lack capacity. Operational policies should set `M` based on both replica count and serving capacity, not process count alone.

### Determining minimum healthy capacity

Minimum required capacity can be derived from:

- Availability and latency SLOs.
- Expected peak load during the maintenance window.
- Safe throughput capacity of each individual replica.
- Replica distribution requirements across zones, racks, or hosts.
- Fault tolerance of databases, caches, brokers, and dependent services.
- Member count needed to maintain quorum.
- Business requirements such as uninterrupted transactions or zero dropped in-flight tasks.

Plan for a reasonable worst case: while one replica is being replaced, another replica fails independently and traffic spikes during the rollout. If a plan only works under ideal conditions, a minor failure can wipe out all headroom.

### Distinguishing healthy replicas from running replicas

A replica can be running yet not ready, excluded from the load balancer, disconnected from dependencies, or draining. When computing `H`, count only replicas actually capable of serving the required traffic. A starting replica does not count as available capacity; a replica reporting ready while failing continuously under load must also be re-evaluated.

## 3. Choosing the right replacement strategy

There are three common patterns: create new replicas first, swap one by one with bounded unavailability, or switch between two environment groups.

| Strategy | Basic sequence | Advantages | Conditions and risks |
|---|---|---|---|
| Create-before-stop (surge) | Create new, wait for ready, then withdraw old | Maintains serving replica count during transition | Requires temporary capacity for both old and new |
| Stop-before-create (bounded unavailable) | Withdraw one old, create replacement, wait for ready, continue | Uses less extra capacity | Healthy replica count dips temporarily; must cap withdrawn count |
| Blue-green | Prepare new group alongside current group, verify, then shift traffic | Fast traffic switch and preserves old group for fallback | Requires nearly double capacity and data/config compatibility checks |

### Create-before-stop

Usually preferred when resources permit. New replicas are created from the selected artifact and configuration while old replicas continue serving. Only after new replicas pass readiness and join the backend pool does the system drain and stop old replicas.

This pattern minimizes time with reduced replicas. Still, do not admit new replicas into service merely because processes started. Verify connectivity, readiness, health checks, and real request-handling capability.

### Bounded stop-before-create

When surge capacity is unavailable, withdraw an old replica first and then create its replacement. This temporarily lowers ready replica counts, so cap unavailable counts and monitor closely.

Do not withdraw the next batch until the previous batch's replacement is ready and serving levels recover to required thresholds. If new replicas fail to start, keep remaining old replicas intact and halt the rollout for diagnostics.

### Blue-green

Blue-green provisions a new version group independent of the active group. The new group is verified before switching routing. Afterward, the old group can be kept during an observation window to support rollback.

Verify capacity, configuration, permissions, data connectivity, and compatibility between the two groups. If both groups write to the same database, schemas and data handling rules must support coexistence. Keeping the old group does not guarantee rollback is safe if the new version has already written incompatible data changes.

## 4. Safe single-replica replacement sequence

Replacing a replica can be broken down into the following steps. Each step needs entry criteria, expected outcomes, and verification evidence.

1. **Preflight:** confirm change record, artifact, config, capacity, dependencies, and healthy replica count.
2. **Target selection:** pick one replica in the batch, verify zone/host, and avoid withdrawing replicas in the same fault domain concurrently.
3. **Prepare replacement:** with surge, create the new replica first; with bounded unavailable, verify provisioning capability and config before withdrawing the old one.
4. **Verify new replica:** wait for startup, readiness, dependency connectivity, and required functional checks.
5. **Admit new replica to service:** register endpoint or backend and confirm real traffic reaches the new replica properly.
6. **Drain old replica:** stop accepting new requests and allow active requests/tasks to finish or hand off safely.
7. **Stop old replica:** send controlled termination signal and wait for process exit within the defined limit.
8. **Reconcile:** verify old replica stopped, new replica is ready, and healthy counts and traffic match plan.
9. **Checkpoint:** move to the next replica only after all conditions pass.
10. **Conclude:** verify the full group, monitor post-replacement, and store evidence.

~~~mermaid
flowchart TD
    A[Check health, capacity, and availability budget] --> B[Select one replica by fault domain]
    B --> C[Create or launch replacement]
    C --> D[Wait for startup and readiness]
    D --> E{New replica meets criteria?}
    E -->|No| X[Halt rollout and diagnose]
    E -->|Yes| F[Add new replica to backend]
    F --> G[Verify traffic and service health]
    G --> H[Drain old replica]
    H --> I[Graceful shutdown old replica]
    I --> J[Reconcile healthy replica count]
    J --> K{Meets minimum and checkpoint?}
    K -->|No| X
    K -->|Yes| L[Proceed to replace next replica]
    L --> B
~~~

In a surge strategy, the new replica is verified and receives traffic before the old replica stops. In stop-before-create, withdrawing and stopping the old replica occur before creating the new one; checkpoints must then confirm remaining replicas stay above threshold `M`.

## 5. Draining traffic before stopping processes

Stopping a serving replica without draining can interrupt requests, drop connections, or force client retries. Draining stops new work and allows running work to conclude per policy.

Typical drain sequence:

- Mark the replica as no longer taking new requests or set readiness to not ready.
- Wait for service discovery, ingress, and load balancers to update backend lists.
- Confirm new requests are no longer routed to the replica.
- Wait for in-flight requests to complete within the time limit.
- Stop accepting new jobs if the replica is a worker.
- Complete or hand off background work per queue mechanisms.
- Close connection pools and resources in order.

Endpoint and load balancer propagation delays can vary. Flipping readiness alone does not mean every router stops sending traffic immediately. For long-lived connections like WebSockets, streaming, or gRPC, establish dedicated policies to notify drain, allow client reconnect, or migrate sessions.

### Handling long requests and background tasks

A request can run longer than the default drain window. Define maximum deadlines, client notifications, retry capabilities, and operation idempotency. Do not sever write requests before knowing whether transactions committed.

For queue workers:

- Stop pulling new messages before stopping.
- Finish in-flight work or safely return messages to the queue.
- Acknowledge messages only after results are durably persisted.
- Use idempotency or deduplication to handle redelivered messages.
- Ensure visibility timeouts or leases do not expire while the worker is still processing.

If a worker stops mid-task, the system must know whether work will be retried, resumed from checkpoint, or moved to a dead-letter queue. The aim is to prevent lost work and duplicate side effects.

## 6. Graceful shutdown and exit time limits

Graceful shutdown lets applications exit cleanly. Upon receiving a stop signal, the application should stop accepting new requests or jobs, complete running work, flush necessary data, close connections, and exit.

Components to align:

- **Termination signal:** signal sent by the platform requesting process exit.
- **Readiness transition:** moment the instance stops receiving new traffic.
- **Drain period:** time waiting for routing updates and running work to complete.
- **Shutdown timeout:** maximum duration allocated for the application to exit on its own.
- **Force termination:** final action if the process fails to exit within limits.

Shutdown timeout must exceed normal drain and work completion times while remaining bounded so rollouts do not stall indefinitely. If too short, requests and jobs get cut off. If too long, nodes or subsequent batches stay blocked and delay replacement.

Do not rely on force kill as a standard shutdown method. It can leave incomplete transactions, temp files, locks, or unacknowledged work. When forced, verify recovery and reconcile data afterward.

## 7. Preserving distribution across fault domains

A service with many replicas all running on the same host, rack, or availability zone can still lose all replicas when that failure domain goes down. During replacement, pick an ordering that avoids degrading redundancy within any single fault domain.

Fault domains can include:

- Host or hypervisor.
- Rack, power supply, or network switch.
- Availability zone or region.
- Node pool or Kubernetes cluster.
- Shared storage system or network.
- Primary and backup sites.

Guidelines:

1. Identify each replica's physical placement before choosing targets.
2. Avoid draining multiple replicas in the same host, rack, or zone simultaneously if they represent most of that domain's capacity.
3. Keep enough replicas in remaining fault domains to withstand an independent failure.
4. Wait for the new replica to be confirmed in the desired fault domain before replacing the next one.
5. Verify anti-affinity or topology spread constraints remain intact after each batch.

For example, a service has six replicas evenly spread across three zones, two per zone. Replacing both replicas in zone A sequentially before creating new ones leaves the service vulnerable to losing all capacity in zone A if an outage strikes during that window. Replace one replica in zone A, wait for readiness and placement confirmation, and then replace the remaining one or rotate to another zone per plan.

Note that zone distribution does not automatically protect shared dependencies. If all replicas depend on a single database or load balancer, an outage in that dependency can still take down the entire service.

## 8. Replacing stateful systems and quorum clusters

Replacing stateless replicas is simpler because processes can be recreated from artifacts and configuration. For stateful workloads, replacement ordering must also protect data, replication, leader/follower roles, and quorum.

### Quorum

A distributed cluster may require a majority vote to keep making decisions. For a cluster with `N` voting members, majority quorum is typically:

\[
Q = \left\lfloor \frac{N}{2} \right\rfloor + 1
\]

The arithmetic maximum of members that can be lost concurrently is `N - Q`, though in practice it also depends on failed members, witnesses, topology, and consensus algorithms. Do not apply the formula blindly without checking live cluster state at replacement time.

For instance, a three-member cluster requires a quorum of two. When replacing one node, the other two must be healthy and reachable. Only after the new node joins, syncs, and becomes a valid member should you replace the next node. A two-member cluster without a witness usually cannot lose one member while keeping a majority.

### Leaders and followers

In leader-based clusters, transfer leadership to another healthy member before stopping the current node. After the new leader is elected, verify replication and read/write health before replacing the old node. Never stop multiple nodes or perform concurrent leadership transfers if doing so risks losing quorum.

### Replication and data

Before replacing a stateful replica, check:

- Replication lag and synchronization status.
- Latest snapshot or backup, along with verified restore capability.
- Safe volume detach/attach on the right node.
- Fencing mechanisms so the old node stops writing after ownership transfers.
- Ability to replay transactions or logs when the new node starts.
- Protocol and data format compatibility between old and new nodes.

Fencing is vital when an old node loses contact yet can still reach storage. If a new node gains write permission while the old node remains active, split-brain or concurrent writes can occur. Ensure only one entity holds write authority at any time.

### Databases and migrations

Replacing database nodes involves more than swapping processes. Consider primary/replica roles, failover, replication lag, active transactions, and schema compatibility. If an application rollout also modifies schemas, separate changes and use migrations compatible with both old and new versions during the transition window.

## 9. Coordinating replacements and preventing concurrent operations

Two pipelines or operations teams might replace replicas in the same service simultaneously. Without coordination, each can withdraw a replica unaware of the other, dropping healthy replicas below threshold.

Use one or more mechanisms:

- Locks scoped by service, cluster, namespace, or stateful group.
- Maintenance queues allowing only one replacement batch to touch a given group.
- Time-limited leases for recovery if a runner disconnects.
- Re-checking healthy replica counts right before every drain.
- Optimistic concurrency or generation checks to detect state changes.
- Limits on concurrent nodes/replicas per fault domain.

Autoscalers can also alter replica counts during a rollout. Clarify who owns the desired replica count, how HPA coordinates with deployment controllers, and how to prevent scale-down from removing needed capacity. Avoid disabling autoscaling casually; if a scope must be frozen, set clear expiration and unfreeze conditions.

In Kubernetes, a PodDisruptionBudget (PDB) limits certain voluntary disruptions performed via the Eviction API, such as node drains. PDB does not replace the rolling update strategy of a Deployment or StatefulSet: rollout controllers use parameters like `maxUnavailable` and `maxSurge` to govern Pod changes during releases. Configure and verify both mechanisms for their respective operations, because a PDB alone does not guarantee a rollout has enough capacity or prevents ready replica drops.

Before starting each new batch, inspect live state rather than relying purely on pipeline logs. Replicas may have failed, nodes may be draining, or manual changes may have happened since the last check.

## 10. Handling replacements that fail readiness

If a new version fails to start, reach dependencies, or pass readiness, halt further replacements. Do not keep draining old replicas just to push the pipeline forward.

Response depends on strategy:

- **With surge:** keep healthy old replicas, stop routing traffic to the new one, and diagnose or delete the broken new replica per policy.
- **With stop-before-create:** keep remaining old replicas intact, restore the withdrawn replica with a stable version if possible, and avoid reducing capacity further.
- **With blue-green:** leave traffic on the old group if the new group fails criteria; switch only after checkpoints pass.

Investigate root causes layer by layer: artifact and digest, config/secrets, resources, scheduler, network, volumes, startup, dependencies, readiness, and routing. If failures stem from a shared dependency, mass-restarting replicas usually does not fix the underlying cause.

### Halt criteria

Predefine abort conditions:

- Ready replicas drop below minimum healthy.
- New replica fails readiness within startup timeout.
- Error rates or latencies breach thresholds.
- A fault domain lacks sufficient redundancy.
- Quorum or replication leaves a safe state.
- Dependencies exceed connection, rate, or capacity limits.
- Draining fails to finish or old processes fail to exit within limits.

When halting, document which replicas were replaced, which remain, where traffic points, and what actions already occurred. Do not blindly re-run the entire workflow.

## 11. Example: step-by-step replacement of six API replicas

An API has six replicas spread evenly across zones A, B, and C (two per zone). Policy requires at least four ready replicas. Normal load requires at least five healthy replicas for comfortable headroom; at four replicas, the service runs with minimal margin.

The team chooses create-before-stop with max surge of one. Sequence:

| Step | Action | Checkpoint before continuing |
|---|---|---|
| 1 | Record baseline and verify six ready replicas | Dependencies and service health pass |
| 2 | Create new replica in zone A | New replica starts and passes readiness |
| 3 | Verify traffic reaches new replica | Error rate and latency within thresholds |
| 4 | Drain and stop one old replica in zone A | Six replicas ready; zone A still has two |
| 5 | Repeat in zone B | New replica ready before stopping old one |
| 6 | Repeat in zone C | No zone loses all replicas |
| 7 | Complete remaining replicas per batch | Always maintain at least four ready |
| 8 | Observe and reconcile | Six new replicas ready; traffic and metrics stable |

If the new replica in zone B fails readiness, the team stops at that checkpoint. Six healthy old or new replicas keep serving because the old replica in zone B has not been drained; no replica in zone C is touched. The team investigates, then decides whether to retry the new replica, roll back replaced ones, or continue with a fixed artifact.

In this example, minimum healthy is four, yet the team proactively keeps five or six ready replicas through most of the rollout to retain headroom against an independent failure. This lowers the risk of suffering an outage if another zone fails mid-replacement.

## 12. Checklist before, during, and after replacement

**Before replacement:**

- [ ] Determine actual ready replica count and minimum healthy capacity.
- [ ] Calculate `maxUnavailable`, `maxSurge`, and batch size.
- [ ] Confirm capacity for old and new versions coexisting when using surge.
- [ ] Verify load remaining replicas will carry.
- [ ] Identify zone, rack, host, and fault domain of every replica.
- [ ] Check dependencies, quorum, replication lag, and data state if applicable.
- [ ] Define drain timeout, graceful shutdown timeout, and force termination criteria.
- [ ] Confirm no other workflow is replacing the same target.
- [ ] Prepare artifacts, configs, secrets, and rollback plan.

**During replacement:**

- [ ] Select one replica per ordering and fault domain constraints.
- [ ] Create new replica first if capacity allows.
- [ ] Wait for startup and readiness before shifting traffic.
- [ ] Verify live traffic reaches the new replica.
- [ ] Drain requests and jobs before stopping the old replica.
- [ ] Proceed only while ready replica count stays above threshold.
- [ ] Monitor error rate, latency, saturation, and dependency health.
- [ ] Halt immediately if quorum, replication, or minimum healthy is threatened.

**After replacement:**

- [ ] Confirm old replicas exited and resources were freed.
- [ ] Confirm new ready replica counts and fault domain distribution.
- [ ] Verify routing, service discovery, and business flows.
- [ ] Check connections, queues, replication, and data for stateful workloads.
- [ ] Monitor the system through the observation window.
- [ ] Release locks/leases and restore autoscaling policies if adjusted.
- [ ] Record Change ID, artifact digest, replacement order, and per-checkpoint evidence.

## 13. Common mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Stopping multiple replicas at once | Ready replica count drops below threshold | Limit maxUnavailable and check before each batch |
| Checking only that processes run | Traffic reaches unready replicas | Use readiness and functional checks |
| Creating new replicas without surge capacity | New Pods/VMs cannot schedule, stalling rollout | Check capacity, quotas, and placement beforehand |
| Replacing all replicas in one zone | Redundancy lost if that zone fails | Replace across fault domains and verify topology |
| Draining without waiting for routing updates | New requests still hit stopping replicas | Wait for propagation and verify backends |
| Force-killing processing instances | Dropped requests, jobs, or transactions | Graceful shutdown, deadlines, and handoff mechanisms |
| Replacing multiple quorum nodes simultaneously | Majority lost and reads/writes stall | Replace one node at a time, wait for rejoin and catch-up |
| Skipping fencing on old nodes | Split-brain or concurrent writes | Enforce exclusive resource ownership |
| Two pipelines replacing the same service | Breaches availability budget | Scoped locks, leases, or target queues |
| Not reconciling after each batch | Proceeding from wrong state | Inspect live state before picking next batch |

## 14. Connection to rollout and reliability

Replacement ordering is where rollout strategies, health checks, traffic orchestration, and process lifecycles intersect. Readiness confirms new replicas can serve traffic; draining ensures old replicas stop accepting new work; graceful shutdown finishes running work; availability budgets cap simultaneous withdrawals. For stateful workloads, quorum, replication, and fencing add data protection conditions.

A reliable replacement procedure verifies live state after every step. Advance to the next replica only after the previous one succeeds, serving counts stay above threshold, and fault domains maintain redundancy. When a new replica fails criteria, stop at the checkpoint, preserve healthy capacity, and resolve the root cause before resuming.

Replacing replicas one by one in a controlled sequence avoids losing all serving instances at once while producing clear evidence for operations, investigation, and recovery when deployments fail.
