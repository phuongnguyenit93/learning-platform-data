# Tracking Leader Transitions

## Objective and Scope

In the **Observability** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson teaches how to track when an instance is granted or revoked the leader role. The goal is to know **who currently claims leadership, when the role changes, and whether handoffs affect work**.

The running scenario is `orders-worker`, which has three separate capabilities: serving HTTP, using Kubernetes configuration, and running a leader-only task. `DiscoveryClient` or Spring Cloud LoadBalancer does not automatically restrict a background task to a single replica; leader election is a separate coordination mechanism.

After this lesson, you will be able to:

- Log leadership grant and revocation events with full instance identity, role, and election lock details.
- Use counters, gauges, and observed durations to detect abnormal transitions.
- Cross-check application events against the ConfigMap, Pod status, and RBAC.
- Practice a controlled handoff by deleting one Pod in a lab environment.
- Understand the limits of local observation, sampled metrics, and missing events when a process dies.

**Example baseline:** Java 17 or later, Spring Boot 3.5.x, and Spring Cloud Kubernetes **3.3.x with Fabric8 leader using ConfigMap**. Dependencies are managed via the project's compatible Spring Boot/Spring Cloud version set. This lesson does not assume the Lease mechanism or event APIs from another branch.

## 1. Lock Down the Mechanism Before Choosing Events

