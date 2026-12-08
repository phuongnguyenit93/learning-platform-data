# Designing Health Endpoints and Java Rollback Strategies

> **Chapter:** Java Deployment and Optimization  
> **Scope:** Java/Spring Boot applications deployed on Alibaba Cloud via ECS and Application Load Balancer (ALB), or containerized on Container Service for Kubernetes (ACK). Examples use the hypothetical `orders-api` service; parameters must be tested against real load, startup times, and architecture.

A Java release can start up successfully yet still fail to accept connections, finish loading data, or safely serve transactions. Conversely, a new release may pass health checks while elevating business error rates after receiving traffic. Therefore, **health endpoint design** must go hand in hand with a **release, monitoring, and rollback strategy**. Within Alibaba Cloud, the three layers that must coordinate are the Spring Boot application, the orchestrator/host group, and the load balancer.

## 1. Objectives and Real-World Scenario

After this lesson, learners can:

1. Distinguish `liveness`, `readiness`, `startup`, and synthetic business checks; select the right signal for Kubernetes and load balancers.
2. Configure Spring Boot Actuator to return appropriate HTTP status codes, restrict information exposure, and cooperate with graceful shutdown.
3. Configure ACK rolling updates with probes, unavailable replica bounds, progress checks, and ALB integration.
4. Define rollout halt conditions, perform application rollbacks, and know when rolling back the application alone is insufficient.
5. Write a runbook backed by evidence from metrics, logs, backend status, and post-rollback verification.

**Example context:** `orders-api` runs Java 21 and Spring Boot with 3 replicas in ACK, uses a VPC-hosted database, and receives requests through ALB. Release `1.4.2` adds an order-placement API. During deployment, the JVM needs time to start and warm caches; after deployment, a SQL query bug could cause the API to return HTTP 500 even while the process remains alive. The system must prevent traffic from reaching unready Pods while providing a fast way to restore `1.4.1`.

## 2. Health Endpoint Contract

Do not use a single endpoint to answer every question about system health. Each probe serves a distinct operational decision:

| Signal Type | Question Answered | Action on Failure | Should It Depend on External DB/APIs? |
| --- | --- | --- | --- |
| **Liveness** | Is the process healthy enough to keep running? | Kubelet may restart the container | **No.** A shared DB outage should not restart all replicas |
| **Readiness** | Is this replica eligible to receive new requests? | Removes the replica from Service ready endpoints | Only if that dependency strictly determines *this replica's* ability to serve |
| **Startup** | Has the application completed initial startup? | Holds off liveness/readiness; restarts if threshold exceeded | Should not execute heavy business checks |
| **Synthetic/business check** | Are ordering, login, or core flows working properly? | Alerts, halts rollout expansion, or triggers incident response | Yes, covering critical flows; runs outside the liveness path |

Distinguish these two scenarios:

- **Shared DB loses connectivity:** If liveness queries the DB, all Pods may restart simultaneously, which cannot fix the DB. If readiness also marks all Pods unready, the Service may lose all backends. Choose behavior based on failover design, error handling, and how critical the DB is to all endpoints.
- **One replica has not finished loading local config:** Readiness should return a temporary failure so that replica stays out of traffic while old replicas continue serving. Once loading finishes, readiness flips to healthy.

### HTTP Conventions

For HTTP probes, keep paths short, stable, and low-cost:

| Example Endpoint | Healthy Result | Unhealthy Result | Primary Caller |
| --- | --- | --- | --- |
| `GET /livez` | `200` with status `UP` | `503`, e.g., status `DOWN` | Kubelet liveness/startup |
| `GET /readyz` | `200` with status `UP` | `503`, e.g., `OUT_OF_SERVICE` | Kubelet readiness, backend health check if suitable |
| `GET /actuator/health` | Aggregate status per custom policy | Varies by `HealthIndicator` | Authorized admin/observability tools |

