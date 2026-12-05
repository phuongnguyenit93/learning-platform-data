# Configuring identity, namespace, and election group scope

In the **Leader Election** chapter of the **SPRING_CLOUD_KUBERNETES** module, the question "is there one leader or two leaders?" only makes sense once **which election group** has been identified. Two Pods belonging to two different groups can both be leaders while the election mechanism is still working properly.

This lesson focuses on the three choices that determine that scope:

- Which identity represents each candidate?
- Which namespace holds the Pods and the election record?
- Which instances compete for the same leader slot?

The lab uses **Spring Cloud Kubernetes Fabric8 leader 3.3.3, storing records in a ConfigMap**. This is the specific version scope of the example, making it possible to verify exactly how IDs and group keys are constructed. The final section compares against the native Lease-based mechanism; do not mix the two property sets.

After this lesson, you can configure a three-replica group, observe the leader by exact Pod identity, and design independent groups without accidentally running duplicate work.

## 1. Three types of identity to distinguish

Suppose the `report-worker` application runs three Pods for redundancy on daily report generation:

```text
report-worker-7b8c-a1
report-worker-7b8c-b2
report-worker-7b8c-c3
```

The Pods can share the same ServiceAccount yet must still have distinguishable candidate IDs.

| Value | Represents | Must it be identical across replicas in the same group? |
| --- | --- | --- |
| `spring.application.name` | Spring application name | Usually identical |
| ServiceAccount | Authentication identity when calling the Kubernetes API | Can be identical |
| Candidate ID | Instance participating in the election | Must distinguish concurrent candidates |
| Leader role | Workload role needing one leader | Must be identical if competing for one slot |
| Pod UID | Specific lifecycle of the Pod object | Different across Pods |
| ConfigMap name and namespace | Where the election record is stored | Must be identical within the same group |

The ServiceAccount solves API call authorization; it is not each candidate's ID. Similarly, renaming the Spring application does not by itself guarantee two election groups are separated.

Pod UID is useful for distinguishing Pod lifecycles, especially when Pod names are reused. However, do not arbitrarily replace the candidate ID with UID if the leader implementation also uses that ID to look up the Pod by name.

## 2. Candidate ID of the Fabric8 implementation in the lab

In version `3.3.3`, auto-configuration creates `DefaultCandidate` from:

```text
Candidate ID = LeaderUtils.hostName()
Candidate role = spring.cloud.kubernetes.leader.role
```

This is behavior of the selected implementation, not a universal property across all leader election libraries. [Fabric8LeaderAutoConfiguration 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderAutoConfiguration.java).

`LeaderUtils.hostName()` prefers the `HOSTNAME` environment variable; if empty, it takes the hostname from the Java environment. [LeaderUtils 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderUtils.java).

In the lab, explicitly bind `HOSTNAME` to the Pod name using the Downward API:

```yaml
env:
  - name: HOSTNAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
```

`HOSTNAME` serves this implementation's candidate creation. `POD_NAME`, `POD_NAMESPACE`, and `POD_UID` also assist with logging, identity correlation, and Pod tracing. The Downward API exposes these metadata fields without the process having to call the API to read them itself. [Kubernetes: Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

Do not set the same value such as `report-worker` for `HOSTNAME` across all replicas. Processes sharing the same ID can be recognized as the same candidate rather than three independent candidates.

In this implementation, the ID is also used as the Pod name for readiness checks. Therefore, setting `HOSTNAME` to an IP, an arbitrary UUID, or a logical name different from the Pod name can prevent the readiness check from finding the right object. [Fabric8PodReadinessWatcher 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8PodReadinessWatcher.java).

Do not invent a property such as `spring.cloud.kubernetes.leader.identity` and assume the library will use it. Before customizing the candidate, inspect the extension points and Pod lookup logic of the exact version.

## 3. An election group is defined by storage location and record key

For the ConfigMap lab, the group boundary can be described as follows:

```text
Election group =
    Kubernetes cluster
  + ConfigMap namespace
  + ConfigMap name
  + leader key inside data
```

The leader key of the `3.3.3` implementation is constructed from:

```text
leaderKey = leader-id-prefix + candidate role
```

With the configuration:

```yaml
spring:
  cloud:
    kubernetes:
      leader:
        config-map-name: report-leaders
        leader-id-prefix: "leader.id."
        role: daily-report
```

