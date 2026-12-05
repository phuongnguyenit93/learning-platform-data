# Support conditions by Kubernetes client and release

In the **Leader Election** chapter of the **SPRING_CLOUD_KUBERNETES** module, the question "Does Spring Cloud Kubernetes support leader election?" must be answered with a specific combination: **release, Kubernetes client, module on the classpath, leader election mechanism, and runtime environment**.

An application that already uses `DiscoveryClient`, ConfigMap, or Secret does not automatically have the corresponding leader election mechanism. Conversely, the fact that a Kubernetes cluster has the Lease resource does not prove a Spring application has an implementation that uses Lease.

This lesson focuses on how to verify support capabilities and select the right configuration. The versions in the table are specific tags referenced for comparison; they do not represent every patch in the same branch and are not a list of versions to upgrade to simultaneously.

## 1. Scenario: three replicas, one coordination task

Suppose `invoice-worker` runs three replicas in the `lab` namespace. All replicas can serve health checks, but only one replica is allowed to actively dispatch invoice aggregation jobs at a time.

The project team is encountering one of the following situations:

- The application uses Fabric8 on an older Spring Cloud Kubernetes version and has an `OnGrantedEvent` listener.
- The application uses the official Kubernetes Java Client, but its dependencies only serve discovery/configuration.
- A newer project has a leader election mechanism based on the client's API, but has not enabled the right flag or is still listening to legacy events.
- During an upgrade, one group of Pods uses ConfigMap while the other group uses Lease.

These situations show similar symptoms such as "no leader observed" or "two Pods are both working," yet the fixes differ. You must identify the implementation before tuning RBAC or reducing retry intervals.

## 2. Distinguishing three layers of support

| Layer | What to determine | Example of a wrong conclusion if skipped |
| --- | --- | --- |
| Kubernetes client library | Fabric8 or official Kubernetes Java Client? Which leader election API exists? | The client has an algorithm so Spring must have integrated it |
| Spring Cloud Kubernetes | Does that release have the corresponding module, auto-configuration, and events? | Discovery works so leader election is already enabled |
| Kubernetes and deployment environment | Is the Lock API available, and do identity/permissions/network/readiness satisfy it? | The cluster has Lease so the app can definitely write a Lease |

In this lesson, "client-native mechanism" means using the leader election capability provided by the Kubernetes client. The word **native** here is not a claim about GraalVM native image or Spring AOT support; those capabilities must be verified separately per release.

Names also need to be kept distinct:

- `spring-cloud-kubernetes-fabric8-*`: integration family using Fabric8.
- `spring-cloud-kubernetes-client-*`: integration family using the official Kubernetes Java Client.
- Spring Cloud release train/BOM: the managed set of versions for Spring Cloud components.
- Spring Cloud Kubernetes version: the version of this project itself, such as `3.3.3` or `5.1.0`.

Do not use one component's version number as the version number for every other component. Select the Spring Boot/Spring Cloud combination according to the [official compatibility table](https://spring.io/projects/spring-cloud/) and let the BOM manage the corresponding modules.

## 3. Comparison table across specific tags

There are two implementation families to recognize:

- **Legacy Fabric8 mechanism:** integrates with Spring Integration's leader API, stores data in a ConfigMap, and publishes `OnGrantedEvent` and `OnRevokedEvent`.
- **Client leader-election-based mechanism:** has integration paths for both Fabric8 and the official Kubernetes Java Client in the newer referenced tags, using the `leader.election` property group and different events.

| Spring Cloud Kubernetes tag | Fabric8 | Official Kubernetes Java Client | Usage conclusion |
| --- | --- | --- | --- |
| `3.3.3` | Has leader module via legacy mechanism | No `spring-cloud-kubernetes-client-leader` module in this tag's module set | Do not copy new native examples into a `3.3.3` app merely by adding properties |
| `5.0.0` | Tag docs still present the legacy mechanism | Tag module set does not yet include the client-leader module | Do not assume every `5.0.x` version has the same capabilities |
| `5.0.5` | Docs cover both legacy and native paths | Has client-leader module and docs describing the native path | Pick the exact implementation and activation flag for the tag |
| `5.1.0` | Has auto-configuration for legacy and native paths | Has auto-configuration for native | Verify activation conditions; do not mix listeners from the two paths |

