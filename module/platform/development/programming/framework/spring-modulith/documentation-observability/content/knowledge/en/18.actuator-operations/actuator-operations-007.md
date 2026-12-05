# Post-Deployment Actuator Verification

> **Chapter:** Actuator and Operations  
> **Context:** Spring Modulith publishes the application module model and provides instrumentation to observe inter-module interactions in a Spring Boot application. After each deployment, the operations team needs to verify that the process started, the instance is ready to accept traffic, the right build is running, the module graph matches expectations, and telemetry is still being exported. This lesson establishes a post-deployment verification workflow using Spring Boot Actuator.

## Learning Objectives

After this lesson, you can:

1. Distinguish global health, liveness, and readiness when checking an instance after deployment.
2. Confirm the application has started and is accepting traffic using health groups on the right port.
3. Read the `info` endpoint to verify the running build/version.
4. Check the `modulith` endpoint to verify the module graph of the newly deployed build.
5. Verify metrics, Prometheus scraping, and trace exports per pipeline.
6. Troubleshoot 404, 401, 403, 503 statuses, missing data, or delayed telemetry.
7. Build a repeatable rollout/canary checklist with clear pass/fail criteria.

## 1. Purpose of Post-Deployment Actuator Verification

A successful deployment at the platform level only indicates that a container or process was created. It does not prove the application is ready to handle requests or that Spring Modulith recognizes the right module structure.

For a modular monolith application, post-deployment verification needs to answer:

- Has the process started and is the HTTP server running?
- Can the instance accept real traffic?
- Do the running build SHA/version match the newly released artifact?
- Does Spring Modulith recognize the `orders`, `payments`, and `inventory` modules and their dependencies accurately?
- Do event metrics increment after a test operation?
- Do module entry spans appear in the tracing backend?
- Are management endpoints protected according to policy?

Spring Boot Actuator provides endpoints to collect these signals. Spring Modulith adds the `modulith` endpoint to publish module architecture. Each endpoint and telemetry system has a distinct role; an HTTP 200 from a health endpoint does not prove metrics, traces, or all business flows work.

## 2. Which Layers Should a Deployment Check?

The workflow should progress from process liveness to traffic readiness, then verify build identity, the module model, and telemetry.

```mermaid
flowchart TD
    A["Deployment creates instance"] --> B["Liveness<br/>is the process alive?"]
    B --> C["Readiness<br/>is the instance ready for traffic?"]
    C --> D["Info<br/>correct build/version?"]
    D --> E["Modulith<br/>expected module graph?"]
    E --> F["Metrics<br/>registry and scrape working?"]
    F --> G["Tracing<br/>spans reaching backend?"]
    G --> H["Security / network<br/>right permissions and port?"]
    H --> I["Bring instance into traffic"]
```

Steps can be automated in deployment pipelines, Kubernetes probes, or smoke tests. However, you must understand which signal is being checked and its limits.

| Check Layer | Endpoint / Signal | What to Verify |
| --- | --- | --- |
| Liveness | `/actuator/health/liveness` | Is the process in a live state to keep running? |
| Readiness | `/actuator/health/readiness` | Is the instance ready to accept traffic? |
| Build/release | `/actuator/info` | Correct artifact, version, commit/build metadata? |
| Module architecture | `/actuator/modulith` | Do modules and dependencies match the expected build? |
| Metrics | `/actuator/metrics`, `/actuator/prometheus` | Are meters recorded and scraped? |
| Tracing | Trace backend / Collector | Do test requests produce traces and module spans? |
| Access control | HTTP status, authentication, network policy | Can only authorized principals read management endpoints? |

## 3. Preparing Required Actuator Endpoints

### 3.1. Dependencies

If you need both the module endpoint and Spring Modulith observability:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-starter-insight'
}
```

The Insight starter bundles Application Module Actuator support, Modulith observability, and Spring Boot's core Actuator infrastructure.

If you only need the module endpoint:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-actuator'
    runtimeOnly 'org.springframework.boot:spring-boot-starter-actuator'
}
```

