# Rolling Deployment by Group and Draining Machines from the Load Balancer

For a cluster of virtual machines (VMs) serving production, updating one machine at a time or in small batches keeps the service running while new software is deployed. However, before stopping the service or replacing an image/package on a VM, that machine must be removed from the load balancer (LB). The LB must stop sending new requests to the machine, existing connections must be drained within a time limit, and only then should the machine be updated, verified, and returned to the pool.

A rolling deployment is only safe when sufficient serving capacity remains throughout the process. Removing a machine from the LB also does not automatically terminate open connections; HTTP keep-alive, HTTP/2, WebSocket, TCP sessions, and long-running requests can persist. The application, LB, and automation must coordinate to complete in-flight work and prevent connection resets, duplicate processing, or data loss.

This lesson guides how to organize batch rollouts on VMs/servers, calculate headroom, run health checks, deregister/drain targets, update machines, verify the new version, and re-register them with the LB. These principles apply to cloud instance groups, autoscaling groups, virtual machine scale sets, physical servers, or HAProxy/Nginx clusters; exact operation names depend on the platform.

## Learning Objectives

After this lesson, learners can:

1. Explain batch-based rolling deployment and the role of the load balancer.
2. Calculate batch size and reserve capacity to avoid overloading the cluster when draining machines.
3. Distinguish health checks, deregistration, connection draining, and application shutdown.
4. Design the drain → update → verify → re-register sequence for each VM.
5. Handle HTTP keep-alive, HTTP/2, WebSocket, TCP connections, and background jobs.
6. Use startup/readiness/health checks to decide when a VM may receive traffic.
7. Automate rollouts with batch limits, pauses, timeouts, and rollback.
8. Ensure data/configuration compatibility while old and new versions coexist.
9. Observe releases by version, instance, LB target health, latency, and error rate.

## 1. What Is Rolling Deployment on a VM Cluster?

### 1.1. Server Cluster Behind a Load Balancer

A common topology consists of clients, a load balancer, and a pool of multiple VMs running the service:

```text
                 +--------------------+
Clients -------->| Load Balancer      |
                 | health + routing   |
                 +---------+----------+
                           |
             +-------------+-------------+
             |             |             |
          +--v--+       +--v--+       +--v--+
          | VM1 |       | VM2 |       | VM3 |
          | v1  |       | v1  |       | v1  |
          +-----+       +-----+       +-----+
```

Rolling deployment replaces the version on a small group of VMs while the remaining VMs continue serving. Once the VMs in a batch are updated and pass verification, they are returned to the LB pool; only then does the rollout proceed to the next batch.

### 1.2. VM States During a Rollout

A VM typically transitions through the following logical states:

| State | Meaning | Receives New Requests? |
| --- | --- | --- |
| `IN_SERVICE` | Registered and healthy in the LB pool | Yes |
| `DRAINING` | Withdrawing from the pool, waiting for existing connections/work | Should not receive new flows; behavior depends on the LB and open connections |
| `DEREGISTERED` | Removed from the eligible target set | Not via normal routing |
| `UPDATING` | Installing packages, replacing image, or updating config | No |
| `STARTING` | New service is starting/warming up | No |
| `VERIFYING` | Running smoke tests and health checks | Not yet |
| `IN_SERVICE` | Re-registered and receiving controlled traffic | Yes |

This is a conceptual state model; actual state names in AWS, Azure, Google Cloud, or self-managed LBs may differ. Automation must distinguish "deregistration requested" from "LB drain completed".

### 1.3. Goals of Rolling Deployment

- Maintain sufficient capacity and availability while replacing machines.
- Limit the number of VMs affected simultaneously.
- Detect errors in a small batch before spreading across the entire cluster.
- Verify new machines are healthy before returning them to service.
- Establish clear stop conditions and rollback paths.
- Maintain compatibility between old/new versions and shared data.

Rolling deployment reduces blast radius but does not guarantee zero downtime on its own. If batches are too large, LB draining is misconfigured, health checks are too lenient, or reserve capacity is insufficient, users can still experience errors.

### 1.4. Batch Rolling Among the Four Deployment Strategies

| Strategy | How VMs/Servers Are Replaced | Role of the Load Balancer | Downtime and Resources |
| --- | --- | --- | --- |
| **Recreate** | Drain and stop all old machines, then deploy the new version | LB may have no healthy targets during the transition if no backup pool exists | Simple, low parallel capacity required, but risks downtime |
| **Rolling Update** | Drain one machine or small batch at a time, update, then return to pool | Deregister/drain per batch; keep remaining targets serving | Typically reduces downtime; requires sufficient headroom and version compatibility during overlap |
| **Blue-Green** | Provision a new VM pool alongside the old pool | Prepare new target group/pool, verify, then switch routing; keep old pool for rollback | Needs nearly double capacity during overlap; fast cutover if warmed up |
| **Canary** | Provision a small set of candidate VMs or a separate pool | Shift a portion of traffic by weight/cohort, ramping up as gates pass | Costs extra capacity for candidate; reduces blast radius but requires granular routing and observability |

