# POST Refresh Succeeds but Bean Still Holds the Old Value

A Config Client may return HTTP 200 from `POST /actuator/refresh`, yet the service still processes requests using old configuration values. This usually happens because the refresh updated the Spring Environment while a bean continues using a previously captured value, the bean does not participate in rebinding/refresh mechanisms, or a runtime component such as a connection pool still retains resources created with the old configuration.

To diagnose accurately, separate four states: whether Config Server already has the new value; whether Config Client loaded the new value into its Environment; whether the bean received the new value; and whether actual runtime resources switched to the new configuration. This article walks through checking in that exact order, explains the roles of `@ConfigurationProperties`, `@Value`, and `@RefreshScope`, shows how to handle dependency chains, and demonstrates how to write integration tests so you do not draw false conclusions from a successful HTTP response.

## 1. What Does HTTP 200 From Refresh Prove?

The `POST /actuator/refresh` endpoint belongs to Spring Cloud Context. When invoked, the client performs an Environment refresh flow, publishes property change events, and refreshes `RefreshScope`. The response is typically a list of keys detected as changed; an empty list can mean no changes were detected between configuration reads.

HTTP 200 indicates the request was processed successfully at the endpoint. It does not prove that every singleton, manually instantiated object, connection pool, or instance in the cluster is now using the new value.

| State | Question | Evidence |
| --- | --- | --- |
| Config Server | Does the source have the new revision/value yet? | Environment endpoint, label, Git version |
| Config Client Environment | Did the client load the new property source? | `/actuator/env/{property}`, refresh response |
| Spring bean | Was the bean rebound or recreated? | `/actuator/configprops`, controlled bean inspection |
| Runtime resource | Which value is the pool/client/cache operating with? | New connections, metrics, actual behavior |

Do not start by restarting every instance. First determine at which layer the state stopped updating; doing so helps fix the true cause and preserves diagnostic evidence.

## 2. Refresh Flow From Config Server to Bean

With a Config Client using Config Data import, the flow usually proceeds as follows:

~~~mermaid
flowchart TD
    G[Git / Vault / Native backend] --> CS[Config Server]
    CS -->|New Environment| E[Config Client Environment]
    R[POST /actuator/refresh] --> CR[ContextRefresher]
    CR --> E
    E --> EC[EnvironmentChangeEvent]
    EC --> RP[ConfigurationPropertiesRebinder]
    EC --> LR[LoggingSystem rebinder]
    CR --> RS[RefreshScope cache invalidation]
    RP --> B[Rebound configuration beans]
    RS --> T[RefreshScope target recreated on call]
    B --> A[Application service]
    T --> A
    A --> D[DataSource / HTTP client / cache]
~~~

The steps have distinct responsibilities:

1. Config Client fetches new configuration from Config Server.
2. The Spring Environment updates property sources.
3. Spring Cloud Context publishes `EnvironmentChangeEvent`.
4. Matching listeners, such as the rebinder, update supported beans.
5. `RefreshScope` evicts the target bean from its cache; a new target is created the next time the proxy is invoked.
6. Resources managed by beans require their own lifecycle handling.

If the Environment already has the new value while the bean remains stale, focus on steps 4 through 6. If the Environment is also stale, go back to Config Server, application/profile/label, and property source precedence.

## 3. Confirm Config Server Actually Returns the New Value

Before checking the client, call Config Server directly with the exact application, profile, and label:

~~~bash
curl --fail --silent --show-error \
  https://config.internal.example/orders-service/prod/main
~~~

With a Git backend, the Environment response typically contains these fields:

- `name`: requested application.
- `profiles`: applied profiles.
- `label`: requested branch, tag, or revision.
- `version`: Git revision used.
- `propertySources`: sources supplying properties.

Inspect only non-sensitive keys or metadata. Config Server may decrypt secrets before returning the Environment; do not save the entire response into tickets, terminal transcripts, or centralized logs.

If Config Server still returns the old value:

1. Verify the commit was merged/pushed to the right repository.
2. Verify the label points to the new revision.
3. Verify the application name and profile are right.
4. Verify the Git backend has fetched the new revision.
5. Verify search paths and matching configuration files.
6. If using Vault or a composite backend, check the version of each source.

Refreshing on the client cannot make a value appear that Config Server does not yet provide. Only after the server returns the expected value should you continue inspecting the client.

