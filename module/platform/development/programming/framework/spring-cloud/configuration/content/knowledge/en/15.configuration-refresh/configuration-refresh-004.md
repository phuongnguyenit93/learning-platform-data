# EnvironmentChangeEvent and ConfigurationProperties Rebinding

When centralized configuration changes, the Spring Cloud Config Client must bring the new values into the `Environment` and update the beans using that configuration. This involves multiple steps: the client reloads configuration, compares changed keys, publishes `EnvironmentChangeEvent`, rebinds `@ConfigurationProperties` beans, and refreshes `@RefreshScope` beans.

These steps are related but distinct. `EnvironmentChangeEvent` notifies which keys have changed; `ConfigurationPropertiesRebinder` updates rebindable configuration beans; `RefreshScope` evicts cached instances so new instances are created on the next access. Understanding each component's role helps applications update configuration at the right time and avoids assuming that every singleton automatically reinitializes itself after a refresh.

## Learning Objectives

After this lesson, you will be able to:

- Describe the refresh flow from the Config Server to the Config Client's `Environment`.
- Explain the contents and role of `EnvironmentChangeEvent`.
- Explain how `ConfigurationPropertiesRebinder` updates configuration beans.
- Distinguish between rebinding and bean recreation via `@RefreshScope`.
- Identify cases where `@Value`, immutable configurations, and singleton beans require special handling.
- Trigger a refresh via Actuator and secure the management endpoint.
- Test, observe, and roll back a configuration change in a running application.

## 1. Big Picture of a Refresh

Suppose `catalog-service` is using a search timeout of `3s`. The operations team changes the value in Git to `2s`. The Config Server has picked up the new revision, and the client is instructed to refresh. Afterward, the application needs to update its configuration objects and the components that depend on the timeout.

High-level flow:

```mermaid
flowchart TD
    A[Git repository has new config commit] --> B[Config Server serves new revision]
    B --> C[Config Client reloads Environment]
    C --> D[Compare old and new Environment]
    D --> E[EnvironmentChangeEvent with changed key set]
    E --> F[ConfigurationPropertiesRebinder rebinds config beans]
    E --> G[Custom listeners handle relevant keys]
    C --> H[RefreshScope invalidates cached targets]
    H --> I[Refresh-scoped bean recreated on next access]
```

A refresh can generally be understood through these components:

| Component | Role |
|---|---|
| `ContextRefresher` | Coordinates reloading the configuration environment and refreshing the scope. |
| `Environment` | Holds `PropertySource`s and configuration values looked up by the application. |
| `EnvironmentChangeEvent` | Announces keys whose values changed after the Environment was updated. |
| `ConfigurationPropertiesRebinder` | Rebinds beans registered with `@ConfigurationProperties`. |
| `RefreshScope` | Clears cached target beans so a new instance is created on the next access. |
| Application listeners | Update caches, routers, or state dependent on the changed keys. |

Refresh does not mean recreating the entire `ApplicationContext`. Only supported mechanisms and beans are updated through this process.

## 2. ContextRefresher Updates the Environment

In Spring Cloud Context, `ContextRefresher` coordinates the refresh process. When invoked, it instructs the corresponding Config Data or bootstrap mechanism to reload configuration sources, produce a new set of values, and compare them against the current Environment.

Conceptually, the process consists of:

1. Capturing the current configuration state.
2. Reloading configuration sources, including the Config Server if the client is configured to fetch remote sources.
3. Comparing old and new values to determine the set of changed keys.
4. Updating the application's Environment.
5. Publishing an `EnvironmentChangeEvent` carrying the set of changed keys.
6. Refreshing `RefreshScope` so cached target beans can be recreated.

Implementation details vary across Spring Cloud versions and whether the application uses Config Data import or the legacy bootstrap context. Do not mix configurations from both mechanisms; use the release train compatible with your project's Spring Boot version.

An important point: the Config Server must see the new revision before the client reloads configuration. If the Config Server's Git backend is inside its `refresh-rate` window and still serving an old local clone, a client refresh may receive old values again. When investigating, check the server-side Environment API first before calling refresh on the client.

