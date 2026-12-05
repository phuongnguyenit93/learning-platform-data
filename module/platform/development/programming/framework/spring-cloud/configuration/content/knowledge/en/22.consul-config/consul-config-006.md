# Config Watch, Blocking Queries, and Refresh Events

Spring Cloud Consul Config can watch key prefixes in Consul KV to detect configuration changes. Instead of sending read requests on a short polling loop, Config Watch uses a **blocking query**: the client sends a query with the last observed state index and asks Consul to wait until the data changes or the wait timeout expires. When relevant configuration data changes, Spring Cloud Consul publishes a `RefreshEvent` so the application reloads the Environment.

The key point to understand is that Config Watch does not directly push new values into every bean by itself. It emits a signal so Spring Cloud Context refreshes configuration sources and updates beans that support refresh. Each application instance can run its own watcher, so you must account for long-lived connections, Consul KV read permissions, wait timeouts, and how to verify results on each instance.

## 1. Where Config Watch Fits in the Configuration Flow

Spring Cloud Consul Config reads data from Consul KV and places values into the Spring `Environment`. Config Watch monitors the prefixes the application uses. When data under a prefix changes, the watcher publishes a refresh event; the application then reloads property sources from Consul.

```mermaid
flowchart TD
    A[Operator updates Consul KV] --> B[Consul KV index changes]
    B --> C[Config Watch blocking query wakes up]
    C --> D[Spring Cloud Consul publishes RefreshEvent]
    D --> E[ContextRefresher reloads property sources]
    E --> F[Spring Environment updates]
    F --> G[Supported configuration beans rebind]
    F --> H[RefreshScope invalidates target cache]
    G --> I[Application uses new values]
    H --> I
```

This flow differs from Config Server receiving a webhook or Spring Cloud Bus broadcasting events. Each Config Client connects directly to Consul and watches its own prefixes. No central broker is required to relay events across instances in the basic Config Watch model.

## 2. Enabling Consul Config and Config Data Import

Add the `spring-cloud-starter-consul-config` starter and use a Spring Cloud BOM compatible with your project's Spring Boot version.

Maven example:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-consul-config</artifactId>
    </dependency>
</dependencies>
```

With Spring Boot Config Data, declare Consul using `spring.config.import`. Example:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: production
  config:
    import: "consul:"
  cloud:
    consul:
      host: consul-agent.internal
      port: 8500
      config:
        enabled: true
        prefix: config
        default-context: application
        profile-separator: ","
        format: YAML
        data-key: data
        watch:
          enabled: true
          delay: 1000
          wait-time: 55
```

`consul:` is a required import. If the environment allows the application to start when Consul lacks configuration and safe fallbacks exist, you can use `optional:consul:`. Do not mark a source containing mandatory properties as optional if missing them causes incorrect application behavior.

Spring Boot Config Data does not require `bootstrap.yml`. If the project still enables legacy bootstrap via `spring-cloud-starter-bootstrap`, `spring.cloud.bootstrap.enabled=true`, or `spring.config.use-legacy-processing=true`, bootstrap properties must be placed in `bootstrap.yml` according to the model in use. Avoid mixing the two mechanisms without checking the version.

## 3. Key Structure in Consul KV

Spring Cloud Consul creates property sources by application name, default context, and active profiles. With prefix `config`, application `order-service`, and profile `production`, common contexts include:

```text
config/order-service,production/
config/order-service/
config/application,production/
config/application/
```

The most specific property source is placed at higher precedence than shared sources. Therefore, `order-service,production` can override the same key in `order-service` or `application`.

When using the YAML format, data is stored in the `data` child key of each context:

```text
config/application/data
config/application,production/data
config/order-service/data
config/order-service,production/data
```

Example content at `config/order-service,production/data`:

```yaml
checkout:
  timeout: 5s
  max-retries: 3
```

The prefix, default context, profile separator, and data key can be customized via `spring.cloud.consul.config.*`. If you change any of these conventions, ensure the KV data and application configuration match.

## 4. What Is a Blocking Query?

Consul supports blocking queries on many HTTP APIs. This mechanism uses long polling so clients can wait for potential changes without continuously sending new read requests.

