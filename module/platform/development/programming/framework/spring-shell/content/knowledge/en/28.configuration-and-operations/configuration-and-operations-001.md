# Organizing Spring Shell Properties in Application Configuration

A Spring Shell application has many kinds of configuration: interactive or non-interactive execution mode, script handling, command history, help, themes, and business options such as export directories, record limits, or timeouts. Scattering these values across code, environment variables, and multiple files without conventions makes the application difficult to deploy and hard to diagnose across different environments.

Spring Shell 3.x uses Spring Boot's externalized configuration mechanism. Shell-specific properties live under the `spring.shell` prefix; application-defined properties should have their own prefix such as `app.export` or `inventory.cli`. Spring Boot reads configuration from YAML, properties files, environment variables, system properties, and command-line arguments, then binds them into beans or exposes them via `Environment`.

This lesson focuses on organizing properties by functional group, choosing the right configuration source, and validating values before commands use them. One important detail when working with Spring Shell 3.3 is that only `NonInteractiveShellRunner` is enabled by default; to open a REPL or run scripts, you must configure the corresponding runner.

After this lesson, you will be able to:

- Recognize common property groups under `spring.shell`.
- Organize `application.yaml` into shell and business groups.
- Distinguish Spring Shell configuration from Spring Boot config file loading.
- Use profiles to separate development, test, and production configuration.
- Override properties using environment variables and command-line arguments.
- Bind business configuration to typed objects with `@ConfigurationProperties`.
- Validate configuration at startup and provide sensible defaults.
- Manage history, configuration paths, and secrets safely.
- Inspect the effective configuration when an application runs in the wrong environment.

> Examples use Spring Shell 3.3.x and Spring Boot 3.3.x. Spring Shell property names are illustrated according to `SpringShellProperties` in Spring Shell 3.3.0 and the 3.3.4 reference documentation.

## 1. Two Property Groups: Shell and Business

Divide configuration into two groups:

| Group | Example Prefix | Contents |
|---|---|---|
| Spring Shell | `spring.shell` | Runners, history, help, built-in commands, themes, and shell-specific settings |
| Application | `app`, `inventory`, `report` | Export directory, data limits, timeouts, service endpoints, and business policies |

Do not place every property under `spring.shell`. This prefix belongs to Spring Shell and is bound to `SpringShellProperties`. Values owned by the application should have their own namespace to avoid conflicts and help readers know which component is responsible.

Organization diagram:

~~~text
application.yaml
|
+-- spring
|   +-- application
|   |   +-- name
|   +-- shell
|       +-- interactive
|       +-- noninteractive
|       +-- script
|       +-- history
|       +-- config
|       +-- command
|       +-- help
|       +-- theme
|
+-- app
    +-- export
    +-- report
    +-- connection
~~~

`spring.application.name` is a Spring Boot property. Spring Shell can use the application name to determine the default history filename.

## 2. Configuring Runners in Spring Shell 3.3

Spring Shell 3.3 provides three runners:

| Runner | Purpose | Enable Property |
|---|---|---|
| `InteractiveShellRunner` | Opens a REPL for users to enter multiple commands | `spring.shell.interactive.enabled` |
| `NonInteractiveShellRunner` | Runs a command passed at startup and exits | `spring.shell.noninteractive.enabled` |
| `ScriptShellRunner` | Reads and executes a sequence of commands from a script | `spring.shell.script.enabled` |

Since version 3.3, only `NonInteractiveShellRunner` is enabled by default. Versions up to 3.2.x enabled all runners by default, so do not copy old configurations without checking the version in use.

Example enabling the REPL while keeping non-interactive command execution available:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: false
~~~

When deploying a tool for operators, you can enable the interactive runner so they can work in sessions. In automated pipelines, you can keep the non-interactive runner and disable the interactive runner so the program does not wait on a prompt.

If you need to specify a primary command for non-interactive mode, you can configure:

~~~yaml
spring:
  shell:
    noninteractive:
      enabled: true
      primary-command: "orders list"
~~~

Only use `primary-command` when the application's startup design truly requires a default command. Normally, commands should be passed explicitly from scripts or callers so behavior stays predictable.

