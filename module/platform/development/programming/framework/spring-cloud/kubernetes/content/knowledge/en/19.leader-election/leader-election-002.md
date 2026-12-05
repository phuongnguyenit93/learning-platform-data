# Distinguishing an application leader from a control plane leader

In the **SPRING_CLOUD_KUBERNETES** module, application leader election answers the question: **which replica is responsible for a specific application task?** Leader election in the control plane solves coordination among instances of a Kubernetes infrastructure component.

For example, three `reporting` Pods all have a report aggregation schedule. The fact that Kubernetes already has a `kube-scheduler` leader does not cause the Spring schedule to run on only one Pod. Conversely, the Pod elected as the report generation leader does not become the scheduler or a cluster management member.

This lesson belongs to the **Leader Election** chapter and focuses on responsibility boundaries, election scope, and observing the right layer. The Spring example uses the ConfigMap-based Fabric8 mechanism of **Spring Cloud Kubernetes 3.3.x**; do not mix properties or events from other implementations.

## 1. A leader is always tied to a group and a responsibility

The statement "This Pod is the leader" is not specific enough. You must also answer:

| Question | Example from the reporting application |
| --- | --- |
| Leader of which task? | Coordinating the daily report generation task |
| Which instances participate? | The replicas of `reporting` |
| Where is the coordination scope? | Namespace `sck-lab` and a dedicated election record |
| Which signal allows starting or stopping? | The library's leadership events inside the application |
| Who protects the business outcome? | Application code and the result storage system |

An application can have multiple roles requiring coordination, such as coordinating data ingestion and generating reports. Depending on the design, they use separate election groups or a shared leader. There is no rule that every task across every application in the cluster must share a single leader.

The key `role` in leader election configuration describes the application's contested role. It is not a Kubernetes RBAC `Role` resource.

## 2. Comparing the two layers of responsibility

| Criterion | Application leader | Control plane component leader |
| --- | --- | --- |
| Purpose | Coordinate a business task or role | Coordinate the operation of a cluster management component |
| Candidates | Application instances configured in the same group | Instances of the corresponding component |
| Example | One replica coordinating report export | One scheduler instance handling scheduling in an HA setup |
| Work scope | Application data and processes | Kubernetes state and control loops |
| Coordination resource | Can be ConfigMap, Lease, or another mechanism | Usually Lease for modern scheduler/controller manager |
| Configured by | Application development and operations team | Platform team or Kubernetes provider |
| When leader is lost | Tasks requiring leadership may pause or move to another instance | Management functions of that component may experience brief interruption |
| Required permissions | API permissions for the coordination mechanism and actually needed data | System permissions matching control plane responsibilities |
| Automatically picks an app leader? | This is the scope the application must implement | Does not perform this on behalf of the application |

"Control plane leader" is shorthand that can be misleading. Kubernetes does not have a single title that picks one machine as leader of the entire cluster and lets that machine decide every action.

