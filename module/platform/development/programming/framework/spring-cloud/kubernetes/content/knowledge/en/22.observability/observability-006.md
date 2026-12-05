# Recording Refresh Success, Failure, and Active Configuration

## Objective and Real-World Scenario

In the **Observability** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson focuses on an operational question: after a ConfigMap or Secret changes, how do you know whether each Pod received the refresh signal, whether the refresh failed, and which configuration the business flow is currently using?

Suppose `order-service` has three replicas and uses Configuration Watcher to receive update notifications. You raise the per-order item limit from 20 to 50. Watcher logs that it sent notifications, `/actuator/refresh` returns HTTP 200, yet users still intermittently hit the old limit. To explain this symptom, you must observe signal delivery, in-application refresh execution, and the state of the bean actually consuming the configuration.

After this lesson, you will be able to:

- Clearly define at which stage a refresh counts as "successful."
- Record logs and metrics for every refresh call, including calls that change zero keys.
- Observe a non-sensitive configuration set directly at the bean consumed by business logic.
- Distinguish errors in Watcher, discovery, HTTP, source reading, bean binding/creation, and behavior verification.
- Cross-check results per Pod to detect replicas that have not converged to the desired configuration.

Java examples target a JVM application using Spring Boot 3.5, Spring Cloud Commons 4.3, and Spring Cloud Kubernetes 3.3, with a compatible BOM. The custom metric names and endpoints in this lesson are illustrative designs, not built-in telemetry features of Spring Cloud Kubernetes.

## 1. Define Success at Each Checkpoint

A configuration update has multiple independent checkpoints:

| Checkpoint | Required Evidence | What It Does Not Yet Prove |
| --- | --- | --- |
| Source changed | ConfigMap/Secret updated; change identifier present | That Pods have read the new data |
| Watcher detected change | Log showing resource detected in the right namespace | That all target instances were discovered |
| Notification dispatched | Per-instance send result or Bus event published | That the application finished processing refresh |
| Refresh method completed | `ContextRefresher.refresh()` returned normally | That every lazy bean instantiated successfully |
| Bean reads new configuration | Snapshot from the exact bean serving business logic | That all in-flight requests use the new version |
| Behavior verified | A safe business check yields the expected outcome | That all replicas have converged |

In Configuration Watcher, HTTP is one way to send notifications to discovered instances' refresh endpoints; another option is Spring Cloud Bus. Resource selection, target application, and management port must match actual configuration. See [Configuration Watcher, 3.3 line](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Use precise outcome names such as:

```text
notification_sent
notification_failed
refresh_method_success
refresh_method_failure
config_verification_success
config_verification_failure
```

This is a recommended vocabulary for your logging system. Do not collapse everything into a single `success=true` field without naming the stage.

For instance, a timed-out caller should log `notification_outcome=unknown` or an equivalent status when the application-side outcome is unknown. The request may have reached the Pod and refresh may still continue after the caller stopped waiting. Conversely, an HTTP 401/403 before entering the endpoint is an access error; instrumentation inside `ContextRefresher` will record no corresponding execution.

## 2. Understand the Refresh Lifecycle to Place Observation Points

### 2.1 Sequence in Spring Cloud Context

In Commons 4.3.0, `ContextRefresher.refresh()` updates the Environment, publishes `EnvironmentChangeEvent`, then calls `RefreshScope.refreshAll()`, and returns the set of changed keys. See [ContextRefresher Source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-commons/v4.3.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/refresh/ContextRefresher.java).

Conceptual sequence:

```mermaid
sequenceDiagram
    participant W as Watcher or caller
    participant A as RefreshEndpoint
    participant C as ContextRefresher
    participant R as RefreshScope
    participant B as Business bean
    W->>A: POST /actuator/refresh
    A->>C: refresh()
    C->>C: Update Environment
    C->>C: Publish EnvironmentChangeEvent
    C->>R: refreshAll()
    R->>R: Evict old targets in scope
    R-->>C: Scope step completed
    C-->>A: Set of changed keys
    A-->>W: HTTP response
    Note over W,B: Subsequent call may trigger creation of a new target
    B->>R: Access bean through proxy
    R-->>B: Instantiate or return current target
```

