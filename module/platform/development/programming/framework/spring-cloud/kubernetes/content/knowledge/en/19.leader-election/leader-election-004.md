# Lock resources and role contention mechanisms

## Lesson objectives

In the Leader Election chapter of the Spring Cloud Kubernetes module, this lesson explains how multiple replicas coordinate via a lock resource to select the instance that performs a role.

After this lesson, you can:

- Determine whether replicas are truly competing on the same lock.
- Explain the roles of ConfigMap, Lease, and `resourceVersion`.
- Distinguish Spring Cloud Kubernetes 3.3's ConfigMap mechanism from the native mechanism with Lease renewal.
- Read contention results, grant appropriate permissions, and observe leader handover.
- Recognize the limits of leader election with respect to in-flight tasks and external side effects.

The Spring configuration example uses **3.3-line Fabric8 leader with the ConfigMap mechanism**. The Lease section describes the lease-duration mechanism separately; do not apply native properties to a version that does not yet support them.

## 1. What does a lock solve when there are multiple replicas?

Suppose `report-worker` runs three Pods. Each Pod can serve HTTP, but only one Pod should actively scan the list of reports to aggregate.

If all three run the scan schedule, a report can be processed multiple times. If you only configure `replicas: 1`, when the Pod fails there is no standby process ready to take over.

Leader election allows three instances to coexist and compete for the `report-runner` role. Instances not holding the role can still perform other functions or wait to take over.

| Concept | Meaning in the example |
| --- | --- |
| Candidate | An instance participating in the competition |
| Leader | The instance recognized by the election mechanism for the role |
| Follower | An instance not currently granted that role |
| Lock resource | The Kubernetes object holding coordination data |
| Leadership role | Logical job name, here `report-runner` |
| Candidate identity | Unique identity of each participating instance |

The leader role in this lesson is a business coordination role. It differs from an RBAC `Role` object, which governs Kubernetes API access permissions.

Kubernetes does not automatically know about your report aggregation work. The library coordinates the lock and emits signals; the application must decide when to start, stop accepting work, and handle in-flight tasks.

## 2. What constitutes a contention domain

### 2.1. Not just the application name

To compete against each other, candidates must share the same coordination scope. This scope can be described as:

```text
cluster + lock resource type + namespace + resource name + logical key of the role
```

With the 3.3 ConfigMap mechanism in this lesson:

```text
cluster:       cluster-lab
kind:          ConfigMap
namespace:     sck-leader-lab
resource name: report-leaders
logical role:  report-runner
```

If Pod A writes `report-leaders` in namespace X while Pod B writes the same name in namespace Y, they are using two different resources. Each group can elect its own leader.

Similarly, in the same namespace, one group using a ConfigMap and another using a Lease will not automatically coordinate merely because the object names match.

### 2.2. Same role, candidate identities must be distinguishable

In the 3.3 mechanism, each role is stored as a key in the ConfigMap's `data`, formed by combining the configured prefix and the role name. With the default prefix, visualize the observed record as follows:

```yaml
# Illustrative state written by the library; do not use to assign a leader manually.
apiVersion: v1
kind: ConfigMap
metadata:
  name: report-leaders
  namespace: sck-leader-lab
data:
  leader.id.report-runner: report-worker-abc
```

`report-runner` is the shared role; `report-worker-abc` is the candidate ID currently holding the role. How this key is built resides in `LeadershipController` of the 3.3 line. [LeadershipController 3.3.3 source code](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeadershipController.java)

Fabric8 3.3 auto-configuration creates a candidate based on hostname. In a typical Pod deployment, keep this identification aligned with the Pod name that the library uses for readiness checks; do not configure every replica with the same fixed identity. [Fabric8LeaderAutoConfiguration 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderAutoConfiguration.java)

Two different roles can be stored in the same ConfigMap. These are two distinct logical competitions; they do not create a single leader for all tasks. However, updates can still collide at the level of the shared Kubernetes object.

## 3. ConfigMap and Lease do not share the same protocol

### 3.1. ConfigMap in the Spring Cloud Kubernetes 3.3 mechanism

The 3.3 documentation describes the Fabric8 mechanism using ConfigMap and Spring Integration events `OnGrantedEvent`, `OnRevokedEvent`. [Leader election 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html)

In this implementation, the library reads the leader record, checks the readiness of the associated Pod, and updates the ConfigMap when the role holder needs to change. It does not turn `update-period` into a lock lease duration.