Batch rolling incrementally updates the existing pool. Blue-Green and Canary can also run on VMs/servers but usually require separate pools/target groups or weighted routing. Regardless of strategy, removing targets from the LB and handling open connections must be explicitly designed.

## 2. Calculating Batch Size and Reserve Capacity

### 2.1. Do Not Choose Batch Size by Machine Count Alone

Suppose a cluster has 10 identical VMs, each safely serving 100 requests/second at tested load. Draining 3 machines at once leaves a maximum capacity of about 700 requests/second. If actual traffic is 650 requests/second, the remaining machines have very little headroom; a small spike can increase latency or saturate queues.

Batch size must be based on:

- The number of VMs that are healthy and actively receiving traffic.
- Measured capacity per VM at acceptable latency/SLO.
- Current traffic, peak load, and fluctuations during the rollout window.
- Reserve margin for unexpected failures or another VM becoming unhealthy.
- Drain/update/verify duration and recovery speed if a batch fails.

### 2.2. Simple Estimation Formula

For homogeneous VMs, let:

- \(N\): number of healthy VMs before rollout.
- \(b\): number of VMs drained from the LB in one batch.
- \(C\): safe capacity of one VM, measured at target SLO.
- \(D\): expected demand during the rollout period.
- \(u_{max}\): maximum desired utilization on remaining serving VMs, e.g., 0.7.

Minimum capacity condition:

\[
(N-b) \times C \times u_{max} \ge D
\]

Derive maximum estimated batch size:

\[
b \le N - \frac{D}{C \times u_{max}}
\]

Take an appropriate integer floor and subtract additional headroom for failures. This is only a simplified model; traffic distribution, connection concurrency, CPU/memory, dependency bottlenecks, and heterogeneous capacity must also be accounted for.

### 2.3. Batch Calculation Example

Suppose there are 12 healthy VMs, each safely serving 80 requests/second; expected demand during the rollout hour is 500 requests/second; target maximum utilization is 70%.

Safe capacity of one VM at target utilization is \(80 \times 0.7 = 56\) requests/second. At least this many VMs are needed:

\[
\lceil 500 / 56 \rceil = 9\text{ VMs}
\]

Therefore, at most 3 VMs should be drained simultaneously under this model. To reserve margin for one unexpected VM failure, the initial batch should be smaller, such as 1–2 VMs, then re-evaluated against metrics.

### 2.4. Heterogeneous VMs

If VMs have different instance types or capacities, do not multiply `VM count × average capacity`. Sum the safe capacity of the remaining targets:

\[
\sum_{i \in \text{Healthy targets after drain}} C_i \times u_i \ge D
\]

Where \(C_i\) is the measured capacity of each target and \(u_i\) is its corresponding utilization ceiling. If the LB distributes by weight, use the actual weights in the calculation. One large VM is not necessarily equivalent to two small VMs across all workloads.

### 2.5. Choosing Batch Size by Risk

| Batching Approach | When Appropriate | Risk / Trade-off |
| --- | --- | --- |
| One VM at a time | Critical services, high-risk releases, constrained capacity | Longer rollout, small blast radius |
| 10–20% of pool | Cluster has sufficient headroom, solid tests and telemetry | Must monitor capacity after each batch |
| 25–33% of pool | Only when capacity and rollback are proven | A failure can affect a large share of traffic |
| Entire pool | No longer batch rolling; fits planned downtime better | Risks full-service outage |

No fixed batch percentage fits every cluster. Start small, measure duration and actual impact, and only then consider increasing batch size.

## 3. Health Checks: Is the Machine Ready to Serve?

### 3.1. Distinguish Process Health from Service Readiness

A process may be running yet not ready to accept traffic: configuration has not loaded, caches are cold, the listener is not bound, or connection pools are uninitialized. Conversely, an optional dependency may fail while the service can still serve certain routes.

Separate:

- **Liveness/process check:** is the process responsive and not deadlocked?
- **Readiness check:** can the instance handle its committed traffic?
- **Dependency diagnostics:** how healthy are databases/caches/queues/external APIs?
- **Synthetic smoke test:** do core business flows execute properly?

Do not configure LB health checks to call a deep, heavy chain of dependencies on every probe. A slow shared dependency can cause all VMs to be ejected from the pool simultaneously.

### 3.2. LB Active Health Checks

LBs typically probe targets according to configured interval, timeout, success/failure thresholds, and path/port. Know:

- Which port/path is probed?
- Where probes originate from and whether firewalls/network policies block them?
- How many failures mark a target unhealthy?
- How many successes restore a target to healthy?
- Is there warm-up/slow-start after a target becomes healthy?
- When zero healthy targets remain, does the LB fail open, return errors, or take another behavior?

Behavior depends on the product and configuration. Test by inducing a controlled failure on one target in staging and observing target state and actual routing.

### 3.3. Readiness Endpoints Should Be Lightweight and Fast

For example, a `/ready` endpoint can verify:

- The application has finished startup.
- Internal listeners and routers are operational.
- Required configuration is valid.
- The instance is not in a draining state.
- Essential connection pools are initialized and not closed.

If a dependency is strictly required to process every request safely, its status may be included in readiness with a timeout and hysteresis policy. If the service supports degraded mode or fallback, consider remaining Ready and handling errors per route.

### 3.4. Slow Start and Warm-up

Once a target becomes healthy, the LB may send traffic gradually instead of assigning full weight immediately. This feature is commonly called slow start, warm-up, or gradual weight ramp depending on the LB. It is useful when the application needs to:

- Populate caches or perform JIT compilation.
- Establish database connection pools.
- Load large models/configurations.
- Warm up local indexes or data structures.

Slow start does not replace readiness. A target must genuinely be ready before receiving any traffic; traffic then ramps up in line with measured capacity.

## 4. Removing Machines from the Load Balancer and Connection Draining

### 4.1. Deregister Is Distinct from Terminate

Deregistering/removing from the pool tells the LB to stop selecting a target for new traffic. Terminating/shutting down stops the VM or service. Keep the two separate:

1. Mark the target `DRAINING` or initiate deregistration.
2. The LB stops routing new requests/connections according to its semantics.
3. Existing connections are given time to finish within the drain timeout.
4. The application stops accepting new work and completes in-flight work.
5. Verify active connections/requests have dropped to a safe level.
6. Stop the service or update the machine.

Terminating a VM before the LB completes draining can reset in-flight requests. Deregistering without stopping queue/scheduler consumption allows background workloads to pick up new tasks while the machine is about to shut down.

### 4.2. What Is Connection Draining?

Connection draining (or deregistration delay/connection termination policy depending on the platform) allows existing connections to complete during a grace period after a target is removed from the pool. The LB should not route new streams to the target, while keeping existing connections open until:

- The current request completes.
- The client closes the connection.
- The drain timeout expires.
- The application actively signals closure or the LB forces termination per policy.

Drain timeout must match request/stream duration. If the timeout is too short, users see resets/5xx errors; if too long, rollouts drag on and targets hold resources. For unbounded connections like WebSockets, enforce session limits or reconnect/resume mechanisms.

### 4.3. Keep-Alive and HTTP/2

HTTP keep-alive can reuse a TCP connection across multiple requests. Removing a target from the pool often does not close connections already opened by proxies/clients. HTTP/2 multiplexes multiple streams over one connection; closing the socket abruptly can break multiple requests.

The application/proxy needs protocol-level graceful shutdown:

- Stop accepting new connections.
- Reject new streams/requests on existing connections per policy.
- For HTTP/2/gRPC, send GOAWAY/graceful stop if supported by the framework.
- Allow in-flight requests to finish up to a deadline.
- Return appropriate responses or close codes so clients reconnect.

### 4.4. WebSocket, TCP, and Session Affinity

WebSocket/TCP sessions can be long-lived. Session affinity/sticky sessions may continue routing a client's requests to the old target if the LB/proxy preserves the mapping. During draining:

- Verify whether sticky sessions remain pinned during deregistration.
- Send a reconnect notice if supported by the application protocol.
- Store session state outside the VM if resumption is needed.
- Set a maximum connection/session lifetime.
- Implement retries/backoff and idempotency for operations with side effects.

Do not assume all LBs handle sticky sessions or WebSockets identically during draining. Check product documentation and test on the exact LB in use.

### 4.5. Draining Background Jobs

If a VM serves HTTP and also runs workers, removing it from the LB does not stop queue consumers. A separate procedure is required:

1. Stop fetching new messages/tasks.
2. Complete in-flight tasks or persist checkpoints.
3. Ack after results are committed.
4. Release/nack unfinished tasks or let broker visibility timeouts expire.
5. Close consumers and verify no leases remain held by the old worker.

HTTP target state and worker consumer state are two separate planes; rollout is only complete when both drain properly.

### 4.6. Graceful Stop with systemd on Linux

On Linux VMs, systemd usually manages the service lifecycle. The application must handle SIGTERM; systemd waits for the service to stop within `TimeoutStopSec`, after which it may send SIGKILL if the process persists. Minimal unit file example:

```ini
[Service]
ExecStart=/opt/orders-api/bin/orders-api
KillSignal=SIGTERM
TimeoutStopSec=45s
Restart=on-failure
```

`TimeoutStopSec` bounds the stop process managed by systemd; it does not replace LB deregistration delay. Ensure the application's stop time is shorter than the drain/deadline budget allocated by orchestration for the VM. If the application spawns child processes, verify `KillMode` and how the supervisor forwards signals so child processes do not survive after the main service stops.

## 5. Rolling Deployment Sequence for a Batch

### 5.1. Standard Procedure

For each batch, execute in order:

1. **Preflight:** verify capacity, release artifact, backup/rollback, and overall pool health.
2. **Select batch:** choose VMs by zone/rack/failure domain so too many machines in one domain are not drained together.
3. **Deregister:** instruct the LB to remove targets from new traffic.
4. **Wait for drain:** wait for deregistering/draining state and connection/task counts to fall below safe thresholds.
5. **Stop service:** perform graceful shutdown; verify the process exits.
6. **Update:** install packages, replace image/snapshot, or update config as an immutable release.
7. **Start:** start the service and verify startup and local readiness.
8. **Verify:** run health checks, smoke tests, and business checks on targets not yet receiving public traffic.
9. **Register:** return targets to the LB pool.
10. **Warm up:** use slow start or gradual weight ramping if available.
11. **Observe:** monitor error rates, latency, capacity, and business metrics long enough.
12. **Continue:** proceed to the next batch only when gates pass.

### 5.2. Sequence Diagram

```mermaid
sequenceDiagram
    participant R as Rollout Controller
    participant LB as Load Balancer
    participant VM as VMs in batch
    participant APP as Application
    R->>LB: Deregister target
    LB-->>R: Target draining / deregistering
    LB->>LB: Stop selecting target for new traffic
    VM->>APP: Begin drain
    APP->>APP: Finish in-flight requests/streams/tasks
    APP-->>R: Drain complete
    R->>VM: Stop service and update artifact
    R->>VM: Start service
    VM->>APP: Startup + readiness + smoke test
    APP-->>R: Healthy
    R->>LB: Register target
    LB->>LB: Health check + slow start
    LB-->>R: Target in service
    R->>R: Observe quality gate before next batch
```

The diagram shows the logical flow. Specific LB APIs and states vary; the rollout controller must wait for state confirmation rather than issuing a command and assuming completion.

### 5.3. Choosing VM Order Within Batches

Do not update strictly in hostname order. Consider:

- Availability zone, rack, subnet, or failure domain.
- Leader/follower or primary/replica roles.
- Shard/partition ownership.
- Instance type and capacity.
- Different runtime/OS versions or hardware.
- VMs holding long-lived sessions/tasks or separate maintenance windows.

Avoid draining all VMs in one zone or nodes holding a critical shard simultaneously. If the workload uses leader election, perform controlled leader transfer/failover before updating the primary node.

### 5.4. Do Not Proceed to the Next Batch Without Evidence

Minimum conditions before proceeding:

- All targets in the batch are healthy and accepted by the LB.
- Actual request count increases on the new targets.
- Error rate/latency remain within quality gates.
- Sufficient capacity headroom remains.
- No lost tasks/messages or abnormal redeliveries.
- Business smoke tests and data invariants pass.
- No signs of config drift or digest mismatch.

If metrics lack sufficient samples or telemetry is stale, hold the rollout; never treat missing data as a pass.

## 6. Automating Batch Rollouts

### 6.1. Policy Parameters

A rollout policy should declare:

| Parameter | Meaning |
| --- | --- |
| `batchSize` | Number or percentage of VMs updated concurrently |
| `maxUnavailable` | Maximum number of VMs allowed out of service |
| `minHealthyTargets` | Minimum targets that must be healthy before/after each batch |
| `drainTimeout` | Maximum time to wait for connections/tasks to drain |
| `startupTimeout` | Maximum time to wait for the new service to start |
| `healthThreshold` | Required number of successful/failed probes |
| `observationWindow` | Observation period after the batch returns to the pool |
| `minRequestSamples` | Minimum requests required to evaluate quality |
| `failureAction` | Pause, roll back batch, roll back release, or roll forward |
| `zonePolicy` | Limit on VMs drained per failure domain |

Field names may vary by orchestration tool. Policies must be versioned and reviewed like code.

### 6.2. Rollout Controller Pseudocode

```text
assert all_targets_healthy()
assert capacity_after_batch(batch_size) >= required_headroom
assert release_artifact_is_approved()

for batch in batches:
    assert healthy_target_count() >= min_healthy_targets
    assert failure_domains_are_respected(batch)

    for vm in batch:
        lb.deregister(vm)
        wait_until(lb.target_state(vm) == DRAINING_OR_DEREGISTERED,
                   timeout=drain_timeout)
        wait_until(vm.inflight_requests() == 0
                   and vm.active_tasks() == 0,
                   timeout=drain_timeout)
        vm.graceful_stop()
        vm.install(approved_artifact_digest)
        vm.start()
        wait_until(vm.local_readiness(), timeout=startup_timeout)
        run_smoke_and_business_checks(vm)
        lb.register(vm)
        wait_until(lb.target_healthy(vm), timeout=health_timeout)

    observe(metrics, observation_window, min_request_samples)
    decision = evaluate_quality_gate()

    if decision == PASS:
        continue
    if decision in [HOLD, UNKNOWN]:
        pause_rollout()
        require_more_evidence()
    else:
        pause_rollout()
        execute_approved_recovery_plan()
        break
```

This is pseudocode, not the CLI/API of any specific LB. In real implementations, each step needs idempotency, bounded retries, timeouts, and durable state persistence so the controller can resume after a controller restart.

### 6.3. Batch Ansible Example

Ansible supports `serial` to run plays across host batches. Illustrative structure:

```yaml
---
- name: Rolling update application VMs
  hosts: app_servers
  become: true
  serial: 2
  max_fail_percentage: 0
  any_errors_fatal: true

  tasks:
    - name: Request target deregistration and drain
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lb-admin
          - deregister-and-wait
          - "{{ inventory_hostname }}"
          - "--timeout"
          - "120"
      delegate_to: localhost

    - name: Stop application gracefully
      ansible.builtin.systemd:
        name: orders-api
        state: stopped

    - name: Install approved package version
      ansible.builtin.package:
        name: orders-api
        state: present
        version: "{{ approved_package_version }}"

    - name: Start application
      ansible.builtin.systemd:
        name: orders-api
        state: started
        enabled: true

    - name: Wait for local readiness
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/ready
        status_code: 200
      register: readiness
      retries: 30
      delay: 2
      until: readiness.status == 200

    - name: Register target and wait for LB health
      ansible.builtin.command:
        argv:
          - /usr/local/bin/lb-admin
          - register-and-wait
          - "{{ inventory_hostname }}"
      delegate_to: localhost
```

`lb-admin` in this example is a hypothetical internal wrapper, not a standard Ansible or cloud provider command. Replace it with the official module/API for your LB and verify target states. `serial: 2` only limits the number of hosts Ansible processes concurrently; it does not calculate capacity, enforce failure-domain policies, or replace post-batch quality gates. In production, add SLO/capacity checks and pause before advancing to the next batch.

### 6.4. Handling Mid-Batch Failures

If a VM fails to drain, do not bypass it and keep draining additional machines. Halt the batch, keep the VM in a safe state, and investigate:

- Are connection/task counts still elevated?
- Are clients holding keep-alive or WebSocket connections?
- Has the LB state updated?
- Is the drain timeout appropriate?
- Did the process receive SIGTERM and exit?
- Does the VM have sufficient disk/CPU to install the artifact?
- Are startup/health checks failing due to config/dependencies?

If a VM finishes updating but is unhealthy, keep it out of the LB, restore the previous artifact, or replace it with a new VM per the recovery plan. Never re-register an unready machine simply to meet target count.

## 7. Draining Machines Across Infrastructure Types

### 7.1. Cloud Load Balancers

Cloud LBs typically provide target deregistration/detachment operations and drain/deregistration delay parameters. Common concepts:

- Target group/backend pool.
- Target health state.
- Deregistration or connection draining timeout.
- Health check interval/threshold.
- Slow start or gradual weights.
- Cross-zone/load distribution behavior.

API names and semantics differ across AWS, Azure, Google Cloud, and specific services. Before rollout, verify:

1. Is the deregister command/API synchronous, or does it return as soon as the request is accepted?
2. Is there a `draining` state to poll for?
3. Does the drain timeout apply per request or per connection?
4. When the timeout expires, does the LB close connections or merely stop waiting?
5. How are sticky sessions and WebSockets handled during drain?
6. Do returning healthy targets undergo slow start?
7. If the entire pool becomes unhealthy, how does the LB behave?

Do not infer behavior from feature names. Check official documentation and test in staging with simulated traffic.

### 7.2. HAProxy

In HAProxy, backend servers can be placed into drain/maint state via the runtime socket or config/reload depending on management setup. Draining typically preserves existing connections while rejecting new ones per the selected mode's semantics. Verify the HAProxy version and health check, persistence, and client/server timeout configurations.

Do not edit the config file directly and assume the LB has applied it. Verify that the configuration loaded, along with runtime state, active sessions, and logs. When reloading HAProxy, understand graceful reload and old worker lifecycles.

### 7.3. Nginx

In Nginx, upstream membership and graceful reloads have specific semantics. Reloading configuration spawns new workers while old workers continue handling open connections before exiting. However, changing an upstream does not necessarily drain all existing connections immediately or resolve sticky sessions as expected. Verify active connections, keepalive caches, upstream retries, and worker shutdown behavior.

If Nginx acts as a local reverse proxy on each VM rather than a centralized LB, the drain process may differ. Distinguish edge LBs from host-local proxies.

### 7.4. Cloud Instance Groups / Autoscaling Groups

Instance groups may support rolling replacement, surge capacity, health-based replacement, and lifecycle hooks. Before relying on built-in mechanisms, verify:

- Are new machines created before old machines are deleted?
- Are lifecycle hooks available to drain targets?
- Are maximum unavailable or surge counts bounded?
- Do health checks use LB health or VM health?
- Are unhealthy VMs replaced automatically during rollout?
- Does rollback restore the exact image/template revision?

If an autoscaler can scale in during rollout, coordinate scale-in protection or maintenance policies to prevent VMs undergoing updates from being terminated unexpectedly.

## 8. Compatibility Between Old and New Versions

### 8.1. Two Versions May Coexist

During a rolling deployment, the cluster temporarily runs both v1 and v2. Both may read/write the database, publish messages, and call downstream APIs. Changes must therefore be backward/forward compatible during the overlap window.

Verify:

- Does the database schema support both old and new code?
- Do API requests/responses preserve the old contract?
- Do new enums/fields break parsing in old consumers?
- Are cache keys/serialization compatible?
- Do message queues support payload versioning?
- Can feature flags be toggled off without invalidating data?

### 8.2. Expand-Migrate-Contract

A common migration strategy:

1. **Expand:** add new columns/tables/fields in a way that keeps old code working.
2. **Deploy compatible code:** new code can read/write both old and new schemas during the transition.
3. **Migrate/backfill:** migrate data in batches with checkpoints and reconciliation.
4. **Switch reads/writes:** move to the new schema/fields once conditions are met.
5. **Contract:** drop old fields only in a subsequent release once no old consumers remain and the rollback window has closed.

Do not run destructive migrations before all old VMs have been drained from traffic and all old workers/consumers have stopped. Even after traffic shifts, old background processes or batch jobs may still use the old schema.

### 8.3. Messages and Background Workers

If API v2 publishes new messages while worker v1 is still running, payloads must remain compatible or use versioning/adapters. Consumers supporting the new schema can be deployed before producers; only then should new messages be emitted. On rollback, old workers must be able to process already-published messages, or a safe conversion/replay workflow must exist.

### 8.4. Sessions and Caches

If session state lives in local memory, draining a VM can drop sessions or force clients to log in again. Use a shared session store or stateless tokens where appropriate. Cache keys/serialized objects must be version-compatible; avoid changing cache formats without namespacing/versioning or a rollout plan.

## 9. Observing Rollouts by VM, Batch, and Release

### 9.1. Metrics to Track

| Metric | Meaning |
| --- | --- |
| Healthy target count | Number of VMs the LB considers healthy |
| Registered/draining target count | Progress of removing/returning machines to the pool |
| Request rate by target/version | Confirms traffic actually shifts to new machines |
| 4xx/5xx/timeout rate | Detects errors by release/route |
| p50/p95/p99 latency | Detects latency and tail-latency regressions |
| Active connections/in-flight requests | Determines whether draining is complete |
| Drain duration / forced close count | Evaluates drain timeouts |
| CPU, memory, disk, network | Detects saturation on remaining serving machines |
| Dependency latency/errors | Detects whether candidates increase downstream load |
| Queue lag/redelivery | Impact on workers/background jobs |
| Version/image digest | Distinguishes old and new machines |

Metrics should use bounded-cardinality labels such as service, release version, zone, and target group. Per-request/connection IDs belong in logs/traces rather than metric labels.

### 9.2. Logs and Traces

Record:

- Release ID, version, image/package digest, and config revision.
- VM ID, zone, LB target ID, and batch number.
- Timestamps for deregister, drain start/end, service stop/start, and register.
- Hook/shutdown outcomes, active request counts, and errors.
- Trace ID/span ID for requests that were reset, timed out, or retried.
- Business events and reconciliation if transactions have uncertain outcomes.

Annotate deployment events on dashboards to correlate when each batch leaves/enters the pool with error rates, latency, and capacity.

### 9.3. Quality Gate After Each Batch

Proceed only when:

- Healthy target count meets `minHealthyTargets`.
- Candidates have sufficient request samples and observation duration.
- Error rates and latency are within absolute thresholds.
- Regressions relative to baseline/Stable are within limits.
- Capacity and dependency saturation remain safe.
- No critical business invariants are violated.
- Log/metrics pipelines are fresh with reliable version mapping.

If telemetry is missing or traffic is too low, the status is Hold/Unknown, not Pass. Never advance a rollout based on flat dashboards when exporters or LB metrics are broken.

## 10. Rolling Back When a Batch Fails

### 10.1. Rolling Back a Single VM

If only one VM fails startup/health:

1. Keep the VM out of the LB.
2. Collect logs, package/image digest, config, and startup errors.
3. Restore the previous artifact/config or replace with a VM from a known-good image.
4. Run local readiness and smoke tests.
5. Re-register once the target is healthy.
6. Pause the next batch and investigate the root cause.

### 10.2. Regression After VMs Receive Traffic

If a batch has been registered and begins receiving traffic, and errors/latency exceed thresholds:

- Halt the rollout and stop promoting subsequent batches.
- Drain the candidates from the LB following the drain procedure.
- Shift traffic back to stable targets.
- Inspect in-flight requests/tasks and side effects.
- Roll back the artifact or roll forward if schema/data are incompatible.
- Verify SLOs and business invariants before proceeding.

Do not kill a VM immediately upon an alert if it is still processing transactions; use proper containment and draining to avoid secondary failures.

### 10.3. Rollback Is More Than Swapping Binaries

Rollback must check:

- Does the config revision revert to the right state?
- Are database migrations compatible with the old code?
- Can cache/session formats still be read?
- Do old workers support new messages?
- Have side effects like payments/webhooks/emails already fired?
- Have LB routing/target weights reverted properly?
- Will automation/GitOps re-deploy the faulty release?

If schemas were already contracted or data written under new semantics, rolling forward/adapting may be safer than rolling back code. Preserve release identities and evidence to avoid accidentally redeploying a broken artifact.

