# Choosing Fault Injection Level: Call, Process, Container, or Network

*Chapter: Controlled Fault Injection*

In the VALIDATION_TESTING_TYPE_RELIABILITY_TEST module, reliability testing evaluates how a service maintains quality when dependencies degrade, processes stop, hosts or containers fail, networks are disrupted, and data requires recovery. Fault injection introduces an intentional fault condition to test detection, isolation, handling, and recovery mechanisms. A critical decision when designing an experiment is **choosing the right fault injection level**: at a call, within a process, at the container level, or on the network path.

Each level targets a different boundary and produces different types of evidence. Slowing down a database call can test client timeouts and retries; stopping a process can test handling of in-flight work; stopping a container can test restart policies and orchestration; creating a network partition can test timeouts, quorum, and behavior when nodes cannot communicate. Choosing too broad a level can break multiple components at once, making root cause hard to isolate. Choosing too narrow a level may fail to trigger the mechanism the team wants to verify.

This lesson explains how to distinguish the four fault injection levels, select a level based on hypothesis and failure mode, constrain blast radius, collect evidence, and verify state after fault removal.

## 1. The four fault levels and impact boundaries

### 1.1. Call-level fault injection

Call-level injection targets a specific invocation or communication boundary between two components. Injection points typically reside in a client wrapper, test double, application proxy, or middleware capable of identifying requests.

Scenarios that can be simulated:

- A dependency call is delayed by an added duration.
- A specific request times out or is rejected.
- A dependency returns 5xx, 429, or a defined business error code.
- A response misses fields, violates schema, or contains invalid values.
- A connection closes before the client receives the response.
- A response is lost after the server-side operation may have committed.
- Only a percentage of requests or a specific key/tenant group receives errors.
- A dependency returns stale results or transient errors per a script.

Call-level injection usually has narrow scope and high repeatability. It is well-suited for testing timeout, retry, circuit breaker, fallback, idempotency, and indeterminate-state handling in the calling service.

Limitations: simulating call-level errors does not necessarily test the network stack, DNS, TLS, real sockets, process restarts, or internal dependency behavior. If an in-app stub returns a timeout immediately, the team has not proven the client handles an actual TCP connection reset properly.

### 1.2. Process-level fault injection

Process-level injection targets a running OS process. The goal is to test behavior when a process is stopped, hung, fails to make progress, or restarts.

Common scenarios:

- Abruptly terminating a process while it handles requests.
- Sending a shutdown signal to test graceful termination.
- Forcing a process exit under a controlled error condition.
- Pausing or slowing a process to test timeouts and watchdogs.
- Generating in-process resource pressure to test memory/worker exhaustion.
- Restarting a worker while messages are being processed.
- Testing restart loops and time from startup to readiness.

Process-level injection is suited for verifying:

- Are in-flight requests or messages lost, or safely retried?
- Is in-memory-only state reconstructed?
- Does the supervisor detect the stopped process and restart it?
- Does readiness turn on only after the process is genuinely ready?
- Can interrupted work be resumed without creating duplicate effects?
- Does one failing worker affect other processes or threads?

Limitations: stopping a process does not automatically test whether the container runtime or orchestrator replaces the container, reschedules it to another node, or handles volumes. Those behaviors belong to container or infrastructure scope.

### 1.3. Container-level fault injection

Container-level injection targets the deployment unit managed by a container runtime or orchestrator. A container may hold one main process or multiple sidecar/helper processes depending on architecture.

Scenarios that can be tested:

- Stopping or deleting a container in a test environment.
- Causing a container to restart according to its configured restart policy.
- Applying CPU or memory limits to test throttling/OOM behavior.
- Transitioning a container to unready to test readiness probes and traffic routing.
- Testing container eviction or rescheduling in permitted scenarios.
- Testing volume mounts, filesystems, or ephemeral data when a container is recreated.
- Testing sidecars or helper processes when the container unit changes.

Container-level injection fits hypotheses involving:

- Restart policies, liveness/readiness probes, and orchestration.
- Load balancers removing unhealthy instances from traffic.
- Schedulers moving workloads to other nodes.
- Remaining capacity when a replica is lost.
- Resource limits and behavior during container OOM kills.
- Volume lifecycle, secret/config mounts, and ephemeral data.
- Rolling replacement or deployment recovery.