Examples assume dependency management/BOM selects Spring Modulith versions compatible with Spring Boot. If Prometheus scraping is needed, add the registry:

```groovy
dependencies {
    runtimeOnly 'io.micrometer:micrometer-registry-prometheus'
}
```

To export traces, add a tracing bridge and exporter matching your Boot version, such as OpenTelemetry or Brave. Having the `modulith` endpoint does not automatically mean traces are sent to a backend.

### 3.2. Expose the Right Endpoints

By default, Spring Boot exposes only `health` over HTTP and JMX. Add the endpoints to verify to the exposure list:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics,prometheus
```

This list is an example for an internal environment needing to verify these signals. Expose `prometheus` only if a Prometheus registry is present; expose `modulith` only if the Insight starter or module actuator is present.

Do not use an `include` wildcard just for testing convenience. Endpoints like `env`, `beans`, `configprops`, `heapdump`, or `loggers` can expose internal details or mutate logging state. Expose only what monitoring/deployment genuinely needs.

### 3.3. Determine the Actual URL

The default URL is typically:

```text
http://<host>:8080/actuator/<endpoint-id>
```

However, the actual URL also depends on:

- `management.server.port`.
- `management.server.address`.
- `management.endpoints.web.base-path`.
- Servlet context path or reverse proxy path.
- TLS, ingress, and network policies.

Never hard-code port 8080 in smoke tests if the application uses a separate management port.

## 4. Checking Liveness and Readiness

These two probes answer different questions.

### 4.1. Liveness: Is the Process Still Alive?

Endpoint:

```http
GET /actuator/health/liveness
```

Liveness helps the orchestrator decide whether an instance must be restarted. In Spring Boot, availability state is reflected via `LivenessStateHealthIndicator`.

An unhealthy liveness status can cause Kubernetes to restart the container. Therefore, **never place all external dependencies into liveness**. If a database or external API temporarily loses connectivity, restarting every instance adds load and can cause cascading failures.

### 4.2. Readiness: Can the Instance Accept Traffic Yet?

Endpoint:

```http
GET /actuator/health/readiness
```

Readiness indicates whether the instance should be added to the pool receiving requests. While startup tasks are still running, initialization is incomplete, or graceful shutdown is underway, readiness can refuse traffic.

Spring Boot does not automatically add every external health indicator to the readiness group. To make readiness check a dependency, explicitly decide whether that dependency is genuinely mandatory for the instance to serve requests.

For example:

- A per-instance database may belong in readiness if the instance cannot serve requests without it.
- A notification service with a fallback or circuit breaker should likely not fail readiness.
- A database shared across all instances requires careful thought: if added to readiness and the database drops, every instance could be pulled from traffic.

### 4.3. Enabling Health Probes Outside Kubernetes

In environments that do not auto-enable Kubernetes probes, you can enable them via:

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
```

In Kubernetes, Spring Boot can auto-configure liveness/readiness groups based on the environment. Inspect effective configuration rather than assuming this property alone suffices.

### 4.4. Common States

| Availability state | Meaning | Operational Action |
| --- | --- | --- |
| `LivenessState.CORRECT` | Process is considered alive | Do not restart just because readiness is not ready yet |
| `LivenessState.BROKEN` | Process is considered no longer functioning normally | Orchestrator may restart per probe policy |
| `ReadinessState.REFUSING_TRAFFIC` | Instance is not accepting traffic yet | Wait for startup/rollout or inspect readiness failures |
| `ReadinessState.ACCEPTING_TRAFFIC` | Instance can accept traffic | Can join service endpoints if other checks pass |

HTTP statuses typically map `DOWN` and `OUT_OF_SERVICE` to `503 Service Unavailable`; `UP` typically returns `200`. However, inspect the response body and actual health group status mappings rather than relying solely on an HTTP code.

## 5. Checking Health Endpoints Across the Deployment Lifecycle

### 5.1. After the Process Starts

Call global health:

```bash
curl -i http://localhost:8080/actuator/health
```

Illustrative response:

```json
{
  "status": "UP"
}
```

`UP` means configured `HealthContributor` beans collectively return a healthy status per `StatusAggregator`. It does not mean every business feature has been verified.

