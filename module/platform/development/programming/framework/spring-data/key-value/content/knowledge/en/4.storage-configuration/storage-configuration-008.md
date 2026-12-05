# Managing Configuration by Environment and Spring Profiles

A Spring Data KeyValue application typically needs multiple configurations for a developer's machine, a testing environment, and a deployment environment. On a local machine, the application can use `MapKeyValueAdapter` to experiment with entities and repositories. In tests, the team may want a fresh data store per ApplicationContext. When deployed, the application may need to connect to a storage system using a dedicated adapter or integration module.

Spring profiles select the group of beans suited to each environment. Spring Boot configuration files and environment variables supply the corresponding configuration values. These two mechanisms work together: profiles decide which configurations are activated; property sources supply the values that beans consume.

With Spring Data KeyValue, remember that profile configuration does not change an adapter's fundamental nature. If the local profile uses the Map adapter, data still lives in JVM memory and is lost when the process exits. Naming a profile `production` does not turn a Map into a durable database.

## 1. Distinguishing Profiles, Properties, and Configuration Beans

Three concepts often appear together but have distinct responsibilities:

- **Property** is a configuration value, such as a keyspace name, backend name, or connection limit.
- **Profile** is an environment label such as `local`, `test`, `staging`, or `prod`. A profile can activate a group of configurations and beans.
- **Configuration bean** is a Spring component that creates the adapter, template, repositories, or services that depend on configuration.

For example, the property `app.keyvalue.provider=map` is simply an application-defined value. Spring Data KeyValue does not automatically interpret this property name or instantiate a Map adapter on its own. The application must bind the property and write conditional configuration to choose the appropriate beans.

The configuration flow can be visualized as follows:

```mermaid
flowchart TD
    A["Configuration sources: application.yml, application-local.yml, environment variables"]
    B["Spring Environment"]
    C["Active profile"]
    D["Bean creation conditions: @Profile / @ConditionalOnProperty"]
    E["Environment-specific storage configuration"]
    F["MapKeyValueAdapter for local/test"]
    G["Specific adapter or integration for deployment environment"]
    H["Repository / KeyValueTemplate"]

    A --> B
    B --> C
    B --> D
    C --> D
    D --> E
    E --> F
    E --> G
    F --> H
    G --> H
```

Storage configuration should be designed so that only one appropriate infrastructure setup is activated within a given ApplicationContext. If two configurations both create beans serving equivalent roles, the application may encounter duplicate bean errors or inject the wrong component.

## 2. Organizing Configuration Files by Environment

Spring Boot automatically reads the shared configuration file `application.yml` and files for active profiles such as `application-local.yml`, `application-test.yml`, or `application-prod.yml`.

A simple layout:

```text
src/main/resources/
├── application.yml
├── application-local.yml
├── application-test.yml
└── application-prod.yml
```

The `application.yml` file contains shared values and the default profile:

```yaml
spring:
  application:
    name: spring-data-keyvalue-demo
  profiles:
    default: local

app:
  keyvalue:
    keyspace: customers
```

Here, `spring.profiles.default: local` means Spring Boot uses the `local` profile if no profile is explicitly activated. When the deployment environment sets `SPRING_PROFILES_ACTIVE=prod`, the `prod` profile is selected and the default profile is no longer used.

File `application-local.yml`:

```yaml
app:
  keyvalue:
    provider: map
    keyspace: customers
    clear-on-startup: false
```

File `application-test.yml`:

```yaml
app:
  keyvalue:
    provider: map
    keyspace: test-customers
    clear-on-startup: true
```

File `application-prod.yml`:

```yaml
app:
  keyvalue:
    provider: external
    keyspace: customers
```

The properties under `app.keyvalue` in the example are application-defined properties. They are not a standard set of properties automatically provided by Spring Data KeyValue. To use these values in Java code, bind them to a configuration class and implement the corresponding adapter selection logic.

The `clear-on-startup` property is also an example of application-specific configuration. Spring does not automatically delete data just because this property is present; the application must write explicit logic if data cleanup is actually needed.

## 3. Activating a Profile

There are several common ways to choose a profile.

### 3.1. Selecting a Profile via Environment Variable

On Linux or macOS:

```bash
export SPRING_PROFILES_ACTIVE=local
java -jar app.jar
```

In PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "local"
java -jar app.jar
```

To run in production, set the value to `prod` in the deployment configuration. Avoid committing a fixed active profile value into the shared configuration file if the same artifact must be deployed across multiple environments.

### 3.2. Selecting a Profile via Command-Line Argument

Spring Boot supports the argument:

```bash
java -jar app.jar --spring.profiles.active=local
```

Command-line arguments are useful for manual runs or ad-hoc jobs. In automated deployment environments, environment variables or platform configuration are usually easier to manage.

### 3.3. Selecting a Profile in Tests

An integration test can specify a profile using `@ActiveProfiles`:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("test")
class CustomerRepositoryIntegrationTest {
    // Repository tests using the test profile configuration.
}
```

