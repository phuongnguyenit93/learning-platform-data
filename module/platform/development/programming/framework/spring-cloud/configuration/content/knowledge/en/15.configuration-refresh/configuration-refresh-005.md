# @Value on Regular Singletons and Initialized Values

In Spring Boot, **@Value** retrieves values from the Spring Environment when Spring creates a bean and injects them into the bean. For a regular singleton bean, this process typically occurs once during the lifetime of the ApplicationContext. If configuration from the Config Server changes later, the Spring Environment may be refreshed, but the field or constructor value already injected into the singleton is not automatically reassigned.

This is a common reason why an application receives new configuration yet some components continue using old values. To apply changes while the application is running, you must explicitly choose an update mechanism: recreate the bean using **@RefreshScope**, read values dynamically from **Environment**, or restart the application if the component cannot be safely reconfigured.

This lesson explains when Spring resolves **@Value**, the lifecycle of singletons, what happens during configuration refresh, and how to verify that beans actually use the new values.

After this lesson, you will be able to:

- Identify when placeholders in **@Value** are resolved and injected.
- Explain why a regular singleton retains its injected value even after the Environment is refreshed.
- Distinguish between refreshing the Environment and recreating a bean.
- Use **@RefreshScope** in the right places so target beans are recreated and receive new values.
- Choose between **@Value**, **Environment**, **@ConfigurationProperties**, refresh, and restart based on requirements.
- Design tests to confirm which value application code is actually using.

## 1. @Value Is Resolved When the Bean Is Created

Spring processes placeholders in **@Value** through its dependency injection mechanism. When Spring creates a bean, it resolves the expression from the Environment and assigns the value to the corresponding constructor parameter or field.

Example:

~~~yaml
checkout:
  retry:
    max-attempts: 3
~~~

A bean reading this property via constructor injection:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class RetryPolicy {

    private final int maxAttempts;

    public RetryPolicy(
            @Value("\${checkout.retry.max-attempts:3}") int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }

    public int maxAttempts() {
        return maxAttempts;
    }
}
~~~

When Spring creates **RetryPolicy**, the placeholder is resolved. If the Environment has **checkout.retry.max-attempts=3**, the constructor receives the number 3 and stores it in the **maxAttempts** field.

The **:3** in the placeholder is the default value if the key does not exist. It is not a refresh mechanism, nor does it cause Spring to re-read the property each time the method is called.

Field injection shares the same timing behavior:

~~~java
@Component
public class CheckoutSettings {

    @Value("\${checkout.retry.max-attempts:3}")
    private int maxAttempts;

    public int maxAttempts() {
        return maxAttempts;
    }
}
~~~

Spring assigns the field during bean initialization. Once the bean has been created, changes to property sources do not automatically re-trigger field injection.

## 2. Why Do Regular Singletons Retain Old Values?

In Spring, a singleton is a single bean instance per bean definition within an ApplicationContext. The bean is created at application startup by default, or upon first access if the bean uses lazy initialization.

Once the bean is created, the injected value becomes part of the object's state. Example:

~~~mermaid
sequenceDiagram
    participant Config as Config Server
    participant Env as Spring Environment
    participant Spring as Spring Container
    participant Bean as RetryPolicy singleton

    Config->>Env: Provide max-attempts = 3
    Spring->>Env: Resolve placeholder on bean creation
    Env-->>Spring: Return 3
    Spring->>Bean: Create bean with maxAttempts = 3
    Note over Bean: Field holds value 3
    Config->>Env: New configuration max-attempts = 5
    Note over Env: Environment is refreshed
    Note over Bean: Singleton still holds maxAttempts = 3
    Spring->>Bean: Application calls maxAttempts()
    Bean-->>Spring: Return 3
~~~

Suppose the Config Server has updated the value to 5 and the client has refreshed successfully:

- The client-side Environment may now contain the new value 5.
- The **RetryPolicy** bean still holds the field **maxAttempts=3**.
- Calling **retryPolicy.maxAttempts()** still returns 3.
- Restarting the application creates a new bean and resolves the placeholder again, so the new bean receives 5.

The key distinction is configuration state versus object state. Refreshing the Environment updates the configuration data source. It does not mean every singleton object in the ApplicationContext is reinitialized.

