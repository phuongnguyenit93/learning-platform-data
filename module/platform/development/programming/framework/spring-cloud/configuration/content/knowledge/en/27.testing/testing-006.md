# Testing Refresh, Rebinding, and RefreshScope Bean Lifecycle

Spring Cloud Config allows applications to receive updated configuration when a repository changes. However, a single refresh involves multiple steps: the client re-fetches property sources, updates the `Environment`, rebinds certain configuration beans, and refreshes the targets of `@RefreshScope` beans. Each step has its own lifecycle, so merely checking that the endpoint returns HTTP success is not enough to prove the application uses the new values.

Refresh testing must confirm three things: **values in the Environment changed**, **supported beans received the new values**, and **refresh-scoped beans are recreated at the right time**. At the same time, tests must verify that components that do not support refresh — such as the embedded server, `@ConditionalOnProperty` conditions, or one-time initialized resources — still require a restart by design.

## 1. Distinguishing the Steps in a Refresh

A refresh from Spring Cloud Config typically follows this sequence:

1. The client re-requests configuration from Config Server or the corresponding remote source.
2. Remote `PropertySource` entries are updated in the Spring `Environment`.
3. Spring Cloud publishes an `EnvironmentChangeEvent` containing the keys detected as changed.
4. Supported `@ConfigurationProperties` beans can be rebound.
5. Cached targets inside `@RefreshScope` are invalidated; a new target is created the next time the proxy is invoked.

```mermaid
flowchart TD
    A[Config source changes] --> B[Client fetches remote properties]
    B --> C[Environment is updated]
    C --> D[EnvironmentChangeEvent]
    D --> E[Rebind supported ConfigurationProperties]
    C --> F[Invalidate RefreshScope targets]
    E --> G[Bound bean exposes new values]
    F --> H[Next proxy call creates a new target]
    G --> I[Verify application behavior]
    H --> I
```

These steps can be triggered via `/actuator/refresh`, `ContextRefresher`, or Spring Cloud Bus. Testing each step separately helps isolate whether a bug lies in remote config fetching, Environment updating, rebinding, or target lifecycle.

## 2. Distinguishing Environment Update, Rebind, and RefreshScope

| Mechanism | Affected Target | What to Verify |
|---|---|---|
| Environment update | `PropertySource` and values looked up via `Environment` | `Environment.getProperty()` returns the new value from the expected source. |
| Configuration properties rebind | Beans managed by `@ConfigurationProperties` and Spring Cloud's rebind mechanism | The bean's getters return new values after the event. |
| `@RefreshScope` | Target of a bean inside the refresh scope | The old target is destroyed/invalidated; the next call receives a new target. |
| Restart application context | The entire bean graph and startup resources | Used for changes that refresh cannot apply. |

A value in `Environment` may have changed while an ordinary singleton still holds the old value because it was injected into a field or constructor at startup. Similarly, a rebound bean does not automatically update copies that another bean stored in its own field.

`@RefreshScope` is not a mechanism that rebinds every bean. It creates a proxy managing the target by scope; upon refresh, the target is evicted from the cache and recreated on the next call through the proxy.

## 3. Preparing Dependencies and Test Context

Tests require Spring Boot Test and Spring Cloud Context. Applications using Spring Cloud Config typically already have the context components via the Config Client dependency; when creating an isolated test context, declare the corresponding dependencies in test scope.

Gradle example:

```gradle
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Manage versions through a Spring Cloud release train compatible with Spring Boot. Do not add individual versions for each Spring Cloud module if the project uses a BOM.

In tests, register refreshable beans and configure properties the same way the production application operates. For tests focused on scope lifecycle, `@EnableRefreshScope` can be enabled explicitly. For full integration tests, let Config Client auto-configuration create the components matching the application configuration.

## 4. Creating Sample Beans to Test RefreshScope

Example of a service holding a message injected from configuration:

```java
@Component
@RefreshScope
public class BannerService {

    private final String message;

    public BannerService(
            @Value("${app.banner.message:Hello}") String message) {
        this.message = message;
    }