## 4. Confirm Config Client Environment Changed

Use Actuator `env` for a non-sensitive key:

~~~bash
curl --fail --silent --show-error \
  https://orders-1.internal/actuator/env/orders.http.read-timeout
~~~

The endpoint response can display the effective value, property source, and origin depending on the Spring Boot version. Compare the result before and after refresh.

If the Environment still holds the old value, check:

- Is the client connecting to the right Config Server?
- Does the client have the right `spring.application.name`, profile, and label?
- Is Config Data import configured?
- Were there network, TLS, authentication, or authorization errors during fetch?
- Is an environment variable, JVM system property, command-line argument, or local file overriding remote config?
- Does the remote override policy allow local sources to win?

For example, the key `orders.http.read-timeout` may be overridden by the `ORDERS_HTTP_READTIMEOUT` environment variable depending on precedence order and Config Server policy. When the Environment response shows a local property source winning, fix the overriding source or precedence rules; calling refresh repeatedly will not change the outcome.

Actuator `env` can reveal sensitive data. Expose it only on management networks with authentication, authorization, and sanitization. Do not disable sanitization just to read passwords or tokens.

## 5. Read the Key List in the Refresh Response

Example calling the endpoint:

~~~bash
curl --fail --silent --show-error -X POST \
  https://orders-1.internal/actuator/refresh
~~~

Spring Cloud Context typically returns the list of keys changed in the Environment. You can interpret the result as follows:

| Result | Meaning to Verify |
| --- | --- |
| Keys present in list | Context refresher detected changes for those keys |
| Empty list | No changed keys detected; client may be receiving the same values or property sources did not change |
| HTTP 401/403 | Request blocked by authentication/authorization |
| HTTP 404 | Endpoint not exposed or Actuator not configured |
| HTTP 5xx | Error occurred during refresh; read sanitized logs |

The key list is not a list of recreated beans. A key appearing in the response does not prove every bean using that key received the new value. Inspect beans and resources in the following steps.

If the endpoint returns an empty list even though Config Server has a new revision, verify the client actually fetched the right label and that property sources changed for that specific application/profile. A change in another service's file will not necessarily produce a change on the current client.

## 6. Distinguish `@Value` From `@ConfigurationProperties`

The two common binding approaches behave differently on refresh.

### `@Value` on a Regular Singleton

Example:

~~~java
@Service
public class OrderService {

    private final Duration readTimeout;

    public OrderService(
            @Value("${orders.http.read-timeout}") Duration readTimeout) {
        this.readTimeout = readTimeout;
    }

    public Duration currentTimeout() {
        return readTimeout;
    }
}
~~~

The constructor runs only when Spring creates the bean. If `OrderService` is a regular singleton, the `readTimeout` field keeps the value captured at initialization. Changing the Environment does not automatically re-run the constructor.

This is a common reason why the refresh endpoint returns success yet the service still uses the old value. For dynamic updates, move configuration into a bean that supports rebinding or place the config-dependent component in `RefreshScope` so a new target is created.

### Mutable `@ConfigurationProperties`

Example:

~~~java
@Component
@ConfigurationProperties(prefix = "orders.http")
public class OrdersHttpProperties {

    private Duration readTimeout = Duration.ofSeconds(5);

    public Duration getReadTimeout() {
        return readTimeout;
    }

    public void setReadTimeout(Duration readTimeout) {
        this.readTimeout = readTimeout;
    }
}
~~~

Spring Cloud Context has a mechanism to rebind supported `@ConfigurationProperties` beans when the Environment changes. However, verify the bean is properly registered, the binder can rebind the properties, and code does not keep an old copy elsewhere.

If a service copied a value from `OrdersHttpProperties` into its own field at startup, rebinding the properties bean will not automatically update that copied field. The service must read from the properties bean at usage time or be recreated under an appropriate lifecycle.

### Constructor-Bound Immutable Properties

Records or immutable configuration properties are very useful for preventing arbitrary mutation, yet they lack setters to rebind individual fields. Do not assume every immutable bean updates automatically after refresh. Check refresh support for that binding style in the version in use; if the object needs to be recreated, place it behind a refresh-scoped proxy/bean or construct a new snapshot via an explicit mechanism.

## 7. Use `@RefreshScope` for Beans That Must Be Recreated