### 5.2. Checking Liveness

```bash
curl -i http://localhost:8080/actuator/health/liveness
```

Expected in normal operation:

```json
{
  "status": "UP"
}
```

If liveness is not `UP`, do not route traffic to the instance. Check startup logs, application availability state, and probe configuration.

### 5.3. Checking Readiness

```bash
curl -i http://localhost:8080/actuator/health/readiness
```

Expected before accepting traffic:

```json
{
  "status": "UP"
}
```

If readiness returns `503`, the instance may still be starting up or marked `REFUSING_TRAFFIC`. Never force the load balancer to send traffic simply because the process exists.

### 5.4. Enabling Health Details Safely

To view components/details:

```yaml
management:
  endpoint:
    health:
      show-details: when-authorized
      show-components: when-authorized
      roles: OPS
```

Common options:

| Value | Behavior |
| --- | --- |
| `never` | Never display details/components |
| `when-authorized` | Only users with matching roles see details |
| `always` | Shown to anyone able to call the endpoint |

The default is `never`. Never enable `always` on endpoints reachable from untrusted networks; health details can reveal database, disk, messaging, or infrastructure state.

## 6. Separate Management Port and Health Checks on the Application Port

A common configuration:

```yaml
server:
  port: 8080

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics,prometheus
```

Then:

- The business HTTP server listens on `8080`.
- The Actuator server listens on `8081`.
- `/actuator/health` on `8081` can return `UP` even when business port `8080` is unhealthy.

The two servers can use different web infrastructure, such as connectors, thread pools, or connection paths. Therefore, health checks calling only the management port do not prove the main application port can accept requests.

### 6.1. Expose Liveness/Readiness Paths on the Main Port

You can configure:

```yaml
management:
  endpoint:
    health:
      probes:
        add-additional-paths: true
```

Spring Boot can additionally expose:

```text
GET http://localhost:8080/livez
GET http://localhost:8080/readyz
```

These paths enable probing on the main server port. During deployment, verify they are actually created and called on the right port by ingress/proxies/orchestrators.

### 6.2. Custom Additional Paths

If custom paths are needed for health groups, configure `additional-path`:

```yaml
management:
  endpoint:
    health:
      group:
        liveness:
          additional-path: "server:/healthz"
        readiness:
          additional-path: "server:/ready"
```

The `server:` prefix targets the main server port; `management:` targets the management port. This is a single path segment for the health group. Verify exact syntax against your Spring Boot version.

## 7. Checking Startup and Shutdown During Rollouts

### 7.1. Startup State

During startup, states can transition through:

| Phase | Liveness | Readiness | HTTP Server |
| --- | --- | --- | --- |
| Starting | `BROKEN` | `REFUSING_TRAFFIC` | Not started yet |
| Started | `CORRECT` | `REFUSING_TRAFFIC` | Not accepting normal traffic yet |
| Ready | `CORRECT` | `ACCEPTING_TRAFFIC` | Accepting requests |

Readiness failing during startup can be expected behavior. The orchestrator should not add the instance to service endpoints until startup tasks complete.

If an application starts very slowly, consider Kubernetes `startupProbe` so kubelet does not apply the liveness failure threshold prematurely while legitimate startup is still in progress.

### 7.2. Shutdown State

When graceful shutdown is triggered:

- Readiness flips to refuse new traffic.
- The HTTP server can finish in-flight requests within the grace period.
- The application context and exporters close according to lifecycle order.

Do not treat a shutting-down instance as a liveness failure while it drains traffic normally. Verify termination grace periods, `preStop` hooks, and in-flight request durations.

## 8. Checking `info` to Confirm the Right Build

Health `UP` does not tell you which artifact an instance is running. After deployment, verify version/commit/build metadata.

Endpoint:

```http
GET /actuator/info
```

Build information can be published via `META-INF/build-info.properties`. With the Gradle Spring Boot plugin:

```groovy
springBoot {
    buildInfo()
}
```

Illustrative response:

```json
{
  "build": {
    "artifact": "shop-service",
    "name": "shop-service",
    "version": "1.8.0",
    "group": "com.example",
    "time": "2026-11-27T02:00:00Z"
  }
}
```

Actual fields depend on the build plugin and configuration. To include commit metadata, enable the Git info contributor and ensure the plugin generates `git.properties`.

### 8.1. Attaching Commit/Build Metadata

A release pipeline should publish:

- Artifact/service name.
- Version or release number.
- Build timestamp.
- Commit SHA or source revision.
- Image tag/digest if the platform injects it via a custom info contributor.

Never put secrets, environment variables, or credentials in the `info` endpoint. This endpoint displays release metadata; publish only approved metadata.

### 8.2. Verifying Every Replica

When deploying multiple replicas or performing a rolling update, never hit a load balancer address once and assume the whole cluster runs the new version. Check every pod/instance via management endpoints or service discovery:

| Instance | Expected Version | Actual Info | Result |
| --- | --- | --- | --- |
| `shop-0` | `1.8.0` | `1.8.0` | PASS |
| `shop-1` | `1.8.0` | `1.8.0` | PASS |
| `shop-2` | `1.8.0` | `1.7.9` | FAIL: old replica |

This table is illustrative. In production, use real instance identities and build metadata—never hard-code illustrative values.

## 9. Checking the Module Graph via the `modulith` Endpoint

After confirming the right build, inspect that instance's module model:

```http
GET /actuator/modulith
```

This endpoint requires:

- `spring-modulith-starter-insight`, or
- `spring-modulith-actuator` with Spring Boot Actuator.

You must also expose the `modulith` ID over HTTP/JMX as needed. Example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

### 9.1. Fields to Inspect

The JSON response may contain:

| Field | Post-Deployment Check |
| --- | --- |
| `moduleName` | Are all technical module IDs present and accurate? |
| `displayName` | Do display names match release metadata? |
| `basePackage` | Do base packages match the expected structure? |
| `parent` | Do nested modules have the right parent? |
| `nested` | Is the list of child modules complete? |
| `dependencies[].target` | Are target modules right? |
| `dependencies[].types` | Are `DEFAULT`, `USES_COMPONENT`, `EVENT_LISTENER` types reasonable? |

Condensed example:

```json
{
  "orders": {
    "basePackage": "com.example.shop.orders",
    "displayName": "Orders",
    "dependencies": [
      {
        "target": "payments",
        "types": ["USES_COMPONENT"]
      }
    ]
  },
  "inventory": {
    "basePackage": "com.example.shop.inventory",
    "displayName": "Inventory",
    "dependencies": [
      {
        "target": "orders",
        "types": ["EVENT_LISTENER"]
      }
    ]
  }
}
```

The JSON above is illustrative. Real module IDs and dependencies are determined from the application's source code, package structure, and metadata.

### 9.2. Comparing Against the Pre-Deployment Snapshot

Store module graph JSON by build version to detect changes:

1. Capture the snapshot from the baseline release.
2. Capture the snapshot from the newly deployed instance.
3. Normalize key/list ordering if required by your diff tool.
4. Diff module IDs, packages, parent/nested, and dependency types.
5. Review any newly added or removed dependency edges.

Example:

```diff
 "orders": {
   "dependencies": [
     {
       "target": "payments",
       "types": ["USES_COMPONENT"]
     },
+    {
+      "target": "inventory",
+      "types": ["USES_COMPONENT"]
+    }
   ]
 }
```

This change shows the new runtime model exposes a direct `orders → inventory` dependency. It does not by itself prove an architectural violation; compare against design requirements and CI architecture tests.

### 9.3. Actuator Does Not Replace Architecture Tests

The `modulith` endpoint exposes the module model of the running build. It does not run `ApplicationModules.verify()` on every request.

In your build pipeline, keep checks such as:

```java
@Test
void verifiesApplicationModules() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

Architecture tests catch dependency violations before release; the post-deployment endpoint confirms the model published by the running artifact. The two signals complement each other.

## 10. Checking Metrics After Deployment

Metrics confirm the registry records aggregate activity regardless of whether individual traces are sampled.

### 10.1. Listing Meters

```http
GET /actuator/metrics
```

Look for relevant meters:

- `module.events.published`.
- `module.events.published.<moduleIdentifier>.<simpleEventTypeName>`.
- HTTP server request metrics.
- JVM, process, and datasource metrics if configured in the registry.

To inspect a specific meter:

```http
GET /actuator/metrics/module.events.published
```

The response includes `measurements` and `availableTags`. Filter using actual tag values:

```http
GET /actuator/metrics/module.events.published?tag=module.identifier:orders
```

Do not assume tag values before checking `availableTags`. A counter may not exist yet if the corresponding event has never been published or meter instrumentation is inactive.

### 10.2. Running a Controlled Smoke Action

After deployment, choose a request or test flow without unintended side effects:

1. Call a test/sandbox endpoint that emits a known event.
2. Record the timestamp and a safe business correlation ID.
3. Read the counter before and after the action.
4. Verify listener/side effects via logs or business data.

An incrementing `module.events.published` counter proves the event was recorded as published; it does not prove listeners succeeded or the transaction committed.

Do not sum the aggregate counter and per-event counters as separate actions: one publication can be reflected in both meters.

### 10.3. Verifying Prometheus Scraping

If using a Prometheus registry:

```http
GET /actuator/prometheus
```

Prometheus must scrape the right:

- Instance host/target.
- Port and path.
- TLS/authentication.
- Network policy and service discovery.

An HTTP 200 response from the `prometheus` endpoint does not prove Prometheus scraped it successfully. Open Prometheus's Targets page or check `up` and `scrape_samples_scraped` to confirm from the scraper side.

Meter/tag names may be normalized according to Prometheus naming conventions. Use actual names from the endpoint rather than guessing labels by manually replacing dots.

## 11. Checking Tracing and Module Spans

Metrics and tracing are separate pipelines. A trace smoke test must trigger an actual request crossing instrumented module boundaries.

### 11.1. Confirming the Tracing Pipeline

Verify:

1. The tracing bridge/tracer is initialized.
2. The exporter endpoint and transport are correct (OTLP HTTP/gRPC or Zipkin).
3. The Collector/backend is accepting telemetry.
4. Sampling probability/parent-based sampler matches the environment.
5. Queues/exporters show no errors or drops.

A request can succeed without producing a trace due to sampling. If the sampling probability is `0.1`, not every request yields a trace.

### 11.2. Sending a Test Request

Choose a test API traversing `orders` and `payments`, or an event listener in a safe environment. Then look up the trace by service, time range, and trace ID (if logged).

Check module spans for tags such as:

```text
module.identifier
module.name
module.invocation-type
module.method
```

Exact tags depend on version and instrumentation. Use `traceId`, `spanId`, and `parentSpanId` to confirm the span tree rather than relying solely on visual row ordering in a trace UI.

### 11.3. Checking Asynchronous Listeners

If the flow includes `@ApplicationModuleListener` or `@Async`:

- Confirm the listener actually ran using logs/publication registry.
- Check the executor and context propagation.
- Expect the listener to have a separate trace if context is not propagated.
- Distinguish trace context from transaction context; post-commit listeners typically run in a separate transaction.

An absent listener span does not mean the event was not received. The listener might lack instrumentation, the span might be sampled out, context might be detached, or the exporter might fail to send.

## 12. Security and Access Scope for Management Endpoints

Actuator endpoints can expose build metadata, package/module graphs, metrics, and infrastructure health. Restrict both exposure and network/security access.

Example exposing a minimal set of endpoints:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith,metrics,prometheus
```

Principles:

- Health probes may require unauthenticated access from kubelet inside the cluster network, which does not mean all other endpoints should be public.
- `info`, `modulith`, `metrics`, and `prometheus` should sit inside a management network or require appropriate authentication.
- Health details should be `never` or `when-authorized` if they include infrastructure info.
- Use TLS/authentication when endpoints traverse a network.
- Never pass secrets in URLs or logs.
- With a custom `SecurityFilterChain`, check matchers and chain ordering so health/probe endpoints keep working per policy.