The basis for the first two rows is [leader documentation for tag 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/docs/modules/ROOT/pages/leader-election.adoc), [module list for 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/pom.xml), [tag 5.0.0 documentation](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/docs/modules/ROOT/pages/leader-election.adoc), and [module list for 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/pom.xml).

For `5.0.5`, compare the [tag documentation](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.5/docs/modules/ROOT/pages/leader-election.adoc) with the [module list](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.5/pom.xml). For `5.1.0`, you can inspect directly [client-leader module imports](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-client-leader/src/main/resources/META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports) and [Fabric8 leader module imports](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-fabric8-leader/src/main/resources/META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports).

The table does not identify the first patch that introduced each feature. A capability present in `5.0.5` is not proof that it existed in `5.0.0`. Likewise, the absence of an integration module in a given Spring Cloud Kubernetes tag does not mean the underlying Kubernetes Java Client library completely lacks a leader election API; integrating that API yourself is a different implementation scope.

## 4. Dependencies must match the client and implementation

### 4.1. Fabric8

The leader module specified by the documentation:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
```

In tags that have both paths, the same Fabric8 module can contain both legacy and native auto-configurations. Therefore, looking at the artifact name alone does not determine which mechanism is active; you must check configuration conditions and actual beans.

### 4.2. Official Kubernetes Java Client in tags that provide the module

Example module for tag `5.1.0`:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-client-leader</artifactId>
</dependency>
```

This artifact is a leader module; do not invent a starter name by prepending `spring-cloud-starter-`. The POM of [client-leader 5.1.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-client-leader/pom.xml) also shows Actuator is an optional dependency; do not assume adding the leader module automatically brings a full web server, health endpoints, and probe configuration into the application.

The XML snippets omit explicit versions assuming the project already has a compatible dependency management setup. If the current BOM does not manage the needed artifact, identify the right supporting release train first; do not grab a new leader JAR and drop it onto an older Spring Boot/Spring Framework base to try your luck.

### 4.3. Do not pull both client families just to avoid choosing

Adding both client families can create unexpected beans or auto-configurations. For the task in this lesson, choose one leader integration path, identify its direct dependencies, and verify transitive dependencies.

A `DiscoveryClient` calling a discovery server over HTTP also does not prove the application has an in-cluster `ApiClient` or `KubernetesClient` bean. Discovery capability and leader election capability must be evaluated separately.

In a real project, you can use the build tool's dependency report to record resolved versions. With Maven, the following example inspection command is for learners to run in their own project:

```powershell
mvn dependency:tree '-Dincludes=org.springframework.cloud:*,io.fabric8:*,io.kubernetes:*'
```

What to look for is the leader module version, the client family, and consistency with the BOM; not just the presence of any artifact containing `kubernetes`.

## 5. Having the dependency is still not enough: auto-configuration conditions

When investigating support, check bean activation conditions as well. For example, native source code at tag `5.1.0` requires:

| Integration path | Required client bean | Environment and flag conditions |
| --- | --- | --- |
| Fabric8 native | `io.fabric8.kubernetes.client.KubernetesClient` | Kubernetes detected, leader election condition enabled |
| Official Kubernetes Java Client native | `io.kubernetes.client.openapi.ApiClient` | Kubernetes detected, leader election condition enabled |

These conditions live in [Fabric8LeaderElectionAutoConfiguration](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/election/Fabric8LeaderElectionAutoConfiguration.java) and [KubernetesClientLeaderElectionAutoConfiguration](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-client-leader/src/main/java/org/springframework/cloud/kubernetes/client/leader/election/KubernetesClientLeaderElectionAutoConfiguration.java).

If the application runs outside a cluster, the cloud platform condition may not match. Forcing `spring.main.cloud-platform=KUBERNETES` in a test only changes environment detection; it does not create a cluster, token, CA, RBAC permissions, or network connectivity.

### 5.1. Distinguishing legacy flags and new flags

| Configuration | Meaning to verify |
| --- | --- |
| `spring.cloud.kubernetes.leader.enabled` | Flag for the legacy Fabric8 path |
| `spring.cloud.kubernetes.leader.election.enabled` | Flag enabling the native path in releases that implement it |
| `spring.cloud.kubernetes.configuration.watcher.ha.enabled` | Configuration Watcher's dedicated HA flag; at tag `5.1.0` it also enables the native leader election infrastructure |

