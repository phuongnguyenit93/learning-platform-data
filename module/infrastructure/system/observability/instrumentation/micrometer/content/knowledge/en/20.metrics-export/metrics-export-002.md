# JMX Registry for Observing Measurements in a JVM Environment

Micrometer can export metrics directly to Java Management Extensions (JMX) through `JmxMeterRegistry`. This registry represents application meters as MBeans in the JVM's MBean Server. Administration tools such as JConsole, VisualVM, or a JMX client can connect to the MBean Server to inspect the values published by the application.

The JMX registry is useful when you need to inspect a Java process's metrics directly inside the JVM environment, especially during development, application server operations, or incident investigation. It lets you observe Counter, Gauge, Timer, and DistributionSummary meters without building a separate HTTP endpoint for each meter.

JMX has a per-JVM observation scope. It does not automatically create a historical store or centralized dashboard across multiple machines. If you need cluster-wide metric aggregation, long-term storage, and centralized alerting, combine it with a backend such as Prometheus or another metrics system.

## 1. JMX, MBeans, and MBean Server

JMX is a mechanism for managing and monitoring resources within the JVM. An object published for administration tools to read or invoke is commonly called an **MBean** (Managed Bean).

Three main components:

- **MBean:** a managed object that exposes attributes and operations.
- **MBean Server:** a registry inside the JVM that manages MBeans and allows clients to look them up.
- **JMX client:** a tool or program that connects to the MBean Server to read attributes or invoke exposed operations.

The JVM provides a platform MBean Server obtainable via:

```java
MBeanServer server = ManagementFactory.getPlatformMBeanServer();
```

The JVM and libraries typically register MBeans for runtime information such as memory pools, garbage collectors, threads, and class loading. The Micrometer JMX registry uses the same mechanism to publish application meters.

The data flow can be visualized as:

```mermaid
flowchart LR
    A["Application code<br/>Counter, Gauge, Timer..."]
    B["Micrometer API"]
    C["JmxMeterRegistry"]
    D["JVM MBean Server"]
    E["JMX client<br/>JConsole / VisualVM"]
    F["Operator"]

    A --> B --> C --> D --> E --> F
```

JMX clients read MBeans via the MBean Server. The MBean Server is not a time-series database; history only exists if an external tool periodically reads and stores those values.

## 2. JmxMeterRegistry Converts Meters into MBeans

Micrometer provides the `micrometer-registry-jmx` module. When using `JmxMeterRegistry`, each meter is published according to the registry's JMX structure. The metric name and tags are used to identify the MBean or its attributes within a domain.

For example, the application registers:

```java
Counter.builder("orders.created")
    .tag("channel", "web")
    .register(registry)
    .increment();
```

In a JMX client, you can locate the MBean under the metrics domain and view its corresponding attributes. The exact ObjectName and attribute names depend on the Micrometer version, domain configuration, and how the registry maps meters. Therefore, inspect the actual MBean instead of assuming fixed attribute names.

Meters with different meanings are represented by corresponding attributes:

| Meter | Information typically observed |
|---|---|
| Counter | Count value according to registry semantics |
| Gauge | Current value read from the object |
| Timer | Count, total duration, and distribution statistics if configured and supported |
| DistributionSummary | Count, total of samples, and distribution statistics if configured and supported |

The JMX registry publishes values provided by meters. It does not turn a Gauge into a history of every change, nor does it automatically generate traces for individual requests.

## 3. Adding the JMX Registry to a Project

For a Spring Boot application, add Actuator and the JMX registry to the build.

### Maven

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>

    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-registry-jmx</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

If the project uses Spring Boot dependency management, the Micrometer version is usually managed by Boot. There is no need to pick a separate version for the JMX registry unless the project has a special dependency management decision.

### Gradle

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    runtimeOnly 'io.micrometer:micrometer-registry-jmx'
}
```

When the JMX registry is on the runtime classpath, Spring Boot can auto-configure the corresponding registry. Check startup logs and the MBean Server to confirm the registry was created.

## 4. Configuring Domain and Step Interval in Spring Boot

You can configure JMX export in `application.yml`:

```yaml
management:
  metrics:
    export:
      jmx:
        enabled: true
        domain: com.example.orders.metrics
        step: 1m
