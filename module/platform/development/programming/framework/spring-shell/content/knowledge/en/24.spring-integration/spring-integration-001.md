# Injecting Services and Configuration into Command Classes

A Spring Shell command is typically the entry point for user requests: reading options, validating input data, invoking business logic, and displaying results. As an application grows, commands need to use services, clients, repositories, or configuration values such as endpoints, retry counts, and default environments. Spring manages these objects as beans and automatically injects them into the command declaration class.

This lesson belongs to the **Spring Integration** chapter. It explains how Spring Shell registers command classes, how constructor injection works, how to pass services and `@ConfigurationProperties` into commands, how to configure by environment, and how to test application context wiring.

After this lesson, you will be able to:

- Explain why a command class needs to be managed by Spring as a bean.
- Inject services into commands using constructor injection.
- Distinguish command parameters from dependencies injected by Spring.
- Pass configuration into commands using `@ConfigurationProperties` or `@Value`.
- Register configuration properties using `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`.
- Identify command registration differences between Spring Shell 3.3.x and 4.x.
- Handle multiple implementations using `@Qualifier` or `@Primary`.
- Separate command adapters from business services and test bean configuration.

## Command classes participate in the Spring ApplicationContext

Spring Shell does not instantiate a new command object every time a user types a command. Commands are registered from classes or beans in the application context. Therefore, command declaration classes can receive dependencies just like regular Spring beans.

Typical processing flow:

```mermaid
flowchart LR
    A[User enters command] --> B[Spring Shell parses command and options]
    B --> C[Command method on Spring bean]
    C --> D[Constructor-injected service]
    C --> E[Injected ConfigurationProperties]
    D --> F[Repository / HTTP client / business logic]
    F --> G[Result]
    G --> H[Spring Shell displays output]
```

The Spring IoC container creates the bean, resolves its constructor dependencies, and then provides the initialized bean to other components. Constructor injection ensures that required dependencies are always present and makes the class easy to test with fake implementations or mocks.

## How command registration varies by version

Spring Shell has multiple annotation models. Use the registration approach appropriate for the version you are running:

| Version/model | Declaration style | Registration method |
| --- | --- | --- |
| Spring Shell 3.3.x, new annotation model | `@Command` on method | Use `@CommandScan` or `@EnableCommand`. |
| Spring Shell 3.3.x, legacy annotation | `@ShellComponent` on class and `@ShellMethod` on method | `@ShellComponent` is a stereotype of Spring `@Component`; component scanning detects the bean. |
| Spring Shell 4.x, annotation model | `@Component` on class and `@Command` on method | Spring Boot auto-configuration registers commands; outside Spring Boot use `@EnableCommand`. |

In all three cases, dependencies are injected through Spring's mechanism. The difference lies in how Spring Shell discovers and registers methods as commands.

### Spring Shell 4.x: @Component and @Command

In Spring Shell 4.x, the class containing command methods is declared as a Spring component:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "greeting hello", description = "Display a greeting")
    public String hello() {
        return "Hello";
    }
}
```

Spring Boot auto-configuration handles command annotation registration. The class must still be within component scanning scope. If `@ComponentScan` excludes the package containing the command class, the command will not appear in the shell.

### Spring Shell 3.3.x: new annotation model

In Spring Shell 3.3.x, `@Command` on methods must be registered via `@CommandScan` or `@EnableCommand`:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;
import org.springframework.shell.command.annotation.CommandScan;

@SpringBootApplication
@CommandScan
@ConfigurationPropertiesScan
public class CliApplication {
}
```

The command class uses Spring Shell's `@Command` annotation:

```java
import org.springframework.shell.command.annotation.Command;

public class GreetingCommands {

    @Command(command = "greeting hello")
    public String hello() {
        return "Hello";
    }
}
```

`@CommandScan` scans for command targets in the application class's package and its subpackages. If you only want to register specific classes, you can use `@EnableCommand(YourCommands.class)` on a configuration class.

### Spring Shell 3.3.x: legacy annotation

Applications using legacy annotations can continue to use `@ShellComponent` and `@ShellMethod`:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class GreetingCommands {

    @ShellMethod(key = "greeting hello", value = "Display a greeting")
    public String hello() {
        return "Hello";
    }
}
```

`@ShellComponent` both marks a class containing shell methods and is a stereotype meta-annotated with `@Component`. Therefore, Spring can inject dependencies into this class's constructor like any regular bean.

## Constructor injection for services

Suppose an application has a deployment service responsible for reading status and creating a release:

```java
public interface DeploymentService {