`@RefreshScope` creates a scoped proxy for the bean. When the scope is refreshed, the current target is evicted from the cache; the next call through the proxy creates a new target using the current Environment.

Example:

~~~java
@Component
@RefreshScope
public class DynamicOrderPolicy {

    private final Duration readTimeout;
    private final int maxAttempts;

    public DynamicOrderPolicy(
            @Value("${orders.http.read-timeout}") Duration readTimeout,
            @Value("${orders.retry.max-attempts}") int maxAttempts) {
        this.readTimeout = readTimeout;
        this.maxAttempts = maxAttempts;
    }

    public Duration readTimeout() {
        return readTimeout;
    }

    public int maxAttempts() {
        return maxAttempts;
    }
}
~~~

When `DynamicOrderPolicy` is called through its proxy after refresh, a new target is created and the constructor reads the new values.

Keep several caveats in mind:

- The bean must be Spring-managed and injected via its proxy; never instantiate it manually with `new DynamicOrderPolicy(...)`.
- Callers must not hold references to the old internal target or copy configuration fields elsewhere.
- The new target is typically created lazily on the next call, not necessarily immediately during the refresh request.
- If the target manages closeable resources, define a destroy lifecycle and account for in-flight requests using the old target.
- Not every bean is suitable for refresh; connection pools and thread pools need dedicated replacement strategies.

Putting `@RefreshScope` on a `@Configuration` class does not mean every bean declared inside it automatically becomes refresh-scoped. If a specific bean needs recreation, put the scope on that bean itself or structure the dependency chain so consuming beans are recreated as well.

## 8. Verify Calls Actually Go Through the Proxy

A common mistake is code calling the bean through a reference that bypasses the Spring proxy. Example:

~~~java
// Do not manually instantiate configuration beans
DynamicOrderPolicy policy = new DynamicOrderPolicy(
        Duration.ofSeconds(5), 3);
~~~

An object created with `new` does not belong to the `ApplicationContext`, so Spring does not manage `RefreshScope` for it.

Inject the bean via constructor instead:

~~~java
@Service
public class OrderFacade {

    private final DynamicOrderPolicy policy;

    public OrderFacade(DynamicOrderPolicy policy) {
        this.policy = policy;
    }

    public Duration readTimeout() {
        return policy.readTimeout();
    }
}
~~~

In Spring AOP, the proxy is injected into `OrderFacade`. When invoking a method after refresh, the proxy resolves the current target. If the caller manually unwraps the proxy or holds an internal target reference, target replacement may be bypassed.

There is no need to log full objects or proxy metadata in production. You can verify this in an integration test by reading values through the actual service consuming the bean.

## 9. Dependency Chains Can Retain Old Values

Suppose `OrderFacade` depends on `HttpClientFactory`, and the factory builds a `WebClient` at startup:

~~~java
@Configuration
public class HttpClientConfiguration {

    @Bean
    WebClient orderWebClient(
            @Value("${orders.http.base-url}") String baseUrl,
            @Value("${orders.http.read-timeout}") Duration timeout) {
        // Build WebClient with base URL and timeout.
        return WebClient.builder()
                .baseUrl(baseUrl)
                .build();
    }
}
~~~

Even when a properties bean rebinds, a previously built `WebClient` may keep the old timeout. If `OrderFacade` holds a singleton `WebClient`, it continues using the old object.

You can place refresh scope on the bean creating the client:

~~~java
@Bean
@RefreshScope
WebClient orderWebClient(
        @Value("${orders.http.base-url}") String baseUrl,
        @Value("${orders.http.read-timeout}") Duration timeout) {
    HttpClient httpClient = HttpClient.create()
            .responseTimeout(timeout);

    return WebClient.builder()
            .baseUrl(baseUrl)
            .clientConnector(new ReactorClientHttpConnector(httpClient))
            .build();
}
~~~

This example uses Reactor Netty: `HttpClient` is configured with a response timeout and attached to `WebClient` via `ReactorClientHttpConnector`. Reactor Netty must be on the classpath; if the project uses another connector, configure timeouts using that connector's API. When refreshing stateful clients holding resources, verify how connection pools and native resources are closed.

For long dependency chains, identify which objects captured configuration and which objects must be recreated. You may only need a refresh-scoped factory or client, provided callers continue going through the proxy instead of keeping a manually created old instance.

## 10. Connection Pools and `DataSource` Need Special Handling

