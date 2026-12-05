# Parameters Requiring Restarts Such as Ports, Bean Conditions, and Infrastructure Choices

Spring Cloud Config enables centralized configuration changes without repackaging the application for every edit. However, a client receiving new values does not mean every running component automatically updates along with them. Some properties can be updated in the `Environment`, some beans can be rebound or recreated, while decisions made when Spring initialized the application context usually require restarting the application.

In systems with multiple Spring Boot applications, clearly distinguish between **configuration refresh** and **application restart**. This lesson focuses on cases that typically require a restart—such as `server.port`, bean creation conditions, and infrastructure choices—while explaining how to identify which changes can be safely refreshed.

## 1. Refresh Does Not Mean Restarting the Application Context

When configuration in Git changes, the Config Server can read the new version. A running client does not automatically pick up every change just because a commit was pushed. The client needs a mechanism to re-fetch configuration and apply it.

In Spring Cloud, the refresh process typically involves these main steps:

1. The client re-fetches remote property sources and updates the `Environment`.
2. Spring publishes an environment change event (`EnvironmentChangeEvent`) to interested components.
3. Supported configuration beans can be rebound.
4. Beans in `@RefreshScope` are evicted from the refresh scope cache; a new target is created the next time the bean is used.

This process does not recreate the entire application context. Nor does it automatically reinitialize the embedded web server, re-run all auto-configuration, or re-evaluate every `@Conditional` condition checked at startup.

```mermaid
flowchart TD
    A[Configuration change in Git] --> B[Config Server reads new version]
    B --> C[Client receives refresh event]
    C --> D[Environment is updated]
    D --> E[Rebind supported configuration beans]
    D --> F[Invalidate targets in RefreshScope]
    E --> G[Dynamic values can be updated]
    F --> H[New target created when used]
    D --> I{Change requires recreating context or infrastructure?}
    I -->|Yes| J[Restart application]
    I -->|No| K[Continue running]
```

Therefore, evaluate whether each property affects data the application reads at runtime, bean lifecycle, or infrastructure built at startup.

## 2. Changes That Can Usually Be Refreshed

A property can be refreshed when the component using it is designed to read new values or is supported by Spring for safe rebinding/recreation.

Common examples:

- Message text, display labels, or certain business flags read on each processing call.
- Simple business limits such as maximum counts, if logic reads the new value rather than keeping an immutable copy.
- Parameters of a bean managed by `@RefreshScope`, when recreating the target does not break external resources or state.
- Certain `@ConfigurationProperties` beans supported by Spring Cloud for rebinding after a refresh event.

Example of a service reading a message from a refresh-scoped bean:

```java
@Component
@RefreshScope
public class GreetingService {

    @Value("${app.greeting:Hello}")
    private String greeting;

    public String message() {
        return greeting;
    }
}
```

When `app.greeting` changes and the client performs a refresh, the target of `GreetingService` can be recreated. The next call through the proxy receives the new target and the new value.

For structured property groups, you can use `@ConfigurationProperties`:

```java
@ConfigurationProperties(prefix = "app.limits")
public class LimitProperties {

    private int maxOrders = 100;

    public int getMaxOrders() {
        return maxOrders;
    }

    public void setMaxOrders(int maxOrders) {
        this.maxOrders = maxOrders;
    }
}
```

Register the configuration class using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Spring Cloud has a rebinding mechanism for managed configuration beans, yet consuming components must still read the updated value. If another bean copies the value into a private field in its constructor or uses the value to initialize a resource once, rebinding `LimitProperties` does not automatically update that copy.

Do not treat `@RefreshScope` as a button that refreshes the entire bean graph. This annotation creates a proxy and manages the bean's target inside refresh scope. Objects that already hold references to old resources, external state, or beans not managed in the scope may retain old behavior.

## 3. Why Does `server.port` Require a Restart?

`server.port` is used when Spring Boot initializes the embedded web server and binds its listening socket. Once the application is running, the connector is already bound to a specific port. Refresh can update the property value in the `Environment`, but it does not automatically close the old socket, build a new connector, and move traffic to the new port.

Initial configuration example:

```yaml
server:
  port: 8081
```

