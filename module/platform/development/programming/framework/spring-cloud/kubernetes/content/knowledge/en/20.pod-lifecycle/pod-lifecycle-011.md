# Verifying Application Behavior Throughout the Deployment Lifecycle

## 1. Verify the Application, Not Just That the Pod Is Running

In the **SPRING_CLOUD_KUBERNETES** module, we integrate Spring applications with discovery, Kubernetes configuration, load balancing, and health tracking. Those features only deliver value when the application behaves properly across startup, traffic serving, updates, and termination.

A Deployment reporting success does not prove zero requests were lost. A Pod in the `Running` phase does not prove the application loaded its configuration or is ready to handle business requests. Conversely, a container restart does not necessarily create a new Pod.

This lesson establishes an end-to-end verification approach across the deployment lifecycle using three sources of evidence:

- **Kubernetes:** Pod/container status, probes, EndpointSlices, Deployment state, and events.
- **Spring application:** availability state, in-flight requests, JVM session, and background task state.
- **Callers and business logic:** responses, timeouts, latency, durably persisted outcomes, and retries.

The goal is not proving "zero errors under all possible conditions," but defining an explicit contract, intentionally triggering scenarios, and comparing observed outcomes against that contract.

## 2. Define Invariants Before Deploying

For a three-replica order-processing service, you can establish these invariants:

| Phase | Behavior to Verify |
| --- | --- |
| Initialization | Receives no Service traffic before mandatory startup work finishes |
| Ready | Requests reach the intended version and configuration and finish within SLO |
| Temporarily unready | Pod leaves the eligible target set cleanly without restarting solely due to readiness failure |
| Rolling update | Replicas retain serving capacity; both versions coexist safely |
| Drain and shutdown | Accepted requests finish or fail per contract; new work stops on time |
| Crash or forced stop | Durable state recovers cleanly; retries do not duplicate side effects |
| Rollback | Old version remains compatible with current data and configuration |

Example **lab** SLOs:

- The application becomes ready within 90 seconds under defined resource limits.
- Under representative load during rollout, error rate stays within the agreed budget.
- A 10-second lab request accepted prior to shutdown completes within the drain budget.
- No order is created twice for the same business key.
- No accepted task vanishes without being traceable as completed, canceled, or pending retry.

These numbers belong to the test harness, not default guarantees of Spring Cloud Kubernetes. For WebSockets, streaming, long batches, or external transactions, define dedicated contracts.

## 3. States That Must Be Kept Distinct

### 3.1. Pods, Containers, and JVMs Have Different Lifecycles

| Signal | Meaning | Does Not Prove by Itself |
| --- | --- | --- |
| Pod phase `Pending` | Pod has not finished the steps needed to run containers | That the JVM is starting |
| Pod phase `Running` | Pod is assigned to a node and containers are created; at least one container is running/restarting | That the application is Ready |
| Container `Waiting` | Waiting for a reason such as image pull or backoff | Same root cause across all other Pods |
| Container `Terminated` | One container execution ended | That the Pod was deleted |
| Pod condition `Ready=True` | Pod readiness conditions are satisfied | That business logic is valid or capacity is sufficient |
| `deletionTimestamp` | Pod deletion was requested | That the process stopped immediately |