Standard Spring Boot Actuator maps `DOWN` and `OUT_OF_SERVICE` to HTTP 503, and `UP` to HTTP 200. Health endpoints must **not** return 200 in all cases with only `"healthy": false` in the body, because many checkers rely on HTTP status codes.

The technical contract should be documented explicitly: path, port, timeout, failure threshold, HTTP status semantics, detail verbosity, authorized callers, and escalation ownership. A check request must complete faster than the probe timeout. Avoid running large queries, partner API calls, or side-effecting work every few seconds.

## 3. Spring Boot Actuator Implementation

### 3.1. Dependency and Configuration

Maven example relying on the Spring Boot project's dependency management:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

In `application.yml`:

~~~yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s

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
~~~

Meaning of properties:

- `management.endpoint.health.probes.enabled=true` explicitly enables the liveness and readiness groups even when testing outside Kubernetes. Spring Boot can auto-enable probes when it detects a Kubernetes environment.
- `add-additional-paths=true` exposes `/livez` and `/readyz` directly on the **main web port**. If a separate management port is configured, probing the main port catches cases where the management port responds while the application HTTP server cannot serve requests.
- `show-details=never` prevents probe responses from leaking internal infrastructure components. For deeper diagnostics, use authenticated and authorized observability tools.
- `server.shutdown=graceful` paired with a shutdown phase timeout lets the application finish in-flight requests upon receiving a stop signal. Kubernetes and load balancer timeouts must align accordingly.

Example response when ready:

~~~http
GET /readyz HTTP/1.1
Host: localhost:8080

HTTP/1.1 200 OK
Content-Type: application/vnd.spring-boot.actuator.v3+json

{"status":"UP"}
~~~

When Spring Boot reports refusing traffic, readiness may respond:

~~~http
HTTP/1.1 503 Service Unavailable

{"status":"OUT_OF_SERVICE"}
~~~

`ApplicationAvailability` in Spring Boot manages liveness/readiness across the application lifecycle. During startup, readiness refuses traffic; once ready, it transitions to `ACCEPTING_TRAFFIC`. During graceful shutdown, it shifts back to refusing traffic before exiting. There is no need to write a static controller returning HTTP 200.

### 3.2. Selecting `HealthIndicator`s for Readiness

By default, the liveness/readiness probe groups **do not include all DB, Redis, or external API checks**. This is intentional to prevent shared outages from cascading into restart storms or removing all Pods from a Service.

If a specific component is strictly required for a replica to serve, you can add its `HealthIndicator` to readiness:

~~~yaml
# Optional example only: evaluate impact before applying.
management:
  endpoint:
    health:
      group:
        readiness:
          include: "readinessState,db"
~~~

This configuration can cause readiness to fail when the DB errors. For a DB shared across all replicas, weigh degraded serving capabilities, circuit breakers, fallbacks, and the impact of all Pods turning `NotReady` simultaneously. **Never add `db` to liveness.**

For event-processing or queue-consumer services, an active HTTP server does not guarantee workers are still consuming messages. Track queue lag, error counts, and processing progress; promote them to health signals only when clear, effective recovery actions exist. Avoid turning fluctuating business metrics into infinite restart loops.

### 3.3. Local Testing

Start the application and verify HTTP codes with:

~~~bash
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz
curl -i http://localhost:8080/actuator/health/liveness
curl -i http://localhost:8080/actuator/health/readiness
~~~

In integration testing, exercise **starting**, **ready**, **stopping**, and **loss of a readiness-configured dependency**. Verify HTTP status codes, response times, and router behavior. An endpoint returning 200 quickly does not replace real order placement tests or simulated load.

## 4. Integrating with ACK and Kubernetes

### 4.1. Deployment Example with Rolling Update

This manifest illustrates an Alibaba Cloud ACK Deployment; registry names, namespaces, resource limits, and timeouts are example values:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: prod
spec:
  replicas: 3
  revisionHistoryLimit: 10
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders-api
          image: registry.cn-hangzhou.aliyuncs.com/example/orders-api:1.4.2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
