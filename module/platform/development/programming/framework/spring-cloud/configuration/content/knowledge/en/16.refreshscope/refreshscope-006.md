# Limitations with Constructor Binding, Records, and Non-Refreshable Beans

Spring Cloud supports updating part of the configuration while an application is running. However, the `Environment` receiving new values does not mean every object in the application context updates automatically. `@ConfigurationProperties` rebinding requires a bean whose state can be updated; meanwhile, `@RefreshScope` requires recreating the target bean via a proxy. Design choices such as constructor binding, Java records, singletons storing values at initialization, or infrastructure beans that do not support recreation can cause refresh not to take effect as expected.

This lesson focuses on the boundary between three things: loading new values into the `Environment`, rebinding a configuration bean, and recreating a configuration-dependent bean. Understanding each helps you choose the right model for immutable configuration, stateful beans, and components that can only change via restart.

## 1. Refresh Does Not Mean Replacing Every Object in the Application

When Config Client fetches new configuration and triggers a refresh, Spring Cloud can update the `Environment`, publish an `EnvironmentChangeEvent`, rebind eligible `@ConfigurationProperties` beans, and refresh targets of beans in `@RefreshScope`.

These steps have different scopes:

| Mechanism | What Gets Updated | Main Limitation |
|---|---|---|
| Update `Environment` | Values inside `PropertySource`s | Beans already holding old values in fields do not re-read automatically |
| Rebind `@ConfigurationProperties` | Fields of rebindable configuration beans | Constructor-bound objects and records are not refreshed by the rebinder; in-place field mutation can expose intermediate state |
| `@RefreshScope` | Target bean in scope is evicted from cache and recreated on next use | Only beans actually in scope and capable of being proxied/recreated are refreshed |
| Application restart | Entire application context and components are reinitialized | Time-consuming; requires an appropriate deployment and readiness process |

For example, a bean reading a URL at initialization:

```java
import java.net.URI;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class PaymentGatewayClient {

    private final String baseUrl;

    public PaymentGatewayClient(Environment environment) {
        this.baseUrl = environment.getProperty(
                "payment.gateway.base-url",
                "https://sandbox.example.test");
    }

    public URI endpoint(String path) {
        return URI.create(baseUrl + path);
    }
}
```

This bean is a standard singleton. After the constructor runs, `baseUrl` is assigned. Changing `payment.gateway.base-url` in the `Environment` does not re-run the constructor and does not automatically update the field. To update it, use an appropriate rebinding model, place the bean in `@RefreshScope`, or restart the application.

## 2. Why Is Constructor Binding Not Directly Rebound?

Constructor binding creates an object by passing configuration values into its constructor. Once the object is created, fields are typically `final` and have no setters to mutate. Spring Cloud's standard rebinding mechanism updates an existing `@ConfigurationProperties` bean; it cannot replace arguments already passed into the constructor of an existing object.

Example of an immutable configuration class:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {

    private final URI baseUrl;
    private final Duration timeout;

    public PaymentGatewayProperties(URI baseUrl, Duration timeout) {
        this.baseUrl = baseUrl;
        this.timeout = timeout;
    }

    public URI getBaseUrl() {
        return baseUrl;
    }

    public Duration getTimeout() {
        return timeout;
    }
}
```

With constructor binding, the Binder constructs an instance from current values. When `Environment` changes, there are no setters for the rebinder to assign new values onto that instance. Creating another instance also would not automatically replace every reference other beans hold to the old instance.

Spring Cloud Commons explicitly notes that objects using constructor binding—including Java records annotated with `@ConfigurationProperties`—cannot be refreshed by this rebinding mechanism. This is an intentional limitation of immutable binding, not a YAML syntax error or Config Server issue.

## 3. Java Records and `@ConfigurationProperties`

Java records are a great choice for representing immutable configuration data. Spring Boot supports constructor binding for records; if a record only has a canonical constructor, explicit `@ConstructorBinding` is generally not required.

Example:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payment.gateway")
public record PaymentGatewayProperties(
        URI baseUrl,
        Duration timeout,
        int maxAttempts) {
}
```

