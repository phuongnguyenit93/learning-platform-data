# Watching Configuration Namespaces and Triggering Refresh

Spring Cloud Zookeeper Config reads configuration from Apache ZooKeeper's hierarchical data tree and populates values into the Spring `Environment`. When a key in the configuration namespace changes, the application must reload data so beans use the new value. There are two ways to trigger this: sending a manual refresh request via Actuator, or using the Spring Cloud Zookeeper watcher to detect changes across registered contexts.

The watcher allows each instance to monitor the configuration namespace it uses. When a node is created, updated, or deleted, the watcher publishes a refresh event inside that application instance. Detecting a change and applying the new value are two related but distinct steps: the watcher only triggers the workflow; `Environment`, `@ConfigurationProperties`, `@RefreshScope`, and dependent beans must still follow Spring Cloud's refresh mechanism.

## Learning Objectives

After this lesson, you can:

- Explain the namespaces and contexts that Spring Cloud Zookeeper Config watches.
- Distinguish the config watcher from the Spring Cloud Zookeeper Discovery Dependency Watcher.
- Configure `spring.cloud.zookeeper.config.watcher.enabled` by version.
- Describe how Curator `TreeCache` detects added, updated, or removed nodes.
- Distinguish automatic refresh via watcher from manual refresh via `/actuator/refresh`.
- Verify that changes reach each instance and are applied to beans.
- Handle ZooKeeper disconnects, nonexistent contexts, and multi-key updates.
- Protect namespace read permissions and the refresh endpoint in production.

## What Is a Configuration Namespace?

ZooKeeper stores data as a tree of znodes. Each znode has a path and can hold data and child znodes. Spring Cloud Zookeeper Config uses one branch of this tree as its configuration namespace. By default, the root is `/config`.

For an `order-service` application running with the `prod` profile, automatic contexts typically correspond to:

```text
/config/order-service,prod
/config/order-service
/config/application,prod
/config/application
```

The most specific context sits at the top of the list. The shared `application` context applies across multiple applications; the `order-service` context applies only to the application with that name. A comma is the default profile separator. You can customize the root, default context, and profile separator using `spring.cloud.zookeeper.config` properties.

Example ZooKeeper KV structure:

```text
/config
  /application
    /platform
      /request-timeout       = 3s
  /application,prod
    /logging
      /level
        /root                = WARN
  /order-service
    /payment
      /gateway
        /connect-timeout     = 2s
  /order-service,prod
    /payment
      /gateway
        /connect-timeout     = 4s
```

Nested paths are mapped to dot-separated property keys. For example, `/config/order-service/payment/gateway/connect-timeout` corresponds to `payment.gateway.connect-timeout` in the application.

## Connecting the Config Client to ZooKeeper

The application requires the `spring-cloud-starter-zookeeper-config` dependency:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-zookeeper-config</artifactId>
</dependency>
```

With Spring Boot 2.4 and later, Config Data import is the default way to load configuration:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "optional:zookeeper:zk-1.internal:2181"
  cloud:
    zookeeper:
      config:
        enabled: true
```

If using default local ZooKeeper, you can write `optional:zookeeper:` to connect to `localhost:2181`. Omit `optional:` if the application must fail startup when configuration cannot be read. An address in `spring.config.import` takes higher precedence than `spring.cloud.zookeeper.connect-string`.

With Config Data import, `bootstrap.yml` is not required. If a project still uses legacy bootstrap, `spring-cloud-starter-bootstrap`, or `spring.config.use-legacy-processing=true`, Zookeeper Config properties must be placed in `bootstrap.yml` according to the documentation of the release train in use.

## How Does the Configuration Watcher Work?

Spring Cloud Zookeeper uses Apache Curator to interact with ZooKeeper. In the current implementation, `ConfigWatcher` creates a `TreeCache` for each configured context. `TreeCache` monitors the node tree beneath the context and receives events:

- `NODE_ADDED`: a znode is created.
- `NODE_UPDATED`: node data or state is updated.
- `NODE_REMOVED`: a znode is deleted.

Upon receiving any of these events, the watcher publishes a `RefreshEvent` to the Spring Application Context. Spring Cloud's refresh infrastructure picks up the event and runs the configuration refresh workflow. The goal is for the instance to reload property sources from ZooKeeper without an operator issuing a manual HTTP request.

```mermaid
flowchart TD
    A[Operator updates znode in ZooKeeper] --> B[ZooKeeper emits watch notification]
    B --> C[ConfigWatcher Curator TreeCache]
    C --> D{Node added / updated / removed?}
    D -->|Yes| E[Publish RefreshEvent in application]
    E --> F[Spring Cloud Context refresher]
    F --> G[Reload ZooKeeper contexts]
    G --> H[Update Environment]
    H --> I[Rebind @ConfigurationProperties]
    H --> J[Evict RefreshScope target cache]
    I --> K[Application uses new configuration]
    J --> K
```

