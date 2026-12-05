# Removed Keys, Empty Values, and Cases Where Updates Do Not Behave as Expected

When configuration in Git or the Config Server changes, a Spring Boot application does not always immediately reflect that change. A new value may not yet have been fetched by the client, a removed key may expose a value from a lower-precedence source, and an empty string is not the same as a deleted property. Even when the `Environment` has been refreshed, a bean holding the old value may still need to be rebound or recreated.

In a Spring Cloud Configuration system, four steps must be distinguished: **updating the configuration source, the Config Server reading the new revision, the Config Client reloading its Environment, and beans in the application applying the new values**. If any step is incomplete, the observed result may differ from expectations.

## 1. Four Distinct States of a Property

Suppose an application uses the key `acme.billing.api-key`. This key can be in one of the following states:

| State | YAML example | Meaning |
| --- | --- | --- |
| Has a value | `api-key: abc123` | The property source provides a specific value |
| Empty string | `api-key: ""` | The key exists and its value is a zero-length string |
| Null | `api-key: null` or `api-key:` | The value is represented as null; the resolver handles it differently from an empty string |
| Undeclared | Remove the `api-key` line from the file | That property source no longer provides the key |

These states are not interchangeable. An empty string is still a value that can override lower-precedence sources. Null is typically treated by Spring's property resolver as providing no value to resolve, so a lower-precedence source may be used. When the key is completely removed, the resolver can likewise find a value with the same name in a lower-precedence `PropertySource`.

For example, locally you have:

```yaml
acme:
  billing:
    api-key: local-placeholder
```

If the Config Server has `api-key: ""`, the empty value from the remote source can win over the local value. If the Config Server returns null or no longer declares the key, the local value may resurface depending on source order and how the property source represents values. Therefore, deleting a remote key does not necessarily make the property disappear completely from the application.

## 2. An Empty String Is Not Key Deletion

In YAML, write empty strings explicitly:

```yaml
acme:
  billing:
    banner: ""
```

In a `.properties` file, an empty string can be represented by:

```properties
acme.billing.banner=
```

An empty value can be useful when intentionally clearing display text or overriding a default with an empty string. However, it can also cause errors if the application requires a non-empty value.

Example:

```java
@ConfigurationProperties(prefix = "acme.billing")
@Validated
public record BillingProperties(
        @NotBlank String banner,
        @NotNull Duration connectTimeout
) {}
```

With `@NotBlank`, an empty or whitespace-only string is invalid. If an empty configuration is bound to the bean and validation runs, the application may throw an error instead of continuing with a blank banner. If business logic permits empty values, use appropriate declaration types and validation, and clearly define what an empty state means.

Do not use an empty string as a convention for deleting a key unless all consumers agree on how to handle it. One component might interpret `""` as disabling a feature, while another might treat it as a valid but unintended value.

## 3. Null, Removed Keys, and Fallback from Lower-Precedence Sources

Spring `Environment` resolves properties across multiple `PropertySource`s in precedence order. When a higher-precedence source stops providing a value, the resolver can continue searching lower-precedence sources.

Example with two sources:

```yaml
# Config Server: billing-api-prod.yml
acme:
  billing:
    connect-timeout: 4s
```

```yaml
# Config Client: application.yml
acme:
  billing:
    connect-timeout: 2s
```

Initially, the remote source has higher precedence and the application receives `4s`. After removing `connect-timeout` from Git, the Config Server no longer provides that key in the remote property source. If the local file still has `2s`, the local value may become the selected value after a successful configuration reload.

This is an intentional fallback according to source precedence, not necessarily leftover stale remote data. To tell which case is happening, inspect `propertySources` from the Config Server and `PropertySource`s on the client side.

Null must be checked carefully. Standard Spring property resolution does not use a null value in one property source to override a value in a lower-precedence source; null is typically treated as not providing a value. How null is represented in YAML, JSON, the backend, and the Config Server version can affect the response, so inspect the actual `Environment` JSON rather than looking only at Git contents.

## 4. Key Removed in Git, Yet the Application Still Sees the Old Value

There are several common causes:

1. **Config Server has not read the new commit:** the Git working copy has not fetched the new revision, or `refresh-rate` has not reached the allowed update interval.
2. **Client has not refreshed:** the Config Server already returns new data, but the client still keeps the old `Environment`.
3. **Another source still declares the key:** a local file, environment variable, system property, or another repository in a composite backend still provides the same key name.
4. **Bean retains old state:** the `Environment` changed, but a previously created bean has not been rebound or recreated.
5. **Value cached inside the application:** code read the property once and stored it in a field, singleton, or private cache.
6. **Wrong label or profile:** the client is reading a different branch, tag, commit, or profile from where the key was removed.