Register the record using configuration properties scanning or `@EnableConfigurationProperties`:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderServiceApplication {

    public static void main(String[] args) {
        SpringApplication.run(OrderServiceApplication.class, args);
    }
}
```

The record above can be bound at startup and safely used as an immutable snapshot. However, if registered directly as a constructor-bound `@ConfigurationProperties`, Spring Cloud cannot rebind that instance on refresh. Merely adding the `/actuator/refresh` endpoint does not remove this limitation.

One distinction to make: a record can be recreated by a factory or provider located inside `@RefreshScope`. In that setup, Spring Cloud refreshes the provider proxy; the provider builds a new record from the current `Environment`. The record is a value object inside the new target, not a constructor-bound configuration bean being directly updated by the rebinder.

## 4. How a JavaBean Can Receive New Values via Rebinding

If configuration must update via the standard rebinding mechanism, you can use a mutable JavaBean with a no-arg constructor, getters, and setters. Spring Cloud can rebind the bean's fields when it receives an `EnvironmentChangeEvent`.

Example:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "payment.gateway")
public class PaymentGatewayProperties {

    private URI baseUrl = URI.create("https://sandbox.example.test");
    private Duration timeout = Duration.ofSeconds(2);
    private int maxAttempts = 3;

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

    public int getMaxAttempts() {
        return maxAttempts;
    }

    public void setMaxAttempts(int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }
}
```

Register with `@ConfigurationPropertiesScan` or:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(PaymentGatewayProperties.class)
public class PaymentConfiguration {
}
```

When a refresh emits an `EnvironmentChangeEvent`, Spring Cloud can rebind the bean's properties. This model fits parameters such as timeouts, retry counts, or endpoints that the application can adopt at runtime.

However, rebinding updates fields on the same instance. It does not automatically replace dependencies already built from old values. If `PaymentGatewayClient` already built an HTTP client or connection pool from `baseUrl`, changing the `baseUrl` field does not mean the internal HTTP client updates itself. You must design that dependency to read the current configuration, be refreshed separately, or be recreated through a proxy.

Additionally, rebinding does not guarantee every reader observes all properties at the exact same moment. During binding, another thread may observe a mix of old and new values. Spring Cloud documents a limitation with `Collection`s: a list or set being updated may temporarily be empty while the binder clears and re-adds elements. If you need a consistent snapshot for an operation, consider `@RefreshScope` or a controlled whole-object replacement model.

Resetting values back to defaults when a key is removed also has conditions. Spring Cloud only resets to class-level defaults when the bean has a no-arg constructor as its sole constructor. If the class has both a no-arg constructor and a parameterized constructor, the rebinder skips the reset step because invoking the no-arg constructor might not properly recreate initial defaults. In that case, only keys currently present in the `Environment` are rebound onto the state already held by the bean.

## 5. Using `@RefreshScope` for Beans That Must Be Recreated

`@RefreshScope` does not mutate the existing instance directly. It places the bean behind a scoped proxy. The target is lazily created when the proxy is called for the first time and held in the scope's cache. On refresh, the cached target is evicted; the next call through the proxy creates a new target from the current `Environment`.

Example:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class PaymentGatewayClient {

    private final URI baseUrl;
    private final Duration timeout;

    public PaymentGatewayClient(Environment environment) {
        this.baseUrl = environment.getRequiredProperty(
                "payment.gateway.base-url", URI.class);
        this.timeout = environment.getProperty(
                "payment.gateway.timeout", Duration.class,
                Duration.ofSeconds(2));
    }

    public URI endpoint(String path) {
        return baseUrl.resolve(path);
    }

    public Duration timeout() {
        return timeout;
    }
}
```

This bean is recreated when the proxy is called after a refresh. Consumers should retain the reference to the Spring-injected proxy instead of extracting the target and storing it in another field or caching the target object.

### Why Does the Proxy Matter?

Suppose `CheckoutService` is injected with `PaymentGatewayClient`. If Spring injects a scoped proxy, `CheckoutService` can hold the proxy throughout its singleton lifecycle. Each method call routes through the proxy to the current target. After refresh, the old target is evicted and a new target is created on the next call.

If a consumer extracts a configuration value itself or keeps a snapshot returned from the target, that snapshot does not turn into a new snapshot automatically. Clearly identify which components hold the proxy and which hold immutable data obtained from the proxy.

Another limitation is that completely deleting a key from a configuration source and refreshing does not necessarily change property presence in every bean. If logic depends on a key disappearing, design an explicit value such as `enabled: false`, a sentinel, or a well-defined default; do not rely solely on deleting a YAML line to represent runtime state.

## 6. Using an Immutable Record Inside a Refresh-Scoped Provider

When you want to keep an immutable record while still updating configuration at runtime, you can construct a new record inside an `@RefreshScope` provider. The provider is a proxyable bean; the record is simply internal data recreated each time the provider target is reinitialized.

Define the record:

```java
public record PaymentSettings(
        URI baseUrl,
        Duration timeout,
        int maxAttempts) {
}
```

