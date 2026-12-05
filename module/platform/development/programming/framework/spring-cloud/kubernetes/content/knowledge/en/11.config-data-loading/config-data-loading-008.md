# Configuration Loading Timing vs. Bean Initialization

In the **Config Data Loading** chapter of **SPRING_CLOUD_KUBERNETES**, the key question is not only "which ConfigMap or Secret to read" but also "has Spring finished reading that source before which component uses the configuration?"

Normally, with Config Data properly configured, Spring Boot loads imported sources into Environment **before ApplicationContext instantiates regular application beans**. As a result, configuration from Kubernetes can participate in property binding, auto-configuration condition evaluation, and creating objects such as HTTP clients or connection pools.

However, editing a ConfigMap afterward does not automatically cause every bean to be re-instantiated. Understanding the boundary between **data loading**, **property binding**, and **creating components that use properties** helps you choose the right update mechanism, assign appropriate API permissions, and accurately interpret Pod health.

## 1. Three Moments to Distinguish

| Moment | What happens | Outcome |
| --- | --- | --- |
| Config Data loading | Reads configuration sources and places data into Environment | Values and precedence order are available for lookup |
| Binding or injection | Converts values into Java types or injects them at dependency points | Properties objects, constructor parameters, or fields are populated |
| Instantiating components that use config | Creates clients, connection pools, or business beans from received values | Objects operate with the configuration chosen at creation time |

For example, a ConfigMap provides:

```text
checkout.payment-base-url=http://payment-service
checkout.request-timeout=2s
```

Spring may have read these two strings into Environment, yet the `CheckoutProperties` object still needs binding to receive `URI` and `Duration`. Afterward, a new HTTP client bean uses the bound values to configure connections.

The three steps are connected but are not the same operation. An error can occur at any step:

- The Kubernetes API denies reading the ConfigMap.
- The timeout string cannot convert into a `Duration`.
- The property is valid by type, yet the target server is unreachable.

## 2. Typical Startup Timeline

The diagram below illustrates the normal flow of a Spring Boot application using Config Data. This is a stage-level order, not a guarantee on relative ordering among arbitrary beans.

```mermaid
sequenceDiagram
    participant Main as main
    participant Boot as Spring Boot
    participant Loader as Config Data loader
    participant K8s as Kubernetes API
    participant Env as Environment
    participant Ctx as ApplicationContext
    participant Bean as Application Bean

    Main->>Boot: SpringApplication.run(...)
    Boot->>Env: Prepare initial configuration sources
    Boot->>Loader: Process spring.config.import
    Loader->>K8s: Read selected ConfigMap / Secret sources
    K8s-->>Loader: Data or error
    Loader->>Env: Add Config Data
    Boot->>Ctx: Prepare and refresh context
    Ctx->>Ctx: Process bean definitions, config conditions
    Ctx->>Bean: Create bean, inject, bind via matching mechanism
    Ctx->>Bean: Initialization callbacks
    Boot->>Boot: Run runners and complete startup
```

If using volumes and `configtree:`, the step calling the Kubernetes API inside the Java process is replaced by reading files mounted by Kubernetes. The essential boundary remains: **Config Data is processed before regular application beans that need it are created**.

### What Runs Before Config Data

Some work already runs before Config Data finishes:

- Java code in `main` before calling `SpringApplication.run`.
- Static initializers triggered when classes are loaded.
- Early Spring Boot startup hooks and extensions.
- Determining enough information to locate and read configuration sources.

Therefore, do not apply the rule "configuration exists before beans" to every piece of Java code in the process. Early-stage extension components also should not assume they can fetch application beans as if the context were already active.

## 3. Prepare Sources Before the Application Needs to Read Them

An example configuration source:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: shop
data:
  checkout.payment-base-url: "http://payment-service"
  checkout.request-timeout: "2s"
```

Example startup configuration for loading via Spring Cloud Kubernetes:

```yaml
spring:
  application:
    name: checkout-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: shop
        sources:
          - name: checkout-settings
      secrets:
        enabled: false