Limitations: stopping a container is not equivalent to host failure. Other containers on the same host may keep running. A single container restart also does not prove fault tolerance when an entire node or zone is lost.

### 1.4. Network-level fault injection

Network-level injection targets the transport path or routing reachability between components. Faults can apply by direction, endpoint, port, subnet, node, or a fraction of traffic.

Common scenarios:

- Increasing latency or jitter.
- Dropping a percentage of packets.
- Limiting bandwidth.
- Resetting or refusing connections.
- Blocking one-way or two-way connectivity.
- Creating a partition between two nodes or two groups of nodes.
- Making DNS lookups slow or unresolvable.
- Inducing connection failures during TLS handshakes.
- Degrading only a single network path or segment.

Network-level injection is suited for testing:

- End-to-end timeouts and deadlines.
- Retries, backoff, and circuit breakers under unstable network conditions.
- Behavior when a request reaches the server but the response never returns.
- Quorum, leader election, and split-brain prevention.
- Reconnection, DNS refresh, and endpoint failover.
- Effects of latency, packet loss, and bandwidth saturation.
- Ability to sustain independent flows when one network path fails.

Limitations: network faults can affect multiple requests, services, and dependencies simultaneously. If scope is unconstrained, a small network fault can escalate into a wide outage. The injection point and traffic direction must be chosen precisely.

### 1.5. Diagram of impact layers

~~~mermaid
flowchart TD
    A["Client / caller"] -->|Call-level fault| B["A specific invocation"]
    B --> C["Application process"]
    C -->|Process-level fault| D["Process stop / hang / restart"]
    C --> E["Container runtime"]
    E -->|Container-level fault| F["Container stop / eviction / resource limit"]
    C --> G["Network path"]
    G -->|Network-level fault| H["Latency / loss / reset / partition"]
    C --> I["Dependency"]
    D --> J["Observe failure and recovery"]
    F --> J
    H --> J
    B --> J
~~~

The diagram shows primary points of impact. In a real system, a fault at a lower layer can manifest as an error symptom at a higher layer. For example, a network partition can cause process timeouts; a container restart can cause callers to observe connection resets.

## 2. Selecting fault level based on the hypothesis

Do not pick an injection level merely because a tool makes it easy. Start from the failure to prevent, then work backward to the minimal fault sufficient to trigger the relevant mechanism.

Examples:

- To test bounded retries when an external API returns 503, choose call-level.
- To verify whether a worker safely handles in-flight messages on a crash, choose process-level.
- To verify the orchestrator replaces a container and updates readiness routing properly, choose container-level.
- To test whether two nodes unable to communicate avoid split-brain, choose network-level.

### 2.1. Quick selection matrix

| Question to answer | Starting level | Key evidence |
|---|---|---|
| Does the client handle timeout/5xx/429 properly? | Call-level | Retry count, deadline, circuit breaker, response, and transaction state |
| What if the response is lost after server commit? | Call-level or controlled network-level | Transaction ID, idempotency, commit state, and status lookup |
| Does a worker crash mid-message lose or duplicate tasks? | Process-level | Process event, message ID, acknowledgement, and business effect |
| Does the supervisor restart the process and enforce readiness? | Process-level | Exit reason, restart timeline, readiness, and probes |
| Does the orchestrator replace the container and shift traffic? | Container-level | Container event, scheduler, endpoint membership, and probes |
| Is the workload rescheduled when a container/node unit is removed? | Container-level; node-level if host loss must be verified | Placement, capacity, service availability, and resource state |
| How does the service handle packet loss or latency? | Network-level | RTT, retransmissions, timeouts, client/server traces |
| Does the cluster preserve quorum when two node groups partition? | Network-level | Membership, term/epoch, quorum, leader, and write results |
| Are DNS/TLS or routing errors detected properly? | Network-level | DNS/TLS events, connection errors, endpoints, and alerts |

The starting level should be the narrowest level capable of testing the hypothesis. Once logic at that boundary is clear, expand to execution or infrastructure layers to verify underlying mechanisms.

