# When Manual Configuration Causes Auto-Configuration to Back Off

Spring Boot can automatically configure many application components based on dependencies, properties, and beans already present in the ApplicationContext. When a developer declares manual configuration, part of auto-configuration may intentionally skip creating the corresponding bean or configuration. This is the coordination mechanism between default configuration and application-controlled configuration.

With Spring Session, this mechanism determines how the application creates the repository, registers the filter, and sets up cookies. Understanding which conditions cause auto-configuration to back off helps prevent missing beans, two session management mechanisms running at once, or runtime behavior differing from your intent.

## 1. How Does Auto-Configuration Work?

In a Spring Boot application, `@SpringBootApplication` includes `@EnableAutoConfiguration`. This annotation tells Spring Boot to locate matching auto-configuration classes on the classpath and include them when building the ApplicationContext.

Auto-configuration is not a rigid configuration that always applies unconditionally. Each class or bean typically carries conditions. Common conditions include:

| Condition | Meaning |
|---|---|
| `@ConditionalOnClass` | Applies only when a specified library class is present on the classpath |
| `@ConditionalOnMissingClass` | Applies only when the specified class is absent from the classpath |
| `@ConditionalOnProperty` | Applies only when a property has a value matching the condition |
| `@ConditionalOnBean` | Applies only when the ApplicationContext already contains a matching bean |
| `@ConditionalOnMissingBean` | Applies only when no matching bean exists yet |
| `@ConditionalOnWebApplication` | Applies only within the specified web application type |
| `@ConditionalOnResource` | Applies only when the specified resource exists |

For example, an auto-configuration might create a default bean when the application has not supplied a corresponding one:

```java
@Configuration(proxyBeanMethods = false)
class ExampleServiceAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean(ExampleService.class)
    ExampleService exampleService() {
        return new DefaultExampleService();
    }
}
```

If the application does not declare `ExampleService`, Spring Boot creates `DefaultExampleService`. If the application provides a matching `ExampleService` bean, the `@ConditionalOnMissingBean` condition is no longer satisfied and the default bean factory method is not applied.

This is commonly called *auto-configuration back-off*: auto-configuration steps aside when the application has already supplied the corresponding configuration. Back-off occurs within the scope of that specific condition. A single default bean may be skipped while other auto-configurations continue operating normally.

## 2. Why Does Manual Configuration Trigger Auto-Configuration Back-Off?

Auto-configuration is designed with the assumption that an application may need to replace certain defaults. If Spring Boot always created default beans regardless of application beans, the ApplicationContext could end up with multiple beans for the same role and injection would become ambiguous.

`@ConditionalOnMissingBean` is the standard way to avoid that situation. When a matching bean already exists, Spring Boot treats it as a signal that the application wants to control that component itself.

Common sources of manual configuration:

- A `@Bean` method in a `@Configuration` class.
- A `@Component`, `@Service`, or `@Repository` class discovered by component scan.
- An `@Enable...` annotation that brings in additional configuration via import.
- Another library registering a bean of the same type before the auto-configuration condition is evaluated.
- A configuration dedicated to an active profile.

For example, the application declares its own bean:

```java
@Configuration(proxyBeanMethods = false)
class ApplicationServiceConfiguration {

    @Bean
    ExampleService exampleService() {
        return new CustomExampleService();
    }
}
```

When Spring Boot evaluates `ExampleServiceAutoConfiguration`, the application's `ExampleService` bean is already registered. The `@ConditionalOnMissingBean(ExampleService.class)` condition is no longer true, so `DefaultExampleService` is not created.

Keep in mind that a custom bean can affect the outcome of other conditions. After adding manual configuration, check auto-configurations that depend on that bean, especially if the new bean implements only part of the functionality that the default configuration previously provided.

## 3. Back-Off Does Not Mean Disabling All of Spring Boot

Conditions can be placed on the entire configuration class or on individual `@Bean` methods.

- If the condition on a `@Bean` method is not met, Spring skips that bean; other beans in the same configuration class can still be created.
- If the condition on the whole configuration class is not met, that configuration class is not applied.
- If another auto-configuration has independent conditions, it can still run normally.

Example:

```java
@Configuration(proxyBeanMethods = false)
class MessagingAutoConfiguration {

    @Bean
    @ConditionalOnMissingBean(MessagePublisher.class)
    MessagePublisher messagePublisher() {
        return new DefaultMessagePublisher();
    }

    @Bean
    MessageFormatter messageFormatter() {
        return new DefaultMessageFormatter();
    }
}
```

If the application declares its own `MessagePublisher`, the default publisher bean is skipped. `MessageFormatter` can still be created because that method has no corresponding missing-bean condition.