```

The example intentionally reads only a ConfigMap. If the application needs a Secret, also configure the Secret source and an appropriate access mechanism; secret data must likewise be available before beans depending on it are created.

This template assumes the project uses compatible Spring Boot, Spring Cloud, and Spring Cloud Kubernetes starter versions supporting Config Data with `kubernetes:`. Bootstrap configuration from older library generations is a different mechanism; do not mix the two merely because both aim to load configuration sources early.

### Information Needed to Locate Sources Must Exist First

Source names, namespaces, client selection, cluster access details, and settings needed by the loading process must be supplied early enough from the startup environment or appropriate local configuration.

You cannot expect a Kubernetes source to supply the sole piece of information needed to find that very source. Similarly, enabling the Secret API inside a `@PostConstruct` bean cannot turn back time to alter a Config Data import that already occurred.

With the API path, the ServiceAccount and RBAC must be ready when the loader calls Kubernetes. The fact that the context has not yet created application beans does not exempt it from authorization requirements.

With the volume path, Kubernetes prepares volumes before the container uses them. If a required ConfigMap or Secret does not exist yet, the container may fail to start; that is a Pod preparation failure, distinct from a Spring binding error.

## 4. Environment Having Data Does Not Mean Every Object Is Bound

Environment is where Spring looks up properties across multiple sources by precedence. It is not a business object that automatically updates all Java fields.

Consider three ways to consume the same property:

| Usage style | Typical read timing | Consequence |
| --- | --- | --- |
| `@Value` on constructor parameter | When Spring resolves parameters to instantiate the bean | Constructor receives the value at that instantiation |
| `@Value` on field | After the constructor has run, during injection | Constructor must not rely on this field |
| `@ConfigurationProperties` | When Spring creates and binds the properties object | Provides typed fields, structure, and declared validation |

With `@ConfigurationProperties`, binding details depend on constructor binding versus JavaBean binding. Do not assume every properties object completes its constructor first and then receives values identically.

What must be ensured at the application level is that consuming beans receive a Spring-managed and processed configuration object, rather than instantiating it with `new` or accessing it too early.

## 5. Common Mistake: Reading a `@Value` Field Inside the Constructor

The following code has an injection-timing problem:

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class PaymentService {

    @Value("${checkout.request-timeout}")
    private Duration configuredTimeout;

    private final Duration effectiveTimeout;

    public PaymentService() {
        this.effectiveTimeout = configuredTimeout;
    }
}
```

When the constructor runs, `configuredTimeout` is still `null` because this is field injection. Spring can assign `configuredTimeout` afterward, yet it will not reassign `effectiveTimeout`.

This bug does not prove the ConfigMap loaded too late. Config Data may already be completely in Environment; the timing of reading the field in the object lifecycle is the issue.

One fix is constructor injection:

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class PaymentService {

    private final Duration timeout;

    public PaymentService(
            @Value("${checkout.request-timeout}") Duration timeout) {
        this.timeout = timeout;
    }
}
```

Here, Spring resolves the value before invoking the constructor. There is no need to add a Kubernetes API call inside the constructor or delay startup with a fixed wait.

`static` fields and objects you instantiate directly via `new PaymentService(...)` also do not participate fully in Spring injection merely because the class bears Spring annotations.

## 6. Express Configuration Dependencies in Bean Signatures

For a group of related properties, `@ConfigurationProperties` expresses the relationship more clearly. The example below uses Java 17 and Spring Boot 3's configuration model with Bean Validation. The project needs a matching validation library, typically via Spring Boot's validation starter.

The example classes are placed in the same `com.example.checkout` package.

### Register Properties Scanning

```java
package com.example.checkout;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class CheckoutApplication {

    public static void main(String[] args) {
        SpringApplication.run(CheckoutApplication.class, args);
    }
}
```

### Declare Typed Configuration

```java
package com.example.checkout;

import jakarta.validation.constraints.NotNull;
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "checkout")
public record CheckoutProperties(
        @NotNull URI paymentBaseUrl,
        @NotNull Duration requestTimeout) {
}
```

The keys `checkout.payment-base-url` and `checkout.request-timeout` from the ConfigMap bind into the corresponding components. If a required value is missing or cannot convert to the target type, creating the configuration object can fail.

Do not call `new CheckoutProperties(null, null)` in business code and expect Spring to fill values later. The properties object should come from Spring's registration and binding mechanism.

### Create Dependent Components After Configuration Is Available

```java
package com.example.checkout;