### 2.2. Level selection rules

You can follow this decision sequence:

1. **Is the failure within the contract of a single call?** Start with call-level.
2. **Do you need to test in-memory state or in-flight work when a process dies?** Choose process-level.
3. **Do you need to test the runtime/orchestrator, restart policies, readiness, or placement?** Choose container-level.
4. **Do you need to test inter-node communication, routing, DNS, packets, or partitions?** Choose network-level.
5. **Do you need to test multiple layers at once?** Run single faults first for a causal baseline, then design combined scenarios.

Do not inject faults at multiple layers simultaneously on the first run. If you stop a container, block the network, and induce dependency timeouts all at once, the team cannot tell which mechanism caused a failure or which prevented impact.

## 3. Call-level fault injection

### 3.1. Choosing the exact call and response type

Specify the exact calling service, dependency, operation, endpoint, or message type. Document request selection criteria—such as a single route, a test tenant, a request ID, or a small percentage of requests.

Usable fault types:

| Fault | Test objective | What to observe |
|---|---|---|
| Latency injection | Deadlines, timeouts, and queue behavior | Call duration, pool wait, end-to-end latency |
| Timeout | Handling missing outcomes | Retries, cancellation, transaction lookup |
| 5xx | Transient dependency errors | Backoff, retry budget, circuit breaker |
| 429/throttling | Respecting quotas and Retry-After | Retry timing, request amplification |
| Malformed schema response | Validation and contract handling | Error classification, fallback, alerts |
| Missing-field response | Handling incomplete data | Default behavior, business invariants |
| Connection close | Handling dropped connections | Retry safety, operation state |
| Lost response after commit | Indeterminate transaction state | Idempotency, lookup by transaction ID |

Call-level injection should carry a scenario code identifiable in logs and traces. If only a subset of requests is injected, record total eligible requests, selected requests, and actually impacted requests.

### 3.2. Timeout does not mean the operation did not occur

A critical case occurs when the server commits, yet the response never reaches the client. The client sees a timeout and does not know the final outcome. Retrying a non-idempotent operation can create duplicate transactions.

Scenario to verify:

1. Submit the operation with a unique transaction ID or idempotency key.
2. Allow the server to execute normally.
3. Inject a fault that delays or drops the response at the return boundary.
4. Verify the client does not assume the operation definitely failed.
5. Query status by identifier before retrying.
6. Verify only one valid business side effect exists in the end.

Evidence should include request ID, transaction ID, commit position, response status, retry count, and final record. This illustrates why call-level testing is highly valuable for correctness even without simulating a real network stack.

### 3.3. Verifying retries and circuit breakers

Do not merely check whether the client retries. Verify that:

- Retries apply only to errors classified as retryable.
- Retry counts are bounded.
- Backoff and jitter prevent synchronized retry storms.
- Overall deadlines are still respected.
- Requests do not retry blindly after a non-idempotent operation yields an unknown outcome.
- Circuit breakers open at threshold, block new calls, and recover per policy.
- Fallbacks supply data and state compliant with the contract.
- Metrics reflect retries, breaker state, and fallback rates.

If retries multiply request volume to a dependency several-fold, protection mechanisms can turn a minor fault into an overload. Track both call counts and total business requests.

### 3.4. When is call-level insufficient?

Call-level is insufficient when the hypothesis depends on:

- Real sockets being reset or half-open.
- DNS or TLS handshakes.
- Packet loss or network partitions.
- Process crashes while holding locks or processing requests.
- Container termination by the runtime.
- Database replicas switching roles or losing quorum.

In those cases, move to network-, process-, or container-level. Retain the same business flow and transaction IDs so results can be compared.

## 4. Process-level fault injection

### 4.1. Choosing the process fault type

Process-level testing covers distinct states; do not treat all of them as a single type of crash.