This is why, when a feature is not auto-configured, you must identify the exact bean or configuration class that backed off. Do not conclude that `@EnableAutoConfiguration` was disabled simply because one default bean did not appear.

## 4. Distinguish Configuration Properties, Custom Beans, and Auto-Configuration Exclusions

There are three common ways to change Spring Boot's default behavior. Each has a different scope of impact.

### 4.1. Change Properties to Tune Default Configuration

If auto-configuration provides a property for what you need to change, prefer configuring the property. This keeps Spring Boot creating and wiring components as designed.

Illustrative session configuration example:

```yaml
spring:
  session:
    timeout: 30m
    redis:
      namespace: shop:session
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
```

Property names and scope may vary across Spring Boot versions and Spring Session modules. Cross-check the configuration metadata for the exact dependency versions in your project. The main takeaway is: if you only need to change the timeout, namespace, or connection details, look for supported properties before creating a custom repository or filter.

### 4.2. Declare a Bean to Replace a Default Component

When custom behavior is required, the application can declare a bean matching the contract checked by auto-configuration. If the condition is `@ConditionalOnMissingBean`, the application's bean causes the corresponding default bean to back off.

In Spring Session, a classic example is supplying a `CookieSerializer` to control the cookie name or cookie attributes:

```java
@Configuration(proxyBeanMethods = false)
class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("SHOPSESSION");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        return serializer;
    }
}
```

This bean customizes how session cookies are serialized. It does not mean the application supplied its own `SessionRepository`; Spring Boot can still configure the Redis or JDBC repository if the corresponding conditions are met.

This example shows why you must inspect the exact bean type. Customizing the serializer should not be confused with replacing the entire session storage mechanism.

### 4.3. Exclude an Auto-Configuration

When you want to prevent a specific auto-configuration from applying, Spring Boot supports exclusion via the `spring.autoconfigure.exclude` property or the `exclude` attribute of `@SpringBootApplication` / `@EnableAutoConfiguration`.

Example syntax:

```yaml
spring:
  autoconfigure:
    exclude:
      - com.example.SomeAutoConfiguration
```

The class name in the example is a placeholder; use the actual auto-configuration class name your project wants to exclude. Exclusion has a broader impact than providing a bean so `@ConditionalOnMissingBean` backs off naturally. Once you exclude a configuration, the application is responsible for supplying any required components that configuration previously created.

Do not exclude an entire configuration group just to change one minor property. After excluding, list all beans and infrastructure the feature still needs, and verify they are fully registered.

## 5. Spring Session: When Does Default Configuration Back Off?

In a Spring Boot Servlet application, Spring Session integrates with Servlet `HttpSession`. Spring Boot can use dependencies, connection configuration, and properties to choose how sessions are stored, then register the appropriate integration components.

With Redis, the Spring Session Data Redis dependency plus Redis configuration enables the application to use the Redis repository. With JDBC, the Spring Session JDBC dependency and a `DataSource` allow sessions to be stored in relational tables.

In Boot versions supporting store selection via properties, you can pick the store and tune the timeout via `application.yml`. Use the exact property names supported by the version you run. Do not copy configuration from another Boot version without checking metadata.

Several manual actions can alter the session-related auto-configuration branch:

| Manual Configuration | Possible Impact |
|---|---|
| Providing a matching `SessionRepository` | Auto-configuration conditioned on a missing repository may skip creating the default repository |
| Using `@EnableRedisHttpSession` | Imports Spring Session Redis configuration explicitly; related auto-configurations may back off |
| Using `@EnableJdbcHttpSession` | Imports Spring Session JDBC configuration explicitly; avoid simultaneously configuring another repository |
| Providing a `CookieSerializer` | Changes how cookies are created; the repository can still be auto-configured |
| Manually registering a Servlet filter | May conflict with the filter registered by Boot/Spring Session if both handle the same session |

The exact impact depends on the Boot version, Spring Session version, and conditions on each auto-configuration. Use the conditions report to verify rather than guessing from annotation names alone.

## 6. Two Ways to Configure Spring Session and How to Choose

### Approach A: Let Spring Boot Auto-Configure

This is usually the simplest approach when the application uses a directly supported repository. For instance, the application has Redis dependencies and Redis connection properties; Spring Boot can create the required infrastructure for Spring Session.

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
  session:
    timeout: 30m
    redis:
      namespace: catalog:session
```

The application continues using the Servlet API:

```java
@RestController
class CartController {