The watcher monitors the application's configuration contexts, not the entire ZooKeeper tree. With automatic Config Data import, contexts are computed from the application name and active profiles. With path-explicit imports, the watcher uses the contexts resolved from that import.

## Enabling or Disabling the Watcher

The property controlling the watcher is:

```yaml
spring:
  cloud:
    zookeeper:
      config:
        watcher:
          enabled: true
```

In the current implementation, the watcher is enabled by default when `RefreshEndpoint` is on the classpath and `spring.cloud.zookeeper.config.enabled` is enabled. You can set it to `false` if you only want refreshes triggered by operational commands:

```yaml
spring:
  cloud:
    zookeeper:
      config:
        watcher:
          enabled: false
```

The Spring Cloud Zookeeper 4.1.3 and 5.0.2 documentation describes configuration namespace watching as available. Some older docs, such as 3.0.0-M3 and Spring Cloud 2023.0.0-SNAPSHOT docs, explicitly note that watch support was not yet implemented. Therefore, do not assume the feature is present solely from the starter name; cross-check the actual documentation and dependency versions used by your application.

In the current source, auto-configuration also requires `RefreshEndpoint` on the classpath. If you want to use the manual HTTP endpoint, add Spring Boot Actuator and intentionally expose the `refresh` endpoint. Whether the watcher emits events automatically and whether the HTTP endpoint is exposed are two separate concerns.

## Watching Automatic Contexts vs. Custom Contexts

### Automatic Contexts

Suppose:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "zookeeper:zk-1.internal:2181"
```

The Config Data resolver creates contexts from the application name, default context, and profiles. The watcher uses the resolved context list to create `TreeCache` instances. When a key under `/config/order-service,prod` changes, instances watching that context receive the event and trigger a refresh.

### Custom Contexts in Import

You can explicitly specify which contexts to read:

```yaml
spring:
  config:
    import: "optional:zookeeper:zk-1.internal:2181/platform/shared;/teams/commerce"
```

In this example, the application requests reading `/platform/shared` and `/teams/commerce`. In the current Config Data implementation, the resolved contexts are also passed to the watcher; the watcher monitors those paths instead of deriving the four default contexts.

Do not configure custom imports while forgetting to update ACL permissions for the corresponding paths. The application needs read access to both the data and the nodes where Curator must register watches.

## Manual Refresh via Actuator

If your running version does not support watchers, the watcher is disabled, or you need to trigger refresh under a controlled operational workflow, you can invoke the Actuator endpoint.

Add the Actuator dependency if the application does not already include it:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Expose the `refresh` endpoint:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

Send an HTTP POST to the endpoint. With the default `/actuator` base path:

```bash
curl -X POST http://localhost:8080/actuator/refresh
```

If `management.endpoints.web.base-path` has been changed, the URL changes accordingly. The response returns the keys detected as changed in the `Environment`. Calling `/refresh` on one instance refreshes only that instance; it does not broadcast commands to all replicas.

In multi-instance environments, you can use the watcher so each instance monitors ZooKeeper independently, or use an orchestration system to call refresh on each instance. Do not assume an HTTP call to one pod refreshes the remaining pods.

## How Do Watcher and Refresh Differ?

| Mechanism | What triggers it? | Scope of impact | Best suited when |
|---|---|---|---|
| ZooKeeper Config Watcher | A znode is added, updated, or deleted in a watched context | Instances watching that context | Each instance should detect changes automatically |
| `POST /actuator/refresh` | An operator or automation sends an HTTP POST | The instance receiving the request | Manual refresh, testing, or releases without watcher support |
| Spring Cloud Bus | One instance broadcasts a refresh event via broker | Instances subscribed to the Bus destination | Distributing refreshes across multiple services via a message broker |
| Application restart | Orchestrator or operator restarts the process | The restarted instance | Beans/resources cannot refresh safely or full context reload is required |

This watcher is not the Spring Cloud Zookeeper Dependency Watcher. The Dependency Watcher monitors service dependency `CONNECTED`/`DISCONNECTED` states and invokes business listeners; the Config Watcher monitors znodes in the configuration namespace and publishes `RefreshEvent`.

## How Are New Configuration Values Applied to Beans?

Refresh updates `Environment`, but does not guarantee that every object in the JVM changes automatically. Understand how beans consume configuration:

- `@ConfigurationProperties` beans are rebound by Spring Cloud during the refresh workflow.
- `@RefreshScope` beans are managed via proxy; refresh evicts the cached target, and a new target is created on the next proxy invocation.
- Singletons that capture configuration values in constructors or `@PostConstruct` may retain the old snapshot.
- HTTP clients, connection pools, or SDK clients built from old URLs/credentials are not automatically reconstructed simply because `Environment` changed.

Example configuration properties bean:

```java
@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {
    private URI baseUrl = URI.create("https://gateway.example.com");
    private Duration connectTimeout = Duration.ofSeconds(2);

    public URI getBaseUrl() {
        return baseUrl;
    }

    public void setBaseUrl(URI baseUrl) {
        this.baseUrl = baseUrl;
    }

    public Duration getConnectTimeout() {
        return connectTimeout;
    }

    public void setConnectTimeout(Duration connectTimeout) {
        this.connectTimeout = connectTimeout;
    }
}
```

Example dependent bean that needs to recreate the client when the endpoint changes:

```java
@Configuration(proxyBeanMethods = false)
public class PaymentClientConfiguration {

