# Configuration Conditions, Profiles, and the Effective Component Set

A Spring application can contain multiple implementations for the same role: a real database or an in-memory fake database for testing, sending emails via SMTP or logging emails, storing files locally or in object storage. Not every component fits every environment. Spring provides profiles and configuration conditions to decide which beans are registered in `ApplicationContext`.

This is a declarative way of organizing configuration: configuration describes the conditions under which a bean or group of beans is included in the context; the container evaluates those conditions while building the context and then creates the matching set of beans. The effective component set depends on active profiles, configuration properties, the classpath, other beans, and conditions declared by the application.

It is important to distinguish three things: whether a bean definition is registered, whether a bean is instantiated, and which bean is selected for injection when multiple candidates exist. Profiles and conditional annotations primarily control registration; lazy initialization affects instantiation timing; `@Primary` and `@Qualifier` help select a candidate during injection.

## 1. ApplicationContext and the Effective Bean Set

`ApplicationContext` is Spring's central container. On startup, Spring reads configuration sources and processes component scans, configuration classes, bean methods, conditions, and bean definitions. Then the container instantiates needed beans according to scope and initialization mode.

This can be modeled broadly as:

~~~text
Configuration sources + Profiles + Properties + Classpath
                         |
                         v
               Configuration processing
                         |
             +-----------+-----------+
             |                       |
             v                       v
       Component scan          @Configuration
             |                 and @Bean methods
             +-----------+-----------+
                         |
                         v
                Evaluate conditions
                         |
                         v
                Selected bean definitions
                         |
                         v
              Dependency resolution / creation
                         |
                         v
                ApplicationContext ready
~~~

For example, the production environment may register `SmtpEmailSender`, while the test environment registers `InMemoryEmailSender`. Both beans implement the same interface, yet only one configuration is selected in each context.

~~~java
public interface EmailSender {
    void send(String recipient, String message);
}
~~~

~~~java
@Configuration
@Profile("production")
class ProductionEmailConfiguration {
    @Bean
    EmailSender emailSender() {
        return new SmtpEmailSender();
    }
}

@Configuration
@Profile("test")
class TestEmailConfiguration {
    @Bean
    EmailSender emailSender() {
        return new InMemoryEmailSender();
    }
}
~~~

When the `production` profile is active, the `test` configuration is not applied. When the `test` profile is active, the `production` configuration is not applied. If neither profile matches and no other bean provides `EmailSender`, injection points requiring `EmailSender` may fail at startup.

## 2. Spring Profiles Select Configuration by Environment

A profile is a label describing a group of configurations to enable in a context. Common names are `dev`, `test`, `staging`, and `production`, though applications can also define profiles by capability or role such as `local-mail`, `cloud-storage`, or `metrics`.

Annotating a configuration class:

~~~java
@Configuration
@Profile("production")
class ProductionDataSourceConfiguration {
    @Bean
    DataSource dataSource() {
        return createProductionDataSource();
    }
}
~~~

Or annotating a specific bean:

~~~java
@Component
@Profile("development")
class ConsoleNotificationSender implements NotificationSender {
    // ...
}
~~~

`@Profile` can also be placed on `@Bean` methods:

~~~java
@Configuration
class NotificationConfiguration {
    @Bean
    @Profile("development")
    NotificationSender consoleSender() {
        return new ConsoleNotificationSender();
    }

    @Bean
    @Profile("production")
    NotificationSender smtpSender() {
        return new SmtpNotificationSender();
    }
}
~~~

Profile conditions are evaluated when Spring processes configuration. A bean is not registered in the context if the profile expression does not match.

### Activating Profiles

Profiles can be activated via the `spring.profiles.active` property:

~~~yaml
spring:
  profiles:
    active: development
~~~

Or via an environment variable:

~~~text
SPRING_PROFILES_ACTIVE=production
~~~

Or via command-line arguments:

~~~bash
java -jar app.jar --spring.profiles.active=production
~~~

Multiple profiles can be active at once, for example:

~~~text
SPRING_PROFILES_ACTIVE=production,metrics
~~~