~~~

Analysis of the decisions:

1. **Startup:** checks every 5 seconds up to 36 failures, giving roughly a 180-second startup window. Until the startup probe succeeds, Kubernetes does not run liveness/readiness probes. Actual values should derive from startup time distributions under load and JVM settings.
2. **Readiness:** two consecutive failures mark the Pod unready; two consecutive successes are required before it is considered ready again. Choose stable thresholds to prevent flapping.
3. **Liveness:** three consecutive failures can trigger a restart. Do not use liveness to fix DB or external system failures.
4. **Rolling update:** `maxUnavailable: 0` preserves the target count of ready replicas; `maxSurge: 1` allows one extra Pod during replacement. This requires cluster capacity for the extra Pod; this setting alone does not guarantee zero downtime.
5. **Min-ready and history:** `minReadySeconds` requires a Pod to remain ready for a minimum duration before counting as `Available`; `revisionHistoryLimit` retains old ReplicaSets for rollback.
6. **Shutdown:** `terminationGracePeriodSeconds: 45` must accommodate the 30-second graceful shutdown plus headroom to stop receiving traffic. For long requests, test connection draining and backend synchronization timing separately.

Typical traffic path:

~~~mermaid
flowchart LR
    A["Client"] --> B["Alibaba Cloud ALB"]
    B --> C["Ingress / Service on ACK"]
    C --> D["orders-api Pod A"]
    C --> E["orders-api Pod B"]
    C --> F["orders-api Pod C"]
    K["kubelet"] -- "startup/liveness/readiness" --> D
    K -- "probes" --> E
    K -- "probes" --> F
~~~

**Stages during the `1.4.1 → 1.4.2` update:**

- Scheduler creates new `1.4.2` Pods. `startupProbe` allows the JVM to initialize; `readinessProbe` keeps the Pod out of the request path until eligible.
- Once the new Pod stabilizes, the Deployment gradually terminates old Pods. Old Pods must stop accepting new requests and finish in-flight ones.
- The rollout proceeds until all desired replicas run `1.4.2` or the controller marks progress stalled. `progressDeadlineSeconds` **only reports a stalled rollout**; Kubernetes Deployments do **not automatically roll back** when the deadline passes.

Verification commands in the assumed namespace:

~~~bash
kubectl -n prod get deployment orders-api
kubectl -n prod get pods -l app=orders-api -o wide
kubectl -n prod describe deployment orders-api
kubectl -n prod rollout status deployment/orders-api --timeout=15m
kubectl -n prod rollout history deployment/orders-api
~~~

If readiness fails, inspect Pod events, startup duration, application logs, and probe port/path before altering thresholds. If `maxUnavailable: 0` stalls a rollout due to inability to schedule a new Pod, resolve capacity/quota issues rather than forcing unready Pods into traffic.

### 4.2. ALB Health Checks Differ from Kubernetes Readiness

ACK `Service` relies on Pod `Ready` status to manage EndpointSlices. ALB runs **separate** health checks against backends in its server group, so there may be a delay between a Pod becoming `Ready` and ALB registering and confirming it healthy.

When using the **ALB Ingress Controller** and customizing HTTP checks, consult the annotations matching your controller version; for example:

~~~yaml
metadata:
  annotations:
    alb.ingress.kubernetes.io/healthcheck-enabled: "true"
    alb.ingress.kubernetes.io/healthcheck-path: "/readyz"
    alb.ingress.kubernetes.io/healthcheck-protocol: "HTTP"
    alb.ingress.kubernetes.io/healthcheck-method: "GET"
    alb.ingress.kubernetes.io/healthcheck-httpcode: "http_2xx"
~~~

This is only the `metadata.annotations` section of an Ingress resource, not a complete Ingress manifest. Verify how the controller creates backends and configures the actual ALB. The HTTP path, backend port, network policies, and status code range must align; never treat `5xx` codes as healthy.