A ConfigMap containing a leader ID does not inherently have `leaseDurationSeconds` or an expiration mechanism enforced by the API server.

### 3.2. Lease and the native mechanism in supported versions

Lease is a resource in the `coordination.k8s.io` group used for coordination between components. Commonly observed fields include: [Kubernetes Lease API](https://kubernetes.io/docs/reference/kubernetes-api/coordination/lease-v1/)

| Lease field | Observed meaning |
| --- | --- |
| `spec.holderIdentity` | Identity of the record holder |
| `spec.acquireTime` | Timestamp when the lock hold was acquired |
| `spec.renewTime` | Timestamp when renewal was recorded |
| `spec.leaseDurationSeconds` | Duration related to takeover decisions |
| `spec.leaseTransitions` | Number of holder transitions recorded in the object |

Spring Cloud Kubernetes 5.1 documentation additionally describes the native path supporting Lease or ConfigMap, with the `spring.cloud.kubernetes.leader.election.*` property group and events `NewLeaderEvent`, `StartLeadingEvent`, `StopLeadingEvent`. Check the exact version before using. [Native leader election](https://docs.spring.io/spring-cloud-kubernetes/reference/5.1/leader-election.html)

| Point of distinction | 3.3 ConfigMap example in this lesson | Timed native mechanism |
| --- | --- | --- |
| Where state lives | ConfigMap, `data` keyed by role | Lease or ConfigMap record per implementation |
| Handover conditions to check | Record and Pod/readiness status | Renewal, duration, and client conditions |
| Lock configuration | `leader.config-map-name`, `leader.namespace` | `leader.election.lock-name`, `lock-namespace` in supported versions |
| Application signals | `OnGrantedEvent`, `OnRevokedEvent` | Corresponding native events |

Do not merely swap ConfigMap for Lease in YAML and expect an older application to automatically change protocol. Dependencies, auto-configuration, record schema, events, and RBAC must all be compatible.

## 4. Why reading the same state does not let both win

### 4.1. Read followed by unconditional write is not enough

Consider two candidates A and B both seeing the role is currently unheld:

```text
A reads: no leader yet.
B reads: no leader yet.
A writes: leader = A.
B writes: leader = B.
```

If both declare themselves winners based solely on the read result, work can run in parallel. A conditional write is needed to detect that state changed between read and write.

Kubernetes provides `metadata.resourceVersion`. When updating against an old version, the API server can reject with `409 Conflict`; the client must re-read and re-evaluate instead of blindly overwriting. [Kubernetes API: updates to existing resources](https://kubernetes.io/docs/reference/using-api/api-concepts/#updates-to-existing-resources)

### 4.2. An illustrative contention

```mermaid
sequenceDiagram
    participant A as Candidate A
    participant K as Kubernetes API
    participant B as Candidate B
    A->>K: Read lock at version r1
    B->>K: Read lock at version r1
    A->>K: Write A, condition resourceVersion=r1
    K-->>A: Success, new version
    B->>K: Write B, condition resourceVersion=r1
    K-->>B: 409 Conflict
    B->>K: Re-read updated record
    K-->>B: Current holder is A
```

`r1` is only an illustrative symbol. Do not increment, sort, or use `resourceVersion` as a business sequence number.

If the lock resource does not yet exist, multiple candidates can attempt to create an object with the same name simultaneously. One successful creation makes subsequent creates with the same name fail; the losing side must re-read the existing state.

Not every PATCH automatically performs safe contention. The update method must carry a condition matching the read state.

### 4.3. In-JVM locks vs cross-Pod locks

`ReentrantLock` or `synchronized` only coordinates threads within the same process. They do not prevent a JVM in another Pod from sending requests simultaneously.

In the Fabric8 3.3 controller, updating the ConfigMap uses the read version via `lockResourceVersion(...).update()`. This is the coordination step against the shared resource; local locks and distributed update conditions have different responsibilities. [Fabric8LeadershipController 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java)


## 5. Contention loop of the 3.3 ConfigMap mechanism

The processing path can be summarized conceptually:

```text
Read the ConfigMap and the role's record.

If a leader exists and that Pod is still Ready:
    Record the observed leader state; do not take over the role.
If there is no longer a valid leader:
    Check whether the current candidate is Ready.
    Attempt to update state using a conditional mechanism.
    Only announce role acquisition after the role-claiming operation succeeds.

If a conflict or API error occurs:
    Do not assume victory.
    Classify the error, re-observe, and join the next check cycle.
```

This is a conceptual explanation for learning the mechanism, not replacement controller code. The implementation also handles revoking the candidate's own record, watchers, and local events.

### 5.1. Readiness participates in the decision

The 3.3 line has a watcher monitoring the readiness of the relevant Pod and triggering re-evaluation when status changes. Therefore, check Pod read/watch permissions alongside ConfigMap operation permissions. [Fabric8PodReadinessWatcher 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8PodReadinessWatcher.java)

Readiness design must avoid a circular loop:

```text
Pod is Ready only after becoming leader.
But a candidate is considered for the role only when Ready.
```

In that situation, all candidates can stall waiting. Healthy followers may still need to be Ready to serve HTTP or qualify for takeover, depending on application design.

Readiness does not automatically stop all background threads. A Pod not receiving traffic from a Service can still have tasks running. [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/)

### 5.2. Check interval differs from Lease renewal interval

`spring.cloud.kubernetes.leader.update-period` in the ConfigMap example controls the periodic check cycle of the leader initiator. In addition to that schedule, there are watcher-driven triggers; do not treat this value as a fixed failover time. [LeaderInitiator 3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderInitiator.java)

When the record remains valid and the leader is still Ready, do not expect the ConfigMap's `resourceVersion` to increment every cycle. Checking state does not necessarily mean rewriting the object.

An isolated update conflict is an expected contention outcome. Persistent `403 Forbidden`, TLS errors, or inability to reach the API server must be investigated as operational errors.

### 5.3. No promise of fair rotation

A healthy candidate does not have to yield the role after a number of cycles so each Pod gets a turn. Do not use leader election results as a round-robin scheduler.

If a candidate loses the role and rejoins, it can still win the next competition. Requirements for priority, rotation, or load distribution must be designed separately.

## 6. With the Lease mechanism: acquiring, renewing, and taking over

This section describes leader election clients with timed lease records, independent of the 3.3 ConfigMap example.

### 6.1. Three intervals with different responsibilities

| Conceptual parameter | Role |
| --- | --- |
| Lease duration | Waiting window before another candidate may consider takeover per protocol |
| Renew deadline | Limit during which the leader tries to renew before stepping down per client rules |
| Retry period | Interval between acquire/renew attempts |

An illustrative configuration might be:

```text
leaseDuration = 15 seconds
renewDeadline = 10 seconds
retryPeriod   = 2 seconds
```

These numbers are for explanation. They must satisfy the client's validation rules while leaving headroom for API latency, thread scheduling, and JVM pause times. For example, the Kubernetes Java Client requires `leaseDuration > renewDeadline > retryPeriod`. [Kubernetes Java Client LeaderElector](https://github.com/kubernetes-client/java/blob/master/extended/src/main/java/io/kubernetes/client/extended/leaderelection/LeaderElector.java)

Aggressively reducing lease duration can speed up takeover in some failures but increases the risk of spurious leader changes during transient hiccups. Do not tune solely based on ideal response-time expectations.

### 6.2. An existing Lease does not mean the hold is still valid

The Lease resource is where the record is stored. Expiration does not mean the API server automatically deletes the object, automatically starts work on a follower, or automatically kills the old leader.

The client reads the record, observes renewals, evaluates takeover conditions, and competes to update. Details of clocks and observation timestamps depend on the implementation; calculating `renewTime + duration` should only be used for interpretation or bounded diagnostics, not to replace the library's algorithm yourself.

Example expected event order in a renewal failure scenario:

```text
A holds the Lease.
A fails to renew within the client-allowed window and stops leader work.
B keeps observing; once takeover conditions are met, B attempts to update the Lease.
B starts leader work only after acquiring the role successfully.
```

There may be an interval with no leader. You must also guard against the old process not having actually stopped work when the system has already taken over; that is why additional side-effect protection mechanisms must be considered.

Never promise failover always equals exact lease duration or renew deadline. Detection time, local observation, retries, API latency, and work startup all contribute.

## 7. Illustrative Spring configuration for 3.3 ConfigMap

### 7.1. Dependency and application configuration

Corresponding leader dependency:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
```

Manage versions with a Spring Cloud BOM compatible with the project's Spring Boot version; the application must have an appropriate `KubernetesClient` bean created. Do not arbitrarily mix leader and client dependencies from different release lines.

Example `application.yaml`:

```yaml
spring:
  application:
    name: report-worker
  cloud:
    kubernetes:
      leader:
        enabled: true
        namespace: ${POD_NAMESPACE}
        config-map-name: report-leaders
        role: report-runner
        create-config-map: false
        update-period: 5s
```

`create-config-map: false` is chosen because this lab has the operator pre-create the lock. `update-period: 5s` is a lab choice, not the default value. The properties belong to the 3.3 ConfigMap leader group. [Spring Cloud Kubernetes 3.3 Properties Appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html)

All replicas participating in this role must receive the same namespace, ConfigMap name, and role name. Unrelated applications should have separate lock scopes by design.

### 7.2. Granting permissions and pre-creating the lock resource

The following PowerShell block is for an authorized lab namespace. It creates the ServiceAccount, an empty ConfigMap, and the permission set for the example:

```powershell
$leaderLabManifest = @'
apiVersion: v1
kind: Namespace
metadata:
  name: sck-leader-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: sck-leader-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: report-leaders
  namespace: sck-leader-lab
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-leader-participant
  namespace: sck-leader-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-leaders"]
    verbs: ["get", "watch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-leader-participant-binding
  namespace: sck-leader-lab
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: sck-leader-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: report-leader-participant
'@

$leaderLabManifest | kubectl apply -f -
```

ConfigMap permissions in the example omit `create` because the object is pre-created. If auto-creation of the lock is enabled, you must design a separate `create` permission; RBAC does not restrict top-level resource creation via `resourceNames` the way it restricts get/update. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources)

Pod permissions are used to observe candidate/leader status in the lab namespace. With another version or client, verify the verbs actually used before narrowing or expanding them.

Do not grant wildcards or Secret permissions just for leader election. If switching to Lease, appropriate permissions on `leases` in `coordination.k8s.io` are required; ConfigMap permissions do not automatically apply to that resource.

### 7.3. Binding identity and namespace for Pods

Pod template excerpt from a Deployment:

```yaml
spec:
  replicas: 3
  template:
    spec:
      serviceAccountName: report-worker
      containers:
        - name: application
          image: registry.example.com/training/report-worker:1.0.0
          env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
```

This is a snippet to merge into a Deployment that already has selectors, labels, probes, and a real image, not a standalone deployment manifest. Keep the `KubernetesClient` namespace aligned with the Pod namespace in the example; reading Pod readiness must also target the right scope.

The image must contain application code that reacts to leader events. Adding the dependency and scaling replicas alone does not automatically turn every `@Scheduled` method into a leader-only task.

### 7.4. Execution gate inside the application

Pseudocode for the application side:

```text
When granted the report-runner role:
    Allow accepting new tasks for that role.

When revoked from the report-runner role:
    Close the gate for accepting new tasks immediately.
    Request cooperative cancellation or safe stoppage of running tasks.

Before each processing batch:
    If local execution right is not held: skip.
    Execute task with appropriate business key/idempotency.
```

The local flag must use thread-safe synchronization. It can still become stale when the process pauses or loses connectivity, so it does not replace protection at the target data store.


## 8. Mini experiment: two reads, one conflicted update

This experiment only illustrates conditional updates. It does not run a full leader election algorithm and does not touch the application's `report-leaders` ConfigMap.

### 8.1. Create a separate ConfigMap for the experiment

Run after the `sck-leader-lab` namespace already exists. Use an operator account with permission to create, read, and update ConfigMaps:

```powershell
$raceManifest = @'
apiVersion: v1
kind: ConfigMap
metadata:
  name: lock-race-demo
  namespace: sck-leader-lab
data:
  holder: ""
'@

$raceManifest | kubectl apply -f -
```

Ensure no other process is modifying this test object.

### 8.2. Keep two reads at the same version

```powershell
$raceA = kubectl -n sck-leader-lab get configmap lock-race-demo -o json |
    ConvertFrom-Json
$raceB = kubectl -n sck-leader-lab get configmap lock-race-demo -o json |
    ConvertFrom-Json

$raceA.metadata.resourceVersion
$raceB.metadata.resourceVersion
```

Expect both versions to be identical because no update occurred in between. Preserve each copy's `metadata.resourceVersion`.

### 8.3. Update from A, then from stale B

```powershell
$raceA.data.holder = 'candidate-a'
$raceA | ConvertTo-Json -Depth 20 | kubectl replace -f -

$raceB.data.holder = 'candidate-b'
$raceB | ConvertTo-Json -Depth 20 | kubectl replace -f -
```

The first update should succeed. The second uses a stale version and must be rejected with a conflict error under these experimental conditions.

Read it back:

```powershell
kubectl -n sck-leader-lab get configmap lock-race-demo -o yaml
```

Expect `holder` to remain `candidate-a`. Do not strip `resourceVersion`, do not pass `--force`, and do not change the command into an unconditional overwrite to make the second attempt succeed.

In real leader election, after a conflict, B must re-read and check whether A still validly holds the role. Being able to re-read and then write successfully only proves permission to update the object, not that B is entitled to take over the role.

The experiment shows that arbitration lies in conditional updates on shared state. It does not turn a custom `holder` field into a timed or fenced lock.

## 9. Observing the application's election

### 9.1. Observing the record and local signals

Once three replicas of the demo application are deployed:

```powershell
kubectl -n sck-leader-lab get pods -l app=report-worker -o wide
kubectl -n sck-leader-lab get configmap report-leaders -o yaml
```

Extract the role holder from the record:

```powershell
$reportLeaderState = kubectl -n sck-leader-lab get configmap report-leaders -o json |
    ConvertFrom-Json
$reportLeaderState.data.'leader.id.report-runner'
```

Cross-check the ID with the Pods and the application's grant/revoke logs. If Actuator and a corresponding info contributor are present, you can read leader information via a protected internal endpoint; do not infer that tasks are running properly from the record alone.

Separate three observations:

| Observation | What does it prove? |
| --- | --- |
| ConfigMap/Lease records a holder | Coordination state is being persisted |
| Pod receives role grant event | Process received the local signal |
| Actual work is processed properly | Execution gate and business protection mechanisms work as designed |

It is not required that every follower emit a role-granted log. They can operate properly by continuing to wait and observe.

### 9.2. Testing handover in the lab

Using a test task with no real side effects:

1. Record the current holder, Ready Pods, and observation timestamp.
2. Delete the exact leader Pod via normal deletion in the lab namespace.
3. Monitor changes to the record and events from remaining candidates.
4. Confirm the instance receiving the new role starts work.
5. Confirm the replacement Pod rejoins without running leader tasks before being granted leadership.

Illustrative command after identifying the actual leader Pod name:

```powershell
kubectl -n sck-leader-lab delete pod LEADER_POD_NAME
```

Do not use force-delete options to simulate a normal stop. If you need to investigate network loss, JVM pauses, or failure to clean up, build a dedicated test scenario and keep tasks safe to repeat.

Do not set an exact `5s` failover criterion in the ConfigMap example. Measure time from failure until work resumes, while recording readiness, watcher, and API errors.

### 9.3. Checking lock permissions

With an operator account allowed to impersonate the corresponding identity:

```powershell
$reportIdentity = '--as=system:serviceaccount:sck-leader-lab:report-worker'

kubectl auth can-i get configmaps/report-leaders -n sck-leader-lab $reportIdentity
kubectl auth can-i update configmaps/report-leaders -n sck-leader-lab $reportIdentity
kubectl auth can-i watch configmaps/report-leaders -n sck-leader-lab $reportIdentity
kubectl auth can-i get pods -n sck-leader-lab $reportIdentity
kubectl auth can-i watch pods -n sck-leader-lab $reportIdentity
kubectl auth can-i get secrets -n sck-leader-lab $reportIdentity
```

With the sample permission set and no extra grants, the required read/update/watch checks must be allowed, while reading Secrets must be denied.

In an environment with group bindings, also account for the identity's groups when checking. Review results still need to be cross-checked against actual API request logs, especially when restricting by resource names.

For the native mechanism using Lease, inspect the `lease` resource in the configured namespace/lock name and check permissions in the `coordination.k8s.io` group. Do not diagnose a Lease lock by looking only at a ConfigMap of the same name.

## 10. A coordination lock does not yet protect all side effects

### 10.1. Updating the record safely and stopping work are two different things

Suppose A is performing a data write batch. A suffers a long pause; B is then recognized as leader. When A resumes, an old task from A can still continue executing if the application does not block it.

Having one holder in the lock resource does not mean every old process has lost the ability to write to external systems. The client-go documentation also states clearly that leader election does not provide fencing guarantees on its own. [client-go leader election limitations](https://github.com/kubernetes/client-go/blob/master/tools/leaderelection/leaderelection.go)

On the application side, handle:

- Closing the work-acceptance gate when the role is revoked or when there is no longer enough evidence to continue.
- Cooperative cancellation or splitting work into checkpointed chunks.
- Setting timeouts and task lifecycle bounds.
- Validating write authority at the target data store when tasks require strict guarantees.

Reading an `isLeader` flag only at the start of a multi-minute task is not enough to prove it is still allowed to write in the final minute.

### 10.2. Idempotency and fencing solve two different problems

For daily reports, a business key like `(reportType, businessDate)` and a unique constraint in the database can ensure retries do not create duplicate reports. This is per-task idempotency.

Fencing uses an execution-authority epoch validated by the target system. Design example:

```text
A previously had epoch 41.
B receives epoch 42 from a consistent epoch-issuing mechanism.
The target system, having accepted epoch 42, rejects writes carrying epoch 41.
```

This is an additional mechanism that must be implemented all the way to the data store. Do not assume Spring automatically provides a fencing token inside leader events.

Do not use `resourceVersion` on your own as an arithmetic fencing token. Also do not assume `leaseTransitions` satisfies a monotonically increasing token across lock deletions/recreations. To have fencing, you must design and verify epoch issuance, durability, and write-acceptance conditions.

Leader election also does not automatically create exactly-once processing guarantees. Handover can occur after part of a task has completed but before the application records completion.

## 11. Misconfigurations and operational symptoms

| Symptom | What to check |
| --- | --- |
| Every Pod claims to be leader | Are they using the same cluster, kind, namespace, lock name, and role? |
| No Pod receives the role | RBAC, API connectivity, readiness, and existence of the lock |
| Lock does not exist, `create-config-map=false` | Did the operator pre-create the right ConfigMap? |
| Record has an ID but no matching Pod is found | Candidate identity, client namespace, and old Pod state |
| `409 Conflict` when multiple Pods start | Distinguish expected contention from repeated errors with no progress |
| Persistent `403 Forbidden` | Verb, API group, lock resource, and Pod read permissions per implementation |
| Role holder keeps changing | Flapping readiness, API errors, timeout settings for the right protocol |
| Record has one holder but work is duplicated | Execution gate, stale tasks, retries, and idempotency at target data store |
| Upgraded but Pods do not compete with each other | Did schema, lock type, lock name, or election mechanism change? |

Do not let a GitOps system or configuration job continuously overwrite empty `data` onto the lock managed by the library. Separate coordination state resources from business configuration ConfigMaps to avoid overwrites and unintended config signals.

Do not attach labels that cause Configuration Watcher to watch the leader election lock as an application configuration source, unless specifically designed for it. Especially with frequently renewed locks, accidental watching can trigger unnecessary refreshes.

Manually deleting or editing the holder is not a safe default handover method. That operation alters the record without proving work on the old leader has stopped.

When switching from ConfigMap to Lease or renaming the lock, treat it as a coordination protocol change. If old and new replicas operate concurrently on two independent locks, each side can elect its own leader. You need a controlled cutover procedure for the business work.

## 12. Self-check

1. **Do two Pods using the same lock name in two namespaces compete with each other?** No. Those are two different resources.
2. **Is `role` in leader election an RBAC Role?** No. One is a workload role, the other is a set of API permissions.
3. **Why is `resourceVersion` needed when updating a lock?** To detect that state changed between read and write, avoiding overwrites from a stale copy.
4. **Does simply PATCHing a holder create a safe distributed lock?** No. Proper conditional update semantics and state-checking protocols are required.
5. **Does `update-period: 5s` mean the 3.3 ConfigMap expires after 5 seconds?** No. That is the periodic check interval.
6. **Does an expired Lease automatically vanish or automatically stop the old JVM?** No. The client and application must execute the protocol and handle task lifecycle.
7. **Once there is a new leader, are all side effects from the old leader prevented?** Not yet. You need task cancellation, idempotency, and fencing where appropriate.
8. **Can 3.3 ConfigMap config/events be mixed with native in another version?** Not by default; check dependencies and supported protocols.

The lock resource is the shared coordination point, while the contention mechanism is the protocol that candidates follow together. For a Spring application to operate properly, connect that protocol to the right lock scope, API permissions, Pod state, and practical task protection.