Later changed in Config Server to:

```yaml
server:
  port: 8082
```

If the client only receives a refresh event, the application usually continues listening on port `8081`. Re-reading the `server.port` property may show the new value, but that does not prove the web server switched to port `8082`.

To change the port, you must restart the instance with the new configuration. In a multi-replica system, you can perform a rolling restart: start a new instance with the new port/configuration, wait for readiness to pass, shift traffic, and stop the old instance per the deployment workflow.

Do not place `@RefreshScope` on an arbitrary bean expecting the embedded server to change ports. The web server is infrastructure constructed during the startup lifecycle of the application context; refresh scope does not re-execute that entire lifecycle.

## 4. Bean Creation Conditions Are Not Re-Evaluated on Refresh

Spring Boot commonly uses conditions such as `@ConditionalOnProperty`, `@ConditionalOnClass`, `@ConditionalOnBean`, and auto-configuration conditions to decide which beans are registered in the application context. These conditions are evaluated during context creation.

Example:

```java
@Configuration
@ConditionalOnProperty(
    name = "app.storage.provider",
    havingValue = "s3"
)
public class S3StorageConfiguration {

    @Bean
    public StorageClient storageClient() {
        return new S3StorageClient();
    }
}
```

Suppose the application starts with:

```yaml
app:
  storage:
    provider: s3
```

Spring evaluates the condition and creates the S3 `StorageClient`. If the Config Server changes `app.storage.provider` to `filesystem` and the client refreshes, Spring does not re-run the entire component scan and auto-configuration process. The already-registered S3 bean remains; the filesystem bean does not automatically appear just because the `Environment` now has the new value.

Changes that typically belong in the restart-required category:

- Enabling/disabling a `@Configuration` class via `@ConditionalOnProperty`.
- Switching an implementation selected by startup-time conditions.
- Changing conditions depending on the classpath or other beans.
- Changing dependency injection structure, component scanning, or auto-configuration.

If you truly need to switch implementations at runtime, design an intentional dynamic routing mechanism—such as a registry/strategy bean holding multiple pre-created implementations and selecting one based on runtime configuration. This mechanism must safely handle resource closing, state synchronization, switching errors, and rollback. That is a custom runtime design, not automatic `@ConditionalOnProperty` behavior.

## 5. Infrastructure Choices Usually Requiring a Restart

Many infrastructure properties are used to create connections or resources during startup. Changing them in the `Environment` does not guarantee running resources are replaced.

| Configuration group | Examples | Behavior on refresh | Common handling approach |
|---|---|---|---|
| Web server | `server.port`, SSL listener, bind address | Connector/socket already initialized; refresh does not rebind automatically. | Restart instance. |
| Bean condition | `app.storage.provider`, `feature.adapter` using `@ConditionalOnProperty` | Condition is not re-evaluated; bean graph retains old structure. | Restart or design a runtime router. |
| Database pool | JDBC URL, driver, pool implementation, connection credentials | Running pool may retain old connections and config; `HikariDataSource` defaults to Spring Cloud's non-refreshable group. | Restart or proactively create/close new pool with a safe procedure. |
| Messaging client | Broker endpoint, protocol, serializer, consumer topology | Connections, channels, and listener containers may continue using old config. | Restart or implement controlled client/container recreation. |
| Cache provider | Redis/embedded provider, cluster topology, serialization | Client and cache manager may hold old connections, topology, or object serializers. | Usually restart; refresh only if provider supports designed dynamic updates. |
| Service discovery | Registry endpoint, namespace, transport, or identity | Discovery client may have initialized schedulers, connections, and registration state. | Restart or update via specialized lifecycle APIs. |
| TLS and security | Keystore, truststore, key material, authentication provider | Existing listener/client connections may continue using old SSL context. | Reload per library capabilities or restart; verify new handshakes. |
| Thread pool | Worker count, queue capacity, executor implementation | Some executors support resizing; changing pool implementation or structure is not applied automatically. | Use pool management API if supported; otherwise restart. |

This is a typical operational classification, not an absolute rule for every library. Some infrastructure supports dynamic reloading or reconfiguration via dedicated APIs. Confirm the capabilities of the specific implementation and test resource lifecycles before allowing refresh.

