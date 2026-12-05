# Startup Probe for Applications with Long Initialization Times

A Spring application may need significant time to create its ApplicationContext, initialize its ORM, load rule sets, or warm up local data. If the liveness probe fails enough times before these steps finish, Kubernetes can terminate the container and restart it from scratch. The application keeps restarting without ever reaching a serving state.

In the **Pod Lifecycle** chapter of the Spring Cloud Kubernetes module, the startup probe helps separate the startup tolerance window from steady-state monitoring once the application is running. This lesson guides you through choosing a startup signal, calculating the wait budget, and observing a slow-starting Spring Boot application on Kubernetes.

After this lesson, you will be able to:

- Distinguish startup, readiness, and liveness probes.
- Choose an endpoint that matches the application's "initialization complete" condition.
- Configure the wait budget based on measurements instead of increasing delays arbitrarily.
- Practice with Spring Boot Actuator and a bounded initialization task.
- Distinguish insufficient startup time from configuration errors, missing resources, or blocked endpoints.

## 1. What Problem Does a Startup Probe Solve?

Suppose a catalog service needs about two minutes to load its rule set before accepting requests. The following liveness configuration can be too strict if the endpoint is not yet responding while the context is being created:

```yaml
livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

When consecutive failed checks reach the threshold, the container can be terminated before initialization finishes. If every run needs two minutes while only a few dozen seconds are allowed, restarts make no progress.

A startup probe checks the initial phase of **a container**. Until it succeeds, the kubelet does not run the liveness and readiness probes for that container. A single success ends the startup check phase; if consecutive failures reach the threshold, the kubelet terminates the container and applies the restart policy. [Probe types in Kubernetes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

| Probe | Design Question | When Failing |
| --- | --- | --- |
| Startup | Has the container passed the defined initialization milestone yet? | Can result in terminating and restarting the container |
| Readiness | Should this instance receive traffic right now? | Keeps the instance out of regular serving targets |
| Liveness | Has a running instance entered a state requiring a restart? | Can result in terminating and restarting the container |

Merely increasing the readiness timeout does not protect the container from a running liveness probe. Simply setting a very long liveness initial delay slows down monitoring on fast startups. A startup probe creates a dedicated phase: it finishes early when the condition is met, yet still enforces a limit when initialization makes no progress.

## 2. Check Lifecycle Tied to the Container

```mermaid
flowchart TD
    A[Container starts running] --> B[Startup probe]
    B -->|Not yet successful, attempts remain| B
    B -->|Succeeds once| C[Liveness and readiness are checked]
    B -->|Consecutive failures hit threshold| D[Terminate container per probe mechanism]
    D --> E[Apply restart policy]
    E -->|Container restarts| A
    C --> F[Liveness monitors aliveness]
    C --> G[Readiness monitors traffic eligibility]