For ACK using ALB Ingress or `Service type=LoadBalancer`, consider **readiness gates** per your controller's documentation and version: they synchronize Pod readiness with load balancer backend registration and health confirmation. Do not assume Kubernetes `readinessProbe` covers ALB update propagation time. Additionally, configure **connection draining** and test long-lived connections to avoid dropping active requests.

Note: Some ALB configurations support falling back to forwarding traffic when all backends are marked unhealthy (*fail-open*). Therefore, never rely solely on ALB status as proof that no users are receiving traffic.

### 4.3. Deploying Java on ECS Instead of ACK

With ECS instances running JARs or containers behind ALB, there is no Kubernetes readiness to remove replicas from a Service automatically. You must:

1. Point the backend server group's HTTP health check to an endpoint representing serving readiness (such as `/readyz`) on the application's actual port.
2. Start the new version on a separate instance group or target group, wait for new backends to become healthy before shifting traffic weights.
3. To roll back, shift traffic back to the verified healthy old backend group while enabling connection draining for active requests.
4. Keep releases/machine images/launch templates and configurations uniquely identified so the old version can be rebuilt if needed.

Exact names and procedures for health checks, backend groups, and traffic shifting depend on the ALB/SLB type, ECS deployment model, and CI/CD tooling. For serverless or managed app platforms like SAE, map these same principles onto the platform's supported deployment and rollback mechanisms.

## 5. Reversible Release Strategy

Rollback means **returning traffic and system behavior to a known stable state**. To execute it quickly, prepare before releasing.

### 5.1. Recording Release Provenance

Every release should be tied to:

- **Immutable artifact:** image digest or checksummed JAR; use unique release tags, never rely on `latest` for rollbacks.
- **Corresponding configuration:** environment variables, ConfigMaps, Secret references, flags, JVM/CPU/memory sizing, resource quotas.
- **Schema and dependencies:** DB version, message contracts, cache formats, event schemas, and backward compatibility with the prior release.
- **Traffic and signals:** deployment revision, deploy timestamp, operator, p95/p99, HTTP 5xx rate, request rate, saturation, and business tests.
- **Reversal path:** exact command/target version, acceptance criteria, observation window, and authorized approvers when required by operations.

Use Alibaba Cloud Container Registry (ACR) or an appropriate artifact repository to retain releases long enough under retention policies. In Kubernetes, `kubectl rollout undo` can revert only if the old ReplicaSet revision still exists and its image can still be pulled.

### 5.2. Choosing a Release Technique

| Technique | How It Works | Strengths | Risks / Requirements |
| --- | --- | --- | --- |
| Rolling update | Gradually replaces Pods within the same Deployment | Easy on ACK, suited for compatible changes | Mixed old/new traffic; rollback depends on revision history and startup time |
| Blue/green | Runs two groups in parallel, switches backend routing | Fast switch back to the old group | Double capacity cost; requires state/schema compatibility |
| Canary | Shifts a small fraction of traffic to the new version, scaling up when criteria pass | Limits blast radius, measures real quality | Requires traffic splitting and per-version metrics; plain rolling update is not fixed-percentage canary |

In environments with many dependencies or high-risk behavioral changes, prefer canary or blue/green with post-traffic quality checks. For small, verified-compatible changes, rolling updates with gating remain a reasonable starting point.

### 5.3. Setting Continue, Halt, and Rollback Conditions

**Illustrative** thresholds below; calibrate against baselines, SLOs, and statistically sufficient request volume:

| Signal Within 5–10 Minutes Post-Release | Suggested Decision |
| --- | --- |
| Rollout stalls, Pods in `CrashLoopBackOff`, or no new replicas become ready | Halt promotion, investigate startup/probes; roll back if caused by the release |
| HTTP 5xx rises above 2% for 5 minutes, clearly higher than the old version | Block traffic expansion, compare per-version metrics, roll back if attributed to the new version |
| p95 continuously breaches SLO or checkout/order errors exceed business thresholds | Freeze release, inspect tracing and synthetic transactions, roll back if caused by the new release |
| DB or ALB errors occur simultaneously on both old and new versions | Mitigate shared outage first; rolling back the app may not resolve it |
| App is healthy, yet schema/migration broke data compatibility | Do not blindly roll back; execute the prepared compatibility/data recovery plan |