## 6. Datasource Configuration and Refresh Scope Limitations

An easily misunderstood example is changing a JDBC URL or pool settings while the application is running:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db-primary:5432/orders
    username: orders_app
    password: ${ORDERS_DB_PASSWORD}
```

A datasource usually creates its connection pool at startup. Changing `spring.datasource.url` in the `Environment` does not automatically move existing connections to the new database. HikariCP is marked non-refreshable by default in Spring Cloud to avoid breaking an active pool in use.

If you need to switch databases, there are two approaches:

1. **Controlled restart:** deploy new instances with the new datasource, verify health and queries, shift traffic, then stop old instances.
2. **Intentional pool recreation:** create a new pool, verify connections, route new requests to the new pool, wait for in-flight requests to finish, then close the old pool. This requires lifecycle management and synchronization code, not simply adding `@RefreshScope` to a bean.

Do not close the old pool before requests using it have completed. If the new credentials or endpoint are wrong, maintain the ability to keep the old pool or roll back without service disruption.

## 7. What Does `@RefreshScope` Do and Not Do?

`@RefreshScope` creates a proxy for a bean and manages the target inside refresh scope. When a refresh occurs, the current target is evicted from the cache; the next call through the proxy creates a new target using the current configuration.

Example:

```java
@Component
@RefreshScope
public class PartnerApiClient {

    private final RestClient restClient;

    public PartnerApiClient(
            @Value("${partner.api.base-url}") String baseUrl) {
        this.restClient = RestClient.builder()
            .baseUrl(baseUrl)
            .build();
    }

