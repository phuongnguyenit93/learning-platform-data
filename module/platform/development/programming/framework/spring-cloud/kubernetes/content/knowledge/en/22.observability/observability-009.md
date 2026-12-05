# Avoiding High-Cardinality Labels and Leaking Secrets

In the **Observability** chapter of the **Spring Cloud Kubernetes** module, this lesson teaches how to design telemetry sufficient for incident investigation while keeping time-series counts and sensitive data under control.

An application may use `DiscoveryClient` to find instances, read ConfigMaps/Secrets, call services through Spring Cloud LoadBalancer, and receive notifications from Configuration Watcher. Each component creates opportunities for observability, as well as pathways to leak metadata or configuration into metrics, logs, traces, and Actuator. Choose every published field strictly according to its intended purpose.

## Objectives and Scope

After this lesson, you will be able to:

- Distinguish Kubernetes labels, discovery metadata, and metric labels.
- Estimate the impact of cardinality and recognize unbounded values.
- Design a bounded label set before registering meters.
- Distinguish cardinality reduction from Secret protection.
- Configure appropriate data exposure levels for discovery and Actuator.
- Test with fake canary data to uncover leak paths before using real configuration.

Java examples use Spring Boot 3.5, Java 17 or later, Micrometer 1.15.x, and Spring Cloud Kubernetes 3.3.x with a compatible BOM. Cross-check properties and APIs if your project uses a different release. Configuration snippets are examples for a test application, not live deployments on your cluster.

## 1. Three Types of Labels Easily Confused

| Concept | Where Does It Live? | Role |
| --- | --- | --- |
| Kubernetes label | Metadata of Pod, Service, or other resource | Organizes, selects, and links resources |
| `ServiceInstance` metadata | Data returned by `DiscoveryClient` | Provides information about the target found by the client |
| Metric label/tag | Meter or time-series identifier | Slices measurements by query dimensions |

For example, the Kubernetes label `app.kubernetes.io/name=orders-api` does not automatically become a label on every metric. It can enter telemetry via application code, enrichment mechanisms, or collector/scraper configuration.

If a pipeline copies all metadata from Kubernetes into metric labels, a single deployment change can simultaneously multiply time series and expand published data.

```mermaid
flowchart LR
    Sources["Requests, config, and Kubernetes metadata"] --> App["In-app instrumentation"]
    Sources --> Collector["Collector or scraper enrichment"]
    App --> Signals["Metrics, logs, traces, and Actuator"]
    Collector --> Signals
    Signals --> Store["Backend, queries, dashboards, and alerts"]
```

Protecting only at the dashboard layer is too late to stop data already sent to the backend. Understand the path from source to every destination.

### 1.1. Cardinality Is the Number of Distinct Values

An `outcome` label with three values—`success`, `timeout`, `failure`—has small, predictable cardinality. An `orderId` label taking a new value per order grows continuously with business activity.