`RefreshScope` uses proxies and recreates targets when accessed after the cache is cleared. `RefreshScopeRefreshedEvent` signals the scope refresh step; it does not confirm that every new target instantiated and worked properly. See [RefreshScope Source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-commons/v4.3.0/spring-cloud-context/src/main/java/org/springframework/cloud/context/scope/refresh/RefreshScope.java).

### 2.2 Do Not Treat One Event as Proof of the Whole Process

| Observation Point | Useful For | Limitation |
| --- | --- | --- |
| `EnvironmentChangeEvent` | Counting changed keys, knowing Environment reached event publication | Subsequent scope refresh or bean creation can still fail |
| `RefreshScopeRefreshedEvent` | Knowing the scope was refreshed at that point | Lazy beans can fail on the next access |
| Entry/exit boundary of `ContextRefresher.refresh()` | Recording duration, return value, or method exception | Does not cover downstream business failures |
| Snapshot at consumer | Knowing which config the consumer just read | Single-point-in-time observation on one instance |
| Behavior verification | Confirming a specific business flow works | Must limit side effects and test scope |

Do not attach slow or exception-prone work to observation listeners: a synchronous listener can slow down or break the very refresh flow being observed. If a listener runs asynchronously, actively propagate correlation context; the current thread is no longer sufficient evidence.

### 2.3 An Empty Changed-Keys List Does Not Mean Failure

The refresh endpoint returns the set of key names returned by `ContextRefresher`. A `[]` response can occur when no diff is detected, including duplicate notifications. See [RefreshEndpoint Source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-commons/v4.3.0/spring-cloud-context/src/main/java/org/springframework/cloud/endpoint/RefreshEndpoint.java).

When a change was expected yet `[]` appears, check:

- Has the Pod read the updated source yet?
- Is the value overridden by a higher-precedence property source?
- Does the incoming notification duplicate a refresh that was already processed?
- Did you call the right Pod and the right application context?

`changed_key_count=0` is a result to interpret, not an error code and not sufficient to confirm the desired configuration took effect.

## 3. Designing Observation Data

### 3.1 Separate Change Identity, Attempt, and Replica

| Field | Example | Purpose |
| --- | --- | --- |
| `service` | `order-service` | Links to application |
| `namespace` | `refresh-lab` | Identifies Kubernetes scope |
| `pod_name`, `pod_uid` | Actual Pod name and UID | Distinguishes replicas and Pod lifecycle |
| `process_start_time` or instance ID | Process start timestamp | Identifies container restarts |
| `attempt_id` | A UUID per invocation | Correlates logs of a single attempt |
| `change_id` | `policy-018` | Correlates multiple replicas to the same change |
| `stage`, `outcome` | `context_refresh`, `method_success` | Shows outcome at a specific stage |
| `duration_ms` | `84` | Detects slow refreshes |
| `changed_key_count` | `3` | Indicates magnitude of detected change |
| `error_type` | `IllegalArgumentException` | Classifies errors without logging error values |
| `bean_revision` | `policy-018` | Revision observed at the bean |

Pod UID does not change when only a container restarts inside the same Pod. Therefore, if you need to distinguish JVM lifecycles, add process start time or a separate instance ID.

`attempt_id` does not replace `change_id`. One change can trigger multiple attempts; one refresh can aggregate changes from multiple sources. Default Configuration Watcher has no contract guaranteeing it passes full source metadata into every refresh request so the application knows the corresponding `resourceVersion`.

If correlation across Watcher and application is needed, design controlled headers/event metadata or match logs by source, Pod, and time window. Never claim two independent UUIDs represent the same operation.

### 3.2 Business Version Differs from resourceVersion

Place a non-sensitive marker inside configuration data:

```yaml
demo:
  policy:
    revision: policy-018
    mode: standard
    max-items: 50
```

This marker travels alongside the values it describes. Meanwhile, `metadata.resourceVersion` is Kubernetes's resource version identifier, useful for tracking the source; it does not bind into beans automatically and must not be treated as a numeric counter for greater/less-than comparisons across resources.

A single marker alone does not prove the entire configuration set is synchronized. To confirm active policy, read the revision and allowed fields from the **same snapshot** at the consumer.

When using multiple ConfigMaps/Secrets, you may need per-source identifiers rather than a synthetic combined version. A hash is meaningful only when you specify the input set, canonical ordering, and whether the hash was computed over desired data or active data.