    public String status() {
        return restClient.get()
            .uri("/status")
            .retrieve()
            .body(String.class);
    }
}
```

If `partner.api.base-url` changes, the `PartnerApiClient` target can be recreated with the new URL after refresh. However, note:

- The bean must be accessed through the Spring-managed proxy.
- References already holding a target or external resources may not update automatically.
- Creating a new target can fail if the new configuration is invalid.
- Refresh scope does not re-evaluate `@ConditionalOnProperty` or recreate the entire context.
- Resources of the old target must be released properly according to its lifecycle.

`@RefreshScope` is suitable for beans that can be recreated independently and have a clear lifecycle. Do not apply the annotation wholesale to every bean or use it as a substitute for restarting infrastructure.

## 8. Refresh via Actuator and Spring Cloud Bus

For clients configured with Spring Boot Actuator and Spring Cloud Context, the refresh endpoint can be used to instruct an instance to reload configuration. Example:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

Send a POST to the instance to refresh:

```bash
curl -X POST http://orders-service:8081/actuator/refresh
```

This endpoint affects the instance receiving the request. It does not restart the process and does not alter components that must be built at startup.

In multi-instance systems, Spring Cloud Bus can distribute refresh events via a message broker:

```bash
curl -X POST http://config-client:8081/actuator/busrefresh
```

Bus refresh enables broker-connected clients to receive events to update configuration. It does not turn refresh into a restart: `server.port`, bean conditions, and infrastructure choices still require a restart workflow or specialized reconfiguration mechanism.

Management endpoints must be protected with authentication, authorization, and network access restrictions. Expose only the endpoints truly needed; do not expose `refresh` or `busrefresh` to the Internet without proper protection layers.

## 9. Cataloging Properties: Refresh or Restart?

Before deploying changes, catalog configuration keys and how the application uses them. A classification table might include:

| Question | If the answer is "yes" | Action |
|---|---|---|
| Is the value only read per operation and creates no resources? | Likely runtime configuration. | Verify the bean reads the new value after refresh. |
| Is the bean rebound or is the target in `@RefreshScope`? | Can be updated without restart. | Check dependencies, proxying, and target lifecycle. |
| Is the property used to create sockets, pools, connections, or listeners at startup? | Resources may retain old configuration. | Prefer restart or a specialized resource recreation workflow. |
| Does the property govern `@Conditional`, auto-configuration, or the component graph? | Conditions do not re-run automatically. | Restart the application context. |
| Does the change affect ports, protocols, TLS, or identity? | Can leave infrastructure out of sync. | Plan a restart/rollout and verify connectivity. |

A property may rebind successfully yet still require a restart to take effect on the resources it previously configured. Therefore, classify properties based on how they are consumed, not merely on data type or property name.

## 10. Safe Restart Workflow When Configuration Changes

For changes requiring a restart, treat them as a new deployment:

1. **Classify the change:** identify which keys require a restart and which instances/services are affected.
2. **Validate the new configuration:** verify application, profile, label, required values, and provided secrets.
3. **Check compatibility:** ensure the new port does not conflict, new endpoints are reachable, and target infrastructure is ready.
4. **Start new instances:** boot with the new configuration version or new deployment revision.
5. **Wait for readiness:** verify health, database/message broker connections, TLS handshakes, and business probes.
6. **Shift traffic:** shift traffic only after new instances are ready.
7. **Stop old instances:** use graceful shutdown to finish in-flight requests and close resources.
8. **Monitor and roll back:** observe errors, latency, connection pools, and throughput; revert to the previous configuration revision if issues arise.

With Kubernetes, you can use rolling updates or modify the pod template to trigger a new rollout. Merely editing a mounted ConfigMap/Secret does not guarantee the application automatically picks up all changes; file update and refresh behavior depend on mount style, the Config Client, and how beans consume configuration. For changes like `server.port` or bean conditions, create new pods or restart containers per deployment policy.

## 11. Post-Refresh and Post-Restart Verification

After refresh, verify both configuration and actual behavior:

- Did the client pull the right application, profile, and label?
- Did the Environment receive the new value?
- Was the refresh-scoped bean recreated upon access?
- Was the configuration bean rebound and are consumers reading the new value?
- Are new requests using the expected values?
- Were there any errors creating new targets, validation errors, or backend connection errors?

After restart, additionally verify:

- Did the new process bind the correct `server.port` or listener address?
- Were the right bean implementations created under the new conditions?
- Do database pools, messaging clients, cache providers, and TLS contexts use the new endpoints/credentials?
- Do readiness and health checks succeed?
- Were old instances drained from traffic and their resources closed?

Do not rely solely on the `env` endpoint or refresh response to conclude that infrastructure changes have taken effect. Verify actual sockets, connections, active beans, and request behavior.

## 12. Common Operational Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| `server.port` in Environment changed, yet app still listens on old port | Embedded web server bound socket at startup. | Restart the instance with the new configuration. |
| Changed `@ConditionalOnProperty`, yet old bean still exists | Condition is evaluated only when creating the application context. | Restart or design a runtime strategy/router. |
| JDBC URL changed, yet queries still hit old database | Datasource/pool is holding already-created connections. | Restart or implement a pool-replacement workflow with safe lifecycle handling. |
| `@RefreshScope` bean still uses old config | Consumer does not go through proxy, target not yet recreated, or another bean holds a copy of the value. | Check proxy, scope, and where the value was captured. |
| Bus refresh succeeded, yet port/listener unchanged | Bus only broadcasts refresh events; it does not restart infrastructure. | Perform a rollout/restart for startup-only properties. |
| New instance fails readiness after restart | Invalid new configuration, missing secret, port conflict, or unreachable backend. | Check startup logs, readiness, connectivity, and roll back revision. |

## 13. Summary

- Refresh updates the `Environment`, rebinds certain configuration beans, and invalidates targets in `@RefreshScope`; it does not recreate the entire application context.
- `server.port` requires a restart because the web server binds its socket during startup.
- `@ConditionalOnProperty` and auto-configuration conditions are not re-evaluated on refresh.
- Database pools, messaging clients, cache providers, service discovery, TLS, and infrastructure resources usually require restarts or specialized recreation mechanisms.
- `@RefreshScope` only manages a bean's target lifecycle via a proxy; it does not replace restarts and does not automatically update every captured reference.
- `/actuator/refresh` and Spring Cloud Bus `/actuator/busrefresh` trigger refreshes, not process restarts.
- Classify each property by how it is consumed; use rolling restarts, readiness probes, graceful shutdown, and rollback for startup-only changes.