In that case, both `production` and `metrics` configurations may be applied. If they declare beans with the same name or both supply the same dependency without a clear resolution rule, the context may error or bean selection may become ambiguous.

If no profile is active, Spring uses the default profile named `default` for conditions matching the default profile. The default profile name can be changed with `spring.profiles.default`. Having a `default` profile does not mean all beans are enabled; only configurations that require no specific profile or declare a match for `default` are applied.

### Profile Expressions

`@Profile` supports expressions:

~~~java
@Profile("production & cloud")
class CloudProductionConfiguration {
}

@Profile("development | test")
class LocalSupportConfiguration {
}

@Profile("!production")
class NonProductionConfiguration {
}
~~~

- `&` requires all joined profiles to be active.
- `|` allows any one of the profiles to be active.
- `!` negates a profile.
- Parentheses can be used to group complex expressions.

When combining AND and OR, use parentheses to make intent clear and avoid hard-to-read expressions.

## 3. Organizing Profiles in Spring Boot

Since Spring Boot 2.4, Config Data standardizes loading profile-specific configuration. A base configuration file can be supplemented by profile files, for example:

~~~text
application.yaml
application-development.yaml
application-production.yaml
~~~

Example:

~~~yaml
# application.yaml
server:
  port: 8080

app:
  feature:
    reports: false
~~~

~~~yaml
# application-development.yaml
app:
  feature:
    reports: true
~~~

When the `development` profile is active, the profile-specific configuration is loaded alongside the base configuration according to Spring Boot's Config Data rules. The final value also depends on the order and precedence of other property sources.

### Profile Groups

A profile can represent a group of sub-profiles. Example:

~~~yaml
spring:
  profiles:
    group:
      production:
        - prod-database
        - smtp
        - metrics
~~~

When `production` is activated, the profiles in the group are also activated. This allows operators to pick one environment name while configuration is split into capability groups.

Profile groups are helpful for reusing sub-configurations, but should not become an overly long hidden list. Document clearly which profile pulls in which sub-profiles and check combinations that might conflict. Profile-controlling properties such as `active`, `include`, `group`, and `default` must be declared in documents that do not have a profile activation condition.

### Activating Documents by Profile

Spring Boot lets a document inside a configuration file take effect only when a profile expression matches:

~~~yaml
app:
  banner: "Default banner"
---
spring:
  config:
    activate:
      on-profile: production
app:
  banner: "Production banner"
~~~

The second document is activated only when the `production` profile matches. The `spring.config.activate.on-profile` property conditions a document. It differs from `spring.profiles.active`: one chooses which profiles are active, while the other decides which document is loaded when the profile condition matches.

Spring Boot does not allow declaring `spring.profiles.active`, `spring.profiles.include`, `spring.profiles.group`, or `spring.profiles.default` inside a document that is already profile-activated. Such profile-controlling properties must be placed in unconditional documents under Config Data rules.

## 4. Property Sources and Configuration Precedence

A condition like `@ConditionalOnProperty` does not read a single specific file directly. It queries `Environment`, which merges multiple property sources. The final value can come from:

- `application.yaml` or `application.properties`.
- Profile-specific configuration files.
- Environment variables.
- Java system properties.
- Command-line arguments.
- Test property sources or values added via APIs.
- External configuration sources integrated by Spring Boot or the application.

Spring Boot has a defined property source precedence order. In general, higher-precedence sources can override lower ones; for instance, command-line arguments and environment variables can usually override values in configuration files. However, when debugging, inspect the actual property sources and the Spring Boot version in use rather than guessing from filenames.

Example:

~~~yaml
app:
  mail:
    enabled: false
~~~

If the environment variable `APP_MAIL_ENABLED=true` is supplied, the value in `Environment` can become `true` under Spring Boot's relaxed binding and precedence rules. Conditional annotations observe the resolved value in `Environment`, not necessarily the value in the original YAML file.

Do not store secrets directly in committed configuration files. Use a secret store or appropriate secret-provisioning mechanism and ensure values are not exposed in diagnostics or logs.

## 5. `@Conditional` as the Foundation for Configuration Conditions