### 12.1. Distinguish Endpoint Availability from Exposure

An endpoint is reachable only when it:

1. Is permitted by the endpoint access policy.
2. Is exposed over HTTP/JMX.
3. Has the dependencies/auto-configuration needed to exist.
4. Is allowed by security/network policies.

Hence HTTP 404, 401, and 403 have distinct root causes; never fix all of them by exposing `*`.

## 13. Phased Post-Deployment Workflow

### Phase A — New Instance Created

1. Confirm the pod/container/process is running.
2. Check startup logs for configuration or bean initialization errors.
3. Wait for liveness to transition to `UP`.
4. Wait for readiness to transition to `UP` before routing traffic to the instance.
5. If readiness stays down, inspect authorized health group details and application availability state.

### Phase B — Verify Artifact

1. Call the `info` endpoint on every instance.
2. Compare version/build/commit against the newly deployed release.
3. Verify no unintended old replicas remain.
4. If an instance runs the wrong build, halt rollout or pull the instance from traffic per runbook.

### Phase C — Verify Module Architecture

1. Call the `modulith` endpoint.
2. Check technical module IDs and `basePackage`.
3. Check `parent`/`nested` if applicable.
4. Diff `dependencies[].target` and `dependencies[].types` against the release snapshot.
5. Cross-check changes against architecture tests and approved reviews.

### Phase D — Verify Metrics

1. Call the `metrics` endpoint.
2. Check that expected meters are registered.
3. Execute a safe smoke action.
4. Confirm counters/timers change as expected.
5. Confirm Prometheus target is `UP` and `scrape_samples` is nonzero when data exists.

### Phase E — Verify Traces

1. Issue a test request across a module boundary.
2. Check sampling and trace context.
3. Look up the trace in the backend after appropriate export/ingestion latency.
4. Inspect module entry spans and parent-child IDs.
5. If async listeners exist, confirm propagation and business outcomes.

### Phase F — Open Traffic and Monitor Canary

1. Bring the instance into traffic only once readiness passes and build identity matches.
2. Monitor error rates, latency, restart counts, and saturation.
3. Compare metrics of the new version against baseline.
4. Watch for unexpected changes in the module graph.
5. Inspect trace/error samples and exporter/Collector health.
6. Continue rollout or roll back according to pre-defined thresholds.

## 14. Example Smoke Test Commands

The commands below use `curl` and default local URLs. In production, substitute actual management hosts/ports/paths and add environment-appropriate authentication and TLS.

### 14.1. Quick Status Check

```bash
curl -fsS -o /dev/null -w "liveness=%{http_code}\n" \
  http://localhost:8080/actuator/health/liveness

curl -fsS -o /dev/null -w "readiness=%{http_code}\n" \
  http://localhost:8080/actuator/health/readiness
```

Expect both to return `200` once the instance operates normally. If startup is still in progress, readiness returning `503` may be valid.

### 14.2. Checking Build and Module Graph

```bash
curl -fsS http://localhost:8080/actuator/info
curl -fsS http://localhost:8080/actuator/modulith
```

Compare build version/commit and module IDs against the approved release manifest/snapshot.

### 14.3. Checking a Meter

```bash
curl -fsS http://localhost:8080/actuator/metrics
curl -fsSG \
  --data-urlencode 'tag=module.identifier:orders' \
  http://localhost:8080/actuator/metrics/module.events.published
```

The filter query works only if the meter carries tag `module.identifier` with value `orders`. Inspect `availableTags` first if a query returns nothing.

### 14.4. Checking the Prometheus Endpoint

```bash
curl -fsS http://localhost:8080/actuator/prometheus
```

Verify the output includes expected scrape meters. Then verify targets from Prometheus itself; those two checks validate opposite ends.

### 14.5. Handling Credentials

If management endpoints require Basic authentication in a test environment:

```bash
curl -u "$ACTUATOR_USER:$ACTUATOR_PASSWORD" \
  -fsS http://localhost:8080/actuator/health/readiness
```

In real pipelines, inject credentials from a secret store or CI secrets. Never hard-code passwords into committed scripts, shell history, or job logs.