the corresponding key is:

```text
leader.id.daily-report
```

When a Pod holds the leader position, the ConfigMap can contain data such as:

```yaml
data:
  leader.id.daily-report: report-worker-7b8c-b2
```

How this key is constructed and read is defined in `LeadershipController`. [LeadershipController 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeadershipController.java).

Two replicas wishing to compete for the same slot must agree on namespace, ConfigMap name, and key. They differ only in candidate ID.

```mermaid
flowchart TD
    A["Pod A: unique ID"] --> G["report-leader-lab / report-leaders / leader.id.daily-report"]
    B["Pod B: unique ID"] --> G
    C["Pod C: unique ID"] --> G
    G --> L["One leader record for daily-report"]

    D["Other Pod: role monthly-report"] --> H["report-leader-lab / report-leaders / leader.id.monthly-report"]
    H --> M["Independent record for monthly-report"]
```

In the example above, there can be one leader for `daily-report` and one leader for `monthly-report`. That is valid if the two roles represent two independent workloads.

Choose role and prefix values that form a valid ConfigMap key. Do not create arbitrary group names containing characters disallowed in `data` keys.

## 4. Pod namespace, client namespace, and record namespace

Three values are easily confused:

| Namespace | Meaning in the lab |
| --- | --- |
| Pod namespace | Where the candidate actually runs |
| Default Kubernetes client namespace | Where requests without an explicit namespace are executed |
| `spring.cloud.kubernetes.leader.namespace` | Where the selected Fabric8 implementation looks for the leader ConfigMap |

The lab intentionally keeps all three equal to `report-leader-lab`.

One detail to note in `3.3.3`: the controller accesses the ConfigMap in the configured leader namespace, whereas Pod readiness checks use the Kubernetes client's namespace. Merely moving the ConfigMap to a shared namespace does not automatically create a proper cross-namespace election model. [Fabric8LeadershipController 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

An inference to avoid:

```text
Pod runs in team-a
default client in team-a
leader.namespace set to shared-locks

=> Not enough to conclude candidates in team-a and team-b
   properly look up all Pods and elect safely together.
```

If a group truly needs to span multiple namespaces, verify that the implementation supports locating each candidate, selecting the namespace per request, and granting corresponding RBAC. Do not simply open cluster-wide permissions to mask lookup bugs.

The same ConfigMap name in two namespaces represents two independent objects. The same name in two clusters is likewise not a shared lock.

## 5. Spring configuration for the daily report group

### 5.1. Dependencies and configuration

The Spring Boot project needs a compatible version set managed by a BOM. The sample aligns with Spring Cloud Kubernetes `3.3.3`; the leader dependencies are:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

The Fabric8 implementation uses a ConfigMap and publishes `OnGrantedEvent`, `OnRevokedEvent` per Spring Integration's leader API. [Spring Cloud Kubernetes 3.3: Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

Packaged `application.yaml` configuration:

```yaml
spring:
  application:
    name: report-worker
  cloud:
    discovery:
      enabled: false
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
      leader:
        enabled: true
        auto-startup: true
        namespace: report-leader-lab
        config-map-name: report-leaders
        role: daily-report
        leader-id-prefix: "leader.id."
        create-config-map: false
        update-period: 5s

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
  info:
    leader:
      enabled: true
```

The namespace, ConfigMap, and role values are deployment settings for the lab. `create-config-map: false` means the process will not auto-create a missing ConfigMap; infrastructure must create it beforehand.

`update-period` controls the check interval of this implementation, not a Lease duration. Properties such as `role`, `namespace`, `leader-id-prefix`, and `create-config-map` belong to `LeaderProperties` of the version in use. [LeaderProperties 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java).

The lab does not need `DiscoveryClient`, LoadBalancer, or ConfigMap PropertySource via the API to define the election group. If the application adds those features, their permissions are evaluated separately.

### 5.2. Recording events and identity

In a Spring Boot application with component scanning covering the package below, you can add:

```java
package com.example.report;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.core.env.Environment;
import org.springframework.integration.leader.Candidate;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.stereotype.Component;

@Component
public class LeadershipAudit {

    private static final Logger log =
            LoggerFactory.getLogger(LeadershipAudit.class);

    private final Candidate candidate;
    private final String podUid;

    public LeadershipAudit(Candidate candidate, Environment environment) {
        this.candidate = candidate;
        this.podUid = environment.getProperty("POD_UID", "unknown");
    }

    @EventListener
    public void granted(OnGrantedEvent event) {
        log.info("leadership_granted candidate={} role={} podUid={}",
                candidate.getId(), candidate.getRole(), podUid);
    }

    @EventListener
    public void revoked(OnRevokedEvent event) {
        log.info("leadership_revoked candidate={} role={} podUid={}",
                candidate.getId(), candidate.getRole(), podUid);
    }
}
```

This component only logs election evidence. It does not automatically restrict a `@Scheduled` method or cancel already-running tasks; the application must connect leadership state to the actual task lifecycle.

## 6. Creating infrastructure and a three-replica Deployment

### 6.1. Namespace, ServiceAccount, ConfigMap, and RBAC

Use the lab cluster with an account allowed to create the corresponding resources. Save the following content as `report-leader-infra.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: report-leader-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: report-leader-lab
automountServiceAccountToken: true
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: report-leaders
  namespace: report-leader-lab
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-leader-access
  namespace: report-leader-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-leaders"]
    verbs: ["get", "list", "watch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-leader-access
  namespace: report-leader-lab
subjects:
  - kind: ServiceAccount
    name: report-worker
    namespace: report-leader-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: report-leader-access
```

The Role grants access to the selected ConfigMap and read access to Pod status in the namespace. It does not allow creating ConfigMaps, modifying Pods, reading Secrets, or operating on Leases.

With `resourceNames`, a `list` or `watch` request must include a matching name field selector. This template is based on Fabric8's by-name ConfigMap call path; if changing SDKs or watch mechanics, inspect actual requests before keeping this exact restriction. [Kubernetes: Referring to resources](https://kubernetes.io/docs/reference/access-authn-authz/rbac/#referring-to-resources).

The deployment identity creates the initial ConfigMap; runtime only updates that object. Do not use the leader ConfigMap to store business configuration or attach labels that trigger Configuration Watcher, because election record updates are not business policy changes.

### 6.2. Deployment

Build an image from the Spring Boot application with the configuration and component from section 5. Replace the example image with a real image pullable by the cluster, and save as `report-worker.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: report-worker
  namespace: report-leader-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: report-worker
  template:
    metadata:
      labels:
        app: report-worker
    spec:
      serviceAccountName: report-worker
      automountServiceAccountToken: true
      containers:
        - name: application
          image: registry.example.com/learning/report-worker:leader-lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: HOSTNAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: KUBERNETES_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: SPRING_CLOUD_KUBERNETES_LEADER_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 5
            periodSeconds: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 15
            periodSeconds: 10
```

Do not make readiness depend on `isLeader` in this lab. Candidates need to be ready in order to win leadership; if every follower is unready simply because it is not yet leader, a deadlock dependency cycle can form where nobody can advance.

Apply and wait for Pods:

```powershell
kubectl apply -f report-leader-infra.yaml
kubectl apply -f report-worker.yaml
kubectl rollout status deployment/report-worker -n report-leader-lab --timeout=180s
kubectl get pods -n report-leader-lab -l app=report-worker
```

## 7. Reading back configuration and evidence from each replica

### 7.1. Correlating Pods and candidates

```powershell
kubectl get pods -n report-leader-lab -l app=report-worker -o 'custom-columns=NAME:.metadata.name,UID:.metadata.uid,SA:.spec.serviceAccountName,PHASE:.status.phase'
kubectl get configmap report-leaders -n report-leader-lab -o yaml
```

Check:

- There are three Pods with distinct names and UIDs.
- All three use the `report-worker` ServiceAccount.
- The `leader.id.daily-report` entry points to a valid Pod name.
- The Pod recorded as leader is ready and belongs to the expected candidate set.

The ConfigMap does not contain a full list of all candidates. A single key with one value only shows the current leader record for that key; it is not enough to conclude only one process is executing the task.

Read each Pod's logs:

```powershell
kubectl logs deployment/report-worker -n report-leader-lab --all-pods=true --prefix=true --tail=100
```

