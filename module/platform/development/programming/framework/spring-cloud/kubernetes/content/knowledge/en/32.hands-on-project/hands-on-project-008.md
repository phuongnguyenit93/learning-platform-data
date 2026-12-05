# Running a Coordinator Task with Leader Election and Simulating Failover

In the **Comprehensive Hands-On Project** chapter of the Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`) module, you will deploy three replicas of a coordinator application. The replicas compete for leadership, and only the replica holding leadership starts a simulated work batch. You will then make the leader lose readiness, delete the leader Pod, and observe the handover process.

This exercise connects four parts: a shared Kubernetes lock, RBAC, Pod health status, and task lifecycle in Spring. The demo task only logs step by step, allowing you to observe failover without generating external business transactions.

After this lesson, you should be able to:

- Identify the exact implementation, lock resource, and contention scope.
- Use grant/revoke events to control task execution.
- Keep followers ready to contend without creating a readiness dependency cycle.
- Cross-check lock records, individual Pod status, and work logs during failover.
- Explain why leader election alone does not provide exactly-once semantics or fencing for a business system.

## 1. Choosing a Clear Implementation for the Experiment

This lesson pins Spring Boot 4.0.0, Spring Cloud BOM 2025.1.0, and the `spring-cloud-kubernetes-fabric8-leader` 5.0.0 module managed by the BOM. This is a GA milestone used to reproduce the example; when deploying to a real system, check current patches and support windows. [Spring Cloud BOM 2025.1.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-release/v2025.1.0/spring-cloud-dependencies/pom.xml)

The implementation used is **Fabric8 ConfigMap-based leader election**, with Spring Integration events:

| Component | Lab Value |
| --- | --- |
| Namespace | `sck-leader-lab` |
| Deployment | `coordinator`, three replicas |
| Lock ConfigMap | `coordinator-lock`, pre-created |
| Business role | `coordinator` |
| Leader entry key | `leader.id.coordinator` |
| Leadership granted | `OnGrantedEvent` |
| Leadership revoked | `OnRevokedEvent` |

The business role is the contention group name, distinct from a Kubernetes RBAC Role. Replicas must agree on the namespace, ConfigMap name, and business role to participate in the same election.

Recent documentation also describes a native mechanism using `spring.cloud.kubernetes.leader.election.*` properties, which can use Leases and emit different events. Do not mix timeout settings or listeners from that mechanism into this ConfigMap example. [Leader Election — Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/leader-election.html)

In the Fabric8 implementation at tag 5.0.0, the controller checks whether the current leader Pod is Ready; when contending, a candidate must also be Ready. ConfigMap updates use `resourceVersion` for optimistic concurrency control. [Fabric8LeadershipController 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java)

`update-period` in this mechanism is the status check interval, not a Lease TTL. Do not use a lease-duration formula to guarantee failover times for this lab.

## 2. Architecture and Completion Criteria

```mermaid
flowchart TD
    A["coordinator Pod A"] --> K["ConfigMap coordinator-lock"]
    B["coordinator Pod B"] --> K
    C["coordinator Pod C"] --> K
    K --> E["Leadership events in each application"]
    E --> G["Leadership gate inside task"]
    G --> W["WORK_START → STEP → DONE or CANCEL"]
    R["Pod readiness"] --> K
```

In steady state, observe:

- All three Pods are Ready, including followers.
- The lock record designates one leader for the `coordinator` role.
- The leader Pod logs work execution; followers do not start work merely because the scheduler fires.
- During handover, the new replica starts work and the old replica stops starting new batches once it detects leadership loss.

The experiment tests behavior in a lab environment and constructed scenarios. It does not prove two processes can never perform a concurrent side effect under arbitrary network partitions or JVM pauses.

Prepare JDK 17 matching the version matrix, Maven, Docker, `kubectl`, kind, and enough resources to run three JVMs. The commands below use PowerShell and a dedicated kind cluster named `sck-leader`.

Create the learning project:

```text
sck-leader-lab/
  pom.xml
  Dockerfile
  src/main/java/vn/example/leaderlab/LeaderLabApplication.java
  src/main/resources/application.yml
  k8s/lab.yml