[Kubernetes Components documentation](https://kubernetes.io/docs/concepts/overview/components/) distinguishes API server, scheduler, controller manager, and etcd by responsibility. Their coordination mechanisms must also be viewed per component.

## 3. What leader concepts exist in the control plane?

### Scheduler and controller manager have separate election scopes

In an HA setup with leader election enabled, `kube-scheduler` instances coordinate to select the instance responsible for scheduling within that group. `kube-controller-manager` has its own coordination mechanism for the control loops it manages.

The election lock parameters are described separately in the [kube-scheduler](https://kubernetes.io/docs/reference/command-line-tools-reference/kube-scheduler/) and [kube-controller-manager](https://kubernetes.io/docs/reference/command-line-tools-reference/kube-controller-manager/) documentation. Names such as `kube-system/kube-scheduler` or `kube-system/kube-controller-manager` are common examples; actual configurations may vary.

The two components are not required to have their leaders on the same machine. Losing the scheduler leader also does not mean every process running inside application Pods immediately stops.

### The etcd leader belongs to etcd's consensus protocol

If the cluster uses etcd as its datastore, etcd members coordinate via Raft. The leader of the etcd group participates in the replication and data consensus process of that group.

According to the [etcd performance documentation](https://etcd.io/docs/v3.6/op-guide/performance/), etcd uses Raft to replicate requests and reach consensus. This mechanism is not Spring Pods competing over a ConfigMap.

The number of application replicas does not change the number of voting members in etcd. Three `reporting` Pods do not become three Raft members; ordinary applications access the Kubernetes API rather than connecting directly to etcd.

### The API server does not operate on a single-leader model serving all requests

`kube-apiserver` can run multiple instances and distribute traffic across them. [Kubernetes Cluster Architecture](https://kubernetes.io/docs/concepts/architecture/#kube-apiserver) describes this horizontal scaling capability.

An API server receiving a request to update an application's lock does not thereby become the business leader of the application. There is no need to find an "API server leader" for the application to send all Kubernetes API requests to.

### An HA configuration can simultaneously have many different leaders

**Illustrative** example, not a required Kubernetes component placement:

~~~text
Scheduler group           -> instance on control-plane-2
Controller manager group  -> instance on control-plane-1
etcd Raft group           -> etcd-member-3
Role daily-report         -> Pod reporting-a on worker-1
Role import-catalog       -> Pod importer-b on worker-2
~~~

These lines describe distinct responsibilities. There is no contradiction when they have different leaders.

## 4. Sharing the Kubernetes API does not mean sharing the same election

An application can use Kubernetes to store its coordination record. The control plane can also use Kubernetes objects for component election. Sharing the storage infrastructure does not merge the two domains of responsibility.

~~~mermaid
flowchart TD
    subgraph APP["reporting application group"]
        A["reporting-a"]
        B["reporting-b"]
        C["reporting-c"]
    end
    subgraph SYS["Kubernetes component groups"]
        S["kube-scheduler group"]
        M["kube-controller-manager group"]
    end
    A --> K1["reporting lock ConfigMap in sck-lab"]
    B --> K1
    C --> K1
    S --> K2["Dedicated scheduler Lease"]
    M --> K3["Dedicated controller manager Lease"]
    K1 --> API["Kubernetes API"]
    K2 --> API
    K3 --> API
    API --> STORE["Cluster datastore"]
    STORE --> RAFT["etcd group running Raft consensus independently"]
~~~

The diagram shows logical dependency paths, not direct network connections to a "lock object." Clients read or update resources through the API.

To identify an application's election domain, examine the information used by the implementation, such as:

~~~text
namespace
+ lock resource type
+ lock resource name
+ logical role or key inside the record
~~~

If two application groups are configured to contend for the same logical lock, they can affect each other. If they have the same resource name in different namespaces or different resource types, they are not by default the same coordination domain.

Identical `spring.application.name` or Deployment names are not enough to prove replicas contend for the same lock. You must inspect the effective election configuration.

## 5. A Lease object is not always a leader election lock

Kubernetes has the `Lease` resource in the `coordination.k8s.io` API group. The purpose of a Lease object depends on the component using it.

| Observation | Possible meaning |
| --- | --- |
| Lease of scheduler/controller manager | Leader coordination for the corresponding component |
| Lease named after a Node in `kube-node-lease` | Kubelet heartbeat |
| Lease publishing API server identity | Identifying an API server instance |
| Lease created by a workload | Coordination mechanism defined by that workload |

The [Kubernetes Leases documentation](https://kubernetes.io/docs/concepts/architecture/leases/) describes these uses. Therefore, merely seeing `holderIdentity` in a Lease is not enough to conclude "this is the cluster-wide leader."

For a Lease used for election, fields such as `holderIdentity`, `renewTime`, and `leaseDurationSeconds` help clients track the lock holder and renewal status. Field semantics are described in [Kubernetes Lease API](https://kubernetes.io/docs/reference/kubernetes-api/coordination/lease-v1/).

You must interpret them according to the client's protocol. A holder value still present in the object does not by itself prove that process still has permission to perform business work. Coordination expiration also does not mean the Lease object must automatically disappear from the API.

A Kubernetes Lease and etcd's internal lease concept are two different interfaces. Do not mechanically apply etcd key TTL mechanics to the lifecycle of a Kubernetes `Lease` object.

## 6. Spring example: one daily-report role across three replicas

Suppose the operations team has a `reporting` application with three replicas in the `sck-lab` namespace. All participate in the `daily-report` role.

### Dependency and illustrative configuration

The [Spring Cloud Kubernetes 3.3 Leader Election documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html) describes the Fabric8 implementation using a ConfigMap and Spring Integration events.

Add the dependency with its version managed by a Spring Cloud BOM compatible with the application:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
~~~

Illustrative configuration:

~~~yaml
spring:
  application:
    name: reporting
  cloud:
    kubernetes:
      leader:
        enabled: true
        namespace: sck-lab
        config-map-name: reporting-daily-election
        role: daily-report
~~~

The properties `namespace`, `config-map-name`, and `role` are defined in [LeaderProperties 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java).

This is **application leader** configuration, not the `--leader-elect` flag of scheduler or controller manager.

Replicas need credentials and RBAC matching the implementation's operations: reading/updating the lock, creating the lock if configuration permits, and accessing required auxiliary resources. A Role that only reads ConfigMaps is insufficient for a component that must update the election record. The exact permission set must match the actual client.

The `reporting-daily-election` lock is coordination data and should be separated from ConfigMaps containing business configuration. Do not mistakenly attach labels that cause Configuration Watcher to treat lock updates as configuration changes requiring an application refresh.

### Logging events to identify the right layer

Place the following class in a package scanned by Spring Boot:

~~~java
package example.reporting;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.stereotype.Component;

@Component
public class ApplicationLeadershipObserver {

    private static final Logger log =
            LoggerFactory.getLogger(ApplicationLeadershipObserver.class);

    private final String instance =
            System.getenv().getOrDefault("HOSTNAME", "local");

    @EventListener
    public void onGranted(OnGrantedEvent event) {
        log.info("APPLICATION_LEADERSHIP_GRANTED instance={}", instance);
    }

    @EventListener
    public void onRevoked(OnRevokedEvent event) {
        log.info("APPLICATION_LEADERSHIP_REVOKED instance={}", instance);
    }
}
~~~

The example assumes one leader election role configured in this application context. With multiple groups or roles, classify events by their corresponding source/context instead of sharing an undifferentiated flag.

The two events above are published inside the application when the framework handles leadership changes. They are not "control plane node elected" events. According to [Spring Integration Leadership Event Handling](https://docs.spring.io/spring-integration/reference/leadership-event-handling.html), an application can use leadership to control the lifecycle of appropriate endpoints or processing components.

The illustrative class only logs. Adding the dependency and receiving events does not automatically make every `@Scheduled`, HTTP endpoint, or processing flow in the application run only on the leader. Business code must actively use leadership state and lifecycle.

### Followers can still serve other work

A common design:

~~~text
reporting-a: leader daily-report + serves HTTP
reporting-b: follower daily-report + serves HTTP
reporting-c: follower daily-report + serves HTTP
~~~

Report coordination rights do not necessarily determine the entire Pod's readiness. If followers still serve normal APIs, marking them unready just because they are not the leader can unnecessarily reduce serving capacity.

If an endpoint must only be handled by the leader, an explicit routing, rejection, or forwarding mechanism is required. `DiscoveryClient` and `Spring Cloud LoadBalancer` do not normally infer the election lock holder to send traffic exclusively there.

## 7. Lock scope decides who is competing

Three replicas coordinate only when they actually share the same election domain understood by the implementation.

| Configuration | Possible consequence |
| --- | --- |
| Same namespace, same ConfigMap, and same role | Compete for the same role |
| Same ConfigMap name but different namespaces | Two separate data domains |
| Different lock or different logical role | Can have independent leaders |
| Two applications accidentally share lock and role | May contend unintentionally |
| Each replica generates its own lock name | Fails to elect a single shared leader for the group |

For example, `daily-report` in test and production environments should be isolated according to the appropriate deployment scope. Conversely, during a blue/green rollout, if two versions must coordinate so that only one party coordinates a shared task, accidentally changing the lock name per Deployment can create two independent groups.

Lock design must stem from business scope: one leader for the whole system, per tenant, or per work partition. Do not decide based solely on Pod names or replica counts.

Similarly, the node label `node-role.kubernetes.io/control-plane` describes the node's role. It does not determine which application Pod holds leadership. A Pod running on a control plane node, if permitted to schedule there, still does not become a control plane component because of where it runs.

## 8. When different kinds of leaders change, what is affected?

### Losing an application leader

Suppose `reporting-a` is coordinating reports and then stops:

1. Remaining replicas and the library must detect the state per the implementation's mechanism.
2. An eligible replica can assume leadership.
3. Business code on the new replica starts or resumes the task as designed.
4. Unfinished tasks must be handled with checkpoints, retries, and data-protection mechanisms.

Transferring leadership does not automatically recover in-memory state, threads, or in-flight transactions inside the old Pod. It also does not require the scheduler or etcd to switch leaders.

If the process has crashed, you cannot rely on it running the `OnRevokedEvent` callback to clean up. Safety mechanisms must not depend solely on a callback guaranteed to execute before death.

### Losing the scheduler leader

In an appropriate HA setup, another scheduler instance can take over. During the transition, new scheduling decisions may be delayed.

Running application Pods do not automatically lose their leadership state just because the scheduler changed leaders. However, if the application needs a new Pod to replace a failed Pod, infrastructure-layer delay can indirectly affect recovery time.

### Losing the controller manager leader

Control loops managed by that component may pause briefly until another instance takes over. Depending on the control loop, maintaining replica counts or updating related statuses may be affected.

This is not a command sent to Spring to switch the business leader.

### Losing API write capability or losing etcd quorum

An application using Kubernetes for coordination depends on API reachability and the ability to persist lock changes.

The [etcd design documentation](https://etcd.io/docs/v3.6/learning/design-learner/) analyzes the role of quorum in network partition scenarios. If the coordination path stops working, both application leader election and infrastructure components relying on that path may encounter issues.

However, do not deduce that every running Pod immediately stops. Business processes may continue running with stale state or perform work that does not depend on the API. This makes a safety policy when leadership cannot be confirmed even more important.

### Separating dependency from identity

~~~text
API/etcd experiences an outage
    -> can affect multiple coordination groups

Do not infer:
    reporting leader = scheduler leader = etcd leader
~~~

Election groups with independent responsibilities can still share a common infrastructure failure.

## 9. One leader does not mean a task has effects exactly once

Suppose the application needs to export report `report-date=2026-11-24`. After the old leader sends the save-result request, the connection times out. The new leader does not know whether the save succeeded and executes it again.

Even when leadership handover happens properly, you can still encounter:

- A task re-running after an indeterminate result.
- Two executions overlapping during the transition window.
- An old process continuing to perform side effects after losing leadership.
- Part of the work completing without the checkpoint being recorded.

The [client-go leader election](https://pkg.go.dev/k8s.io/client-go/tools/leaderelection) documentation explicitly states that the mechanism does not guarantee fencing. This is a limitation to understand when using leader election as a coordination mechanism; do not turn the existence of a lock record into a promise that all external side effects are deduplicated.

For business applications, distinguish:

| Mechanism | Problem addressed |
| --- | --- |
| Leader election | Choose the instance coordinating a role |
| Idempotency key | Avoid duplicate effects for the same business operation |
| Unique constraint/transaction | Enforce invariants in the data store |
| Fencing token | Allow the target system to reject stale ownership |
| Checkpoints and retries | Resume work after interruption |

For example, `daily-report:2026-11-24` can serve as an idempotency key. Checking and recording the key must be designed alongside the business operation at the data-protection boundary; an in-RAM `isLeader` flag does not replace it.

Fencing requires the target system to validate sequence/ownership properly and reject operations from a stale owner. Generating a number locally in each Pod or treating `metadata.resourceVersion` as a universal fencing integer across every system is not an automatically valid design.

Therefore, leader election reduces contention and organizes responsibility; correctness of outcomes must still be protected at the business and storage layers.

## 10. Hands-on observation of the two election domains

The goal is to demonstrate that an application leader is not identical to infrastructure leaders. You do not need to induce a control plane failure to learn this difference.

### Prerequisites

- A `reporting` application is deployed with three replicas in `sck-lab`, labeled `app=reporting`.
- Replicas use the same election configuration from section 6.
- The application ServiceAccount has been granted permissions matching the implementation.
- The observer can read Pods, logs, and ConfigMaps of the application.
- Inspecting system Leases should only be performed if the operator account has those permissions. Managed Kubernetes may not expose the full control plane to users.

The commands in this lesson use PowerShell. These are observation operations on a prepared environment, not a cluster installer or full application deployment.

### Step 1: record the replica list and application lock

~~~powershell
kubectl -n sck-lab get pods -l app=reporting -o wide
kubectl -n sck-lab get configmap reporting-daily-election -o yaml
~~~

Record:

- Namespace and lock resource type.
- Lock name and configured `daily-report` role.
- Election data fields stored by the actual implementation.
- Candidate/leader identity, compared against the identifier used by the library.

Do not assume every leader ID field equals the Pod name. `HOSTNAME` in the log example is simply an observable instance identifier.

Read the right lock ConfigMap; do not look for an application Lease and conclude failure when using this lesson's ConfigMap implementation.

### Step 2: inspect leadership logs of each replica

~~~powershell
$reportingPods = (kubectl -n sck-lab get pods -l app=reporting -o json | ConvertFrom-Json).items.metadata.name

foreach ($podName in $reportingPods) {
    kubectl -n sck-lab logs $podName --prefix --since=10m --tail=200
}
~~~

Look for `APPLICATION_LEADERSHIP_GRANTED` and `APPLICATION_LEADERSHIP_REVOKED`. If startup logs fall outside the read window, adjust the time range or inspect the centralized logging system.

Two Pods having granted logs at two different times does not prove there were two simultaneous leaders. You must place them on a shared timeline and inspect the handover process.

Conversely, reading logs from only one Pod does not prove other Pods did not run the task. Observing all replicas and actual task outputs is required for an accurate assessment.

### Step 3: observe control plane Leases with operator permissions

If read permissions are available:

~~~powershell
kubectl -n kube-system get leases.coordination.k8s.io -o custom-columns='NAME:.metadata.name,HOLDER:.spec.holderIdentity,RENEW:.spec.renewTime,DURATION:.spec.leaseDurationSeconds'
~~~

Identify the Leases that actually belong to scheduler/controller manager per cluster configuration. Do not treat every row in the `kube-system` namespace as a lock for the same election.

If standard names exist, you can read them individually:

~~~powershell
kubectl -n kube-system get lease kube-scheduler -o yaml
kubectl -n kube-system get lease kube-controller-manager -o yaml
~~~

If a resource does not exist or read access is denied, the appropriate conclusion is **not observable via this account and interface**. That does not prove the component lacks HA or leader election.

You do not need to grant the application permission to modify these Leases to complete this lesson.

### Step 4: compare using a timeline table

| Milestone | daily-report leader | scheduler holder | controller manager holder | Observation conditions |
| --- | --- | --- | --- | --- |
| Initial | Fill from lock and logs | Fill if viewable | Fill if viewable | Cluster operating stably |
| After changing app replicas in lab | Fill new observation | Fill new observation | Fill new observation | No intentional control plane changes |
| After system stabilizes | Fill new observation | Fill new observation | Fill new observation | Verify business task |

In a prepared application handover test, you can perform a controlled stop of the replica holding leadership and watch another replica take over. There is no need to stop the scheduler, modify system locks, or touch etcd members.

The expectation is that changing the application leader does not require changing the holder of scheduler/controller manager. If multiple changes coincide in time, inspect infrastructure events rather than concluding they belong to the same election.

Do not apply a fixed failover time from another Lease implementation to the ConfigMap mechanism in this lesson. Measure on the actual version and configuration.

### Step 5: verify permission boundaries

For an operator with impersonate permissions:

~~~powershell
$appIdentity = "system:serviceaccount:sck-lab:reporting"

kubectl auth can-i get configmaps/reporting-daily-election -n sck-lab --as=$appIdentity
kubectl auth can-i update configmaps/reporting-daily-election -n sck-lab --as=$appIdentity

kubectl auth can-i update leases.coordination.k8s.io/kube-scheduler -n kube-system --as=$appIdentity
kubectl auth can-i update leases.coordination.k8s.io/kube-controller-manager -n kube-system --as=$appIdentity
~~~

Permissions on the application lock must match the implementation's operations. Permissions to modify system locks are not part of the reporting application's needs and are expected to return `no` in the lab policy.

If the answer is broader than intended, check the aggregate bindings granted. Changing Spring's `role` does not change the ServiceAccount's RBAC permissions.

## 11. Diagnosing the right layer during incidents

| Symptom | Hypothesis to check first | Do not jump to concluding |
| --- | --- | --- |
| All three replicas run the same task | Task code does not use leadership, or lock/role are not in the same group | Scheduler has multiple leaders |
| No replica receives leadership | Config, lock permissions, credentials, API, and candidate state | Must switch etcd leader |
| One Pod repeatedly receives revoked | API errors, app lifecycle, lock contention, and implementation | That node was ejected from the control plane |
| Replacement Pod cannot start | Scheduling, resources, controller, and node | Only need to fix the Spring listener |
| API fails to write locks, multiple workloads affected | API connectivity or shared infrastructure issue | All apps are contending for one lock |
| etcd changes leader while app leader stays the same | etcd election recovered and app coordination path did not lose its condition | App listener is broken |
| Two clusters both have a leader for the same app | Each cluster has its own lock and API domain | Kubernetes is violating global uniqueness |

Useful questions when reading logs:

1. Was the log emitted by the Spring process or an infrastructure component?
2. Is the mentioned leader identity a Pod, a control plane instance, or an etcd member?
3. Which namespace and resource type does the coordination object belong to?
4. Is the same role name unintentionally used by multiple groups?
5. Is there evidence of duplicate side effects, or only granted events at different timestamps?
6. Does the incident affect only one role or multiple API access paths?

Merely seeing the word "leader" in a log is not enough to determine the scope of an incident.

## 12. When does an application truly need leader election?

Within the scope of Spring Cloud Kubernetes, start from the workload requirement, not from having a dependency available.

| Requirement | Direction of thought |
| --- | --- |
| Stateless API serving in parallel across replicas | Usually no need to add a leader just to handle HTTP |
| One replica coordinating shared work | May need leader election or an equivalent coordination mechanism |
| Work already dispatched by a queue system | Evaluate existing dispatch mechanism before adding a global leader |
| Task needing duplicate-effect prevention | Protect with idempotency/transactions; leadership alone is insufficient |
| Need one coordinator across multiple clusters | Per-cluster locks do not automatically create global scope |
| Want to protect scheduler/etcd availability | This is control plane design managed by the platform |

Having three replicas provides process redundancy, but does not automatically specify which replica gets to perform an exclusive task. Running only one replica also does not guarantee "exactly once" across restarts, retries, or indeterminate write outcomes.

If you decide to use leader election, clearly define how work starts, how new work stops being accepted upon leadership loss, and how in-flight operations are protected. Do not run a long task directly inside the listener just to prove it became leader; manage work lifecycle according to application design.

Health observation also needs separation:

- `Running` indicates Pod status per Kubernetes, not coordination rights.
- `Ready` indicates configured traffic-receiving conditions, not automatic confirmation of leadership.
- Leadership indicates the role granted by the framework, not proof that business tasks have completed.
- Business success must be confirmed at the processing system or result store.

## 13. Scenario-based self-check

**Scenario 1:** A cluster has three control-plane nodes and three Spring replicas, each with an identical schedule. Since the control plane is HA, will the schedule automatically run once?  
No. Infrastructure component HA does not select which replica runs a Spring task. The application needs an appropriate coordination mechanism and result protection.

**Scenario 2:** `reporting-b` receives `OnGrantedEvent`. Does its ServiceAccount need permission to modify the `kube-scheduler` Lease?  
No. The event only relates to the application role. Coordination permissions only need to match the resource and scope of the mechanism in use.

**Scenario 3:** You see three Leases publishing API server identities in `kube-system`. Does that mean there are three Kubernetes leaders?  
No. Leases have multiple purposes; identity records are not evidence that instances are competing for a single coordination right.

**Scenario 4:** The old leader loses API connectivity but can still reach the database. Can we assume it will not write any more data?  
No. You must inspect the implementation's behavior, task lifecycle, and protection mechanisms at the target system. A lock record does not automatically block the old process.

**Scenario 5:** Each cluster runs an application with the same name and the same lock ConfigMap name. Can there be two leaders for the same global task?  
Yes. If coordination happens only within each cluster's API, those are two independent election domains. Global exclusivity requirements need a corresponding coordination scope design.

You have completed this lesson when you can describe **leader of what task, among which candidates, on which lock and scope**, while identifying which responsibilities belong to the application and which belong to the Kubernetes platform.