```

Meaning:

- `enabled`: enables or disables JMX metrics export.
- `domain`: domain used to group the registry's MBeans.
- `step`: update interval for a step-based registry; the default value depends on the Micrometer/Spring Boot configuration in use.

Choose a distinct enough domain to avoid collisions with other MBeans in the same JVM. If multiple applications or multiple ApplicationContexts share one MBean Server, the domain should clearly identify the owning application or component.

`step` should be chosen based on acceptable update latency and collection overhead. Do not interpret every Counter or Timer value in JMX as a cumulative total since JVM startup if the registry provides per-step measurements. Check the meter semantics and the running version.

## 5. Creating Custom Meters and Common Tags

Once the registry is configured, you can register custom meters just like with any `MeterRegistry`:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import org.springframework.stereotype.Component;

@Component
public class OrderMetrics {

    private final Counter created;
    private final Timer processing;

    public OrderMetrics(MeterRegistry registry) {
        this.created = Counter.builder("orders.created")
            .description("Number of created orders")
            .tag("channel", "web")
            .register(registry);

        this.processing = Timer.builder("orders.processing")
            .description("Order processing duration")
            .tag("operation", "create")
            .register(registry);
    }

    public void recordCreated() {
        created.increment();
    }

    public void process(Runnable operation) {
        processing.record(operation);
    }
}
```

Meters are registered through the `MeterRegistry` provided by Spring Boot. If the application has multiple registries, such as JMX and Prometheus, using the shared registry configured under the composite model allows meters to be forwarded to the appropriate registries.

You can attach common tags to distinguish services and environments:

```java
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.boot.actuate.autoconfigure.metrics.MeterRegistryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MetricsConfiguration {

    @Bean
    MeterRegistryCustomizer<MeterRegistry> commonTags() {
        return registry -> registry.config().commonTags(
            "service", "order-service",
            "environment", "production"
        );
    }
}
```

Common tags help filter and distinguish MBeans across applications or environments. Only use tags with a bounded set of values. Tags containing request IDs, user IDs, or unique transaction codes can cause the number of MBeans to grow very rapidly.

## 6. Using JConsole to Observe Metrics

JConsole is a tool bundled with the JDK to connect to an MBean Server and browse MBeans.

To inspect an application running on the same machine:

1. Start the application with the JMX registry enabled.
2. Run the `jconsole` command from a compatible JDK.
3. Select the application's Java process in the Local Process list.
4. Select the **MBeans** tab.
5. Find the configured domain, for example `com.example.orders.metrics`.
6. Open the MBean corresponding to the metric you want to observe.
7. Read the attributes and verify that values change as the application performs operations.

For example, after calling an order creation API, the `orders.created` Counter should reflect the new recording according to the registry's semantics. When running order processing operations, the Timer attributes will change according to the registry's update interval.

JConsole also lets you observe JVM domains such as `java.lang`, which include memory, threads, and garbage collectors. Do not confuse built-in JVM runtime MBeans with metrics MBeans registered by Micrometer.

## 7. Querying MBeans with Java

You can browse MBeans directly from the platform MBean Server within the same JVM:

```java
import java.lang.management.ManagementFactory;
import java.util.Set;

import javax.management.MBeanAttributeInfo;
import javax.management.MBeanInfo;
import javax.management.MBeanServer;
import javax.management.ObjectName;

public class JmxInspector {

    public static void printMetricsMBeans() throws Exception {
        MBeanServer server =
            ManagementFactory.getPlatformMBeanServer();

        ObjectName pattern =
            new ObjectName("com.example.orders.metrics:*");

        Set<ObjectName> names = server.queryNames(pattern, null);

        for (ObjectName name : names) {
            System.out.println("MBean: " + name);

            MBeanInfo info = server.getMBeanInfo(name);

            for (MBeanAttributeInfo attribute : info.getAttributes()) {
                if (!attribute.isReadable()) {
                    continue;
                }

                Object value = server.getAttribute(
                    name,
                    attribute.getName()
                );

                System.out.printf(
                    "  %s = %s%n",
                    attribute.getName(),
                    value
                );
            }
        }
    }
}
```

This example uses `MBeanInfo` to discover attributes instead of hardcoding attribute names. This is useful because how meters map to ObjectNames and attributes can vary by registry version or configuration.