| Fault type | Description | Mechanism to verify |
|---|---|---|
| Graceful shutdown | Process receives stop signal with time to finish | Stop accepting new work, drain/release tasks, close connections |
| Abrupt termination | Process is killed abruptly | Supervisor restart, in-flight handling, and recovery |
| Hang/freeze | Process is alive but makes no progress | Watchdog, timeouts, health detection |
| Worker starvation | A worker pool receives no resources | Pool sizing, queue limits, fairness |
| Memory pressure | Process approaches memory limit | OOM behavior, leak detection, restart |
| Restart loop | Process repeatedly starts then crashes | Backoff, alerts, readiness, and rollback |

Choose the fault type matching the hypothesis. To test graceful shutdown, do not use an abrupt kill. To test crash recovery, a clean shutdown may fail to produce the interrupted states you need to observe.

### 4.2. In-flight work and in-memory state

Before injecting, record in-flight requests or messages, transaction IDs, checkpoints, acknowledgement states, and start timestamps. After restart, check:

- Are unacknowledged tasks redelivered?
- Are tasks committed but unacknowledged reprocessed safely?
- Are locks, leases, or distributed ownership released?
- Are in-process caches rebuilt or refreshed?
- Do in-flight requests return contract-compliant errors?
- Does the new process receive traffic before required dependencies are ready?

For asynchronous workers, distinguish message received, processing, side effect committed, and acknowledged. Restarting between steps can cause duplicate or missing effects if commit/ack ordering is flawed.

### 4.3. Readiness and recovery time

Process running does not mean service ready. Verify these stages:

- Process is created.
- Runtime and configuration are loaded.
- Required dependencies are reachable.
- Migrations or warm-up finish.
- Consumer rejoins its group if applicable.
- Readiness probe succeeds.
- Load balancer begins routing traffic.
- Business probe completes successfully.
- SLIs and latency return within thresholds.

Measure RTO up to the defined business milestone, not just when the process gets a PID. If the system has multiple replicas, verify remaining capacity while one process is absent.

### 4.4. Scope and limits

Process-level targets only the selected process. Before running, confirm process ID/container identity and environment. Do not rely on generic process names that can collide across hosts. Use instance identifiers and run IDs in logs.

Do not stop control-plane processes, infrastructure agents, or shared components unless explicitly authorized in scope. Ensure restoration paths and authorized stop personnel are ready.

## 5. Container-level fault injection

### 5.1. Differences between processes and containers

A process is an OS execution unit. A container is an isolation and resource/process management unit managed by a container runtime and orchestrator. Stopping the main process may cause the runtime to restart the process or mark the container failed; deleting a container may trigger container recreation, rescheduling, or endpoint updates.

Therefore:

- Process tests focus on application and supervisor behavior.
- Container tests focus on workload lifecycle, runtime, probes, restart policies, scheduling, and traffic routing.
- Node/host tests are broader because they affect every workload on the host and represent a different failure domain.

### 5.2. Container-level scenarios

- Container stopped or replaced.
- Container OOM-killed due to memory limit.
- Sustained CPU throttling.
- Readiness probe fails and endpoint is removed from traffic.
- Container rescheduled per policy.
- Container restarts while a consumer has in-flight messages.
- Volume or filesystem mount behaves differently after container recreation.
- One replica removed from a deployment to verify remaining capacity.

For each scenario, record old/new container IDs, pod or workload ID, node, restart reason, probe events, endpoint membership, and when traffic shifted.

### 5.3. Verifying orchestration

Check:

- Did the runtime detect the stopped or unhealthy container accurately?
- Did the restart policy match the exit type?
- Did the orchestrator create a replacement?
- Did the scheduler choose a node with sufficient capacity?
- Did readiness prevent traffic from reaching an unready container?
- Did the endpoint list/load balancer update promptly?
- Did remaining replicas handle the load?
- Were persistent volumes re-mounted properly?
- Was ephemeral data lost by design and regenerated?

A deployment can show the desired replica count yet still fail to serve traffic if the new container is not ready or dependencies are not connected. Use business probes and ingress telemetry to pinpoint true recovery time.

### 5.4. Resource limits and OOM

Container limits can cause CPU throttling or process OOM kills. Tests must document limits, requests, memory usage, CPU throttling, exit reasons, and restart counts.

Do not lower resource limits on shared or production workloads without authorization. Use a dedicated test workload with defined limits. If the goal is testing memory leaks, distinguish an in-process leak from an OOM caused by setting the container limit too low.