    @PostMapping("/cart/item")
    String addItem(HttpServletRequest request) {
        HttpSession session = request.getSession();
        session.setAttribute("lastAction", "add-item");
        return "saved";
    }
}
```

Controller code does not need to know whether sessions are stored in Redis or JDBC. Spring Session handles integrating `HttpSession` with the configured repository.

### Approach B: Explicitly Enable Repository Configuration

When you need direct control over how Spring Session is configured, the application can use the corresponding configuration annotation. Example with Redis:

```java
@Configuration(proxyBeanMethods = false)
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class ManualRedisSessionConfiguration {
}
```

This configuration requires a matching `RedisConnectionFactory`. In a Spring Boot application, the factory can still be created from Redis properties if the corresponding dependencies and conditions remain satisfied.

With JDBC, the corresponding annotation is `@EnableJdbcHttpSession`; the application needs a `DataSource` and the version-matched Spring Session schema. Check the documentation for your version to confirm properties and schema initialization behavior.

When using explicit mode, check which auto-configurations remain active and which have backed off. Avoid enabling multiple repository-creation mechanisms simultaneously in the same application. If the application both declares a custom repository and enables a store-configuration annotation, clearly establish which bean is primary and remove duplicate configuration.

## 7. Why `@Primary` or `@Qualifier` Does Not Replace Back-Off

`@Primary` and `@Qualifier` help Spring select a bean when multiple candidates exist for an injection point. They do not prevent Spring from creating the default bean.

For example, if an application has a custom `SessionRepository` while auto-configuration also creates another repository, marking the custom repository `@Primary` might help certain injection points pick the right bean. However, both beans still exist; other components may resolve beans by name or via different injection patterns.

Similarly, `@Qualifier` only selects a bean with a matching qualifier at the injection site. It does not make `@ConditionalOnMissingBean` false unless that bean actually satisfies the condition auto-configuration checks.

Some projects enable `spring.main.allow-bean-definition-overriding=true` to allow beans with the same name to overwrite each other. This is a name-based bean registration mechanism, distinct from conditional back-off. It can mask duplicate configuration and make outcomes depend on registration order. Supply a custom bean matching the contract checked by auto-configuration or exclude the configuration intentionally, rather than relying on bean overriding as a default fix.

## 8. Conditions Are Evaluated During ApplicationContext Initialization

Auto-configuration is evaluated while the ApplicationContext is being built. Conditions typically depend on bean definitions, classpath contents, and properties available at that moment.

Configuration ordering matters. Spring Boot orders auto-configurations using ordering mechanisms such as `@AutoConfigureBefore` and `@AutoConfigureAfter`. Application configurations are typically processed so auto-configuration can detect user-supplied beans.

When building your own library with auto-configuration, declare ordering if a configuration depends on beans created by another auto-configuration. Do not rely on arbitrary component-scan order to resolve dependencies between auto-configurations.

An important detail is that the return type of a `@Bean` method helps Spring recognize the bean type during condition evaluation. Declare the return type using the specific contract other configurations inspect. If declared too broadly, type-based conditions may struggle to recognize the bean as intended in certain initialization scenarios.

For example, if auto-configuration checks for `ExampleService`, declare the method to return `ExampleService` or a compatible implementation type, rather than a generic return type like `Object`.

Once the ApplicationContext has initialized, adding or modifying beans does not cause all auto-configuration conditions to re-evaluate dynamically. If you need to switch stores or repositories, treat it as a startup configuration change and recreate the ApplicationContext via an appropriate deployment workflow.

## 9. How to Diagnose When an Auto-Configured Bean Does Not Appear

Spring Boot provides the Condition Evaluation Report to explain why an auto-configuration was applied or skipped.

You can enable the conditions report at startup with the flag:

```text
java -jar app.jar --debug
```

In the logs, look for the conditions evaluation report section. Positive matches show satisfied conditions; negative matches show unsatisfied conditions, usually with reasons. Exact log headings and formatting may vary by version.

If the application has Spring Boot Actuator enabled and access to the corresponding endpoint is permitted, the `conditions` endpoint can also provide condition details. Only expose this endpoint per your environment's security policy; never publicly expose internal configuration diagnostics.

Practical diagnostic workflow:

1. Confirm the running Spring Boot and Spring Session versions along with the actual dependencies on the classpath.
2. Confirm active profiles and effective property values after environment variables, config files, and command-line arguments are applied.
3. Start with `--debug` or read the secured conditions endpoint.
4. Locate the auto-configuration related to the missing feature.
5. Read why the condition failed: missing class, missing bean, bean of the same type already exists, property disabled, or application does not match the required web type.
6. Search for manual configuration that supplied a bean or enabled an annotation altering the outcome.
7. Apply the smallest fix: adjust properties, fix the custom bean, remove duplicate annotations, or exclude the exact auto-configuration.
8. Restart and confirm the ApplicationContext contains the expected beans.

For example, if sessions are not being saved to Redis as expected, verify `RedisConnectionFactory`, `SessionRepository`, `SessionRepositoryFilter`, and the cookie resolver/serializer. A single bean being present does not prove the entire session flow is properly registered.

## 10. Common Configuration Mistakes

### Custom Repository Present Without the Filter

A `SessionRepository` may store data properly, yet a Servlet application still needs the integration layer so requests using `HttpSession` pass through the repository. If the filter is not registered, controllers may still interact with the container's built-in session.

When supplying a custom repository, verify that Spring Boot/Spring Session registered the corresponding filter. If registering the filter manually, check ordering so the filter runs before filters that read the session, such as Spring Security. Do not register two filters managing the same session.

### Enabling an Explicit Configuration Annotation Alongside Auto-Configuration

An application lets Boot configure Redis sessions, then adds `@EnableRedisHttpSession` copied from an online example. Depending on the version, this annotation can import explicit repository configuration and alter other configuration conditions. Consequences can include duplicate beans, default beans backing off, or unpredictable filter setup.

Choose one intentional configuration approach and inspect the condition report after making changes.

### Adding Dependencies Without Connection Configuration

Having Redis dependencies on the classpath does not guarantee the application can connect to Redis. Auto-configuration may additionally require a `RedisConnectionFactory`, valid connection properties, or other conditions. The condition report helps distinguish missing libraries from missing connection beans.

### Custom Bean Implements Only Part of the Contract

A bean of the right type can cause the default bean to back off, even if the custom bean does not yet provide all behavior the application needs. The back-off condition only checks for the bean's presence against declared criteria; it does not evaluate the quality or completeness of its logic.

Check all dependencies and behaviors that other components expect from that contract.

### Trying to Fix Issues via Bean Name Overriding

Enabling bean overriding may let the application start, but obscures which configuration is actually in use. Prefer reading the conditions report, identifying the duplicate bean, and fixing the configuration source responsible for creating it.

## 11. Testing Back-Off Behavior

Do not merely test that the application starts successfully. Test both cases: when no custom bean exists, auto-configuration creates the default; when a custom bean exists, the corresponding default does not appear.

For a project-authored auto-configuration, you can use `ApplicationContextRunner` from Spring Boot Test to spin up a lightweight ApplicationContext and test each case. Conceptual example:

```java
class ExampleServiceAutoConfigurationTests {

    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withConfiguration(
                            AutoConfigurations.of(
                                    ExampleServiceAutoConfiguration.class));