### 3.3 Restrict Sensitive Data

Never log Secret values, passwords, tokens, connection strings, or full Environment dumps. Key names and exception messages can also contain sensitive information.

Use an allowlist for public fields such as policy revision, mode, or approved business limits. Even a direct hash of a low-entropy Secret can allow guessing the value; do not assume hashing makes Secrets safe to publish.

For Secrets, you can observe credential rotation versions from your secret manager, source read status, and safe authentication outcomes with dependencies. Never expose real credentials on diagnostic endpoints.

## 4. Example Measuring Refresh Method Success and Failure

### 4.1 Preparing Dependencies

Assume the application already loads Kubernetes configuration via the chosen mechanism and has Spring Cloud Context. Add Actuator and Spring AOP to the BOM-managed project:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-aop</artifactId>
</dependency>
```

If Spring Cloud Context is not yet present, the corresponding dependency is `org.springframework.cloud:spring-cloud-context`; use versions from the BOM instead of mixing incompatible lines. To export metrics in Prometheus format, add `io.micrometer:micrometer-registry-prometheus`.

### 4.2 Placing an Aspect Around the Exact Execution Boundary

This example measures `refresh()` invocations passing through the Spring proxy. It does not replace the standard endpoint, does not trigger a second refresh, and does not swallow exceptions from refresh:

```java
package com.example.orders.observability;

import java.util.Collection;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.aspectj.lang.ProceedingJoinPoint;
import org.aspectj.lang.annotation.Around;
import org.aspectj.lang.annotation.Aspect;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Aspect
@Component
public class RefreshMethodTelemetry {

    private static final Logger log =
            LoggerFactory.getLogger(RefreshMethodTelemetry.class);

    private final Timer success;
    private final Timer failure;

    public RefreshMethodTelemetry(MeterRegistry registry) {
        this.success = Timer.builder("app.config.refresh")
                .tag("outcome", "method_success")
                .register(registry);
        this.failure = Timer.builder("app.config.refresh")
                .tag("outcome", "method_failure")
                .register(registry);
    }

    @Around("execution(public * "
            + "org.springframework.cloud.context.refresh."
            + "ContextRefresher+.refresh())")
    public Object observe(ProceedingJoinPoint invocation) throws Throwable {
        String attemptId = UUID.randomUUID().toString();
        long started = System.nanoTime();
        boolean completed = false;
        int changedKeyCount = -1;
        String errorType = "none";

        try {
            Object result = invocation.proceed();
            if (result instanceof Collection<?> keys) {
                changedKeyCount = keys.size();
            }
            completed = true;
            return result;
        }
        catch (Throwable ex) {
            errorType = ex.getClass().getSimpleName();
            throw ex;
        }
        finally {
            long elapsed = System.nanoTime() - started;
            report(attemptId, completed, changedKeyCount,
                    errorType, elapsed);
        }
    }