If `kubectl` does not yet support `--all-pods` for Deployment logs, retrieve each Pod name and run `kubectl logs pod/<pod-name>`.

When reviewing logs, record candidate ID, role, Pod UID, and timestamp. Include UID to avoid misattributing events from an old Pod to a new Pod with a reused name.

### 7.2. Inspecting leader info directly on each Pod

Pick a Pod from the list and open a port-forward:

```powershell
kubectl port-forward pod/<pod-name> -n report-leader-lab 18080:8080
```

Replace `<pod-name>` with the actual name. In another terminal:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/actuator/info' | ConvertTo-Json -Depth 5
```

Illustrative output on the Pod holding leadership:

```json
{
  "leaderElection": {
    "leaderId": "report-worker-7b8c-b2",
    "role": "daily-report",
    "isLeader": true
  }
}
```

Repeat for all three Pods. In steady state, every Pod should observe the same leader for the role, and only the Pod holding leadership reports `isLeader: true`.

Do not infer results for all three Pods from three requests through a Kubernetes Service. Load balancing does not guarantee requests hit three different instances sequentially.

### 7.3. Checking permissions in the exact namespace

Using an account authorized to impersonate the corresponding identity and groups:

```powershell
$workerIdentity = 'system:serviceaccount:report-leader-lab:report-worker'
$workerGroups = @(
    '--as-group=system:authenticated'
    '--as-group=system:serviceaccounts'
    '--as-group=system:serviceaccounts:report-leader-lab'
)

kubectl auth can-i get configmaps/report-leaders -n report-leader-lab --as=$workerIdentity @workerGroups
kubectl auth can-i update configmaps/report-leaders -n report-leader-lab --as=$workerIdentity @workerGroups
kubectl auth can-i watch configmaps/report-leaders -n report-leader-lab --as=$workerIdentity @workerGroups
kubectl auth can-i get pods -n report-leader-lab --as=$workerIdentity @workerGroups
kubectl auth can-i create configmaps -n report-leader-lab --as=$workerIdentity @workerGroups
kubectl auth can-i update configmaps/another-lock -n report-leader-lab --as=$workerIdentity @workerGroups
kubectl auth can-i get configmaps/report-leaders -n default --as=$workerIdentity @workerGroups
kubectl auth can-i list secrets -n report-leader-lab --as=$workerIdentity @workerGroups
```

Expected output:

```text
yes
yes
yes
yes
no
no
no
no
```

An error denying impersonation must be resolved on the testing account, not recorded as a candidate permission result. `can-i` verifies request policy; you still must observe the live process using the right credentials and namespace. [Kubernetes: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/).

A ConfigMap list command without a name constraint may be denied in this lab because the Role uses `resourceNames`. Do not open namespace-wide read access just to make a generic check command succeed.

## 8. Testing election group scope

### 8.1. Same group, adding one replica

Scale the Deployment in the lab:

```powershell
kubectl scale deployment/report-worker -n report-leader-lab --replicas=4
kubectl rollout status deployment/report-worker -n report-leader-lab --timeout=180s
```

The new Pod has its own ID while keeping the same namespace, ConfigMap, and role. It joins the existing group; adding a replica does not add a second leader slot.

Re-verify the ConfigMap, each Pod's info endpoint, and event logs. You must inspect the new candidate set instead of relying only on the record from before scaling.

### 8.2. Two independent roles in the same ConfigMap

Suppose you need to add a monthly reporting job. Create another lab Deployment using the same image and namespace/identity settings, but with:

```yaml
spring:
  cloud:
    kubernetes:
      leader:
        namespace: report-leader-lab
        config-map-name: report-leaders
        leader-id-prefix: "leader.id."
        role: monthly-report
```

When creating the new Deployment, change its name, selector, and Pod labels consistently so they do not collide with the old Deployment. Keep the ID derived from the Pod name; do not use a static hostname for the new group.

The ConfigMap can then contain:

```yaml
data:
  leader.id.daily-report: report-worker-7b8c-b2
  leader.id.monthly-report: monthly-worker-6d9f-d4