The snippet uses the platform MBean Server of the currently running JVM. If you want to query a JVM from another process, you need to create a remote JMX connection using `JMXConnectorFactory` and an appropriate `JMXServiceURL`.

## 8. Remote JMX Connections

Remote JMX typically uses RMI for clients to connect to a Java process's MBean Server. The JVM must be launched with appropriate remote management options. Example basic options:

```text
-Dcom.sun.management.jmxremote
-Dcom.sun.management.jmxremote.port=9010
-Dcom.sun.management.jmxremote.rmi.port=9010
-Dcom.sun.management.jmxremote.authenticate=true
-Dcom.sun.management.jmxremote.ssl=true
-Djava.rmi.server.hostname=<private-reachable-hostname>
```

The options above are only a configuration skeleton. Deployment environments must configure accounts, password/access files or an appropriate authentication mechanism, TLS certificates, truststore/keystore, firewalls, and a hostname reachable by clients. RMI may require both the registry port and the RMI server port to be opened properly.

The connection URL typically has the form:

```text
service:jmx:rmi:///jndi/rmi://<host>:9010/jmxrmi
```

You can enter this URL into JConsole in Remote Process mode. In container or Kubernetes environments, pay special attention to the RMI address advertised by the JVM and external-to-container port mapping.

Do not expose remote JMX directly to the Internet or user networks. JMX grants access to internal information and may allow invoking administrative operations depending on the published MBeans. Only allow access from trusted management networks, enable authentication and TLS, restrict connection sources via firewalls or network policies, and use least-privilege accounts.

## 9. Distinguishing Micrometer JMX Registry and Actuator JMX Endpoints

Spring Boot has two JMX-related mechanisms with different purposes:

| Mechanism | Component | Role |
|---|---|---|
| Metrics via JMX | `micrometer-registry-jmx` and `JmxMeterRegistry` | Publishes Counter, Gauge, Timer, and other meters as MBeans |
| Actuator endpoints via JMX | Spring Boot Actuator JMX exposure | Publishes management endpoints such as health or info over JMX |

Example Actuator endpoint exposure configuration:

```yaml
management:
  endpoints:
    jmx:
      exposure:
        include: health,info
```

This configuration controls which Actuator endpoints are exposed over JMX. It does not replace the `micrometer-registry-jmx` dependency and does not enable the metrics registry by itself.

Conversely, adding the JMX registry does not mean all Actuator endpoints are published. Configure both mechanisms according to your needs and only expose the endpoints actually required.

## 10. Domain, ObjectName, and Collision Risks

JMX identifies MBeans by `ObjectName`, consisting of a domain and key properties. Micrometer uses the meter name and tags to construct the corresponding identifier.

If two meters in the same MBean Server produce identical ObjectNames, they can collide upon registration. This easily happens when:

- Multiple registries or ApplicationContexts share a default domain.
- Two applications in the same JVM have identical meter names and tags.
- Tags are dropped or normalized, causing meters to merge into the same identity.
- Domain configuration does not distinguish components sharing the MBean Server.

To reduce risk:

- Choose a dedicated domain for each application or meter group.
- Use metric names with clear semantics.
- Keep tags to a bounded set of operationally useful values.
- Inspect actual ObjectNames in JConsole or via the MBean Server.
- Avoid registering multiple meters of different types under the same identity.

Tags in JMX can also increase the number of MBeans. Controlling cardinality is therefore important even when using JMX solely within a single JVM.

## 11. Does the JMX Registry Store Metric History?

The JMX registry publishes values via the MBean Server for clients to read. The MBean Server itself does not store long-term time series and does not provide historical queries like Prometheus.

If JConsole is open at the current moment, the tool displays the values currently being published. When you close the tool, history is not automatically retained inside the JVM. To retain history, you need a JMX collector or agent that periodically reads MBeans and sends the data to a storage system.

You also need to distinguish the current value of a Gauge from step statistics of a Counter or Timer. A Gauge reflects the value at the time of reading. Step-based meters may provide measurements over the configured window. Check attribute names, units, and step intervals to interpret them correctly.

If the goal is centralized observability, historical storage, computing percentiles across multiple replicas, and setting up alerts, Prometheus or an OTLP registry is usually more suitable. JMX remains valuable for live diagnostics of a single JVM and integration with traditional Java management tools.