A blocking query typically uses two parameters:

- `index`: the `X-Consul-Index` value the client received from the previous query. It represents the state of the read resource; treat it as an opaque token issued by Consul, and do not interpret it as a configuration version number or perform arithmetic on it.
- `wait`: the maximum duration Consul waits before returning a response, even if no change has occurred.

Consul HTTP API level example:

```http
GET /v1/kv/config/order-service?recurse&index=12345&wait=55s
```

The response includes an `X-Consul-Index` header. The client uses this value for the next query. If the index changes while the request is waiting, Consul returns early; otherwise, the request completes when the `wait` duration elapses.

Spring Cloud Consul manages tracking the index and calling the API. Application developers typically do not need to write HTTP loops or store `X-Consul-Index` in business code.

A completed blocking query response does not necessarily mean data changed. The request can return due to timeout or an idempotent update that did not change the query result. Therefore, do not treat every returned response as a configuration change; the watcher only publishes a refresh when it detects relevant data actually changed.

## 5. Distinguishing `watch.delay` and `watch.wait-time`

The two properties control two different parts of the watcher lifecycle:

| Property | Default per Spring Cloud Consul docs | Unit | Meaning |
|---|---:|---|---|
| `spring.cloud.consul.config.watch.enabled` | `true` | boolean | Enable or disable Config Watch |
| `spring.cloud.consul.config.watch.delay` | `1000` | milliseconds | Fixed delay after the previous execution finishes before starting the next one |
| `spring.cloud.consul.config.watch.wait-time` | `55` | seconds | Maximum time a blocking query waits before returning |

`delay=1000` does not mean the application sends a short read request every second. A single request may wait nearly 55 seconds; only after the request finishes does the scheduler wait for the delay interval before launching the next one. If a change occurs, the blocking query can return early and the next check is scheduled after the delay.

`wait-time` should be smaller than the Consul client's HTTP timeout. The default is 55 seconds while the default client timeout is typically 60 seconds, leaving a buffer for the client to receive the response before the connection times out. If you want a longer wait time, adjust the Consul client/HTTP client timeout accordingly; do not increase `wait-time` in isolation.

Example changing delay while keeping the default wait time:

```yaml
spring:
  cloud:
    consul:
      config:
        watch:
          enabled: true
          delay: 2000
          wait-time: 55
```

Increasing `delay` reduces the frequency of starting a new request after each query completes, but also increases the pause after a response returns. Increasing `wait-time` lets a request wait longer before timing out naturally; it does not make Consul detect changes faster once a change occurs.

## 6. From KV Change to `RefreshEvent`

When the watcher detects that relevant configuration data has changed, Spring Cloud Consul publishes a `RefreshEvent`. This event is equivalent to triggering a refresh through Spring Cloud Context's `/refresh` endpoint.

Refresh reloads supported property sources and updates the Spring `Environment`. Configuration beans with rebinding support can receive new values; `@RefreshScope` beans have their target cache invalidated for the next access.

Example configuration bean:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "checkout")
public class CheckoutProperties {

    private Duration timeout = Duration.ofSeconds(2);
    private int maxRetries = 2;

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public int getMaxRetries() {
        return maxRetries;
    }

    public void setMaxRetries(int maxRetries) {
        this.maxRetries = maxRetries;
    }
}
```

Register the bean via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. When `checkout.timeout` changes in Consul and refresh succeeds, beans supporting rebinding can receive the new value.

For beans that need recreation, you can use `@RefreshScope`:

```java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class CheckoutPolicy {

    @Value("${checkout.timeout:2s}")
    private Duration timeout;

    public Duration timeout() {
        return timeout;
    }
}
```

Not every bean updates automatically. Regular singletons that injected `@Value` at startup may continue holding the old value; structural source changes, active profile changes, or certain stateful resources may require a restart. Verify bean behavior rather than checking only that the watcher emitted an event.

## 7. Watch Is Per-Instance, Not a Central Broadcast

Suppose `order-service` runs three replicas. Each replica has its own Config Watch monitoring the relevant prefixes in Consul.

```mermaid
flowchart TD
    KV[(Consul KV)] --> W1[Watch replica A]
    KV --> W2[Watch replica B]
    KV --> W3[Watch replica C]
    W1 --> R1[Refresh Environment A]
    W2 --> R2[Refresh Environment B]
    W3 --> R3[Refresh Environment C]
