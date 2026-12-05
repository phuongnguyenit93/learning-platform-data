# Measuring Configuration Load Time and Change Detection

In the **Observability** chapter of the **SPRING_CLOUD_KUBERNETES** module, measuring configuration needs to answer two questions: how long it takes an application to acquire its required configuration at startup, and how long it takes a change to travel from Kubernetes to the application's actual behavior.

A log line saying "ConfigMap change detected" does not answer the second question. Beyond it, there may still be steps to locate instances, send notifications, re-read the source, update the Environment, and recreate beans. This lesson defines distinct measurement checkpoints so you can pinpoint the exact stage that is slow or broken.

## 1. Objectives and Example Scope

After this lesson, you will be able to:

- Distinguish between configuration source load time, startup time, and change-application latency.
- Place timers and measurement endpoints appropriately for each stage.
- Use Micrometer Timers, structured logs, and published revisions to link evidence.
- Verify effective configuration per Pod instead of observing only the API server or health endpoints.
- Detect missed updates, RBAC errors, notification dispatch failures, and stale data conditions.
- Choose the appropriate observability level for API-based config, mounted files, or deployment-immutable configuration.

Examples reference **Spring Boot 3.5.x** and **Spring Cloud Kubernetes 3.3.x** within a compatible version set managed through the Spring Cloud BOM. Do not treat logger names, custom metrics, or illustrative parameters in this lesson as universal defaults across every version.

The lab assumes a JVM application named `orders`, namespace `config-lab`, ConfigMap `orders`, and a deployed Configuration Watcher. The application includes Spring Web, Actuator, Spring Cloud Context, and **one** Kubernetes config starter matching the chosen client. Both Watcher and application have the required permissions and network paths. There is no need to add `DiscoveryClient` or LoadBalancer to business code solely to measure configuration; Watcher uses discovery via its own mechanism.

## 2. Define Checkpoints Before Naming Metrics

### 2.1. Initial Load

Distinguish between:

| Measurement Interval | Start | End | May Include |
| --- | --- | --- | --- |
| Reading a single source | Right before calling the source | Source data received or operation ends in error | Network, authentication, API, file read |
| Logical config loading | Start of the loading process | Required sources combined and processed | Multiple reads, parsing, retries, merging |
| Application readiness | Start of the chosen startup lifecycle | Application signals readiness | Configuration, beans, connections, runners, and other init |
| External serving readiness | Start of the chosen deployment or startup | Representative external request succeeds | Image pull, scheduling, startup, probes, routing |

`application.ready.time` is not the isolated time spent reading a ConfigMap. Nor is the duration of a single HTTP GET to the API server the total configuration load time if retries or multiple sources sit above it.

If sources are read in parallel, total process duration is not the sum of individual read durations. If startup steps have parent/child relationships, adding parent and child steps together double-counts time.

### 2.2. A Runtime Change

Define checkpoints for an update test:

```mermaid
sequenceDiagram
    participant Test as Verifier
    participant API as API server
    participant Watcher as Configuration Watcher
    participant App as Application
    participant Bean as Business Bean

    Test->>API: t0: send revision update
    API-->>Test: t1: return update success
    API-->>Watcher: t2: Watcher observes change
    Watcher->>App: t3: send refresh notification
    App->>API: re-read source if using API
    App->>App: update source and Environment
    App->>Bean: t4: recreate/update active state
    Test->>App: invoke verification behavior
    App-->>Test: t5: return expected revision and result
```

The diagram depicts an illustrative path. With volumes, the application reads files updated by the kubelet. With Spring Cloud Bus, broker and consumer stages are added. Some operations can overlap, so checkpoints do not form a strictly sequential chain across all systems.

Durations should have clear definitions:

- **Change observation latency:** from the chosen update milestone to when Watcher observes the change.
- **Notification time:** from send start to receiving a result or timeout.
- **Re-read time:** around the actual source-read operation.
- **Apply time:** around turning valid data into new business state.
- **Verified latency:** from right before sending the update to when the verifier receives the expected response.

Choosing `t0` right before sending the update request includes API write time. Do not label that value "pure watch propagation time."

`t1` is only when the client receives the response, not the exact timestamp the data was persisted. Watcher may receive the event before the update response reaches the client; therefore `t2 - t1` is not always positive even with synchronized clocks.

## 3. Configuration Delivery Mechanism Determines the Path to Measure