A `DataSource` typically creates a connection pool when the bean is initialized. The pool may hold the username/password, JDBC URL, maximum pool size, and timeouts read earlier. Environment changes do not automatically alter settings already passed into the pool.

For credential or endpoint changes, the safe procedure is usually:

1. Create a new pool with the new configuration.
2. Verify the new pool can open connections.
3. Route new requests to the new pool.
4. Wait for active transactions and requests on the old pool to finish.
5. Close the old pool after draining.
6. Revoke old credentials once no connections still need them.

Do not blindly mark `HikariDataSource` as refreshable and let Spring close the old pool immediately upon refresh. Some bean types are marked never-refreshable by default because recreating them in place is unsafe. Check the refreshable/never-refreshable list in the Spring Cloud version in use and design controlled pool replacement.

If only `maximum-pool-size` changes, check whether the pool implementation exposes a runtime API to update that attribute safely. Some supported properties can be updated in place rather than recreating the whole pool. Do not apply one blanket approach to every datasource.

## 11. Check `@ConfigurationProperties` With Actuator

Actuator `configprops` helps inspect values bound to `@ConfigurationProperties` beans:

~~~bash
curl --fail --silent --show-error \
  https://orders-1.internal/actuator/configprops
~~~

Expose the endpoint only in management environments with authentication/authorization and sanitization. Focus on the relevant bean prefix, such as `orders.http`, and compare non-sensitive values before and after refresh.

Combine with `env`:

~~~bash
curl --fail --silent --show-error \
  https://orders-1.internal/actuator/env/orders.http.read-timeout
~~~

You can interpret the results as:

- New Environment, new `configprops`: binding updated.
- New Environment, old `configprops`: check rebinder, bean registration, and binding style.
- New Environment, new `configprops`, old behavior: check whether a service copied the value or a resource holds the old config.
- Old Environment: go back to Config Server, fetch, and precedence.

Do not disable sanitization to view secrets. For credentials, verify via test connections or metrics without returning passwords from endpoints.

## 12. Example Test Proving a Singleton Keeps the Old Value

A simple test can illustrate why a constructor-injected singleton does not update automatically:

~~~java
@SpringBootTest
class RefreshBehaviorTest {

    @Autowired
    Environment environment;

    @Autowired
    OrderService orderService;

    @Test
    void demonstratesEnvironmentAndSingletonCanDiffer() {
        Duration environmentValue = environment.getProperty(
                "orders.http.read-timeout",
                Duration.class);

        Duration capturedValue = orderService.currentTimeout();

        assertThat(environmentValue).isEqualTo(Duration.ofSeconds(10));
        assertThat(capturedValue).isEqualTo(Duration.ofSeconds(5));
    }
}
~~~

This test illustrates a state where the Environment changed yet a singleton bean still holds the old value. In a real project, you must control the Config Server/test property source and invoke refresh inside the test; do not assume Spring Test alters the Environment by itself without an update operation.

A complete integration test should verify both before and after:

1. Start the client with `read-timeout=5s`.
2. Confirm both Environment and bean initially report `5s`.
3. Change the Config Server test source to `10s`.
4. Call `POST /actuator/refresh`.
5. Confirm Environment is `10s`.
6. Confirm mutable properties beans or `RefreshScope` targets are `10s`.
7. Confirm a non-refreshed singleton remains `5s` if designed to keep its captured value.
8. Switch the service to a refresh-aware bean and confirm new requests use `10s`.
9. Verify in-flight requests started before refresh complete under the old policy if allowed by design.
10. Confirm no secrets appear in assertion messages or logs.

## 13. Example `RefreshScope` Test With Awaitility

A `RefreshScope` target is typically recreated on the next proxy call. You can verify the value through the injected service:

~~~java
import static org.awaitility.Awaitility.await;

@SpringBootTest
class RefreshScopeIntegrationTest {

    @Autowired
    OrderFacade orderFacade;

    @Autowired
    ConfigTestSupport configTestSupport;

    @Test
    void refreshScopeUsesNewEnvironmentValue() {
        assertThat(orderFacade.readTimeout())
                .isEqualTo(Duration.ofSeconds(5));

        configTestSupport.updateReadTimeout(Duration.ofSeconds(10));
        configTestSupport.refreshClient();

        await().atMost(Duration.ofSeconds(20)).untilAsserted(() ->
                assertThat(orderFacade.readTimeout())
                        .isEqualTo(Duration.ofSeconds(10)));
    }
}
~~~