Spring Framework provides `@Conditional` to register a configuration or bean only when a `Condition` returns `true`.

~~~java
@Configuration
@Conditional(FeatureEnabledCondition.class)
class FeatureConfiguration {
    @Bean
    FeatureService featureService() {
        return new FeatureService();
    }
}
~~~

`Condition` implements the check logic:

~~~java
public class FeatureEnabledCondition implements Condition {
    @Override
    public boolean matches(
            ConditionContext context,
            AnnotatedTypeMetadata metadata) {
        String value = context.getEnvironment()
            .getProperty("app.feature.enabled");
        return Boolean.parseBoolean(value);
    }
}
~~~

The example checks the `app.feature.enabled` property. If the value parses as `true`, the configuration is selected; otherwise, it is not applied.

A `Condition` should read from the provided context such as `Environment`, `BeanFactory`, `ResourceLoader`, or `ClassLoader`. Do not initialize sub-applications or perform side effects inside `matches()`: conditions may be evaluated during configuration processing and are not the place to send requests, write data, or create external resources.

### Where Can Conditions Be Applied?

`@Conditional` can be used on configuration classes and `@Bean` methods. Other Spring Boot conditional annotations build on this mechanism and can be placed on auto-configurations or bean methods according to each annotation's contract.

If a condition on a configuration class does not match, the bean methods inside that configuration are not processed as bean registration sources. If a condition placed on a `@Bean` method does not match, the bean definition from that method is not registered.

## 6. Common Conditional Annotations in Spring Boot

Spring Boot provides annotations to express common conditions without writing custom `Condition` classes.

| Annotation | Typical Condition | Example Usage |
|---|---|---|
| `@ConditionalOnProperty` | A property has a matching value. | Enable payment integration only when `app.payment.enabled=true`. |
| `@ConditionalOnClass` | A class is present on the classpath. | Configure a client only when the client library is added. |
| `@ConditionalOnMissingClass` | A class is absent from the classpath. | Choose a fallback when a driver or integration does not exist. |
| `@ConditionalOnBean` | A matching bean is already in the context. | Create an adapter when a client bean exists. |
| `@ConditionalOnMissingBean` | No matching bean exists yet. | Provide a default implementation that the application can replace. |
| `@ConditionalOnResource` | A specified resource exists. | Enable configuration when a schema file or script is present. |
| `@ConditionalOnWebApplication` | The application is a matching web type. | Configure web components only in a web context. |
| `@ConditionalOnNotWebApplication` | The application is not a web application. | Provide configuration for command-line tasks. |

The annotations above belong to Spring Boot; not all belong to Spring Framework core. Use the right dependencies and Spring Boot version that provide them.

### `@ConditionalOnProperty`

Example registering a client only when a feature is enabled:

~~~java
@Configuration
class PaymentConfiguration {
    @Bean
    @ConditionalOnProperty(
        prefix = "app.payment",
        name = "enabled",
        havingValue = "true",
        matchIfMissing = false
    )
    PaymentClient paymentClient() {
        return new HttpPaymentClient();
    }
}
~~~

~~~yaml
app:
  payment:
    enabled: true
~~~

Important attributes:

- `prefix` is the shared part of the property name.
- `name` specifies the property to inspect.
- `havingValue` specifies the value that must match.
- `matchIfMissing` determines whether the condition matches when the property is absent.

By default, `matchIfMissing` is `false`. If `havingValue` is not specified, Spring Boot uses the default rule: the property matches if its value does not equal the string `"false"`, not necessarily only when the value is `"true"`. For on/off flags, explicitly specify `havingValue = "true"` so intent is unambiguous.

If a property can take values like `true`, `false`, `auto`, or `disabled`, clearly define the value domain and use an appropriate condition. Do not treat any arbitrary string other than `false` as enabled if the contract requires a strict Boolean.

### `@ConditionalOnClass`

~~~java
@Configuration
@ConditionalOnClass(name = "com.example.payment.PaymentSdk")
class PaymentSdkConfiguration {
    // ...
}
~~~