```

## 3. Declaring Minimal Dependencies

Contents of `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.0.0</version>
        <relativePath/>
    </parent>

    <groupId>vn.example</groupId>
    <artifactId>sck-leader-lab</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>2025.1.0</spring-cloud.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.springframework.cloud</groupId>
                <artifactId>spring-cloud-dependencies</artifactId>
                <version>${spring-cloud.version}</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-webmvc</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-kubernetes-fabric8-leader</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

The leader module brings in Fabric8 auto-configuration and Spring Integration Core. The lab does not need a discovery starter or `-all` starter. [Fabric8 leader module POM 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-fabric8-leader/pom.xml)

Leader election serves coordination needs. DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher serve different purposes; using those features does not restrict a `@Scheduled` task to a single replica.

## 4. Writing a Task That Handles Leadership Grant and Revocation

Contents of `LeaderLabApplication.java`:

```java
package vn.example.leaderlab;

import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.context.event.ContextClosedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.integration.leader.Context;
import org.springframework.integration.leader.event.OnGrantedEvent;
import org.springframework.integration.leader.event.OnRevokedEvent;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
@EnableScheduling
public class LeaderLabApplication {
    public static void main(String[] args) {
        SpringApplication.run(LeaderLabApplication.class, args);
    }

    public record State(
            String pod, String uid, String role,
            boolean localLeader, String readiness,
            long localGeneration, long started,
            long completed, boolean closing) {
    }

    @Component
    public static class CoordinatorTask {
        private static final Logger LOG =
                LoggerFactory.getLogger(CoordinatorTask.class);

        private record Session(Context context, long generation) {
        }

        private final AtomicReference<Session> active =
                new AtomicReference<>();
        private final AtomicLong generation = new AtomicLong();
        private final AtomicLong started = new AtomicLong();
        private final AtomicLong completed = new AtomicLong();
        private final AtomicBoolean closing = new AtomicBoolean();

        private final String pod;
        private final String uid;
        private final String role;
        private final ApplicationAvailability availability;

        public CoordinatorTask(
                @Value("${POD_NAME:local}") String pod,
                @Value("${POD_UID:local}") String uid,
                @Value("${spring.cloud.kubernetes.leader.role}") String role,
                ApplicationAvailability availability) {
            this.pod = pod;
            this.uid = uid;
            this.role = role;
            this.availability = availability;
        }

        @EventListener
        public void granted(OnGrantedEvent event) {
            if (!role.equals(event.getRole()) || closing.get()) {
                return;
            }
            Session session = new Session(
                    event.getContext(), generation.incrementAndGet());
            active.set(session);
            LOG.info("LEADER_GRANTED pod={} uid={} role={} generation={}",
                    pod, uid, role, session.generation());
        }

        @EventListener
        public void revoked(OnRevokedEvent event) {
            if (!role.equals(event.getRole())) {
                return;
            }
            active.set(null);
            LOG.info("LEADER_REVOKED pod={} uid={} role={}",
                    pod, uid, role);
        }

        @EventListener
        public void closing(ContextClosedEvent event) {
            closing.set(true);
            active.set(null);
            LOG.info("APP_CLOSING pod={} uid={}", pod, uid);
        }

        private boolean mayContinue(Session session) {
            return session != null
                    && !closing.get()
                    && active.get() == session
                    && session.context().isLeader();
        }

        @Scheduled(fixedDelayString = "${demo.task.delay-ms:2000}")
        public void coordinate() {
            Session session = active.get();
            if (!mayContinue(session)) {
                return;
            }

            String runId = UUID.randomUUID().toString();
            started.incrementAndGet();
            LOG.info("WORK_START pod={} uid={} role={} runId={} generation={}",
                    pod, uid, role, runId, session.generation());

            for (int step = 1; step <= 6; step++) {
                try {
                    Thread.sleep(1000);
                }
                catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    LOG.info("WORK_INTERRUPTED pod={} runId={}", pod, runId);
                    return;
                }

                if (!mayContinue(session)) {
                    LOG.info("WORK_CANCEL pod={} uid={} runId={} step={}",
                            pod, uid, runId, step);
                    return;
                }

                LOG.info("WORK_STEP pod={} runId={} step={}",
                        pod, runId, step);
            }

            if (!mayContinue(session)) {
                LOG.info("WORK_CANCEL pod={} uid={} runId={} beforeDone=true",
                        pod, uid, runId);
                return;
            }
            completed.incrementAndGet();
            LOG.info("WORK_DONE pod={} uid={} runId={}", pod, uid, runId);
        }

        public State state() {
            Session session = active.get();
            return new State(
                    pod, uid, role, mayContinue(session),
                    availability.getReadinessState().name(),
                    generation.get(), started.get(), completed.get(),
                    closing.get());
        }
    }

    @RestController
    public static class LabController {
        private final CoordinatorTask task;
        private final ApplicationContext applicationContext;

        public LabController(
                CoordinatorTask task,
                ApplicationContext applicationContext) {
            this.task = task;
            this.applicationContext = applicationContext;
        }

        @GetMapping("/lab/state")
        public State state() {
            return task.state();
        }

        @PostMapping("/lab/ready")
        public State ready(@RequestParam("ready") boolean ready) {
            AvailabilityChangeEvent.publish(
                    applicationContext,
                    ready ? ReadinessState.ACCEPTING_TRAFFIC
                            : ReadinessState.REFUSING_TRAFFIC);
            return task.state();
        }
    }
}
```

