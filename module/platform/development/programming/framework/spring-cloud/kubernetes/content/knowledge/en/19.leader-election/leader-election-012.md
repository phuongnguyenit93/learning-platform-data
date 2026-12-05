# Testing role handover across multiple Pods

## 1. What must be proven when the leader changes?

In the **SPRING_CLOUD_KUBERNETES** module, leader election typically picks one Spring replica to run a scheduler, scan jobs, or dispatch sync commands. Handover testing must prove that work continues properly when the coordinating Pod stops working.

A single "leadership granted" log line is not enough. The new leader may not have started its scheduler yet, may fail to reach the database, or may be waiting on an old transaction. The old leader may also keep sending requests even though the election record changed.

Three groups of properties must be verified:

| Property | Question |
| --- | --- |
| Safety | Are duplicate side effects produced or stale commands accepted against the rules? |
| Liveness (continuation capability) | While eligible candidates remain, does work resume within an acceptable deadline? |
| Stability | After converging, do leadership and the scheduler stay steady instead of flapping back and forth? |

"At most one leader" and "always one leader" are two different requirements. A leaderless gap can occur during handover. Set explicit recovery bounds instead of demanding zero interruption under all circumstances.

This lab uses three Pods, injects controlled faults, and cross-checks evidence across Kubernetes, the application, and the side-effect receiver. Results can be **PASS**, **FAIL**, or **INCONCLUSIVE** when evidence is missing.

## 2. Pin the implementation and effective configuration

### 2.1. Example scope

Configurations and listeners in this lesson target **Spring Cloud Kubernetes 3.3, ConfigMap-based Fabric8 leader mechanism**. This mechanism integrates Spring Integration's leader election API and publishes `OnGrantedEvent`, `OnRevokedEvent`. Projects on another branch must verify documentation matching their dependencies before applying. [Source: Spring Cloud Kubernetes 3.3 — Leader Election](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/leader-election.html).

Do not treat this example branch as the default choice for every new project. Record exact versions and use a compatible Spring Boot/Spring Cloud release train.

| Component | Fabric8/ConfigMap example | When switching implementations |
| --- | --- | --- |
| Coordination resource | ConfigMap | Can be Lease or ConfigMap |
| Application events | `OnGrantedEvent`, `OnRevokedEvent` | Verify exact version API |
| Detecting invalid leader | Tied to Pod Ready and updates/watch | May rely on Lease renewal and duration |
| Timing parameters | `leader.update-period` | May have retry period, renew deadline, lease duration |
| RBAC | ConfigMap and Pod read/watch | May need `coordination.k8s.io/leases` |

Do not bring the expectation "Lease expires after 15 seconds" to test the ConfigMap mechanism here.

In the 3.3.0 codebase, the controller checks whether the leader Pod recorded in the ConfigMap is Ready before retaining or replacing the leader. If the control plane still sees the Pod as Ready, merely blocking network traffic from the application to the API server might not trigger a handover. [Source: Fabric8LeadershipController 3.3.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-fabric8-leader/src/main/java/org/springframework/cloud/kubernetes/fabric8/leader/Fabric8LeadershipController.java).

### 2.2. Configuration profile before each run

Record:

- Spring Boot, Spring Cloud Kubernetes, Kubernetes, and CNI versions.
- Image digest or immutable tag.
- Namespace, election resource, and business role.
- Check interval, client timeouts, and reconnect behavior per implementation.
- Replicas, probes, shutdown durations, and rollout strategy.
- Task retry, checkpoint, idempotency, and fencing policies.

In the 3.3 branch, `spring.cloud.kubernetes.leader.update-period` defaults to 60 seconds. The lab sets it to 2 seconds for easier observation. That is a status-check interval, not a guaranteed leadership TTL. [Source: Common application properties 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/appendix.html).

Do not change timeouts between runs and compare results as if conditions were identical.

## 3. Designing the Pod group and evidence sources