## 3. Organizing Spring Shell Configuration by Function

An `application.yaml` file can group shell properties into a single branch:

~~~yaml
spring:
  application:
    name: inventory-cli
  shell:
    interactive:
      enabled: true
    noninteractive:
      enabled: true
    script:
      enabled: false
    history:
      enabled: false
      name: inventory-cli-history
    config:
      location: "{userconfig}/inventory-cli"
    command:
      help:
        enabled: true
        grouping-mode: group
    help:
      enabled: true
      long-names: help
      short-names: h
      command: help
    theme:
      name: default
    context:
      close: false
~~~

The example above illustrates how to group properties. `history.enabled: false` is chosen to avoid storing commands that might contain sensitive information; applications that do not need history should keep it disabled. If history is a required feature, enable it after defining the storage directory, access permissions, and data retention policy.

### Runners and Execution Mode

`spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled` control the runners. They affect how the application starts processing commands, not options of individual commands.

With legacy annotations, `@ShellMethod` also has an `interactionMode` attribute to restrict a command to interactive or non-interactive mode. Configuring runners and restricting commands are two related but distinct decisions.

### History and Shell Configuration File Location

History properties:

| Property | Meaning |
|---|---|
| `spring.shell.history.enabled` | Enables/disables command history recording; enabled by default |
| `spring.shell.history.name` | History filename |
| `spring.shell.config.location` | Shell configuration location used to determine where history is stored |

If no history name is set, Spring Shell uses `spring.application.name` to generate the filename and defaults to `spring-shell.log` when no application name is set. By default, the file is created in the working directory. `spring.shell.config.location` can change this location; the `{userconfig}` placeholder resolves to the standard shared configuration directory appropriate for the operating system.

Note: `spring.shell.config.location` is not the property Spring Boot uses to locate `application.yaml`. It is a Spring Shell configuration property used in the context of history. Spring Boot's config file loading uses `spring.config.location` or `spring.config.additional-location`, explained in the next section.

History may contain commands and arguments entered by users. Do not pass passwords, access tokens, or secrets directly on the command line if they could be saved in history or process listings. If you do not need to save history, disable `spring.shell.history.enabled`; if you do, restrict file permissions and establish a retention policy.

### Two Property Groups Related to Help

Spring Shell 3.3 has two branches that are easily confused:

| Prefix | Role |
|---|---|
| `spring.shell.help` | Configures automatic help options such as `--help`, `-h`, option names, and the help command |
| `spring.shell.command.help` | Configures the built-in `help` command, command grouping, and display templates |

For example, `spring.shell.command.help.grouping-mode` accepts `group` or `flat`. Choose `flat` to display the command list without grouping by group. `command-template` and `commands-template` allow replacing templates for detailed command help and the commands list.

Do not confuse `spring.shell.command.help.enabled=false` with `spring.shell.help.enabled=false`: the first disables the built-in help command; the second controls adding automatic help options.

### Theme and Closing the Application Context

`spring.shell.theme.name` selects the theme name used by the shell. The value must match a theme provided by the application or an already configured theme.

`spring.shell.context.close` controls requesting the Spring `ApplicationContext` to close after the shell logic completes. This property is useful for batch-mode command applications that have non-daemon background threads preventing the JVM from exiting. Do not enable it indiscriminately for a REPL that needs to stay open for a session.

## 4. Distinguishing spring.config.location and spring.shell.config.location

Two properties have similar names but different effects:

| Property | Owner | Effect |
|---|---|---|
| `spring.config.location` | Spring Boot | Specifies config file loading locations; replaces default search locations |
| `spring.config.additional-location` | Spring Boot | Adds extra file loading locations while keeping default locations |
| `spring.shell.config.location` | Spring Shell | Determines the shell configuration location, including where history is stored |

Example telling Spring Boot to load additional external files:

~~~text
java -jar inventory-cli.jar --spring.config.additional-location=optional:file:./deploy/
~~~

Spring Boot continues searching default locations and loads additional configuration in `./deploy/`. If you use `spring.config.location`, default locations are replaced by the specified list; consider carefully before using it.

Example configuring Spring Shell's history location:

~~~yaml
spring:
  shell:
    config:
      location: "{userconfig}/inventory-cli"
~~~

Do not use `spring.shell.config.location` to try to load an `application-prod.yaml` file. Use Spring Boot's config data mechanism for that.

## 5. Using Profiles to Separate Development, Test, and Production

Put shared values in `application.yaml`, then override values that differ in profile-specific files:

`application.yaml`:

~~~yaml
spring:
  application:
    name: inventory-cli
  shell:
    noninteractive:
      enabled: true
    history:
      enabled: false

app:
  export:
    directory: ./var/exports
    max-rows: 5000
    timeout: 30s
    overwrite: false
~~~

`application-dev.yaml`:

~~~yaml
spring:
  shell:
    interactive:
      enabled: true
    script:
      enabled: true

app:
  export:
    directory: ./build/dev-exports
    max-rows: 1000
~~~

`application-prod.yaml`:

~~~yaml
spring:
  shell:
    interactive:
      enabled: false
    script:
      enabled: false
    noninteractive:
      enabled: true

app:
  export:
    directory: /var/lib/inventory-cli/exports
    max-rows: 10000
    timeout: 2m
~~~

Activate a profile via an environment variable:

~~~text
SPRING_PROFILES_ACTIVE=prod
~~~

Or using a system property:

~~~text
java -Dspring.profiles.active=prod -jar inventory-cli.jar
~~~

`application-{profile}.yaml` overrides the corresponding values in the base file when that profile is active. If multiple profiles are active, profiles evaluated later can override earlier ones. Keep shared configuration in the base file and put only the differences in profile files to avoid duplicating the entire configuration.

## 6. Overriding Configuration with Environment Variables and Command-Line Arguments

Spring Boot supports relaxed binding so a single property can be represented in multiple forms.

Example of the same property:

| Source | Syntax |
|---|---|
| YAML | `app.export.max-rows: 5000` |
| Properties | `app.export.max-rows=5000` |
| Environment variable | `APP_EXPORT_MAXROWS=5000` |
| System property | `-Dapp.export.max-rows=5000` |
| Command-line property | `--app.export.max-rows=5000` |

Rules for converting a property name to an environment variable:

1. Replace dots `.` with underscores `_`.
2. Remove hyphens `-`.
3. Convert everything to uppercase.

For example, `spring.shell.interactive.enabled` becomes `SPRING_SHELL_INTERACTIVE_ENABLED`; `app.export.max-rows` becomes `APP_EXPORT_MAXROWS`.

In some environments, you can use a command-line property for a one-off override:

~~~text
java -jar inventory-cli.jar --app.export.max-rows=2000
~~~

Spring Boot converts arguments starting with `--` into properties in `Environment`. Command-line properties have higher precedence than file configuration. When running Spring Shell, distinguish arguments intended for Spring Boot at startup from options for the command being executed; specify properties at startup only when you want to change the application context configuration.

### General Precedence Order

Spring Boot has many property sources. For sources commonly seen in CLI applications, the order from lowest to highest precedence can be pictured as follows:

~~~text
application.yaml
    ↓
application-{profile}.yaml
    ↓
application.yaml outside JAR
    ↓
application-{profile}.yaml outside JAR
    ↓
OS environment variables
    ↓
Java system properties (-D...)
    ↓
SPRING_APPLICATION_JSON
    ↓
command-line properties (--key=value)
~~~

This is a simplified diagram for easy reference. The full order also includes default properties, `@PropertySource`, JNDI, test properties, and several other sources. When two sources declare the same key, the source with higher precedence determines the final value.

## 7. Binding Business Properties with @ConfigurationProperties

`@Value` works well for a few standalone values. When a group of properties is related, use `@ConfigurationProperties` to bind them to a typed object. This keeps configuration grouped, easy to validate, easy to inject, and easy to test.

Example configuration:

~~~yaml
app:
  export:
    directory: ./var/exports
    max-rows: 5000
    timeout: 30s
    overwrite: false
~~~

Create a record:

~~~java
import java.nio.file.Path;
import java.time.Duration;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.export")
public record ExportProperties(
        @NotNull Path directory,
        @Min(1) @Max(100000) int maxRows,
        @NotNull Duration timeout,
        boolean overwrite) {
}
~~~