Therefore, do not start by restarting the entire system. Identify which layer the change stopped at: Git, Config Server, Config Client `Environment`, or the consuming bean.

## 5. Distinguishing Config Server Refresh from Config Client Refresh

Two operations are frequently confused:

| Component | Action required | Verification question |
| --- | --- | --- |
| Config Server Git backend | Fetch/read new revision per Git backend policy | Does the Config Server response include the new commit and property sources yet? |
| Config Client | Reload configuration sources and update `Environment` | Has the client received the change or the list of changed keys yet? |
| Beans in the application | Rebind or recreate beans requiring new configuration | Is code using the new value or still holding the old object? |

Calling `/actuator/refresh` on a client does not guarantee that the Config Server has fetched the new commit from Git. If the Config Server still returns the old revision, a client that refreshes successfully will simply receive the old data again. Conversely, Git and the Config Server being updated does not mean all running clients automatically receive the change.

When using the Git backend, also check `spring.cloud.config.server.git.refresh-rate`. This setting throttles the minimum interval between remote updates when the repository is accessed; it is not an independent background fetch schedule. Ensure post-commit verification requests actually pass the appropriate fetch window or use an update mechanism designed for your deployment.

## 6. Refreshing the Environment on the Config Client

With Spring Cloud Context and Config Client, the Actuator `/actuator/refresh` endpoint can instruct the application to refresh its `Environment`. Once the endpoint is enabled, you can call:

```bash
curl -X POST http://localhost:8081/actuator/refresh
```

Configuration exposing the endpoint in a secured environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

The refresh endpoint typically returns the list of changed keys detected. Check the output and logs of the exact version to see whether changes were picked up. An empty list may mean comparable values did not change; it does not prove every bean in the application was recreated.

This endpoint can affect runtime configuration. Expose it only within a trusted network, require authentication and authorization, restrict access, and prevent unauthorized users from triggering refreshes.

## 7. Which Beans Receive the Change?

Once the `Environment` is refreshed, whether a bean reflects the new value depends on how the bean is created and holds state.

### `@ConfigurationProperties`

`@ConfigurationProperties` beans are supported by Spring Cloud for rebinding when a refresh event occurs. However, verify the bean type, registration method, and binding mechanism in use. Mutable beans with setters and immutable/constructor-bound beans have different lifecycles; do not assume all objects update identically when a key is removed.

### `@RefreshScope`

For beans that must be recreated to apply new configuration, you can use `@RefreshScope` if supported by the bean type and Spring Cloud configuration:

```java
@Component
@RefreshScope
public class BillingEndpointClient {
    private final URI endpoint;

    public BillingEndpointClient(
            @Value("${acme.billing.endpoint}") URI endpoint) {
        this.endpoint = endpoint;
    }

    public URI endpoint() {
        return endpoint;
    }
}
```

Refresh scope uses a proxy and caches target beans. On refresh, the old target is evicted from the cache; a new target is typically created the next time the proxy is invoked. Thus, the time of refresh scope invalidation and the time the bean is actually re-instantiated can differ.

Not every bean can be safely refreshed. Some resources, such as connection pools, thread pools, or clients with complex lifecycles, require dedicated replacement strategies. Check the list of non-refreshable bean types in your Spring Cloud version and test resource open/close behavior.

### `@Value` and Values Cached in Code

`@Value` is injected when the bean is created. If the bean is not in refresh scope, the injected field can continue holding the old value even though the `Environment` changed. Similarly, code that calls `environment.getProperty(...)` and stores the result in a field will not automatically update that field. Use an appropriate rebinding/recreation mechanism or read values dynamically from a component with a controlled lifecycle.

## 8. Why Removing a Key Might Not Reset the Default Value

Suppose a bean has an initialized default value:

```java
@Component
public class BillingSettings {
    private Duration timeout = Duration.ofSeconds(2);

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public Duration getTimeout() {
        return timeout;
    }
}
```

On the first bind, the remote source sets `timeout: 5s`. Later, the key is removed. If the update process simply stops calling the setter for that property, the existing object may retain the previously assigned value. The exact outcome depends on the binder, bean type, rebinding mechanism, and version; do not rely on the assumption that every key deletion automatically re-runs initializers.

For deterministic behavior:

- Declare an explicit fallback in a lower-precedence configuration source if you want to fall back to that value.
- Use `@ConfigurationProperties` with appropriate defaults/constructors and test rebinding after key deletion.
- Recreate the bean via refresh scope when the bean must reinitialize from the `Environment`.
- Write tests verifying the value after a key is deleted, not just after changing a key from value A to B.
- If the property is required, use validation to reject the missing state instead of silently retaining an old value.

## 9. Spring Cloud Bus and Refreshing Multiple Instances

`/actuator/refresh` normally refreshes a single instance. In a multi-instance system, you can use Spring Cloud Bus to broadcast refresh events to relevant applications:

```bash
curl -X POST http://billing-api-1:8081/actuator/busrefresh
```

Bus requires a broker and corresponding dependencies, such as RabbitMQ or Kafka, along with connection configuration. The `busrefresh` endpoint publishes an event over the message broker; instances receiving the event run the local refresh process and reload configuration according to their mechanisms.

Bus does not send all new configuration values as a payload replacing the Config Server. It primarily distributes a refresh signal; each client must still contact the configuration source and update its own `Environment`. If the Config Server or Git backend is still returning an old revision, all clients may refresh yet still receive old data.

When using Bus, secure the broker, authenticate the endpoint, scope destinations, and monitor per-instance status. Do not assume an HTTP 200 from the instance emitting the event means every instance processed it successfully.

## 10. Layer-by-Layer Inspection When Values Do Not Change

Follow this sequence:

1. **Git:** confirm the commit was pushed to the right branch/tag and contains the change or key deletion.
2. **Config Server:** call `/{application}/{profile}/{label}` directly; inspect `version`, `profiles`, `label`, and `propertySources`.
3. **Property sources:** identify which repositories still contain the key, especially if using composite repositories.
4. **Config Client:** call refresh on a test instance; check the return payload and Config Data/`ContextRefresher` logs.
5. **Environment:** inspect the source providing the key and the effective value using a secured Actuator `env`.
6. **Beans:** check `@ConfigurationProperties`, `@Value`, refresh scope, and internal caches.
7. **Multiple instances:** compare revisions and refresh status across instances; if using Bus, verify each consumer received the event.

For example, the Config Server response no longer contains `acme.billing.banner`, yet `/actuator/env` on the client still shows that value. The cause may be a local file or environment variable still providing the key. If the `Environment` no longer has the key yet the business API still returns the old banner, inspect beans or caches retaining stale state.

## 11. Test Matrix for Values and Keys

At minimum, test the following cases on a staging application:

| Change in Config Server | Result to verify in Environment | Result to verify in bean |
| --- | --- | --- |
| `timeout: 2s` to `timeout: 5s` | New value present with right source | Bean receives `5s` after refresh |
| Remove `timeout` from remote, local has `2s` | Local value may resurface | Bean receives fallback as designed |
| Remove `timeout` from all sources | Key absent or returns null/default per query method | Validation or default is clearly applied |
| Set `timeout: ""` | Value is empty string; conversion may fail for `Duration` | Bean reports error or handles per convention |
| Set `timeout: null` | Verify whether null is treated as providing no value | Check fallback/validation |
| Change key without refreshing client | Config Server updated, client may hold old value | Bean unchanged |
| Refresh Environment without refreshing bean | Environment updated | Bean/cache may still hold old value |
| Use Bus with multiple instances | Each client must receive new revision | Verify results on every instance |

Record requests, response metadata, property sources, refresh timestamps, and bean outcomes. Do not use real secrets in tests and do not write sensitive values into logs.

## 12. Cases Requiring a Restart Instead of a Refresh

Refresh does not replace every kind of configuration change. Properties affecting startup structure, bean creation, or components lacking refresh support may require a restart or new rollout.

Examples:

- Changing server ports, listener structure, or properties read only at startup.
- Changing configuration that builds connection pools or resources that cannot be safely closed/opened on refresh.
- Changing active profiles after the application has started; profile activation is not simply equivalent to reloading a regular property value.
- Changing properties that a third-party library reads once at object creation with no update API.

Classify properties before choosing refresh. For properties requiring a restart, the pipeline should redeploy instances via rolling update, check readiness, and ensure new instances pick up the right revision before serving traffic.

## 13. Checklist for Handling Removed Keys or Empty Values

- [ ] Confirm the change is in a Git commit on the right label.
- [ ] Confirm the Config Server returns the new revision and the property source no longer contains the deleted key.
- [ ] Check whether lower-precedence sources provide a fallback for the same key.
- [ ] Distinguish between empty string, null, and undeclared.
- [ ] Check whether the Config Client has refreshed its `Environment`.
- [ ] Check whether beans have rebound or refresh-scope targets have been recreated.
- [ ] Check `@Value`, caches, and state retained in singletons.
- [ ] Use validation for required properties and explicit defaults for optional ones.
- [ ] If using Bus, verify each instance received the event and loaded the right revision.
- [ ] Restart/roll out for properties that do not support refresh.
- [ ] Secure the refresh endpoint, Actuator, broker, and logs.

When a key is deleted or set to empty, what matters is knowing which source still defines it and which bean consumes that value. Checking Git, Config Server, Config Client `Environment`, and runtime beans in sequence helps distinguish intentional fallbacks, incomplete refreshes, and retained stale state—enabling you to choose the exact fix instead of trial-and-error configuration changes.