### 3.1. Topology

```text
Test controller
  |-- queries each Pod and observes Kubernetes API
  |-- injects one fault at a time
  |-- inspects jobs and side effects at sink
  |
  +-- Dedicated namespace
       |-- Pod A ----+
       |-- Pod B ----+--> same ConfigMap + same role
       |-- Pod C ----+
       |
       +-- leader --> business sink --> durable data store
```

Three Pods share the same election namespace, same ConfigMap, and same role, while candidate identities must differ. Under default configuration using hostname as candidate ID, do not assign the same fixed hostname to every Pod.

Each campaign has its own `run_id`. Each job has a `job_key` stable across retries and leader switches. The sink is a test service or downstream system in the integration environment capable of recording effects actually accepted.

Do not use per-Pod memory as the single source of truth: when a Pod dies, local counters and unpushed data also vanish.

### 3.2. Observing three layers

| Layer | Evidence | Limitation |
| --- | --- | --- |
| Election | ConfigMap or Lease contents | Does not prove the scheduler ran |
| Application | Listeners, per-Pod state, scheduler session | Can lag or be lost on crash |
| Business | Completed jobs, sink outcomes, rejected commands | Must correlate to exact run and job |

An unresponsive Pod must be recorded as **UNKNOWN/UNREACHABLE**. Do not turn a query error into `leader=false`; doing so can mask an old leader still causing side effects.

Do not call a Kubernetes Service multiple times and assume you queried every Pod. Service DNS, `DiscoveryClient`, or Spring Cloud LoadBalancer can route multiple requests to the same replica. The observer must query each Pod by specific identity.

### 3.3. Identifying process sessions accurately

Fields to collect include:

```text
run_id, namespace, pod_name, pod_uid, boot_id
role, local_generation, event_sequence
job_key, authority_epoch if fencing is present
event_type, observation timestamp
```

Pod UID distinguishes old Pods from replacement Pods. `boot_id` distinguishes JVM startups within the same Pod after container restarts. `local_generation` distinguishes separate leadership acquisitions within the same JVM.

Local generation aids observation and prevents tasks from reusing a stale session inside a process; it is not a globally ordered fencing token.

## 4. Adding observability points to the Spring application

### 4.1. Lab listener and endpoint

The example uses Java 17+, Spring Web, and Spring Integration leader events. Place the class in a package scanned by Spring Boot; import the corresponding Java and Spring types.

```java
@RestController
@Profile("leader-lab")
public class LabLeadershipProbe {
    private static final Logger log =
            LoggerFactory.getLogger(LabLeadershipProbe.class);

    public record Snapshot(
            String runId, String podName, String podUid,
            String bootId, String role,
            boolean leader, long generation,
            long eventSequence, Instant changedAt) {}

    private final String runId;
    private final String podName;
    private final String podUid;
    private final String role;
    private final String bootId = UUID.randomUUID().toString();
    private volatile Snapshot snapshot;

    public LabLeadershipProbe(
            @Value("${LAB_RUN_ID}") String runId,
            @Value("${POD_NAME}") String podName,
            @Value("${POD_UID}") String podUid,
            @Value("${spring.cloud.kubernetes.leader.role}") String role) {
        this.runId = runId;
        this.podName = podName;
        this.podUid = podUid;
        this.role = role;
        this.snapshot = state(false, 0, 0);
    }

    @EventListener
    public synchronized void onGranted(OnGrantedEvent event) {
        if (!role.equals(event.getRole())) {
            return;
        }
        Snapshot old = snapshot;
        long nextGeneration = old.leader()
                ? old.generation() : old.generation() + 1;
        snapshot = state(true, nextGeneration, old.eventSequence() + 1);
        log.info("event=LEADERSHIP_GRANTED snapshot={}", snapshot);
    }

    @EventListener
    public synchronized void onRevoked(OnRevokedEvent event) {
        if (!role.equals(event.getRole())) {
            return;
        }
        Snapshot old = snapshot;
        snapshot = state(false, old.generation(), old.eventSequence() + 1);
        log.info("event=LEADERSHIP_REVOKED snapshot={}", snapshot);
    }

    @GetMapping("/lab/leadership")
    public Snapshot current() {
        return snapshot;
    }

    private Snapshot state(boolean leader, long generation, long sequence) {
        return new Snapshot(
                runId, podName, podUid, bootId, role,
                leader, generation, sequence, Instant.now());
    }
}
```