This holds true whether using constructor injection, field injection, or setter injection with **@Value**. The injection style differs, yet the value is assigned only during bean creation; there is no automatic mechanism watching property sources to reassign it after every change.

## 3. What Does Configuration Refresh Do and Not Do?

In a Spring Cloud Config system, the refresh endpoint can instruct a client to re-fetch configuration from the Config Server and publish an environment change event.

For example, after the configuration repository has a new revision, the operator calls:

~~~bash
curl --fail --show-error -X POST \
  http://localhost:8080/actuator/refresh
~~~

The endpoint must be exposed in Actuator and protected with authentication and authorization. Example configuration in a test environment:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
~~~

When refresh succeeds, Spring Cloud updates the Environment and publishes events related to the configuration change. Components supporting the refresh mechanism can react to this change.

However, for regular singletons:

- Constructors are not re-executed merely because a property changed.
- Fields injected with **@Value** are not automatically reassigned.
- Member variables that copied configuration values retain their old values.
- A third-party library does not reconfigure itself if it lacks a mechanism to receive changes.

The refresh endpoint can return a list of property names detected as changed. That list does not prove that every bean is already using the new values. You must inspect the consuming components directly.

You must also confirm that the Config Server is serving the new revision before refreshing the client. If the Config Server still returns stale data because its backend or cache has not updated, the client refresh may technically succeed yet still receive old values.

## 4. Using @RefreshScope to Recreate Target Beans

If a bean can be safely recreated and needs to receive new configuration at runtime, Spring Cloud provides **@RefreshScope**.

Example:

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.context.config.annotation.RefreshScope;
import org.springframework.stereotype.Component;

@Component
@RefreshScope
public class RefreshableRetryPolicy {

    private final int maxAttempts;

    public RefreshableRetryPolicy(
            @Value("\${checkout.retry.max-attempts:3}") int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }

    public int maxAttempts() {
        return maxAttempts;
    }
}
~~~

Spring routes refresh-scoped beans through a proxy. When the refresh scope is refreshed, the current target bean is evicted from the cache. The next time the application calls the bean through the proxy, Spring creates a new target. During creation of the new target, **@Value** placeholders are resolved from the current Environment.

How it works:

~~~mermaid
sequenceDiagram
    participant Config as Config Server
    participant Env as Client Environment
    participant Proxy as Refresh-scope proxy
    participant Target as RefreshableRetryPolicy target

    Config->>Env: max-attempts = 3
    Proxy->>Target: Create initial target
    Target-->>Proxy: maxAttempts = 3
    Config->>Env: Update max-attempts = 5
    Note over Env: Client refreshes Environment
    Note over Proxy: Refresh scope clears target from cache
    Proxy->>Target: Next call creates new target
    Target-->>Proxy: Resolve @Value = 5
    Proxy-->>Proxy: Method returns new value
~~~

After refresh, the proxy object held by other beans may remain the same proxy instance. What changes is that the target behind the proxy is recreated when needed. Therefore, consuming beans should call through the Spring-managed proxy, rather than holding a direct reference to the old target or copying a value into a private field and expecting that field to update automatically.

**@RefreshScope** suits beans with simple configuration state that can be safely reinitialized. Do not attach this annotation mechanically to every bean. Recreating targets can affect open resources, in-flight requests, or internal state if the bean is not designed for that lifecycle.

When using **@Bean** in a configuration class, you can place **@RefreshScope** on the factory method of the bean that needs refreshing. Placing the annotation on the **@Configuration** class itself does not mean every bean declared in that class automatically belongs to refresh scope.

## 5. Comparing Ways to Read Configuration

| Reading approach | After Environment refresh | When to use |
|---|---|---|
| **@Value** in a regular singleton | Injected field/constructor value stays stale | Values that rarely change or are needed only at startup |
| **@Value** in a **@RefreshScope** bean | New target re-resolves placeholder | Bean can be recreated safely and needs hot updates |
| **Environment.getProperty** on every call | Can read new value from refreshed Environment | Values needing dynamic lookup at time of use |
| **Environment.getProperty** then stored in a field | Stored field stays stale | Unsuitable if expecting the value to update automatically |
| **@ConfigurationProperties** | Can be rebound by Spring Cloud via refresh mechanism | Structured configuration groups with data types and validation |
| Application restart | Beans are created fresh from scratch | Components not supporting refresh or requiring infrastructure reinitialization |