    @Bean
    @RefreshScope
    WebClient paymentWebClient(PaymentGatewayProperties properties) {
        return WebClient.builder()
                .baseUrl(properties.getBaseUrl().toString())
                .build();
    }
}
```

In a real application, `baseUrl` should come from a bound property. This concise example shows that a bean creating a client needs a refresh lifecycle if the client depends on changing configuration. Avoid storing snapshots in other singletons, and test closing old resources, handling in-flight requests, and verifying post-refresh state.

## End-to-End Verification Workflow

Suppose `order-service` reads a timeout from ZooKeeper:

```text
/config/order-service/payment/gateway/connect-timeout = 2s
```

Run tests in a development environment:

1. Start ZooKeeper and confirm the application can connect to `zk-1.internal:2181`.
2. Start two `order-service` instances and confirm both read the value `2s`.
3. Use `zkCli.sh` or an approved admin tool to read the current znode:

```text
get /config/order-service/payment/gateway/connect-timeout
```

4. Update the znode:

```text
set /config/order-service/payment/gateway/connect-timeout 4s
```

5. If the watcher is supported and enabled, inspect logs/events on both instances to confirm each receives a refresh event.
6. Check the value in `Environment` or the `@ConfigurationProperties` bean on each instance.
7. Invoke the feature using the timeout and confirm the client/related resource uses the new value.
8. If the watcher is disabled, send `POST /actuator/refresh` individually to each instance and repeat verification.
9. Restart one instance and confirm it loads the current value from ZooKeeper.

With `zkCli.sh`, parent znodes must exist before creating child nodes. You can create each level using `create`, then inspect with `set`, `get`, `ls`, and `stat`. Do not run `deleteall` or broad delete operations on the configuration root in shared environments.

## Notes on Multiple Instances and Bulk Change Events

Each Config Client instance runs its own Curator client and watcher. When watching the same context, instances can receive change notifications and refresh independently. This differs from Spring Cloud Bus: no central broker is needed to broadcast refresh events across applications.

A single configuration release can generate multiple events if the write workflow updates individual znodes one by one. The watcher implementation publishes a `RefreshEvent` upon receiving node added, updated, or removed notifications; do not assume bulk updates are coalesced into a single refresh. Load-test and inspect refresh behavior when updating multiple keys consecutively. If atomic consistency is desired, design the write workflow using ZooKeeper transaction/multi operations or store a configuration document in a single znode rather than scattering updates across many keys.

ZooKeeper watches are change notifications, not a durable message log for replaying all events. When a client loses its connection or re-establishes a session, verify that the watcher resumes and `Environment` reflects ZooKeeper's current state. Do not rely on event counts to prove all instances are synchronized; read the effective value after refresh.

One note from the current implementation: when the watcher initializes `TreeCache` for a nonexistent context and receives `NoNodeException`, that context is skipped during initialization. Therefore, create the root/contexts to watch before the application starts, or explicitly test creating new contexts post-startup on your exact release train. Do not assume late-created paths are automatically detected by the watcher.

## Securing Namespaces and the Refresh Endpoint

The watcher requires read access to the watched contexts. Write permissions should be restricted by team or service to prevent one application from altering shared configuration outside its scope. With ZooKeeper ACLs, grant Config Clients read permission on required paths and write permission only to authorized pipelines or operators.

If using digest ACLs, Spring Cloud Zookeeper allows providing authentication info to `CuratorFramework` via `addAuthInfo`. Examples in the Spring Cloud Zookeeper docs use bootstrap configuration to register the Curator bean. With Config Data import, check how to supply the Curator customizer/credentials for your exact version rather than copying legacy bootstrap configuration verbatim into application config.

The `/actuator/refresh` endpoint can change application behavior, so:

- Expose the `refresh` endpoint only when operationally required.
- Protect it with Spring Security, mTLS, or an administrative gateway.
- Restrict access by network and automation identity.
- Audit callers, timestamps, instances, and outcomes.
- Never expose management endpoints directly to the public Internet.
- Never write secrets or the entire `Environment` into diagnostic logs.

If the automatic watcher meets your requirements, you can omit exposing the HTTP refresh endpoint altogether. Even so, maintain a fallback procedure for cases where the watcher is disabled or ZooKeeper is unreachable.

## Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Znode changed but application did not refresh | Watcher absent in release train, disabled, or `RefreshEndpoint` class missing | Check version, `spring.cloud.zookeeper.config.watcher.enabled`, and dependency graph |
| Only one instance received the change | Other instances disconnected, not watching that context, or insufficient ACLs | Check Curator connections, context list, and read permissions on each instance |
| `/actuator/refresh` returns 404 | Actuator missing, endpoint not exposed, or different base path | Add Actuator, expose `refresh`, and verify management base path |
| POST refresh succeeded but bean still uses old value | Bean holds a snapshot or resource is outside refresh scope | Check `@ConfigurationProperties`, `@RefreshScope`, and how the client is constructed |
| Custom context is not watched | Import path differs from actual path or resolver does not provide expected context | Check import URI, property sources, and Config Data version |
| Context created after startup does not trigger watcher | Watcher failed to register `TreeCache` when path did not exist at init | Create context before startup or verify behavior on your running version |
| Multiple refreshes when writing multiple keys | Each node change produces a `RefreshEvent` | Control the release workflow and test batch updates |
| Refresh stops working after ZooKeeper reconnect | Session/cache not recovered or watcher stopped watching context | Check Curator logs, connection state, and `Environment` values; restart instance if needed |
| Key deleted but logic still uses old value | Another property source provides it or bean cached the value | Check fallbacks, property source precedence, and bean state after refresh |

## Operational Checklist

- [ ] Running Spring Cloud Zookeeper version supports Config Watcher.
- [ ] `spring-cloud-starter-zookeeper-config` and Curator client are compatible.
- [ ] `spring.cloud.zookeeper.config.watcher.enabled` is set per policy.
- [ ] Root and watched contexts exist before application startup.
- [ ] `spring.application.name`, active profiles, root, and profile separator are accurate.
- [ ] Each instance can connect to ZooKeeper and read its namespace with its ACLs.
- [ ] Node added/updated/removed events trigger refresh on each instance.
- [ ] `@ConfigurationProperties` and `@RefreshScope` beans receive new values.
- [ ] Singletons holding snapshots and derived resources have an update strategy.
- [ ] `/actuator/refresh` endpoint is exposed only when needed and is secured.
- [ ] Tested consecutive multi-key changes, disconnects, reconnects, and deleted contexts.
- [ ] Logging/auditing and a method to verify final values on each instance are in place.

## Conclusion

Spring Cloud Zookeeper Config can watch configuration contexts in ZooKeeper and trigger refreshes when znodes are added, updated, or removed. In the current implementation, `ConfigWatcher` uses a Curator `TreeCache` per context and publishes `RefreshEvent`; the watcher is controlled via `spring.cloud.zookeeper.config.watcher.enabled`. The 4.1.3 and 5.0.2 documentation describes watch support as available, whereas some older release lines did not support it, so always verify your release train before relying on automatic behavior.

When not using the watcher, you can send `POST /actuator/refresh` to each instance. Whether refresh is triggered automatically or manually, verify `Environment`, `@ConfigurationProperties`, `@RefreshScope`, and resources created by singleton beans. Every instance must be verified independently; a refresh event alone is not proof that all nodes have applied the new configuration.

## References

- [Spring Cloud Zookeeper 5.0.2 – Distributed Configuration with Zookeeper](https://docs.spring.io/spring-cloud-zookeeper/reference/config.html)
- [Spring Cloud Zookeeper 4.1.3 – Distributed Configuration with Zookeeper](https://docs.spring.io/spring-cloud-zookeeper/reference/4.1/config.html)
- [Spring Cloud Zookeeper – ConfigWatcher source](https://github.com/spring-cloud/spring-cloud-zookeeper/blob/main/spring-cloud-zookeeper-config/src/main/java/org/springframework/cloud/zookeeper/config/ConfigWatcher.java)
- [Spring Cloud Zookeeper – ZookeeperConfigAutoConfiguration source](https://github.com/spring-cloud/spring-cloud-zookeeper/blob/main/spring-cloud-zookeeper-config/src/main/java/org/springframework/cloud/zookeeper/config/ZookeeperConfigAutoConfiguration.java)
- [Spring Cloud Commons – Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