## 12. Registry and MBean Lifecycle

With Spring Boot, the registry is managed according to the ApplicationContext lifecycle. When the application shuts down cleanly, the registry is closed and resources it manages are released.

With standalone Java applications, you must close the registry on exit:

```java
import io.micrometer.core.instrument.Clock;
import io.micrometer.core.instrument.Counter;
import io.micrometer.jmx.JmxConfig;
import io.micrometer.jmx.JmxMeterRegistry;

public class StandaloneMetrics implements AutoCloseable {

    private final JmxMeterRegistry registry;
    private final Counter jobsCompleted;

    public StandaloneMetrics() {
        this.registry = new JmxMeterRegistry(
            JmxConfig.DEFAULT,
            Clock.SYSTEM
        );
        this.jobsCompleted = registry.counter("jobs.completed");
    }

    public void recordCompleted() {
        jobsCompleted.increment();
    }

    @Override
    public void close() {
        registry.close();
    }
}
```

If an application creates multiple registries manually, it must manage the lifecycle of each one. Do not create a new registry per request or per business operation. Register meters once and reuse the registry throughout the component's lifecycle.

## 13. Common Pitfalls

| Symptom | Possible cause | How to check or resolve |
|---|---|---|
| Metrics domain not visible in JConsole | Missing JMX registry or no meters registered yet | Check runtime dependency, configuration, and MBean Server |
| JVM MBeans visible but Micrometer MBeans missing | JVM JMX is enabled but Micrometer JMX registry is not configured | Add `micrometer-registry-jmx` and verify the registry |
| MBean domain collision | Multiple components using the same domain and ObjectName | Set distinct domains and check ObjectNames |
| Counter value changes in intervals | Registry is using step-based semantics | Check `step` and meter type |
| Cannot connect via remote JMX | Wrong hostname, RMI port, firewall, or TLS/auth config | Check both registry port and RMI server port |
| Connected but cannot read MBean | Access permissions or MBean lacks readable attributes | Check MBeanInfo and account permissions |
| MBean count grows abnormally | High tag cardinality or meters created continuously | Normalize tags and register stable meters |
| No metric history visible | MBean Server is not a time-series database | Use a collector or storage backend |

## 14. JMX Registry Implementation Checklist

- [ ] Add `micrometer-registry-jmx` to the runtime classpath.
- [ ] Verify Spring Boot or the standalone application creates `JmxMeterRegistry`.
- [ ] Choose a distinct, meaningful domain.
- [ ] Choose a `step` appropriate for update requirements.
- [ ] Register meters once and reuse the registry.
- [ ] Use tags with a bounded set of values to control MBean count.
- [ ] Inspect MBeans using JConsole or a JMX client.
- [ ] Verify ObjectName, attributes, units, and meter semantics.
- [ ] Distinguish the metrics registry from Actuator JMX endpoint exposure.
- [ ] If using remote JMX, enable authentication, TLS, and restrict network access.
- [ ] Close the registry properly in alignment with the application lifecycle.
- [ ] Use a centralized backend if history, dashboards, and alerts across multiple JVMs are needed.

The Micrometer JMX registry brings application metrics into the MBean Server for direct observation by JVM management tools. Proper configuration of domain, step, and tags makes MBeans easy to locate, interpret, and free of collisions. JMX is especially useful when investigating a single Java process; for aggregating across multiple instances and retaining history, forward metrics to an appropriate centralized backend.

## References

- [Micrometer JMX Registry](https://docs.micrometer.io/micrometer/reference/implementations/jmx.html) — configuring and using the JMX registry.
- [Micrometer JmxMeterRegistry API](https://javadoc.io/doc/io.micrometer/micrometer-registry-jmx/latest/io/micrometer/jmx/JmxMeterRegistry.html) — JMX registry API.
- [Java Management Extensions (JMX) Technology](https://docs.oracle.com/javase/8/docs/technotes/guides/jmx/) — MBean, MBean Server, and JMX client architecture.
- [Java Monitoring and Management Using JMX](https://docs.oracle.com/en/java/javase/21/management/monitoring-and-management-using-jmx-technology.html) — administering and monitoring the JVM with JMX.