## 15. Post-Deployment Troubleshooting Matrix

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Liveness `503` | Application availability state is `BROKEN`, unstable startup, or misconfigured health indicator | Check startup logs, liveness contributors, and probe thresholds |
| Liveness `200`, readiness `503` | Instance is alive but not ready for traffic yet | Wait for startup tasks; check readiness contributors and rollout timing |
| Readiness `200` yet business requests fail | Probe uses a different port/web infrastructure, or readiness omits a needed dependency | Check main port, additional paths, and business smoke tests |
| Management health `200`, main port rejects requests | Management server uses a separate port and health checks only management context | Expose health additional paths on the server port or probe main endpoint |
| `info` lacks build metadata | `build-info.properties` not generated or info contributor disabled | Configure build plugin and inspect artifact contents |
| One replica runs an older version | Rolling update incomplete, service discovery still holds old pod | Inspect each instance and rollout status |
| `modulith` returns `404` | Missing dependency, endpoint not exposed, or wrong base path/port | Check starter/actuator, `include`, and Actuator root links |
| Module graph misses a module | Incorrect package discovery/metadata or production customization missing | Check module packages and custom detection in production sources |
| Dependency graph differs from snapshot | Source/package/module metadata changed or wrong artifact deployed | Diff JSON, verify release manifest and architecture tests |
| `metrics` lacks expected meter | Meter not yet created, no matching activity yet, or missing registry/instrumentation | Trigger smoke action and inspect registry/available meters |
| `prometheus` returns `404` | Missing Prometheus registry or `prometheus` not exposed | Add `micrometer-registry-prometheus` and expose endpoint |
| Prometheus target `DOWN` while endpoint responds to `curl` | Prometheus cannot route, or auth/TLS/path/port mismatch | Check scrape config, service discovery, and network policy |
| Event counter rises yet listener never completes | Publication metric does not measure consumer success | Check listener logs, publication registry, and business state |
| No trace appears | Sampling, instrumentation, propagation, exporter, or backend | Check each layer; don't just raise sampling probability |
| Trace has HTTP span but lacks module span | Call site not instrumented or span filtered/dropped | Check Spring bean/proxy, module API, and trace pipeline |
| HTTP `401` | Missing or invalid authentication | Check credentials and auth mechanism |
| HTTP `403` | Authenticated but missing role/authority or blocked by access policy | Check `SecurityFilterChain` and endpoint access |
| HTTP `404` | Endpoint absent, unavailable, or wrong URL | Check dependencies, exposure, base path, and port |
| Health details hidden | `show-details=never` or caller unauthorized | Often correct security behavior; use proper operations role |

## 16. Pass/Fail Criteria for a Rollout

Document criteria before deployment to avoid subjective decisions:

| Item | PASS When | FAIL When |
| --- | --- | --- |
| Process | Container/process stable, no crash loop | Repeated restarts or startup failure |
| Liveness | Health group returns healthy status | `BROKEN` or consecutive probe failures |
| Readiness | Instance accepts traffic after startup | Continues refusing traffic past expected duration |
| Build identity | Every replica allowed to take traffic runs the target release | Any replica runs the wrong version/commit |
| Module model | Module IDs/dependencies match snapshot or approved diff | Unplanned module or dependency changes |
| Metrics | Registry contains expected meters; scraper receives samples | Missing meters or target errors after smoke activity |
| Tracing | Smoke test trace found within sampling policy | Traces lost beyond expected rate/conditions and exporter/backend errors occur |
| Security | Management endpoints reachable only by authorized principals/networks | Internal endpoints public or health details leaked |
| Runtime | Error rate, latency, and saturation within agreed thresholds | Exceeds canary/rollback thresholds |

Some items require explicit test conditions. For example, metrics do not increment without matching events; absent traces may be expected if sampling dropped the trace. Never mark a check FAIL simply for empty data before generating activity or accounting for sampling.

## 17. Self-Check Exercises

**Question 1.** An instance has liveness `UP` but readiness `REFUSING_TRAFFIC`. Should it be added to the load balancer? Why?