Key imports: `org.springframework.integration.leader.event.OnGrantedEvent`, `OnRevokedEvent`, `org.springframework.context.event.EventListener`, `org.springframework.context.annotation.Profile`, `org.springframework.beans.factory.annotation.Value`, Spring Web annotations, SLF4J, `java.time.Instant`, and `java.util.UUID`.

The endpoint reflects local events received; it does not confirm write authority at the sink. Also observe `SCHEDULER_STARTED`, `TASK_STARTED`, `TASK_COMMITTED`, and `SCHEDULER_STOPPED` with the same session identifier.

Keep listeners short and do not run long jobs inside the leadership-grant callback. With multiple listeners, do not assume probe update order and scheduler start order are identical. Initialized tasks must retain an immutable session snapshot rather than reading a new token from a global variable to continue old-session work.

### 4.2. Reproducible crash endpoint

The lab image can expose an endpoint that halts the JVM abruptly:

```java
@RestController
@Profile("leader-lab")
public class LabCrashController {
    @PostMapping("/lab/faults/halt")
    public void halt() {
        Runtime.getRuntime().halt(137);
    }
}
```

`halt` does not run shutdown hooks. Exit code 137 here is deliberately chosen by the application and does not prove the OS OOM-killed the process.

Enable this controller only in a dedicated lab, accessed via an administrative channel to the exact Pod. If a verified process-kill tool is already available, use it instead of the endpoint. Lab endpoints must stay off public access paths.

## 5. Preparing three Pods competing for one role

### 5.1. Image requirements

The image needs Spring Web, Actuator, the compatible Fabric8 leader dependency, and the observability points above. The example branch's leader artifact is `spring-cloud-kubernetes-fabric8-leader`; the application also needs appropriate Fabric8 client configuration.

The lab application must add a scheduler and sink following the contract:

- Only an active session may accept new work.
- Leadership revocation requests stopping the scheduler and tasks per policy.
- Unfinished jobs are picked up from durable state.
- Retries preserve the business key.
- Sink enforces idempotency and fencing if those are requirements to prove.

The endpoints, `LAB_RUN_ID`, and sink are parts of the test application, not features auto-generated by Spring Cloud Kubernetes.

### 5.2. Base manifest

When practicing, save the manifest to a lab file and replace the image with a built image pullable by the cluster. Use a dedicated namespace for the campaign.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-leader-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: leader-lab
  namespace: sck-leader-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: leader-lab-lock
  namespace: sck-leader-lab