    private void report(String attemptId, boolean completed,
            int changedKeyCount, String errorType, long elapsedNanos) {
        try {
            (completed ? success : failure)
                    .record(elapsedNanos, TimeUnit.NANOSECONDS);
        }
        catch (RuntimeException ignored) {
            // Telemetry errors do not alter refresh outcome.
        }

        try {
            String outcome = completed
                    ? "method_success" : "method_failure";
            String format = "event=config_refresh_finished "
                    + "stage=context_refresh attempt_id={} outcome={} "
                    + "duration_ms={} changed_key_count={} error_type={}";
            if (completed) {
                log.info(format, attemptId, outcome,
                        elapsedNanos / 1_000_000.0,
                        changedKeyCount, errorType);
            }
            else {
                log.warn(format, attemptId, outcome,
                        elapsedNanos / 1_000_000.0,
                        changedKeyCount, errorType);
            }
        }
        catch (RuntimeException ignored) {
            // Do not mask the original exception with a logging error.
        }
    }
}
```

The instrumentation emits only the exception class name; it deliberately omits `ex.getMessage()` or full configuration objects. In real systems, add independent monitoring for the log/metric pipeline to detect telemetry loss. The guard blocks above merely ensure telemetry does not replace the outcome of the measured operation.

A Timer already provides invocation count and total duration; there is no need to increment an identical counter just to count the same completions. See [Micrometer Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html).

### 4.3 Limitations to Document Clearly

- The aspect intercepts only calls passing through a Spring bean proxy; an object instantiated manually with `new` or calls bypassing the proxy fall outside its scope.
- In Spring AOP, self-invocation does not automatically go through the proxy. See [Spring Framework: Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/core/aop/proxying.html).
- The instrumentation targets `ContextRefresher.refresh()`, not direct calls to `refreshEnvironment()` or `RefreshScope.refreshAll()`.
- Requests blocked by security/networking before entering the method produce no metric record here.
- The Timer records when the method exits. A hung invocation or mid-flight killed process may lack an exit record; use access logs or a separate in-flight signal to detect hangs.
- Time measured by the advice can include lock wait time under concurrent calls. Do not attribute it entirely to Kubernetes API latency.
- Restart/shutdown strategies require observing Pod/JVM lifecycle; do not use this method's success count as a proxy for them.

Even when `outcome=method_success`, bean and behavior verification is still required. That is the next critical part.

## 5. Observing Configuration at the Business-Serving Bean

### 5.1 Use a Snapshot with a Clear Contract

Reading a key from `Environment` shows only property resolution at read time. It does not reveal whether a singleton copied the value into an old field, what an already-built HTTP client uses, or what parameters a connection pool holds.

Spring Cloud supports rebinding `@ConfigurationProperties` and refreshing refresh-scoped beans via its own mechanisms; not every already-initialized object switches to new values automatically. See [Spring Cloud Context: Environment Changes and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/application-context-services.html).

The example below builds an immutable policy inside each refresh-scope target. Place each public class in its corresponding Java file inside a scanned package:

```java
package com.example.orders.policy;

import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class OrderPolicy {

    private final Snapshot current;

    public OrderPolicy(Environment environment) {
        String revision = environment.getRequiredProperty(
                "demo.policy.revision");
        String mode = environment.getRequiredProperty(
                "demo.policy.mode");
        int maxItems = environment.getRequiredProperty(
                "demo.policy.max-items", Integer.class);

        if (!revision.matches("[A-Za-z0-9._-]{1,40}")) {
            throw new IllegalArgumentException(
                    "Invalid policy revision format");
        }
        if (!mode.equals("standard") && !mode.equals("strict")) {
            throw new IllegalArgumentException("Invalid policy mode");
        }
        if (maxItems < 1 || maxItems > 500) {
            throw new IllegalArgumentException(
                    "Policy max-items outside allowed range");
        }

        this.current = new Snapshot(revision, mode, maxItems);
    }

    public Snapshot snapshot() {
        return current;
    }

    public record Snapshot(
            String revision, String mode, int maxItems) {
    }
}
```

This is an illustrative configuration consumer, not a general-purpose configuration manager. The snapshot binds the revision together with the values inside one target. Business logic must use this exact bean and hold the snapshot in a local variable per operation:

```java
OrderPolicy.Snapshot policy = orderPolicy.snapshot();
boolean accepted = itemCount <= policy.maxItems();
// If auditing is needed, attach policy.revision() to the result or business log.
```

Do not read `revision` in one proxy call and `maxItems` in another call and assume they belong to the same version. A refresh can interleave between the two calls.

An immutable snapshot preserves consistency during use, though reading multiple properties in a constructor does not itself create a transaction across all property sources. Labs should use one policy source and update sequentially; systems with strict consistency requirements need atomic snapshot construction, validation, and swapping.

### 5.2 Verification Endpoint Exposing Only Allowed Fields

The endpoint below reads `OrderPolicy`'s snapshot while also showing the revision resolved by `Environment` to detect divergence:

```java
package com.example.orders.observability;

import java.time.Instant;
import java.util.Map;

import com.example.orders.policy.OrderPolicy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
@Endpoint(id = "effectiveconfig")
public class EffectiveConfigEndpoint {

    private static final Logger log =
            LoggerFactory.getLogger(EffectiveConfigEndpoint.class);

    private final OrderPolicy orderPolicy;
    private final Environment environment;

    public EffectiveConfigEndpoint(
            OrderPolicy orderPolicy, Environment environment) {
        this.orderPolicy = orderPolicy;
        this.environment = environment;
    }

