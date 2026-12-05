# `@RefreshScope`, Scoped Proxies, and On-Demand Bean Initialization

In Spring Cloud Config, a refresh can update the `Environment` of a running application. However, a standard singleton bean does not automatically re-run its constructor or re-inject `@Value` fields just because a property has changed. `@RefreshScope` solves this by placing the bean in a refreshable scope: the application holds a proxy, while the actual target object is created on demand and can be evicted from the cache to be recreated with the new configuration.

The key point to understand is that `@RefreshScope` does not directly mutate every field of an existing object. It manages the target lifecycle behind the proxy. After the scope is refreshed, the next call through the proxy creates a new target; therefore, how beans hold references and state is critical.

## 1. The Singleton Problem When Configuration Changes

Suppose a controller injects a value from configuration:

```java
@RestController
public class GreetingController {

    @Value("${welcome.message:Hello}")
    private String message;

    @GetMapping("/welcome")
    public String welcome() {
        return message;
    }
}
```

A controller is a singleton by default. Spring creates the bean once during application context initialization and assigns `message` to the value at that time. If the Config Client refreshes the `Environment`, the `message` field in the already-created object is not automatically reassigned. Subsequent requests can still read the old value.

You may need to recreate the bean when configuration values change. `@RefreshScope` allows Spring to replace the bean's target on demand without restarting the entire application context.

## 2. How Does `@RefreshScope` Work?

`@RefreshScope` is a Spring Cloud Context scope implemented using a scoped proxy. You can visualize the lifecycle as follows:

```mermaid
sequenceDiagram
    participant Consumer as Controller / Service
    participant Proxy as Refresh-scoped proxy
    participant Cache as RefreshScope cache
    participant Target as Bean target
    Consumer->>Proxy: Invoke method
    Proxy->>Cache: Look up target
    alt Target not in cache
        Cache->>Target: Create bean and inject current configuration
        Target-->>Cache: New target
    else Target already exists
        Cache-->>Proxy: Current target
    end
    Proxy->>Target: Forward call
    Note over Cache,Target: On refresh, target is evicted from cache
    Consumer->>Proxy: Next call
    Proxy->>Cache: Look up target
    Cache->>Target: Create new target from updated Environment
```

Key steps:

1. Spring registers the bean in the refresh scope and provides a proxy wherever that bean is injected.
2. When the proxy is called for the first time, the scope checks the target cache.
3. If no target exists yet, Spring creates the real target, injects dependencies and current properties, and stores the target in the cache.
4. When the refresh scope is refreshed, the cached target is marked for destruction and evicted from the cache; the proxy remains intact.
5. The next call through the proxy creates a new target using the current configuration.

The proxy is typically created eagerly during context initialization, whereas the real target is created on demand. This is why `@RefreshScope` supports both replacing the target on refresh and lazy target initialization.

## 3. Declaring Beans with `@RefreshScope`

You can place the annotation directly on a component:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Service;

@Service
@RefreshScope
public class GreetingService {

    @Value("${welcome.message:Hello}")
    private String message;

    public String message() {
        return message;
    }
}
```

The controller injects the service as a normal dependency:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GreetingController {

    private final GreetingService greetingService;

    public GreetingController(GreetingService greetingService) {
        this.greetingService = greetingService;
    }

    @GetMapping("/welcome")
    public String welcome() {
        return greetingService.message();
    }
}
```

The controller can remain a singleton. It holds the injected proxy for `GreetingService`; each call to `message()` is forwarded by the proxy to the current target. When the target is refreshed, the controller does not need to re-inject the dependency.

### 3.1. Using `@Bean` in a Configuration Class

If a bean is created by a `@Bean` method, place `@RefreshScope` on the factory method:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class GreetingConfiguration {

    @Bean
    @RefreshScope
    GreetingFormatter greetingFormatter(
            @Value("${welcome.prefix:Hello}") String prefix) {
        return new GreetingFormatter(prefix);
    }
}
```

Placing `@RefreshScope` on a `@Configuration` class does not mean every bean declared by `@Bean` methods in that class automatically belongs to the refresh scope. If you want to refresh a specific bean, annotate that bean explicitly and verify that a proxy is injected into the consumer.

## 4. Proxies Enable Singleton Consumers to Receive New Targets

A singleton can inject a refresh-scoped bean without needing to know when configuration changes:

```java
@Service
public class NotificationService {

    private final GreetingService greetingService;

    public NotificationService(GreetingService greetingService) {
        this.greetingService = greetingService;
    }

    public String buildMessage() {
        return greetingService.message();
    }
}
```

`NotificationService` holds the proxy, not the real target. When `greetingService.message()` is called, the proxy resolves the active target. After a refresh, new calls can reach a target created with the new value.

Importantly, the consumer must call through the proxy whenever it needs to read the new value. If the consumer retrieves the value from the target once and stores it in its own field, the proxy cannot update that copy:

```java
// Example design that easily retains stale values
@Service
public class NotificationService {