Define the refreshable provider:

```java
public interface PaymentSettingsProvider {
    PaymentSettings current();
}
```

```java
@Component
@RefreshScope
public class EnvironmentPaymentSettingsProvider
        implements PaymentSettingsProvider {

    private final PaymentSettings settings;

    public EnvironmentPaymentSettingsProvider(Environment environment) {
        Binder binder = Binder.get(environment);
        this.settings = binder
                .bind("payment", Bindable.of(PaymentSettings.class))
                .orElseThrow(() -> new IllegalStateException(
                        "Missing payment configuration"));
    }

    @Override
    public PaymentSettings current() {
        return settings;
    }
}
```

The consumer injects the provider and fetches the snapshot when needed:

```java
import java.net.URI;

import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final PaymentSettingsProvider settingsProvider;

    public CheckoutService(PaymentSettingsProvider settingsProvider) {
        this.settingsProvider = settingsProvider;
    }

    public URI paymentEndpoint() {
        PaymentSettings settings = settingsProvider.current();
        return settings.baseUrl();
    }
}
```

Key imports for the provider:

```java
import java.net.URI;
import java.time.Duration;

import org.springframework.boot.context.properties.bind.Bindable;
import org.springframework.boot.context.properties.bind.Binder;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
```

In this example, `EnvironmentPaymentSettingsProvider` is the refreshed Spring bean. After the old target is evicted, the next `current()` call through the proxy creates a new provider, binds the current `Environment`, and builds a new `PaymentSettings` record. `CheckoutService` keeps the provider proxy; it does not directly store the old record in a field.

Note: do not register the `PaymentSettings` record as a constructor-bound `@ConfigurationProperties` bean and expect the rebinder to update it. The pattern above uses `Binder` to create a fresh value object inside a target with a controlled refresh lifecycle.

## 7. Beans That Cannot or Should Not Be Refreshed

Not every bean is safe to destroy and recreate. Some beans are excluded from refresh scope by default; others can technically be recreated, yet external resources or consumers retain old state.

| Bean Type | Limitation | How to Handle |
|---|---|---|
| Constructor-bound `@ConfigurationProperties` | Not rebound; records fall into this group | Use a mutable JavaBean or a refresh-scoped provider producing a new snapshot |
| Regular singleton with fields from `Environment`/`@Value` | Values are injected only at initialization | Switch to `@RefreshScope`, use a provider reading current values, or restart |
| `HikariDataSource` | Listed in `spring.cloud.refresh.never-refreshable` by default | Use a controlled pool-replacement/restart process; do not assume refresh changes the JDBC URL |
| Beans holding long-lived sockets, threads, executors, or connections | Recreating the target does not automatically close or hand off all old resources properly | Design explicit lifecycle/close handling, drain requests, and replace safely |
| Beans created from a non-refresh-scoped `@Configuration` | Refreshing the configuration class does not automatically put all inner beans in refresh scope | Annotate each bean needing refresh or refresh dependent consumers |
| Beans used in AOT/native images | Context refresh is not supported in these cases | Disable refresh and use restart/deployment to apply configuration |

### `HikariDataSource` as a Special Case

Spring Cloud lists `com.zaxxer.hikari.HikariDataSource` in `spring.cloud.refresh.never-refreshable` by default. Consequently, changing `spring.datasource.url` and calling refresh does not mean the active Hikari pool will be replaced with a new pool. This behavior is intentional to avoid unsafely recreating a connection-managing component with a complex lifecycle.

If the JDBC URL, credentials, or pool configuration must change, choose an explicit workflow: restart instances via a rolling deployment, or design a custom DataSource swap mechanism capable of draining connections, closing the old pool, and switching to a new pool. Do not simply remove Hikari from `never-refreshable` to force a refresh unless you have proven connection closing/opening and transaction handoff are safe.

### `@RefreshScope` on a `@Configuration` Class

Attaching `@RefreshScope` to a `@Configuration` class does not mean every bean declared with `@Bean` inside that class automatically refreshes. Another singleton bean may already hold a reference to an object created from old configuration. If a dependency must be recreated, place the scope on that bean itself or on the dependent component that needs reinitialization.

## 8. `extra-refreshable` and `never-refreshable`

Spring Cloud provides two properties to tune which bean types are processed by refresh scope:

```yaml
spring:
  cloud:
    refresh:
      extra-refreshable:
        - com.example.config.LegacyClient
      never-refreshable:
        - com.zaxxer.hikari.HikariDataSource
```