## 6. Network-level fault injection

### 6.1. Choosing the injection point

Network faults can be applied at several points:

- Client-side network namespace.
- Proxy or service mesh between two services.
- Network interface of a test node.
- Route between two subnets or zones.
- DNS resolver or name-resolution layer.
- Gateway or load balancer.
- Link between primary and replica.

The injection point determines which component observes the fault. Blocking outbound traffic from a client differs from blocking inbound traffic to a server; a one-way partition differs from cutting both directions.

Specify source, destination, protocol, port, direction, traffic percentage, and duration. To test a single dependency, scope the fault to that endpoint rather than blocking the node's entire network.

### 6.2. Types of network faults

| Fault | Symptom | What to verify |
|---|---|---|
| Latency | Requests arrive or responses return slowly | Deadlines, timeouts, queues, and tail latency |
| Jitter | Delay fluctuates across packets/requests | Buffering, timeout stability, and retries |
| Packet loss | A fraction of packets is dropped | Retransmissions, connection resets, and throughput |
| Bandwidth limit | Transmission rate is capped | Backpressure, queues, and response time |
| Connection reset | Connection closes unexpectedly | Reconnects, retries, and transaction outcomes |
| One-way partition | Only one direction of traffic is blocked | Heartbeats, acknowledgements, and uncertain states |
| Two-way partition | Both sides cannot communicate | Quorum, leader election, and split-brain prevention |
| DNS failure | Fails to resolve or returns stale endpoints | Resolvers, cache TTL, and endpoint refresh |
| TLS failure | Handshake or certificate validation fails | Error classification, alerts, and secure connections |

### 6.3. Partitions and consistency

Network partitions are especially critical for distributed systems. Two node groups can lose heartbeat or replication messages. If both sides continue accepting writes without proper quorum/ownership checks, data can diverge.

Define the system's policy upfront:

- Which node group retains write authority?
- When quorum is lost, which operations must be rejected?
- Is an isolated node permitted to serve reads?
- How are leader/lease/term determined and expired?
- Once the network heals, how is data synchronized or conflict-resolved?
- Which logs and states prove no split-brain occurred?

Do not conclude a cluster is safe just because an endpoint still returns responses. Verify leader identity, epoch/term, quorum, write results, and post-partition data reconciliation.

### 6.4. DNS and TLS faults

DNS failures can cause clients to stick to stale addresses, fail to connect, or resolve slowly. TLS failures occur when certificates expire, hostnames mismatch, or handshakes are disrupted.

Capture resolver settings, DNS responses, TTLs, selected endpoints, TLS handshake results, and relevant certificate metadata. Never disable certificate verification to make a test pass. The goal is to confirm clients reject invalid connections and alerts carry sufficient context.

## 7. Comparing scope and risk across levels

| Attribute | Call-level | Process-level | Container-level | Network-level |
|---|---|---|---|---|
| Typical scope | One call/operation | One process | One container/workload | One flow or network segment |
| Repeatability | High if selection criteria are stable | High if process identity is clear | Depends on orchestrator and placement | Depends on topology and injection point |
| Typical mechanisms tested | Retries, timeouts, fallbacks | Crash recovery, in-flight work | Restarts, readiness, scheduling | Timeouts, quorum, reconnects |
| Data impact | Can create indeterminate commit state | Can lose in-memory state | Can affect volumes/ephemeral state | Can create indeterminate write/ack state |
| Blast radius | Usually narrow | One process and direct callers | One workload unit; may affect replica capacity | Can be wide if injection point is unconstrained |
| Primary evidence | Call traces, retries, transactions | Process events, restarts, task states | Container events, probes, scheduler | Network telemetry, membership, routes |
| Not proven by this level | Real infrastructure/protocols | Orchestration and host failures | Host/zone loss | Internal process logic on crash |

This table describes typical scopes. Actual blast radius depends on shared dependencies, topology, and how the fault is applied. A shared call-level proxy can impact multiple services; a network rule scoped to a single dedicated endpoint can have a narrower scope.

## 8. Designing tests for each level