This condition is useful for libraries with optional auto-configuration. If the SDK is not on the classpath, the corresponding configuration is not applied. The string `name` form avoids directly referencing an optional class where it might be loaded before that class exists.

### `@ConditionalOnMissingBean`

~~~java
@Configuration
class DefaultClockConfiguration {
    @Bean
    @ConditionalOnMissingBean(Clock.class)
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

If the application has already provided a matching `Clock` bean, the default bean is not registered. This is a common pattern in auto-configuration so applications can override default implementations.

Bean conditions depend on the bean definitions Spring already knows at evaluation time. In auto-configuration, configuration ordering can matter; auto-configurations can use `@AutoConfigureBefore`, `@AutoConfigureAfter`, or `@AutoConfigureOrder` to control the proper order. Do not use `@ConditionalOnMissingBean` arbitrarily to resolve every bean conflict in application configuration.

## 7. Profiles, Property Conditions, and Bean Selection Solve Different Problems

These three mechanisms are often confused:

| Mechanism | Question Answered | Example |
|---|---|---|
| `@Profile` | Is this configuration group intended for the active profile? | SMTP configuration for production only. |
| `@ConditionalOnProperty` | Does a configuration flag or value meet the condition? | Enable/disable payment integration. |
| `@Primary` / `@Qualifier` | When multiple beans are registered, which bean is injected? | Select the main implementation or a bean with a specific qualifier. |

`@Primary` does not prevent other beans from being registered. It only helps Spring select a preferred candidate in certain type-based injection situations. `@Qualifier` narrows selection by qualifier. If two beans coexist without an appropriate selection mechanism, injection can be ambiguous.

Example:

~~~java
@Bean
@Primary
NotificationSender defaultSender() {
    return new SmtpNotificationSender();
}

@Bean
@Qualifier("audit")
NotificationSender auditSender() {
    return new AuditLogNotificationSender();
}
~~~

If you want to exclude an implementation completely from the context in a specific environment, use profiles or conditions on the bean definition instead of relying solely on `@Primary`.

## 8. Combining Profiles and Property Conditions

A configuration may require two conditions simultaneously: the right environment and an enabled feature flag.

~~~java
@Configuration
@Profile("production")
class ProductionSearchConfiguration {
    @Bean
    @ConditionalOnProperty(
        prefix = "app.search",
        name = "enabled",
        havingValue = "true"
    )
    SearchClient searchClient() {
        return new RemoteSearchClient();
    }
}
~~~

The bean is registered only when the `production` profile is active and the property `app.search.enabled` has the value `true`. If either condition fails, the bean is not in the context.

Multiple conditions can be placed on the same class or method. Independent conditions combine such that all must match. Split configurations into small classes by responsibility so readers can clearly see why a group of beans is enabled.

Avoid creating a configuration class with too many nested conditional expressions. When conditions become complex, consider a clearly named custom `Condition` with dedicated tests.

## 9. Effective Component Set Does Not Mean Every Bean Is Already Instantiated

Conditions determine whether a bean definition is registered. Afterward, the container creates beans according to demand and initialization mode.

Cases:

- Default singleton beans are usually eagerly instantiated when context refresh completes.
- Beans with `@Lazy` may only be created when first requested, depending on how they are referenced.
- Prototypes are created each time the container is asked to supply an instance.
- A bean definition may exist, yet bean creation can fail due to missing dependencies or initialization errors.

Therefore, distinguish:

1. Is the bean registered in the context?
2. Is the bean instantiated successfully?
3. Is the bean injected into the right consumer?
4. Does the bean behave properly when handling requests?

A matching condition does not guarantee the application starts successfully if the bean needs a nonexistent dependency. Conversely, a bean not eagerly instantiated does not mean it is absent from the context.

## 10. Auto-Configuration Conditions and Processing Order

Spring Boot auto-configuration provides default beans based on the classpath, properties, and existing beans. This is a form of declarative programming: the application declares dependencies and configuration; Boot selects the matching configurations.

General example:

~~~java
@AutoConfiguration
@ConditionalOnClass(DataSource.class)
@ConditionalOnProperty(
    prefix = "app.datasource",
    name = "enabled",
    havingValue = "true"
)
public class DataSourceAutoConfiguration {
    // Datasource configuration beans
}
~~~

This illustrates conditional structure, not a replacement for Spring Boot's actual JDBC auto-configuration. Real configurations require additional conditions on datasource type, classpath, existing beans, and properties.

The `@AutoConfiguration` annotation is provided in newer Spring Boot versions (from 2.7). In older versions, auto-configurations were typically declared with `@Configuration` and registered via the corresponding metadata mechanism of that version.

Conditions may be evaluated at different stages of configuration processing. Class-level conditions usually decide whether to process that configuration; bean-method conditions decide whether to register a bean from that method. Conditions referencing existing beans are especially sensitive to registration order.

When writing auto-configuration:

- Create default beans only when the application has not already provided an equivalent bean.
- Use `@ConditionalOnClass` so optional libraries are not required when the integration is unused.
- Use `@ConditionalOnProperty` for toggleable features.
- Specify before/after ordering when depending on beans from other auto-configurations.
- Test cases for missing classpath classes, missing properties, disabled properties, and user bean overrides.

## 11. Conditions Are Not a Dynamic Runtime Bean Toggle Mechanism

Profiles and conditional annotations are evaluated when Spring builds `ApplicationContext`. If a configuration file or environment variable changes after the context has started, Spring does not automatically re-run all configuration processing to add or remove beans.

For example, changing `app.search.enabled` from `false` to `true` in an external configuration source does not mean `SearchClient` suddenly appears in the running context. To change the bean set, an application usually needs to recreate the context or implement a separate dynamic routing/configuration mechanism.

If the requirement is to toggle behavior at runtime without restarting:

- Keep the bean always present and check a feature flag in the service layer.
- Use a dynamic configuration service with a safe update mechanism.
- Use a router/strategy that chooses an implementation based on runtime state.
- Manage the lifecycle of dynamic resources through a dedicated abstraction rather than expecting `@Profile` to mutate the context automatically.

Do not use `@ConditionalOnProperty` to model a UI switch that must take effect immediately after the application is already running.

## 12. Conditions on `@Bean` Methods and Easy-to-Confuse Cases

A `@Bean` method can carry `@Profile` or conditional annotations. However, how conditions are placed must be stable and consistent.

~~~java
@Configuration
class StorageConfiguration {
    @Bean
    @Profile("local")
    StorageClient localStorageClient() {
        return new FileSystemStorageClient();
    }