    private final String startupMessage;

    public NotificationService(GreetingService greetingService) {
        this.startupMessage = greetingService.message();
    }

    public String buildMessage() {
        return startupMessage;
    }
}
```

In this example, the constructor calls the proxy to get the message and stores the string in `startupMessage`. Thereafter, the service never calls the proxy again, so the copied value stays stale. Keep the proxy and access the value when needed, or design a reconfiguration API for the consumer.

## 5. Combining with Config Client and the Refresh Endpoint

A Config Client application can load configuration from Config Server via the Config Data API:

```yaml
spring:
  application:
    name: notification-service
  config:
    import: "configserver:http://config-server:8888"
  profiles:
    active: prod
  cloud:
    config:
      label: main

management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

After updating configuration in the backend and confirming Config Server returns the new value, send a POST request to the client:

```bash
curl -i -X POST "http://localhost:8080/actuator/refresh"
```

The refresh endpoint refreshes the `Environment` and the refresh scope. The response is typically a list of changed keys, for example:

```json
[
  "welcome.message"
]
```

Then call the business endpoint:

```bash
curl "http://localhost:8080/welcome"
```

If `GreetingService` is in the refresh scope and the consumer calls through the proxy, the next call can create a new target with the new `welcome.message`. The list of keys in the response is not a list of recreated beans; you should verify the endpoint behavior to confirm the target received the expected value.

The `/actuator/refresh` endpoint only affects the instance that receives the request. With multiple replicas, you must refresh each instance or use Spring Cloud Bus. Protect the endpoint with authentication, authorization, HTTPS, and administrative network restrictions; do not expose management endpoints publicly.

## 6. `@RefreshScope` and `@ConfigurationProperties`

`@ConfigurationProperties` groups related properties into a strongly typed object. Spring Cloud Context supports rebinding eligible managed configuration beans when the Environment changes. For example:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "notification")
public class NotificationProperties {

    private String senderName;
    private Duration timeout;

    public String getSenderName() {
        return senderName;
    }

    public void setSenderName(String senderName) {
        this.senderName = senderName;
    }

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }
}
```

For eligible mutable managed beans that support rebinding, fields can receive new values without recreating the entire bean. If you want to destroy and recreate the whole bean, you can combine `@RefreshScope`:

```java
@Component
@RefreshScope
@ConfigurationProperties(prefix = "notification")
public class NotificationProperties {
    // getters and setters
}
```

Choose the mechanism according to your requirements:

| Requirement | Approach |
|---|---|
| Update fields of a mutable configuration bean via rebinding | Appropriately managed `@ConfigurationProperties` |
| Recreate the entire bean and dependencies initialized with it | `@RefreshScope` |
| Regular bean holding injected `@Value` fields that must be re-read after refresh | Place the bean in `@RefreshScope` or switch to a rebindable configuration mechanism |
| Resource with its own update API | Call the appropriate reconfigure API and manage the resource lifecycle |

For immutable records or constructor-bound properties, do not assume rebinding will mutate the existing object. Check the behavior of the Spring Boot/Spring Cloud version you are using and consider refresh scope if you need to recreate the object.

## 7. Lazy Target Initialization

Refresh scope typically creates the proxy when the application context initializes, but defers target creation until the first access. This has several consequences:

- An unused bean may not have executed its constructor or opened resources yet.
- Errors during target creation may appear on the first request rather than at startup.
- After a refresh, the new target is also usually created on the next call.
- If the bean's constructor connects to an external service, the first request after refresh may experience extra latency or connection errors.

Example of a client calling an external service in its constructor:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Component
@RefreshScope
public class PartnerClient {

    private final WebClient webClient;

    public PartnerClient(
            WebClient.Builder builder,
            @Value("${partner.base-url}") String baseUrl) {
        this.webClient = builder.baseUrl(baseUrl).build();
    }

    public Mono<String> status() {
        return webClient.get()
                .uri("/status")
                .retrieve()
                .bodyToMono(String.class);
    }
}
```

After a refresh, the new target is created when the proxy is next invoked. If creating the client is expensive or prone to failure, consider validating configuration before publishing, performing controlled warm-up, or deploying restarts with a rolling strategy instead of letting the first business request bear the full cost.

## 8. When Should You Use `@RefreshScope`?

The annotation fits beans that can be safely recreated and need to read updated configuration while the application is running, for example:

- Formatters or template services whose output changes with configuration.
- Partner integration clients that can be recreated from a new base URL, timeout, or headers.
- Feature flag or business policy coordinators designed for hot updates.
- Components with once-injected configuration that lack a dedicated field-rebind mechanism.

It should not be used for every bean. Destroying and recreating targets can cause side effects:

- Loss of caches, counters, sessions, or internal state held by the old target.
- Closing connections or resources when the old target is destroyed.
- Reopening pools/clients and causing traffic spikes on downstream systems.
- First-request latency after refresh due to initialization.
- Consumers holding a copied value from the old target continuing to use stale data.

Avoid storing long-lived business state in a refresh-scoped bean. Data such as order state, processing progress, or counters that must survive a refresh should be stored somewhere with its own lifecycle, such as a database or dedicated cache.

## 9. Proxy Limitations and Bean Design

Because Spring relies on a proxy to forward calls to the active target, proxy type and class structure affect usage:

- `final` classes or methods may be incompatible with class-based proxies because they cannot be overridden to intercept calls.
- Constructors and initialization methods should not assume the target already exists before the proxy is invoked.
- Self-invocation (a method inside the target calling another method on `this`) bypasses the proxy; do not rely on the proxy to apply scope behavior to internal calls.
- If using interface-based proxies, injection points must be compatible with the interface exposed by the proxy.
- Do not retain the underlying target or old object state elsewhere if all accesses are expected to go through the proxy.

Design beans around interfaces where appropriate, avoid `final` on classes/methods that need proxying, and check the proxy mode created by your Spring configuration. Do not use reflection or internal target-unwrapping mechanisms to hold long-lived references, as doing so defeats the purpose of a scoped proxy.

## 10. Target Refresh and Concurrency

When the scope is refreshed, the old target is evicted from the cache and Spring runs destruction on the target according to registered lifecycle callbacks. In-flight requests may already hold a reference to the old target; they can complete within the lifecycle of the current call. Subsequent calls will obtain the new target. Do not assume all running requests switch to the new target immediately or that the entire application changes configuration in an atomic operation.

If multiple initial requests arrive concurrently right after a refresh, the scope/proxy manages target acquisition, but the bean's constructor must still be safe during initialization. Avoid constructors with non-idempotent side effects or resource creation without clear cleanup.

If a bean manages threads, schedulers, listeners, or connection pools, ensure destruction callbacks properly shut down old resources before or during the transition. For critical resources, a dedicated reconfigure API or rolling restart is often more predictable than arbitrary bean destruction and recreation.

## 11. Verification and Diagnostics

When a bean does not pick up new values, check in order:

1. Does Config Server return the new value for the right application/profile/label?
2. Did the client refresh the Environment and does the response list the expected key?
3. Is the bean to be updated annotated with `@RefreshScope` or configured with an appropriate rebind mechanism?
4. Is the consumer calling through the proxy, or did it store a copy of the old value?
5. Was the new target created? Are there errors in the constructor or when opening resources?
6. Does the bean hold internal state or dependencies that were not recreated?
7. Have the other instances been refreshed?

You can add safe logging in the constructor to observe each time a target is created:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
@RefreshScope
public class GreetingService {

    private static final Logger log = LoggerFactory.getLogger(GreetingService.class);
    private final String message;

    public GreetingService(@Value("${welcome.message:Hello}") String message) {
        this.message = message;
        log.info("GreetingService target initialized");
    }

    public String message() {
        return message;
    }
}
```

Log only initialization events or non-sensitive configuration versions. Never log tokens, passwords, private keys, or the entire Environment.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Environment changed, but bean still uses old value | Bean is not in refresh scope/rebind or consumer holds a snapshot | Check annotations, binding, and how the consumer calls the dependency |
| Target initializes only on the first request | Lazy target initialization | Check constructor logs and the first access |
| First request after refresh is slow | New target must create a client or resources | Measure initialization time; consider warm-up or reconfigure |
| Refresh loses state | State lived inside the destroyed target | Move state to a bean with an appropriate lifecycle or external store |
| Class cannot be proxied | Final class/method or injection type incompatible with proxy | Check proxy mode and class/interface design |
| One replica updates, another does not | Refresh was sent to only one instance | Refresh each replica or use Spring Cloud Bus |

## 12. Workflow for Applying `@RefreshScope`

Before placing a bean into refresh scope, clearly identify which properties need updating and which components consume them:

1. Identify the configuration key and expected new value.
2. Identify the bean reading the key, its dependencies, and any resources it creates.
3. Evaluate whether recreating the bean is safe; identify any state that must live outside the target.
4. Annotate the bean or `@Bean` method to be refreshed, and verify a proxy is injected into consumers.
5. Update the remote configuration and confirm Config Server returns the new value.
6. Trigger refresh on the protected client.
7. Invoke functionality through the proxy so the new target is created; verify the value and behavior.
8. Repeat verification on other instances or use Bus if deploying event distribution.
9. Monitor initialization errors, first-request latency, and release of old resources.

`@RefreshScope` is useful when a bean can be safely recreated and consumers can continue calling through a scoped proxy. The proxy maintains a stable reference point, while the target is lazily created and replaced after a refresh. Understanding target caching, bean state, and resource lifecycles enables flexible configuration updates without causing bugs from stale beans, lost state, or unexpected reinitialization.