    @ReadOperation
    public Map<String, Object> read() {
        String environmentRevision = safeRevision(
                environment.getProperty("demo.policy.revision"));
        String podName = environment.getProperty("POD_NAME", "unknown");
        String podUid = environment.getProperty("POD_UID", "unknown");

        try {
            OrderPolicy.Snapshot policy = orderPolicy.snapshot();
            return Map.of(
                    "state", "bean_readable",
                    "observedAt", Instant.now().toString(),
                    "podName", podName,
                    "podUid", podUid,
                    "environmentRevision", environmentRevision,
                    "beanRevision", policy.revision(),
                    "mode", policy.mode(),
                    "maxItems", policy.maxItems(),
                    "matchesEnvironment",
                    policy.revision().equals(environmentRevision));
        }
        catch (RuntimeException ex) {
            log.warn("event=config_verification_failed "
                    + "pod_name={} error_type={}",
                    podName, ex.getClass().getSimpleName());
            return Map.of(
                    "state", "verification_failed",
                    "observedAt", Instant.now().toString(),
                    "podName", podName,
                    "podUid", podUid,
                    "environmentRevision", environmentRevision,
                    "errorType", ex.getClass().getSimpleName());
        }
    }

    private String safeRevision(String revision) {
        return revision != null
                && revision.matches("[A-Za-z0-9._-]{1,40}")
                ? revision : "unavailable";
    }
}
```

A successful response might look like:

```json
{
  "state": "bean_readable",
  "observedAt": "2026-11-24T08:10:15Z",
  "podName": "order-service-example-a",
  "podUid": "example-pod-uid-a",
  "environmentRevision": "policy-018",
  "beanRevision": "policy-018",
  "mode": "standard",
  "maxItems": 50,
  "matchesEnvironment": true
}
```

Read the contract carefully:

- `bean_readable` means the endpoint successfully read the sample bean's snapshot.
- `matchesEnvironment` compares only the bean's revision against the revision resolved at check time; it does not compare against the deployment system's desired configuration.
- Also cross-check `mode` and `maxItems` against the expected policy if revisions are not strictly managed.
- The endpoint catches errors and returns `state=verification_failed` as diagnostic data. HTTP 200 from this endpoint does not mean verification succeeded; callers must read `state`.
- This GET may trigger instantiation of the refresh-scope target. It is an active verification, not a completely side-effect-free passive dump.
- An in-flight business request may still hold the old snapshot. A new observation does not alter data already captured by an earlier request.

When the new target's constructor fails, the endpoint does not return an old `beanRevision` and call it the current configuration. The active state is **unverified** for the accessed target. If the system includes a last-known-good fallback mechanism, design it separately and explicitly report it as last-known-good along with its observation timestamp.

This sample checks only one policy. It does not verify that a `DataSource`, HTTP client, cache, or every other bean received corresponding configuration.

## 6. Configuring an Observable Lab

### 6.1 Sample Configuration Source

The lab chooses a ConfigMap mounted as a file to clearly observe the difference between source changes and in-Pod data:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-service
  namespace: refresh-lab
  labels:
    spring.cloud.kubernetes.config: "true"
data:
  application.yml: |
    demo:
      policy:
        revision: policy-017
        mode: standard
        max-items: 20
```

Assume the namespace, Deployment, `order-service` Service, and Configuration Watcher are properly deployed; the Service must select the application Pods to be notified. This lesson focuses on telemetry and does not provide full manifests for the entire system.

In `application.yml` packaged with the application:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "file:/etc/order-config/application.yml"

management:
  endpoints:
    web:
      exposure:
        include: health,refresh,metrics,effectiveconfig,prometheus
  endpoint:
    refresh:
      access: unrestricted
    env:
      show-values: never
    configprops:
      show-values: never
```

`prometheus` requires the Prometheus registry noted earlier; if unused, remove that ID from exposure. The `env` and `configprops` endpoints are not in the example's exposed list.

`access: unrestricted` is Actuator's endpoint access level, not a setting disabling HTTP authentication. Protect `refresh` and `effectiveconfig` endpoints with Spring Security and appropriate network controls while allowing Watcher to call the right address. Exposing an endpoint does not automatically grant permission to call it. See [Spring Boot: Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Fragment of `spec.template.spec` in the Deployment:

```yaml
containers:
  - name: order-service
    image: example/order-service:refresh-lab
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
    volumeMounts:
      - name: policy-config
        mountPath: /etc/order-config
        readOnly: true