import java.net.URI;
import java.time.Duration;

public record PaymentClient(URI baseUrl, Duration requestTimeout) {
}
```

`PaymentClient` here is just an illustrative object storing configuration without making HTTP requests.

```java
package com.example.checkout;

import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class PaymentClientConfiguration {

    @Bean
    PaymentClient paymentClient(CheckoutProperties properties) {
        Duration timeout = properties.requestTimeout();

        if (timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException(
                    "checkout.request-timeout must be positive");
        }

        return new PaymentClient(
                properties.paymentBaseUrl(),
                timeout);
    }
}
```

The `CheckoutProperties` parameter declares the dependency: Spring must supply the bound and validated properties bean before the factory method creating `PaymentClient` uses it.

The sequence can be understood as:

```text
ConfigMap
  -> Config Data
  -> Environment
  -> CheckoutProperties
  -> PaymentClient
```

There is no need to rely on class names, file ordering, or `@Bean` method declaration order. If configuration is invalid, let creation of the dependent component fail explicitly rather than silently substituting another URL or timeout.

The example uses only non-secret properties. If a configuration object contains Secrets, avoid logging the entire object; pay particular attention to a record's auto-generated `toString()`, which includes every record component.

## 7. Where Do Initialization Callbacks Sit?

| Extension point | Relative position | Best suited for |
| --- | --- | --- |
| Constructor or `@Bean` method | During object instantiation | Receiving dependencies and building required state |
| `@PostConstruct` | After that bean's own injection, during bean initialization | Checking or preparing internal state from already-injected dependencies |
| `SmartInitializingSingleton` | After non-lazy singletons have been instantiated | Processing that needs to see the initialized singleton group |
| `ApplicationRunner`, `CommandLineRunner` | After context refresh, while finishing startup | Application-level startup work |
| Listening for `ApplicationReadyEvent` | At the final stage of normal successful startup | Reacting after the application has passed the corresponding startup phases |

Bean A's `@PostConstruct` does not mean every other bean in the system has initialized. If A needs B, express that relationship through injection. Do not assume "Spring will surely create B first because B's file comes first."

Do not move mandatory configuration loading into `ApplicationRunner` just to "ensure all beans exist." By the time runners execute, many singletons, connection pools, and clients may already have been created with old values or already failed.

Similarly, calling an API from `ApplicationReadyEvent` to fetch a password cannot retroactively fix an already-initialized DataSource. If a component has its own late-loading protocol, that must be an explicit design of the component, not an assumption about Config Data.

### Impact of Lazy Initialization

A lazy bean may be created only when first requested. Consequently:

- Config Data was still processed during startup.
- Some binding or component-creation errors may surface late if the related object has not yet been instantiated.
- The application-ready event does not prove every lazy bean has been instantiated and validated.

If a set of properties or a resource is a hard prerequisite before receiving traffic, ensure an appropriate eager initialization or check path. Do not enable lazy initialization and assume all configuration errors will still be caught before readiness.

### `@DependsOn` and `@Order` Do Not Replace Config Data

`@DependsOn` expresses initialization ordering between managed beans. It does not turn the Config Data loader into a bean you control by name, nor does it rerun the Environment preparation phase.

`@Order` applies within mechanisms that support ordering, such as runners. It is not a universal switch forcing all beans to instantiate in an arbitrary assigned order.

## 8. Configuration Can Decide Which Beans Are Created

Config Data does not only populate Java fields. Loaded properties can also be evaluated when Spring processes configuration and conditions such as `@ConditionalOnProperty`.

For example, `checkout.client-mode=real` can register a real client, while `checkout.client-mode=stub` registers a stub client in a learning environment.

This has two consequences:

1. If a property is read by a bean running too late, bean-creation conditions may have already been evaluated.
2. If the ConfigMap changes after startup, bean-creation conditions are not automatically re-evaluated to rebuild the entire bean graph.

Switching from a stub client to a real client typically requires an intentional dynamic switching design or an appropriate context rebuild/rollout. Merely changing a value in Environment does not automatically replace already-selected beans.

Spring Cloud Kubernetes features follow the same principle. If flags enabling DiscoveryClient or a LoadBalancer integration participate in startup configuration conditions, do not assume changing the flag in a ConfigMap is enough to create or tear down those beans while the application is running.

## 9. Classify Errors by Phase Instead of Adding Delays

A useful diagnostic approach is finding the **first phase that failed**.

| Phase | Symptoms you may see | What to check |
| --- | --- | --- |
| Pod or volume preparation | Container fails to start due to missing required volume source | ConfigMap/Secret existence, namespace, Pod events |
| Finding or reading source via API | Wrong source name, auth error, permission denied, API connection failure | Source name, namespace, ServiceAccount, RBAC, network |
| Binding | Cannot convert string to target type | Key name, value format, Java type |
| Validation | Missing value or constraint violation | Required properties, value ranges, validation setup |
| Creating consuming component | Client or pool cannot be created from config | Factory assumptions, value constraints, required dependencies |
| Using resource | Configuration is syntactically valid, yet target call fails | Credentials, DNS, network connectivity, target service state |

If timeout is `two-seconds` while the target property is `Duration`, adding Kubernetes API retries will not fix the type conversion failure.

If the API returns forbidden access, adding `@DependsOn` to a client will not grant permissions either.

If the Secret exists but the password is wrong, string binding can still succeed. Depending on how the DataSource or client initializes, failure may happen at bean creation or on first resource use. Do not claim every wrong password stops the application at the exact same moment.

### Optional Source Differs from Optional Property

Allowing a source to be absent handles only one layer of the problem. A bean can still require a mandatory property from that source.

For example, with the file path:

```yaml
spring:
  config:
    import: "optional:configtree:/etc/checkout/"