## 3. What Information Does EnvironmentChangeEvent Carry?

`EnvironmentChangeEvent` is a Spring application event used by Spring Cloud Context to announce that properties in the Environment have changed. The event provides the set of changed key names via `getKeys()`.

For example, a refresh might publish an event containing:

```text
catalog.search.timeout
catalog.search.base-url
catalog.cache.ttl
```

Listeners can use this key set to decide which components need updating. A listener does not need to react to every refresh; it can ignore the event if none of the keys fall within its scope.

The event is only a notification. Creating and publishing an `EnvironmentChangeEvent` yourself does not call the Config Server, does not load Git, and does not modify values in the Environment. For changes to take effect, the sources/Environment must first be updated via the proper process, and only then is the event published so consumers can react to the change.

### Listening to the Event in the Application

You can use `@EventListener` to handle keys belonging to a component's scope:

```java
import org.springframework.cloud.context.environment.EnvironmentChangeEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class SearchConfigurationListener {

    @EventListener
    public void onEnvironmentChange(EnvironmentChangeEvent event) {
        boolean searchChanged = event.getKeys().stream()
            .anyMatch(key -> key.startsWith("catalog.search."));

        if (searchChanged) {
            // Mark cache or search client configuration as needing update.
        }
    }
}
```

Listeners should perform short, idempotent work and must not depend on an arbitrary execution order between listeners. Avoid long remote service calls, large migrations, or non-repeatable tasks inside a synchronous event callback.

## 4. What Does ConfigurationPropertiesRebinder Do?

Spring Boot binds properties into `@ConfigurationProperties` beans. In Spring Cloud Context, `ConfigurationPropertiesRebinder` listens for environment changes and rebinds registered configuration beans.

This is useful when a bean holds a structured group of configurations. Instead of reading individual strings with `@Value`, the application can group related keys into an object with clear data types, validation, and naming conventions.

Example configuration:

```yaml
catalog:
  search:
    base-url: https://search.internal.example
    timeout: 3s
    retry-count: 2
```

Mutable configuration bean:

```java
import java.net.URI;
import java.time.Duration;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "catalog.search")
public class SearchProperties {

    @NotNull
    private URI baseUrl;

    @NotNull
    private Duration timeout = Duration.ofSeconds(3);

    @Min(0)
    private int retryCount = 2;

    public URI getBaseUrl() {
        return baseUrl;
    }

    public void setBaseUrl(URI baseUrl) {
        this.baseUrl = baseUrl;
    }

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public int getRetryCount() {
        return retryCount;
    }

    public void setRetryCount(int retryCount) {
        this.retryCount = retryCount;
    }
}
```

Register the bean via `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(SearchProperties.class)` on a configuration class. When `catalog.search.*` keys change and the refresh process publishes the event, the rebinder can bind the new values into this bean.

This example uses Spring Boot 3 Jakarta Validation; Spring Boot 2 projects typically use the `javax.validation` namespace. A compatible validation provider, usually provided via `spring-boot-starter-validation`, is required for annotations such as `@NotNull` and `@Min` to actually be enforced.

### Bean Depending on SearchProperties

```java
import java.time.Duration;
import org.springframework.stereotype.Service;

@Service
public class SearchRequestPolicy {
    private final SearchProperties properties;

    public SearchRequestPolicy(SearchProperties properties) {
        this.properties = properties;
    }

    public Duration timeout() {
        return properties.getTimeout();
    }
}
```

In this example, the service holds a reference to the `SearchProperties` bean and reads the property when needed. When the mutable configuration bean is rebound, subsequent calls see the new value. If the service copied the timeout into a private field in its constructor, that copied field will not automatically change just because the source bean was rebound.

## 5. The Rebinding Process and Its Limitations

Rebinding means the binder runs again on an existing configuration bean to update its properties from the new Environment. For mutable JavaBeans with setters, new values can be written into the same instance.

Rebinding does not automatically resolve every dependency in the application:

- A service that copied a configuration value into a private field may still hold the old value.
- A library that constructed a client or connection pool in a constructor may not re-read properties after the configuration bean changes.
- A singleton bean outside refresh scope still keeps its current instance.
- Certain properties that only take effect during startup cannot be safely applied via rebinding.
- Binding or validation failures may prevent the update from completing as expected; check logs and endpoint responses.

For configurations requiring consistency across multiple properties, design the bean to receive configuration as a valid atomic unit. Do not let one listener update half of the state and then run operations that depend on the other half. If the entire dependent object must be rebuilt, consider `@RefreshScope` or a controlled configuration replacement mechanism.

## 6. `@Value` Does Not Automatically Rebind in Regular Singletons

`@Value` is resolved when the bean is created and dependency injection runs. A regular singleton with a `@Value` field is not automatically re-injected just because an `EnvironmentChangeEvent` is published.

Example:

```java
import java.net.URI;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class SearchEndpointHolder {
    @Value("${catalog.search.base-url}")
    private URI baseUrl;
}
```

If `SearchEndpointHolder` is a regular singleton, the `baseUrl` field usually keeps the value injected at initialization. If the component needs to use new values, choose one of these approaches:

- Move the configuration group to `@ConfigurationProperties` to leverage the rebinding mechanism.
- Place the bean needing recreation in `@RefreshScope`.
- Read the value from `Environment` at the time of use if dynamic lookup fits the design.

Avoid scattering `Environment.getProperty()` across business code to bypass configuration design. For structured configuration, `@ConfigurationProperties` generally provides clearer type management and validation.

## 7. `@RefreshScope` Recreates Beans When Needed

`@RefreshScope` provides a special scope for beans that can be refreshed. Spring places a proxy wherever the bean is injected. When the refresh scope is refreshed, the cached target instance is evicted; the next call through the proxy creates a new target instance from the current Environment.

Example of an HTTP client constructed from search configuration:

```java
import java.net.URI;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;

@Component
@RefreshScope
public class RemoteSearchGateway {
    private final SearchProperties properties;
    private final WebClient webClient;

    public RemoteSearchGateway(SearchProperties properties) {
        this.properties = properties;
        this.webClient = WebClient.builder()
            .baseUrl(properties.getBaseUrl().toString())
            .build();
    }

    public URI baseUrl() {
        return properties.getBaseUrl();
    }
}
```

After the refresh scope is refreshed, the old target is destroyed according to the scope's lifecycle. On the next call, Spring creates a new `RemoteSearchGateway`, and the constructor receives the current configuration. This is appropriate when a bean needs to rebuild a resource from new configuration values, such as an HTTP client or router. The example uses Spring WebFlux `WebClient`; if your project uses a different HTTP client, substitute the corresponding implementation.

The bean must be proxyable under the proxy mechanism used by your project. With class-based proxies, avoid declaring the class or proxied methods as `final`. Verify that the old target closes or releases resources properly when evicted from scope.

### How Do Rebind and RefreshScope Differ?

| Mechanism | Effect | When to use |
|---|---|---|
| `ConfigurationPropertiesRebinder` | Rebinds properties on a registered configuration bean | Mutable configuration bean that needs to receive new values. |
| `@RefreshScope` | Evicts the cached target and creates a new instance on next access | Bean must re-run its constructor or reinitialize resources. |
| Regular singleton | Keeps the existing instance | Used for components that do not need runtime updates. |

`@RefreshScope` is not an annotation to place arbitrarily on every bean. Recreating clients, pools, or resources can be costly and requires closing old resources cleanly. Apply it only to beans whose lifecycle can be safely recreated.

## 8. Immutable Configuration and Constructor Binding

Immutable or constructor-bound `@ConfigurationProperties` classes do not have setters for the rebinder to update individual fields like mutable JavaBeans. If the object must change with runtime configuration, you must choose a mechanism capable of recreating the configuration object itself from the new Environment and supported by your release train, or use a rolling restart. Do not assume that merely placing a bean that depends on a record inside refresh scope will automatically recreate that singleton record.

