# Configuring Registries for Receiving Systems Such as Datadog or InfluxDB

Micrometer can export metrics to many monitoring systems through registry adapters. For Datadog and InfluxDB, the registry actively sends data to the ingestion API on a periodic schedule (push). The application only needs to record meters through `MeterRegistry`; the adapter handles aggregating measurements, converting names/units, and sending batches according to configuration.

Spring Boot Actuator automatically configures the registry when the corresponding adapter is present on the runtime classpath. Configuration typically centers on endpoints, authentication credentials, export interval, and tags identifying the application. For InfluxDB, you must also choose API v1 or v2 and configure the appropriate database or organization/bucket.

In the `OBSERVABILITY_INSTRUMENTATION_MICROMETER` module, configuring the registry is the step that connects counter, gauge, timer, and distribution summary measurements to storage and querying. Treat the registry as part of deployment configuration, while business code works solely with the common Micrometer API.

## 1. Distinguishing Push and Pull Registries

Prometheus typically pulls metrics by scraping each instance's endpoint. Micrometer's Datadog registry and Influx registry use the push model: the application aggregates data periodically and sends it to the receiving system's endpoint.

```mermaid
flowchart LR
    A[Business code] --> B[MeterRegistry API]
    B --> C[CompositeMeterRegistry]
    C --> D[DatadogMeterRegistry]
    C --> E[InfluxMeterRegistry]
    D --> F[Datadog Metrics API]
    E --> G[InfluxDB write API]
```

When an application has multiple registries on the classpath, Spring Boot can add them to a `CompositeMeterRegistry`. A meter recorded through the composite registry is forwarded to the active component registries. Therefore, if you add both Datadog and Influx dependencies, configure them intentionally to avoid sending data to an unprepared backend.

Push registries typically use `step` to define the export interval. Cumulative values of certain meters are aggregated into per-interval data; thus, data at the backend may represent a rate or per-step statistic rather than preserving every single update in application memory.

## 2. Adding Registry Dependencies

With Spring Boot, Actuator provides Micrometer integration and auto-configuration. Add the registry adapter(s) the application needs. Gradle Groovy DSL example:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-datadog'
    runtimeOnly 'io.micrometer:micrometer-registry-influx'
}
```

If using Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-datadog</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-influx</artifactId>
    </dependency>
</dependencies>
```

When using Spring Boot dependency management, there is no need to declare a separate version for registry adapters. Let the Spring Boot BOM manage the Micrometer version compatible with the framework version. If using only one backend, add only that backend's dependency.

## 3. Configuring Datadog

The Datadog registry sends metrics periodically via the Datadog Metrics API. An API key is required to submit metrics. An Application key is optional; when provided, the registry can also send metadata such as meter description, type, and base unit.

For Spring Boot 3.x and later, configuration in `application.yml` can look like this:

```yaml
management:
  datadog:
    metrics:
      export:
        enabled: true
        api-key: ${DATADOG_API_KEY}
        # Optional: uncomment and provide secret if meter metadata needs to be sent.
        # application-key: ${DATADOG_APPLICATION_KEY}
        # Example EU site; select the endpoint matching your account's Datadog site.
        uri: https://api.datadoghq.eu
        step: 30s
  metrics:
    tags:
      application: order-service
      environment: ${APP_ENV:development}
```

If your account uses Datadog US, you can keep the default endpoint `https://api.datadoghq.com`. For other sites such as US3, US5, or EU, choose the right API endpoint matching your organization's site. Do not copy another site's endpoint if your account resides in a different region.

Key properties:

| Property | Role |
| --- | --- |
| `enabled` | Enables/disables Datadog export |
| `api-key` | API key used to ingest metrics; required |
| `application-key` | Optional; supports sending meter metadata |
| `uri` | Datadog site or proxy endpoint |
| `step` | Interval for aggregating and sending metrics |
| `host-tag` | Tag key mapped to Datadog's host field; check default for your Boot/Micrometer version |

The default `step` is usually 1 minute. Setting `30s`, for example, sends more frequently and can increase the number of requests/batches. Choose the interval based on data latency requirements, API limits, and ingest costs.

Micrometer can also send data to DogStatsD using `micrometer-registry-statsd` with `StatsdFlavor.DATADOG`. This is an alternative integration path, often used when the organization already operates the DogStatsD agent or needs to route ingestion through an agent. When choosing directly between the two approaches, Micrometer documentation recommends the Datadog HTTP API as more efficient; DogStatsD can be an option when encountering Metrics API rate limits or when infrastructure architecture requires an agent.