    @Bean
    @Profile("cloud")
    StorageClient cloudStorageClient() {
        return new CloudStorageClient();
    }
}
~~~

This example uses different method names, so each bean's condition is clear.

### Overloaded `@Bean` Methods

Do not overload multiple `@Bean` methods with the same name and attach different profile conditions to each overload. Spring requires profile conditions on overloaded methods with the same name to be consistent; when different conditions are needed, use distinct method names and specify an explicit bean name if necessary.

### Configurations Registering the Same Bean Name

If multiple configurations register beans with the same name, the outcome depends on bean definition overriding rules and container configuration. Do not rely on one configuration silently overriding another. Design non-conflicting names and conditions, or explicitly define an override policy.

### Component Scanning and Conditions

`@Profile` on a component is evaluated by component scanning when Spring looks for bean candidates. If the component does not satisfy the profile, it is not registered. A class with `@Component` that is not scanned will not appear in the context either; profiles do not replace scan or configuration import rules.

## 13. Diagnosing Why a Bean Is Present or Absent

When a bean does not appear, check in order:

1. Is the configuration class or component imported/scanned?
2. Which profiles are active, and are any profile groups or default profiles applied?
3. Does the property read by the condition exist in `Environment`?
4. Which property source supplies the final value?
5. Is the required class on the classpath?
6. Was the dependent bean required by the condition registered beforehand?
7. Does another condition on the class or method exclude the bean?
8. Was the bean definition registered, yet bean creation failed?
9. Are there multiple beans of the same type causing ambiguous injection?
10. Was the configuration excluded by a profile expression or document activation?

Spring Boot can display the condition evaluation report when run in debug mode:

~~~bash
java -jar app.jar --debug
~~~

The report helps you see which auto-configurations matched and did not match, along with the related conditions. In environments with Actuator, the `conditions` endpoint can provide diagnostic information if appropriately configured and exposed; protect this endpoint because it reveals internal configuration structure.

Do not just look at logs stating a bean does not exist. Determine which condition excluded the bean definition, or whether the bean was registered but failed during initialization.

## 14. Testing Profiles and Conditional Configuration

Condition tests should create an `ApplicationContext` with different inputs and verify the resulting bean set. You do not need to boot the entire application for every case.

### Testing Profiles with Spring Test

~~~java
@SpringBootTest
@ActiveProfiles("test")
class NotificationIntegrationTest {
    @Autowired
    NotificationSender sender;