```

When data changes, the watchers detect the change and refresh each process independently. This is not a single refresh request sent through a load balancer that propagates to all replicas.

Operational consequences:

- Each instance opens a blocking query to Consul for its configuration scope.
- More instances mean more watchers and long-lived waiting connections.
- An instance that loses connectivity to Consul may miss changes until its watcher recovers.
- Monitor refresh per instance when changes have broad impact.

Spring Cloud Bus is a separate mechanism for distributing events across nodes via a message broker. Basic Config Watch does not need Bus for each instance to directly detect changes in Consul KV. Mechanisms can be combined in an architecture, but avoid creating two redundant refresh flows without reason.

## 8. Watch Scheduler and Resources

Config Watch uses a Spring `TaskScheduler`. By default, Spring Cloud Consul creates a `ThreadPoolTaskScheduler` with a pool size of 1 for the watcher. You can supply a custom `TaskScheduler` using the bean name defined by `ConsulConfigAutoConfiguration.CONFIG_WATCH_TASK_SCHEDULER_NAME` if the application needs tuning.

Do not increase the thread pool simply to make refreshes faster. First measure watcher count, blocking query duration, refresh frequency, and refresh processing time. A single-thread scheduler can suffice because each application only needs to watch one configuration set; if customized, ensure the scheduler is not shared with other long-running tasks that could starve the watcher.

At a scale of thousands of instances, consider total blocking queries, wait expiration distribution, Consul agent/server capacity, network connections, and ACLs. Consul handles blocking queries efficiently when changes are infrequent, but rapid bursts of key updates can wake many watchers simultaneously and put load on both Consul and the applications.

## 9. Modifying, Adding, and Deleting Keys

When adding or updating a key under a prefix the application watches, the watcher can detect the change and trigger a refresh. When deleting a key, final behavior depends on the Spring Cloud Consul version, format, and how property sources are rebuilt. Test key deletion in your exact release train, especially if the old key could still exist in another property source or have a default value in the application.

Example updating a configuration:

```bash
consul kv put config/order-service,production/data "checkout:\n  timeout: 5s\n  max-retries: 3"
```

With YAML data, content is stored under the `data` key per `spring.cloud.consul.config.data-key`. Shell quoting rules differ between Bash and PowerShell; use an input file or an appropriate KV write mechanism to avoid unintended newline transformations.

To delete a key, understand the data structure in use. If an entire YAML document is stored in `data`, deleting one property means rewriting the entire document without that property; if using key-value format, you can delete the individual key. In both cases, check the final property source and beans after refresh.

## 10. Configuration Formats and Impact on Watch

Spring Cloud Consul supports multiple storage layouts:

| Format | Storage layout | When appropriate |
|---|---|---|
| Default key-value | Each property is stored under its own key | Updating individual keys independently |
| `YAML` | One YAML document placed in the context's `data-key` | Managing grouped properties like a configuration file |
| `PROPERTIES` | One properties document placed in `data-key` | Systems currently using properties format |
| `FILES` | YAML/properties files placed into individual keys, often via tools like git2consul | Syncing configuration from a repository by filename conventions |

Watch monitors the relevant prefixes/contexts, so updating any key within that scope can trigger a refresh for applications reading that prefix. With YAML/PROPERTIES format, changing one property usually means updating the entire `data` blob; with key-value, individual keys change separately.

Do not assume that changing only one logical key refreshes only one bean. A refresh event reloads the Environment through a general mechanism; the application must determine which beans depend on those keys and can be hot-reloaded safely.

## 11. Securing Connections and Consul Read Permissions

The application needs permission to read its assigned configuration prefixes. A Consul ACL token can be configured via `spring.cloud.consul.config.acl-token` or the environment's corresponding token injection mechanism.

Example:

```yaml
spring:
  cloud:
    consul:
      host: consul-agent.internal
      port: 8500
      config:
        acl-token: ${CONSUL_CONFIG_ACL_TOKEN}