    public String message() {
        return message;
    }
}
```

The constructor only runs when the target is created. When refresh scope invalidates the current target, the next `message()` call through the proxy creates a new target and injects the current value from the Environment.

You can add a target identifier so tests can prove the target was recreated:

```java
@Component
@RefreshScope
public class RefreshableWorker {

    private final UUID instanceId = UUID.randomUUID();
    private final String mode;

    public RefreshableWorker(
            @Value("${app.worker.mode:default}") String mode) {
        this.mode = mode;
    }

    public UUID instanceId() {
        return instanceId;
    }

    public String mode() {
        return mode;
    }
}
```

A different `instanceId` after refresh proves a new target was created. In production, you do not need to add this identifier unless it serves observability; this is a lifecycle testing technique.

## 5. Testing That Targets Are Recreated After Refresh

The test below updates a mutable `MapPropertySource`, then asks `RefreshScope` to refresh targets:

```java
@SpringBootTest(properties = "app.banner.message=Hello")
@EnableRefreshScope
class RefreshScopeLifecycleTest {

    @Autowired
    BannerService bannerService;

    @Autowired
    RefreshScope refreshScope;

    @Autowired
    ConfigurableEnvironment environment;

    @Test
    void createsNewTargetWithUpdatedEnvironmentValue() {
        assertEquals("Hello", bannerService.message());

        Map<String, Object> updated = new HashMap<>();
        updated.put("app.banner.message", "Welcome");
        environment.getPropertySources().addFirst(
            new MapPropertySource("test-refresh", updated)
        );

        refreshScope.refreshAll();

        assertEquals("Welcome", bannerService.message());
    }
}
```

The test intentionally does two things: adds a source with a new value to the Environment and invalidates refresh scope targets. `refreshScope.refreshAll()` only refreshes targets in scope; it does not fetch from Config Server or modify property sources by itself. In integration tests, fetching and updating the Environment must be tested using `ContextRefresher` or the actual refresh endpoint.

To prove a new target was created, read `instanceId()` before and after `refreshAll()` and assert the two UUIDs differ. Also assert that `mode()` or `message()` changed to prove the new target uses the current configuration.

## 6. Testing ConfigurationProperties Rebinding

Spring Cloud provides a mechanism to rebind managed `@ConfigurationProperties` beans upon receiving an `EnvironmentChangeEvent`. Example mutable bean:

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

Register the bean using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. Tests can update the Environment and publish an event containing the changed keys:

```java
@SpringBootTest
@EnableConfigurationProperties(LimitProperties.class)
class ConfigurationPropertiesRebindTest {

    @Autowired
    ConfigurableEnvironment environment;

    @Autowired
    ApplicationEventPublisher events;

    @Autowired
    LimitProperties limits;

    @Test
    void rebindsPropertiesAfterEnvironmentChangeEvent() {
        assertEquals(100, limits.getMaxOrders());

        Map<String, Object> values = new HashMap<>();
        values.put("app.limits.max-orders", 250);
        environment.getPropertySources().addFirst(
            new MapPropertySource("test-update", values)
        );

        events.publishEvent(new EnvironmentChangeEvent(
            this, Set.of("app.limits.max-orders")
        ));

        assertEquals(250, limits.getMaxOrders());
    }
}
```

This test verifies the rebind listener in Spring Cloud Context, not Config Server fetching. The bean must be registered in the `ApplicationContext` and be of a type supported by the rebind mechanism. For constructor-bound/immutable properties or beans with special lifecycles, check refresh support in the version in use; you may need to place the bean in `@RefreshScope` or recreate the context.

## 7. Comparing Rebound Beans with RefreshScope Beans

The two approaches behave differently:

| Criterion | `@ConfigurationProperties` rebind | `@RefreshScope` |
|---|---|---|
| Update mechanism | Binder writes new values into the managed bean. | Current target is invalidated; a new target is created when the proxy is called. |
| Bean identity | Usually keeps the same bean instance. | Proxy is kept; the inner target is replaced. |
| Best suited for | Groups of mutable properties that can be safely rebound. | Beans that must be reconstructed from new configuration with clear target lifecycle. |
| Primary test | Assert getters return new values after `EnvironmentChangeEvent`. | Assert a new target is created and behavior uses new values. |
| Limitations | Does not update copies of values already held by other consumers. | Does not automatically rebuild the entire `ApplicationContext` or out-of-scope resources. |

There is no need to apply both mechanisms to every bean. Choose based on how the bean consumes configuration and whether it can safely change at runtime.

## 8. Verifying Ordinary Singletons Do Not Auto-Refresh

A singleton outside refresh scope can retain values injected at startup:

```java
@Component
public class StartupBanner {