```

Having two leaders for two different positions is the expected outcome.

If both roles still run the same "daily report" task, the system has been misconfigured into two groups doing the same job. That is a scope design error, not evidence that one group elected two leaders.

The auto-configuration pattern in this lab creates one candidate for one role in the context. Do not declare a list of roles or add multiple `Candidate` beans assuming all leader components will automatically partition accordingly; explicit design and support are required if one process participates in multiple groups.

### 8.3. Matrix of changes

| Difference between two replica sets | Still sharing the same group in the lab's ConfigMap model? |
| --- | --- |
| Only candidate ID differs | Yes |
| Only Deployment name differs | Yes, if storage location and key remain the same |
| Only `spring.application.name` differs | Yes, if group properties do not change |
| Only ServiceAccount differs | Potentially yes, if both have permissions and group values match |
| Different role producing a different key | No |
| Different `leader-id-prefix` producing a different key | No |
| Different ConfigMap name | No |
| Different namespace holding the ConfigMap | No |
| Different cluster | No |

Actual scope depends on the **final stored key**, not merely whether the role or prefix strings differ. Pick a fixed prefix convention and clear role names to avoid string concatenation accidentally producing the same key.

A sensible convention:

```text
Namespace:  environment or operational domain
ConfigMap:  a group of workloads sharing administrative ownership
Role:       a single job requiring a leader
Candidate:  a specific Pod
```

For example, role `daily-report-tenant-a` may make sense if tenant A needs an independent leader. Appending `v2` to the role simply because of a new release can accidentally create an extra group for the same tenant.

## 9. Logical groups are not security boundaries

Two different roles in the same ConfigMap separate leader slots logically. However, RBAC grants update access to the entire ConfigMap object; it cannot restrict access to a single key inside `data`.

Therefore, a candidate granted permission to update `report-leaders` has the ability to affect data belonging to other roles stored in that same object.

If two workloads have different owners or trust levels, consider:

- Separate ConfigMaps per permission domain.
- Separate ServiceAccounts and RoleBindings.
- Separate namespaces when clearer operational and data boundaries are required.

Switching to a different ConfigMap in the lab also requires creating the new object and updating `resourceNames` accordingly. Otherwise, a Forbidden error only indicates mismatched permissions; it has not verified whether the new group works.

Similarly, a separate ServiceAccount does not create a separate logical group by itself. Two identities authorized on the same record and same key can still compete for one leader slot.

## 10. Changing groups during a rollout is a coordination change

When rolling out a new version while wanting a single leader for the same workload, keep stable:

```text
cluster
namespace
ConfigMap
leader key
```

Candidate IDs can change with new Pods. Both application versions must be compatible with the same work contract and task-stopping behavior upon losing leadership.

If you change `role`, namespace, or ConfigMap name during a rolling update, the following can happen:

```text
Old version Pod -> old group -> old leader
New version Pod -> new group -> new leader

Both leaders are valid with respect to their own groups.
```

Renaming the key is not a "handover" operation between two groups. You need a migration plan so the old task stops or is blocked before the new group creates side effects.

Options depending on the system:

| Migration goal | What must be designed |
| --- | --- |
| Keep one group across two versions | Keep the same storage location, key, and compatible protocol |
| Split into two genuinely independent jobs | Define distinct business side effects per role |
| Move lock storage location | Coordinate stop/start or block unintended side effects |
| Run the same workload across multiple clusters | Coordination mechanism extending beyond each cluster's local lock |

Do not delete the active leader record to "force a re-election" and assume the old task has stopped. Changing the record does not terminate an executing thread or an in-flight business request.

## 11. Comparing with the native Lease-based mechanism

Current Spring Cloud Kubernetes documentation also describes a native mechanism enabled via `spring.cloud.kubernetes.leader.election.enabled`. That mechanism uses properties such as `lock-name`, `lock-namespace` and events `StartLeadingEvent`, `StopLeadingEvent`; it is not the event and configuration set of the Fabric8 `3.3.3` lab. [Spring Cloud Kubernetes: Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

Example native configuration snippet for comparison, valid only with a dependency set supporting it:

```yaml
spring:
  cloud:
    kubernetes:
      leader:
        election:
          enabled: true
          lock-name: daily-report-lock
          lock-namespace: report-leader-lab
          use-config-map-as-lock: false