Fields that typically must be excluded from metric labels include request IDs, trace IDs, session IDs, emails, full URLs containing IDs or query strings, timestamps, and raw exception messages. Templated URLs such as `/orders/{id}` are far safer than per-order URLs. See [Micrometer: High Cardinality](https://docs.micrometer.io/micrometer/reference/1.15/concepts/high-cardinality-tags-detector.html).

Low cardinality can still be unsafe. A label with only one value that happens to be a password is still a leak. Conversely, a Pod UID is not necessarily a Secret, yet it can generate excessive time series.

### 1.2. Every Label Combination Creates Another Series Identifier

For a metric, you can multiply the value counts of its labels to estimate an upper bound:

```text
6 route templates × 3 outcomes × 4 dependencies × 10 instances = 720 combinations

If you add 20,000 orderIds:
720 × 20,000 = 14,400,000 possible combinations
```

This is an illustrative upper bound; not every combination necessarily occurs in practice. Histograms also generate additional bucket, count, and sum series. Multiple metrics sharing the same label set multiply costs further.

Prometheus identifies a time series by metric name plus its full label set, so unbounded labels create storage and processing overhead. See [Prometheus: Metric and Label Naming](https://prometheus.io/docs/practices/naming/).

Using only a subset of labels in dashboard queries does not erase dimensions that were already collected.

### 1.3. A Small Current Value Set Is Not Enough

A `podName` label might have only three values at a single instant, yet every rollout creates new Pod names. Over a long retention window, the total number of distinct values seen still grows.

The same holds for image digests, commit SHAs, config checksums, or `resourceVersion`. They can be useful for tracing a deployment, but consider storage location and churn frequency before adding them to every metric.

Default scraper labels such as `instance` can also change when Pods are replaced. Removing a custom Pod label does not mean you have eliminated all target-identity churn.

## 2. Establishing an Observability Data Contract

For each metric, define label names, allowed value sets, origin, and expected bounds. Example for measuring dependency calls:

| Field | Illustrative Decision | Rationale |
| --- | --- | --- |
| `application` | Stable application name | Cross-application comparison |
| `environment` | System-defined environment set | Bounded by deployments |
| `namespace` | Namespace in monitored scope | Useful if namespace count is controlled |
| `dependency` | `inventory`, `payments`, `other` | Never accept arbitrary target names from requests |
| `outcome` | `success`, `timeout`, `failure` | Bounded error classification |
| `orderId` | Exclude from metric labels | Grows with order volume |
| `podIp` | Use only in diagnostic details when needed | Addresses change with topology |
| `Authorization` | Exclude from telemetry | May contain credentials |
| Secret values | Exclude from telemetry | Serves no aggregate measurement |

Bounds must be evaluated system-wide. A namespace label that is bounded in a small cluster can grow dramatically when scaling per tenant or spinning up ephemeral environments per Git branch.

### 2.1. Allowlists Must Govern Both Keys and Values

Allowing the key `dependency` alone is insufficient. If its value still comes from `request.getParameter("target")`, callers can inject unbounded new values.

Similarly, renaming a key from `password` to `connection` does not make its contents less sensitive. You must know where data originates and how it is transformed.

An appropriate design rule:

```text
Value in known domain -> map to canonical label
Unknown value         -> "other" or omit the field
Secret data           -> exclude from telemetry at the source
```

Do not concatenate unknown inputs onto `other-` while retaining the raw value; that still creates unbounded labels.

### 2.2. Distinguish Traceability from Metric Labels

Metrics answer aggregate questions such as timeout rate by dependency. Logs or traces may include certain non-secret identifiers for request tracing when governed by appropriate access and retention policies.

Micrometer Observation distinguishes low-cardinality and high-cardinality key-values. High-cardinality does not mean data is kept confidential; that data can still flow into tracing or other handlers. See [Micrometer Observation](https://docs.micrometer.io/micrometer/reference/observation/introduction.html).

Never move passwords, tokens, session cookies, or Secret values into `highCardinalityKeyValue` to "keep them out of metrics." Sampling also does not prevent a sampled span containing a secret from being exported.

## 3. Bounding Labels Directly Inside Instrumentation

The example below creates `learning.dependency.calls` for three dependency groups and three outcome groups. This is a custom lesson metric, not a built-in metric of Spring Cloud Kubernetes.

The Spring Boot application needs Actuator/Micrometer. To export to Prometheus, add the corresponding registry managed by the BOM. This class uses only the Micrometer API and requires no Kubernetes API read permissions.

```java
package com.example.orders;

import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public class DependencyCallMetrics {

    private static final Set<String> DEPENDENCIES =
            Set.of("inventory", "payments", "other");

    private final Map<Key, Counter> counters;

    public DependencyCallMetrics(MeterRegistry registry) {
        Map<Key, Counter> created = new HashMap<>();

        for (String dependency : DEPENDENCIES) {
            for (Outcome outcome : Outcome.values()) {
                Counter counter = Counter.builder("learning.dependency.calls")
                        .tag("dependency", dependency)
                        .tag("outcome",
                                outcome.name().toLowerCase(Locale.ROOT))
                        .register(registry);
                created.put(new Key(dependency, outcome), counter);
            }
        }

        this.counters = Map.copyOf(created);
    }

    public void record(String dependency, Outcome outcome) {
        Objects.requireNonNull(outcome, "outcome is required");

        String normalized = switch (dependency == null ? "" : dependency) {
            case "inventory" -> "inventory";
            case "payments" -> "payments";
            default -> "other";
        };

        counters.get(new Key(normalized, outcome)).increment();
    }

    public enum Outcome {
        SUCCESS, TIMEOUT, FAILURE
    }

    private record Key(String dependency, Outcome outcome) {
    }
}
```

Example usage after a call completes:

```java
metrics.record("inventory", DependencyCallMetrics.Outcome.SUCCESS);
metrics.record("payments", DependencyCallMetrics.Outcome.TIMEOUT);
metrics.record("unexpected-target", DependencyCallMetrics.Outcome.FAILURE);
```

The third call increments `dependency=other`; the string `unexpected-target` is never used as a tag or meter name. The class pre-registers nine combinations and adds zero new combinations per request.

The nine-meter limit applies only to this metric in a single registry with the example's tag configuration. Backends may still add target, common tags, or dimensions injected at other layers.

Never put arbitrary service names from `DiscoveryClient.getServices()`, hostnames, or full instance URIs into tags merely because they are available in memory. First define the stable business dependency groups you need to observe.

### 3.1. Testing That the Mapping Is Bounded

You can unit-test the class in isolation with `SimpleMeterRegistry` and JUnit 5:

```java
package com.example.orders;

import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DependencyCallMetricsTest {

    @Test
    void unknownDependenciesShareOneBucket() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            DependencyCallMetrics metrics = new DependencyCallMetrics(registry);

            for (int index = 0; index < 1000; index++) {
                metrics.record("unknown-" + index,
                        DependencyCallMetrics.Outcome.FAILURE);
            }

            assertEquals(9, registry.getMeters().size());
            assertEquals(1000.0, registry.get("learning.dependency.calls")
                    .tags("dependency", "other", "outcome", "failure")
                    .counter().count(), 0.0);
        }
    }
}
```

This is a learner test example, not a pre-run test in this repository. It verifies meter count and aggregated values rather than merely matching a single formatted string easily coupled to the implementation.

### 3.2. Using MeterFilter as an Additional Guardrail

You can enforce tag budgets on selected metric groups:

```java
package com.example.orders;

import io.micrometer.core.instrument.config.MeterFilter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MetricBudgetConfiguration {

    @Bean
    MeterFilter dependencyTagBudget() {
        return MeterFilter.maximumAllowableTags(
                "learning.dependency.calls", "dependency",
                3, MeterFilter.deny());
    }

    @Bean
    MeterFilter outcomeTagBudget() {
        return MeterFilter.maximumAllowableTags(
                "learning.dependency.calls", "outcome",
                3, MeterFilter.deny());
    }
}
```

The filter applies by meter name prefix and caps distinct tag values within that scope. It does not automatically remap excess values to `other`. When denied, the returned meter is a no-op; measurements for that combination can be lost. See [Micrometer Meter Filters 1.15](https://docs.micrometer.io/micrometer/reference/1.15/concepts/meter-filters.html).

Limitations to remember:

- Capping value count does not validate that values belong to an allowlist. The first three values can still be wrong or sensitive.
- A cap on one tag is not a cap on total meters across the entire registry.
- Filters do not purge already-exported data and do not protect separate logs or traces.
- Monitor denials or missing data via bounded signals; never log the full blocked value verbatim.
- Check filter ordering, especially if an earlier filter accepts meters prematurely.

In-code mapping remains the primary place to control value domains. Additional caps do not replace sanitizing data before registering meters or storing into custom caches.

### 3.3. Do Not Move Dynamic Values into Metric Names

Names like `orders.<orderId>.duration` or `dependency.<host>.calls` still create unbounded metric names even without dynamic tags. Keep metric names static and use only designed dimensions.

Likewise, hashing an ID into another string does not reduce the number of distinct values. Truncating strings may shorten lengths without creating a small, business-meaningful domain.

## 4. Controlling Spring Cloud Kubernetes Metadata

### 4.1. Do Not Copy the Entire ServiceInstance into Telemetry

A log statement such as `log.info("instance={}", instance)` can pull in far more metadata than intended. Copying `getMetadata()` into all meter tags also turns Kubernetes labels into unintended metric dimensions.

Instead of returning or logging the whole object, create a dedicated DTO with approved fields. For instance, an administrative endpoint might return only service alias, visible target count, and read timestamp; detailed IP or UID lists should be exposed only for defined diagnostic needs.

Metadata can carry annotations added by deployment tools, users, or external systems. Never assume metadata is a pre-sanitized safe dataset.

### 4.2. Disable Metadata That Has No Consumer

For applications that only need discovery addresses/ports and where you have confirmed no component consumes those metadata fields, you can configure:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        metadata:
          add-labels: false
          add-annotations: false
          add-ports: false
          add-pod-labels: false
          add-pod-annotations: false
```

These flags govern discovery data, not a global filter across all metrics, logs, or collectors. The property list is documented in [Spring Cloud Kubernetes: Discovery Metadata](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

Do not apply this configuration mechanically if Configuration Watcher, routing, or another tool relies on labels/annotations to locate applications or management endpoints. Identify actual consumers and release versions, retain fields required for functionality, and separately control what enters telemetry.

When monitoring ConfigMap/Secret changes, labels used by Watcher should contain only routing markers or appropriate identifiers, never secret configuration values. Trigger labels are described in [Configuration Watcher 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

### 4.3. Inspect External Enrichment Too

Disabling metadata in `DiscoveryClient` does not stop Prometheus or the OpenTelemetry Collector from reading Kubernetes metadata directly using their own service accounts.

In Prometheus Kubernetes service discovery using role `pod`, selective `relabel_configs` might look like:

```yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_label_app_kubernetes_io_name]
    target_label: workload
```

This is only a label-selection snippet, not a complete scrape job. Never blindly copy every Pod label via a broad `labelmap` rule. Verify renaming, existing labels, and conflict policies in the pipeline. See [Prometheus Configuration: Relabeling](https://prometheus.io/docs/prometheus/latest/configuration/configuration/#relabel_config).

At the same time, never arbitrarily strip target-distinguishing labels just to force series counts down. Merging samples from different processes can corrupt metric semantics. Reducing unnecessary dimensions must preserve measurement identity.

## 5. Secrets Can Escape Their Original Storage

Kubernetes Secrets are for sensitive data; ConfigMaps are for non-secret configuration. Base64 in the `data` field is a data encoding, not an access control protecting contents from anyone who can read it. See [Good Practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

Once an application loads a Secret into environment variables, files, or Spring Environment, that data can flow through ordinary code. A serializer or log call does not inherently know a string originally came from a Secret.

| Leak Path | Example to Avoid | How to Preserve Useful Info |
| --- | --- | --- |
| Metric | Tag containing token or URL with credentials | Use dependency aliases and outcome groups |
| Log | Dumping config, request headers, or bodies | Log event names and approved fields |
| Trace | Attributes containing cookies, tokens, or Secrets | Retain only safe diagnostic attributes |
| Baggage | Propagating auth credentials as observability data | Never put credentials in baggage |
| Custom Actuator | Returning raw configuration objects | Return DTOs with explicitly published fields |
| Kubernetes metadata | Putting passwords into labels/annotations | Keep secrets inside proper Secret mechanisms |
| Error messages | Printing raw connection strings or payloads | Classify errors and sanitize details |

Never treat a "base64-encoded" string, token prefix, or password fingerprint as inherently safe. Hashing also does not eliminate cardinality and can permit guessing low-entropy values. Principles for handling sensitive data in telemetry are discussed in [OpenTelemetry: Handling Sensitive Data](https://opentelemetry.io/docs/security/handling-sensitive-data/).

### 5.1. Avoid Dumping Configurations and Auto-Generated toString Objects

A Java `record` with a password field includes that field in its auto-generated `toString()`. Lombok or code generators must likewise be reviewed when types hold credentials.

Never log entire `@ConfigurationProperties` objects, `PropertySource`s, configuration maps, or environment variable lists to confirm "Secret loaded successfully."

To confirm a refresh operation, log only event metadata:

```java
log.info("event=config.refresh.complete source={} result={}",
        "orders-config", "success");
```

Here `orders-config` is an approved alias in the example, not a configuration value or an arbitrary request-supplied name. When tracking failures, use stable error categories such as `timeout`, `forbidden`, or `parse_error`; never automatically put `exception.getMessage()` into metric labels.

Library stack traces and messages can contain addresses, configuration data, or request details. Choose appropriate storage and sanitization while retaining enough error codes and non-secret context for debugging.

### 5.2. Tracking Config Changes Requires No Secret Values

When investigating ConfigMaps, Secrets, or Configuration Watcher, the useful questions are usually:

- Which change event was received?
- Did the target application receive the notification?
- Did the read/refresh operation succeed, fail, or not yet apply?
- After refresh, does the checked behavior match expectations?

You do not need to print Secret values to answer these questions. To track a specific change, use a non-secret event identifier stored only where permitted. Do not automatically add new revisions to every metric.

Applications that do not read Secrets via the API must not be granted Secret read permissions solely for metrics. For a Watcher that must monitor Secrets, restrict its account, namespace, and scope to actual functional needs. An account with `list` or `watch` on Secrets receives Secret contents in returned resources; that is not a names-only permission.

A functional label selector does not replace access control. Once a copy of a Secret enters annotations, logs, or metrics, RBAC protecting the original Secret resource no longer protects that copy.

## 6. Exposing Actuator Deliberately

Example configuration for a test application needing only health and Prometheus:

```yaml
spring:
  application:
    name: orders-api

management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
    jmx:
      exposure:
        exclude: "*"
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
    health:
      show-details: never
  metrics:
    tags:
      application: orders-api
      environment: lab
```

To provide the Prometheus endpoint, the application needs `micrometer-registry-prometheus` alongside Actuator. The common tags in this example are stable deployment values, not derived from requests. Configuring registries and common tags is described in [Spring Boot Metrics](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html).

`show-values: never` masks values on sanitization-capable endpoints such as `env` and `configprops`. It does not redact contents of custom metrics, logs, traces, `InfoContributor`s, or custom DTOs. See [Spring Boot: Sanitize Sensitive Values](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.sanitization).

Exposure controls which endpoints are published, not HTTP authentication/authorization. A dedicated management port also requires proper network policies and access control.

If Configuration Watcher needs to call `refresh` over HTTP, adjust the exposure list for that capability and secure the path. Never expose all endpoints merely to troubleshoot a Watcher connection error.

A status-only health response still serves properly designed probes. There is no need to return Secret names, connection strings, or config contents to prove a Pod is ready.

## 7. Testing with Fake Data and Monitoring Counts

### 7.1. Check Cardinality in Both Application and Backend

For the metrics class in section 3:

1. Send many unknown dependencies and distinct request identifiers through the test flow.
2. Verify they map onto the designed value set.
3. Confirm meter counts do not grow per input value.
4. Inspect exported output after collector/scraper enrichment adds labels.
5. Perform a rollout to observe target and instance-identity churn.

Assuming Prometheus is running and the metric exports as `learning_dependency_calls_total`, an illustrative query is:

```promql
count by (job, instance) (
  learning_dependency_calls_total{job="orders-api"}
)
```

Adjust metric/job names to your actual exporter and setup. With the example pre-registering nine combinations and no extra dynamic dimensions, expect nine series per target for this counter. A series-count query does not inspect whether tag values contain secrets.

Monitor both active series count and newly appearing series over time. Low instantaneous series count does not rule out churn from rollouts or transient values appearing and disappearing.

### 7.2. Use a Non-Authentic Canary

In an isolated test environment, choose a fake string such as:

```text
CANARY_NOT_A_REAL_SECRET_20261124_A
```

This string must never be used as a real password, token, or credential with actual access. Place it into the test's sensitive-config fixture according to test procedure, then exercise the flows under observation: startup, config reading, failed dependency calls, and refresh.

Verify the canary never appears in metrics, logs, traces, HTTP errors, or unintended management endpoints. Example checking the Prometheus body in memory without printing the body on detection:

```powershell
$canary = 'CANARY_NOT_A_REAL_SECRET_20261124_A'
$encodedCanary = [Convert]::ToBase64String(
    [System.Text.Encoding]::UTF8.GetBytes($canary)
)

$response = Invoke-WebRequest -UseBasicParsing -Uri 'http://localhost:18080/actuator/prometheus'
$body = [string]$response.Content

if ($body.Contains($canary) -or $body.Contains($encodedCanary)) {
    throw 'Canary detected in telemetry; not printing response content'
}
Write-Output 'No canary detected in the inspected response'
```

The URL above assumes you have established an authorized test management tunnel; add authentication per your environment. Never embed credentials inside command URLs.

Checking one response does not prove every pipeline is clean. Cover all replicas, error/refresh moments, automatic agents, trace attributes, events, and relevant log stores. Data can be transformed, so searching for the literal fake string is only part of verification.

Similarly, having `env` unexposed or masked does not prove `prometheus`, `info`, or logs are also sanitized.

### 7.3. Signs Requiring Investigation

| Symptom | Investigation Direction |
| --- | --- |
| Meter count rises with requests | Raw inputs, un-templated URLs, or dynamic metric names |
| Series spike sharply after rollout | Pod/instance/revision churn and scraper enrichment |
| Tag has only a few values yet holds credentials | Broken data contract; cardinality caps do not fix this |
| Discovery disabled metadata yet backend has annotations | Collector or scraper enriches metadata independently |
| Missing measurements after adding a filter | Meters denied or IDs collapsed together |
| Secret appears only on errors | Exceptions, client wire logs, fallbacks, or error responses |
| Secret appears only after refresh | Config logging, events, or newly rebound objects |

## 8. When Real Sensitive Data Exposure Is Found

If real credentials are discovered in telemetry, prioritize stopping the emission source and rotating/revoking credentials according to blast radius. Fixing a tag does not revoke access for a token that has already left the system.

An incident response workflow can include: restricting access to affected data, revoking or rotating credentials, identifying connected backends/remote-writes/exports/replicas, and purging stored data per organizational policy. Never paste exposed values into tickets, chat, or screenshots to describe the incident.

Deleting recent series or editing dashboards does not guarantee historical data, caches, backups, or alert notifications were purged. Verify remediation effectiveness using fake test data and confirmation across all relevant receivers.

## 9. Reinforcement Exercises

1. For a metric with route, outcome, dependency, and instance, tabulate value sets and estimate combinations before and after adding a business ID.
2. Refactor an instrumentation using full URLs to keep only templated routes or defined aliases.
3. Review discovery metadata flags and list which consumers genuinely require each metadata group.
4. Use a fake canary to test error and refresh paths; distinguish Actuator checks from log/trace checks.
5. Explain why hashing tokens, capping tags to three values, or enabling sampling is insufficient to protect Secrets.
6. Design a Configuration Watcher failure diagnostic event carrying enough investigation context without exposing ConfigMap/Secret values.