Example of dynamic lookup with Environment:

~~~java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class DynamicRetryPolicy {

    private final Environment environment;

    public DynamicRetryPolicy(Environment environment) {
        this.environment = environment;
    }

    public int maxAttempts() {
        return environment.getProperty(
            "checkout.retry.max-attempts",
            Integer.class,
            3
        );
    }
}
~~~

The **maxAttempts()** method queries Environment each time it is called. After the Environment is refreshed, subsequent calls can receive the new value. If the constructor reads once and stores the result in a field, the behavior reverts to that of a regular singleton.

With **@ConfigurationProperties**, Spring Cloud Context has a mechanism to rebind certain configuration beans on refresh. However, you must verify bean registration style, object immutability, copied references, and the Spring Cloud version in use. Do not assume every object that received a reference to configuration will automatically change along with it.

## 6. What If Another Singleton Holds a Copy of the Value?

Even when a configuration bean has been refreshed, another component may still hold the old value if it read the value once and stored it in its own variable.

Example:

~~~java
@Component
public class CheckoutExecutor {

    private final int maxAttempts;

    public CheckoutExecutor(RefreshableRetryPolicy policy) {
        this.maxAttempts = policy.maxAttempts();
    }

    public int maxAttempts() {
        return maxAttempts;
    }
}
~~~

**CheckoutExecutor**'s constructor calls the proxy, retrieves the current value, and stores it in the **maxAttempts** field. If the target of **RefreshableRetryPolicy** is later recreated, the field in **CheckoutExecutor** is not automatically recomputed. It retains the number copied at initialization.

This can be fixed by invoking the refresh-scoped bean at the time of use:

~~~java
@Component
public class CheckoutExecutor {

    private final RefreshableRetryPolicy policy;

    public CheckoutExecutor(RefreshableRetryPolicy policy) {
        this.policy = policy;
    }

    public int maxAttempts() {
        return policy.maxAttempts();
    }
}
~~~

Here, **CheckoutExecutor** holds the proxy injected by Spring. Every call to **policy.maxAttempts()** routes through the proxy to the active target. After the refresh scope cache is cleared and a new target is created, subsequent calls receive the new value.

Rule of thumb: if data must change upon refresh, retain a reference to the refresh-aware component and read values through it when needed. Avoid copying values into immutable fields of another singleton if you expect those values to update automatically.

## 7. Testing @Value Behavior Across Refresh

You can test the difference between a regular singleton and a refresh-scoped bean with an integration scenario.

Suppose the Config Server initially returns:

~~~yaml
checkout:
  retry:
    max-attempts: 3
~~~

The client has the two beans below; place each public class in its own Java file:

~~~java
@Component
public class OrdinaryRetryPolicy {

    private final int maxAttempts;

    public OrdinaryRetryPolicy(
            @Value("\${checkout.retry.max-attempts:3}") int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }

    public int maxAttempts() {
        return maxAttempts;
    }
}

@Component
@RefreshScope
public class ScopedRetryPolicy {

    private final int maxAttempts;

    public ScopedRetryPolicy(
            @Value("\${checkout.retry.max-attempts:3}") int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }

    public int maxAttempts() {
        return maxAttempts;
    }
}
~~~

Proceed in order:

1. Start the client and call both beans. Both return 3.
2. Change the value in the repository to 5 and confirm the Config Server returns the new value.
3. Call **POST /actuator/refresh** on the Config Client.
4. Call **OrdinaryRetryPolicy.maxAttempts()** again. The result is still 3.
5. Call **ScopedRetryPolicy.maxAttempts()**. The proxy creates a new target as needed; the result is 5.
6. Restart the application. Both beans are created anew and receive the value 5.

Expected results table:

| Point in time | Regular singleton | @RefreshScope bean |
|---|---:|---:|
| Startup with config 3 | 3 | 3 |
| Environment refreshed to 5 | 3 | Old target evicted from cache; next call creates new target |
| After calling bean via proxy | 3 | 5 |
| After restarting application | 5 | 5 |

In the test, you must invoke a method on the proxy after refresh for the new target to actually be created. If you only observe logs from the refresh endpoint without calling the bean, the target may not have been reinitialized yet at that moment.