```

In the native mechanism, the group is determined by the selected lock resource type, namespace, and lock name within the same cluster. Do not assume the legacy ConfigMap implementation's `spring.cloud.kubernetes.leader.role` will partition a single Lease into multiple roles.

When the mechanism chooses Lease:

```text
Group = cluster + Lease + namespace + Lease name
Holding candidate = holderIdentity in the record
```

A Lease has fields such as `holderIdentity`, `renewTime`, and `leaseDurationSeconds`. They do not share the same structure as the `leader.id.daily-report` key in the lab's ConfigMap. [Kubernetes: Lease API](https://kubernetes.io/docs/reference/kubernetes-api/coordination/lease-v1/).

Kubernetes uses Lease for coordination and leader election, but the existence of this resource does not automatically bind Java job schedules to leadership. The application must still control tasks according to the library's events and contract. [Kubernetes: Leases](https://kubernetes.io/docs/concepts/architecture/leases/).

Before switching implementations, compare:

| Component | What to verify |
| --- | --- |
| Dependencies | Which client and leader implementation are loaded |
| Candidate ID | Where it comes from and whether it matches Pod lookup |
| Group lock | ConfigMap/key or Lease/name |
| Namespaces | Pod, client, and lock namespaces |
| Events | Do existing listeners handle the new event types? |
| RBAC | Core API group for ConfigMap or `coordination.k8s.io` for Lease |
| Cutover | How long old and new groups could run concurrently |

Do not merely rename properties while keeping the old mechanism's listeners and permissions.

## 12. Troubleshooting errors by group configuration

| Symptom | What to check |
| --- | --- |
| No candidate selected | Pod readiness, whether ID matches Pod name, permissions, and ConfigMap existence |
| Logs identify the same candidate on multiple Pods | `HOSTNAME` statically set or unexpectedly overridden |
| Two leaders report running the same task | Are both truly using the same cluster, namespace, ConfigMap, and key? |
| Same role yet still two leaders | Do ConfigMap, namespace, or prefix differ? |
| Two unrelated applications contend with each other | Accidental shared group from copied configuration |
| Fails only after changing namespace | Client, Pod, and record namespaces no longer match |
| Forbidden when updating the record | Subject, namespace, resource name, and verbs do not match the Role |
| ConfigMap missing and cannot be created | `create-config-map: false` while infrastructure has not created it |
| Every Pod's Ready status is false | Does readiness depend on becoming leader? |
| Granted event logged yet tasks still run on follower | Task lifecycle is not bound to leadership |

An easy mistake to make is confusing leader role with Kubernetes Role. `daily-report` is the election role; `report-leader-access` is the RBAC object name. Renaming the RBAC object does not change the election group.

When investigating, record a complete set of facts:

```text
cluster/context
podNamespace, podName, podUid
candidateId
implementationVersion
lockKind, lockNamespace, lockName
leaderKey or role per implementation
ServiceAccount
leadership event and timestamp
```

Having only a line saying "isLeader=true" without the values above easily makes two independent groups look like one broken group.

## 13. Lab exercises and completion criteria

Perform on the lab cluster:

1. Deploy three replicas with the `daily-report` role and verify each candidate ID.
2. Correlate each Pod's info with the `leader.id.daily-report` record.
3. Scale up one replica and verify it still joins the same group.
4. Create a Deployment with the `monthly-report` role and explain why two leaders can exist.
5. Redesign a case where two groups are actually running the same job.
6. Plan a rollout that preserves the group, then plan a migration to a new lock.
7. Explain the changes required if migrating to the native Lease-based implementation.

Acceptance table:

| Criterion | Evidence |
| --- | --- |
| Candidate-distinguishing ID | Each Pod has a candidate ID matching its own name |
| Consistent namespaces | Pod, client, and ConfigMap match the lab design |
| Group fully described | Includes cluster, namespace, ConfigMap, and leader key |
| Per-replica evidence | State and events observed alongside Pod UID |
| Scaling keeps the right group | New Pod does not create a separate election lock |
| Roles properly understood | Two independent roles map to two independent jobs |
| Properly scoped permissions | Access to required record succeeds; out-of-contract resources denied |
| Planned migration | Does not assume a new lock revokes the old group's leadership |
| Clear implementation | Does not mix ConfigMap/Lease properties and events |

Identity answers "which candidate," while namespace and key answer "electing together for which slot." When these three parts are clearly configured and verified, observing leaders, separating workloads, and deploying new versions have a solid foundation for accurate assessment.