    String getStatus(String environment);

    void deploy(String environment, String version, boolean dryRun);
}
```

The implementation is registered as a bean using `@Service`:

```java
import org.springframework.stereotype.Service;

@Service
public class DefaultDeploymentService implements DeploymentService {

    @Override
    public String getStatus(String environment) {
        // Read status from API or repository.
        return "READY";
    }

    @Override
    public void deploy(String environment, String version, boolean dryRun) {
        // Check permissions, create request, and call deployment system.
    }
}
```

The command class receives the `DeploymentService` interface via its constructor:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeploymentCommands {

    private final DeploymentService deploymentService;

    public DeploymentCommands(DeploymentService deploymentService) {
        this.deploymentService = deploymentService;
    }

    @Command(name = "deploy status", description = "View environment status")
    public String status(
            @Option(longName = "environment", required = true) String environment) {
        return deploymentService.getStatus(environment);
    }

    @Command(name = "deploy start", description = "Start deployment")
    public String deploy(
            @Option(longName = "environment", required = true) String environment,
            @Option(longName = "version", required = true) String version,
            @Option(longName = "dry-run", defaultValue = "false") boolean dryRun) {

        deploymentService.deploy(environment, version, dryRun);
        return dryRun
            ? "Deployment plan checked"
            : "Deployment request submitted";
    }
}
```

Spring automatically locates a bean matching the `DeploymentService` constructor parameter type and injects it into the command class. When a user runs `deploy start`, Spring Shell parses the options into method parameters; the command method invokes the injected service.

### Command parameters and Spring dependencies are two different things

In the example above:

- `DeploymentService` is a dependency managed by Spring and passed into the constructor.
- `environment`, `version`, and `dryRun` are user-provided data when invoking the command; Spring Shell parses them from the command line.

Do not declare a service as a command method parameter expecting Spring to inject it automatically. Command method parameters belong to Spring Shell's argument/option binding model. Application dependencies should be declared in the constructor or through a bean factory method.

Example invocation:

```text
shell:>deploy status --environment staging
READY

shell:>deploy start --environment staging --version 2.4.0 --dry-run true
Deployment plan checked
```

## Injecting configuration with @ConfigurationProperties

When a command needs multiple related configuration values, group them into a structured data type using `@ConfigurationProperties`. This approach gives configuration strong typing, supports relaxed binding, IDE metadata, and validation.

Example deployment configuration:

```yaml
deploy:
  default-environment: staging
  api-endpoint: https://deploy.example.test/api
  max-attempts: 3
```

Declare a record to hold the configuration:

```java
import java.net.URI;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "deploy")
@Validated
public record DeploymentProperties(
        @NotBlank String defaultEnvironment,
        @NotNull URI apiEndpoint,
        @Min(1) @Max(10) int maxAttempts) {
}
```

The record is bound using constructor binding. There is no need to place `@Component` on this `@ConfigurationProperties` class; register it via configuration properties scanning or `@EnableConfigurationProperties`.

### Enabling configuration properties scanning

With Spring Boot, add `@ConfigurationPropertiesScan` to the application class:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class CliApplication {
}
```

By default, scanning starts from the package containing the annotated class and scans subpackages. If configuration classes reside in other packages, you can specify the packages to scan:

```java
@ConfigurationPropertiesScan({
    "com.example.cli.config",
    "com.example.shared.config"
})
```

Another approach is explicit registration with `@EnableConfigurationProperties`:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(DeploymentProperties.class)
public class DeploymentConfiguration {
}
```

Choose one clear registration mechanism to avoid confusion when locating configuration beans.

### Validation for configuration

`@Validated` enables validation for configuration properties. Annotations such as `@NotBlank`, `@NotNull`, `@Min`, and `@Max` help detect missing or invalid configuration when the application context initializes.

To use Jakarta Validation constraints, the application needs a validation implementation on the classpath, typically via the dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

If there is a nested configuration object and you want validation to cascade into the child object, place `@Valid` on the field or record component holding that object.

### Injecting configuration into commands

Once `DeploymentProperties` is registered as a bean, the command class receives it through the constructor alongside services:

```java
@Component
public class DeploymentCommands {

    private final DeploymentService deploymentService;
    private final DeploymentProperties properties;

    public DeploymentCommands(
            DeploymentService deploymentService,
            DeploymentProperties properties) {
        this.deploymentService = deploymentService;
        this.properties = properties;
    }

    @Command(name = "deploy default-status")
    public String defaultStatus() {
        String environment = properties.defaultEnvironment();
        String status = deploymentService.getStatus(environment);
        return environment + ": " + status;
    }
}
```