**Question 2.** The management server runs on port 8081 and the business server runs on 8080. Health on 8081 returns `UP`, yet requests on 8080 fail. What additional check is needed?

**Question 3.** The `info` endpoint returns an old version on one replica during a rolling update. Can you conclude the rollout is complete?

**Question 4.** The `modulith` endpoint shows `inventory → orders` with `EVENT_LISTENER`. Does this prove the listener ran during the latest request?

**Question 5.** The event counter increases, yet no trace appears. List possibilities to investigate.

**Question 6.** The `prometheus` endpoint returns HTTP 200. Is that enough to prove Prometheus scraped successfully?

**Question 7.** Why should a database health indicator not be placed in the liveness group by default?

**Question 8.** The `modulith` endpoint returns `403`. What should you distinguish before changing exposure?

### Suggested Answers

1. Not yet. Liveness only says the process is alive; readiness is refusing traffic, so wait for startup or resolve the readiness failure.
2. Check liveness/readiness additional paths on the main server port (`/livez`, `/readyz`) or call a business smoke endpoint on 8080; a separate management port uses different web infrastructure.
3. No. Inspect every replica and rollout status; one instance is still running the old artifact.
4. No. The module graph represents static dependencies; runtime listener execution must be verified via logs, traces, the publication registry, or business outcomes.
5. Trace sampled out, module span uninstrumented, broken context propagation, exporter/Collector/backend failure, or wrong query.
6. No. It only proves the endpoint serves data; verify the target on Prometheus and confirm scraped samples.
7. Because an external database can fail while the process stays healthy; mass-restarting instances can trigger cascading failures.
8. `403` usually means authentication succeeded but permission/access policy denied access; exposure, security, and endpoint availability are separate layers.

## 18. Post-Deployment Checklist

- [ ] Instance/process started and startup logs show no critical errors.
- [ ] Liveness reaches a healthy status.
- [ ] Readiness reaches `ACCEPTING_TRAFFIC` before receiving traffic.
- [ ] If using a separate management port, health probes also check the main server port.
- [ ] `info` endpoint reflects the right version/build/commit.
- [ ] Every replica receiving traffic runs the right artifact.
- [ ] `modulith` endpoint returns the module graph matching the release snapshot.
- [ ] `DEFAULT`, `USES_COMPONENT`, and `EVENT_LISTENER` dependency types reviewed when changed.
- [ ] `metrics` endpoint contains expected meters after the smoke action.
- [ ] Prometheus target is `UP` and scrape samples are recorded.
- [ ] Trace smoke test verified against sampling policy and exporter status.
- [ ] Async listener/context propagation checked if flows are asynchronous.
- [ ] Management endpoints are not over-exposed and are protected by network/authentication.
- [ ] Canary metrics/error rate/latency remain within acceptable thresholds.
- [ ] Rollout continuation or rollback decision made against pre-defined criteria.

## 19. Key Takeaways

Post-deployment Actuator verification should follow the sequence: **liveness → readiness → build identity → module graph → metrics → traces → security and runtime behavior**. Liveness checks whether the process is alive; readiness checks whether the instance can accept traffic; `info` confirms the build; `modulith` confirms the module model of the running artifact.

Metrics and traces are distinct pipelines: an incrementing event counter does not prove listener completion, while a missing trace may stem from sampling or export. When the management port is separated from the business port, health on the management port is insufficient to prove the main application accepts requests. Combine health probes, build metadata, the module graph, telemetry, and business smoke tests for evidence-based rollout decisions.

### References

- [Spring Boot 3.5 — Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html): health groups, liveness/readiness, management port, endpoint exposure, and security.
- [Spring Boot — Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): endpoint availability, health, info, metrics, and Prometheus.
- [Spring Boot — Production-ready Features](https://docs.spring.io/spring-boot/reference/actuator/index.html): Actuator production-ready operational capabilities.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Insight starter, Application Module Actuator, module spans, and event metrics.
- [Spring Boot — Build Information](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): build info contributor and `META-INF/build-info.properties`.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): probe lifecycle, `startupProbe`, and restart/stop behavior.