    private final String message;

    public StartupBanner(
            @Value("${app.banner.message:Hello}") String message) {
        this.message = message;
    }

    public String message() {
        return message;
    }
}
```

After adding a new property source, `Environment.getProperty("app.banner.message")` may return `Welcome`, while `StartupBanner.message()` still returns `Hello`. This is expected behavior: constructors do not re-run merely because the Environment changes.

Tests should document this boundary to prevent code from assuming all `@Value` injections update automatically:

```java
assertEquals("Welcome", environment.getProperty("app.banner.message"));
assertEquals("Hello", startupBanner.message());
```

If a singleton needs dynamic values, consider reading from a rebindable configuration bean, applying `@RefreshScope` where appropriate, or designing an explicit state update API. Do not create static caches or copy values into other fields without a synchronization mechanism.

## 9. Testing ContextRefresher and RefreshEndpoint

The scope/rebind tests above do not prove the client fetches new configuration from a remote server. To test the full path, test refresh orchestration:

- Config Client accesses the Config Server fixture.
- The repository fixture changes from the old value to the new value.
- The client calls `ContextRefresher.refresh()` or the exposed refresh endpoint.
- The test verifies the list of changed keys, the Environment, and the beans after refresh.

In Spring Cloud Context, `RefreshEndpoint` provides the refresh operation for Actuator when required dependencies and auto-configurations are present. You can test via HTTP POST `/actuator/refresh` in an integration test or invoke the endpoint bean directly. For HTTP tests, expose `refresh` only in the test profile and use `MockMvc`/`WebTestClient` matching the application stack.

Example request:

```bash
curl -X POST http://localhost:8080/actuator/refresh
```

The endpoint returns the keys detected as changed during the refresh. An empty list is not necessarily an error: the remote source may be unchanged or the refresh may not have detected any differing keys. Therefore, tests must assert both the response and Environment/bean values.

Do not mock `ContextRefresher` in an end-to-end test if the objective is verifying remote fetching. Mocking is suitable for controller/orchestration unit tests, while integration tests must let the real refresh mechanism run through the property source locator of the version in use.

## 10. Integration Testing with a Config Server Fixture

A complete integration test can use an in-test Config Server, WireMock for the Environment endpoint, or Testcontainers with a Config Server image and repository fixture. The fixture structure should pin application/profile/label:

```text
test-config-repo/
├── application.yml
└── orders-service-test.yml
```

Initially, the fixture contains:

```yaml
app:
  banner:
    message: Hello
```

After the test updates the backend fixture, the value becomes:

```yaml
app:
  banner:
    message: Welcome