`Terminating` and `CrashLoopBackOff` often appear in the STATUS column of CLI tools, yet they are not new Pod phase values. [Source: Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

Use **Pod UID** to identify a Pod. Also generate an application **boot ID** at JVM startup to identify each process session. A container restart can preserve the Pod UID while changing the boot ID and incrementing `restartCount`.

### 3.2. Three Probes Answer Three Questions

| Probe | Question | Reaction When Failures Reach Threshold |
| --- | --- | --- |
| Startup | Has the process passed the checked startup condition? | Container may be terminated and restarted per policy |
| Readiness | Should this replica receive regular traffic? | Pod marked not Ready; not restarted solely for this probe |
| Liveness | Is the process in a state requiring a restart to recover? | Container may be terminated and restarted |

When a startup probe is present, the kubelet does not run readiness and liveness probes for that container until the startup probe succeeds. [Source: Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Probes do not automatically guard every entry point. Clients calling a Pod IP directly or holding old connections may not follow the same routing decisions as a fresh Service connection.

### 3.3. Spring Availability and Pod Readiness

Examples in this lesson use APIs and configuration described in the Spring Boot 3.5 branch. When pairing with Spring Cloud Kubernetes, choose a compatible release train; never infer compatibility merely because two dependencies share nearby major numbers.

Spring Boot distinguishes `LivenessState` and `ReadinessState`. The corresponding health groups can be exposed on the application port via `/livez` and `/readyz`. This avoids checking only a separate management server that stays healthy while the business port has issues. [Source: Spring Boot 3.5 — Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Do not blindly place DB or external-service checks into liveness: when a shared dependency fails, restarting every replica can worsen the outage. Placing a dependency into readiness should depend on whether the application can keep serving, fallback options, and the impact when all Pods leave rotation together.

## 4. Preparing an Observable Application

### 4.1. Identifiers and Events to Collect

Each lab response and log entry should include at minimum:

```text
run_id, pod_name, pod_uid, boot_id
release, config_version, request_id
event_type, timestamp, duration
```

Key milestones include container start, context ready, availability changes, request accepted, request completed, context closing, and container termination state.

Never log Secrets or full configuration dumps. Output only non-sensitive config versions, reference IDs, or checksums of publicly safe datasets.

### 4.2. Lab Controller and Listeners

Java 17+ servlet application using Spring Web and Actuator. Place the class in a Spring Boot-scanned package and enable the `lifecycle-lab` profile.

```java
@RestController
@Profile("lifecycle-lab")
public class LifecycleLabController {
    private static final Logger log =
            LoggerFactory.getLogger(LifecycleLabController.class);

    private final ApplicationContext context;
    private final ApplicationAvailability availability;
    private final String bootId = UUID.randomUUID().toString();
    private final String podUid;
    private final String release;
    private final String configVersion;

    public LifecycleLabController(
            ApplicationContext context,
            ApplicationAvailability availability,
            @Value("${POD_UID:local}") String podUid,
            @Value("${LAB_RELEASE:dev}") String release,
            @Value("${LAB_CONFIG_VERSION:unknown}") String configVersion) {
        this.context = context;
        this.availability = availability;
        this.podUid = podUid;
        this.release = release;
        this.configVersion = configVersion;
    }

    @GetMapping("/lab/work")
    public Map<String, Object> work(
            @RequestParam(defaultValue = "0") long delayMs,
            @RequestHeader(name = "X-Request-Id", required = false)
            String suppliedId) throws InterruptedException {
        if (delayMs < 0 || delayMs > 30000) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        String requestId = suppliedId == null
                ? UUID.randomUUID().toString() : suppliedId;
        long started = System.nanoTime();
        log.info("event=WORK_ACCEPTED requestId={} podUid={} bootId={}",
                requestId, podUid, bootId);
        Thread.sleep(delayMs);
        long elapsedMs = (System.nanoTime() - started) / 1_000_000;
        log.info("event=WORK_COMPLETED requestId={} elapsedMs={} bootId={}",
                requestId, elapsedMs, bootId);
        return Map.of(
                "requestId", requestId,
                "podUid", podUid,
                "bootId", bootId,
                "release", release,
                "configVersion", configVersion,
                "readiness", availability.getReadinessState().name(),
                "elapsedMs", elapsedMs);
    }

    @PostMapping("/lab/readiness/{accepting}")
    public void readiness(@PathVariable boolean accepting) {
        AvailabilityChangeEvent.publish(
                context,
                accepting ? ReadinessState.ACCEPTING_TRAFFIC
                          : ReadinessState.REFUSING_TRAFFIC);
    }

    @EventListener
    public void availabilityChanged(AvailabilityChangeEvent<?> event) {
        log.info("event=AVAILABILITY state={} bootId={}",
                event.getState(), bootId);
    }

    @EventListener
    public void closing(ContextClosedEvent event) {
        log.info("event=CONTEXT_CLOSING bootId={}", bootId);
    }
}
```

Primary imports include Spring Web, `org.springframework.boot.availability.*`, `ApplicationContext`, `ContextClosedEvent`, `EventListener`, `Profile`, `Value`, SLF4J, `Map`, and `UUID`. For path/query parameters, compile with parameter-name retention or declare names explicitly in annotations.

`Thread.sleep` here only creates a bounded slow request for testing servlet draining, not a production processing pattern. The readiness endpoint only changes availability; it does not block direct calls to `/lab/work`.

`WORK_COMPLETED` reflects that the handler is about to return a response; it does not prove the client received the full response. The test suite must collect client-side outcomes.

State-changing endpoints are strictly for controlled lab environments. If Spring Security is enabled, configure access rules for lab endpoints and probes explicitly.

### 4.3. Creating a Measurable Warmup Window

Add this bean to the lab configuration to delay startup completion:

```java
@Bean
@Profile("lifecycle-lab")
ApplicationRunner warmup(
        @Value("${LAB_STARTUP_DELAY_MS:0}") long delayMs) {
    return args -> {
        if (delayMs < 0 || delayMs > 60000) {
            throw new IllegalArgumentException("Invalid warmup delay");
        }
        Thread.sleep(delayMs);
    };
}
```

Spring Boot publishes readiness only after startup runners finish. `ApplicationReadyEvent` fires after runners, and the event transitioning to accepting traffic follows; never treat a single `"Started"` log line as the sole milestone. [Source: Spring Boot 3.5 — SpringApplication](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html).

If the startup probe targets liveness, it can succeed before warmup finishes. Keep this distinction clear: startup probe passing does not mean readiness has passed.

## 5. Baseline Deployment Configuration

### 5.1. Spring Configuration

Example `application.yml`:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
```

`timeout-per-shutdown-phase` applies per shutdown phase, not as a single total cap across the entire JVM. The web server stops accepting new requests per its own mechanism; persistent connections also affect observed behavior. [Source: Spring Boot 3.5 — Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

The baseline only needs Spring Boot Web/Actuator. Kubernetes probes do not require installing Spring Cloud Kubernetes. When integrating into a real service, enable discovery, config reading, or watchers as needed and perform the extra checks in Section 9.

### 5.2. Lab Manifest

Replace the image with your built lab image containing the controller/runner above and running the JVM with an entrypoint that receives termination signals. The sample manifest does not access the Kubernetes API from inside the application, so it does not mount a ServiceAccount token.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lifecycle-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lifecycle-lab-settings
  namespace: lifecycle-lab
data:
  configVersion: cfg-v1
  warmupDelayMs: "0"
  application.yml: |
    server:
      port: 8080
      shutdown: graceful
    spring:
      lifecycle:
        timeout-per-shutdown-phase: 20s
    management:
      endpoints:
        web:
          exposure:
            include: health,info
      endpoint:
        health:
          show-details: never
          probes:
            enabled: true
            add-additional-paths: true
---
apiVersion: v1
kind: Service
metadata:
  name: lifecycle-lab
  namespace: lifecycle-lab
spec:
  selector:
    app: lifecycle-lab
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lifecycle-lab
  namespace: lifecycle-lab
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 180
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: lifecycle-lab
  template:
    metadata:
      labels:
        app: lifecycle-lab
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 60
      containers:
        - name: app
          image: registry.example.com/training/lifecycle-lab:v1
          args:
            - --spring.config.additional-location=file:/etc/lifecycle/
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: lifecycle-lab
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
            - name: LAB_RELEASE
              value: v1
            - name: LAB_CONFIG_VERSION
              valueFrom:
                configMapKeyRef:
                  name: lifecycle-lab-settings
                  key: configVersion
            - name: LAB_STARTUP_DELAY_MS
              valueFrom:
                configMapKeyRef:
                  name: lifecycle-lab-settings
                  key: warmupDelayMs
          volumeMounts:
            - name: settings
              mountPath: /etc/lifecycle
              readOnly: true
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 60
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
      volumes:
        - name: settings
          configMap:
            name: lifecycle-lab-settings
```

The image must have an entrypoint compatible with `args` above. Use exec form for `java` or a proper signal-forwarding wrapper; a shell that drops signals can make real shutdown diverge from test runs.

CPU/memory values are lab starting points and should be tuned to your application and load. The cluster must have resources/quota for surge replicas; otherwise rollouts can stall on scheduling rather than readiness failures.

The nominal startup probe budget is around `60 × 2 = 120` seconds, excluding system scheduling/pull latencies. Never treat this product as an exact SLA.

`minReadySeconds` requires a Pod to remain continuously Ready before the Deployment counts it as available. It does not delay the Service from routing to a Ready endpoint. `progressDeadlineSeconds` detects stalled rollouts; it does not guarantee rollback or request success. [Source: Kubernetes Deployment API](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/).

## 6. Collecting Baseline Evidence Before Making Changes

### 6.1. Start the Baseline

The management commands below use PowerShell:

```powershell
$labNamespace = 'lifecycle-lab'
$labSelector = 'app=lifecycle-lab'

kubectl config current-context
kubectl apply -f .\lifecycle-lab.yml
kubectl -n $labNamespace rollout status deployment/lifecycle-lab --timeout=240s
kubectl -n $labNamespace get pods -l $labSelector -o wide
kubectl -n $labNamespace get deployment lifecycle-lab -o yaml
kubectl -n $labNamespace get endpointslices -l kubernetes.io/service-name=lifecycle-lab -o yaml
```

Check exit codes in automated scripts. Never mistake empty JSON output from a failed command for zero Pod issues.

In separate terminals, watch changes:

```powershell
kubectl -n $labNamespace get pods -l $labSelector -w
```

```powershell
kubectl -n $labNamespace get endpointslices -l kubernetes.io/service-name=lifecycle-lab -w -o yaml
```

```powershell
kubectl -n $labNamespace logs -l $labSelector --prefix=true --timestamps=true --max-log-requests=10 --tail=-1 -f
```

Do not assume a selector-based `logs -f` stream automatically captures future Pods created later. Re-attach to dynamic Pod sets or use centralized logging. Attach Pod UID and run ID metadata at the collector if application logs lack them.

### 6.2. Distinguish Smoke Paths from Real Traffic Paths

Port-forwarding to a Pod is handy for checking health or toggling readiness:

```powershell
$podListJson = kubectl -n $labNamespace get pods -l $labSelector -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Pod list' }
$podList = $podListJson | ConvertFrom-Json
$labPod = $podList.items |
    Where-Object {
        -not $_.metadata.deletionTimestamp -and
        ($_.status.conditions | Where-Object {
            $_.type -eq 'Ready' -and $_.status -eq 'True'
        })
    } |
    Select-Object -First 1
if ($null -eq $labPod) { throw 'No Ready Pod found' }
$targetPod = $labPod.metadata.name
$targetUid = $labPod.metadata.uid
kubectl -n $labNamespace port-forward pod/$targetPod 18081:8080
```

In another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:18081/livez
Invoke-RestMethod http://127.0.0.1:18081/readyz
Invoke-RestMethod http://127.0.0.1:18081/lab/work
```

Port-forwarding to a Service still picks a single backend for its tunnel; it does not replace testing traffic distribution through the Service. For rollouts and drains, generate traffic from an in-cluster client through Service DNS or through the exact ingress/gateway used in production.

Example lightweight sampling loop running in a client environment with Bash, curl, and the utilities below:

```bash
for i in $(seq 1 300); do
  rid="lifecycle-$i"
  curl --silent --show-error --connect-timeout 1 --max-time 5 \
    -H "X-Request-Id: $rid" \
    --write-out '\nhttp=%{http_code} duration=%{time_total}\n' \
    http://lifecycle-lab.lifecycle-lab.svc:8080/lab/work
  curl_exit=$?
  printf '\nclient_exit=%s\n' "$curl_exit"
  sleep 0.2
done
```

This is sequential observation, not a full-load benchmark. Each curl invocation opens a fresh connection; add a connection-reusing client if the application uses connection pools, HTTP/2, or streaming. Change the request ID prefix per run so data never mixes.

Capture status codes, connection errors, timeouts, response bodies, Pod UIDs, boot IDs, and releases. HTTP 200 from the wrong version or wrong config is still a FAIL.

## 7. Verifying Each Deployment Phase

### 7.1. Slow but Valid Startup

In a dedicated run configuration, set `warmupDelayMs: "20000"`, then recreate Pods via a controlled rollout. Editing only the ConfigMap does not update environment variables inside running containers.

Observe:

1. JVM and web server may exist before the startup runner finishes.
2. `/livez` can succeed while `/readyz` still fails.
3. The new Pod is not yet used as a Ready endpoint for regular traffic.
4. After warmup, availability and Pod Ready flip, and clients start seeing the new boot ID.
5. Zero liveness restarts occur during valid startup.

Do not stop at "three Pods Running." Measure time until the first business request succeeds along the routing path under test.

If the application runs asynchronous warmup after startup runners, default readiness may not yet reflect that business condition. Add an appropriate health indicator or availability coordination and test that exact condition.

### 7.2. Misconfigured Startup

Run a test with invalid configuration or a lab image engineered to fail initialization.

Expectations:

- The Pod never becomes an eligible serving endpoint.
- The rollout does not silently treat that version as available.
- Failures classify cleanly: image pull, config mount, binding/validation, mandatory connection, or readiness.
- With `maxUnavailable: 0`, healthy old replicas remain per rollout strategy; still verify actual serving capacity and resource headroom.

Never tune probes just to make a broken app report Ready. If the deadline expires, capture logs and status before rolling back.

### 7.3. Readiness Loss and Recovery

After baseline, use port-forward to the exact selected Pod:

```powershell
Invoke-WebRequest -Method Post -Uri http://127.0.0.1:18081/lab/readiness/false
```

Verify simultaneously:

- `/readyz` transitions to unready.
- Liveness remains healthy.
- Pod Ready changes after the probe period/threshold.
- EndpointSlice reflects the updated state.
- After measured routing convergence time, new requests from regular clients stop routing to that Pod.
- Pod UID, boot ID, and restart count do not change solely from readiness failure.

Restore:

```powershell
Invoke-WebRequest -Method Post -Uri http://127.0.0.1:18081/lab/readiness/true
```

Poll with a deadline until readiness, endpoints, and traffic recover. Do not demand the Pod return in exact `periodSeconds × failureThreshold` time, because request duration, scheduling, and propagation also apply.

Direct requests via port-forward can still reach `/lab/work` while readiness is false. That path bypasses Service endpoint selection and does not prove readiness failed.

### 7.4. Rolling Update Under Continuous Traffic

Prepare a v2 manifest updating the image to an immutable tag and `LAB_RELEASE` to `v2` in the same Pod template update.

```powershell
kubectl -n $labNamespace rollout history deployment/lifecycle-lab
kubectl apply -f .\lifecycle-lab-v2.yml
kubectl -n $labNamespace rollout status deployment/lifecycle-lab --timeout=240s
```

Run the client before, during, and after the rollout. Verify:

- Responses can come from both v1 and v2 while both versions coexist.
- v2 receives zero traffic before its readiness condition is genuinely met.
- No capacity dip violates the SLO even when replica counts look sufficient.
- In-flight requests on v1 drain per contract.
- After convergence and the defined observation window, new connections hit the expected release.
- No old background tasks keep running indefinitely or duplicate work across versions.

`maxSurge` and terminating Pods can make observed processes exceed desired replicas. Never hard-code log collectors to only the initial three Pod names. [Source: Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Load should include slow requests, CPU load, and representative DB access. A sequential curl loop tests only a slice of behavior.

## 8. Verifying Draining and Termination

### 8.1. Realistic Timing Model

The flow to observe is not a strictly synchronous chain:

```text
Pod deletion requested
    |-- kubelet starts termination process, runs preStop if configured
    |-- control plane updates endpoint for terminating Pod
    |
    +-- termination signal reaches process
         -> Spring enters shutdown
         -> web server stops accepting new requests per its mechanism
         -> finishes in-flight requests and stops background components
         -> process exits
```

EndpointSlice updates and shutdown execute across independent components. A terminating endpoint may still appear in the slice; inspect conditions like `ready`, `serving`, and `terminating` instead of counting IP addresses. [Source: Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

Proxies may have specific rules for terminating/serving endpoints and existing connections. Test the real traffic path instead of assuming API updates instantly halt every byte to the Pod. [Source: Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

### 8.2. Long Request Accepted Before Shutdown

From the in-cluster client, send a request with a distinct ID:

```bash
curl --silent --show-error --max-time 35 \
  -H "X-Request-Id: drain-001" \
  "http://lifecycle-lab.lifecycle-lab.svc:8080/lab/work?delayMs=10000"
```

Watch logs for `WORK_ACCEPTED requestId=drain-001` and identify the **exact Pod** handling it. Once confirmed, delete that Pod from the admin terminal:

```powershell
# Assign from evidence of request drain-001; do not pick a random Pod.
$drainTargetPod = 'confirmed-pod-name'
kubectl -n $labNamespace delete pod $drainTargetPod --wait=false
```

With a 10-second request and adequate budget, expect the client to receive a complete valid response. Capture `WORK_COMPLETED`, the client outcome, and the container termination status.

Do not use a Pod port-forward tunnel as the sole test path here: the tunnel itself can break with Pod management lifecycle, muddying conclusions about Services or ingress.

Repeat with a request exceeding the drain timeout in a separate run. Acceptable outcomes must be defined beforehand: a client error may be expected, yet write operations must have deterministic status or reconciliation/retry support.

### 8.3. Shutdown Budget

If using `preStop`, hook duration sits inside the Pod's grace period and runs before the TERM signal in the normal flow. [Source: Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

A design inequality:

```text
terminationGracePeriodSeconds
  >= preStop duration
   + total measured application shutdown time
   + safety buffer
```

Do not substitute only the web server timeout for "total shutdown time" if the application also has multiple phases, consumers, schedulers, or telemetry flushes.

For example, a 60-second grace period, 5-second preStop, and 25-second measured total shutdown leave 30 seconds of headroom. This is budget math, not proof every run will finish on time.

Add a preStop routing-propagation wait only when evidence shows it is needed. An arbitrary sleep does not prove traffic drained; images without a shell cannot run `/bin/sh`-based exec hooks. If using an HTTP hook, ensure the endpoint is reachable and the hook itself is time-bounded.

### 8.4. Background Work Has Its Own Contract

HTTP graceful shutdown does not automatically finish schedulers or consumers:

- Stop claiming new work before tearing down resources needed by in-flight work.
- Finish, checkpoint, or return work per policy.
- Ack messages only after the contractually required commit point.
- Preserve idempotency keys across retries.
- If using leader election, revoke leadership and enforce target-side fencing for critical side effects.
- Bound wait times so one hung task cannot block shutdown indefinitely.

A shutdown hook merely logging `"bye"` is not proof a job was handed off. Cross-check against business data stores or downstream receipts.

## 9. Integrating Spring Cloud Kubernetes Features into Verification

### 9.1. DiscoveryClient and LoadBalancer

The baseline uses Service DNS, so DiscoveryClient is unnecessary on that call path. If a real application uses discovery and Spring Cloud LoadBalancer, also verify:

- How long unready or terminating instances remain in client lists.
- Whether configuration intentionally includes not-ready addresses.
- How instance-list caches, connection pools, and retries affect target selection.
- Whether retries switch to another instance while preserving business keys.
- Whether the client reads Endpoints or EndpointSlices per its actual version and config.

Never conclude from `kubectl get endpointslices` alone that all client caches updated. Cross-check selected instances against actual responses.

### 9.2. ConfigMap, Secret, and When Changes Take Effect

| Configuration Delivery | What to Verify |
| --- | --- |
| Env vars from ConfigMap/Secret | Running containers keep initial values; new replicas read expected values |
| Config volumes | Files can update after a delay; application may not reload automatically |
| Spring reads config at startup | Effective bean values may stay unchanged until proper recreation |
| Watcher and refresh | Event sent, target instances notified, and beans actually use new values |
| Shutdown to reload | Verify full stop/start behavior and work progress |

ConfigMaps consumed via environment variables do not update automatically inside running containers. Volume projections propagate eventually, and `subPath` mounts have specific update limitations. [Source: Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

In the lab controller, `LAB_CONFIG_VERSION` is captured from env at startup. Editing the ConfigMap will **not** update this field directly. Use it to verify that new container versions receive the right configuration.

If you need to prove live refresh, add a property managed by your project's refresh mechanism and test behavior using that property. Never read a version label from a file and assume every bean updated consistently.

### 9.3. Configuration Watcher

When using Configuration Watcher, test the full chain: source change, target application selection, event or HTTP refresh delivery, application handling, and effective values. Mounted files changing does not mean Spring reloads config automatically; branch 3.3 describes notification over HTTP or Spring Cloud Bus. [Source: Spring Cloud Kubernetes 3.3 — Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Test a refresh while requests are in flight and a refresh concurrent with a rollout. Clarify whether in-flight requests use the old config snapshot or may use the new config. Never let one operation use half old endpoint and half new credentials without transition rules.

Scope RBAC to features actually running: an app using only volumes and probes needs no list/watch Secret permissions. Watchers, discovery, or API config readers need a ServiceAccount and matching permissions. Re-enable tokens and grant scoped permissions when moving from baseline to those scenarios.

## 10. Failures, Recovery, and Rollback

### 10.1. Classifying Failure Modes

| Scenario | Evidence to Gather | Do Not Assume |
| --- | --- | --- |
| JVM crash | Boot ID, exit code, last state, restart count | That a new Pod was created |
| OOM | Termination reason, memory, events, and limits | That exit 137 always means OOM |
| Liveness failure | Kubelet events, probe failures, and container restarts | That readiness caused the restart |
| Node unreachable | Node conditions, eviction/rescheduling, client connections | That the app definitely received TERM |
| Forced deletion | API object and actual process | That Pod gone from API means process died |
| Stalled rollout | ReplicaSets, scheduling, probes, and Deployment conditions | That it is definitely a Java code bug |
| 403 during integration | Rejected request, ServiceAccount, RBAC | That probes need API permissions |

Do not expect shutdown logs on instant JVM kills, node loss, or OOM kills. That is why critical state belongs in durable storage rather than relying solely on exit cleanup.

For timed-out write requests, query by business key or rely on contractual idempotency. A timeout does not prove side effects did not happen.

### 10.2. Failed Rollout and Rollback

Build a lab image whose readiness always fails, then watch the deadline and confirm old replicas keep serving. In Kubernetes, reporting `ProgressDeadlineExceeded` does not execute a rollback policy on behalf of your release system.

Save evidence and run an intentional rollback:

```powershell
kubectl -n $labNamespace rollout history deployment/lifecycle-lab
kubectl -n $labNamespace rollout undo deployment/lifecycle-lab
kubectl -n $labNamespace rollout status deployment/lifecycle-lab --timeout=240s
```

Re-verify traffic, actual image IDs, config versions, and business logic. A Deployment rollback restores the previous revision's Pod template; it does not undo database changes or live ConfigMap contents.

If a ConfigMap changed, the old image may pick up the new configuration. To make releases reproducible, version configurations or reference immutable sources and test rollback across the entire release bundle.

Data schemas should support coexistence of old and new versions per migration plans. Never declare a rollback safe merely because old containers reached Ready.

### 10.3. PDB Does Not Replace Rollout Verification

If you add a PodDisruptionBudget, test through the appropriate Eviction API path. Deleting Pods directly is not proof that a PDB protects against disruption.

PDBs do not constrain how a Deployment executes rolling updates; update strategy belongs to the workload controller. Nor do PDBs prevent involuntary disruptions such as node failures. [Source: Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

A single-node cluster cannot prove availability when that node is lost. Keep conclusions scoped to the topology actually tested.

## 11. Building a Verification Suite Without False Passes

### 11.1. Measuring Client-Side and Business Outcomes

A client record should capture:

```text
run_id, request_id, operation_key
send_time, elapsed_time
http_status or transport_error
pod_uid, boot_id, release, config_version
business outcome if applicable
```

Separate the per-attempt `request_id` from the business-intent `operation_key`. Retries can issue fresh request IDs while preserving the operation key to enforce deduplication.

Reconcile expected operations against durable outcomes to spot:

- Missing, duplicate, or unplanned operations.
- Successful responses carrying wrong data.
- Timeouts whose side effects committed anyway.
- Accepted jobs vanishing from all recoverable state.

Never put a unique constraint only on an observation table and use "no duplicate rows" to claim the system produced zero external duplicates. The journal must reflect actual side effects.

### 11.2. Polling, Timeouts, and Completeness

Use the test suite's monotonic clock for timeouts. Every request and sub-command must have a deadline. Verify stability across a sufficiently long window instead of sampling only once at the end.

When a Pod cannot be queried, record UNKNOWN. When evidence is insufficient to prove an invariant, report INCONCLUSIVE rather than PASS. When evidence shows a violation, report FAIL even if a retry passes.

Sampling resolution is finite. Seeing zero bad traffic in a handful of samples does not prove no brief error window occurred; combine request logs, endpoint state, and client data.

Include negative controls in the lab: intentionally broken readiness, non-graceful images, or overly short shutdown budgets with simulated load. Your verification suite must catch the injected bad behavior.

### 11.3. Minimum Pre-Release Test Cases

| Test Case | Passing Criteria |
| --- | --- |
| Cold start and warmup | No premature serving; reaches readiness within SLO |
| Readiness loss/recovery | Routing converges cleanly; no unintended restarts |
| Rolling update under load | Errors/latency within budget; both versions coexist safely |
| In-flight request on Pod deletion | Client and business outcomes match drain contract |
| Crash or restart | Work recovers cleanly; no duplicate side effects |
| Config update | Effective runtime values change per chosen mechanism |
| Bad rollout and rollback | Fault detected; release restored and verified |

## 12. Reporting and Wrapping Up a Run

A useful report should record:

```text
Run ID, objectives, and invariants:
Java / Spring Boot / Spring Cloud Kubernetes versions:
Kubernetes / CNI / ingress / web server:
Image digest and config version:
Replicas, probes, rollout strategy, shutdown budget:
Traffic path and client types:
Scenario, injection timestamp, and effective confirmation:
Availability / Pod Ready / EndpointSlice / request milestones:
Error rate, timeouts, latency, and business outcomes:
Container restarts, last termination reason:
Result PASS / FAIL / INCONCLUSIVE:
Evidence, observation limits, and cleanup:
```

Layer your automation: unit tests for availability logic and lifecycle components; integration tests on real Kubernetes; fault tests for network, node, and forced stops. Mocking the Kubernetes API cannot verify kubelet, proxies, or container signals.

Parallel CI runs need isolated namespaces/runs. Cleanup must run even after errors or timeouts: restore readiness, remove faults, stop clients/port-forwards, archive evidence, and delete only resources owned by the run. Never write Secret contents into artifacts.

Deployment conclusions must rest on observed behavior: the application accepts work only once eligible, serves reliably across transitions, shuts down within budget, and recovers cleanly when controlled shutdown is impossible.