    @Test
    void usesTestSender() {
        assertThat(sender)
            .isInstanceOf(InMemoryNotificationSender.class);
    }
}
~~~

`@ActiveProfiles` sets the profile for the test's `ApplicationContext`. It lets you verify test-specific configuration without changing the running machine's profile.

### Testing Property Conditions with `ApplicationContextRunner`

~~~java
class PaymentConfigurationTest {
    private final ApplicationContextRunner contextRunner =
        new ApplicationContextRunner()
            .withUserConfiguration(PaymentConfiguration.class);

    @Test
    void registersClientWhenEnabled() {
        contextRunner
            .withPropertyValues("app.payment.enabled=true")
            .run(context -> {
                assertThat(context)
                    .hasSingleBean(PaymentClient.class);
            });
    }

    @Test
    void doesNotRegisterClientWhenDisabled() {
        contextRunner
            .withPropertyValues("app.payment.enabled=false")
            .run(context -> {
                assertThat(context)
                    .doesNotHaveBean(PaymentClient.class);
            });
    }
}
~~~

`ApplicationContextRunner` belongs to Spring Boot test support and is useful for testing auto-configuration or conditional beans in isolation. It creates a lightweight context, supplies properties, and inspects beans without booting the entire application.

### Test Matrix to Cover

| Profile | Property | Classpath/Bean Dependency | Outcome to Verify |
|---|---|---|---|
| `development` | `enabled=true` | SDK present | Bean is registered. |
| `development` | `enabled=false` | SDK present | Bean is not registered. |
| `production` | `enabled=true` | SDK present | Matching production bean is registered. |
| `production` | property missing | SDK present | Outcome matches `matchIfMissing` and `havingValue`. |
| `test` | `enabled=true` | SDK missing | SDK-dependent configuration is not applied. |
| multiple profiles | two implementations enabled together | Both classes present | No unintended duplicate beans or ambiguous injection. |

Besides verifying bean presence, check that the bean is the right implementation, dependencies are injected properly, and the context refreshes successfully.

## 15. Design Principles for Conditional Configuration

- Name profiles after meaningful environments or capabilities, not individual people or developer machines.
- Keep one canonical source for each configuration decision and document precedence clearly.
- Use profiles to group configuration by environment; use property conditions for feature flags or specific options.
- Use `@ConditionalOnMissingBean` only when genuinely providing a fallback that the application can override.
- Specify `havingValue` explicitly for Boolean conditions.
- Keep conditions small and readable; extract a custom `Condition` when logic has multiple branches.
- Avoid multiple configurations registering the same bean name or providing implementations without a selection policy.
- Do not use profiles as a dynamic toggle mechanism after the context has started.
- Do not perform side effects in `Condition.matches()`.
- Test combinations of profiles, properties, classpath, and bean dependencies.
- Use the condition report for diagnosis and protect sensitive configuration data.

## Summary

Spring Profiles select configuration groups by environment; conditional annotations decide whether a bean or configuration is applied based on properties, classpath, resources, or existing beans. Spring evaluates conditions while building `ApplicationContext` to form the effective set of bean definitions. Bean registration differs from instantiation timing and from candidate selection during injection. Manage property sources and profiles clearly, avoid bean conflicts, do not treat conditions as runtime switches, and test the context across each condition combination.