The command uses the default environment from the configuration. When needed, the user can still pass a specific environment via a command option. Application configuration and command parameters are two separate data sources that can be combined according to business rules.

## When to use @Value?

`@Value` is suitable when only a single value is needed, such as an application name or a banner string:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class AboutCommands {

    private final String cliTitle;

    public AboutCommands(
            @Value("${cli.title:Deployment CLI}") String cliTitle) {
        this.cliTitle = cliTitle;
    }

    @Command(name = "about")
    public String about() {
        return cliTitle;
    }
}
```

If you have a group of configurations such as endpoint, timeout, retry count, and default environment, `@ConfigurationProperties` is usually a better fit. It provides type-safe binding, validation, and metadata; `@Value` is suitable for a few simple placeholders or when SpEL is needed.

## Configuring by deployment environment

Spring Boot can read configuration from YAML/properties, external configuration files, profiles, environment variables, system properties, and command-line properties. Higher-precedence configurations can override values in default files.

Example separating configuration by profile:

`application.yml`:

```yaml
deploy:
  default-environment: staging
  api-endpoint: https://deploy.example.test/api
  max-attempts: 3
```

`application-prod.yml`:

```yaml
deploy:
  default-environment: production
  api-endpoint: https://deploy.example.test/api
  max-attempts: 5
```

Activate the profile when running:

```bash
java -jar target/deployment-cli.jar --spring.profiles.active=prod
```

The command class still receives the same `DeploymentProperties`; Spring Boot selects configuration sources according to the active profile. This keeps command logic consistent across development, testing, and production environments.

Do not hardcode secrets such as passwords or access tokens directly in source code or committed configuration files. Use secure configuration sources appropriate for your deployment environment and inject only the needed values into services.

## Multiple beans of the same type: using @Qualifier or @Primary

If the application context has multiple beans implementing the same interface, Spring needs to know which bean to inject. You can mark the default implementation with `@Primary`:

```java
@Service
@Primary
class DefaultDeploymentService implements DeploymentService {
    // ...
}
```

Or explicitly specify the bean to use with `@Qualifier` on the constructor:

```java
public DeploymentCommands(
        @Qualifier("remoteDeploymentService") DeploymentService deploymentService,
        DeploymentProperties properties) {
    this.deploymentService = deploymentService;
    this.properties = properties;
}
```

The name in `@Qualifier` must match the registered bean name. Use qualifiers when a command needs a specific implementation, such as a client calling a staging API versus a client calling a production API.

## Keep command classes thin, put business logic in services

A command class is an adapter between the command line and the application. It should focus on:

1. Receiving user-supplied arguments/options.
2. Combining them with necessary configuration.
3. Calling the appropriate service.
4. Converting the result into a message or output data.

Services should handle business rules, repository access, HTTP client calls, transactions, and business error handling. For example, if a deployment operation requires transactions or auditing, place that logic in the service instead of writing it directly inside the command method.

Avoid storing per-invocation state in mutable fields of a command bean. Spring beans are typically singletons; multiple command invocations share the same instance. Temporary data for a single invocation should live in local variables or request objects.

## Programmatic commands also receive Spring dependencies

If you do not use annotated classes, Spring Shell 4.x allows declaring commands using a `Command` bean. Parameters of the `@Bean` method are injected by Spring like other dependencies:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class DeploymentCommandConfiguration {

    @Bean
    Command deploymentStatusCommand(
            DeploymentService deploymentService,
            DeploymentProperties properties) {

        return Command.builder()
            .name("deploy status")
            .description("View default environment status")
            .execute(context -> {
                String status = deploymentService.getStatus(
                    properties.defaultEnvironment());
                context.outputWriter().println(status);
            });
    }
}
```

This approach is useful when you want to register commands in a configuration class or build commands from existing dependencies. With a large number of commands, annotated classes are usually easier to group by feature and read.

## Testing dependency injection

Both application context wiring and command behavior should be tested:

- **Unit test:** instantiate the command class with a fake/mock service via the constructor; verify the command calls the right service and passes the right data.
- **Context test:** start the Spring context and verify that the command bean, service bean, and configuration properties are registered.
- **Command integration test:** use Spring Shell test support to execute commands and verify output.
- **Configuration test:** load different YAML/profile values and verify the command receives the expected configuration.
- **Validation test:** provide missing or invalid configuration to verify the application context fails fast at startup.