Enable configuration scanning in the application:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class InventoryShellApplication {

    public static void main(String[] args) {
        SpringApplication.run(InventoryShellApplication.class, args);
    }
}
~~~

If you use Bean Validation annotations such as `@NotNull`, `@Min`, or `@Max`, add the validation dependency compatible with Spring Boot:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

Spring Boot binds values from `Environment` into the record. `Duration` accepts strings with units such as `30s`, `2m`; `Path` is converted to a path type. When configuration is missing or violates a constraint, the application fails during initialization rather than letting a command fail later.

### Injecting Configuration into a Service

~~~java
import java.nio.file.Path;
import java.time.Duration;
import org.springframework.stereotype.Service;

@Service
public class ExportService {

    private final ExportProperties properties;

    public ExportService(ExportProperties properties) {
        this.properties = properties;
    }

    public void export() {
        Path directory = properties.directory();
        int maxRows = properties.maxRows();
        Duration timeout = properties.timeout();

        // Use configuration that has already been bound and validated.
    }
}
~~~

The service does not need to read YAML files itself or call `System.getenv()`. Spring Boot has already resolved the configuration sources and bound them into the bean. This also lets tests pass different properties without modifying business code.

## 8. Using Environment When Flexible Property Lookup Is Needed

`Environment` is useful when a component needs to read a property by name, such as an optional integration or a value that may not exist:

~~~java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class ShellDiagnostics {

    private final Environment environment;

    public ShellDiagnostics(Environment environment) {
        this.environment = environment;
    }

    public String activeProfile() {
        String[] profiles = environment.getActiveProfiles();
        return profiles.length == 0
                ? "default"
                : String.join(", ", profiles);
    }

    public boolean isInteractiveEnabled() {
        return environment.getProperty(
                "spring.shell.interactive.enabled",
                Boolean.class,
                false);
    }
}
~~~

When you need to bind a stable group of properties, prefer `@ConfigurationProperties`. When you need dynamic lookup by name or need to check active profiles, `Environment` is the right choice. Avoid calling `System.getenv()` directly in services because doing so bypasses Spring Boot's precedence and relaxed binding mechanisms.

## 9. Defaults, Validation, and Required Configuration

Good configuration distinguishes between:

- **Default values:** the application can run safely if the deployer does not provide them.
- **Required values:** if missing, the application should stop with a clear message.
- **Environment-specific values:** differ across dev, test, and prod.
- **Secrets:** must come from secure sources and never be committed to configuration files.

Examples:

| Property | Handling |
|---|---|
| `app.export.max-rows` | Can have a sensible default and be bounded with `@Min`/`@Max` |
| `app.export.directory` | Can have a default in dev; production should specify it explicitly |
| `app.export.timeout` | Set a default with units, e.g., `30s` |
| `app.connection.api-token` | Do not commit real values to the repository; obtain from a secret store or managed environment |

Do not use dummy defaults such as `admin/admin` or sample tokens that could accidentally be used in production. For required properties, validation should make the application fail fast at startup and clearly state which key needs to be configured.

### Using Placeholders to Reuse Values

Spring Boot lets you reference other properties using placeholder syntax:

~~~yaml
app:
  export:
    base-directory: ${APP_DATA_DIR:./var}
    directory: ${app.export.base-directory}/exports
~~~

The placeholder `${APP_DATA_DIR:./var}` uses the environment value if present, otherwise `./var`. When multiple properties depend on one another, keep names and relationships clear so operators know what changing a key affects.

## 10. Managing Secrets and Sensitive Data

Do not store passwords, access tokens, private keys, or real credentials in an `application.yaml` committed to Git. Common options include:

- Environment variables managed by the deployment system.
- A platform secret manager or vault.
- Spring Boot config trees when secrets are mounted as files.
- External configuration files outside the JAR with restricted permissions, if the deployment environment requires them.

Example loading secrets from a config tree:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
~~~

If the `/run/secrets/` directory contains a file named `app.connection.password`, the file's content can be bound to the corresponding property. This mechanism belongs to Spring Boot; Spring Shell does not manage secrets on its own.