data: {}
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: leader-lab
  namespace: sck-leader-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["leader-lab-lock"]
    verbs: ["get", "watch", "update", "patch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: leader-lab
  namespace: sck-leader-lab
subjects:
  - kind: ServiceAccount
    name: leader-lab
    namespace: sck-leader-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: leader-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: leader-lab
  namespace: sck-leader-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: leader-lab
  template:
    metadata:
      labels:
        app: leader-lab
    spec:
      serviceAccountName: leader-lab
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: registry.example.com/training/leader-lab:replace-me
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: leader-lab
            - name: LAB_RUN_ID
              value: handover-001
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
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: SPRING_CLOUD_KUBERNETES_LEADER_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: SPRING_CLOUD_KUBERNETES_LEADER_ENABLED
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_LEADER_ROLE
              value: invoice-scheduler
            - name: SPRING_CLOUD_KUBERNETES_LEADER_CONFIGMAPNAME
              value: leader-lab-lock
            - name: SPRING_CLOUD_KUBERNETES_LEADER_CREATECONFIGMAP
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_LEADER_UPDATEPERIOD
              value: 2s
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_RELOAD_ENABLED
              value: "false"
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: MANAGEMENT_ENDPOINTS_WEB_EXPOSURE_INCLUDE
              value: health,info
            - name: SERVER_SHUTDOWN
              value: graceful
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

The manifest pre-creates the ConfigMap and sets `create-config-map=false`, so the ServiceAccount does not need permission to create ConfigMaps. Name-scoped watches must match the client's requests; if encountering 403, check requests and audit logs before broadening permissions.

Add sink configuration per the lab application, keeping it identical across the three Pods. Use Secrets for credentials and never include Secret values in reports.

Followers must still be able to become Ready once the application is ready. If readiness depends on "I am the leader," all candidates can become ineligible to receive leadership in this implementation.

## 6. Establishing a baseline before fault injection

The commands below use PowerShell. The observer needs a kubeconfig with permission to read resources; port-forward or Pod proxy permissions are granted separately to the runner.

```powershell
$labNamespace = 'sck-leader-lab'
$labSelector = 'app=leader-lab'

kubectl config current-context
kubectl apply -f .\leader-lab.yml
kubectl -n $labNamespace rollout status deployment/leader-lab --timeout=180s
kubectl -n $labNamespace get pods -l $labSelector -o wide

kubectl auth can-i get configmap/leader-lab-lock -n $labNamespace --as=system:serviceaccount:sck-leader-lab:leader-lab
kubectl auth can-i update configmap/leader-lab-lock -n $labNamespace --as=system:serviceaccount:sck-leader-lab:leader-lab
```

The runner needs impersonation permission to use `--as`. Without that permission, a command error does not prove the application's ServiceAccount lacks permissions. Also check Pod get/watch and ConfigMap watch when investigating the election path.

Open a window watching the election resource:

```powershell
kubectl -n $labNamespace get configmap leader-lab-lock -w -o yaml
```

Open a log collection window:

```powershell
kubectl -n $labNamespace logs -l $labSelector --all-containers=true --prefix=true --timestamps=true --max-log-requests=10 --tail=-1 -f
```

Do not treat a single `kubectl logs -f -l ...` session as a complete automatic collector for all future Pods. After the Pod set changes, re-attach the log stream or use a centralized logging system. For restarted containers, also collect the previous run's logs via `kubectl logs --previous` if still available.

Read the currently recorded candidate:

```powershell
$lockJson = kubectl -n $labNamespace get configmap leader-lab-lock -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read election resource' }
$lock = $lockJson | ConvertFrom-Json
$leaderPod = $lock.data.'leader.id.invoice-scheduler'
if ([string]::IsNullOrWhiteSpace($leaderPod)) {
    throw 'No leader recorded in election resource yet'
}
kubectl -n $labNamespace get pod $leaderPod -o wide
```

The data key above uses the default prefix and the example's role; it is not a universal schema across all implementations.

To query the exact Pod, port-forward in one terminal:

```powershell
kubectl -n $labNamespace port-forward pod/$leaderPod 18081:8080
```

In another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:18081/lab/leadership
```

An automated collector can also use Kubernetes Pod proxy when granted `get pods/proxy`:

```powershell
$podListJson = kubectl -n $labNamespace get pods -l $labSelector -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to retrieve Pod set' }
$labPods = $podListJson | ConvertFrom-Json

foreach ($labPod in $labPods.items) {
    $podName = $labPod.metadata.name
    $proxyPath = "/api/v1/namespaces/$labNamespace/pods/${podName}:8080/proxy/lab/leadership"
    $sampleJson = kubectl --request-timeout=3s get --raw $proxyPath
    if ($LASTEXITCODE -eq 0) {
        $sampleJson | ConvertFrom-Json
    } else {
        [pscustomobject]@{ podName = $podName; state = 'UNKNOWN' }
    }
}
```

This is a single sampling pass, not yet a complete test harness. Repeat with timeouts and stability windows as in section 7. Do not grant Pod proxy permissions to the application's ServiceAccount merely for observation convenience. If Spring Security is present, add authentication to lab endpoints and permit probe access per deployment configuration.

Baseline passes when all three Pods are ready, share the role/election resource, have exactly one steady local leader over the observation window, and the sink shows jobs actually progressing. If the baseline is already flapping or making no progress, do not inject further faults yet.

## 7. Timeline milestones and PASS criteria

### 7.1. Measuring election and business recovery separately

```text
T_request : controller sends fault-injection request
T_fault   : fault actually takes effect
T_grant   : new session receives leadership
T_start   : new session's scheduler starts
T_commit  : first valid side effect from new session accepted by sink
T_stable  : predefined stability window reached
```

You can define:

```text
recovery_time = T_commit - T_fault
```

If exact `T_fault` cannot be measured, use `T_request` as the end-to-end anchor and explicitly state that limitation. Do not change calculation rules between scenarios.

Example **lab** criteria, which must be tuned to the environment:

- Business progress occurs from a valid session within 60 seconds after the fault.
- After converging, the same session runs stably for at least 10 seconds.
- Zero duplicate side effects for the same job.
- Zero stale-session commands accepted past the defined fencing cutoff.

This is a test SLO, not a default guarantee of Spring Cloud Kubernetes.

### 7.2. Bounded polling

Do not perform one long sleep and query only the final state:

```text
deadline = current monotonic clock + timeout
loop until deadline:
    sample each Pod, election resource, and progress at sink
    record observation errors, do not convert errors into follower
    if converged and progress meets criteria:
        start or continue stability window
        if window is long enough: PASS
    if conditions are broken:
        reset stability window
    wait a short bounded sampling interval
deadline reached: FAIL or INCONCLUSIVE based on evidence
```

Use the test controller's monotonic clock for timeouts. Each observation request also needs a timeout, otherwise one hung Pod can block the entire test.

Sampling interval determines observation resolution. Seeing no two leaders in samples one second apart does not prove no sub-second overlap occurred. Combine events, task journals, and barriers at the sink.

Timestamps across JVMs can skew. Prefer acceptance ordering at the target system and fencing protocols over merely comparing Pod clocks.

## 8. Handover scenarios

### 8.1. Controlled stop of the current leader

1. Re-read the leader right before the fault; do not reuse a name saved from a prior run.
2. Record Pod UID, boot ID, scheduler session, and sink progress.
3. Collect evidence and send a delete request for the exact leader Pod.
4. Observe shutdown, election update, new grant, and new commit.
5. Wait for the stability window, then compare old and new jobs.

```powershell
# $leaderPod is re-read from the baseline right before the scenario.
kubectl -n $labNamespace get pod $leaderPod -o json
kubectl -n $labNamespace delete pod $leaderPod --wait=false
```

This is a termination request with a grace period. `--wait=false` only tells the client not to wait for completion; it does not turn the operation into a crash. Kubernetes attempts to run the graceful termination flow before force-killing if needed. [Source: Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

Verify the old leader stops accepting new jobs, running tasks follow completion/cancellation policy, the new leader resumes progress, and no duplicate outcomes are produced.

The Deployment may create a replacement Pod. Do not force B to win instead of C or the new Pod; only verify a valid candidate wins.

In a controlled stop path, a revoke log is useful evidence. If logs are missing, cross-check other sources before concluding; do not use the presence or absence of a single log line alone as the final verdict.

### 8.2. Abrupt JVM termination

1. Re-read the leader and port-forward to that exact Pod.
2. Record `restartCount`, Pod UID, and boot ID.
3. Call the halt endpoint in a second terminal:

```powershell
Invoke-WebRequest -Method Post -Uri http://127.0.0.1:18081/lab/faults/halt
```

The client may receive a connection error because the JVM halts before returning a response. Verify container status and boot ID; do not treat the HTTP error as the sole evidence.

```powershell
kubectl -n $labNamespace get pod $leaderPod -o json
kubectl -n $labNamespace logs $leaderPod -c app --previous --timestamps
```

Kubelet can restart the container inside the same Pod. The new JVM might regain leadership ahead of other followers. That is still recovery if criteria allow it. If the test specifically requires handover to **another Pod**, keep the faulted Pod ineligible using a verified fault mechanism throughout the window, then check the Pod UID of the taking-over party.

Do not demand a revoke from a dead process. Required evidence is that the old process stopped and a valid session resumed work.

Do not use `kubectl delete --force --grace-period=0` to claim a process was killed. Force deletion can remove the object from the API before confirming the process on the node actually terminated. [Source: kubectl delete](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_delete/).

### 8.3. Stopping a follower

Confirm a Pod is not the leader right before deleting it. Expect leader work to continue, zero duplicate side effects, and the group to return to the desired replica count.

If leadership switches unexpectedly, retain evidence to distinguish stability bugs, readiness changes, and target-selection races: a selected follower may have become leader right before the delete took effect.

This scenario tests membership-change impact; it does not prove leader failover by itself.

### 8.4. Rolling restart or image upgrade

```powershell
kubectl -n $labNamespace rollout restart deployment/leader-lab
kubectl -n $labNamespace rollout status deployment/leader-lab --timeout=180s
```

Observe the entire rollout. With `maxSurge: 1`, candidates beyond the three desired replicas can appear; terminating Pods may also still be running during the grace period. The collector must track the dynamic Pod set. [Source: Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Expected: no dropped checkpoints, no old scheduler running forever after revocation, and job outcomes matching policy. When upgrading images, also check coexistence of two versions and payload/schema compatibility.

### 8.5. Scaling and concurrent startup

```powershell
kubectl -n $labNamespace scale deployment/leader-lab --replicas=5
kubectl -n $labNamespace rollout status deployment/leader-lab --timeout=180s
```

Scale back to three replicas and continue observing. Scale-down does not promise removing the exact leader; record which Pod was actually terminated.

Concurrent startup from zero candidates is a separate scenario: pre-populate workload at the sink, start the group, and verify only one coordinating session exists after convergence.

If the application auto-creates its ConfigMap, test resource-creation contention. This lesson's manifest uses a pre-created ConfigMap and therefore does not cover that path.

### 8.6. Blocking the API server while keeping the path to the sink

The fault must satisfy:

- Only the target Pod loses connectivity to the Kubernetes API.
- That Pod can still reach the sink, DB, and required DNS.
- Followers and the observer can still reach the API.
- The fault can be removed and recovery verified.

NetworkPolicy requires CNI enforcement. Policies are additive in allowing traffic; a new policy does not override another policy already permitting egress. How Service IPs and established connections are handled must be verified on the actual cluster. [Source: Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Do not block all egress and conclude stale writers are protected: the sink may have been blocked too. Before measuring, prove the client truly lost its API/watch path while test requests to the sink still succeed.

With Fabric8/ConfigMap in this lesson, the control plane may continue seeing the old leader as Ready. In that case, followers may keep the old leader rather than handing over based on a lease timeout. You must:

1. Measure whether the application stops dispatching work when it can no longer verify leadership.
2. Record results against actual liveness requirements without falsely claiming a new leader is guaranteed.
3. If testing the NotReady path is needed, inject a separate readiness fault and confirm Ready flips.
4. When healing the partition, verify the scheduler does not duplicate and old tasks do not borrow the new session.

If business rules require failover during this kind of partition and the implementation does not support it, report that clearly as a design limitation; do not alter the conclusion by changing the fault after seeing the test fail.

### 8.7. Long pause and late-arriving requests

Hold a task at a barrier right before sending its side effect. Trigger a transition to a new session using a verified fault, then release the old task.

Use a latch, delaying proxy, or lab pause tool. Do not sleep for long durations inside election listeners because that can block the exact event-handling path under test.

Expected: past the fencing cutoff at the sink, commands from the old session are rejected. Retries from the new session preserve the business key of the same intent.

If the contract permits intents committed before handover to still be sent by the dispatcher, verify against that contract; do not automatically assume every piece of work originating from the old session must be cancelled.

## 9. Work and side-effect verification suite

### 9.1. Expected and actual data sources

A minimal observation schema:

```sql
CREATE TABLE lab_expected_job (
    run_id  text NOT NULL,
    job_key text NOT NULL,
    PRIMARY KEY (run_id, job_key)
);

CREATE TABLE lab_effect_journal (
    effect_sequence bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id           text NOT NULL,
    job_key          text NOT NULL,
    pod_uid          text NOT NULL,
    boot_id          text NOT NULL,
    local_generation bigint NOT NULL,
    authority_epoch  bigint,
    recorded_at      timestamptz NOT NULL DEFAULT clock_timestamp()
);
```

Pre-load the expected job list. The sink writes the journal when an effect is **actually accepted**, not when the request starts.

The journal intentionally lacks a unique constraint on `(run_id, job_key)` so it does not mask errors the test is meant to uncover. Business data may still need a unique key or inbox to guarantee idempotency; the journal must reflect effects after that protection layer.

If the effect is a DB write, write the journal in the same business transaction. If the effect is at an external provider, reconcile transaction IDs/receipts at the provider; an internal journal does not prove external effects by itself.

Check duplicates:

```sql
SELECT job_key, count(*) AS effect_count
FROM lab_effect_journal
WHERE run_id = 'handover-001'
GROUP BY job_key
HAVING count(*) > 1;
```

Check missing jobs after the completion deadline:

```sql
SELECT e.job_key
FROM lab_expected_job e
LEFT JOIN lab_effect_journal j
    ON j.run_id = e.run_id AND j.job_key = e.job_key
WHERE e.run_id = 'handover-001'
  AND j.effect_sequence IS NULL;
```

Check unexpected jobs outside the expected list:

```sql
SELECT j.job_key
FROM lab_effect_journal j
LEFT JOIN lab_expected_job e
    ON e.run_id = j.run_id AND e.job_key = j.job_key
WHERE j.run_id = 'handover-001'
  AND e.job_key IS NULL;
```

These queries assume one valid job produces exactly one effect. If one job has multiple effects, use `effect_key` or corresponding expected counts.

### 9.2. Distinguishing idempotency from no concurrent execution

Two Pods trying the same job while a unique key blocks one side can still produce a single result. If the requirement is an idempotent outcome, that may be a PASS. If the requirement is not running two expensive tasks concurrently, also collect an attempt journal, task execution intervals, and active scheduler counts.

Record both rejected attempts and accepted effects. When a business transaction rolls back, rejection evidence must be logged in a way that is not lost along with the rollback.

### 9.3. Testing fencing across an authoritative cutoff

After the authority activates and confirms commit of a new epoch, send a request carrying an old epoch for a **brand-new job**. It must be rejected even though no idempotency key exists yet.

Do not take identity sequence order in the journal as general proof of commit order. An identity number can be allocated before the transaction finishes. Use a test sending an old request after activation commits, or evidence from the serialization protocol at the sink.

Two closely timed `GRANTED` events are not enough to conclude data corruption. A single result row is also not enough to conclude there was no stale writer.

## 10. Reducing flaky tests and classifying failures

| Symptom | Investigation direction |
| --- | --- |
| No leader from the start | Namespace, role, candidate ID, readiness, RBAC, ConfigMap |
| Election record changes yet no jobs run | Listener, scheduler, write-authority session, sink, and checkpoints |
| Leadership switches continuously | Probe flapping, CPU throttling, timeouts, and reconnects |
| Two JVMs self-report as leader | Event latency, partition, boot/generation; check write authority at sink |
| No revoke seen on crash | Process died and log completeness |
| Resumes only when old Pod returns | Lack of eligible candidates or election limitation |
| Test hangs despite overall timeout | Sub-requests, fault steps, or cleanup lacking timeouts |
| Missing instrumentation yet still PASS | Verification suite treats missing data as zero errors |

Good tests start from a stable baseline, inject a verified fault, and end under bounded conditions. Do not add long sleeps to mask wrong assumptions about election.

Do not retry an entire test suite and report only the final passing attempt. Keep per-run results, because duplicate side effects that already occurred do not disappear after a rerun.

Run multiple iterations under representative load to evaluate recovery-time distribution. Reporting p95/p99 requires enough samples and consistent measurement; a few manual runs cannot support tail-latency claims.

In a lab with simulated effects, use negative controls: intentionally let every Pod pick up jobs or disable one deduplication layer. The verification suite must detect the deviation. If it still passes, the test oracle is untrustworthy.

## 11. Automation and environment cleanup

Layer your tests:

- Unit tests check scheduler state transitions, session snapshots, and duplicate callbacks; they do not prove real election.
- Cluster integration tests verify RBAC, watches, multiple replicas, and Pod lifecycle.
- Network, pause, and node-failure fault tests need an environment with proper tooling; a single-node cluster does not prove continuation when that node fails.

In parallel CI, provision a separate namespace or election resource per run. Never let two campaigns share the same lock and role in the same namespace. Within a single run, Pods must share the same election identifiers so they truly compete.

Cleanup must run after success, failure, and timeout alike:

1. Remove network faults, pauses, proxy delays, and readiness overrides.
2. Stop port-forwards and collectors belonging to the run.
3. Archive evidence before deleting resources.
4. Restore replicas or delete the exact lab namespace created.
5. Never release a paused worker back into an environment with real write permissions.

The baseline disables ConfigMap/Secret loading and reload to isolate root causes. Once election tests are stable, add a Configuration Watcher config-update scenario during handover if the application actually uses that feature. Never reset job keys or durable progress state on refresh.

Health must remain separate from leadership. Failing readiness makes a Pod unready for traffic per its probe; failing liveness can cause kubelet to restart the container. Do not use liveness to penalize normal followers. [Source: Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

Enable `DiscoveryClient`, Spring Cloud LoadBalancer, and Configuration Watcher only when there is specific behavior to evaluate. For example, if testing downstream retries when Endpoints change concurrently with a leadership handover, separate routing errors from election errors.

## 12. Reporting a test run

Reports need enough evidence to reproduce the run and understand conclusion limits:

```text
run_id:
implementation and dependency versions:
cluster / CNI / image digest:
namespace / role / election resource:
replicas and probes:
fault type, target Pod UID / boot ID:
fault sent timestamp and effective confirmation:
leader / sessions before and after:
time to grant / scheduler start / first valid commit:
stability window:
expected / completed / missing / duplicate / unexpected jobs:
stale requests rejected or accepted:
observation errors and missing data:
verdict PASS / FAIL / INCONCLUSIVE:
cleanup:
```

Example evidence-backed interpretation: "After halting A's JVM, B produced its first valid commit after 8.4 seconds; 100 jobs completed with zero duplicate effects; requests using the old epoch sent after activation were rejected; the system remained stable for another 10 seconds."

Concluding "we deleted the leader and saw another Pod report leader so failover succeeded" misses business progress, side-effect protection, and observation completeness.

Role handover is complete in business terms when a valid session resumes work, stale outcomes are handled per contract, and critical side effects remain protected.