```

`CONSUL_CONFIG_ACL_TOKEN` must be provided by a secret manager or secure platform injection. Do not commit tokens to Git or store them inside the Consul KV that the token itself grants read access to.

Policies should grant read permission only to the prefixes the application needs, for example:

```hcl
key_prefix "config/application" {
  policy = "read"
}

key_prefix "config/order-service" {
  policy = "read"
}
```

This is an example prefix policy; include actual paths/profiles and check the ACL rules for your Consul version. Do not grant write permission to applications that only need to read configuration. Write permissions should belong to release pipelines or dedicated automation.

In production:

- Use HTTPS/TLS and verify certificates when connecting to the Consul agent.
- Protect ACL tokens and restrict lifetimes/permissions per workload.
- Separate prefixes or namespaces by environment if staging/production isolation is needed.
- Do not put passwords, tokens, or private keys into a property source broader than the application scope.
- Do not publicly expose Actuator `env` or `configprops` since they can leak configuration values.
- Audit KV changes, writer identities, and refresh events.

## 12. Fail-Fast and Temporary Consul Unavailability

`spring.cloud.consul.config.fail-fast` controls behavior when configuration cannot be loaded from Consul during configuration loading. The default is `true`: lookup failures can cause startup to fail. Setting `false` logs a warning and allows the application to continue starting with the remaining configuration sources.

Example development environment with fallback:

```yaml
spring:
  cloud:
    consul:
      config:
        fail-fast: false