Besides where configuration is stored, consider data exposed through history and logs. A command like `connect --password ...` can cause the secret to appear in history, process arguments, or debug logs. Use secure secret input mechanisms, non-echoing prompts, or credential providers instead of passing secrets as regular options.

## 11. Inspecting Configuration at Runtime

When a command behaves unexpectedly, check in this order:

1. Which profile is active?
2. Is the property declared in `application.yaml` or the right profile file?
3. Is an environment variable or system property overriding it?
4. Did a command-line argument supply a different value?
5. Has the `@ConfigurationProperties` bean bound the right types and passed validation?
6. Was `spring.shell.config.location` confused with `spring.config.location`?
7. Is the corresponding runner enabled?

You can log active profiles and non-sensitive values at startup:

~~~java
import java.util.Arrays;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class ConfigurationSummary implements ApplicationRunner {

    private static final Logger log =
            LoggerFactory.getLogger(ConfigurationSummary.class);

    private final Environment environment;
    private final ExportProperties exportProperties;

    public ConfigurationSummary(
            Environment environment,
            ExportProperties exportProperties) {
        this.environment = environment;
        this.exportProperties = exportProperties;
    }

    @Override
    public void run(ApplicationArguments args) {
        log.info("Active profiles: {}",
                Arrays.toString(environment.getActiveProfiles()));
        log.info("Export directory: {}", exportProperties.directory());
        log.info("Export max rows: {}", exportProperties.maxRows());
    }
}
~~~

This is an illustrative body; in a real application, declare an appropriate logger. Do not log the entire `Environment`, all properties, or credentials. Log only safe operational values useful for diagnostics.

If the application includes Spring Boot Actuator, the `env` and `configprops` endpoints can help inspect property sources and bound values. Only enable and secure diagnostic endpoints in appropriate environments; do not expose them to shell users or untrusted networks.

## 12. Testing Configuration

You can test binding with a Spring context test supplying properties directly:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.nio.file.Path;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
        "app.export.directory=./build/test-exports",
        "app.export.max-rows=200",
        "app.export.timeout=5s",
        "app.export.overwrite=true"
})
class ExportPropertiesTest {

    @Autowired
    ExportProperties properties;

    @Test
    void bindsExportSettings() {
        assertThat(properties.directory())
                .isEqualTo(Path.of("./build/test-exports"));
        assertThat(properties.maxRows()).isEqualTo(200);
        assertThat(properties.timeout()).isEqualTo(Duration.ofSeconds(5));
        assertThat(properties.overwrite()).isTrue();
    }
}
~~~

This test verifies that Spring Boot binds configuration strings into the right Java types. You can also write context tests verifying startup failure when `max-rows` is 0 or a required `directory` is missing. If you are only testing a business class, you do not need to start a shell runner or terminal.

## 13. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Application only runs a command and exits, no prompt appears | Spring Shell 3.3 only enables the non-interactive runner by default | Enable `spring.shell.interactive.enabled=true` |
| Scripts do not run | `spring.shell.script.enabled` is disabled | Enable the script runner in the appropriate profile |
| History does not appear | `spring.shell.history.enabled=false` or directory is not writable | Check the history flag and directory permissions |
| History is stored in an unexpected directory | Confusion between working directory and `spring.shell.config.location` | Check history config location and the `{userconfig}` placeholder |
| `application-prod.yaml` is not loaded | Profile is not active or filename is wrong | Check `SPRING_PROFILES_ACTIVE` and profile name |
| Environment variable does not override property | Variable name does not follow relaxed binding rules | Replace dots with `_`, remove `-`, and uppercase |
| `APP_EXPORT_MAX_ROWS` does not bind as expected | Hyphen was not converted according to environment variable rules | Use `APP_EXPORT_MAXROWS` for `app.export.max-rows` |
| Help command disappears | `spring.shell.command.help.enabled` was disabled | Re-enable the built-in help command |
| `--help` option does not appear | Confusing `spring.shell.help.enabled` with `spring.shell.command.help.enabled` | Check the right configuration branch |
| `spring.shell.config.location` does not load YAML files | Used Spring Shell's property instead of Spring Boot's | Use `spring.config.location` or `spring.config.additional-location` |
| Configuration value has wrong type | Manual binding or using strings everywhere | Use `@ConfigurationProperties` and appropriate Java types |
| Application starts but commands fail late | Missing validation for required properties | Use Bean Validation and fail fast |
| Secrets appear in history | User passes secrets directly in commands | Disable history when needed; use prompts or secret providers |
| Test context is affected by developer machine profile | Test relies on external environment | Pass properties and profiles explicitly in tests |