At tag `5.1.0`, the legacy Fabric8 auto-configuration has a condition requiring the native path to be disabled. This selects the implementation inside one application; it does not coordinate other Pods running an older version. See [Fabric8LeaderAutoConfiguration](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderAutoConfiguration.java).

Also at this tag, the native activation condition is an OR condition between the native flag and Watcher's HA flag. Therefore, do not use `leader.enabled=false` alone to conclude that all leader election mechanisms are turned off. See [ConditionalOnLeaderElectionEnabled](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/election/ConditionalOnLeaderElectionEnabled.java).

An unknown property can sit in the `Environment` with no implementation consuming it. The fact that an application starts cleanly after adding `leader.election.enabled=true` to an older release does not prove the feature is enabled.

### 5.2. Feature presence and support lifecycle are two separate questions

The per-tag feature table tells you which implementation exists for reference. Before selecting a version for a long-running production system, you must also check the Spring Boot/Spring Cloud support lifecycle and the feature status in that release's documentation.

For example, the documentation for tag `5.1.0` describes the new native path as preview-oriented. This is a description of feature maturity, not a requirement to enable Java's `--enable-preview`. Do not assume every implementation path in a single released artifact shares the same operational history and compatibility contract. See [leader election documentation for tag 5.1.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/docs/modules/ROOT/pages/leader-election.adoc).

## 6. Configurations of the two mechanisms are not interchangeable

### 6.1. Example for the legacy Fabric8 mechanism

Example leader group selection at tag `3.3.3`:

```yaml
spring:
  application:
    name: invoice-worker
  cloud:
    kubernetes:
      leader:
        enabled: true
        namespace: lab
        role: invoice-dispatch
        config-map-name: invoice-leaders
```

The legacy property group consists of namespace, role, and ConfigMap name. These values together with the implementation's record storage format define the leader competition domain. Refer to [LeaderProperties 3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java).

This example selects the mechanism and competition group; it does not replace client, authentication, and RBAC requirements. If a business listener uses the Spring Integration API, verify that it receives the grant/revoke events of this path properly.

### 6.2. Example for the native mechanism at tag 5.1.0

Choose **one** of the two leader modules corresponding to the client in section 4. For the native hands-on variant, the configuration can be:

```yaml
spring:
  application:
    name: invoice-worker
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
      discovery:
        enabled: false
      leader:
        enabled: false
        election:
          enabled: true
          lock-namespace: lab
          lock-name: invoice-dispatcher
          use-config-map-as-lock: false
          wait-for-pod-ready: true
          publish-events: true
          lease-duration: 20s
          renew-deadline: 12s
          retry-period: 3s

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
```

`leader.enabled=false` makes explicit that the example is not choosing the legacy Fabric8 path. The native flag remains enabled under the `leader.election` group; the two lines do not conflict.

The timing values are examples, not optimal settings for every cluster. Keep timing relationships consistent with client requirements, accounting for API latency, GC, and process pauses when tuning. Timing properties use the `Duration` type; exact key names and defaults can be checked in [LeaderElectionProperties 5.1.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/election/LeaderElectionProperties.java).

The example disables ConfigMap/Secret PropertySources and discovery because this test only needs leader election. There is no need to add `spring.config.import: "kubernetes:"` just to enable leader election, nor is Spring Cloud LoadBalancer needed for the lock competition algorithm.

## 7. Lock, identity, and readiness are also support conditions

### 7.1. Checking the actual lock resource

