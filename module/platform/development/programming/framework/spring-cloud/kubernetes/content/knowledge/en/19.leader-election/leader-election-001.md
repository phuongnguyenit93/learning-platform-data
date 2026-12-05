# What is leader election and which tasks need a single coordinator

## Objectives and context

In the **Leader Election** chapter of the **SPRING_CLOUD_KUBERNETES** module, leader election enables replicas to coordinate so that one replica holds the role of coordinating a group of tasks at a time according to the chosen protocol. The remaining replicas can continue serving other functions and stand ready to compete for leadership when a replacement is needed.

After this lesson, you can:

- Identify tasks that require a single coordinator in a Spring application running across multiple Pods.
- Explain the roles of candidate, leader, coordination lock, renewal, and leadership transfer.
- Distinguish leader election from HTTP load balancing, worker task distribution, and guaranteed exactly-once processing.
- Choose between leader election, CronJob, per-task claiming mechanisms, and letting every replica act independently.
- Determine the evidence needed to evaluate whether a failover actually succeeded.

The running scenario is `catalog-service` with three Pods. Each Pod serves the catalog lookup API. The application also needs to synchronize the catalog from an external source periodically. The development team wants multiple replicas to increase API availability, but only one party should trigger the shared sync cycle.

The examples are learning models. The runnable code snippet only logs output; the coordination section contains clearly marked pseudocode and must not be treated as a complete leader election integration.

## 1. The problem that appears when moving from one process to multiple replicas

With a single Pod, a `@Scheduled` method that invokes sync periodically seems to meet the requirement. When scaling up to three Pods, each process has its own `ApplicationContext` and its own scheduler. If they all contain the scheduled bean, all three can trigger the same kind of work.

Spring schedules callbacks on the corresponding bean instances; the documentation also notes that creating multiple instances of a class containing `@Scheduled` leads to multiple scheduled callbacks. Therefore, in a model where each Pod runs its own application instance, this annotation cannot be treated as a cluster-wide single schedule. [Spring Framework: Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-scheduled).

An illustrative timeline:

```text
10:00:00  Pod A: starts catalog sync
10:00:00  Pod B: starts catalog sync
10:00:01  Pod C: starts catalog sync
```

Consequences depending on business logic:

- The external source receives three calls for the same batch of data.
- Multiple processes overwrite checkpoints or create duplicate tasks.
- The external system's rate limit is consumed faster than expected.
- Logs and reports make it difficult for operators to distinguish a single processing run from three runs.

Not all parallel executions are wrong. If the work is designed to be partitioned and each Pod handles a distinct set of keys, parallel execution may be the exact requirement. Before adding leader election, clearly document what must be unique and within what scope.

### Approaches that easily cause misconceptions

| Approach | Actual scope | What to keep in mind |
| --- | --- | --- |
| Using `synchronized` or Java locks | Single JVM | Does not coordinate JVMs across different Pods |
| Setting a single-threaded scheduler pool | Single scheduler inside one process | There can still be one scheduler per Pod |
| Setting `replicas: 1` | Desired replica count for the workload | Reduces redundancy; replacement/rollout still requires handling in-flight tasks |
| Picking the Pod with the lowest name | Application convention | Requires handling membership changes and failures; name comparison alone is not a safe coordination protocol |
| Placing a Service in front of the Pods | Request path through the Service | Does not decide which Pod's internal scheduler is allowed to run |

Leader election is appropriate when you need multiple standby candidates while wanting a single shared coordination role to be explicitly granted.

## 2. Leader election is a scoped role

Terms to distinguish:

| Term | Meaning in this lesson |
| --- | --- |
| Candidate | A replica eligible to participate in the election |
| Leader | The candidate currently granted the coordination role within a group |
| Follower/standby | A candidate not currently holding the leader role; can take over when conditions permit |
| Lock/coordination record | The record used by candidates to coordinate leadership state |
| Renewal | The action of maintaining the currently held right according to the protocol |
| Leadership loss | The candidate is no longer permitted to continue acting as leader |
| Failover | The process of transferring coordination work to another candidate when needed |