## 14. Configuration Organization Checklist

- Keep Spring Shell properties under `spring.shell`.
- Place business properties under an application-specific prefix.
- Group configuration by runner, history, help, theme, and built-in commands.
- Check default changes between Spring Shell 3.2 and 3.3.
- Use `application.yaml` for shared configuration and `application-{profile}.yaml` for environment differences.
- Select profiles via environment variables or system properties.
- Use environment variables following Spring Boot's relaxed binding rules.
- Use command-line properties for intentional one-off overrides.
- Use `@ConfigurationProperties` for structured property groups.
- Validate required values and bounds at startup.
- Distinguish `spring.config.location` from `spring.shell.config.location`.
- Define history location, permissions, and retention policy.
- Never commit secrets or write secrets into history/logs.
- Log a safe subset of operational configuration for diagnostics.
- Write tests for binding, profiles, and validation.

## 15. Practice Exercise

Create an `inventory-cli` application with development and production configurations:

1. Set `spring.application.name` to `inventory-cli`.
2. In `application.yaml`, configure `spring.shell.noninteractive.enabled=true`.
3. In `application-dev.yaml`, enable the interactive runner and script runner.
4. In `application-prod.yaml`, disable the interactive and script runners while keeping the non-interactive runner.
5. Configure the history file in the user config directory; try disabling history when commands may accept sensitive data.
6. Customize `spring.shell.command.help.grouping-mode` between `group` and `flat`.
7. Create `ExportProperties` with `directory`, `maxRows`, `timeout`, and `overwrite`.
8. Use `@ConfigurationPropertiesScan` to register the configuration record.
9. Use Bean Validation to reject `maxRows` equal to 0 or negative.
10. Override `app.export.max-rows` using the environment variable `APP_EXPORT_MAXROWS`.
11. Run the application with the `dev` profile, then `prod`; verify that the runners and export directory change.
12. Try `spring.config.additional-location` to load deployment configuration from an external directory.
13. Verify the difference between `spring.config.location` and `spring.shell.config.location`.
14. Write tests verifying that `Duration` and `Path` are bound to the proper types.
15. Check startup logs to ensure tokens or passwords are not printed.

When finished, explain which properties belong to Spring Shell, which belong to application business logic, and why profiles, environment variables, and command-line properties can produce a final value different from `application.yaml`.

## References

- [Spring Shell 3.3 – Execution](https://docs.spring.io/spring-shell/reference/3.3/execution.html): interactive, non-interactive, and script runners; default changes since 3.3.
- [Spring Shell 3.3 – History](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/history.html): history configuration, filename, and `spring.shell.config.location`.
- [Spring Shell 3.3 – Help](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/help.html): built-in help, grouping mode, and templates.
- [Spring Shell 3.3 – Help Options](https://docs.spring.io/spring-shell/reference/3.3/commands/helpoptions.html): configuring `--help` and `-h` help options.
- [Spring Shell 3.3 – SpringShellProperties API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/boot/SpringShellProperties.html): `spring.shell` prefix and property groups.
- [Spring Boot 3.3 – Externalized Configuration](https://docs.spring.io/spring-boot/3.3/reference/features/external-config.html): YAML, profiles, environment variables, system properties, command-line arguments, and precedence.
- [Spring Boot 3.3 – Configuration Metadata](https://docs.spring.io/spring-boot/3.3/specification/configuration-metadata/index.html): metadata supporting IDEs and configuration property documentation.
- [Spring Boot 3.3 – @ConfigurationProperties](https://docs.spring.io/spring-boot/3.3/reference/features/external-config.html#features.external-config.typesafe-configuration-properties): typed configuration binding and validation.