```

Once startup succeeds, it stops monitoring and is not re-triggered merely because readiness transitions to unready. Only a new container run goes through a new startup phase. The kubelet probe worker source code shows startup checks stopping once the container is marked started and holding back the remaining probes before that point. [Probe worker source code](https://raw.githubusercontent.com/kubernetes/kubernetes/v1.35.0/pkg/kubelet/prober/worker.go).

Three consequences to distinguish:

- A Pod in the `Running` phase does not automatically mean the application is ready.
- Startup success does not replace the Ready condition for the entire Pod, especially when there are multiple containers or other readiness gates.
- A container restart within the same Pod does not necessarily change the Pod's name or UID. Inspect `restartCount`, container statuses, and previous-run logs. [Container and Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/).

A startup probe can only observe once its container is running. Do not use the application's startup budget to explain time the Pod spends waiting to be scheduled, pulling images, or completing a standard init container. Those durations belong to other phases.

## 3. Choosing the "Initialization Complete" Signal in Spring Boot

The examples in this lesson use Spring Boot 3.5, Java 17 or newer, and Spring Boot Actuator. When integrating Spring Cloud Kubernetes, use your project's compatible Spring Boot and Spring Cloud versions; you do not need to add a Spring Cloud Kubernetes starter just so the kubelet can call an HTTP probe.

Spring Boot provides two health groups based on availability state:

- `/actuator/health/liveness` reflects liveness.
- `/actuator/health/readiness` reflects readiness.

You can expose both groups on the main HTTP port at `/livez` and `/readyz`. This tests through the application's web server rather than only through a separate management server that might still respond while the main serving port has issues. [Actuator and Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

### Why Healthy Liveness Does Not Guarantee Startup Tasks Are Done

In the standard Spring Boot startup flow, `ApplicationStartedEvent` is published after the context refreshes, and liveness transitions to `CORRECT`. Then `ApplicationRunner` and `CommandLineRunner` beans are invoked. When the runners finish, the application publishes `ApplicationReadyEvent` and readiness transitions to `ACCEPTING_TRAFFIC`. [Startup event order](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html).

Therefore, choose the endpoint based on your goal:

| Scenario | Candidate Startup Target | What Must Be Clarified |
| --- | --- | --- |
| Need to protect context creation time and opening the liveness endpoint | `/livez` | Do not use this result to conclude all runners have finished |
| Need to bound mandatory initialization tasks running in runners as well | `/readyz` with a readiness group containing only appropriate states | Startup will wait for runners to complete |
| Readiness also includes a DB or external service | A dedicated startup group or `/livez`, depending on the goal | Avoid forcing restarts due to external dependency outages |
| Warm-up runs asynchronously after Boot is ready | An application-managed initialization signal | Boot cannot automatically infer that a background thread has finished |

**The main example intentionally uses `/readyz` for startup** because the lesson's startup condition is completing a mandatory, bounded runner. The example's readiness group includes only `readinessState`, with no database check.

This is a choice for the illustrative scenario, not a rule to always use readiness for startup. If you only need to protect context creation, using the liveness endpoint for startup is a common choice.

## 4. Preparing Actuator on the Application Port

In a Spring Boot 3.5 project with an appropriate parent or BOM, use these dependencies:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Application configuration:

```yaml
server:
  port: 8080

spring:
  application:
    name: catalog-slow-start

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState
```

Explicitly enabling probes ensures the same behavior locally and on Kubernetes. The two additional paths are served on the main port `8080`; the manifest below targets this exact port. The configuration does not set a separate `management.server.port`.

If the application has Spring Security or custom filters, allow the kubelet to access the required probe endpoints without going through a login page. Do not expose all of Actuator just to fix a 401 error. When changing the context path, health path, or port, verify the actual URLs instead of leaving the manifest unchanged.

Also do not use `/actuator/startup` as a startup probe. That endpoint's name relates to startup step recording data, which does not make it a completion-status check.

## 5. Calculating the Startup Budget

A common estimation formula is:

```text
Startup phase budget ≈ failureThreshold × periodSeconds
```

If `initialDelaySeconds` is also set, include that waiting interval before probes begin. Kubernetes documentation uses the product of failure threshold and period to choose a window long enough for slow-starting applications. [Configuring startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

An illustrative measurement table for the catalog service:

| Measurement in a Production-Like Environment | Duration |
| --- | --- |
| Typical time from container start to initialization complete | 90 seconds |
| p99 of the same interval | 180 seconds |
| Notably slow run during cold start or node load | 220 seconds |
| Budget chosen for the trial rollout | About 300 seconds |

With a 5-second period, choosing `failureThreshold: 60` gives a nominal budget of `60 × 5 = 300` seconds. The remaining margin is intentional headroom, not proof that every scenario will finish within five minutes.

Fields to interpret accurately:

| Field | Meaning in This Lesson's Configuration |
| --- | --- |
| `periodSeconds: 5` | Startup check cadence |
| `timeoutSeconds: 2` | Maximum time allowed for a single check |
| `failureThreshold: 60` | Consecutive failures before startup is considered failed |
| `successThreshold: 1` | Only one success needed; startup and liveness require this value to be 1 |
| `initialDelaySeconds` | Wait time before starting checks; the example leaves it at the default 0 |

The constraints on these fields are defined in the Kubernetes API. [Probe API](https://kubernetes.io/docs/reference/kubernetes-api/core/pod-v1/).

Do not treat that product as a second-accurate stopwatch. Probe scheduling, request duration, when the container is recorded as running, and container termination time all affect actual observations. Afterward there may also be restart backoff before the next run. Do not multiply `timeoutSeconds` into the formula as `60 × 5 × 2`.

An early startup success ends the startup phase early. If the application meets the condition around second 45, it is not forced to wait out the full 300-second budget. This is what sets it apart from a very long fixed delay.

## 6. Illustrative Deployment Manifest

The following manifest targets an existing `demo` lab namespace. Replace the image with an application image that the cluster can pull. The image must contain the configuration above and the lab component from the next section.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-slow-start
  namespace: demo
spec:
  replicas: 2
  minReadySeconds: 10
  progressDeadlineSeconds: 900
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-slow-start
  template:
    metadata:
      labels:
        app: catalog-slow-start
    spec:
      containers:
        - name: app
          image: your-registry/catalog-slow-start:lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: startup-lab
            - name: DEMO_STARTUP_DELAY
              value: "120"
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 60
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-slow-start
  namespace: demo
spec:
  selector:
    app: catalog-slow-start
  ports:
    - name: http
      port: 80
      targetPort: http
```