### 8.1. Start with a baseline

Before fault injection, run the same business flow under normal conditions. Record:

- Build, configuration, topology, and replica count.
- Request mix, load, concurrency, and duration.
- SLIs, p95/p99 latency, and throughput.
- Process/container/host resources.
- Dependency health, connection pools, and queues.
- Transaction inventory or message IDs.
- Business probes and data invariants.

Baselines distinguish fault impact from background variance. If the system is already abnormal before injection, flag or investigate before continuing.

### 8.2. Writing a hypothesis for a fault level

Each scenario should specify:

1. Failure to prevent or observe.
2. Injection level and target component.
3. Request/process/container/network-path selection condition.
4. Intensity, percentage, duration, and start trigger.
5. Expected intermediate errors.
6. Allowed and forbidden service behaviors.
7. Metrics, logs, traces, and data to capture.
8. Stop conditions and fault-removal method.
9. Recovery and reconciliation criteria.

Example: "When an inventory call times out for up to 2 seconds, the ordering service must finish the request within its overall deadline, retry at most twice, create no duplicate orders, and record state clearly if commit outcome is indeterminate."

### 8.3. Run a single fault first

Vary only one fault variable in initial runs. For instance, increase latency on one dependency without simultaneously stopping processes or blocking the network. This isolates causal chains and tests mechanisms at the intended layer.

Once individual faults are understood, justified combined interactions can be tested—such as database latency paired with a process restart. When combining, specify the order, timing, and target of each fault.

### 8.4. Record a unified timeline

Every run needs a run ID and fault ID. Record these milestones:

- Baseline start/end.
- Fault enabled.
- First error appeared.
- Failure at service boundary.
- Alert triggered.
- Mitigation/failover started.
- Injector removed.
- Service restored.
- Fully recovered.
- Data reconciliation completed.

Use UTC timestamps to correlate logs across components and monotonic clocks to measure durations within a single process. If clock skew exists, note the uncertainty.

## 9. Examples of choosing level by practical scenario

### Example 1: Payment API times out

**Question:** When the payment provider fails to respond on time, does the system avoid submitting duplicate charges?

- **Best starting level:** call-level.
- **Fault:** timeout or dropped response after the provider may have processed the charge.
- **Expected error:** client-side transaction status is unknown.
- **Failure to prevent:** double charging or reporting false success.
- **Evidence:** payment ID, idempotency key, request/trace ID, provider response, transaction status.
- **Pass criteria:** client looks up status or retries safely; only one valid charge exists.

If real TCP resets need verification, expand to network-level. Do not use a process kill if the hypothesis concerns only response timeouts.

### Example 2: Worker dies while processing a message

**Question:** When a consumer process stops after writing data but before acknowledgement, does message redelivery create duplicate side effects?

- **Best level:** process-level.
- **Fault:** stop the worker at a defined point in the processing flow.
- **Expected error:** message is unacknowledged while the business write may have committed.
- **Failure to prevent:** duplicate effects or lost messages.
- **Evidence:** message ID, offset, transaction ID, process exit, redelivery count, and target records.
- **Pass criteria:** message is safely reprocessed; final data matches once-only business semantics.

To verify the orchestrator automatically replaces the container after the process crash, add container-level in a separate run.

### Example 3: An application container replica is removed from traffic

**Question:** When an application container restarts, does the load balancer stop routing traffic to it and do remaining replicas hold sufficient capacity?

- **Best level:** container-level.
- **Fault:** stop or replace one container in a test deployment.
- **Expected error:** ready endpoint count drops; capacity dips temporarily.
- **Failure to prevent:** traffic continuing to unready containers or critical flows breaching SLO.
- **Evidence:** container ID, readiness transitions, endpoint list, replica count, request rate, and latency.
- **Pass criteria:** traffic goes only to ready instances, service stays within limits, and the replacement replica serves once probes pass.

Verifying full node loss is a separate host-level test.

### Example 4: Two database nodes are network-partitioned

**Question:** When primary and standby lose communication, does the system prevent both sides from accepting writes?