When the test initializes the ApplicationContext, Spring reads configuration matching the `test` profile and creates the beans annotated accordingly. This gives tests their own configuration without modifying files meant for local or production.

Do not let tests accidentally connect to a production data store. Verify the active profile and connection properties before running integration tests.

### 3.4. Do Not Set Active Profiles Inside Profile-Specific Files

The `spring.profiles.active` and `spring.profiles.default` properties must be declared in profile-independent configuration documents. Do not place them inside `application-prod.yml` or a document that is only activated by another profile. Profile-specific configuration is applied after the profile has already been selected.

If you need to activate a YAML document conditionally by profile within the same file, Spring Boot supports `spring.config.activate.on-profile`. For typical projects, separate `application-{profile}.yml` files are easier to read and maintain.

## 4. Binding Application-Specific Properties

To access `app.keyvalue.provider`, `app.keyvalue.keyspace`, and related properties in Java, you can use `@ConfigurationProperties`.

Example with a Java record:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.keyvalue")
public record KeyValueStorageProperties(
        String provider,
        String keyspace,
        boolean clearOnStartup
) {
}
```

Enable configuration properties scanning on the application class:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

Spring Boot binds properties with the `app.keyvalue` prefix into the record. For example, the local profile produces `provider=map`, while the prod profile produces `provider=external`.

Use a dedicated namespace such as `app.keyvalue` for application-owned properties. Avoid placing arbitrary names under the `spring.data` namespace, because that namespace is reserved for Spring ecosystem configuration.

When a property governs backend selection, validate its value at startup. If the application only supports `map` and `external`, an invalid value such as `mapp` should cause configuration to fail with a clear message rather than silently falling back to a default adapter.

## 5. Enabling Map Repositories for Local and Test

For learning or testing environments that need in-memory storage, you can place the Map repository configuration in a class active only under the `local` and `test` profiles:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@Profile({"local", "test"})
@EnableMapRepositories(basePackages = "com.example.keyvalue.repository")
public class InMemoryKeyValueConfiguration {
}
```

When the `local` or `test` profile is active, Spring enables Map repositories for the specified package. Repositories in this package can extend `KeyValueRepository`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Example entity with a keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

The configuration above illustrates separating Map repositories by profile. When using `@EnableMapRepositories`, the Map repository infrastructure is configured for the application. Do not also manually create a second set of adapter/template beans without a clear reason and understanding of how Spring registers beans, as this can cause duplicate infrastructure.

If an application uses only `KeyValueTemplate` without repositories, you can register the template as a bean and inject it into the data access layer. When creating the template manually, ensure the adapter is created and managed within the same ApplicationContext.

## 6. Configuring an Adapter for the Deployment Environment

The `prod` profile typically requires a backend whose lifecycle is independent of the application process. However, Spring Data KeyValue does not provide a generic property such as `provider=external` to connect to any key–value database. You must choose a specific integration module or implement an adapter suited to the storage system.

If the project already provides a compatible `KeyValueAdapter` bean, you can create a `KeyValueTemplate` backed by that adapter:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.adapter.KeyValueAdapter;

@Configuration
@Profile("prod")
public class ExternalKeyValueTemplateConfiguration {