Example of a configuration record:

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "catalog.search")
public record SearchSettings(URI baseUrl, Duration timeout) {}
```

Records are suitable when you want an immutable configuration model after binding. If the application requires updating this record at runtime, verify how bean registration and scope are supported in your project's release train. Do not assume the rebinder can invoke setters on a record.

If updating the record at runtime is required, verify the constructor-binding support mechanism of the release train in use. A `@RefreshScope` wrapper alone is not enough if it continues injecting the same old singleton record. You can recreate the entire structure containing the record using a supported refresh mechanism, or use a rolling restart if you cannot guarantee the new instance receives the right configuration.

## 9. Triggering Refresh with Actuator

In applications using Spring Cloud Config Client, the refresh endpoint is typically provided through Spring Cloud Context alongside Spring Boot Actuator. Compatible dependencies are required, usually including the Config Client starter and the Actuator starter.

Allow exposing the `refresh` endpoint over HTTP:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

After the Config Server serves the new configuration, send a POST to the endpoint:

```bash
curl -X POST \
  -H "Authorization: Bearer ${ACTUATOR_TOKEN}" \
  https://catalog-service.internal/actuator/refresh
```

The endpoint can return the list of changed keys, for example:

```json
[
  "catalog.search.timeout",
  "catalog.search.base-url"
]
```

An empty list typically indicates no differing keys were detected during that refresh. It does not prove that the Git commit does not exist; check the Config Server response, label, and backend revision before drawing conclusions.

The endpoint path can change depending on `management.endpoints.web.base-path` or a separate management port. Some deployment configurations may also disable the endpoint. Confirm the URL and access permissions in the actual environment.

## 10. Securing the Refresh Endpoint

Refresh can alter the behavior of an application serving live traffic. Unauthorized access to the endpoint could cause clients to load unexpected configuration or recreate many beans simultaneously.

Apply these principles:

- Do not expose `refresh` publicly on the Internet.
- Use Spring Security to require authentication and dedicated authorization for management endpoints.
- Prefer HTTPS/TLS and restrict access via a management network or internal gateway.
- Do not share management tokens between human users and pipelines.
- Audit who called refresh, when, and the change outcome without exposing configuration values.
- Expose only the Actuator endpoints truly needed.

Adding `refresh` to the exposure list alone does not configure authentication. Protection must be enforced in the security filter chain and the system's network layer.

## 11. Distinguishing Refresh, EnvironmentChangeEvent, and Spring Cloud Bus

Three concepts often appear together yet perform different jobs:

| Component | Scope | Responsibility |
|---|---|---|
| Refresh endpoint | One Config Client instance | Instructs the instance to reload Environment and run the local refresh workflow. |
| `EnvironmentChangeEvent` | Instance's ApplicationContext | Announces changed keys so rebinders and listeners can react. |
| Spring Cloud Bus | Multiple broker-connected instances | Distributes refresh events to other applications/instances. |

If there are 20 instances, calling `/actuator/refresh` on one instance refreshes only that instance. To distribute the event to multiple instances, you can use Spring Cloud Bus and the corresponding bus refresh endpoint. Each instance receiving the event must still run its local refresh workflow and handle its own `EnvironmentChangeEvent`.

Bus does not replace Git fetch on the Config Server. If the server is still serving an old revision, all clients instructed to refresh may still receive old configuration. The release workflow should confirm the server sees the new revision before broadcasting mass refresh events.

## 12. Which Properties Can Be Updated at Runtime?

Not all properties can be safely changed while an application is running. Updatability depends on how beans use the property and whether resources can be recreated.

| Configuration type | Updatability | Notes |
|---|---|---|
| Values in mutable `@ConfigurationProperties` beans | Rebindable | Beans and consuming code must read new values rather than copying stale state. |
| Logging levels supported by Spring Cloud | Updatable | Distinguish changing a level from replacing the entire logging configuration. |
| `@RefreshScope` beans | Target recreatable | Check lifecycle, proxying, and old resources. |
| `@Value` fields in regular singletons | Not updated automatically | Requires refresh scope or an alternative access design. |
| Server port, listener setup, or bootstrap properties | Usually requires restart | Consumed during infrastructure initialization. |
| Connection pools or third-party clients | Depends on implementation | Requires a safe mechanism to close and recreate resources. |

If a change affects listening sockets, thread pools, schemas, or external resources, refreshing a single bean may not be sufficient. For such changes, a rolling restart is generally more predictable and safer.

## 13. Handling Errors During Refresh

A refresh can fail at multiple stages:

1. The Config Server is unreachable or returns an old revision.
2. The Config Data loader fails to load a required configuration source.
3. The new value cannot be converted to the target Java type.
4. `@ConfigurationProperties` validation fails.
5. A custom listener throws an exception or fails a secondary operation.
6. A refresh-scoped bean cannot be reinitialized because the new endpoint, credentials, or resources are invalid.

Monitor Config Client logs, HTTP results from the refresh endpoint, the set of changed keys, and bean state after refresh. Do not log secret values when diagnosing root causes.

For critical configurations, validate data prior to release. For example, endpoints must be valid URIs, timeouts must be positive, and retry counts must stay within bounds. Validation catches errors before configuration is rolled out to multiple instances.

## 14. Testing Rebinding and Refresh Scope

An integration test should verify both values in the Environment and bean behavior:

- Set an initial value for `catalog.search.timeout`.
- Create the context and verify the `SearchProperties` bean receives the initial value.
- Update the configuration source using a suitable test mechanism and trigger the refresh workflow.
- Verify the event contains the exact changed keys.
- Verify the mutable `@ConfigurationProperties` bean receives the new value.
- Verify the `@RefreshScope` bean is recreated when accessed through its proxy after refresh.
- Verify regular singletons are not unintentionally recreated.
- Test invalid new values and how the system reports errors.

For custom listeners, test that the listener reacts only to the required key namespace and can handle repeated events safely. Avoid writing listeners that depend on the execution order of other listeners.

## 15. Operating a Configuration Change

A controlled rollout workflow for `catalog-service` could be:

1. Create a pull request changing `catalog.search.timeout` from `3s` to `2s` in Git.
2. Review the change and run structure, type, and validation checks.
3. Merge or create an approved configuration tag.
4. Confirm the Config Server has fetched the new revision via the Environment API.
5. Call `/actuator/refresh` on a canary instance.
6. Verify `EnvironmentChangeEvent`, configuration beans, the search client, and metrics.
7. If results meet expectations, broadcast a refresh event via Bus or refresh remaining instances in rollout waves.
8. If an error occurs, restore the previous configuration revision and refresh again following the same workflow.

Do not perform bulk refreshes before confirming the Config Server is serving the desired revision. Record the revision, refresh timestamp, and verification results for traceability if an incident occurs.

## 16. Key Takeaways

- `ContextRefresher` coordinates reloading the Environment and refreshing the refresh scope.
- `EnvironmentChangeEvent` announces the set of changed keys; the event itself does not fetch configuration from the Config Server.
- `ConfigurationPropertiesRebinder` rebinds registered and updatable `@ConfigurationProperties` beans.
- Mutable beans with setters work well with rebinding; immutable/constructor-bound beans require dedicated lifecycle design and version-specific testing.
- `@Value` in singletons is usually not re-injected automatically after refresh.
- `@RefreshScope` evicts the cached target and creates a new target on the next access.
- The refresh endpoint is typically `POST /actuator/refresh`; expose it selectively and protect it with authentication and authorization.
- Refreshing one instance does not refresh the entire system; Spring Cloud Bus helps distribute events to multiple instances.
- Confirm the Config Server has the new revision before refreshing clients, and use a restart when changes cannot be safely applied at runtime.

Once you understand the relationship between `EnvironmentChangeEvent`, rebinding, and refresh scope, you can design applications that update configuration under control. Each bean needs a clear strategy: receive new values via rebinding, be recreated via refresh scope, or change only after a restart.

## References

- [Spring Cloud Context – Refresh Scope and Environment Changes](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Cloud Config – Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