- `spring.cloud.refresh.extra-refreshable` adds class names of bean types to treat as refreshable when they need to be included in refresh scope.
- `spring.cloud.refresh.never-refreshable` lists bean types that must not be refreshed. `HikariDataSource` is excluded by default.

This is not a way to turn a constructor-bound `@ConfigurationProperties` bean into a rebindable bean. These properties control how refresh scope handles beans; they do not add setters to `final` fields or replace instances already held by consumers. For configuration records, use a refreshable provider/factory as shown earlier or restart the application.

## 9. Verifying Whether a Bean Truly Refreshed

Do not check only the HTTP response of the refresh endpoint. Confirm that the target bean was recreated and that consumers are calling through the proxy.

With Spring AOT transformations and native images, Context Refresh is not supported. In these applications, refresh configuration should be explicitly disabled:

```yaml
spring:
  cloud:
    refresh:
      enabled: false
```

Changes must be applied via build/deploy or a platform-supported restart mechanism.

A simple verification workflow in a test environment:

1. Start the application with `payment.gateway.base-url` pointing to a sandbox endpoint.
2. Call a method on the `@RefreshScope` bean so the target is initialized.
3. Change the value in the configuration source and update the `Environment` via the application's workflow.
4. Call the protected refresh endpoint.
5. Call the method again through the proxy and verify the new target reads the new value.
6. Check whether consumers hold old snapshots or cache results outside the proxy.

For `@ConfigurationProperties`, you can inspect bound values via Actuator `/actuator/configprops`. For `Environment`, `/actuator/env` helps view property sources and current values. Both endpoints must be secured and sanitized so secrets are not exposed.

Example exposing required management endpoints in a test environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env,configprops,refresh
```

In production, expose only truly necessary endpoints. `/actuator/refresh` typically accepts `POST`; it requires authentication, role-based authorization for operators, network access restrictions, and audit logging. Never open the refresh endpoint publicly, as an unauthorized caller could alter application behavior or trigger recreation of many beans.

Example calling the endpoint in a test environment after updating the configuration source and authenticating the request per application policy:

```bash
curl -i -X POST http://localhost:8080/actuator/refresh
```

The response may list keys detected as changed. A successful response only confirms the refresh flow ran; you still need to call through the proxy or inspect `/actuator/env` and `/actuator/configprops` to confirm actual beans/values were updated.

If refreshing a target fails during reinitialization, inspect logs and the refresh scope health indicator. Spring Cloud provides `RefreshScopeHealthIndicator` to reflect status when beans fail to re-initialize or rebind after refresh.

## 10. When Should You Restart Instead of Refresh?

Refresh fits values and beans designed to accept runtime updates. Restart fits when changes affect components whose lifecycle is tied to application startup, or that cannot be safely recreated via a proxy.

| Change | Usually Appropriate Approach |
|---|---|
| Log level | Spring Cloud can update logger levels upon receiving `EnvironmentChangeEvent` |
| Retry/timeout parameters supported by config bean | Rebind or refresh-scoped provider, after verifying consumers |
| HTTP endpoint read per call via provider | Refresh provider to generate a new snapshot |
| JDBC URL of a Hikari pool | Rolling restart or DataSource replacement mechanism with explicit drain/close |
| Already-initialized thread pool/executor | Refresh only if there is a safe shutdown and recreation procedure; otherwise restart |
| Server port, listener structure, or JVM flags | Usually requires a restart |
| Configuration in AOT/native images | Do not use Context Refresh; reconfigure at build/deploy or restart per platform capabilities |

A deployment process can classify each property as `runtime-refreshable` or `restart-required`. When a change includes both groups, the pipeline should split the rollout or perform a rolling restart after updating the configuration source.

## 11. Common Design Pitfalls

| Symptom | Possible Cause | How to Resolve |
|---|---|---|
| `/actuator/refresh` succeeds, but record still holds old value | Record is constructor-bound `@ConfigurationProperties` and is not refreshed by the rebinder | Use a mutable JavaBean or a refresh-scoped provider creating a new record |
| `Environment` has new value, yet bean remains old | Singleton bean captured field when constructor ran | Use `@RefreshScope` proxy, rebind an eligible bean, or restart |
| `@RefreshScope` bean is not recreated | Consumer bypasses scoped proxy, bean is not in scope, or target has not been called yet | Check bean definition, proxy, and injection points |
| Refreshed configuration class, but inner `@Bean` did not change | Scope on `@Configuration` does not automatically propagate to declared beans | Place scope on each bean needing refresh |
| New JDBC URL, yet connections still hit old endpoint | `HikariDataSource` is in `never-refreshable` or pool was already created | Rolling restart or controlled pool replacement |
| Consumer keeps using old configuration | Consumer stored the record/snapshot or cached results outside the proxy | Fetch fresh snapshot via provider when needed; clear dedicated caches |
| Refresh succeeds, yet new bean errors when called | New value is invalid or constructor cannot initialize | Validate before release, check logs/health, and roll back configuration |
| Some requests observe mixed old/new values | Mutable bean rebinding happens in place | Use `@RefreshScope` for a consistent snapshot or restart |

## 12. Testing Constructor Binding Limits and Refresh Scope

Include tests for both supported and unsupported cases:

- Bind a `@ConfigurationProperties` record at startup and verify initial values are correct.
- Publish an `EnvironmentChangeEvent` and verify the constructor-bound record is not mutated by the rebinder.
- Use a mutable JavaBean and verify fields are rebound when a refresh event occurs.
- Use an `@RefreshScope` provider creating an internal record, refresh the scope, and verify the next call returns a new snapshot.
- Verify the consumer holds the proxy rather than directly holding an old target or snapshot.
- Verify beans holding resources close them properly when the old target is evicted.
- Test behavior when new configuration is invalid and how the system rolls back.

Conceptual test example for a refreshable provider:

```java
// Arrange: Initial Environment has payment.max-attempts=2
PaymentSettings first = provider.current();
assertThat(first.maxAttempts()).isEqualTo(2);