```

If the directory does not exist, the optional import can be skipped. Yet if `CheckoutProperties` still requires `paymentBaseUrl` and `requestTimeout`, binding/validation can still fail startup when no other source supplies those values.

With Kubernetes API imports, behavior when a ConfigMap/Secret is missing or hits an access error also depends on options and the Spring Cloud Kubernetes version. Do not assume that writing `kubernetes:` makes all missing-source errors follow one uniform policy.

Decide clearly:

- Which sources are mandatory?
- Which keys are mandatory?
- Which values have approved defaults?
- Is the app allowed to run with a feature disabled when configuration is missing?
- Which errors deserve retries, and which require fixing configuration or permissions?

A fixed `sleep` in a constructor is not a sound synchronization mechanism. It slows startup without guaranteeing the ConfigMap is right, permissions are granted, or credentials are valid.

## 10. After Startup: Which Layers Must New Values Traverse?

Distinguish startup configuration loading from updating a running application.

Suppose the client was created at 10:00 with timeout `2s`. At 10:05, the ConfigMap changes to `5s`. The following events are not synonymous:

```text
ConfigMap changed
  -> change is detected
  -> configuration source in the application is reloaded
  -> properties object is updated or recreated
  -> client handling requests uses the new timeout
```

Each arrow requires a real mechanism. If any step is unconfigured, the update chain stops at that step.

| Component | When the Kubernetes source changes | What is not guaranteed by default |
| --- | --- | --- |
| Kubernetes ConfigMap/Secret | API object holds new data | Java process has read the new data |
| Standard mounted files | Kubernetes may update files after a delay | Spring Boot automatically re-imports Config Data |
| Environment | May update if the reload mechanism actually refreshes sources | Every `@Value` field has been reassigned |
| Properties object | May rebind or recreate if a supporting mechanism exists | All binding forms, especially immutable objects, refresh identically |
| Client or connection pool | May still retain old configuration captured at creation | It reconfigures itself just because another properties object changed |

In this lesson's example, `PaymentClient` is a record storing `URI` and `Duration` when created. Creating a new `CheckoutProperties` does not automatically replace the two values stored inside the existing `PaymentClient`.

Likewise, `@Value` on a constructor is injection at bean creation time. It is not a live link continuously re-reading the ConfigMap.

### Role of Configuration Watcher

Configuration Watcher can participate in detecting changes and triggering refresh actions when properly deployed, authorized, and configured. Yet having a Watcher does not by itself prove the target client was recreated or supports in-place configuration changes.

When designing hot updates, answer separately:

1. Who watches Kubernetes resources and under which identity?
2. Which mechanism brings new data into the application?
3. Which beans are rebound, refreshed, or recreated?
4. How do dependent beans receive the new objects?
5. How are old resources closed and in-flight requests protected?

If using Spring Cloud's refresh mechanism, verify support for your bean types and version. Do not treat all `@ConfigurationProperties`, records, third-party clients, or DataSources as refreshable in the same way.

When operational requirements allow, a rollout creating new Pods typically provides a clean boundary: the fresh startup reads the new configuration set and builds a fresh bean graph. You must still manage readiness and compatibility while old and new Pods coexist.

## 11. Pod Health Cannot Be Inferred Solely from Completed Config Data Loading

Successful Config Data loading proves only that sources were processed according to the configuration policy. It does not prove every target service is usable.

| Signal | Correct meaning to understand |
| --- | --- |
| Container or Pod in Running state | Process/container is running per Kubernetes status; not equivalent to application readiness |
| Context refresh succeeded | Spring completed that phase; does not guarantee every lazy bean or external connection was exercised |
| Runners completed, application reached ready phase | Normal startup completed; real readiness still depends on configured health groups and probes |
| Readiness probe succeeded | Pod satisfies the readiness criteria you deployed |
| Liveness probe succeeded | Process satisfies liveness criteria; not necessarily that all external dependencies are healthy |

A startup probe gives Kubernetes time for initialization before other probes operate under their schedules. It cannot fix bad configuration and does not replace validation.

A readiness check may reflect mandatory dependencies for serving traffic, depending on application policy. For optional dependencies, you may need to allow degraded operation instead of blocking traffic entirely.

Do not tie every database or external API failure to liveness. An unhealthy external dependency causing continuous restarts across all Pods can make recovery harder.

## 12. Exercise: Observe the Exact Sequence

Run this in a learning environment using the ConfigMap and illustrative classes above. The activities below are practice instructions and do not require printing Secret contents or the entire Environment.

### Run 1: Valid Configuration

Set `checkout.request-timeout=2s`, start the application, and observe:

1. Config Data loads.
2. `CheckoutProperties` binds.
3. The `PaymentClient` factory receives a valid `Duration`.
4. The application completes startup if all other components succeed.

You may add educational logs in the factory or bean callback to print the non-secret timeout and phase name. Do not use log line order as an ordering contract for unrelated beans.

### Run 2: Malformed Format

Change timeout to `two-seconds`, then start a new run.

Expect the failure at the step binding to `Duration`, before the factory can successfully build a client from that properties object. What needs fixing is the configuration value, not Java file ordering.

### Run 3: Semantically Invalid Value

Change timeout to `0s`.

This value can convert into a syntactically valid `Duration`, yet it is rejected by the factory check because the lesson requires a positive timeout. This case separates type conversion failures from business constraint failures.

### Run 4: Edit Source While Bean Already Exists

Start with `2s`, then change the ConfigMap to `5s` without a rollout and without designing a refresh mechanism.

Do not assume the running client already uses `5s`. Check the Kubernetes source, the configuration source inside the application, and the value the client actually uses separately. After a successful rollout, new instances must be re-verified with the new value.

### Run 5: Demonstrate the Field Injection Bug

Use the `PaymentService` example reading a `@Value` field in the constructor. Observe the value captured in the constructor versus the field value after injection using non-secret logs or a debugger.

Then switch to constructor injection. The takeaway is identifying the right lifecycle phase rather than concluding Kubernetes loads configuration slowly.

## 13. Checklist When Designing a Bean Dependent on Kubernetes Configuration

- Are import details and source read permissions available before application beans are created?
- Does the bean receive configuration via constructor or a Spring-managed properties object?
- Is an injected field being read inside a constructor or static initializer?
- Are required properties checked for both data type and value constraints?
- Are runners or late callbacks being confused with the Config Data loading phase?
- Are `@Order`, `@DependsOn`, or a fixed wait expected to fix an import failure?
- If using lazy initialization, which errors might be deferred until first use?
- When a ConfigMap or Secret changes, which components actually receive the new value and via what mechanism?
- Is Configuration Watcher needed, or is a deployment rollout sufficient?
- Does readiness accurately reflect the serving capability the application must guarantee?

A sound design places source reading in the configuration preparation phase, type conversion and checks in the appropriate binding/initialization step, and builds components from validated configuration. When runtime changes are needed, design that update path separately and verify all the way to the objects actually using the values.