## 11. Common Failure Modes

### 11.1. Draining Too Many Machines Simultaneously

Large batches reduce remaining capacity, spike CPU/connection pools, and degrade p99 latency. Fix this by recalculating capacity against peak demand, shrinking batches, and reserving margin for an unexpected target failure.

### 11.2. LB Reports Deregistered While Connections Persist

Deregistration generally stops new routing per LB semantics, but old connections can survive until timeout expiry. Monitor active connections and drain states rather than relying solely on the deregister call returning.

### 11.3. Health Checks Pass Too Early

Ports open before the app finishes loading configs/caches or connecting to essential dependencies. Separate startup/local readiness, run smoke tests, and register only after serving conditions are met.

### 11.4. Deep Health Checks Mark the Entire Pool Unhealthy

Readiness calls external databases/APIs; a slow shared dependency makes every VM fail probes simultaneously. Keep local readiness lightweight, monitor dependencies separately, and define degraded modes.

### 11.5. Drain Timeout Shorter Than Longest Request

Long upload, export, or transaction requests get severed when the LB drain timeout expires. Define request deadlines, support safe client retries or move long workloads to async jobs; align timeouts with SLOs and protocols.

### 11.6. Sticky Sessions Pin Clients to Old VMs

Clients keep hitting draining targets due to persistence/session affinity. Check policies, affinity durations, and deregistration behavior; use reconnect mechanisms or shared session state if needed.

### 11.7. Automation Continues Despite Batch Failure

Pipelines might ignore single-host failures or treat task timeouts as warnings and move to the next batch. Configure fail-fast, `max_fail_percentage`, explicit gates, and durable state; never let the controller treat `UNKNOWN` as `PASS`.

### 11.8. VMs Registered Before Warm-up Finishes

Health endpoints return 200 prematurely while caches are cold or pools unstable. Add startup readiness and slow start, and watch p95/p99 as traffic ramps.

## 12. Platform-Specific Implementation Examples

### 12.1. Self-Managed VM Cluster with HAProxy

A conceptual workflow:

1. Use the runtime API/socket or controlled automation to place the server into drain mode.
2. Monitor remaining sessions/connections and wait until threshold or timeout.
3. Stop the service via systemd with an appropriate `TimeoutStopSec`.
4. Update packages/images and configuration.
5. Start the service and verify local readiness.
6. Return the server to traffic-receiving state and verify health.

If modifying HAProxy config files, validate syntax before reloading and verify runtime state afterward. Avoid using `disable` if its semantics immediately drop active connections when draining is intended.

### 12.2. VM Cluster Behind a Cloud Load Balancer

A common workflow:

1. Call the API to deregister targets from the target group/backend pool.
2. Poll target state until `draining`/`unused` or the product's equivalent state.
3. Wait for connection draining/deregistration delay and app in-flight counts.
4. Update the VM image/package.
5. Verify services, agents, health endpoints, and dependencies.
6. Re-register targets.
7. Wait for health checks to pass and gradual traffic warm-up.

Exact state names and polling methods must come from the specific cloud LB documentation. A successful API response may only acknowledge request receipt, not confirm the target is out of rotation.

### 12.3. Instance Group Rolling Replacement

Instance groups can provision new VMs from a new template/image before scaling down old VMs. This usually requires sufficient surge capacity and quotas. Verify:

- New template revision and image digest.
- Maximum surge and maximum unavailable VMs.
- Health checks before an instance is considered available.
- Lifecycle hooks to drain old targets.
- How template revision rollback works.

Do not let autoscaler scale-in terminate VMs holding active sessions or tasks without lifecycle draining.

## 13. Batch Rolling Update Runbook

| Step | Action | Completion Criteria |
| --- | --- | --- |
| 1. Preflight | Verify release, capacity, pool health, rollback, and data compatibility | All initial gates pass |
| 2. Select batch | Choose VMs by zone/rack and capacity | No failure-domain policy violations |
| 3. Deregister | Remove target from LB | LB confirms appropriate drain/deregister state |
| 4. Drain | Wait for existing connections, requests, and tasks | Active count drops to safe threshold or timeout policy triggers |
| 5. Update | Stop service and install new artifact | Package/image/config matches release record |
| 6. Start/verify | Start up, run readiness, smoke, and business checks | Target locally healthy |
| 7. Register | Return target to pool | LB health passes, traffic weight correct |
| 8. Observe | Monitor sufficient samples/window | Error/latency/capacity/business gates pass |
| 9. Continue/stop | Advance to next batch or pause/roll back | Decision and evidence recorded |
| 10. Close | Verify entire pool on same release, archive audit | Release record complete |

### 13.1. Immediate Rollout Stop Conditions

- Healthy target count drops below `minHealthyTargets`.
- Error rates or p95/p99 exceed hard thresholds.
- Dependency saturation or connection pools reach dangerous limits.
- A critical business invariant is violated.
- Running artifact/config cannot be verified.
- Repeated drain or startup timeouts across multiple VMs.
- Telemetry pipeline loses data, rendering quality gates unreliable.