The native mechanism can use Lease or ConfigMap depending on API availability and configuration. Lease is a resource in the `coordination.k8s.io` API group, commonly used for coordination; see [Kubernetes Leases](https://kubernetes.io/docs/concepts/architecture/leases/).

At tag `5.1.0`, both client implementations inspect cluster APIs to choose the lock. Do not treat `use-config-map-as-lock=false` as a hard command that guarantees Lease is used in every environment; confirm the selected lock through logs and actual resources.

At the same time, a `Forbidden` error during API inspection does not prove the cluster does not support Lease. On some execution paths, an API discovery failure causes initialization to fail instead of falling back to ConfigMap. Distinguish between an API not existing and an account lacking permission to access that API.

To check cluster conditions in the lab environment:

```powershell
kubectl api-resources --api-group=coordination.k8s.io
kubectl get --raw /apis/coordination.k8s.io/v1
```

These commands use the runner's credentials. To draw conclusions for the application, also verify against the permissions and connectivity of the ServiceAccount inside the Pod.

### 7.2. Candidates must share the same competition domain

For the same `invoice-dispatch` task, Pods must agree on:

- Compatible implementation and lock record format/algorithm.
- Actual lock resource type chosen.
- Lock namespace and lock name; for the legacy path, also the corresponding role/record key.
- Distinct candidate identity for each Pod.

`Lease/lab/invoice-dispatcher` and `ConfigMap/lab/invoice-dispatcher` are two different objects despite having the same name. `Lease/default/invoice-dispatcher` is also different from `Lease/lab/invoice-dispatcher`.

In the native properties at the referenced tag, lock namespace has its own default; explicitly declare `lock-namespace` instead of assuming it always equals the application's namespace. Pod namespace and lock namespace also serve two different purposes.

### 7.3. Avoiding a readiness and leadership deadlock

With `wait-for-pod-ready=true`, the candidate waits for the Pod to become Ready before joining the election. If every Pod's readiness also requires "already leader," the system can enter a circular wait:

```text
To elect leader -> must be Ready
To be Ready     -> must be elected leader
```

In this lab, healthy followers must still be able to become Ready. Leader state is used to enable background tasks, not as a prerequisite for all candidates to pass initial readiness.

Native code by default reads the candidate's own Pod to determine Ready status. Therefore, verify that the candidate name matches the Pod name and the identity has permission to read the Pod being checked. If customizing hostname or how identity is supplied, inspect how the implementation looks up the Pod.

## 8. RBAC must match the lock type and auxiliary requests

In the native hands-on variant, suppose the cluster has been confirmed to choose Lease at `lab/invoice-dispatcher`. A reference identity and permission setup:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: invoice-worker
  namespace: lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: invoice-worker-election
  namespace: lab
rules:
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    resourceNames: ["invoice-dispatcher"]
    verbs: ["get", "update"]
  - apiGroups: ["coordination.k8s.io"]
    resources: ["leases"]
    verbs: ["create"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: invoice-worker-election
  namespace: lab
subjects:
  - kind: ServiceAccount
    name: invoice-worker
    namespace: lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: invoice-worker-election
```

The two Lease rules are intentionally separated. `resourceNames` restricts GET/UPDATE by name, but does not restrict top-level resource CREATE in the same way. Combining `create` into a rule that only has `resourceNames` does not grant the ability to "create only a Lease with that name." See [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The `create` permission in the example covers Leases in the `lab` namespace; this is broader than a single lock name. If policy requires tighter restriction, evaluate having the platform pre-provision the lock in a format accepted by the client and omitting CREATE for the workload. That bootstrap approach must be verified with the specific client; do not assume every implementation can read an arbitrary empty Lease.

The Pod GET rule serves the readiness check of the native implementation in the example. It allows getting Pods in the namespace, not only the candidate's own Pod. When tighter restriction is needed, evaluate how dynamic Pod names are managed or an alternative readiness-checking mechanism supported by the implementation.

This is not a universal Role for every release. The legacy Fabric8 path may perform additional Pod/ConfigMap watch operations; the native path using ConfigMap will need permissions on the corresponding ConfigMap. Inspect actual requests made by the exact implementation instead of adding `get/list/watch` to every resource out of habit.

Leader election does not need permission to read Secrets merely because the module uses the same client family as Secrets PropertySource. Also do not bundle permission to read all ConfigMaps with permission to write coordination locks. If API discovery is separately restricted on the cluster, evaluate the required discovery path access rather than granting wildcards to the application.

## 9. Events must match the active mechanism

| What to handle | Legacy Fabric8 | Native path in referenced tags |
| --- | --- | --- |
| Current instance starts leading | `OnGrantedEvent` | `StartLeadingEvent` |
| Current instance stops leading | `OnRevokedEvent` | `StopLeadingEvent` |
| Receive leader identity notification | Per legacy path API/logic | `NewLeaderEvent` |

Native events reside in the `org.springframework.cloud.kubernetes.commons.leader.election.events` package. [LeaderElectionCallbacks 5.1.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/election/LeaderElectionCallbacks.java) shows the callbacks that publish each event type and are controlled by `publish-events`.

A listener only listening for `OnGrantedEvent` will not magically turn into a `StartLeadingEvent` listener after swapping dependencies. Conversely, `NewLeaderEvent` is a notification about the observed leader; do not use that event as a signal for every instance to start leader tasks.

### Example adapter for native events

Enable `@EnableScheduling` in application configuration. The following class only emits a tick in logs to verify the event path, performing no business side effects:

```java
package example.invoice;

import java.util.concurrent.atomic.AtomicBoolean;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cloud.kubernetes.commons.leader.election.events.StartLeadingEvent;
import org.springframework.cloud.kubernetes.commons.leader.election.events.StopLeadingEvent;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class LeaderTickProbe {
    private static final Logger log = LoggerFactory.getLogger(LeaderTickProbe.class);
    private final AtomicBoolean leading = new AtomicBoolean(false);

    @EventListener
    public void onStartLeading(StartLeadingEvent event) {
        leading.set(true);
        log.info("local leader work enabled");
    }

    @EventListener
    public void onStopLeading(StopLeadingEvent event) {
        leading.set(false);
        log.info("local leader work disabled");
    }

    @Scheduled(fixedDelay = 5000)
    public void tick() {
        if (leading.get()) {
            log.info("leader-only tick");
        }
    }
}
```

The example verifies that local start/stop actually wires into application logic. `AtomicBoolean` only gates entry into a processing iteration based on state at check time; it does not abort an already-running task, cancel an already-sent HTTP request, or provide fencing for external data.

For real work, you need mechanisms to stop accepting new work upon leadership loss, manage in-flight tasks, and handle duplicates or stale workers at the write target. Leader election support in a release does not by itself prove the requirement "each task produces a side effect exactly once."

## 10. Testing layer by layer to confirm a supported combination

The steps below are instructions for running in a lab environment. They do not assert that any particular cluster has been pre-tested.

### 10.1. Prepare a consistent native variant

Use the same JVM application image built with the chosen client module, the configuration from section 6.2, and the event adapter from section 9. The application includes a web server and Actuator for probes. The `lab` namespace already exists.

Example workload, replacing the illustrative image with your actual image:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-worker
  namespace: lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: invoice-worker
  template:
    metadata:
      labels:
        app: invoice-worker
    spec:
      serviceAccountName: invoice-worker
      containers:
        - name: app
          image: registry.example.com/training/invoice-worker:1.0.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
```

In-cluster authentication must be provisioned for the Pod. If the environment disables token automounting and lacks an alternative authentication mechanism, declaring `serviceAccountName` alone is not enough for the client to call the API.

### 10.2. Verify sequentially, without modifying multiple layers at once

| Verification layer | Evidence to collect |
| --- | --- |
| Dependency | Leader module and client family resolved to the right versions |
| Auto-configuration | Correct leader path activated; not just a property sitting in `Environment` |
| Authentication and API | Client connects to API server, valid CA/token, lock type determined |
| RBAC | Lock operations permitted; readiness failures do not stem from missing Pod read permission |
| Readiness | Candidates can become Ready before being elected |
| Leader election | Lock has a holder and is renewed; when the leader leaves, a candidate takes over |
| Application integration | Only the instance receiving local start runs ticks; stop halts accepting new work iterations |

If you need Spring Boot's condition evaluation report, use debug mode or the conditions endpoint within controlled administrative access. Do not expose all of Actuator publicly just to inspect beans.

### 10.3. Observe the right resource type

For the variant confirmed to use Lease:

```powershell
kubectl -n lab get pods -l app=invoice-worker
kubectl -n lab get lease invoice-dispatcher -o yaml
kubectl -n lab logs -l app=invoice-worker --all-containers=true --prefix=true --max-log-requests=3
```

Cross-check the Lease holder, each Pod's logs, and the illustrative business ticks. Do not just count "leader" lines at a single glance because old and new leaders may both appear in the same historical log window.

If the implementation selected ConfigMap, observe the corresponding lock ConfigMap. Not seeing a Lease in an application using the legacy ConfigMap mechanism is expected behavior, not an error requiring extra Lease permissions.

Users authorized to inspect identities can evaluate RBAC with `kubectl auth can-i` for the workload's ServiceAccount, including permissions through corresponding groups. Example checks for the Role in section 8:

```text
get    leases/invoice-dispatcher in lab     -> allowed
update leases/invoice-dispatcher in lab     -> allowed
create leases in lab                        -> allowed per example
update leases/other-lock in lab             -> denied
get    any secrets in lab                   -> not granted by this Role
```

The effective result is the aggregate permission from all bindings. One narrow Role does not remove broad permissions granted by another binding.

### 10.4. Perform a controlled handover test

In the lab, identify the Pod currently holding leadership and stop that Pod according to your environment's test procedure. Observe:

1. Timeline of task stoppage or disappearance of the old Pod.
2. Lock record and last renewal time.
3. Instance receiving the new leader start event.
4. Ticks appearing only on the instance with new local leadership in steady state.

Takeover duration depends on whether stopping releases the lock, lease duration, retry schedule, API latency, and scheduling. Do not use a single YAML timeout value to promise exact failover timing across all cases.

## 11. Upgrading or switching clients requires checking protocol compatibility

Suppose the old group uses ConfigMap and `OnGrantedEvent`, while the new group switches to Lease and `StartLeadingEvent`. During a rolling rollout, both groups can coexist. If they compete on two different locks, each group can elect its own leader for the same business task.

Even if both use a ConfigMap with the same name, you must still compare record format, role, keys/annotations, and algorithm. Matching object names are not a compatibility contract between two implementations.

A migration plan must explicitly decide:

| Item | What must be decided |
| --- | --- |
| Business leader domain | Same task or two independent tasks? |
| Lock compatibility | Same type, namespace, name, and record storage protocol? |
| Listener | Which start/stop events actually enable/disable work? |
| Coexistence phase | Can you ensure only one mechanism accepts work? |
| Stop and takeover | Who stops accepting work, and how are in-flight tasks handled? |
| Rollback | Does reverting to the old path create two independently competing groups? |

If compatibility is not proven, choose a controlled cutover window: stop the old mechanism from accepting work, verify old workers have stopped or are blocked at the write target, and only then activate the new mechanism. For strict requirements, idempotency or fencing at the target system is needed to limit the impact of stale workers.

This is a design consequence of changing coordination protocols, not a reason to always stop all HTTP traffic. Background tasks and HTTP serving can have separate lifecycles if the application is designed that way.

## 12. Choose features matching the module's needs

`DiscoveryClient` locates service instances; Spring Cloud LoadBalancer selects the call target; ConfigMap/Secret supplies configuration. Those capabilities do not automatically pick one Pod to run a background task.

For Configuration Watcher, check the release's specific HA feature. Current referenced documentation describes `spring.cloud.kubernetes.configuration.watcher.ha.enabled=true` as both selecting Watcher's HA mode and enabling the corresponding leader infrastructure. Enabling the native leader election flag alone does not automatically make Watcher run its informer only on the leader. See [Configuration Watcher — High Availability](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If the application only serves stateless HTTP and has no exclusive coordination work, leader election may not be needed. If the task is managed by a Kubernetes CronJob or another orchestration system, evaluate that system's concurrency control and duplicate handling before adding a leader election layer inside each service.

## 13. Quick diagnosis by missing condition

| Symptom | Condition to check first |
| --- | --- |
| Added new properties but no leader bean exists | Does the release have the module and auto-configuration consuming those properties? |
| Discovery works but leader does not run | Was the right leader module added and is the required client bean present? |
| Native does not activate when running locally | Do the cloud platform condition, client, and actual credentials match? |
| Leader logs appear but tasks do not start | Does the listener subscribe to the right events? Is `publish-events` enabled? |
| All Pods wait with no lock | Is there a circular wait between readiness and leadership? |
| `Forbidden` on Lease or Pod | Are ServiceAccount, namespace, and request verb correct? |
| No Lease seen but a leader ConfigMap exists | Is the implementation using a ConfigMap lock by design? |
| Two leaders after switching client/release | Are there two independent lock types, namespaces, roles, or protocols? |
| Disabled legacy flag yet native still runs | Is the native flag or Watcher's HA flag activating the new path? |
| Failover occurs yet tasks are still processed twice | Do task-stopping behavior and idempotency/fencing meet business requirements? |

Completion evidence for a deployment combination should record: resolved versions, client family, leader module, activation flags, lock type/namespace/name, identity, required permissions, event types, and handover test results. A statement like "supports leader election" has operational value only when tied to those specific conditions.