```

Do not confuse `fail-fast` with `watch.enabled`:

- `fail-fast` controls errors when fetching configuration.
- `watch.enabled` enables/disables watching for changes after the application has loaded configuration.
- `optional:consul:` in Config Data import determines whether the Consul source is required to complete Config Data import.

If Consul temporarily loses connectivity while the application is running, the watcher cannot detect changes during the outage. The current Environment can continue being used; once connectivity recovers, the watcher can resume querying and pick up new changes. Do not treat this as a guarantee of never missing intermediate states: applications generally care about the current configuration state rather than processing every KV version that existed during an outage.

## 13. Distinguishing Config Watch from Consul Catalog Watch

Spring Cloud Consul has both a configuration watcher and a service catalog watcher. The two watchers serve different purposes:

| Mechanism | Watches | Event/outcome |
|---|---|---|
| Config Watch | Key prefixes in Consul KV | Publishes `RefreshEvent` to reload configuration |
| Catalog Watch | Service list in Consul Catalog | Publishes heartbeat/discovery events when service data changes |

Do not use `spring.cloud.consul.discovery.catalog-services-watch-delay` to tune Config Watch. That property belongs to Service Discovery. Config Watch uses `spring.cloud.consul.config.watch.delay`, `watch.wait-time`, and `watch.enabled`.

## 14. Diagnosing When Changes Do Not Refresh

Check layer by layer instead of merely increasing watcher frequency:

1. Confirm keys were written under the exact prefix/context, application name, and profile.
2. Confirm the application has read permission on that prefix with its active ACL token.
3. Check whether `spring.cloud.consul.config.watch.enabled` is enabled.
4. Check watcher logs, connection errors, HTTP timeouts, and Consul agent/server health.
5. Verify `wait-time` is smaller than the Consul HTTP client timeout.
6. Check whether `RefreshEvent`/refresh logs were emitted after the change.
7. Verify whether the Environment received the new property source.
8. Check whether beans support rebinding or `@RefreshScope`, or still hold old injected values.
9. If multiple replicas exist, inspect each instance individually rather than calling through a load balancer.

| Symptom | Possible cause | Resolution |
|---|---|---|
| Fails to fetch config at startup | Wrong host/port, import, or ACL; Consul unavailable | Check Config Data import, network, token, and fail-fast policy |
| KV changes are not detected | Watch disabled, wrong prefix/profile, or watcher error | Check `watch.enabled`, context paths, and logs |
| Watch requests time out frequently | `wait-time` exceeds HTTP client timeout or unstable network | Align wait-time with client timeout and inspect network |
| Refresh happens slowly | Large delay, blocking query not woken up, or busy scheduler | Check delay, wait-time, Consul index, and scheduler |
| Environment updates but bean keeps old value | Bean does not support refresh or singleton `@Value` keeps startup value | Use appropriate `@ConfigurationProperties`/`@RefreshScope` or restart |
| Only some replicas update | Replica disconnected, different ACL, or inactive watcher | Inspect logs and state of each instance |
| Catalog events appear but config does not change | Confusing Catalog Watch with Config Watch | Watch the right property namespace and refresh-type events |

## 15. Testing Config Watch in a Staging Environment

A controlled test can be run as follows:

1. Start the Consul agent/cluster and confirm the application can read KV.
2. Start two `order-service` replicas with the same application name and `production` profile.
3. Record the initial `checkout.timeout` value in Consul and inspect the bean on both replicas.
4. Update the value in the exact KV context, for example from `2s` to `5s`.
5. Observe watcher logs and when `RefreshEvent` is published.
6. Verify the Environment on both replicas contains the new value.
7. Invoke the business flow to confirm the bean actually uses the new value.
8. Temporarily sever the Consul connection on one replica, change KV, then restore connectivity and observe its ability to catch up to the current state.
9. Test deleting a key in the test environment and verify fallback/defaults for your exact version.

Do not test by writing real passwords or exposing Environment responses. Use non-sensitive values and protected observation endpoints.

## 16. Operational Checklist

- [ ] Application uses the right `spring-cloud-starter-consul-config` and compatible Spring Cloud BOM.
- [ ] `spring.config.import` is declared for Config Data or legacy bootstrap is configured in the proper place.
- [ ] Application name, profile, prefix, default context, and profile separator match keys in KV.
- [ ] Format and `data-key` match the storage layout.
- [ ] `watch.enabled` is intentionally enabled or disabled.
- [ ] `watch.delay` and `watch.wait-time` are tuned for latency and HTTP client timeout.
- [ ] Consul ACL token has read permission only on required prefixes.
- [ ] TLS/certificates are verified.
- [ ] Verified refresh events and actual beans, not just that KV changed.
- [ ] Verified all replicas and behavior during Consul interruptions.
- [ ] Distinguished Config Watch from Catalog Watch.
- [ ] Metrics/logs exist for watcher failures, refresh failures, and configuration application latency.
- [ ] Tested updates, key deletions, timeouts, ACL failures, and connection recovery.

## 17. Learning Outcomes

After this lesson, learners should be able to:

- Explain how Config Watch monitors Consul KV prefixes and publishes `RefreshEvent` on relevant changes.
- Describe blocking queries, `X-Consul-Index`, `index`, and `wait` at the Consul HTTP API level.
- Distinguish `watch.delay` from `watch.wait-time` and choose values appropriate for the HTTP client timeout.
- Configure `spring-cloud-starter-consul-config`, Config Data import, and watch properties.
- Determine contexts by application, profile, default context, and property source precedence.
- Distinguish Config Watch from Catalog Watch and Spring Cloud Bus.
- Explain Environment refresh, bean rebinding, and the limits of singleton `@Value`.
- Design ACLs, TLS, monitoring, and multi-replica testing.
- Diagnose cases where KV has changed but the application has not applied the new configuration.

**Self-check:** `order-service` has `watch.delay=1000` and `watch.wait-time=55`. An operator sees that the application does not send a Consul read request every second and concludes the watcher is hung. Explain how blocking queries work, why those two values do not mean polling every second, how a KV update triggers `RefreshEvent`, and the verification steps when only one of three replicas receives the new value.

## References

- [Spring Cloud Consul — Distributed Configuration and Config Watch](https://docs.spring.io/spring-cloud-consul/docs/current/reference/html/index.html#distributed-configuration-with-consul)
- [Spring Cloud Consul — Common Application Properties](https://docs.spring.io/spring-cloud-consul/docs/current/reference/html/appendix.html)
- [HashiCorp Consul — Blocking Queries](https://developer.hashicorp.com/consul/api-docs/features/blocking)
- [HashiCorp Consul — KV HTTP API](https://developer.hashicorp.com/consul/api-docs/kv)