The leader is not necessarily the oldest Pod, the strongest Pod, or the first by name. Winning criteria depend on the implementation; do not rely on those attributes if the protocol does not specify them.

In the example:

```text
Role scope: catalog sync coordination
Candidate group: three catalog-service replicas in the test environment
Coordination resource: one shared lock for the group
Leader-only tasks: triggering the sync batch and managing the shared checkpoint
Tasks for every Pod: serving lookup APIs, health checks, local cache if needed
```

A Pod can be the leader for the catalog sync role while holding no role in another election group. There is no automatic concept where one Pod becomes the leader for every feature in a namespace or every Spring application in the cluster.

### Defining the election group properly

For a design using a Kubernetes object as the lock, the group contract needs to specify at least:

```text
target cluster/API
lock resource type
lock namespace
lock name
logical role if the implementation distinguishes multiple roles
compatible implementation and record format
```

Having the same `spring.application.name` does not prove by itself that replicas are using the same lock. Two candidates configured with different lock names can become two leaders of two separate groups without competing with each other at all.

Conversely, two independent tasks mistakenly using the same lock can block each other from operating. When deploying multiple environments, isolate locks and permissions along environment boundaries; do not let staging compete with production.

## 3. Visualizing coordination via Lease

Kubernetes provides the `Lease` object in the `coordination.k8s.io` API group for coordination needs, including leader election. Fields such as holder identity and renewal time are observable data on the record. [Kubernetes: Leases](https://kubernetes.io/docs/concepts/architecture/leases/).

Conceptual flow of a Lease-based mechanism:

```mermaid
flowchart TD
    S[Application starts] --> C[Join as candidate]
    C --> A[Read and try to acquire shared lock]
    A -->|Did not win| W[Wait and retry per protocol]
    W --> A
    A -->|Granted| L[Enable coordination work]
    L --> R[Renew and monitor held leadership]
    R -->|Still valid| L
    R -->|Lost leadership| X[Stop starting new work]
    X --> P[Handle in-flight tasks per policy]
    P --> C
```

The return path to candidate depends on the lifecycle of the client and integration component; do not assume every library loops indefinitely exactly like the diagram. The diagram expresses the required responsibilities of the system, not a replacement for the implementation's API.

The key steps are:

1. Candidates read the coordination state.
2. A candidate attempts a write to acquire leadership; the API's concurrency control mechanism arbitrates concurrent writes.
3. The winning candidate is allowed to initiate the work tied to the leader role.
4. The leader maintains its right through renewals according to the client's rules.
5. When it no longer holds the right, it must stop leader-only behavior; another candidate only takes over under the protocol's conditions.

With a Lease, the expiration of a lock hold duration does not mean the Lease object will be deleted upon expiry. Do not add a separate process that continuously deletes the lock to make election work.

Do not mechanically apply the Lease renewal model to every legacy implementation that uses ConfigMap. You need to examine how the client actually detects that a leader is no longer valid and how it revokes leadership.

### There can be a gap with no useful leader

After A stops renewing, B may have to wait for takeover conditions, issue an API request, receive leadership, and initialize the work. During that interval, no replica performs useful coordination work.

```text
A stops renewing
  -> another candidate determines it can take over
  -> write to acquire leadership succeeds
  -> initializes the work loop
  -> processes the first piece of work
```

Leader election capability does not eliminate this interruption window. The design must account for handover latency and how tasks that became due during the gap are handled.

## 4. Tasks that commonly need a single coordinator

### 4.1. Triggering a shared synchronization batch

`catalog-service` needs to fetch a new data version from the external source and create a shared update batch. If all three Pods do this simultaneously, external call costs and created jobs can triple.

A coordinator can:

- Determine which source version needs to be synced.
- Create a stable job identity for that version.
- Distribute work to workers if the data volume is large.
- Write the shared checkpoint after progress is actually persisted.

Electing a coordinator does not mean forcing one Pod to process every catalog record by itself. The coordination part can be singular while data processing is split in parallel.

### 4.2. Maintaining a shared connection session or polling loop

An external source may only allow one subscription session per account, or the operations team may want to avoid multiple polling loops pulling the same change stream. The leader can manage that session while other candidates wait to take over.

You should check the source's requirements: if the source supports multiple consumers and partitions safely on its own, using that mechanism may be more appropriate than restricting the entire system to a single consumer.

### 4.3. Coordinating shared state

A reconcile loop may need to decide which task to create next from shared state. Choosing one coordinator simplifies preventing multiple processes from making the same decision simultaneously.

However, if decisions are independent per tenant or per partition, you can use a per-group coordinator or a per-key claiming mechanism. Do not force every tenant behind a single global leader when unnecessary.

### 4.4. An infrastructure component that already has leader-based HA

Configuration Watcher has an HA mode in supported versions: one replica actively watches the source while other replicas serve in standby. This is a close example within the module's scope of a feature that genuinely has a coordination need. Enable the Watcher's HA mode properly; do not just increase the replica count and assume they will coordinate automatically. [Spring Cloud Kubernetes: Configuration Watcher HA](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#high-availability).

### Quick evaluation table

| Task | Should leader election be considered? | What to verify |
| --- | --- | --- |
| Triggering a shared sync batch in a continuously running application | Yes | Batch uniqueness, checkpointing, and takeover behavior |
| Maintaining a mandatory single shared connection session | Yes | How sessions open/close and how a still-active old leader is handled |
| Coordinating job creation from shared state | Possibly | Is one coordinator needed, or is per-job claiming sufficient? |
| Serving HTTP APIs across multiple Pods | Usually no | Request load balancing and API availability |
| Populating each Pod's in-memory cache | Usually no | Does each process need its own cache? |
| Reading each application's own configuration | Usually no | Every replica still needs to receive its configuration |
| Processing many independent messages from a queue | Usually prefer the queue system's partitioning mechanism | Ack, retry, claim, and duplicate handling capability |
| Running an independent scheduled batch | Alternatives exist | Would a CronJob or dedicated scheduler fit better? |

## 5. Distinguishing from discovery, load balancing, and Pod health

Three concepts easily confused when placed together inside a Spring Cloud Kubernetes application:

| Capability | Question it answers | What it does not answer by itself |
| --- | --- | --- |
| DiscoveryClient | Where are the target instances and what metadata do they have? | Which instance holds the coordination role? |
| Service or Spring Cloud LoadBalancer | Which instance is this request routed to under the configuration? | Which Pod's internal scheduler is allowed to run? |
| Leader election | Which candidate is granted the group's coordination role? | Whether all HTTP requests must go through that Pod |
| Readiness/liveness | Does the Pod meet the designed health conditions? | Whether shared business work is progressing properly |

In the example, A, B, and C can all be healthy instances for serving lookup APIs. Only A holds the right to trigger synchronization. If B and C are configured to fail readiness simply because they are not the leader, the application loses most of its API serving capacity unnecessarily.

There is a dependency cycle to avoid: the election client waits for the Pod to become Ready before joining the election, while readiness waits for the Pod to become the leader. Such paired conditions can prevent the system from ever starting coordination work. Choose readiness conditions based on actual functionality and how the election client operates.

A Service also does not automatically read a leader election record to route all requests to the leader. If an API must be handled by the leader, design the routing path and behavior during leader transitions explicitly; do not infer it from generic Service labels.

## 6. Leader election does not mean each task runs only once

Distinguish three requirements:

| Requirement | Example | Mechanism to focus on |
| --- | --- | --- |
| Single initiator in steady state | One coordinator scans for a new source version | Leader election and properly binding work to leadership |
| No duplicate side effects for the same task | Do not create two records for the same source version | Idempotency, unique constraints, or target-side protocol |
| No lost work during leader transition | An unfinished source version continues to be processed | Durable state, checkpoints, retries, and recovery |

A classic failure scenario:

```text
1. A is leader and sends task W to the target system.
2. The target system receives W, but A has not yet written the completion checkpoint.
3. A hangs or loses connectivity to the Kubernetes API.
4. B is granted leadership and reads the old checkpoint.
5. B sends W again.
```

Both A and B may have acted reasonably based on the information available to them at the time. Election does not automatically create a distributed transaction across the Kubernetes Lease, the data source, the checkpoint store, and the target system.

The client-go documentation also states clearly that leader election does not provide fencing guarantees on its own. This is a limitation to understand during design, not a reason to replace a Java library with Go. [Kubernetes client-go: leader election](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection).

### Three complementary tools with distinct purposes

**Idempotency:** repeated processing of the same task does not produce unintended duplicate side effects. In the example, `catalog:source-version-42` can serve as a stable task identifier, provided the source version is sufficient to identify the task.

**Durable checkpoint:** a new leader can see what has already been processed. Storing progress solely in a Java variable on the old leader does not help another candidate resume after the process dies.

**Fencing:** the target receiving operations has a mechanism to recognize and reject stale writes. An arbitrary incrementing number in each Pod's memory is not a shared fencing token; a token is only meaningful when issued and validated under an appropriate protocol.

Do not use the Pod name or leadership session ID as the idempotency key for task W, because during a leader transition those values change and W could be treated as a new task. Also do not assume a Lease's `resourceVersion` or `leaseTransitions` is a ready-made fencing token for every external system.

## 7. Placing coordination responsibility in a Spring application

Spring Cloud Kubernetes has a leader election implementation integrated with Spring applications. The documentation distinguishes between the legacy ConfigMap implementation and native election; the event APIs also differ: the legacy group uses `OnGrantedEvent`/`OnRevokedEvent`, while the native group uses `StartLeadingEvent`/`StopLeadingEvent` along with leader-awareness events. Choose documentation matching the dependency/release being deployed. [Spring Cloud Kubernetes: Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

Installing a dependency or enabling a property does not prove every `@Scheduled` method in the application is protected. You must build the integration that controls the right tasks:

```mermaid
flowchart LR
    E[Leader election client] --> A[Event or lifecycle adapter]
    A --> G[Local coordination session state]
    G --> T[Leader-only task trigger]
    T --> D[Durable checkpoint and task identity]
    T --> W[Workers or target system]
```

The pseudocode below describes responsibilities, not a ready-made Java API:

```text
on leadership granted for role catalog-sync:
    create a new local coordination session
    allow triggers for this role to operate

on scheduled tick:
    get current coordination session
    if session is no longer active: skip this trigger
    determine task from source version/durable checkpoint
    before initiating, re-check that session is still valid
    process using stable task identifier and chosen deduplication mechanism

on leadership lost:
    invalidate current session
    stop initiating new tasks
    handle in-flight tasks per controlled stop/completion policy
```

Checking a local flag right before running only narrows the failure window; leadership can still be lost immediately after the check. It does not replace fencing or data-protection constraints at the side-effect target.

If there are multiple tasks in one application, the adapter must select the right role/group. Do not let an event from group A accidentally enable or disable group B's work.

### Two responsibilities that must be verified separately

| Responsibility | Example evidence |
| --- | --- |
| Election client selects and maintains leadership | Lock record, granted/lost logs, renewal requests |
| Application respects leadership | Only a valid coordination session initiates work; stops accepting new work on loss |

A Lease being renewed regularly does not prove the scheduler is properly bound to leadership. Conversely, an application log claiming to be leader does not prove it is using the right coordination record.

## 8. Mini lab: observing the schedule run across multiple Pods

The purpose of the first lab is to observe the problem before integrating election. You need an existing Spring Boot application and a test environment capable of running multiple replicas. Do not call real external sources or create business side effects in this lab.

Enable scheduling in a package scanned by the application:

```java
package example.catalog;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration
@EnableScheduling
public class SchedulingDemoConfig {
}
```

Create a trigger that only logs:

```java
package example.catalog;

import java.time.Instant;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class CatalogTickDemo {
    private static final Logger log =
            LoggerFactory.getLogger(CatalogTickDemo.class);

    private final String podName;

    public CatalogTickDemo(@Value("${POD_NAME:local}") String podName) {
        this.podName = podName;
    }

    @Scheduled(fixedDelay = 5000)
    public void tick() {
        log.info("event=catalog_sync_tick pod={} observedAt={}",
                podName, Instant.now());
    }
}
```

Inject the Pod name via the container specification snippet:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
```

Run an image containing this code with three replicas in a test namespace. Use the environment's log collection tool or, if the workload uses the label below, the Bash command:

```bash
kubectl -n shop-apps logs -l app=catalog-service \
  --all-containers=true --prefix=true --since=2m
```

The expected observation is the same `catalog_sync_tick` event appearing from all three Pods over multiple cycles. They will not necessarily emit at the exact same millisecond because each scheduler starts at a different time.

This lab **does not have leader election yet**. Do not use it as production coordination code. Once a proper election integration is in place, keep a separate log for the scheduler tick and a separate log for work actually initiated; multiple scheduler ticks may still appear if the application gates inside the callback.

Illustrative expected output after integration:

```text
Pod A: scheduler_tick -> leader_work_started work=catalog:source-version-42
Pod B: scheduler_tick -> skipped_not_leader
Pod C: scheduler_tick -> skipped_not_leader
```

This is an illustrative log format designed by the application itself. The framework does not automatically provide these event names. The integration must also handle leadership loss and task state as discussed in the earlier sections.

## 9. Choosing the right mechanism for the type of work

Leader election adds an operational lifecycle: Kubernetes credentials, lock read/write permissions, renewal requests, leadership loss handling, and leader handovers. Choose it only when a continuous coordination role provides clear benefits.

| Need | Option to evaluate first | Reason |
| --- | --- | --- |
| Independent nightly batch that runs and exits | Kubernetes CronJob or batch scheduler | Job lifecycle is independent from the API service |
| One continuous coordinator with multiple standby candidates | Leader election | Fits long-lived coordination roles with handover |
| Many independent tasks needing more workers | Queue and task claim/partitioning mechanism | Protection at the task level without funneling all processing into one leader |
| Single update operation on one data key | Transaction or concurrency control at the data store | Places protection close to the state being protected |
| Local cache or Pod-specific resources | Each Pod manages its own | A single leader cannot automatically update in-memory state across every process |
| Task already has an external orchestration system | Leverage that system after evaluation | Avoids two overlapping coordination mechanisms with unclear responsibilities |

For CronJob, `concurrencyPolicy: Forbid` restricts concurrent runs of Jobs created by **the same CronJob**; it is not a shared lock across independent CronJobs or Spring schedulers. Kubernetes documentation also requires designing Jobs to be idempotent because duplicate or missed runs can occur. [Kubernetes: CronJob concurrency policy and limitations](https://kubernetes.io/docs/concepts/workloads/controllers/cron-jobs/#concurrency-policy).

For queues, you need to understand ack, retry, partitioning, and duplicate handling separately. Broker task distribution does not prove every side effect occurs once. However, when the primary need is distributing thousands of independent tasks, electing a single worker usually reduces scalability unnecessarily.

### Four questions before deciding

1. What needs to be unique: the scheduler, a connection session, a job, or write access to a record?
2. Is the uniqueness scope system-wide, per tenant, per partition, or per application group?
3. When the active party dies, what state does another party need in order to continue?
4. If an execution happens twice or is missed once, how will the system detect and recover?

If the last answer is merely "it probably won't happen because we have a leader", the design is incomplete.

## 10. Observing failover through useful work

To evaluate leader election, track both leadership status and work progress:

| Evidence group | Examples |
| --- | --- |
| Group scope | Role, cluster, lock type, namespace, lock name |
| Identity | Pod/UID, candidate ID, coordination session |
| Leadership | Granted, renewed, lost, new candidate took over |
| Work | Work ID, checkpoint before/after, started, completed, retried |
| Side effects | Result in target system and deduplication trace |

For a Lease-based profile, you can observe using a read-only command in an authorized environment:

```bash
kubectl -n shop-jobs get lease catalog-sync-coordinator \
  -o jsonpath='{.spec.holderIdentity}{"\t"}{.spec.renewTime}{"\t"}{.spec.leaseTransitions}{"\n"}'
```

The lock name and namespace in the command are examples; replace them with actual configuration. If the implementation uses a ConfigMap, inspect the right source instead of concluding there is no leader just because this Lease is absent.

A handover can have these milestones:

```text
t0: last time leader A was observed completing useful work
t1: A stops renewing or loses leadership
t2: B is granted leadership
t3: B reads the checkpoint and initiates work
t4: B's first task completes at the target system
```

Latency from `t1` to `t2` describes only part of the handover. Latency up to `t4` reflects when business functionality actually resumes useful work. If B is elected but cannot read the checkpoint or cannot reach the external source, work remains interrupted.

Do not equate the number of `Ready` Pods with the number of leaders. Also do not look for a single "became leader" log line and conclude failover is done. When measuring via logs across multiple machines, account for clock skew and the observation window.

API permissions are also an operational dependency: permission to read a ConfigMap does not automatically grant permission to create/renew a Lease. When troubleshooting errors, distinguish missing permissions, credentials, network, and admission before broadening a Role's scope. This conceptual lesson does not require write permissions on Secrets or workloads.

## 11. Misconceptions to eliminate

| Misconception | Appropriate understanding |
| --- | --- |
| With three Pods, Kubernetes automatically picks one Pod to run `@Scheduled` | The scheduler in each process acts per application config; coordination is needed to restrict a shared role |
| The leader of a task must receive all HTTP requests | Coordination role and request-serving path can be independent |
| A follower is a broken or useless Pod | It can serve APIs, act as a worker, or wait to take over |
| Enabling election automatically protects every annotated method | The application must bind the right tasks to the leadership lifecycle |
| Because the lock has one holder, only one task is actually running in all situations | Stale tasks may still exist; handle leadership loss and protect side effects |
| A new leader automatically receives all memory from the old leader | State required to resume must be persisted/transferred via a separate mechanism |
| Switching leaders makes `@Scheduled` automatically catch up on missed runs | Policy for due tasks and recovery must be explicitly designed |
| Every scheduled task needs leader election | CronJob, a dedicated scheduler, or per-job protection may fit better |
| Reducing wait times always makes the system better | Recovery time must be balanced against API latency and handover stability |

A special case worth testing is rollout. A new candidate may start up before the old candidate has fully stopped. Group contracts, lock permissions, and task-stopping behavior must work properly during image upgrades as well, not just when a Pod crashes abruptly.

## 12. Practice exercises and completion criteria

### Exercise 1: Classify tasks

For each of the following tasks, choose "every replica", "one coordinator", or "per-task claim/partitioning", then explain the state scope:

1. Populating each Pod's in-memory cache after startup.
2. Detecting a new catalog version every minute and creating a shared sync batch.
3. Processing 100,000 independent records already placed in a queue.
4. Maintaining a subscription session where the external source allows only one shared connection.
5. Serving the catalog read API across three Pods.

Analysis guide: local caches and APIs usually need all healthy replicas to participate; detecting a shared source version and restricted subscription sessions may need one coordinator; queues require evaluating task-level partitioning mechanisms.

### Exercise 2: Describe a leader transition

Assume A sent task `catalog:source-version-42`, the target system received it, but the checkpoint was not yet written. A stops running; B is elected.

State:

- What information does B read to decide how to continue?
- Why might the task be re-sent?
- How must the idempotency key remain stable across the leader transition?
- What evidence confirms the data source and target system are consistent again?

### Exercise 3: Write a coordination contract

Complete a brief design for the `catalog-service` example:

```text
Role to elect:
Candidate group:
Lock scope/identifier:
Leader-only tasks:
Tasks running on every replica:
Durable checkpoint source:
Task identifier and deduplication approach:
Behavior on leadership loss:
Handling tasks due during handover:
Evidence of successful failover:
```

This lesson meets its goal when you can explain why a task needs a single coordinator, precisely scope that work, and describe how the system recovers after the coordinator loses leadership. From this contract, you then select the corresponding Spring Cloud Kubernetes implementation, lock type, RBAC permissions, and operational parameters.