| Mechanism | On Initial Load | On Change | Easy-to-Mismeasure Trap |
| --- | --- | --- | --- |
| Kubernetes PropertySource via API | Application reads ConfigMap/Secret during config loading | Requires appropriate re-read and refresh mechanism | Measuring one request and ignoring retries and merging |
| ConfigMap/Secret mounted as files | Application reads files in volume | Kubelet updates volume; application must re-read and re-apply | Seeing the API updated and assuming in-Pod files already changed |
| Environment variables | Values passed to process at container startup | Existing process does not receive new values automatically | Expecting Watcher to mutate environment variables directly |
| Image-baked or immutable per-deploy resources | Loaded on new deployment | Changes applied via rollout | Measuring refresh even though design has no refresh |

According to the [Kubernetes ConfigMap documentation](https://kubernetes.io/docs/concepts/configuration/configmap/), volume updates are eventually consistent; environment variables do not update automatically, and mounts using `subPath` do not receive ConfigMap updates. Therefore, you must identify whether the application reads via API, files, or environment before setting SLOs.

With Kubernetes PropertySource, `spring.config.import: "kubernetes:"` is one way to load configuration. Do not enable both Config Data import and legacy bootstrap simultaneously for the same purpose; see [Kubernetes PropertySource implementations 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

The legacy `PropertySource Reload` feature has been marked deprecated; the documentation points toward Configuration Watcher as the replacement. Do not mix polling parameters from the old mechanism into Watcher and infer Watcher's detection period from them. See [PropertySource Reload](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/propertysource-reload.html).

## 4. Clocks, Timestamps, and Skew

Use two kinds of time for two purposes:

| Time Type | Purpose | Limitation |
| --- | --- | --- |
| Monotonic clock, e.g., `System.nanoTime()` | Durations within the same process | Cannot compare absolute values across two JVMs or two restarts |
| UTC timestamp, e.g., `Instant.now()` | Correlating logs across Watcher, Pods, and verifier | Subject to clock skew between machines |
| End-to-end verifier elapsed time | Observed latency from update to new behavior | Includes API call, polling, and verification HTTP overhead |

Micrometer's `Timer.Sample` uses the registry's clock to capture the start point; duration is the appropriate unit for Timers. Refer to [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

To compare logs across multiple components, synchronize clocks and know the acceptable skew. A negative interval signals a need to review checkpoints, event ordering, or clocks; never clamp it to 0 and include it in reports.

If the verifier polls the application every 500 ms, the timestamp of the first matching response includes polling and HTTP latency. You cannot report that figure as microsecond-accurate merely because the clock supports nanoseconds.

Do not use a ConfigMap's `metadata.creationTimestamp` as the update timestamp: that field records when the object was created, not when its contents last changed.

## 5. Measuring Initial Load Before Actuator Exists

Spring Boot provides `application.started.time` and `application.ready.time`. They help compare startup across Pods but do not isolate ConfigMap or Secret overhead. See [Application Startup Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html#actuator.metrics.supported.application-startup).

You can enable startup step collection for deeper investigation:

```java
package example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class OrdersApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(OrdersApplication.class);
        application.setApplicationStartup(
                new BufferingApplicationStartup(2048));
        application.run(args);
    }
}
```

When the `startup` endpoint is exposed, buffered data lets you inspect instrumented steps. It does not guarantee that every Kubernetes client or every source read has its own step. The endpoint is also only useful after the application can serve HTTP. Refer to [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

To measure early source loading specifically:

1. Place checkpoints at the source call or adapter actually participating in the loading workflow.
2. Record duration and outcome, including failures and retries.
3. If the registry does not yet exist, hold a small bounded record in memory or emit early logs.
4. Once the registry is ready, publish the buffered record exactly once.
5. If startup fails, capture via logs or out-of-process telemetry; do not wait to scrape Actuator on a Pod that never finished starting.

A normal `@Component` is usually created after the Config Data phase. Wrapping code inside that component will not automatically measure loads that happened before it. To instrument the loader or client, use the exact extension point of your chosen version and client; do not add a redundant GET just to produce a number labeled "config load."

Furthermore, the registry may be created while the metrics exporter has not yet flushed before the process dies. Startup error logs remain necessary even when Timers are present.

## 6. Designing Well-Scoped Metrics and Logs

The `sck.config.*` names below are **custom proposals for this lesson**, not metrics automatically created by Spring Cloud Kubernetes:

| Proposed Micrometer Name | Type | Meaning |
| --- | --- | --- |
| `sck.config.stage` | Timer | Duration of a stage with clear start and end points |
| `sck.config.change.latency` | Timer | Latency from update to successfully verified new behavior |
| `sck.config.change.verifications` | Counter | Verification outcomes: success, timeout, or failure |
| `sck.config.watch.reconnects` | Counter | Number of watch connections re-established per chosen definition |
| `sck.config.revision.matches` | Gauge | Whether the instance matches the known expected revision |
| `sck.config.last.reconcile.success.timestamp` | Gauge | UTC epoch seconds of the most recent successful reconciliation |

Do not use "time since last change" to conclude data is stale. A healthy ConfigMap might remain unchanged for months. Distinguish the age of **configuration content**, the age of **reconciliation evidence**, and **matching the desired revision**.

Likewise, a healthy watch does not have to emit business events continuously. An absence of new events does not prove the watch broke; a reconciliation gauge is only meaningful when an actual reconciliation task updates it.

Tags should have a bounded set of values, such as:

```text
phase  = initial | runtime
stage  = source_read | notify | apply
result = success | failure
```

Never attach revisions, `resourceVersion`, timestamps, request IDs, configuration contents, or exception messages as metric tags. They belong in logs or traces governed by retention policies. Pod metadata is typically attached to scrape targets by the scraper; there is no need to repeat all of it on every meter.

Illustrative custom log record:

```json
{
  "event": "config_revision_verified",
  "timestamp": "2026-11-24T04:20:15.320Z",
  "application": "orders",
  "namespace": "config-lab",
  "pod": "orders-example",
  "source": "configmap/orders",
  "revision": "r002",
  "duration_ms": 15320,
  "result": "success"
}
```

This log is not emitted by the framework by default. It is written only when verification logic confirms the revision. For Secrets, never log values, never put values in traces, and never expose hashes of guessable data. Use a separately issued deployment revision identifier when Secret changes must be tracked.

## 7. Timer Example for a Synchronous Stage

The class below is for code you directly control, such as a source-reading adapter or the application's snapshot-apply step. It does not automatically hook into the Config Data loader or Configuration Watcher.

```java
package example.orders.observability;

import java.time.Duration;
import java.util.concurrent.Callable;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

@Component
public class ConfigStageTiming {

    public enum Phase {
        INITIAL("initial"), RUNTIME("runtime");

        private final String tag;

        Phase(String tag) {
            this.tag = tag;
        }
    }

    public enum Stage {
        SOURCE_READ("source_read"),
        NOTIFY("notify"),
        APPLY("apply");

        private final String tag;

        Stage(String tag) {
            this.tag = tag;
        }
    }

    private final MeterRegistry registry;

    public ConfigStageTiming(MeterRegistry registry) {
        this.registry = registry;
    }

    public <T> T measure(
            Phase phase, Stage stage, Callable<T> operation)
            throws Exception {

        Timer.Sample sample = Timer.start(registry);
        String result = "failure";

        try {
            T value = operation.call();
            result = "success";
            return value;
        }
        finally {
            Timer timer = Timer.builder("sck.config.stage")
                    .description("Duration of a configuration stage")
                    .tags("phase", phase.tag,
                          "stage", stage.tag,
                          "result", result)
                    .publishPercentileHistogram()
                    .serviceLevelObjectives(
                            Duration.ofMillis(100),
                            Duration.ofSeconds(1),
                            Duration.ofSeconds(5),
                            Duration.ofSeconds(30))
                    .register(registry);
            sample.stop(timer);
        }
    }
}
```

The meaning of `success` depends on the `operation` contract: an operation returning normally while yielding stale data does not prove the desired revision was applied. For `stage=apply`, mark success only after validating and publishing business state as designed.

If `operation` returns a `CompletableFuture` or a publisher, the code above measures only until that async handle is returned. You must stop the sample in the corresponding completion callback or signal to measure the full task.

A Timer tracks both count and total duration. Adding a separate Counter over the exact same set of operations is unnecessary if the Timer's count already meets your needs. On the other hand, an unstopped Timer cannot detect hung operations; you still need operation timeouts and optionally an in-flight task gauge.

Because this class is a component injected with the registry, it is suitable after the context has created beans. Initial loading before the registry exists still needs the early collection strategy from the previous section.

## 8. Do Not Equate Detection, Refresh, and Effective Configuration

At least three events must be distinguished:

1. **Source observed:** Watcher knows the resource changed.
2. **Refresh processed:** the application executed the environment and scope update workflow.
3. **Behavior verified:** business code uses the new configuration accurately.

An `EnvironmentChangeEvent` is evidence of an environment change at a point in time, not confirmation that every consumer is using the new data. Do not measure duration by storing a global timestamp when seeing an event and pairing it with whichever refresh happens next; concurrent or repeated updates can be mispaired.

Beans in `@RefreshScope` are accessed via proxies and may only re-instantiate when a method is invoked after the scope is invalidated. Thus HTTP 200 from `/actuator/refresh` does not prove every bean recreated successfully. This mechanism is described in [Spring Cloud Context: Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html).

A stronger verification is to embed a public revision alongside the active configuration, then confirm **both the revision and the expected value/behavior** on the real serving path. Reading only the revision from `Environment` while business logic still uses a stale snapshot produces false evidence.

Do not treat `resourceVersion` as a business version number: do not convert it to an integer and subtract, and do not interpret differences as update counts or milliseconds. Keep it as a string if correlating logs per API rules. To track a configuration rollout, use a revision managed by your release workflow. See [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/).

## 9. Preparing a Verifiable ConfigMap

Example containing only non-sensitive data:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders
  namespace: config-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  demo.config-revision: "r001"
  demo.banner: "Hello r001"
```

The application selects the source by explicit name and namespace. Declaring individual keys inside a ConfigMap is supported as described in [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

Application configuration snippet:

```yaml
spring:
  application:
    name: orders
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        name: orders
        namespace: config-lab

management:
  endpoints:
    web:
      exposure:
        include: "health,metrics,prometheus,startup,refresh"
  metrics:
    tags:
      application: orders
```

The application needs a Prometheus registry on the classpath to expose `/actuator/prometheus`; declaring exposure alone does not create the registry. The `startup` endpoint requires the `BufferingApplicationStartup` shown earlier. The `refresh` endpoint requires the corresponding Spring Cloud support.

This exposure is for a controlled lab environment. Restrict the `refresh` path to Watcher and authorized operators; exposing an endpoint does not automatically configure authentication or NetworkPolicies. There is no need to expose `env` or `configprops` publicly to measure timing.

The example configuration targets the JVM; do not assume the same refresh mechanism works identically with AOT or native images. If a project chooses rollout instead of refresh, measure rollout-to-new-behavior time and name the metric accordingly.

### A Configuration Watcher Requirement

With Watcher 3.3, the label `spring.cloud.kubernetes.config: "true"` allows ConfigMap changes to trigger notifications; the default HTTP path targets `/actuator/refresh` on instances found via discovery. Verify the exact target application and access permissions. See [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

When using mounted volumes, Watcher has a delay parameter before notifying:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
    value: "10000"
```

This is an example of waiting 10,000 ms in Watcher, not a promise that changes take effect within 10 seconds. That wait also does not make the kubelet update files any faster. Measure which revision the file actually contains when refresh runs.

Do not copy a Watcher configuration and assume the label alone suffices: namespace, discovery, management port, HTTP path, Watcher permissions, and the application's source-read permissions are all independent prerequisites.

## 10. An HTTP Path Using the Exact Configuration Snapshot

The following two Java classes illustrate a banner feature. Place them in a subpackage of the application so component scan discovers them. This is lesson example code; integrate it into your lab application as appropriate.

Configuration class holding an immutable snapshot:

```java
package example.orders.banner;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class BannerSettings {

    public record Snapshot(String revision, String message) {
    }

    private final Snapshot snapshot;

    public BannerSettings(
            @Value("${demo.config-revision}") String revision,
            @Value("${demo.banner}") String message) {

        if (revision.isBlank() || message.isBlank()) {
            throw new IllegalArgumentException(
                    "Banner configuration must not be blank");
        }
        this.snapshot = new Snapshot(revision, message);
    }

    public Snapshot current() {
        return snapshot;
    }
}
```

Controller reading the snapshot exactly once per response:

```java
package example.orders.banner;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class BannerController {

    private final BannerSettings settings;
    private final String podName;

    public BannerController(
            BannerSettings settings,
            @Value("${POD_NAME:unknown}") String podName) {
        this.settings = settings;
        this.podName = podName;
    }

    @GetMapping("/banner")
    public Map<String, String> banner() {
        BannerSettings.Snapshot snapshot = settings.current();
        return Map.of(
                "pod", podName,
                "revision", snapshot.revision(),
                "message", snapshot.message());
    }
}
```

In the container, the Pod name can be supplied via the Downward API:

```yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
```

Illustrative initial response:

```json
{
  "pod": "orders-example",
  "revision": "r001",
  "message": "Hello r001"
}
```

Here, both revision and banner come from the exact snapshot used by the feature. That is better than an endpoint merely reporting "refresh request received."

The example checks for blank values during bean creation but does not implement retaining the last known good configuration if refresh fails. In a real system, validate thoroughly before publishing a new snapshot and define a recovery strategy. Do not assume `@RefreshScope` automatically provides atomic application-wide transactions or rolls back all dependent resources.

## 11. Hands-On: Measuring from Update to New Response

### Step 1: Confirm Initial Configuration and Observations

Verify the ConfigMap name, namespace, labels, source loaded by the application, and Watcher configuration. Permissions to check include the application's source read access and Watcher's corresponding `get/list/watch` operations. Do not add Secret read permissions if the lab uses only a ConfigMap.

Ensure `/banner` currently returns `r001`. This check also initializes the initially lazy bean, giving subsequent measurements a clean baseline.

If an identically named key is set in an environment variable or higher-precedence source, changing the ConfigMap may not change the effective value. That is a source-precedence issue, not necessarily a slow Watcher.

### Step 2: Pin the Observed Pod

In a Bash terminal, select a Pod matching the lab Deployment's label:

```bash
kubectl -n config-lab get pods -l app=orders

pod="$(kubectl -n config-lab get pods -l app=orders \
  -o jsonpath='{.items[0].metadata.name}')"

kubectl -n config-lab port-forward "pod/$pod" 18080:8080
```

Keep the port-forward terminal running. In another terminal:

```bash
curl --silent --show-error http://127.0.0.1:18080/banner
```

Check the `pod` field in the response. Pinning a single Pod prevents a Service from alternating between updated and un-updated Pods. If the selected Pod is unready or replaced during testing, handle it separately; do not swap Pods mid-run and merge them into one measurement.

### Step 3: Update and Measure with One Monotonic Clock

The following runs in **PowerShell 7+** on a machine with `kubectl`. It uses `ProcessStartInfo.ArgumentList` to pass JSON as an intact single argument, avoiding shell-specific JSON quote handling.

Preconditions before running: the current response is `r001`, and no other actor is concurrently editing the ConfigMap during the trial. The script only modifies two data keys of the lab ConfigMap; it does not deploy the application or Watcher.

```powershell
$expectedRevision = 'r002'
$expectedMessage = 'Hello r002'

$patchJson = @{
    data = @{
        'demo.config-revision' = $expectedRevision
        'demo.banner' = $expectedMessage
    }
} | ConvertTo-Json -Compress

$startInfo = [System.Diagnostics.ProcessStartInfo]::new()
$startInfo.FileName = 'kubectl'
$startInfo.UseShellExecute = $false

$nativeArguments = @(
    '-n', 'config-lab',
    'patch', 'configmap', 'orders',
    '--type=merge',
    '--patch', $patchJson
)

foreach ($nativeArgument in $nativeArguments) {
    $startInfo.ArgumentList.Add($nativeArgument)
}

$clock = [System.Diagnostics.Stopwatch]::StartNew()
$patchProcess = [System.Diagnostics.Process]::Start($startInfo)

if (-not $patchProcess.WaitForExit(10000)) {
    $patchProcess.Kill()
    throw 'ConfigMap update timed out'
}

if ($patchProcess.ExitCode -ne 0) {
    throw 'ConfigMap update failed; not recorded as a successful measurement'
}

$ackMilliseconds = $clock.ElapsedMilliseconds
$verified = $false

while ($clock.Elapsed.TotalSeconds -lt 60) {
    try {
        $state = Invoke-RestMethod `
            -Uri 'http://127.0.0.1:18080/banner' `
            -TimeoutSec 2

        if ($state.revision -eq $expectedRevision -and
            $state.message -eq $expectedMessage) {
            $verified = $true
            break
        }
    }
    catch {
        # Transient/HTTP errors must not be treated as successfully applied.
    }

    Start-Sleep -Milliseconds 500
}

$clock.Stop()

[pscustomobject]@{
    Revision = $expectedRevision
    Pod = if ($verified) { $state.pod } else { $null }
    Result = if ($verified) { 'success' } else { 'timeout' }
    UpdateAckMilliseconds = $ackMilliseconds
    ObservedMilliseconds = $clock.ElapsedMilliseconds
}

if (-not $verified) {
    throw 'Failed to verify expected revision within timeout budget'
}
```

`ObservedMilliseconds` spans from right before starting the update command until the matching response is received. It includes `kubectl` process startup, API call, detection, notification, refresh, polling, and verification HTTP overhead. Do not label it pure ConfigMap read time or pure watch time.

The loop budget is roughly 60 seconds; an in-flight request plus sleep interval can push final completion slightly past that mark. In production measurement tools, use an end-to-end deadline, bound individual operations separately, and record error types to distinguish update failures, transport failures, and verification timeouts.

This script is an external verifier; it does not register `sck.config.*` metrics inside the application. To collect metrics for the test run, export outcomes via the verifier's own telemetry.

Do not call `/actuator/refresh` manually during a Watcher trial: doing so can mask Watcher failures. If you need to test refresh separately, run a distinct trial and label it differently.

### Step 4: Repeat Under Controlled Conditions

Use a new revision on each trial, such as `r003` then `r004`, updating the corresponding banner value. Do not re-measure `r002` when the application is already serving `r002`, because the matching response can appear without any new change being propagated.

Wait for the previous trial to complete or expire before starting the next when evaluating individual updates. Keep replica count, retry settings, CPU resources, and config delivery mechanism constant when comparing two sets of results.

Record timeout runs too. A table showing only successful durations can look great even while most updates are being missed.

### Step 5: Verify Across All Replicas

Measuring one Pod proves only that single instance uses the new configuration. With multiple replicas, identify the target Pod set and verify each instance via its own observation path.

You can report:

```text
T_first = time until the first target Pod responds with the expected state
T_all   = time until all target Pods respond with the expected state
Coverage = number of target Pods responding with expected state / total target Pods
```

If one Pod does not update before the deadline, record `T_all` as unmet or timed out; never take the values from successful Pods as `T_all`. When rollouts or autoscaling change the Pod set, define a clear policy for updating the denominator; never silently drop slow Pods to report 100%.

## 12. Reading Metrics with Prometheus

Assume the application has actually instrumented `sck.config.stage` using the Timer class from earlier, and the exporter emits a **classic histogram** with `sck_config_stage_seconds_bucket`, `_sum`, and `_count` series. Confirm exact metric names on `/actuator/prometheus` before running queries.

5-minute average successful source-read duration, by application:

```promql
sum by (application) (
  rate(sck_config_stage_seconds_sum{
    phase="runtime", stage="source_read", result="success"
  }[5m])
)
/
sum by (application) (
  rate(sck_config_stage_seconds_count{
    phase="runtime", stage="source_read", result="success"
  }[5m])
)
```

P95 of the same set of operations:

```promql
histogram_quantile(
  0.95,
  sum by (application, le) (
    rate(sck_config_stage_seconds_bucket{
      phase="runtime", stage="source_read", result="success"
    }[5m])
  )
)
```

Failure ratio of source-read operations:

```promql
sum by (application) (
  rate(sck_config_stage_seconds_count{
    phase="runtime", stage="source_read", result="failure"
  }[5m])
)
/
sum by (application) (
  rate(sck_config_stage_seconds_count{
    phase="runtime", stage="source_read"
  }[5m])
)
```

Queries produce meaningful results only when samples exist in the window. With no new reads, the denominator can be 0; "no samples" does not mean zero latency or that the system is definitely healthy.

Do not average per-Pod P95 values to produce an application-wide P95. With a classic histogram, aggregate buckets first while preserving the `le` label, then compute the quantile. Histograms support this aggregation; client-precomputed percentiles do not share this property. See [Micrometer Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html) and [Prometheus histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/#histogram_quantile).

Configuration updates are often infrequent. A 5-minute window may lack enough samples for a reliable P95; size the window to update frequency and always display sample counts. For initial load, each process typically produces very few samples; do not mechanically apply short-term rate queries and draw conclusions about overall startup behavior.

## 13. Analyzing a Realistic Timeline

Suppose a trial produces the following illustrative timeline, measured relative to `t0`:

| Checkpoint | Time | Evidence |
| --- | --- | --- |
| Update sent | 0 ms | Verifier starts clock |
| Update result received | 120 ms | Update command completes successfully |
| Watcher observes change | ~180 ms | Log shows matching revision or source link |
| Notification begins | ~10,200 ms | Log sending to target instance |
| Refresh returns success | ~10,650 ms | HTTP result of notification |
| Business HTTP returns matching snapshot | 10,900 ms | Verifier confirms revision and banner |

Cross-process checkpoints must account for clock skew. Nevertheless, a large gap between observation and notification suggests checking refresh delay or queues before optimizing source reads.

If Watcher uses volumes and intentionally waits 10 seconds, cutting file read time to 5 ms will not reduce end-to-end latency from 11 seconds to 1 second. Conversely, reducing the wait before the file updates can cause refresh to re-read stale data.

If only one Pod is slow, inspect CPU throttling, request queues, management paths, and bean creation steps on that Pod. If every Pod is slow at the same checkpoint, inspect shared dependencies such as the API server, Watcher, or broker.

The numbers above are illustrative data for reading a timeline, not benchmarks or performance guarantees for Spring Cloud Kubernetes.

## 14. Failure Cases to Include in Observability

| Symptom | Measurements or Evidence to Inspect |
| --- | --- |
| Slow initial load | Full workflow duration, individual reads, retries/backoff, source count, and startup time |
| Watcher misses changes | Namespace, labels, watch/list permissions, connectivity, and event receipt logs |
| Watcher sees changes but finds no targets | Discovery, target application name, Service, and instance list |
| Refresh call returns 401/403/404 or times out | Notification outcomes, actuator path, port, and access policy |
| Refresh returns 200 but banner stays unchanged | Effective revision, source precedence, files inside Pod, and active bean |
| Bean recreation fails | Apply outcome, validation errors, and functional response; not just refresh HTTP code |
| Some replicas serve stale data | Coverage and per-Pod verification results |
| Frequent watch reconnects | Reconnect rate, reconciliation duration, and ability to catch up to latest state |
| Multiple events for a single edit | Event counting scope, reconnects/relists, metadata updates, and deduplication |

The number of received events does not necessarily equal the number of unique business changes. When recording counters, distinguish "observed event", "refresh attempt", "verified revision", and "release rollout." One revision may trigger multiple refreshes; rapid consecutive edits may result in the application adopting only the final state.

With consecutive updates `r002` then `r003`, the application reaching `r003` does not prove it ever served `r002`. If the contract only requires converging to the latest configuration, skipping intermediate states should not be treated as an error. If every event must be processed, design a proper event stream rather than treating a ConfigMap as a queue.

An API server or RBAC error during reload also does not prove the application process needs to restart. Tie alerts to revision mismatches, stale-config staleness budgets, and business impact; do not wire every observability warning into liveness.

## 15. Setting Operational Targets from Measurements

An illustrative target might be: "Under defined lab conditions, 99% of valid changes are verified across all target Pods within 30 seconds; runs exceeding the deadline count as failures."

For that target to be actionable, specify clearly:

- Whether the start checkpoint is before sending the update or after receiving the API response.
- Whether the scope is a single Pod, one application, or all target replicas.
- What constitutes a valid update, and how API-level update failures are accounted for separately.
- How timeouts, Pod restarts, replica changes, and overlapping revisions are handled.
- Evaluation window, sample count, and latency introduced by the verification tool.

Never derive an SLO solely from the P95 duration of successful runs. Always evaluate success rate and unverified counts alongside the latency distribution.

With `DiscoveryClient` and Spring Cloud LoadBalancer, these measurements help isolate the instance-lookup and notification-dispatch stages when they sit on the real path; they do not replace measuring service-list refresh. With ConfigMaps and Secrets, follow the actual configuration delivery method. With Configuration Watcher, trace observed events all the way to each instance consuming the configuration.

Reliable measurement ends at the evidence you actually need: whether a source finished reading, a stage completed, or the feature is actively serving the new revision. Naming each interval accurately helps operators pick the right remediation step when configuration loads slowly or updates fail to reach the application.