The listeners only update the gate and log; they do not run the long task inline inside the listener. The scheduler executes work on its own thread. Spring Integration provides events along with `Context` so the application reacts when leadership changes. [Leadership Event Handling — Spring Integration](https://docs.spring.io/spring-integration/reference/7.0/leadership-event-handling.html)

Each leadership grant creates a new `Session`. An older batch holding an old session stops once it sees the session is no longer active, even if the Pod lost and later regained leadership. `localGeneration` only counts grants within that JVM, not a cluster-wide fencing token.

The gate is checked before starting and between steps. This supports cooperative cancellation; it cannot recall an HTTP request or transaction already sent externally. A real task should break work into small units and check leadership at appropriate boundaries.

`/lab/ready` publishes readiness state changes to induce controlled failures. [AvailabilityChangeEvent API — Spring Boot](https://docs.spring.io/spring-boot/4.0/api/java/org/springframework/boot/availability/AvailabilityChangeEvent.html)

Do not expose an endpoint that mutates readiness to the Internet. The lab accesses individual Pods directly via port-forward.

## 5. Configuring Leader Election and Probes

Contents of `application.yml`:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  application:
    name: coordinator
  lifecycle:
    timeout-per-shutdown-phase: 15s
  task:
    scheduling:
      pool:
        size: 1
  cloud:
    kubernetes:
      client:
        namespace: ${POD_NAMESPACE:sck-leader-lab}
      leader:
        enabled: true
        auto-startup: true
        namespace: ${POD_NAMESPACE:sck-leader-lab}
        role: coordinator
        config-map-name: coordinator-lock
        create-config-map: false
        update-period: 2s
        publish-failed-events: true

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
  info:
    leader:
      enabled: true

demo:
  task:
    delay-ms: 2000
```

The ConfigMap, role, and `update-period` properties belong to the chosen Fabric8 mechanism. The default period in source is 60 seconds; the lab sets 2 seconds for easier observation. This is not a recommendation to reduce the period for every system. [LeaderProperties at tag 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderProperties.java)

**Followers must be able to become Ready.** If readiness only returns success when `localLeader=true`, candidates may be ineligible to contend, creating a circular dependency: must be leader to be Ready, yet must be Ready to be elected.

Liveness should also not depend on holding leadership. A healthy follower is still a valid process and should not be restarted by kubelet merely because it has not been elected. [Kubernetes Probes — Spring Boot 4.0](https://docs.spring.io/spring-boot/4.0/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes)

The lock ConfigMap is not a business configuration ConfigMap. Do not import it as a PropertySource or use lock mutations to refresh the entire application.

## 6. Pre-Creating the Lock and Granting RBAC

Contents of `k8s/lab.yml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-leader-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: coordinator
  namespace: sck-leader-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: coordinator-lock
  namespace: sck-leader-lab
  labels:
    lab: leader-election
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: coordinator-election
  namespace: sck-leader-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["coordinator-lock"]
    verbs: ["get", "list", "watch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: coordinator-election
  namespace: sck-leader-lab
subjects:
  - kind: ServiceAccount
    name: coordinator
    namespace: sck-leader-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: coordinator-election
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: coordinator
  namespace: sck-leader-lab
spec:
  replicas: 3
  selector:
    matchLabels:
      app: coordinator
  template:
    metadata:
      labels:
        app: coordinator
    spec:
      serviceAccountName: coordinator
      terminationGracePeriodSeconds: 25
      containers:
        - name: app
          image: sck-leader-lab:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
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
          resources:
            requests:
              cpu: 100m
              memory: 192Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 1
```

The application is permitted to read/update only the lock ConfigMap and watch Pods to check readiness. There is no need to grant Secret read, Pod deletion, or Deployment modification permissions to the application's ServiceAccount.

Because the ConfigMap is pre-created, `create-config-map=false` and the application has no `create` verb. Do not add `create` assuming `resourceNames` can restrict object names during creation the same way it does for `get/update`. For name-restricted list/watch, requests must include a matching field selector; the chosen implementation's watcher watches the ConfigMap by name. [RBAC Authorization — Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/rbac/), [Fabric8LeaderRecordWatcher 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderRecordWatcher.java)

The Downward API supplies Pod name, UID, and namespace. The lab does not override the Pod's hostname; Fabric8's default candidate uses the hostname as its ID. [Fabric8LeaderAutoConfiguration 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeaderAutoConfiguration.java)

## 7. Building and Deploying

`Dockerfile`:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /app
COPY target/sck-leader-lab-1.0.0.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

At the project root:

```powershell
java -version
mvn -version
mvn clean package
docker build -t sck-leader-lab:1.0.0 .

kind get clusters
```

If no lab cluster exists yet:

```powershell
kind create cluster --name sck-leader
```

If the cluster already exists and is the lab environment you want to use, skip creation. Load the image and deploy:

```powershell
kind load docker-image sck-leader-lab:1.0.0 --name sck-leader

$labContext = 'kind-sck-leader'
$labNamespace = 'sck-leader-lab'

kubectl --context $labContext cluster-info
kubectl --context $labContext apply -f k8s/lab.yml
kubectl --context $labContext -n $labNamespace rollout status deployment/coordinator --timeout=360s
kubectl --context $labContext -n $labNamespace get pods -l app=coordinator -o wide
```

Loading the image is a separate step because local Docker images are not automatically present in kind nodes. [kind Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/#loading-an-image-into-your-cluster)

The manifest includes the initial lock ConfigMap. Do not re-apply `data: {}` as a way to reset an election while the application is running. Manually editing or deleting the lock record can cause different processes to update their leadership views at different times.

Check permissions if logs report 403:

```powershell
$candidateIdentity = 'system:serviceaccount:sck-leader-lab:coordinator'
kubectl --context $labContext auth can-i get configmaps/coordinator-lock -n $labNamespace --as=$candidateIdentity
kubectl --context $labContext auth can-i update configmaps/coordinator-lock -n $labNamespace --as=$candidateIdentity
kubectl --context $labContext auth can-i watch pods -n $labNamespace --as=$candidateIdentity
kubectl --context $labContext -n $labNamespace logs -l app=coordinator --prefix --tail=100
```

`--as` requires operator impersonation permissions. An impersonation error does not answer what permissions the ServiceAccount holds. If the error is on watch, verify the exact verb, resource, field selector, and name requested by the client.

## 8. Identifying the Leader and Observing Steady State

Define two helper functions in your cluster operations terminal:

```powershell
function Get-LabLeader {
    $lockJson = kubectl --context $labContext -n $labNamespace get configmap coordinator-lock -o json
    if ($LASTEXITCODE -ne 0) {
        throw 'Unable to read lock ConfigMap.'
    }
    $lockObject = $lockJson | ConvertFrom-Json
    $lockObject.data.'leader.id.coordinator'
}

function Wait-LabLeaderChange {
    param(
        [string] $Previous,
        [int] $TimeoutSeconds = 60
    )
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        $candidateName = Get-LabLeader
        if ($candidateName -and $candidateName -ne $Previous) {
            return $candidateName
        }
        Start-Sleep -Seconds 1
    } while ([DateTime]::UtcNow -lt $deadline)
    throw 'No different leader observed within the check window.'
}

$leaderPod = Wait-LabLeaderChange -Previous ''
$leaderPod
kubectl --context $labContext -n $labNamespace get configmap coordinator-lock -o yaml
```

The `leader.id.coordinator` key contains dots, so access it as a quoted property name in PowerShell. In the lab, the key's value should match one candidate Pod name.

In a log observation terminal:

```powershell
kubectl --context $labContext -n $labNamespace logs -l app=coordinator --prefix --timestamps --tail=200 -f --max-log-requests=10
```

PowerShell variables do not carry over across terminals; re-declare `$labContext` and `$labNamespace` as needed. For selector-based log streaming, do not assume an open stream automatically follows newly created Pods; reopen or query new Pods individually after a rollout.

Steady-state expectations:

```text
Pod A: LEADER_GRANTED ... role=coordinator generation=1
Pod A: WORK_START ... runId=...
Pod A: WORK_STEP ... step=1
Pod A: ...
Pod A: WORK_DONE ...
Pod B, Pod C: no WORK_START for this role
```

This is a format illustration, not pre-captured output. Do not require Pod A to always win or expect a fixed election order.

Open port-forward directly to the leader Pod in another terminal using the name just retrieved:

```powershell
kubectl --context $labContext -n $labNamespace port-forward pod/$leaderPod 18080:8080
```

In the HTTP client terminal:

```powershell
$labUrl = 'http://127.0.0.1:18080'
Invoke-RestMethod "$labUrl/lab/state" | ConvertTo-Json
Invoke-RestMethod "$labUrl/actuator/info" | ConvertTo-Json -Depth 5
```

Cross-check the application's `localLeader`, the ConfigMap record, and logs. `localLeader` is the in-process view; it does not perform a synchronous API server read on every request. The `started/completed` counters also belong only to the queried JVM.

## 9. Controlled Failover: Leader Loses Readiness

Wait for the leader to log `WORK_START` before running the test so you have a chance to observe mid-batch cancellation. Keep port-forward pointing at the **old leader**, without switching to a random Pod.

In the cluster operations terminal, save the initial leader name:

```powershell
$oldLeaderPod = Get-LabLeader
$oldLeaderPod
```

In the HTTP terminal:

```powershell
Invoke-RestMethod -Method Post "$labUrl/lab/ready?ready=false"
curl.exe -i --max-time 5 "$labUrl/readyz"
curl.exe -i --max-time 5 "$labUrl/livez"
```

After the change, readiness fails while liveness still succeeds. The Pod does not need to restart simply because readiness turned false.

In the cluster terminal:

```powershell
kubectl --context $labContext -n $labNamespace wait --for=condition=Ready=false pod/$oldLeaderPod --timeout=60s
$newLeaderPod = Wait-LabLeaderChange -Previous $oldLeaderPod
$newLeaderPod
kubectl --context $labContext -n $labNamespace get pods -l app=coordinator
kubectl --context $labContext -n $labNamespace logs pod/$oldLeaderPod --timestamps --tail=100
kubectl --context $labContext -n $labNamespace logs pod/$newLeaderPod --timestamps --tail=100
```

Look for this sequence of evidence:

1. The old leader remains the same Pod, transitioning to not Ready.
2. The lock record changes to another candidate.
3. The old leader logs `LEADER_REVOKED`; an in-progress batch may log `WORK_CANCEL` if it has not finished.
4. The new leader logs `LEADER_GRANTED` and begins its own batch.
5. Once the old leader recognizes revocation, it does not start new batches under the old session.

The HTTP status change, kubelet Pod status update, watcher observation, and task leadership check occur at different moments. Do not claim leadership transferred at the exact instant the POST returned.

Direct port-forward to a Pod can remain open even when the Pod is not Ready. Therefore, you can still inspect the old leader's state:

```powershell
Invoke-RestMethod "$labUrl/lab/state" | ConvertTo-Json
```

Restore readiness on the old Pod through the active port-forward:

```powershell
Invoke-RestMethod -Method Post "$labUrl/lab/ready?ready=true"
```

Then wait for the Pod to become Ready again. It may remain a follower; there is no requirement for it to reclaim leadership:

```powershell
kubectl --context $labContext -n $labNamespace wait --for=condition=Ready pod/$oldLeaderPod --timeout=60s
```

## 10. Failover When Deleting the Leader Pod

Re-read the current leader, since the holder may have changed after the previous test:

```powershell
$deletedLeaderPod = Get-LabLeader
if (-not $deletedLeaderPod) {
    throw 'No leader available to simulate Pod loss.'
}

kubectl --context $labContext -n $labNamespace get pod $deletedLeaderPod -o wide
kubectl --context $labContext -n $labNamespace logs pod/$deletedLeaderPod --timestamps --tail=50

$handoverTimer = [System.Diagnostics.Stopwatch]::StartNew()
kubectl --context $labContext -n $labNamespace delete pod $deletedLeaderPod --wait=false
$replacementLeaderPod = Wait-LabLeaderChange -Previous $deletedLeaderPod
$handoverTimer.Stop()

[pscustomobject]@{
    PreviousLeader = $deletedLeaderPod
    ObservedLeader = $replacementLeaderPod
    LockChangeSeconds = $handoverTimer.Elapsed.TotalSeconds
}
```

A standard Pod deletion grants a graceful termination period; it is not equivalent to sudden power loss or SIGKILLing the JVM. Kubernetes and the Deployment also spin up a replacement Pod to maintain the replica count. [Pod Lifecycle — Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)

The lab's implementation attempts to revoke leadership when the leader initiator is stopped gracefully. [LeaderInitiator at tag 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderInitiator.java)

Verify after handover:

```powershell
kubectl --context $labContext -n $labNamespace rollout status deployment/coordinator --timeout=360s
kubectl --context $labContext -n $labNamespace get pods -l app=coordinator -o wide
kubectl --context $labContext -n $labNamespace get configmap coordinator-lock -o yaml
kubectl --context $labContext -n $labNamespace logs pod/$replacementLeaderPod --timestamps --tail=100
```

`LockChangeSeconds` measures how long until the lock record change is observed, not full task recovery time. Also record the timestamp of the new leader's first `WORK_START` and first `WORK_DONE` after the incident.

The simulated task has no shared checkpoint. The new leader starts a fresh batch; it does not resume the exact unfinished step of the lost leader.

### Extension: Abrupt JVM Termination

Within the same lab namespace, you can test killing JVM PID 1 inside the built image:

```powershell
$crashedLeaderPod = Get-LabLeader
if (-not $crashedLeaderPod) {
    throw 'No leader available to test JVM crash.'
}
kubectl --context $labContext -n $labNamespace exec $crashedLeaderPod -- sh -c 'kill -9 1'
```

The command may exit with an error code because the container terminates. Observe `restartCount`, `--previous` logs, and the lock record:

```powershell
kubectl --context $labContext -n $labNamespace get pod $crashedLeaderPod
kubectl --context $labContext -n $labNamespace logs $crashedLeaderPod --previous --timestamps --tail=100
kubectl --context $labContext -n $labNamespace get configmap coordinator-lock -o yaml
```

Do not expect a SIGKILLed JVM to emit `OnRevokedEvent` or shutdown logs. The container can restart inside the same Pod with the same candidate ID; that Pod might even reclaim leadership. Therefore, the final holder keeping the same name does not prove there was no disruption.

## 11. Recording Results and Classifying Errors

For each trial, record:

| Data | Purpose |
| --- | --- |
| Pod names and UIDs before/after | Distinguish container restarts from Pod replacement |
| Role, namespace, lock name | Confirm exact contention scope |
| Fault injection timestamp | Start timestamp for observations |
| Lock leader change timestamp | Measure handover at the lock layer |
| Grant/revoke events | Verify application reaction |
| `WORK_START/CANCEL/DONE` with runId | Track per-run lifecycle |
| Readiness, restartCount, and API errors | Distinguish health issues from coordination errors |

Observe over a window spanning multiple runs rather than taking a single snapshot showing one leader.

| Symptom | Investigation Direction |
| --- | --- |
| All three Pods Ready yet no leader | Missing ConfigMap, wrong role/key, RBAC, or leader module not enabled |
| All three Pods not Ready and none elected | Does readiness depend on leadership? |
| Leader recorded in lock yet no `WORK_START` | Listener, role filter, scheduler, and session in the JVM |
| Follower still runs work | Which execution path bypasses the leadership gate? |
| 403 when updating lock | `update` verb, exact ConfigMap name, and RoleBinding |
| Lock lists one Pod yet logs come from two Pods | Check timestamps, role, runId, notification delay, and unfinished work |
| Restart occurred yet holder name unchanged | Likely the same Pod/candidate restarted |
| Slow failover | Pod readiness, watch, update period, API latency, or lack of eligible candidates |
| Multiple leaders across different groups | Check differing namespaces, ConfigMaps, or roles before concluding split-brain |

If the API server becomes unreachable, do not assume the lab's gate closes immediately. This implementation's `Context.isLeader()` reads the controller's local perception rather than performing an API server round-trip on every work step. This highlights why disconnect scenarios and stale local state must be evaluated separately. [LeaderContext 5.0.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/leader/LeaderContext.java)

## 12. Limitations to Address Before Running Real Workloads

### Leader Election Does Not Automatically Provide Exactly-Once

Suppose the leader sent a request to generate a report or process a payment, then crashed before recording completion. The new leader cannot infer from the lock record whether that side effect occurred.

A production business design additionally requires:

- Stable work identifiers, such as task type plus processing period.
- Durable work records and completion states.
- Atomically enforced idempotency or unique constraints.
- Rules for picking up unfinished work and checkpoints.
- Consistent handling between database transactions and external system side effects.

`runId` in this lab identifies an attempt for reading logs. Generating a fresh UUID per run does not replace a business idempotency key.

### Distinguish a Local Gate from Fencing

A process may pause, retain a stale leader view, and resume after another process acquired leadership. Checking a local variable before a side effect still leaves a race window between the check and when the target resource receives the request.

Fencing requires the target resource to validate the authority of the current ownership term, such as a monotonically increasing token checked atomically on write. Token issuance and acceptance rules must be explicitly designed; never treat `localGeneration`, Pod UID, or `resourceVersion` strings as an assumed global sequence number.

### Do Not Block Listeners with Long-Running Work

Listeners must return quickly so leadership changes propagate promptly. Long-running jobs need timeouts, cooperative cancellation points, and clear commit boundaries. Revoking leadership does not roll back an already-committed transaction.

### Do Not Substitute with Replicas or Load Balancing

A single-replica Deployment does not eliminate all overlap windows during rollouts or crashes. An HTTP Service or LoadBalancer also does not stop schedulers from running in every replica. Add leader election only when coordination is needed and business safeguards are clearly defined.

In deployments with Configuration Watcher, whether that controller needs leader election is a separate decision based on HA capabilities of the version used. Electing a leader for the lab application does not turn another watcher into a single-active-replica controller.

## 13. Completion Criteria and Lab Cleanup

The lesson is complete when you can explain:

- Which configuration and lock cause all three replicas to contend for one role.
- Why followers stay Ready yet do not execute the task.
- How listeners and sessions stop an old batch from continuing once revocation is detected.
- Evidence of handover both when the leader loses readiness and when its Pod is deleted.
- The difference between holder switch, starting new work, and business recovery.
- What this lab did not prove regarding network partitions, exactly-once execution, and fencing.

Stop log streams and port-forwards with Ctrl+C. If the namespace holds only this lesson's resources:

```powershell
kubectl --context $labContext get namespace sck-leader-lab
kubectl --context $labContext delete namespace sck-leader-lab
```

If the cluster was created solely for this lesson and is no longer needed:

```powershell
kind delete cluster --name sck-leader
```

Clean up only the namespace or lab cluster belonging to this experiment; never run these deletion commands on shared environments.