    @Test
    void createsDefaultWhenNoCustomBeanExists() {
        contextRunner.run(context -> {
            assertThat(context).hasSingleBean(ExampleService.class);
            assertThat(context.getBean(ExampleService.class))
                    .isInstanceOf(DefaultExampleService.class);
        });
    }

    @Test
    void backsOffWhenCustomBeanExists() {
        contextRunner
                .withUserConfiguration(CustomExampleServiceConfiguration.class)
                .run(context -> {
                    assertThat(context).hasSingleBean(ExampleService.class);
                    assertThat(context.getBean(ExampleService.class))
                            .isInstanceOf(CustomExampleService.class);
                });
    }
}
```

This is a testing pattern for project-specific auto-configurations; add the appropriate imports, packages, and Spring Boot Test dependencies. For Spring Session, integration tests should verify:

- The ApplicationContext contains a repository matching the selected store.
- The session management filter is registered exactly once and in the right order.
- The cookie serializer/resolver is configured as expected.
- A session created in a previous request can be read in a subsequent request.
- If two instances share the store, the second instance reads sessions created by the first.
- Logout or invalidation ensures the old session is no longer accepted.

When an application defines custom beans, also verify the bean types, qualifiers, or bean names used by related components. A simple assertion on bean count can catch duplicate configurations early.

## 12. Configuration Selection Principles in Spring Session Applications

When bootstrapping Spring Session, follow this order:

1. Determine whether the application uses Servlet `HttpSession` or WebFlux `WebSession`.
2. Choose the data store: Redis or JDBC, based on load, latency, operations, and storage requirements.
3. Check the dependencies and properties supported by your Spring Boot version.
4. Let auto-configuration create the repository and filter if your needs fall within the defaults.
5. Supply a custom bean only when you need to change a specific contract, such as `CookieSerializer`.
6. Use `@EnableRedisHttpSession` or `@EnableJdbcHttpSession` only when you want explicit Spring Session configuration and understand the related auto-configurations.
7. Use the condition report to verify the effective configuration after startup.
8. Test the repository, filter, cookies, timeouts, and multi-instance behavior.

Auto-configuration provides consistent defaults and reduces repetitive configuration. Manual configuration lets the application control specific components; when a bean satisfies the condition checked by auto-configuration, Spring Boot skips the corresponding default. Understanding condition scopes and verifying with the Condition Evaluation Report gives your Spring Session application predictable configuration without duplicate repositories or filters, and stable operation in multi-instance deployments.