When stopping, stabilize the pool state, prevent automation from launching the next batch, and notify owners. Never enlarge batches to "finish faster".

## 14. Pre-, During-, and Post-Rollout Checklist

### Before Rollout

- [ ] Artifact/version tested and identified by digest/checksum.
- [ ] Capacity model accounts for peak demand and headroom.
- [ ] Batch size and failure-domain policy approved.
- [ ] LB health checks, deregistration, and drain timeouts tested.
- [ ] Application supports graceful shutdown and handles long-lived connections.
- [ ] Workers/schedulers have a separate drain procedure.
- [ ] Database/API/message compatibility verified.
- [ ] Rollback/roll-forward plan and release owner assigned.
- [ ] Dashboards display metrics by VM, version, zone, and target group.

### During Rollout

- [ ] Drain only one batch within capacity limits.
- [ ] Wait for LB drain confirmation, not just the deregister command.
- [ ] Verify active connections/tasks before stopping the service.
- [ ] Verify artifact/config after update.
- [ ] Register only after local readiness and smoke tests.
- [ ] Use slow start/weight ramping if warm-up is required.
- [ ] Observe sufficient request samples and duration.
- [ ] Pause when gates are Hold/Unknown/Fail.

### After Rollout

- [ ] All targets healthy and running the exact release digest.
- [ ] Error rates/latency/capacity stable across zones.
- [ ] Queues, tasks, sessions, and side effects reconciled.
- [ ] No unexpected VMs stuck in drain/maintenance.
- [ ] Automation/GitOps desired state synchronized.
- [ ] Release record, timeline, and quality gate results archived.
- [ ] Action items logged if false positives or abnormal draining occurred.

## 15. Practice Exercises

### Exercise 1 — Calculate Batch Size

A pool has 15 VMs, each safely serving 60 requests/second. Expected demand during rollout is 500 requests/second and the utilization ceiling is 75%. Calculate the minimum VMs to retain in the pool and the maximum batch size under the simple model. Then recommend an initial batch size allowing one extra reserve VM.

**Hint:** effective capacity per VM is 45 requests/second; at least `ceil(500/45) = 12` VMs are needed. Under the model, at most 3 VMs can be drained; reserving one VM for failure, the initial batch should be smaller, e.g., 1–2 VMs.

### Exercise 2 — Target Deregistered Yet Requests Still Arrive

Automation receives a success response from the deregister API. For the next 4 seconds, requests continue reaching the VM. List at least three causes and what data to inspect.

**Hint:** the API only acknowledged the request; propagation to proxies/LBs is incomplete; existing keep-alive/HTTP2 connections remain open; sticky sessions; WebSockets. Inspect target state, active connections, LB access logs, and app in-flight counts.

### Exercise 3 — Readiness and Health Checks

A service on a VM returns 200 on `/health` as soon as the process starts, but requires 20 seconds to warm caches and open database pools. The LB registers the target immediately, spiking p99 latency. Propose a health model and remediation sequence.

**Hint:** separate startup/local readiness from liveness; return Ready only after required initialization; run smoke tests; register after readiness; use slow start to ramp traffic gradually. Dependency diagnostics should not trigger probe storms.

### Exercise 4 — Long Requests and Drain Timeout

An export request can run for 3 minutes, while the LB drain timeout is 60 seconds. Propose ways to reduce request resets without holding VMs indefinitely.

**Hint:** move exports to async jobs, enforce request deadlines, support resume/download tokens, or choose drain timeouts aligned with policy. Client retries must be idempotent; avoid extending timeouts indefinitely by default.

### Exercise 5 — Rolling Update with Migration

Version v2 adds a new column and begins writing data to it while some v1 VMs are still serving. Determine a safe migration/deployment sequence and rollback conditions.

**Hint:** expand schema first, ensuring v1 does not break when the new column exists; deploy compatible code; backfill and reconcile; switch reads/writes; contract the old column only after all v1 VMs/workers are gone and the rollback window closes. Inspect new data before rolling back code.

## Key Takeaways

- Rolling deployment replaces VMs in batches; batch size must be based on capacity, peak demand, and failure-domain headroom.
- Removing targets from the LB is a distinct step before stopping/updating VMs; a successful deregister API call does not guarantee draining has finished.
- Connection draining gives existing requests/connections time to finish; HTTP/2, WebSockets, and sticky sessions require dedicated policies.
- Readiness must reflect serving ability; overly deep health checks can eject the entire pool from routing.
- Register VMs only after startup, readiness, smoke tests, and verifying the artifact/config match the release.
- After each batch, observe sufficient samples/windows and proceed only when quality gates pass.
- VMs running workers must stop accepting tasks and checkpoint/ack/release leases independently of LB draining.
- While v1/v2 coexist, database, API, cache, and message contracts must remain compatible.
- Rollback must check schemas, side effects, sessions, queues, and desired state—not merely swap binaries.
- Record release IDs, digests, batches, target states, metrics, and decisions for investigation and auditing.