## 8. When to Use Refresh vs. When to Restart?

Not every property is suitable for hot changes. You must evaluate whether the bean and resources using the value can be safely recreated or reconfigured.

| Configuration type | Usually suitable handling |
|---|---|
| Retry counts, feature flags, or display messages | Refresh bean or read dynamically if logic permits |
| Processing thresholds where bean can be safely recreated | **@RefreshScope** and test behavior |
| Configuration of a library that initialized a connection pool | Check reconfiguration API; may require restart |
| Server ports, listeners, or TLS loaded at startup | Usually requires restart/rolling restart |
| Static fields or singletons outside Spring | Requires redesign or restart |
| Configuration affecting in-flight transactions | Must control application timing and compatibility |

If a change affects infrastructure resources, prefer a rollout workflow with health checks and rollback capability. A successful refresh does not prove that a connection pool, HTTP client, or third-party library has updated its internal configuration.

## 9. Common Errors and Diagnostics

| Symptom | Possible cause | What to check |
|---|---|---|
| **/actuator/refresh** reports changed properties, yet singleton still returns old value | **@Value** was injected into the singleton at bean creation | Read field/value directly via method and compare with Environment |
| **@RefreshScope** bean still returns old value | Target not accessed via proxy, refresh did not succeed, or Config Server still returns old config | Check proxy, Config Server response, and refresh result |
| Consuming bean keeps old value even though config bean refreshed | Value was copied into consuming bean's field | Call through proxy at time of use instead of saving a copy |
| Calling refresh endpoint returns 404 | Endpoint not exposed or dependency/context lacks endpoint | Check Actuator exposure and Spring Cloud Context |
| Calling refresh endpoint returns 401/403 | Missing permissions or invalid authentication | Check security policy and operational identity |
| Refresh-scoped bean recreates but initialization fails | New value invalid or resource cannot be recreated | Check validation, secret-masked logs, and resource lifecycle |
| Some beans update, some do not | Beans have different lifecycle mechanisms | Inventory beans consuming configuration and inspect each one |

Do not log secret values for debugging. When verification is needed, log property names, revisions, or loaded status; mask sensitive values and secure Actuator endpoints.

## 10. Workflow for Designing a Bean with Changing Configuration

Before adding **@Value** to a bean, answer:

1. Is this value only needed at startup, or can it change while the application is running?
2. If it changes, can the bean be safely recreated?
3. Does any component copy the value into its own field or cache?
4. Can it be read directly from Environment at the time of use?
5. If using **@RefreshScope**, do callers hold the Spring proxy or an old target/value?
6. Does the change affect resources outside the bean, such as connection pools, sockets, or listeners?
7. Are there tests proving behavior before and after refresh?

For startup-only values, a regular singleton and **@Value** are a simple choice. For values needing hot updates, choose **@RefreshScope** or query Environment on each use. For hierarchical configurations requiring multiple types and validation, consider **@ConfigurationProperties** with an appropriate refresh mechanism. If resources do not support hot changes, use a restart/rolling restart.

## 11. Self-Check

1. When is a placeholder in a **@Value** constructor parameter resolved?
2. Why can the Environment contain a new value while a field in a singleton still holds the old value?
3. Does calling **POST /actuator/refresh** re-run the constructors of all singletons?
4. How does **@RefreshScope** use proxies and target caching?
5. Why can a singleton holding a refresh-scoped proxy see the new target, while a singleton that copied an integer from the target does not automatically update?
6. When is calling **Environment.getProperty()** on each invocation preferable to injecting **@Value** once?
7. Which configuration changes typically require a restart rather than a refresh?
8. What must be verified to prove the application is using the new value after refresh?

Create two test beans: a regular singleton and a bean with **@RefreshScope**. Inject the same key with **@Value**, start with value 3, change remote configuration to 5, and call refresh. Compare the results via each bean and via a consuming singleton holding the proxy. Then modify the consuming singleton to copy the value into a field, and observe why the copy remains stale. Record the findings and identify where dynamic lookup, refresh scope, or restart is required.

## References

- [Spring Cloud Commons — Refresh Scope and Refreshing the Configuration](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Cloud Config Client — Refreshing Configuration](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Framework — @Value Annotation](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/value-annotations.html)