```

Test steps:

1. Start the Config Server fixture and wait for health/readiness.
2. Start Config Client with application `orders-service`, profile `test`, and a fixed label.
3. Assert the remote property source and initial value `Hello`.
4. Update the fixture/backend so Config Server returns `Welcome`.
5. Call the refresh endpoint or `ContextRefresher.refresh()`.
6. Assert the Environment returns `Welcome`.
7. Assert the `@ConfigurationProperties` bean rebound.
8. Assert the `@RefreshScope` bean creates a new target and returns `Welcome`.
9. Assert ordinary singletons still retain old values if not designed to refresh.

If using a real Git backend, ensure Config Server has fetched the new commit before the refresh step. If using WireMock, stubs must replicate the exact response schema and request path of the Config Client version; do not return an arbitrary JSON payload that does not match the Environment API.

## 11. Testing Spring Cloud Bus Refresh

Bus tests verify that an event is delivered to the right clients and triggers a refresh on those clients. With RabbitMQ or Kafka, Testcontainers can run a real broker in integration tests.

One test scenario:

1. Start Config Server, the broker, and two Config Clients sharing a Bus destination.
2. Client A and Client B load the same initial configuration.
3. Update remote configuration.
4. Call `/actuator/busrefresh` or a targeted refresh endpoint.
5. Wait for target clients to receive the event and fetch the new configuration.
6. Assert the Environment, rebound beans, and RefreshScope targets on each client.
7. With a targeted destination, confirm out-of-scope clients did not refresh.

Bus is an asynchronous mechanism. Do not use a fixed `Thread.sleep()` as the sole condition because broker/network timing varies. Use Awaitility or polling with a timeout to wait for the expected value:

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() ->
    assertEquals("Welcome", clientA.bannerService().message())
);
```

In real tests, wait for each client by application/Bus ID and verify clients outside the destination keep their state as designed. Do not assert only the HTTP response of the event-publishing endpoint because a successful HTTP response does not prove all consumers finished processing.

## 12. Testing Limitations: Properties Requiring Restart

A good refresh test must also prove what refresh does not do. Examples:

| Change | Test Expectation |
|---|---|
| Value in `Environment` | Can change after remote fetch/refresh. |
| Supported mutable `@ConfigurationProperties` | Getters can receive new values after rebind. |
| `@RefreshScope` bean | A new target is created when the proxy is invoked. |
| Ordinary `@Value` singleton | Retains injected value unless a custom update mechanism exists. |
| `@ConditionalOnProperty` | Bean creation conditions are not re-evaluated on refresh. |
| `server.port` | Embedded server does not rebind its port merely because Environment changes. |
| DataSource/pool or messaging client | Existing resources may continue using old endpoints/settings. |

For startup-only properties, integration tests should start a new context/instance with the updated configuration and verify resources are created properly. Do not try to force `RefreshScope.refreshAll()` to prove the server port or bean graph changed.

## 13. Testing Errors and Edge Cases

Tests should cover the following cases:

- Config Server unreachable: refresh reports an error or keeps the previous state per policy; never silently report success.
- Remote property source returns the same values: changed keys list may be empty and beans need not be recreated unnecessarily outside refresh scope rules.
- Property removed: verify Environment and binding handle missing keys/defaults as expected.
- Invalid new value: validation or target creation must fail observably; do not leak secrets/sensitive values in exception logs.
- Refresh target fails to create new resource: verify behavior once the old target was invalidated and how the application recovers.
- Two consecutive refreshes: no leaks or dangling old resources retained.
- Refresh concurrent with in-flight requests: verify old beans and resources close safely according to lifecycle.
- Multiple clients receiving a Bus event: one client failing must not be treated as proof that all clients refreshed successfully.

For beans holding resources such as HTTP clients, connection pools, or file watchers, tests should confirm old resources are closed and new resources work. Creating a new target while the old target fails to release resources can still cause leaks.

## 14. Test Isolation and Avoiding Flaky Results

Refresh tests often mutate the Environment while the `ApplicationContext` is running. Prevent state from leaking across tests:

- Use a test-specific property source name and remove it from `MutablePropertySources` during cleanup if the context is reused.
- Do not share mutable static maps across test classes.
- Refresh the scope or close the context after tests so stale targets are not retained.
- Use `@DirtiesContext` when a test genuinely alters the context in an unrecoverable way; avoid applying it to every test as it slows down the suite.
- Set explicit timeouts for Config Server, brokers, and asynchronous polling.
- Use fixed fixtures/labels instead of continuously changing branches.
- Prevent developer machine environment variables or system properties from implicitly affecting results.
- Do not log the full Environment or secret values in assertion failures.