// Act: Update Environment, publish refresh event, and refresh scope
// Next call through provider proxy will create a new target.

PaymentSettings second = provider.current();
assertThat(second.maxAttempts()).isEqualTo(5);
assertThat(second).isNotSameAs(first);
```

This describes the behavior to test; mutating the `Environment` and triggering refresh should use the test fixture matching your project's Spring Cloud version. Do not write a test that merely mutates a record's field and conclude the framework supports refreshing constructor-bound beans.

## 13. Principles for Choosing a Model

| Requirement | Model to Consider |
|---|---|
| Simple configuration that does not change at runtime | Constructor-bound class or record |
| Configuration needing direct rebinding | Mutable `@ConfigurationProperties` JavaBean |
| Need an immutable object yet updatable at runtime | Record/value object created inside a refresh-scoped provider |
| Bean needing reinitialization from new configuration | `@RefreshScope` on the bean itself or a provider owning that lifecycle |
| Component with complex resources/lifecycle | Restart/rolling deployment or custom swap mechanism |
| AOT/native image | Do not use Context Refresh; apply configuration via build/deploy/restart |

Do not pick constructor binding just for immutability and expect refresh to behave like a JavaBean. Conversely, do not turn every configuration class into a mutable bean solely for refresh if values only need to stay fixed for an instance's lifetime. Choose the model according to the bean's actual lifecycle requirements.

## 14. Key Principles to Remember

- Changing `Environment` does not automatically update fields already injected into regular singletons.
- `@ConfigurationProperties` rebinding updates existing beans; constructor-bound objects and Java records are not refreshed by this mechanism.
- Mutable JavaBeans with a no-arg constructor and setters work for rebinding, though in-place field updates do not guarantee consistent snapshots across readers.
- `@RefreshScope` uses a scoped proxy; targets are evicted from cache on refresh and recreated on the next call.
- Keep the proxy in consumers; do not directly retain the target or an old record snapshot if new values are needed.
- To use an immutable refreshable record, construct a new record inside a provider bean with an `@RefreshScope` lifecycle.
- `HikariDataSource` is non-refreshable by default; changing a JDBC URL usually requires a restart or a well-designed pool-replacement workflow.
- `@RefreshScope` on a `@Configuration` class does not automatically place every bean declared inside that class into the scope.
- Context Refresh is not supported for Spring AOT transformations and native images.
- Protect management endpoints, check health after recreating beans, and prepare rollback when new configuration is invalid.

Constructor binding and records enable immutable configuration modeling, whereas refresh requires the framework to update or recreate objects. When a constructor-bound `@ConfigurationProperties` bean cannot be rebound, choose a mutable JavaBean if you need field updates, or place record creation inside an `@RefreshScope` provider if you want to preserve immutability. For infrastructure beans that cannot be safely recreated, use a controlled restart or rolling deployment.

## References

- [Spring Cloud Commons – Application Context Services and Refresh Scope](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Boot – Constructor Binding and Java Records](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.constructor-binding)
- [Spring Boot Actuator – `env` and `configprops`](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