- **Best level:** network-level.
- **Fault:** directional, scoped partition between test nodes.
- **Expected error:** replication lag, missed heartbeats, or quorum shift.
- **Failure to prevent:** split-brain, conflicting writes, or acknowledged writes lost beyond RPO.
- **Evidence:** network events, leader term, quorum, LSN, transaction inventory, and reconciliation.
- **Pass criteria:** only the authorized side continues accepting writes; after healing, data converges and RPO/RTO are verified.

This is a high-impact scenario requiring an environment with representative topology and explicitly approved scope.

## 10. Blast radius control and stop conditions

Fault injection must have explicit boundaries. Before running, specify:

- Permitted environment, cluster, namespace, tenant, and nodes.
- Target service, dependency, endpoint, process, or container.
- Maximum percentage of requests or count of affected replicas.
- Maximum fault intensity and duration.
- Permitted test traffic or test data.
- Observers and personnel authorized to abort.
- How to disable the injector, roll back rules, and restore state.
- Shared systems that could experience indirect impact.

### 10.1. Observable stop conditions

Example stop conditions:

- Critical flow error rate exceeds safety threshold.
- p99 latency exceeds limit over a defined window.
- Ready replica count drops below minimum.
- Queue age or backlog exceeds limit.
- Signs of data loss, duplicate effects, or broken invariants appear.
- Fault leaks to out-of-scope tenants, endpoints, or nodes.
- Telemetry is lost, preventing impact observation.
- Injector cannot be removed or recovery state is indeterminate.

Each condition must map to a concrete action: stop injector, restore routes, halt load generation, or page an operator. Never start an experiment without testing the stop path first.

### 10.2. Checks after removing the fault

After turning off the injector, verify:

- Rules or proxies have returned to initial state.
- Processes/containers are stable with proper readiness.
- Endpoints and routes have updated.
- Dependencies have reconnected and replication has caught up.
- Retry queues and backlogs have drained.
- Pending transactions have been queried or safely replayed.
- No missing, duplicated, or invariant-violating data exists.
- SLIs and latency have returned within defined thresholds.
- No residual alerts or restart loops caused by the test fault remain.

Record service-restored and fully-recovered timestamps separately if backlogs or data sync persist after the API resumes responding.

## 11. Evidence to collect per level

| Injection level | Evidence at injection point | Evidence at SUT | Recovery evidence |
|---|---|---|---|
| Call-level | Call ID, fault ID, response type, latency/timeout | Retries, breaker, fallback, traces, and transaction state | Transaction outcome, call success, queues, and SLIs |
| Process-level | PID, signal/exit reason, stop timestamp | In-flight requests, worker state, restarts, and readiness | Process ready, messages/requests handled properly, data reconciled |
| Container-level | Container ID, runtime events, resource limits | Pod/endpoint membership, scheduler, probes, and replica capacity | Container replacement, traffic routing, service probes, and volumes/data |
| Network-level | Source/destination, direction, rule, latency/loss/partition | Connection errors, RTT, retries, quorum, and leader state | Connectivity restored, replica convergence, transaction reconciliation |

Attach run ID and fault ID to metrics/logs/traces where tooling supports it. Save both raw data and injector configuration. Without evidence that the fault was actually applied, you cannot conclude the test exercised the target condition.

## 12. Fault injection specification template by level

The following YAML template helps describe a single scenario. Pick one primary injection level per run and replace placeholders with confirmed values.

~~~yaml
experiment:
  run_id: "<unique-run-id>"
  service: "<service-name>"
  scenario: "<failure-hypothesis>"
  environment: "<approved-test-environment>"
  build: "<commit-or-version>"

injection:
  level: "call | process | container | network"
  target: "<specific-call-process-container-or-network-path>"
  fault_type: "<timeout-crash-restart-latency-partition...>"
  selector: "<request-id, instance-id, container-id or flow>"
  magnitude: "<latency, loss rate, resource limit or action>"
  duration: "<maximum duration>"
  start_condition: "<trigger condition>"
  fault_id: "<unique-fault-id>"

expected:
  internal_error:
    - "<expected intermediate state>"
  service_behavior:
    allowed:
      - "<allowed degraded behavior>"
    forbidden:
      - "<forbidden outcome>"
  protection:
    - "<timeout/retry/circuit-breaker/failover mechanism>"