### Common Tags and Host

You should add stable identifying tags such as application, environment, region, and service. Common tags can be configured via Spring Boot as shown above or via `MeterRegistryCustomizer`:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class MetricsCommonTagsConfiguration {
    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
                "application", "order-service",
                "environment", "production");
    }
}
```

The Datadog registry can map a tag key to the host field. Verify the `host-tag` configuration and ensure each instance has an appropriate host identity. Do not use request IDs, order IDs, or full URLs as tags; each distinct value can create an additional time series and increase costs.

## 4. Configuring InfluxDB

Micrometer supports InfluxDB 1.x and 2.x via `InfluxMeterRegistry`. You must identify which API version the InfluxDB server provides because authentication credentials and write targets differ.

### InfluxDB 2.x: Org, Bucket, and Token

InfluxDB 2.x uses an organization and bucket. The token must have write permission on the target bucket. Spring Boot configuration example:

```yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v2
        uri: ${INFLUX_URI:http://localhost:8086}
        org: ${INFLUX_ORG}
        bucket: ${INFLUX_BUCKET:application-metrics}
        token: ${INFLUX_TOKEN}
        step: 1m
        batch-size: 10000
        compressed: true
        connect-timeout: 1s
        read-timeout: 10s
```

Main properties:

| Property | Role |
| --- | --- |
| `api-version` | Selects `v1` or `v2` API |
| `uri` | InfluxDB address, usually defaults to `http://localhost:8086` |
| `org` | Receiving organization, used with v2 |
| `bucket` | Receiving bucket, used with v2 |
| `token` | Authentication token for writing data |
| `step` | Metrics export interval |
| `batch-size` | Maximum number of measurements in a batch request |
| `compressed` | Enables gzip compression for batches |
| `connect-timeout`, `read-timeout` | Time limits for connecting and reading responses |

Micrometer may currently default to v1 if no organization is configured; when `org` is present, the default may switch to v2. Even so, set `api-version` explicitly so configuration is readable and avoids unintended changes when editing org/bucket.

### InfluxDB 1.x: Database and Credentials

InfluxDB 1.x uses a database and can use username/password, retention policy, or an auto-create database option. Example:

```yaml
management:
  influx:
    metrics:
      export:
        enabled: true
        api-version: v1
        uri: ${INFLUX_URI:http://localhost:8086}
        db: application_metrics
        user-name: ${INFLUX_USERNAME:}
        password: ${INFLUX_PASSWORD:}
        retention-policy: metrics_30d
        auto-create-db: false
        step: 1m
```

Only configure properties applicable to the server in use. `db`, `user-name`, `password`, `retention-policy`, and `auto-create-db` belong to the InfluxDB v1 flow; `org`, `bucket`, and token are v2 settings. For production, it is usually best to create databases/buckets and retention policies through infrastructure provisioning workflows, then issue credentials with only the necessary write permissions to the application.

## 5. Choosing Step and Understanding Rate Aggregation

Micrometer's Datadog and Influx registries aggregate data and push periodically. The registry performs rate aggregation for applicable meters, producing per-step data similar to how an agent collects metrics periodically.

`step` is the aggregation/export interval, not the time between two `increment()` calls in business code. For example, with `step: 1m`, the registry sends a batch periodically every minute. A counter incremented 120 times within a step is aggregated according to the semantics supported by the registry/backend; data in Datadog or Influx may be represented as a rate or interval statistic, not necessarily a raw cumulative counter like a Prometheus endpoint.

| Step | Typical impact | Suitable when |
| --- | --- | --- |
| 10–15 seconds | Data reaches backend faster, more batches/requests | Near-real-time observation is needed and the backend allows it |
| 30 seconds | Balances latency and export frequency | Operational dashboards need relatively fast updates |
| 1 minute | Common frequency, fewer requests | General monitoring and minute-level dashboards |

These numbers are reference options, not hard limits. Consider ingest limits, meter count, instance count, and resolution requirements. If the step is too short, network load and request counts increase; if too long, data reaches dashboards more slowly and brief spikes may become harder to observe.

Do not directly compare a cumulative counter from Prometheus with a rate series pushed by a registry to Datadog or Influx without verifying semantics and units. When switching backends, check how the adapter maps counters, timers, distribution summaries, and percentiles.

## 6. Multiple Registries Can Be Enabled Simultaneously

Spring Boot detects registry adapters on the runtime classpath and adds them to a composite registry. If you need to send to both Datadog and InfluxDB simultaneously, you can keep both dependencies and their respective configurations. The same meter will be forwarded to both registries.

If you want to disable a registry even though its dependency is present:

```yaml
management:
  datadog:
    metrics:
      export:
        enabled: false
```

You can disable all registries by default and explicitly enable the needed backend:

```yaml
management:
  defaults:
    metrics:
      export:
        enabled: false
  datadog:
    metrics:
      export:
        enabled: true
        api-key: ${DATADOG_API_KEY}
  influx:
    metrics:
      export:
        enabled: false
```

When configuring multiple registries, decide which backend is the primary data source for dashboards/alerts, avoid unexpected duplicate data transmission, and monitor ingest costs at each destination. Do not manually create another registry of the same type if Spring Boot already auto-configures it, as this can lead to duplicate metric exports.

## 7. Java Configuration Without Spring Boot

Standalone Java applications can create registries directly using config interfaces. Example with Datadog:

```java
import java.time.Duration;

import io.micrometer.core.instrument.Clock;
import io.micrometer.datadog.DatadogConfig;
import io.micrometer.datadog.DatadogMeterRegistry;

DatadogConfig config = new DatadogConfig() {
    @Override
    public String apiKey() {
        return System.getenv("DATADOG_API_KEY");
    }

    @Override
    public String uri() {
        return "https://api.datadoghq.eu";
    }

    @Override
    public Duration step() {
        return Duration.ofSeconds(30);
    }

    @Override
    public String get(String key) {
        return null;
    }
};

DatadogMeterRegistry registry = new DatadogMeterRegistry(config, Clock.SYSTEM);
```

With InfluxDB 2.x:

```java
import java.time.Duration;

import io.micrometer.core.instrument.Clock;
import io.micrometer.influx.InfluxConfig;
import io.micrometer.influx.InfluxMeterRegistry;

InfluxConfig config = new InfluxConfig() {
    @Override
    public String uri() {
        return System.getenv().getOrDefault(
                "INFLUX_URI", "http://localhost:8086");
    }

    @Override
    public String org() {
        return System.getenv("INFLUX_ORG");
    }

    @Override
    public String bucket() {
        return System.getenv("INFLUX_BUCKET");
    }

    @Override
    public String token() {
        return System.getenv("INFLUX_TOKEN");
    }

    @Override
    public Duration step() {
        return Duration.ofMinutes(1);
    }

    @Override
    public String get(String key) {
        return null;
    }
};

InfluxMeterRegistry registry = new InfluxMeterRegistry(config, Clock.SYSTEM);
```

These are minimal configuration examples; real applications must manage the registry lifecycle and close the registry when the process exits. Do not hardcode API keys or tokens in source code. Config interfaces have many default properties; you can read from a property source instead of simply returning `null` in `get(String key)`.

## 8. Securing Credentials and Transport

Datadog API keys, application keys, and InfluxDB tokens are sensitive information. Place them in a secret manager, environment variables, or the deployment platform's secret injection mechanism. Do not commit real values to `application.yml`, sample config files, or logs.

Some principles:

- Issue API keys/tokens with only the necessary metrics ingest/write permissions.
- Use HTTPS when sending data over untrusted networks.
- Do not print credentials or full request headers in logs when handling export errors.
- Rotate keys/tokens according to organizational procedures and update runtime secrets.
- Use `enabled: false` in profiles that do not require export or when running unit tests.
- Separate endpoints and credentials across dev, staging, and production environments.

A Datadog application key does not replace the API key used to send metrics. It is optional information for metadata; only provide it when needed and with appropriate permissions.

## 9. Naming, Tags, and Cardinality

Registries may convert canonical names and units to backend conventions. Before deploying, inspect how timer, counter, and distribution summary names are mapped, especially when dashboards depend on exact names.

Tags should be stable dimensions with a bounded set of values:

- `application`, `environment`, `region`, `instance`.
- `operation`, `outcome`, `method`, or `status` with a bounded vocabulary.
- `client` or `pool` if the number of clients/pools is controlled.

Avoid tags containing user IDs, order IDs, request IDs, full URLs, exception messages, or user-supplied input. Each tag combination can create an additional series or point dimension at the backend, increasing storage volume and query costs.

With Datadog, check cardinality and custom metrics limits according to your plan/organization. With InfluxDB, tags are indexed and can increase series count if a tag has too many unique values. Put detailed identifying data into logs or traces; use metrics to observe aggregated trends.

## 10. Verifying the Registry Exports Successfully

Because Datadog and InfluxDB use push, the Actuator `/actuator/metrics` endpoint only shows that meters are managed inside the application; it does not prove the backend has received batches. Check both the application side and the receiving system side.

Verification workflow:

1. Confirm the registry dependency is on the runtime classpath.
2. Check profiles and properties to ensure the registry has `enabled: true`.
3. Verify the API key/token, URI, org/bucket, or database match the environment.
4. Start the application and check logs for no authentication, DNS, TLS, or timeout errors during publish.
5. Trigger several business operations so counters/timers change.
6. Wait at least one `step` interval for the registry to send the first batch.
7. Query Datadog Metrics Explorer or InfluxDB UI/Flux to confirm the metric appears.
8. Check whether tags, unit, timestamp, and values match the registry's semantics.

With InfluxDB 2.x, verify the bucket and organization in the query. With InfluxDB 1.x, verify the database and retention policy. With Datadog, verify the correct account/site, host, and tag filters. If meters appear in Actuator but the backend has no data, check the registry's logs and network/credential configuration.

## 11. Troubleshooting Common Errors

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| No metrics visible in Datadog | Missing API key, wrong site URI, registry disabled, or send interval not yet reached | Check `api-key`, `uri`, `enabled`, `step`, and publish logs |
| Datadog reports unauthorized | Invalid API key or belongs to a different site | Check key and site endpoint; application key does not replace API key |
| InfluxDB v2 rejects writes | Wrong org/bucket or token lacks write permission | Check `api-version`, `org`, `bucket`, token permissions |
| InfluxDB v1 database missing | Database does not exist and auto-create is disabled | Create the database beforehand or configure `auto-create-db` per policy |
| Backend has data under a different name | Registry applies naming convention or unit conversion | Inspect actual exported name and base unit |
| Counter value does not look like Prometheus | Datadog/Influx registries perform per-step rate aggregation | Check adapter semantics and time-based units |
| Data arrives slowly | Long step or batches are only sent periodically | Check step and query timing |
| Duplicate data appears | Multiple registries of the same type created or sent via multiple pipelines | Check composite registry and agent/Telegraf configuration |
| High ingest/series costs | High-cardinality tags or too many meters | Reduce tag dimensions, normalize values, and apply MeterFilter |

## 12. Project Configuration Workflow

When integrating Datadog or InfluxDB, follow this sequence:

1. Identify the target backend, API version, site/URI, and authentication model.
2. Add the right registry dependency and let the BOM manage versions.
3. Configure the registry via properties matching the Spring Boot version in use.
4. Store API keys/tokens in a secret manager or environment variables.
5. Choose `step` according to data freshness requirements and ingest limits.
6. Define stable common tags and control cardinality.
7. Confirm the registry is auto-configured with no duplicate registries.
8. Start the application, wait for the export batch, and verify data at the backend.
9. Re-test when changing Micrometer versions, endpoints, naming conventions, or step settings.

Note on Spring Boot versions: examples under `management.datadog.metrics.export` and `management.influx.metrics.export` apply to Spring Boot 3.x and later. In Spring Boot 2.x, legacy registry configuration prefixes reside under `management.metrics.export.datadog` and `management.metrics.export.influx`. When upgrading the framework, update prefixes according to the documentation for the exact version instead of copying old YAML files verbatim.

Datadog and InfluxDB can both receive metrics directly from Micrometer via push registries. Datadog requires an API key and matching site endpoint; InfluxDB requires configuring the right v1/v2 API along with the corresponding database or org/bucket and credentials. When dependencies, authentication configuration, export intervals, and tag schemas are managed consistently, application meters can be exported and queried reliably in the monitoring system.

## References

- [Spring Boot 3.5: Metrics and registry auto-configuration](https://docs.spring.io/spring-boot/3.5/reference/actuator/metrics.html)
- [Micrometer Datadog Registry](https://docs.micrometer.io/micrometer/reference/implementations/datadog)
- [Micrometer Influx Registry](https://docs.micrometer.io/micrometer/reference/implementations/influx)