`ConfigTestSupport` is a project test helper responsible for updating the backend and calling the refresh endpoint. It is not a built-in Spring class. If refresh executes synchronously in the test, assertions can run immediately after the response; Awaitility is useful when the backend, events, or test harness process asynchronously.

Do not use `Thread.sleep()` to guess when the new target appears. Use observable conditions and explicit timeouts.

## 14. When to Use `@RefreshScope` vs. When to Restart

Not every bean should be refreshed dynamically.

| Component | Typically Appropriate Approach |
| --- | --- |
| Mutable `@ConfigurationProperties` supporting rebind | Verify rebinding after refresh |
| Singleton using `@Value` in constructor | Move config to a refresh-aware bean or restart |
| HTTP client built from URL/timeout | Recreate client in a controlled way or use an updatable client |
| `DataSource`/connection pool | Pool replacement, draining, or rolling restart |
| Thread pool/executor | Check runtime API or recreate with safe lifecycle |
| `static final` field | Cannot be updated via normal refresh; redesign or restart |
| Cache holding results from old config | Invalidate/rebuild cache according to policy |
| Bean that does not support refresh | Rolling restart if no dedicated update mechanism exists |

Restarting is a reasonable choice when resources cannot be replaced safely or the application is not designed for dynamic refresh. In multi-instance clusters, use rolling restarts to preserve availability; confirm Config Server already serves the target revision before starting new processes.

## 15. Check Property Source Precedence and Overrides

Another cause is that the client refreshed successfully, yet the effective value remains unchanged because a source has higher precedence than remote config.

Example:

| Source | Value |
| --- | --- |
| Config Server | `10s` |
| Local `application.yml` | `5s` |
| Environment variable | `3s` |
| Command line | `2s` |

The final value depends on precedence position and the remote override flags sent by Config Server. If the client is allowed to override remote config, environment variables or command-line arguments can keep winning after refresh.

Check the origin/property source in `/actuator/env/{key}`. If the old value comes from a local source, fix that source or adjust the override policy. Do not keep calling refresh because the endpoint cannot alter configured precedence order.

## 16. Distinguish Single-Instance Refresh From Cluster-Wide Refresh

`POST /actuator/refresh` only refreshes the instance receiving the request. With multiple replicas, calling the endpoint on one pod does not automatically update the other pods.

You can use Spring Cloud Bus:

~~~bash
curl --fail --silent --show-error -X POST \
  https://orders-1.internal/actuator/busrefresh
~~~

Or target selectively by service/instance if supported by your version:

~~~bash
curl --fail --silent --show-error -X POST \
  https://orders-1.internal/actuator/busrefresh/orders-service:**
~~~

Bus events are processed asynchronously. Verify each instance after the event; HTTP 200 only means the endpoint accepted the publish command. If a client is disconnected from the broker or misses the event, that instance may continue using the old value.

Do not use Bus to hide bean lifecycle bugs. If every instance receives the event yet the same singleton still keeps the old value, the cause lies in how the bean captures configuration, not in event delivery scope.

## 17. Logs and Metrics for Diagnostics

In test or staging environments, you can enable targeted logging for Spring Cloud Context, Config Client, and binding. Raise log levels only briefly, and avoid logging request bodies or secrets.

Useful signals:

| Signal | What to Observe |
| --- | --- |
| Refresh request count/result | Whether the endpoint was called and processed |
| Changed key count | Whether the Environment detected changes |
| Config fetch status/duration | Whether the client retrieved the Environment successfully |
| Active config release ID | Which release the instance is running |
| `RefreshScope` target generation | Whether a new target was created |
| Bean binding validation failure | Whether binding/rebinding threw errors |
| Pool/client generation | Which configuration the resource is using |
| Last successful application time | When runtime confirmed successful application |

Do not put secret values, tokens, passwords, or user-specific data into metric labels. Release IDs and generations should be non-sensitive metadata. If you need to verify a secret rotated, test the connection or authentication state without printing the value.

## 18. Protect Refresh Endpoints and Diagnostic Data

The `refresh`, `env`, and `configprops` endpoints can affect or expose application state.