Key choices in the manifest:

- Startup is given a longer wait budget, while steady-state liveness keeps a shorter period.
- Readiness is still declared to track traffic eligibility after the startup phase.
- The named port `http` points consistently to application port `8080`.
- No hundreds-of-seconds delay is added to liveness; startup handles the container's initial wait window.
- CPU and memory limits are starting lab values and should be measured for a real application.

`progressDeadlineSeconds` on the Deployment reports stalled rollout progress; it does not grant extra time to the startup probe and does not trigger an automatic rollback. Nor is it a hard limit on the total duration of all rollout steps. `minReadySeconds` and the rollout strategy serve a different purpose from the startup budget. [Deployment progression mechanics](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

## 7. Creating a Controlled Slow-Startup Scenario

Add the following component in a package scanned by the application. It activates only when the `startup-lab` profile is enabled:

```java
package example.catalog;

import java.util.concurrent.TimeUnit;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("startup-lab")
public class SlowStartupLab implements ApplicationRunner {

    private static final Logger log =
            LoggerFactory.getLogger(SlowStartupLab.class);

    private final long delaySeconds;

    public SlowStartupLab(
            @Value("${demo.startup.delay:120}") long delaySeconds) {
        if (delaySeconds < 0 || delaySeconds > 1800) {
            throw new IllegalArgumentException(
                    "demo.startup.delay must be between 0 and 1800 seconds");
        }
        this.delaySeconds = delaySeconds;
    }

    @Override
    public void run(ApplicationArguments args) throws InterruptedException {
        log.info("startup_lab_begin delaySeconds={}", delaySeconds);
        TimeUnit.SECONDS.sleep(delaySeconds);
        log.info("startup_lab_complete");
    }
}
```

The `demo.startup.delay` property is interpreted in seconds by this component; the `DEMO_STARTUP_DELAY` environment variable in the manifest supplies the corresponding value. `ApplicationRunner` is a callback invoked by Spring Boot when that bean is present in the application. [ApplicationRunner API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/ApplicationRunner.html).

This is a wait simulation, not a technique to speed up startup and not a simulation of CPU throttling. Do not keep this profile in real deployments.

In the lab flow:

1. Spring initializes the context and web server.
2. The runner logs `startup_lab_begin` and waits 120 seconds.
3. Liveness may already be healthy, while readiness is not yet accepting traffic.
4. The startup probe hitting `/readyz` continues to fail.
5. The runner finishes; Boot then transitions readiness to accepting traffic.
6. Startup succeeds, the remaining probes run, and the Pod advances to Ready.

The availability event publishing path in Spring Boot clearly separates the started milestone from ready. [EventPublishingRunListener source code](https://raw.githubusercontent.com/spring-projects/spring-boot/v3.5.0/spring-boot-project/spring-boot/src/main/java/org/springframework/boot/context/event/EventPublishingRunListener.java).

If you replace the sleep with a network call, set bounded timeouts and error handling. If you offload work to an asynchronous thread and let the runner return immediately, the standard ready milestone no longer proves that work has finished. In that case, add an application-managed completion signal to the probe/readiness design.

## 8. Hands-On Observation on the Lab Cluster

The commands below are practice instructions; do not run them on a production cluster. Assume you have created the `demo` namespace, packaged the application, and saved the manifest above as `catalog-slow-start.yaml` with a valid image.

### Step 1: Deploy and Observe the Container

```bash
kubectl apply -f catalog-slow-start.yaml
kubectl get pods -n demo -l app=catalog-slow-start -w
```

In another terminal:

```bash
kubectl logs -n demo -l app=catalog-slow-start -c app --prefix=true --tail=100 -f
```

Pick a Pod name from the output, then replace `<pod-name>` in the commands below:

```bash
kubectl describe pod <pod-name> -n demo
kubectl get pod <pod-name> -n demo -o jsonpath='{range .status.containerStatuses[*]}{.name}{" started="}{.started}{" ready="}{.ready}{" restarts="}{.restartCount}{"\n"}{end}'
```

Observations to compare:

| Phase | Expected Observation on Container `app` |
| --- | --- |
| Runner is waiting, startup not passed yet | `started=false`, `ready=false`; restarts do not increment just from probe failures below the threshold |
| Runner completes and startup passes | `started=true`; readiness can then pass |
| Steady-state operation | `ready=true`, no restart loops |
| Startup failures reach threshold | Events show startup failure and container termination; restarts increase after the next run |

A newly created Pod may not yet have enough status fields populated for the jsonpath command to print all values. Do not infer a failure just from a blank field before the container is created.

### Step 2: Check Endpoints Directly

Port-forward to the **selected Pod**:

```bash
kubectl port-forward pod/<pod-name> -n demo 18080:8080
```

In another terminal, call once the HTTP server can respond:

```bash
curl -i http://localhost:18080/livez
curl -i http://localhost:18080/readyz
```

In the lab, you can see liveness returning healthy before readiness does. With the default health mapping, an unready state typically returns HTTP 503, while a healthy state returns HTTP 200. Check the actual HTTP status code, not just a string in JSON.

The kubelet evaluates HTTP probes by status code and connection outcome, without interpreting the JSON `status` field by business logic. An endpoint returning HTTP 200 with `DOWN` in the body can still make the probe succeed. A redirect to a login page is likewise not a valid health signal to rely on. [HTTP probe source code](https://raw.githubusercontent.com/kubernetes/kubernetes/v1.35.0/pkg/probe/http/http.go).

Port-forwarding to a Pod is direct access and does not verify the Service's readiness filtering. Being able to reach the endpoint this way while the Pod is not Ready does not prove the Service is sending business traffic to that Pod.

Inspect the Service's EndpointSlice and wait for the rollout:

```bash
kubectl get endpointslices -n demo -l kubernetes.io/service-name=catalog-slow-start -o yaml
kubectl rollout status deployment/catalog-slow-start -n demo --timeout=15m
```

With the standard Service in the example, watch the endpoint `ready` condition. After the container becomes ready, there is still update propagation delay and the `minReadySeconds` requirement before the Deployment counts the replica as available.

### Step 3: Intentionally Exceed the Startup Budget

In the lab, change the wait time to 480 seconds while keeping the startup budget around 300 seconds:

```bash
kubectl set env deployment/catalog-slow-start -n demo DEMO_STARTUP_DELAY=480
kubectl get pods -n demo -l app=catalog-slow-start -w
```

Changing an environment variable updates the Pod template, so monitor the Pods from the new rollout. When picking a new Pod to inspect, run:

```bash
kubectl describe pod <pod-name> -n demo
kubectl logs <pod-name> -n demo -c app --previous
```

Expect startup to exhaust its budget before the runner finishes; the container is terminated and restarted per the Deployment's policy. The previous-run log confirms it entered the initialization step without reaching `startup_lab_complete`.

Because `maxUnavailable: 0`, healthy old replicas can continue serving while the new replica is not yet Ready. Do not confuse "the Service still has healthy replicas" with "the new deployment succeeded."

Restore the initial lab value:

```bash
kubectl set env deployment/catalog-slow-start -n demo DEMO_STARTUP_DELAY=120
kubectl rollout status deployment/catalog-slow-start -n demo --timeout=15m
```

Do not keep raising thresholds simply to make failure events disappear. The point of this experiment is to demonstrate that the budget suffices for a valid startup while still catching an initialization that fails to complete within the chosen limit.

### Step 4: Compare Two Startup Definitions

To understand the endpoint choice, you can run a separate lab pass changing only the startup target from `/readyz` to `/livez` in the manifest, while keeping readiness on `/readyz`.

Then startup can succeed before the runner finishes. The Pod still will not receive traffic via readiness, but the startup budget no longer bounds that runner's duration. This is the intentional difference between "the context is alive" and "all mandatory preparation steps are complete."

If the system only needs to protect context creation from an overly early liveness check, that behavior can be appropriate. If the requirement is to detect a hung mandatory runner, you need a startup signal covering the runner or a dedicated timeout mechanism.

## 9. Integration with Spring Cloud Kubernetes

A startup probe is Kubernetes configuration paired with an application-served health endpoint. The HTTP check itself does not need permissions to read ConfigMaps, Secrets, Pods, or EndpointSlices via the Kubernetes API.

However, a Spring Cloud Kubernetes application may use the API while preparing the environment or initializing beans. ConfigMap PropertySource is an example of bringing Kubernetes configuration into startup. [ConfigMap PropertySource integration](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html).

Therefore, when an application is slow or fails before the ready milestone, distinguish the root causes:

| Cause | Appropriate Remedy |
| --- | --- |
| Bean creation or bounded data loading takes longer than usual | Measure startup, optimize, or raise the budget with evidence |
| ServiceAccount lacks permission to read a mandatory config source | Fix Role/RoleBinding and scope the namespace properly |
| Mandatory ConfigMap/Secret is missing or malformed | Fix the resource and configuration validation rules |
| Kubernetes API/DNS is unreachable | Check connectivity and retry/timeout policies |
| DiscoveryClient calls the API synchronously during preparation | Evaluate whether it must block startup or can be deferred |
| Warming data via LoadBalancer to an unready service | Define bounded waits, fallbacks, or eliminate circular dependencies |
| Configuration Watcher refreshes config while container stays running | Monitor the refresh cycle and readiness; startup does not re-run automatically |

Increasing `failureThreshold` does not fix a 403 error or invalid configuration syntax. It only gives the container more time before the startup mechanism concludes it failed.

Avoid circular dependency designs such as: service A only completes startup when it can reach B, while B only completes startup when it can reach A. A larger budget cannot break that cycle.

Do not put every downstream service status into liveness. With startup pointing to `/readyz`, also review what is in the readiness group: if a shared database check is added later, a DB outage could prevent new replicas from passing startup and force restarts. In that case, separate local initialization conditions from dependency conditions or re-select the startup target.

## 10. A Startup Probe Does Not Make Startup Faster

A larger budget only changes how long Kubernetes waits. To address genuinely slow startup, record timings step by step:

```text
container starts
  → prepare environment/configuration
  → create ApplicationContext and beans
  → open web server
  → run mandatory startup tasks
  → startup probe succeeds
  → readiness succeeds
```

Measure the exact segment you care about. A `"Started ..."` log line does not always mean mandatory runners have finished. Nor should you treat the moment you ran deploy as the moment the container started running.

CPU limits can cause throttling and prolong initialization. Insufficient memory can cause OOM kills; increasing the startup budget does not prevent that mechanism. [How CPU and memory limits are enforced](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Practical questions to answer with data:

- Is initialization slow in bean creation, ORM, networking, or warm-up?
- Do slow runs coincide with node load or CPU throttling?
- Are all replicas simultaneously running a migration or loading the same large dataset?
- Is an optional step blocking the ready path?
- Do network calls have explicit timeouts, or can they wait indefinitely?
- Does memory allocated for heap, metaspace, thread stacks, and native overhead fit within limits?

A shared migration may fit better as a Job or a separate deployment step, depending on requirements. Init containers suit certain preparation steps before the application runs; standard init containers must run to completion and do not support startup/liveness/readiness probes like app containers. Do not move an unbounded wait loop into an init container and consider the problem solved. [Init container characteristics](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/).

## 11. Evidence-Based Diagnosis

| Observation | What to Check First |
| --- | --- |
| `Startup probe failed: connection refused` | Web server not open yet, wrong port, bound only to loopback, or container just exited |
| HTTP 404 | Actual path, context path, and additional-path configuration |
| HTTP 401/403 | Application security/filters or proxy blocking probes |
| Repeated HTTP 503 during initialization | Endpoint reached but health condition not yet met; correlate per-step logs |
| Probe timeout | CPU, thread pool, GC pauses, or health check doing slow I/O |
| Container exits with `OOMKilled` | Memory limits and peak usage, not just the startup threshold |
| Restarts increase without corresponding startup failure | Process crash, post-startup liveness failure, or another termination reason |
| Pod stuck in Pending or ImagePullBackOff | Scheduling/image pull; the application's startup probe is not the cause yet |
| Pod `Running` but not Ready | Startup incomplete, readiness failing, or another container/gate condition |
| Deployment reports lack of progress | Check new replicas, Events, readiness, and resources; distinguish rollout deadline from probe budget |

A single startup check failure while the endpoint is not yet open can be expected. Conclusions must rest on the sequence of events: did it finish within budget, did restarts increase, and did the new replica become available?

When reading logs, keep the Pod name, container name, and timestamps. In multi-container Pods, always identify which container a probe belongs to; never use sidecar logs to diagnose JVM state.

## 12. Self-Check Questions

1. Does the startup probe wait out the entire budget even if the application becomes healthy early?  
   **No.** A single success is enough to end the startup phase.

2. Does increasing readiness `failureThreshold` stop liveness from killing the container during initialization?  
   **No.** The two probes serve different purposes; startup is what creates the initial wait phase ahead of them.

3. Why can a startup probe targeting `/livez` pass before runners finish?  
   **Because Spring Boot's liveness and ready milestones differ.** Choose the signal according to the part of startup you want to cover.

4. With `failureThreshold=60`, `periodSeconds=5`, and `timeoutSeconds=2`, what is the nominal budget?  
   **About 300 seconds**, not 600 seconds and not an exact restart timestamp.

5. Does Configuration Watcher refreshing configuration in a running container automatically re-trigger the startup probe?  
   **Not merely from a refresh.** Only a new container run goes through a new startup phase.

6. Do you need to enable DiscoveryClient or grant Secret permissions to use an HTTP startup probe?  
   **No.** Only enable the Spring Cloud Kubernetes features the application actually needs; API permissions belong to features that use the API.

A startup probe is valuable when the completion condition is clearly defined, given a finite budget, and tuned using measured data. A proper configuration gives valid startups enough time to initialize while ensuring incomplete startups surface clearly through Events, logs, and rollout status.