volumes:
  - name: policy-config
    configMap:
      name: order-service
```

An application reading mounted files needs no API permissions just to read that file; Watcher still needs permissions to observe sources and discover instances per the chosen discovery architecture. Distinguish Kubernetes API RBAC errors from HTTP Actuator security errors.

### 6.2 Notes on Data Propagation Mechanisms

Kubernetes updates ConfigMap data in volumes with eventual consistency; environment variables sourced from ConfigMaps do not change in running containers, and mounts using `subPath` do not receive updates like normal volumes. See [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Watcher has an option to delay before sending signals, e.g., an environment variable in the **Watcher** Deployment:

```yaml
- name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_REFRESHDELAY
  value: "10000"
```

The illustrative value is 10,000 ms. Measure in a real cluster to choose an appropriate delay. A fixed delay is not proof that every Pod has definitely received the new file; therefore, you must still verify the revision on each instance.

In the lab, do not simultaneously load the same keys via API, mounted files, and environment variables without knowing precedence order. When a value differs from expectations, inspect the winning property source; Spring Boot defines explicit precedence rules for configuration sources. See [Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html).

## 7. Reading Logs and Metrics Accurately

### 7.1 Method-Level Completion Logs

The sample aspect produces records such as:

```text
event=config_refresh_finished stage=context_refresh attempt_id=example-1 outcome=method_success duration_ms=84.2 changed_key_count=3 error_type=none
```

If the refresh flow throws an exception:

```text
event=config_refresh_finished stage=context_refresh attempt_id=example-2 outcome=method_failure duration_ms=22.5 changed_key_count=-1 error_type=IllegalStateException
```

`-1` in this example means no returned key set was received, not a negative count of changed keys. If a lazy bean fails after refresh, you may see a pair of evidence lines:

```text
event=config_refresh_finished stage=context_refresh attempt_id=example-3 outcome=method_success duration_ms=35.0 changed_key_count=2 error_type=none
event=config_verification_failed pod_name=order-service-example-a error_type=BeanCreationException
```

The two lines do not contradict each other: the method finished, yet the new target failed to instantiate during verification. The sample code does not automatically link the two lines by the same `attempt_id`; if that correlation is required, store the latest refresh context with explicit concurrency rules.

A collector can enrich namespace, Pod name, UID, and container metadata. Those fields do not appear automatically just because the code uses SLF4J. Also do not attach `trigger=http` or `trigger=bus` by guessing when the aspect does not know the caller source.

Framework logs or other stack traces can still leak key names or sensitive values even when custom instrumentation limits data. Review logger configurations, redaction, and log access controls across the whole system.

### 7.2 Low-Cardinality Metrics with Clear Denominators

With a Prometheus registry, the `app.config.refresh` timer is typically exported as series such as:

```text
app_config_refresh_seconds_count{outcome="method_success"} 12
app_config_refresh_seconds_sum{outcome="method_success"} 0.845
app_config_refresh_seconds_count{outcome="method_failure"} 1
app_config_refresh_seconds_sum{outcome="method_failure"} 0.122
```

Verify exact names emitted by your registry/backend version. This is an application-registered metric, not a built-in metric name of Configuration Watcher.

Illustrative query to detect failures within 15 minutes:

```promql
sum(
  increase(app_config_refresh_seconds_count{
    outcome="method_failure"
  }[15m])
) > 0
```

Average completion duration over 5 minutes:

```promql
sum(rate(app_config_refresh_seconds_sum[5m]))
/
sum(rate(app_config_refresh_seconds_count[5m]))
```

When no refreshes occur, the denominator is 0 and no meaningful average exists. Do not turn missing data into a conclusion that the system is healthy.

Use only labels with bounded value sets such as `outcome`. Never put attempt IDs, revisions, key lists, `resourceVersion`, exception messages, or Secrets into metric labels. Pod identity usually comes from the scrape target; still monitor series churn caused by rollouts and replica scale.

If adding verification metrics, clarify whether you are counting **check attempts** or **applied changes**. Polling an endpoint 100 times does not mean configuration was applied 100 times. Current-version indicators belong in diagnostic data/logs or a dedicated convergence collector.

### 7.3 Do Not Alert Only on Exceptions

A system might emit no errors simply because no refreshes ever reach the application. Add:

- Alerts when the source changed yet not enough Pods confirmed within the deadline.
- Alerts when the verification endpoint is unreachable or observation data is stale.
- Alerts on notification send failure rate, separate from refresh method failure rate.
- Tracking of how many Pods require verification vs. how many were actually checked.

Do not use "time since last successful refresh is long" as a standalone alert if configuration rarely changes. It is meaningful only when tied to a desired change or a scheduled verification cadence.

## 8. Verifying Per Pod and Measuring Convergence Time

### 8.1 Minimum Cross-Check Table

For change `policy-018`, compile a table from individual observations:

| Pod | Expected Revision | Bean Revision | Verification Status | Conclusion |
| --- | --- | --- | --- | --- |
| Pod A | `policy-018` | `policy-018` | Snapshot readable, values match | Confirmed at observation time |
| Pod B | `policy-018` | `policy-017` | Old snapshot readable | Not yet converged |
| Pod C | `policy-018` | Unknown | Endpoint unreachable | No evidence yet |

Do not count Pod C as succeeded or exclude it from the denominator to hit 100%. Record unavailable, stale, and verified separately.

Fix the target Pod set at check time, along with rules for terminating Pods and new Pods appearing from rollouts. The deployment system may change the target set while configuration is rolling out.

### 8.2 Time Checkpoints

Definitions:

```text
t_source: timestamp when the orchestration system recorded the change successfully
t_verified(pod): timestamp when the Pod was verified to use the desired snapshot
convergence_time: max(t_verified across target Pods) - t_source
```

This is a measurement of the observation workflow, carrying error from polling intervals and clock synchronization. It does not equal refresh method execution time. If checking every 30 seconds, do not report convergence accuracy down to milliseconds.

`observedAt` records when the endpoint produced the observation, not the exact instant configuration took effect. To know which version a specific request used, attach the snapshot revision to that request's telemetry at the appropriate detail level.

### 8.3 Services and LoadBalancers Can Hide Stale Replicas

Calling an endpoint through a Service or Spring Cloud LoadBalancer repeatedly does not guarantee hitting every Pod. Persistent connections, cached instance lists, and selection algorithms can route repeatedly to one replica.

To verify configuration rollout, call instances directly by identity or port-forward each Pod. Using `DiscoveryClient` to find targets must also be cross-checked against the expected Pod set; replicas omitted by discovery do not automatically become verified replicas.

## 9. Controlled Hands-On Procedure

Run these steps in the lab namespace against properly secured endpoints. Replace `<pod-a>` placeholders with actual Pod names.

### Step 1: Record Initial State

```powershell
kubectl -n refresh-lab get pods -l app=order-service -o wide
kubectl -n refresh-lab get configmap order-service -o jsonpath='{.metadata.resourceVersion}'
kubectl -n refresh-lab logs -l app=order-service --since=10m --prefix=true
```

Keep a port-forward open to one Pod in one terminal:

```powershell
kubectl -n refresh-lab port-forward pod/<pod-a> 18081:8080
```

In another terminal, supply the authentication configured for the lab when required:

```powershell
curl.exe -i http://127.0.0.1:18081/actuator/effectiveconfig
```

Record snapshot `policy-017`, `maxItems=20`, and Pod identity. Repeat for remaining replicas via separate port-forwards. Port-forwarding does not bypass Spring Security.

### Step 2: Update the Source and Let Watcher Act

```powershell
kubectl -n refresh-lab edit configmap order-service
```

In a single edit, change `revision` to `policy-018` and `max-items` to `50` inside `application.yml`. Keep valid YAML formatting.

Tail the Watcher Deployment logs using its actual name in your cluster; for example, if the Deployment is named `configuration-watcher`:

```powershell
kubectl -n refresh-lab logs deployment/configuration-watcher --since=10m
```

Check detection timestamp, target application, and dispatch outcomes. Enable time-boxed DEBUG logging if needed to verify namespace, labels, and instance lists. Never conclude the application applied the change solely from Watcher logs.

### Step 3: Confirm Outcomes Inside Each Pod

```powershell
kubectl -n refresh-lab logs pod/<pod-a> --since=10m
curl.exe -i http://127.0.0.1:18081/actuator/effectiveconfig
```

Read both refresh `outcome` and the separate snapshot. Repeat across the entire target Pod set; save verification timestamps to compute convergence.

If you need to separate notification delivery errors from in-app processing errors, you can manually invoke **exactly one Pod**:

```powershell
curl.exe -i -X POST http://127.0.0.1:18081/actuator/refresh
```

No request body with configuration data is needed. This command triggers an additional refresh, not a read operation. Note that manual invocation can alter Watcher experiment results and affects only the port-forwarded Pod.

### Step 4: Test the No-Change Case

After confirming the bean is on `policy-018`, trigger another refresh without changing the source. You may receive `[]`, a `method_success` log, and `changed_key_count=0`.

The takeaway is that "no difference detected" differs from an error. Recreating beans still has lifecycle overhead; do not spam refresh as harmless polling.

### Step 5: Introduce an Invalid Configuration in the Lab

Change `revision` to `policy-019` and `max-items` to `0`. In the sample consumer, range validation lives inside the refresh-scope target's constructor.

You may observe the refresh method complete, followed by `effectiveconfig` reporting `verification_failed` when instantiating the new target. Depending on actual binding mechanisms, listeners, and beans, errors can also surface earlier during refresh; do not expect every application to reproduce one identical failure sequence.

Restore a valid source using a new revision, such as `policy-020` with `max-items=50`. Wait for data to reach the Pod, refresh again, and verify every replica. Editing the source file alone does not prove failed caches or broken targets were replaced.

A rollback is also an update that must be propagated and verified. A failed refresh carries no contract to automatically roll back all Environment changes or all beans to an intact prior state.

## 10. Isolating Failures from Evidence

| Observation | Likely Causes to Check | Next Evidence |
| --- | --- | --- |
| Source changed but no matching Watcher log | Namespace, labels, read/watch permissions, Watcher down | Watcher startup logs and RBAC errors |
| Watcher detects change but finds too few targets | Service name, selector, discovery, unready instances | Instance list and expected Pod set |
| HTTP call gets 401/403 | Authentication, authorization, or CSRF in application | Access/security logs; do not misattribute as binding failure |
| Caller times out; unknown if refresh ran | Slow network or processing still in progress | Pod-side logs, snapshot, and method duration |
| Refresh returns `[]`, bean stays stale | Source not arrived yet, property precedence, duplicate notification | Mounted file, Environment, Pod identity |
| Method success yet snapshot fails | Lazy target creation or consumer validation failed | `errorType` and controlled logs |
| Environment updated, singleton keeps old value | Bean not rebound/refreshed or consumer copied value | Bean lifecycle and real consumer snapshot |
| One Pod updated, one Pod stale | Missed notification, unsynced file, rollout, or local override | Verification table by Pod UID and process version |
| Health `UP` yet wrong config | Current health check does not validate config contract | Snapshot and business verification check |
| No refresh metrics | No invocations, aspect not applied, not scraped, or telemetry lost | Request logs, bean proxying, and metric pipeline |

Values from `/actuator/env` or `/actuator/configprops` can aid deep diagnostics when secured, but do not replace evidence of which parameters the consumer actually uses. Expose them only deliberately and retain proper value masking.

Never wire refresh failures of a shared dependency reflexively into liveness probes. Restarting all replicas can widen an outage without fixing a broken configuration source. If deciding that readiness should depend on valid configuration, explicitly define policies for last-known-good, failed new targets, and in-flight requests.

## 11. Expected Outcomes After This Lesson

An adequate observability design should answer for every change:

1. Which configuration source changed, in which namespace, and what is the expected marker?
2. Which instances did Watcher or Bus target; which targets lack definite outcomes?
3. Did each Pod's refresh call succeed or fail; what was the duration and failure stage?
4. Which snapshot is the verified business bean using, and is the observation still fresh?
5. Are any Pods stale, unreachable, or unverified?
6. If a rollback was required, has the recovery configuration been verified across all targets?

Choose an observability level matching the deployment mechanism actually needed: applications loading configuration only at startup can track versions and rollouts; applications using dynamic refresh need evidence at each stage. Do not add Configuration Watcher, `DiscoveryClient`, or Bus solely to generate telemetry when your configuration update flow does not use them.