Example verifying that command beans are created in Spring Boot:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;

@SpringBootTest(properties = "spring.shell.interactive.enabled=false")
class DeploymentWiringTests {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void commandAndServiceAreRegistered() {
        assertThat(applicationContext.getBean(DeploymentCommands.class))
            .isNotNull();
        assertThat(applicationContext.getBean(DeploymentService.class))
            .isNotNull();
        assertThat(applicationContext.getBean(DeploymentProperties.class))
            .isNotNull();
    }
}
```

In this example, the interactive runner is disabled so the test does not open a REPL and wait for input. If your project uses Spring Shell 3.x, adjust the property according to your version's runner configuration.

## Common issues

| Symptom | Cause | Solution |
| --- | --- | --- |
| Service bean not found at startup | Implementation lacks `@Service`/`@Component` or is outside component scan. | Register the bean and check package scanning. |
| Command does not appear in `help` | Class is not registered according to the version's annotation model. | Check `@Component` in 4.x, `@CommandScan`/`@EnableCommand` in 3.3.x, or `@ShellComponent` in the legacy model. |
| Constructor reports no matching bean | Service is not registered or multiple implementations are ambiguous. | Add the bean, `@Primary`, or `@Qualifier`. |
| Configuration value is `null` or unexpectedly equals default value | Configuration properties are not scanned/enabled or YAML key is wrong. | Check the prefix, key names, and `@ConfigurationPropertiesScan`. |
| `@ConfigurationProperties` is not injected | Class has the annotation but has not been registered as a bean. | Use `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. |
| Constructor-bound properties fail to initialize | Attempted to use `@Component` alongside constructor binding. | Register the type via configuration properties scanning/enabling, not component scanning. |
| Invalid configuration yet application still starts | Validation is not enabled or validation implementation is missing. | Add `@Validated`, constraints, and the validation starter. |
| Command method does not receive dependency as expected | Confused method parameters with constructor dependencies. | Use constructor injection for beans; method parameters are for command arguments/options. |
| Command retains data from previous run | Stored temporary input in a field of a singleton command bean. | Use local variables or a request object per invocation. |
| Unit tests pass but application context fails | Tests instantiate the command directly with `new`, bypassing Spring wiring. | Add context tests to verify bean registration and dependency resolution. |

## Pre-release CLI checklist

- [ ] Command classes are registered correctly for the Spring Shell version.
- [ ] Command classes and services are within component/command scanning scope.
- [ ] Required dependencies are injected via constructor.
- [ ] Method parameters only represent command arguments/options.
- [ ] Related configurations are grouped into `@ConfigurationProperties`.
- [ ] Configuration properties are scanned or enabled.
- [ ] Configuration validation is enabled when required.
- [ ] Beans of the same type are disambiguated using `@Qualifier` or `@Primary`.
- [ ] Command classes do not hold temporary state between invocations.
- [ ] Business logic resides in services and is tested independently.
- [ ] Context tests verify that command, service, and properties beans are registered.
- [ ] Tests do not accidentally open a REPL and wait for terminal input.

## Key takeaways

A command declaration class can receive services and configuration because it is managed by Spring as a bean. Use constructor injection for required dependencies; Spring Shell parses arguments/options from command methods. For structured configuration, use `@ConfigurationProperties` and register it with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`; use `@Value` for a few single values. Spring Shell 3.3.x provides `@CommandScan`/`@EnableCommand` for the new annotation model and `@ShellComponent`/`@ShellMethod` for the legacy model; Spring Shell 4.x uses `@Component` with `@Command` in the annotation model. Keep commands thin, place business logic in services, and test both behavior and Spring bean wiring.

## References

- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html): annotation model with `@Component`/`@Command`, programmatic command beans, and command registration.
- [Spring Shell 3.3.4 — Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/annotation.html): `@Command`, `@CommandScan`, and `@EnableCommand`.
- [Spring Shell 3.3.4 — Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html): `@ShellComponent` and `@ShellMethod`.
- [Spring Shell 3.3.4 — Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): starter, project setup, and command annotations.
- [Spring Framework — Dependency Injection](https://docs.spring.io/spring-framework/reference/core/beans/dependencies/factory-collaborators.html): constructor injection, setter injection, and how the container resolves dependencies.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): `@Value`, `@ConfigurationProperties`, binding, profiles, property sources, and validation.