- Expose only necessary endpoints in `management.endpoints.web.exposure.include`.
- Protect `POST` refresh with authentication and authorization.
- Restrict Actuator access to management networks or internal gateways.
- Keep sanitization enabled on `env` and `configprops`.
- Never log plaintext secrets or the full Environment.
- Audit who triggered refresh, timestamp, service, and release ID.
- Use HTTPS between Config Client and Config Server.
- If using Bus, protect broker credentials and publish/consume permissions.

Example exposing endpoints needed only for a test environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,env,configprops,refresh
~~~

Do not use this exposure list by default in production. Enable `env` and `configprops` only when required for diagnostics, with strict access controls and verified sanitization.

## 19. Ordered Diagnostic Playbook

When `POST /actuator/refresh` returns success yet a bean still holds the old value, follow these steps:

1. **Check the source**: call Config Server with the exact application/profile/label; verify revision and non-sensitive keys.
2. **Check client fetch**: inspect logs and refresh response; confirm the client retrieved the right Environment.
3. **Check Environment**: read `/actuator/env/{key}`; identify which property source wins.
4. **Check binding**: read `configprops` or inspect the bean in a test.
5. **Check bean lifecycle**: is the bean a singleton capturing `@Value`, mutable properties, or a `RefreshScope` target?
6. **Check proxy**: did the caller inject the bean through a Spring proxy or hold a manually created object?
7. **Check dependency chain**: which client, pool, cache, or executor captured the old value?
8. **Check scope**: was refresh called on a single instance or broadcast via Bus to all instances?
9. **Check runtime**: do new requests or new connections use the target value?
10. **Choose remediation**: fix binding, add refresh scope, replace resources in a controlled way, or perform a rolling restart.
11. **Verify convergence**: inspect every instance and record the release ID after applying.

If the new configuration turns out to be invalid, do not force bean refreshes by repeatedly clearing caches. Restore valid configuration or keep the current target per policy, fix the source, and retry.

## 20. Common Issues Table

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Refresh returns 200, key list is empty | Client did not receive different values or did not fetch the right source | Check Config Server, label, and profile |
| Environment updated but `@Value` stays old | Singleton captured value in constructor/field | Move config into a rebindable/`RefreshScope` bean or restart |
| `configprops` is stale | Bean not registered/rebound or binding style unsupported | Check annotations, registration, and constructor binding |
| Properties bean updated but service is old | Service copied value into a field | Read properties dynamically or recreate service |
| Bean refreshed but HTTP client is old | Client is held inside another singleton | Use refresh-aware client factory or replace resource |
| `DataSource` does not switch credentials | Pool retains credentials from creation | Create new pool, verify connections, drain old pool |
| One pod updates, other pods stay old | Only local refresh was called or Bus event did not arrive | Call Bus selectively and verify each pod |
| Remote value still overridden by local value | Environment variable/CLI/local file has higher precedence | Check origin and remote override flags |
| Old target still runs after refresh | In-flight requests or caller holds direct target reference | Wait for requests to finish; check proxy and references |
| Restart reverts to old value | Label/deployment still points to old revision | Check Config Client label and Config Server revision |

## 21. Design Principles

- Treat HTTP 200 as the endpoint result, not proof that beans have updated.
- Verify Config Server first, then Environment, beans, and runtime resources.
- Use `@ConfigurationProperties` for structured property groups; verify actual rebinding.
- Use `@RefreshScope` for beans that can be recreated safely and are called through proxies.
- Avoid copying configuration into static fields or singletons without refresh lifecycles.
- Design dependency chains so clients/pools are recreated or updated cleanly.
- For `DataSource`, executors, and long-lived resources, use handover/draining or rolling restarts.
- Check property source precedence before repeating refreshes.
- Distinguish local refresh from multi-instance Bus refresh.
- Verify each client instance using release IDs and non-sensitive behavior.
- Protect Actuator, logs, and any diagnostic data that may contain secrets.

A refresh is truly effective only when the value travels from the backend to the Environment, is picked up by the bean, and is used by runtime resources. If a bean still holds the old value, pinpoint where it captured configuration, whether it supports rebinding or recreation, and whether callers go through the proxy. Layer-by-layer inspection fixes the real cause, avoids futile repeated refreshes, and keeps Config Clients across the Spring Boot system aligned on the intended configuration.

## References

- [Spring Cloud Context – Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Cloud Config – Client Configuration](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Boot – Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