    @Bean
    KeyValueOperations keyValueOperations(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

This configuration only works when another configuration has already registered an appropriate `KeyValueAdapter` bean. By itself, this code does not open network connections, provide persistence, or turn a Map adapter into an external adapter.

If using Redis, look into integrating Spring Data Redis and configuring repositories/templates according to the Redis module. Redis has its own APIs, data types, and infrastructure; do not assume `@EnableMapRepositories` will automatically switch to Redis when the profile changes.

A helpful design rule is that each profile enables only the storage configuration that environment needs:

| Profile | Typical Configuration | Purpose |
|---|---|---|
| `local` | Map repositories | Fast development and experimentation on a local machine |
| `test` | Map repositories or an isolated test backend | Automated testing with easily regenerable data |
| `staging` | Adapter/backend close to production | Pre-release integration testing |
| `prod` | Deployment backend's adapter or integration module | Data storage meeting production operational requirements |

The table above is a reference layout. Your actual backend, deployment model, and durability requirements determine the real configuration.

## 7. Precedence of Configuration Sources

Spring Boot can accept properties from many sources: configuration files, environment variables, Java system properties, command-line arguments, and additional integrated sources. When the same property appears in multiple sources, the higher-precedence source overrides values from lower-precedence sources.

For example, `application-local.yml` contains:

```yaml
app:
  keyvalue:
    keyspace: local-customers
```

When running the application with the environment variable:

```bash
APP_KEYVALUE_KEYSPACE=customers-v2
```

the value from the environment variable takes precedence over the value in the configuration file. Spring Boot's relaxed binding rules map uppercase, underscore-separated environment variable names to dot-separated property names.

This override mechanism is useful when the same artifact runs across multiple environments. Configuration files can hold non-sensitive defaults, while the deployment environment supplies environment-specific values without editing files or repackaging the application.

Do not store passwords, tokens, or sensitive credentials directly in YAML files committed to Git. Put them in environment variables, a secret store, or your deployment platform's secret management mechanism. Profiles only select configuration groups; a profile is not a secret store.

## 8. Inspecting the Active Configuration

When an application uses the wrong backend or fails to find a repository, first verify the active profiles and effective property values.

You can log active profiles at startup:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class EnvironmentDiagnostics {

    @Bean
    ApplicationRunner logActiveProfiles(Environment environment) {
        return args -> {
            for (String profile : environment.getActiveProfiles()) {
                System.out.println("Active Spring profile: " + profile);
            }
        };
    }
}
```

In real systems, use a logger instead of `System.out.println` and avoid writing sensitive values to logs. If no profile is active, check `spring.profiles.default` and how the application is launched.

Check the following points:

1. Is `SPRING_PROFILES_ACTIVE` passed to the right application process?
2. Is `application-{profile}.yml` on the classpath or in a config location read by Spring Boot?
3. Is the property value overridden by an environment variable, system property, or command-line argument?
4. Does the configuration class have a `@Profile` matching the active profile?
5. Does the package declared in `@EnableMapRepositories` contain the repository interfaces?
6. Are multiple configurations registering adapter, template, or repository beans at the same time?
7. Does the chosen backend provide the corresponding adapter and dependencies?

If the application enables Spring Boot Actuator, the `env` and `configprops` endpoints can help diagnose bound properties. These endpoints can expose internal configuration; only enable and secure them according to your system's operational policy.

## 9. Data Lifecycle by Profile

Profiles can change which adapter is created, but data lifecycle is determined by the adapter and backend.

With the Map adapter:

- Data resides in JVM process memory.
- Restarting the application creates a new Map region.
- Each separate running instance has its own data region unless an additional sharing mechanism is present.
- Data can disappear when the process stops or is replaced.
- A new ApplicationContext typically creates new storage infrastructure according to that context's configuration.

Therefore, the Map adapter fits `local` or `test` profiles when data can be regenerated. If used in the `prod` profile, the application still has no data durability once the JVM stops. Profiles do not change this property.

For external backends, explicitly clarify persistence, backups, replication, TTL, recovery policies, access permissions, and behavior during connection loss. Profiles only select the connection configuration; storage characteristics must be verified against the real backend.

If tests need data cleanup, perform it with an explicitly scoped operation in the test fixture or before each test. Avoid creating generic data-wipe logic that runs on every application startup, as a misconfigured profile can cause unintended data loss.

## 10. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Always uses the local profile | No active profile passed; application uses the default profile | Check `SPRING_PROFILES_ACTIVE`, command-line arguments, and profile logs |
| `application-prod.yml` is not read | Wrong file name or `prod` profile is not active | Check classpath, file name, and active profiles |
| Repository bean not found | Map repository configuration not activated or wrong scan package | Check `@Profile`, `@EnableMapRepositories`, and packages |
| Multiple beans of the same type | Multiple configurations register adapters/templates simultaneously | Activate only the appropriate configuration, or use clear names/qualifiers when multiple beans are genuinely needed |
| Property value differs from YAML | A higher-precedence source overrode the property | Check environment variables, system properties, and command-line arguments |
| Production loses data after restart | Using Map adapter or persistence not enabled on backend | Verify the active adapter and the backend's durability configuration |
| `app.keyvalue.*` properties are unused | `@ConfigurationProperties` not declared or scanning not enabled | Register the properties class and check the prefix |

When investigating, read the root cause in the logs and identify which beans were actually created. Do not rely solely on config file names or profile names to conclude which backend is running.

## 11. Controlled Configuration Rollout Process

When adding a new environment, follow this sequence:

1. Identify the backend and data lifecycle requirements for the environment.
2. Create or update `application-{profile}.yml` with non-sensitive properties.
3. Declare a `@ConfigurationProperties` class for the application's own namespace.
4. Create bean configuration classes with explicit `@Profile` or property conditions.
5. Register the appropriate adapter, template, or repository infrastructure for the backend.
6. Set the active profile in the runtime environment via environment variables or the deployment mechanism.
7. Inspect profile logs, bound properties, and created beans.
8. Run save/read/delete tests against the corresponding backend.
9. Verify whether data persists across restarts if the environment requires durability.
10. Review secrets, access permissions, and logs before promoting the configuration to production.

Good profile management enables the same codebase to run across multiple environments with appropriate infrastructure. With Spring Data KeyValue, the key is always to trace configuration from the profile to the adapter bean and down to where data is actually stored. Only when you know precisely which adapter is active can you accurately evaluate the application's query capabilities, data sharing, and durability.