If a test uses `@SpringBootTest(properties=...)`, remember that the test property source has high precedence. Do not use it to redeclare a key you need to prove is fetched from Config Server, unless the test is intentionally checking overrides.

## 15. Protecting Refresh Endpoints in Tests and Production

`/actuator/refresh` and `/actuator/busrefresh` can alter the runtime behavior of an application or multiple clients. In tests, expose endpoints in a test profile to verify the HTTP contract. In production, expose only necessary endpoints and require appropriate authentication/authorization.

Example minimal exposure config in a test profile:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

Never expose `refresh`, `busrefresh`, or sensitive Actuator endpoints to the public Internet without protection. Security tests should confirm unprivileged callers receive `401` or `403` per policy and cannot trigger a refresh.

## 16. Suggested Test Matrix

| Component | Test Input | Key Assertion |
|---|---|---|
| Environment | Modify property source | `getProperty()` returns new value and expected source. |
| `@ConfigurationProperties` | Publish `EnvironmentChangeEvent` | Getters receive new values after rebind. |
| `@RefreshScope` | Update Environment then refresh scope | Target ID changes and methods return new values. |
| Ordinary singleton | Update Environment | Injected values stay unchanged without a dedicated mechanism. |
| ContextRefresher/RefreshEndpoint | Remote fixture changes then call refresh | Changed keys, Environment, and beans are correct. |
| Spring Cloud Bus | Publish event through broker | Target clients refresh; out-of-scope clients ignore targeted events. |
| Startup-only property | Boot new instance | Server/beans/resources are created with new configuration. |
| Failure path | Remote server/broker fails or value is invalid | Error is observable; status does not falsely report success. |

## 17. Common Pitfalls When Testing Refresh

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Environment changes but bean does not | Ordinary bean kept injected value; not rebound or RefreshScope. | Inspect how the bean consumes properties; use rebind/scope or restart as appropriate. |
| `@RefreshScope` bean is not recreated | Bean not accessed via proxy, scope not registered, or test only mutated Environment. | Check proxy/scope and invoke refresh scope after updating property sources. |
| New bean still gets old value | Higher-priority source still holds old value or property source was not updated. | Inspect Environment and `PropertySource` order before refreshing targets. |
| ConfigurationProperties does not rebind | Bean not registered properly, unsupported binding style, or event missing key. | Check registration, event key set, and Spring Cloud version. |
| Refresh endpoint returns empty list | No keys detected as changed or remote fetch has not seen new revision. | Check Config Server version/response and property sources. |
| Bus endpoint succeeds but one client did not update | Event is asynchronous, client lost broker connection, or fetch failed. | Monitor each client and use polling with timeout. |
| Old resources still persist | Old target did not close resources or consumer holds a direct reference. | Check destroy lifecycle and resource ownership. |
| Test passes alone but fails in full suite | Mutable Environment/state shared between tests. | Isolate property sources, cleanup, and context lifecycle. |

## 18. Summary

- Refresh involves fetching remote config, updating the Environment, publishing `EnvironmentChangeEvent`, rebinding supported beans, and invalidating `@RefreshScope` targets.
- Test Environment, `@ConfigurationProperties`, and `RefreshScope` separately because each mechanism has a different lifecycle.
- `RefreshScope.refreshAll()` only invalidates scope targets; it does not fetch from Config Server or alter the Environment by itself.
- Use `EnvironmentChangeEvent` to test rebinding in unit/slice tests; use `ContextRefresher`/`RefreshEndpoint` to test full orchestration.
- Test `@RefreshScope` by proving targets are recreated and consume new values through the proxy.
- Ordinary singletons, `@ConditionalOnProperty` conditions, `server.port`, and startup-only resources do not update automatically on refresh.
- Integration tests must check remote fetch, changed keys, Environment values, and bean behavior; Bus tests must wait for each client to process events asynchronously.
- Isolate mutable property sources, clean up contexts/resources, and protect refresh endpoints so tests remain reliable and safe.