scope:
  environment: "<namespace/cluster/zone>"
  maximum_affected_requests: "<limit>"
  maximum_affected_replicas: "<limit>"
  shared_dependencies: ["<dependency and constraint>"]

safety:
  stop_conditions:
    - "<observable stop condition>"
  stop_authority: "<role or person>"
  disable_method: "<how to remove injection>"
  recovery_runbook: "<reference>"

evidence:
  baseline: "<artifact reference>"
  injector_events: "<event reference>"
  metrics: ["<metric reference>"]
  logs_traces: ["<log/trace reference>"]
  transaction_inventory: "<reference>"
  reconciliation: "<method>"

assessment:
  injection_confirmed: "true | false"
  expected_error_observed: "true | false"
  user_visible_failure: "true | false"
  recovery_result: "pass | fail | inconclusive"
  rto_observed: "<duration>"
  rpo_observed: "<duration or not_applicable>"
  limitations: ["<evidence gap>"]
~~~

Do not leave values as `true` or `pass` by default without evidence. If a field does not apply, record `not_applicable`; if unmeasured, record `inconclusive` and explain.

## 13. Common mistakes

- **Choosing too broad a fault level:** blocking the entire network when only testing one dependency. Constrain by endpoint, direction, and required scope.
- **Using call stubs to claim network resilience:** stubs do not simulate real sockets, DNS, TLS, or partitions. Use network-level when the hypothesis requires it.
- **Using process kills to test orchestration:** a process restart does not prove containers get rescheduled or traffic shifts properly. Use container-level.
- **Using container stops to claim host failure resilience:** other containers may keep running on the same node. Run a dedicated host-level test when needed.
- **Failing to distinguish graceful and abrupt termination:** the two cases produce different in-flight states. Specify shutdown type clearly.
- **Injecting multiple faults simultaneously:** makes it hard to isolate causes and effectiveness of individual mechanisms. Run single faults first.
- **Failing to verify the fault was applied:** the injector may target the wrong instance or fail to match requests. Use fault IDs and injection-point telemetry.
- **Treating timeouts as failed transactions:** the server may have committed while the response was lost. Query status and enforce idempotency.
- **Skipping post-removal checks:** the service may still have backlog, replica lag, or restart loops. Monitor until fully recovered.
- **Ignoring network direction:** one-way and two-way partitions behave differently. Specify source, destination, and direction.
- **Lacking stop authority:** nobody is authorized to abort when impact exceeds expectations. Assign the responsible person before running.
- **Overgeneralizing results:** passing a call-level test does not prove container or zone failover. Tie conclusions strictly to the tested level.

## 14. Checklist for selecting and executing a fault level

- [ ] Failure to test and hypothesis are clearly described.
- [ ] Call, process, container, or network level matches the mechanism under verification.
- [ ] Injection point, target selector, direction, and scope are defined.
- [ ] Fault type, intensity, duration, and triggers are reproducible.
- [ ] Baseline and initial data state are saved.
- [ ] Only one primary fault is injected in a single run.
- [ ] Run ID, fault ID, and injection-point telemetry are present.
- [ ] SLIs, metrics, logs, traces, and transaction states are collected.
- [ ] Blast radius, load limits, and stop conditions are approved.
- [ ] Observers and personnel with stop authority are assigned.
- [ ] Injector disable method and recovery runbook are verified.
- [ ] After fault removal, process/container/network and dependencies return to proper state.
- [ ] Transactions, messages, queues, and data are reconciled.
- [ ] RTO/RPO and service-restored/fully-recovered milestones are recorded per criteria.
- [ ] Conclusions explicitly state the tested fault level and generalization limits.

Choosing the right fault injection level ensures an experiment answers the right question. Call-level tests responses at invocation boundaries; process-level tests crashes, in-flight state, and restarts; container-level tests workload lifecycle and orchestration; network-level tests communication, timeouts, and partitions. Starting with a narrow fault, maintaining controlled scope, recording evidence at both injection points and business boundaries, and reconciling post-recovery lets teams evaluate fault tolerance clearly and reproducibly.