**Do not use HTTP `/livez` = 200 as release acceptance criteria.** It only proves the process passes liveness. Release quality requires evidence from readiness, real user metrics, business checks, and data flows.

## 6. ACK Rollback Runbook

Assume `1.4.2` was just released, a code regression was confirmed, and `1.4.1` is the latest known-good version.

**Step 1 – Freeze promotion** in CI/CD or GitOps and record the release, timestamp, and user impact. If manifests sync automatically (GitOps/Helm), revert at the configuration source so controllers do not immediately re-deploy `1.4.2`.

**Step 2 – Gather evidence before changing state:**

~~~bash
kubectl -n prod rollout history deployment/orders-api
kubectl -n prod describe deployment orders-api
kubectl -n prod get pods -l app=orders-api -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
kubectl -n prod logs deployment/orders-api --tail=100
~~~

Cross-check dashboards for 5xx errors, latency, request rate, ALB backend status, `/readyz` results, and logs since the release timestamp. Separate errors isolated to new-version Pods from cluster-wide infrastructure issues.

**Step 3 – Revert to a verified revision** (when the Deployment is managed directly by Kubernetes without GitOps/Helm overwriting it):

~~~bash
# List revisions; identify the stable revision.
kubectl -n prod rollout history deployment/orders-api

# Revert to the immediately preceding revision:
kubectl -n prod rollout undo deployment/orders-api

# Or target a specific verified revision:
kubectl -n prod rollout undo deployment/orders-api --to-revision=12

# Wait for recovery rollout to complete:
kubectl -n prod rollout status deployment/orders-api --timeout=15m
~~~

`--to-revision=12` is only an example; read the actual revision from the live cluster. `undo` restores the prior Pod template, **not** ConfigMap, Secret, DB schema, or external infrastructure changes. For Helm-managed releases, inspect `helm history` and use `helm rollback` with the **Helm** revision; for GitOps, revert the change in the configuration repository per organizational procedure.

**Step 4 – Verify after rollback:** required replicas are `Ready/Available`; ALB backends receive stable traffic; order placement and retrieval smoke tests pass; error rates and latency return to baseline; no growing backlog or data errors. Monitor for the designated observation window even after `rollout status` reports success.

**Step 5 – Lock down the defect and document:** record release ID, before/after revisions, trigger, metrics, preliminary root cause, and preventive actions. Block the pipeline from redeploying the defective artifact until fixed.

### Cases Requiring Different Handling

- **Incompatible DB changes:** The old version may fail to read the post-migration schema. Use *expand–migrate–contract*: ship a compatible schema first, run both versions against it, migrate data, and drop old structures only after the rollback window closes. Distinguish application rollback from data recovery via backup/PITR.
- **Message/event schema changes:** Old consumers must understand new events or use schema versioning; inspect queues and in-flight messages before reverting.
- **Config/Secret errors:** Fix the configuration source; if a Secret was rotated or RAM/VPC permissions changed, rolling back the image will not restore the environment.
- **Multiple consecutive deployments:** Before running undo, read the history and verify the target revision. Reverting "one step back" might land on another broken release.
- **Insufficient capacity or deleted old image:** Rollback can still fail. Maintain capacity headroom to spin up replacement replicas and retain required images/JARs.

## 7. Observing and Protecting Endpoints in Production

Health probes, monitoring, and rollbacks rely on complementary data:

| Layer | What to Monitor | Suggested Tools / Collection |
| --- | --- | --- |
| Application | HTTP 4xx/5xx, p95/p99 latency, JVM heap/GC, thread pools, JDBC pools, business errors | Spring Boot metrics, OpenTelemetry, logs, and tracing |
| ACK orchestration | Desired/updated/ready/available replicas, restart count, startup/readiness failures, Deployment conditions | `kubectl`, ACK monitoring dashboards |
| Network & load balancing | Healthy backend count, ALB 5xx, connection errors, drain time, target registration delay | Alibaba Cloud ALB metrics/logs |
| Data & dependencies | DB CPU/connections/latency, queue lag, timeouts, circuit breakers | RDS/DB, queue, and dependency observability tools |
| Release | Digest, revision, timestamp, deployer/tool, canary status | CI/CD, change logs, and version comparison dashboards |

Security principles:

- Expose only the health paths actually needed by kubelet/ALB; enforce network and access controls. For other management endpoints, require authentication/authorization; never expose `/env`, `/configprops`, or sensitive data publicly.
- Health responses must not contain DB credentials, internal URLs, Secret names, or stack traces. Log detailed errors in secured channels rather than in endpoint bodies.
- Separate read-only metrics permissions from rollback execution permissions. Execution accounts need least-privilege access to relevant namespaces, registries, ALB, and pipelines.
- Set probe timeouts and intervals reasonably so health endpoints do not become a new load source. Never create or delete real data inside liveness checks.
- Factor standby capacity, registry retention, and monitoring costs into planning; retain headroom for `maxSurge`/blue-green during incidents.

## 8. Hands-On Exercise with Acceptance Criteria

**Requirement:** set up a sample `orders-api` with Actuator in an ACK test environment or equivalent Kubernetes cluster. Simulate a 60–90 second startup time; perform a rolling update from `1.4.1` to `1.4.2`, then simulate an application bug that appears only when handling requests. Without ACK, run the app/Kubernetes portion locally and design the ALB portion on paper.

1. Enable `/livez` and `/readyz`, verify HTTP 200 when ready; observe readiness during startup and graceful shutdown.
2. Use 3 replicas, `maxSurge: 1`, `maxUnavailable: 0`; track `Ready` Pod counts over time and verify sufficient cluster resources for new Pods.
3. Configure ALB backend health checks or simulate slow backend registration; verify whether Pod readiness alone prevents dropped requests.
4. Inject a simulated error (e.g., API returning HTTP 500 for a percentage of requests) into the new release. Observe that liveness may still return 200 while synthetic checks and metrics flag errors.
5. Trigger rollback per the runbook, verify the revision returns to the intended artifact, smoke tests pass, and metrics recover.
6. Draft a plan for a DB migration compatible with both releases; identify conditions under which rollback is or is not safe.

**Acceptance criteria:**

- Health endpoints return accurate HTTP codes for each state, respond quickly, and disclose no internal details.
- Unready Pods receive no traffic; old releases maintain serving capacity during rolling updates within planned headroom.
- Independent metrics beyond health checks detect regressions in new releases.
- Rollback restores the intended version and business functionality is verified post-recovery.
- The runbook explicitly covers database/config/traffic handling and release ownership rather than assuming `rollout undo` reverts everything.

## 9. References

- [Spring Boot Reference – Actuator Endpoints and Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): health groups, readiness/liveness, availability states, additional paths, and dependency check caveats.
- [Kubernetes – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate, progress deadlines, ReplicaSet history, and rollout condition limits.
- [Kubernetes – Update a Deployment Without Downtime](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/): monitoring rollouts, inspecting revisions, and using `kubectl rollout undo`.
- [Alibaba Cloud ACK – Achieve Zero-Downtime Rolling Updates with Graceful Shutdown](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/achieve-zero-downtime-rolling-deployments): readiness gates, Pod lifecycle, preStop/graceful shutdown, and connection draining.
- [Alibaba Cloud ACK – ALB Ingress Configuration](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/alb-ingress-configuration-dictionary): ALB Ingress health check annotations.
- [Alibaba Cloud – ALB Health Checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): backend health evaluation mechanisms and routing notes.