With the ConfigMap implementation in Spring Cloud Kubernetes 3.3, instances compete for leadership of a role. The winning instance receives `OnGrantedEvent`; when leadership is revoked within an observable lifecycle flow, the old instance receives `OnRevokedEvent`. These events carry the leadership `Context` and role. [Source: Spring Cloud Kubernetes 3.3 — Leader election](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

Do not mix configuration properties across these two mechanisms:

| Aspect | Primary Example in This Lesson | Another Mechanism Described in Newer Docs |
| --- | --- | --- |
| Property family | `spring.cloud.kubernetes.leader.*` | `spring.cloud.kubernetes.leader.election.*` |
| Lock | ConfigMap | Can use Lease or ConfigMap |
| Events | `OnGrantedEvent`, `OnRevokedEvent` | `StartLeadingEvent`, `StopLeadingEvent`, `NewLeaderEvent` |

If a project enables the newer mechanism, write the observation adapter against that mechanism's exact API. Do not expect an `OnGrantedEvent` listener to automatically receive all new event types merely because both share the leader election feature name. [Cross-reference: Leader election in newer docs](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html).

Kubernetes `Lease` is a separate coordination resource kind. Since this example uses a ConfigMap, do not look for `spec.leaseTransitions` on the ConfigMap and do not apply Lease TTL settings to this example's `update-period`. [Source: Kubernetes — Leases](https://kubernetes.io/docs/concepts/architecture/leases/).

## 2. Define "One Transition" Before Counting

One logical handoff from A to B can produce:

1. A observing loss of the role.
2. B observing acquisition of the role.
3. The lock storing the new leader's identifier.
4. The monitoring system collecting these pieces of evidence at different timestamps.

Two callbacks on A and B are not two independent handoffs. Moreover, if A dies before logging, only B's acquisition event may survive.

| Evidence | What Can Be Concluded | What Cannot Yet Be Concluded |
| --- | --- | --- |
| `OnGrantedEvent` at A | A was notified of leadership grant | That A's task is ready or finished |
| `OnRevokedEvent` at A | A was notified of leadership revocation | That all in-flight work on A has finished stopping |
| Local gauge equals 1 | Listener on that instance holds granted state | That this is an instantaneous, absolute snapshot of the whole cluster |
| Lock currently records B | API returns leader record B | Full history of all prior transitions |
| No revoke log seen | No revoke evidence in the log source being viewed | That A never lost leadership |

In the 3.3 implementation, the controller emits granted/revoked events only when the change concerns the **local candidate**. A follower seeing another leader change from A to B does not receive `OnGrantedEvent`. Therefore, collect from all participating instances. This conclusion comes from the example version's implementation code. [Source: LeadershipController v3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeadershipController.java).

To identify an election scope unambiguously, always evaluate **cluster, namespace, lock name, and role** together. Two independent roles or two locks can each have a leader without being an error.

## 3. Preparing the Application and Observability Configuration

### 3.1. Dependencies

With compatible dependency management already configured in the project, declare:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

Do not pin arbitrary individual library versions. The 3.3.3 leader artifact depends on Fabric8 autoconfiguration and Spring Integration core; Actuator is an optional dependency of that artifact, so the example declares it explicitly to use metrics and management endpoints. [Source: Fabric8 leader POM v3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/pom.xml).

### 3.2. Configuration for the Lab

```yaml
spring:
  application:
    name: orders-worker
  main:
    banner-mode: "off"
  cloud:
    kubernetes:
      client:
        namespace: "${POD_NAMESPACE:leader-lab}"
      leader:
        enabled: true
        namespace: "${POD_NAMESPACE:leader-lab}"
        role: orders-scheduler
        config-map-name: orders-leaders
        create-config-map: false
        update-period: 5s

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  info:
    leader:
      enabled: true
  metrics:
    tags:
      application: "${spring.application.name}"
      cluster: "${CLUSTER_NAME:training}"
      namespace: "${POD_NAMESPACE:leader-lab}"

logging:
  structured:
    format:
      console: logstash
    json:
      add:
        application: "${spring.application.name}"
        cluster: "${CLUSTER_NAME:training}"
        pod_namespace: "${POD_NAMESPACE:leader-lab}"
        pod_name: "${POD_NAME:local}"
        pod_uid: "${POD_UID:local}"
```

In this lesson, the lock ConfigMap is pre-created, so the application does not need to create it. The role is set explicitly so all candidates join the same scope. `update-period: 5s` is a choice for the lab and can increase API call volume; the 3.3 branch default is 60 seconds. It does not guarantee failover completes in exactly 5 seconds. [Source: Spring Cloud Kubernetes 3.3 Properties](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

Spring Boot provides JSON console formatting and static field injection; SLF4J fluent key/value pairs are emitted into structured logs. The field names in this lesson are a custom schema, not all fields generated automatically by the leader library. [Source: Spring Boot 3.5 — Structured logging](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html#features.logging.structured).

The `info`, `metrics`, and `prometheus` endpoints are exposed for controlled practice. Real deployments must apply the system's authentication and network policies. Do not add data-writing endpoints or refresh endpoints solely to monitor leadership.

## 4. Listener Emitting Clear Logs and Metrics

### 4.1. Signals to Emit

The following meters are **custom metrics constructed for this lesson**:

| Micrometer Name | Type | Meaning |
| --- | --- | --- |
| `app.leadership.events` | Counter, tag `event=granted/revoked` | Number of local callbacks processed per type |
| `app.leadership.is.leader` | Gauge 0/1 | Local state recorded by the listener |
| `app.leadership.tenure` | Timer | Duration from grant to revoke fully observed within the same process |

Counters count received events, not unique cluster-wide leader changes. When a JVM restarts, in-memory counters reset; inspect increases or rates over a time window rather than comparing raw absolute totals. [Source: Micrometer — Counters](https://docs.micrometer.io/micrometer/reference/concepts/counters.html).

Gauges show only the value at scrape time. If leadership flips multiple times between two scrapes, the gauge does not preserve intermediate states. The object backing the gauge in this example holds a strong reference via a bean field. [Source: Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

Timers record a duration when `Timer.Sample` is stopped. If a process dies before revocation, that term has no completed sample in the timer; do not assume this metric covers every term. [Source: Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

### 4.2. Listener Code

Place the following class in a component-scanned package of the lab application:

```java
package com.example.orders;

import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.Candidate;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.stereotype.Component;

@Component
public class LeadershipTelemetry {

    private static final Logger log =
            LoggerFactory.getLogger(LeadershipTelemetry.class);

    private final Candidate candidate;
    private final MeterRegistry registry;
    private final String role;
    private final String lockName;
    private final String observerInstance = UUID.randomUUID().toString();
    private final AtomicInteger localLeader = new AtomicInteger(0);
    private final Counter grants;
    private final Counter revokes;
    private final Timer completedTenure;

    private Timer.Sample activeTenure;
    private long sequence;
    private long localTerm;

    public LeadershipTelemetry(
            Candidate candidate,
            MeterRegistry registry,
            @Value("${spring.cloud.kubernetes.leader.role}") String role,
            @Value("${spring.cloud.kubernetes.leader.config-map-name}")
            String lockName) {
        this.candidate = candidate;
        this.registry = registry;
        this.role = role;
        this.lockName = lockName;

        this.grants = Counter.builder("app.leadership.events")
                .tags("role", role, "lock", lockName, "event", "granted")
                .register(registry);
        this.revokes = Counter.builder("app.leadership.events")
                .tags("role", role, "lock", lockName, "event", "revoked")
                .register(registry);
        this.completedTenure = Timer.builder("app.leadership.tenure")
                .tags("role", role, "lock", lockName)
                .register(registry);

        Gauge.builder("app.leadership.is.leader",
                        localLeader, AtomicInteger::get)
                .tags("role", role, "lock", lockName)
                .register(registry);
    }

    @EventListener
    public synchronized void onGranted(OnGrantedEvent event) {
        if (!role.equals(event.getRole())) {
            return;
        }
        grants.increment();
        boolean changed = localLeader.getAndSet(1) == 0;
        if (changed) {
            localTerm++;
            activeTenure = Timer.start(registry);
        }
        writeLog("granted", changed, event.getTimestamp());
    }

    @EventListener
    public synchronized void onRevoked(OnRevokedEvent event) {
        if (!role.equals(event.getRole())) {
            return;
        }
        revokes.increment();
        boolean changed = localLeader.getAndSet(0) == 1;
        if (changed && activeTenure != null) {
            activeTenure.stop(completedTenure);
            activeTenure = null;
        }
        writeLog("revoked", changed, event.getTimestamp());
    }

    private void writeLog(
            String event, boolean changed, long eventTimestamp) {
        log.atInfo()
                .addKeyValue("leadership_event", event)
                .addKeyValue("role", role)
                .addKeyValue("lock_name", lockName)
                .addKeyValue("candidate_id", candidate.getId())
                .addKeyValue("observer_instance", observerInstance)
                .addKeyValue("sequence", ++sequence)
                .addKeyValue("local_term", localTerm)
                .addKeyValue("state_changed", changed)
                .addKeyValue("is_leader", localLeader.get() == 1)
                .addKeyValue("event_timestamp_ms", eventTimestamp)
                .log("leadership-transition");
    }
}
```

Spring Integration allows receiving leadership events with listeners and accessing the role/context. This example only observes events and does not put long-running work inside the callback. Do not add `@Async` to this listener and assume processing order remains unchanged. [Source: Spring Integration 6.5 — Leadership event handling](https://docs.spring.io/spring-integration/reference/6.5/leadership-event-handling.html).

`Candidate` is injected from the election mechanism to log the exact ID used by the deployment. With default Fabric8 3.3.3 autoconfiguration, the ID is derived from hostname and the role comes from configuration. The lab does not customize Pod hostname; in other deployments, never assume candidate ID always equals Pod UID. [Source: Fabric8LeaderAutoConfiguration v3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderAutoConfiguration.java).

### 4.3. Reading Fields and Limitations Accurately

- `observer_instance` changes whenever a new bean/process is created, distinguishing two counter sequences across restarts.
- `sequence` orders callbacks only within this listener.
- `local_term` increments when local state transitions from 0 to 1. It is not a global election term and not a fencing token.
- `state_changed=false` helps recognize repeated callbacks of the same kind that do not change held state; the counter still counts that callback.
- `event_timestamp_ms` is when the event object was created in the application, not a globally verified lock commit timestamp.

The initial gauge value is 0, meaning the listener has not yet recorded an active grant. It does not prove the application has successfully synchronized cluster state. If no events appear, verify whether election actually started, whether the listener was created, and whether the API connection works.

This example serves one candidate, one role, and one leadership coordinator in the application context. If an application has multiple initiators sharing a role, expand identifying keys and filter events by their corresponding source; filtering by role alone is insufficient.

## 5. Preparing RBAC and Pods for the Lab

The manifests below target a dedicated `leader-lab` namespace. Learners apply them using an account authorized to set up the environment. They do not require granting cluster-admin permissions to the application.

### 5.1. Pre-Create the Lock and Grant Namespace Permissions

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: leader-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-leader
  namespace: leader-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-leaders
  namespace: leader-lab
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-leader
  namespace: leader-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["orders-leaders"]
    verbs: ["get", "watch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-leader
  namespace: leader-lab
subjects:
  - kind: ServiceAccount
    name: orders-leader
    namespace: leader-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-leader
```

The Role restricts edits to the named lock ConfigMap and grants no Secret read permissions. Because `create-config-map=false` and the lock already exists, the application does not need `create` permission on ConfigMaps.

When using `resourceNames` for list/watch, the client must send a name filter matching the RBAC rule. If a client version requires another operation, inspect the API request and `403` error before adjusting permissions; never immediately replace it with wildcards or a broad ClusterRole. [Source: Kubernetes — RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

In the Fabric8 3.3.3 implementation, the lock watcher watches the named ConfigMap; the readiness watcher watches Pods. That is why the lab needs the corresponding watch permissions. [Fabric8LeaderRecordWatcher](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderRecordWatcher.java), [Fabric8PodReadinessWatcher](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8PodReadinessWatcher.java).

### 5.2. Running Three Candidates

Package the application with the configuration and listener above, then replace the placeholder image with an image the cluster can pull:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-worker
  namespace: leader-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-worker
  template:
    metadata:
      labels:
        app: orders-worker
    spec:
      serviceAccountName: orders-leader
      terminationGracePeriodSeconds: 30
      containers:
        - name: orders-worker
          image: your-registry.example/orders-worker:leader-observation
          ports:
            - name: http
              containerPort: 8080
          env:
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
            - name: CLUSTER_NAME
              value: training
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
```

This is an observation lab without business tasks causing external side effects. Do not attach a scheduler that transfers money, sends emails, or writes real data just to test leader election.

**Never turn "not being leader" into a readiness failure.** Under this example's mechanism, the controller accepts only ready candidates and monitors the readiness of the current leader. If a Pod becomes ready only after being elected, while it must be ready to be elected, you create a deadlock. Followers can remain ready and serve HTTP; leader-only work must be gated separately. [Source: Fabric8LeadershipController v3.3.3](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.3/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

Do not use the lock ConfigMap as a business configuration source. In other ConfigMap/Secret or Configuration Watcher flows in your system, keep scopes and filters separate from lock resources so elections are not mistaken for configuration changes requiring an application refresh.

## 6. Hands-On: Observing Leader Handoff

### 6.1. Capture Initial Baseline

After applying the lab manifests, run in PowerShell:

```powershell
kubectl -n leader-lab rollout status deployment/orders-worker
kubectl -n leader-lab get pods -l app=orders-worker -o wide
kubectl -n leader-lab get configmap orders-leaders -o yaml

$beforeLog = kubectl -n leader-lab logs -l app=orders-worker -c orders-worker --since=10m --tail=-1
```

Read the leader from the example implementation's lock data:

```powershell
$lockSnapshot = kubectl -n leader-lab get configmap orders-leaders -o json | ConvertFrom-Json
$oldLeader = $lockSnapshot.data.'leader.id.orders-scheduler'

if ([string]::IsNullOrWhiteSpace($oldLeader)) {
    throw 'No leader recorded yet; diagnose before testing handoff.'
}

kubectl -n leader-lab get pod $oldLeader -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,READY:.status.conditions[?(@.type=="Ready")].status'
```

The key `leader.id.orders-scheduler` is built from the `leader.id.` prefix plus role in this mechanism. If using a different lock schema, read according to the actual schema; do not hardcode the example path into every deployment.

In separate terminals, watch the lock and Pods:

```powershell
kubectl -n leader-lab get configmap orders-leaders -w
```

```powershell
kubectl -n leader-lab get pods -l app=orders-worker -w
```

Watch commands are useful for seeing changes from when observation begins, not a substitute for long-term history storage. Press Ctrl+C to stop once you have sufficient evidence.

### 6.2. Check Metrics on the Exact Pod

In another terminal, substitute the Pod name into the command or reassign `$oldLeader`; PowerShell variables are not automatically shared across terminals:

```powershell
kubectl -n leader-lab port-forward pod/$oldLeader 18080:8080
```

Keep port-forward running and query from the remaining terminal:

```powershell
curl.exe -sS http://127.0.0.1:18080/actuator/info
curl.exe -sS http://127.0.0.1:18080/actuator/metrics/app.leadership.is.leader
curl.exe -sS http://127.0.0.1:18080/actuator/prometheus
```

In the example version with the leader `InfoContributor`, `info` provides a snapshot of the leader ID, role, and whether the current instance is the leader. It is supplementary diagnostic data, not a handoff history stream.

On the Pod that received the grant, the sample gauge must equal 1. When checking a follower, open a port-forward directly to that follower on another local port; do not call a load-balanced Service and assume all responses come from the same instance.

Spring Boot auto-configures a registry from the implementation on the classpath; the Prometheus endpoint requires the corresponding registry and must be exposed. Micrometer meter names are converted according to backend conventions. [Source: Spring Boot — Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

### 6.3. Trigger a Controlled Handoff

Perform this only on a Pod belonging to the lab Deployment above, after saving the baseline leader and logs into variables:

```powershell
kubectl -n leader-lab delete pod $oldLeader
kubectl -n leader-lab get pods -l app=orders-worker -w
```

This is a normal Pod deletion request without force delete. The Deployment will maintain the replica count. The next winning candidate can be a surviving follower or a ready replacement Pod; no specific Pod is required to win.

Expected observations:

- The lock updates to another leader once election and readiness converge.
- The new candidate logs `leadership_event=granted`.
- The old candidate may log `revoked` if the process still has time to run the handler and flush logs externally.
- The gauge on the new candidate switches to 1; data from the lost Pod may temporarily remain visible in the scraping system.

Do not treat a missing revoke log on the deleted Pod as proof that the election mechanism failed. Termination has a finite grace period; when a process dies abruptly or fails to flush logs in time, the final callback may no longer be observable. [Source: Kubernetes — Pod termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination).

The port-forward to the old Pod will break. Once a new leader is elected, create a new port-forward to that Pod to verify.

### 6.4. Reading the Collected Callbacks

Stop watches once stable, then collect logs from surviving Pods:

```powershell
$afterLog = kubectl -n leader-lab logs -l app=orders-worker -c orders-worker --since=10m --tail=-1

$events = (@($beforeLog) + @($afterLog)) |
    Where-Object { $_.TrimStart().StartsWith('{') } |
    ForEach-Object { $_ | ConvertFrom-Json } |
    Where-Object { $_.message -eq 'leadership-transition' }

$events |
    Sort-Object observer_instance,sequence -Unique |
    Select-Object '@timestamp',pod_name,pod_uid,candidate_id,leadership_event,role,lock_name,observer_instance,sequence,local_term,state_changed
```

The two log windows may overlap. The pair `observer_instance + sequence` deduplicates records collected twice in the lab, not a general algorithm for ordering arbitrary distributed events.

Do not add `--prefix=true` or timestamp prefixes to commands used for JSON parsing. Non-JSON lines are filtered out in this example for convenience; production pipelines must record parse errors rather than silently dropping logs.

Abbreviated example of a grant log:

```json
{
  "message": "leadership-transition",
  "application": "orders-worker",
  "cluster": "training",
  "pod_namespace": "leader-lab",
  "pod_name": "orders-worker-example-b",
  "pod_uid": "example-pod-uid-b",
  "leadership_event": "granted",
  "role": "orders-scheduler",
  "lock_name": "orders-leaders",
  "candidate_id": "orders-worker-example-b",
  "observer_instance": "example-observer-id",
  "sequence": 1,
  "local_term": 1,
  "state_changed": true,
  "is_leader": true
}
```

To see a revoke during Pod deletion, stream logs prior to deletion or use a centralized log collector. The `beforeLog` snapshot does not hold the future, and `afterLog` cannot retrieve logs of a deleted Pod via label selector alone.

When stitching a timeline across multiple Pods, timestamps can skew due to clocks and collection latency. Preserve event source, local sequence, and lock observation time; do not force clocks into an absolute causal ordering.

## 7. Dashboards and Alerts from Multiple Sources

### 7.1. Scrape Metrics from Every Candidate

Assume the platform already has Prometheus or an equivalent system. Configure discovery/scraping so that **each Pod is an individual target** with distinguishable instance/Pod labels. Pod annotations alone do not guarantee Prometheus will scrape them if the discovery config does not use them.

Never scrape only a load-balanced Service URL. If successive scrapes hit different Pods under one target, you mix counters, miss followers, and misread gauges. Prometheus supports Kubernetes service discovery, though target filtering and relabeling must be configured appropriately for your system. [Source: Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

Dashboards should place side by side:

| Panel | Contents |
| --- | --- |
| Leadership | Per-Pod gauge, sum of gauges per election scope |
| Transitions | Grants/revokes over time window, log timeline |
| Infrastructure | Pod restarts, Ready state, rollouts, CPU, and GC pauses |
| API | RBAC errors, timeouts, watch reconnects if instrumented |
| Task | Progress heartbeat, age of last success, errors, and queue depth |

### 7.2. Reference Queries

Assume Prometheus export names have been verified from the endpoint and tags `cluster`, `namespace`, `application`, `role`, and `lock` exist per the lesson's config/meters.

Number of instances currently reporting leader state:

```promql
sum by (cluster, namespace, application, role, lock) (
  app_leadership_is_leader{
    application="orders-worker",
    role="orders-scheduler",
    lock="orders-leaders"
  }
)
```

During steady state with complete data, the expected sum is 1. However:

- A sum of 0 requires checking scrape coverage and startup state.
- A sum greater than 1 warrants investigation, without itself proving two processes executed work at the exact same instant.
- Missing series differs from an existing series with value 0.
- During handoffs, samples from the old and new leaders may originate from different scrape timestamps.

Estimated grant callbacks in 15 minutes:

```promql
sum by (cluster, namespace, application, role, lock) (
  increase(app_leadership_events_total{
    application="orders-worker",
    event="granted"
  }[15m])
)
```

`increase` handles counter resets and extrapolates over the sampling window; results may be non-integers. It cannot recover events occurring completely outside sampled intervals, such as a process starting, receiving a grant, and crashing before its first scrape. [Source: Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/).

Do not add granted and revoked together and call the total "number of leader changes." A normal handoff can emit both; an abrupt crash can lack a revoke.

Detecting total loss of signal for a known scope:

```promql
absent_over_time(
  app_leadership_is_leader{
    cluster="training",
    namespace="leader-lab",
    application="orders-worker",
    role="orders-scheduler",
    lock="orders-leaders"
  }[5m]
)
```

Five minutes is an illustrative window. Combine `up`, expected target count, and workload inventory to detect missing subsets of candidates, because one remaining series does not mean all three Pods are being scraped.

### 7.3. Choosing Alerts by Impact

| Scenario | Investigation Condition | Additional Evidence |
| --- | --- | --- |
| Prolonged absence of leader | Sum of gauges is 0 across multiple scrapes with adequate coverage | Lock, RBAC, Ready state, and whether leader election is enabled |
| Multiple instances claiming leader | Sum of gauges stays above 1 | Candidate IDs, actual lock/role, sample freshness, task logs |
| Frequent leader churn | Grants rise faster than normal for workload | Rollouts, readiness flapping, restarts, API errors |
| Leader exists without progress | Stable gauge yet heartbeat/success age degrades | Deadlocks, downstream errors, backlog, and task outcomes |
| Signal loss | Target or metric missing | Discovery/scrape, network connectivity, and replaced Pods |

Do not pick the same "too many transitions" threshold for every service. A planned rollout and a payment job with strict continuity requirements need different sensitivity.

## 8. Investigating Causes of Leader Changes

Start from the same cluster/namespace/lock/role, then cross-check milestones around the handoff:

1. Role grant/revocation events in the application.
2. Lock changes and Pod Ready status.
3. Rollouts, evictions, restarts, or Pod replacements.
4. API, RBAC, or watch connection errors.
5. Whether the leader task stopped/started and made progress.

Example permission checks using a learner account authorized to impersonate:

```powershell
kubectl auth can-i get configmap/orders-leaders -n leader-lab --as=system:serviceaccount:leader-lab:orders-leader
kubectl auth can-i update configmap/orders-leaders -n leader-lab --as=system:serviceaccount:leader-lab:orders-leader
kubectl auth can-i watch pods -n leader-lab --as=system:serviceaccount:leader-lab:orders-leader

kubectl -n leader-lab describe deployment orders-worker
kubectl -n leader-lab get events --sort-by=.metadata.creationTimestamp
```

If the learner account lacks impersonation rights, check commands may be denied even when the application's service account has proper permissions. In that case inspect actual request errors or ask the namespace administrator to verify.

`OnFailedToAcquireMutexEvent` can be useful when error event publishing is enabled for the corresponding mechanism, yet "losing contention" does not mean "the leader changed." Keep lock acquisition failure metrics separate from granted/revoked counts to avoid miscounting. Spring Integration documents this event family alongside the leadership API. [Source: AbstractLeaderEvent](https://docs.spring.io/spring-integration/api/org/springframework/integration/leader/event/AbstractLeaderEvent.html).

If a follower is not elected, never artificially drop readiness or trigger restarts to "force" it to win. First verify whether role/lock match, whether the current leader is still ready, whether callbacks are blocked, and whether the client targets the right namespace.

## 9. Observing Leadership Does Not Replace Task Safety

A grant log only shows the listener received the signal. Also distinguish business milestones:

- `leader-work-starting`: beginning work preparation.
- `leader-work-ready`: work prerequisites satisfied.
- `leader-work-stop-requested`: stop requested after revocation.
- `leader-work-stopped`: stop confirmed or residual in-flight work recorded.
- Progress heartbeats and final success outcomes.

Upon revocation, an outbound request to an external system may still be in flight. Checking an `isLeader` flag prior to calling does not eliminate the check-then-act race window. If the task must never run twice concurrently, design idempotency, data constraints, or fencing verified by the destination write system.

`local_term`, the ConfigMap's `resourceVersion`, and log sequence numbers in this lesson do not automatically serve as valid fencing tokens. Do not feed them into external write allow/deny decisions without a proper fencing protocol.

Similarly, `DiscoveryClient`, Spring Cloud LoadBalancer, and Configuration Watcher solve different problems. Do not add leader election just because an application uses those features; use it only when work genuinely requires a single coordinated role and you have defined how to stop, recover, and observe the task.

## 10. Completion Criteria

You have completed the lab when you can point to:

1. The leader election version/mechanism, lock kind, role, and event API in use.
2. An initial grant matching candidate ID and Pod identity.
3. A handoff backed by evidence from the lock, application logs, and Pod status.
4. Why a revoke log may be missing when a Pod is terminated.
5. The exact meaning of the callback counter, local gauge, and completed-tenure timer.
6. How to distinguish having no leader from failing to collect metrics.
7. Why readiness remains independent of follower/leader role in the lab.
8. The limits of local log ordering and why observing leadership does not guarantee single execution of work.

A useful tracking system does more than announce "leader changed." It identifies election scope, involved instances, evidence reliability, and the actual impact on work.
