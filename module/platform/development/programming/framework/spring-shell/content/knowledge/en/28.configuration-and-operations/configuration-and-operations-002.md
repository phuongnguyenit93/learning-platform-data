# Profiles, Environment Variables, and Configuration Source Precedence

A Spring Shell application typically runs across multiple environments: developer machines, testing, staging, and production. The same set of commands may need different endpoints, different report export directories, different processing limits, or different feature toggles. Having to modify code or package a separate JAR for each environment quickly makes releases and maintenance hard to control.

Spring Shell runs on Spring Environment and, in a Spring Boot application, uses Spring Boot's externalized configuration mechanism. Configuration can come from YAML/properties files, profiles, environment variables, JVM system properties, JSON, imported files, or command-line properties. When the same key appears in multiple sources, the precedence order determines the final value.

This lesson focuses on organizing profiles, mapping environment variables, and predicting which source overrides another. This is the foundation for a CLI to use the same artifact across environments while keeping configuration under control.

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of Spring Environment and externalized configuration in a Spring Shell application.
- Organize shared and profile-specific configuration using YAML or properties files.
- Activate profiles via environment variables or JVM system properties.
- Distinguish active profiles, default profiles, included profiles, and profile groups.
- Explain the precedence order of common PropertySources in Spring Boot.
- Understand the precedence order within Config Data: packaged files, external files, and profile-specific files.
- Map property names to environment variables following relaxed binding.
- Bind structured configuration with ConfigurationProperties and validate values.
- Use spring.config.location, spring.config.additional-location, and spring.config.import for their intended purposes.
- Move secret configuration outside the JAR and avoid committing secrets to the repository.
- Diagnose which configuration value is applied when multiple sources declare it.
- Test configuration by profile and by override source.

## 1. Spring Shell Uses Spring Environment

Spring Environment is where Spring aggregates configuration sources as PropertySources. When a bean needs a value, Spring can resolve a property from Environment or bind multiple properties into a structured object.

Spring Shell does not create a separate configuration precedence system for commands. In a Spring Boot application using Spring Shell, properties such as profiles, environment variables, configuration files, and JVM properties are loaded via Spring Boot's mechanism. Command beans, services, and other components can read configuration from the same Environment.

For example, an administrative CLI might need:

- The current environment name to display in the prompt.
- Backend API URL.
- File export directory.
- Record limit for a single export.
- Timeout when calling remote services.
- Features enabled in staging but disabled in production.

Do not hardcode these values in command methods. Put them in configuration and bind them into beans so the same artifact can run with different values.

~~~mermaid
flowchart TD
    A[application.yml in JAR] --> E[Spring Environment]
    B[application-prod.yml] --> E
    C[Environment variables / JVM properties] --> E
    D[External config files / command-line properties] --> E
    E --> F[ConfigurationProperties binding]
    F --> G[Service and command beans]
    G --> H[Spring Shell command]
~~~

The diagram illustrates the general idea. The exact order between sources is determined by Spring Boot; values in higher-precedence sources override values in lower-precedence sources.

## 2. Separating Shared and Environment-Specific Configuration

A common organization pattern is placing defaults in application.yml and overriding only the differences in application-{profile}.yml.

Example structure:

~~~text
src/main/resources/
  application.yml
  application-dev.yml
  application-test.yml
  application-staging.yml
  application-prod.yml
~~~

application.yml holds shared configuration:

~~~yaml
spring:
  application:
    name: support-cli

support:
  cli:
    environment-name: local
    output-directory: ./reports
    max-export-rows: 500
  backend:
    connect-timeout: 3s
    read-timeout: 10s
~~~

application-dev.yml overrides the endpoint for the development environment:

~~~yaml
support:
  cli:
    environment-name: development
  backend:
    base-url: http://localhost:8081
~~~

application-prod.yml holds production configuration:

~~~yaml
support:
  cli:
    environment-name: production
    output-directory: /var/lib/support-cli/reports
    max-export-rows: 2000
  backend:
    base-url: https://api.example.internal
    connect-timeout: 2s
    read-timeout: 8s
~~~

When the prod profile is active, Spring Boot loads both shared configuration and profile-specific configuration. Values in application-prod.yml override the corresponding values in application.yml.

This is environment data configuration, not a place to put passwords or tokens directly in the source repository. Secrets must be supplied via a secret manager, environment variables, or a protected config tree.

## 3. Activating Profiles

Profiles let you select groups of beans and configuration appropriate for an environment or feature.

If no active profile is specified, Spring Boot uses a default profile named default. You can change the default profile with spring.profiles.default.

### 3.1. Activating with Environment Variables

Linux/macOS:

~~~bash
SPRING_PROFILES_ACTIVE=prod java -jar support-cli.jar
~~~

PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = 'prod'
java -jar support-cli.jar
~~~

Command Prompt:

~~~bat
set SPRING_PROFILES_ACTIVE=prod
java -jar support-cli.jar
~~~

Environment variables take effect in child processes launched from the current shell. In PowerShell, variables set via $env: exist only in that session and its child processes.

### 3.2. Activating with JVM System Properties

~~~bash
java -Dspring.profiles.active=prod -jar support-cli.jar
~~~

JVM system properties must be placed before -jar. If placed after the JAR name, the Java launcher passes them as application arguments instead of JVM system properties.

### 3.3. Activating with Spring Boot Command-Line Properties

Spring Boot allows passing option arguments starting with --:

~~~bash
java -jar support-cli.jar --spring.profiles.active=prod
~~~

In a typical Spring Boot application, this argument is added to Environment and can override profile values in configuration files. However, Spring Shell also has runners that receive process arguments for command parsing. If you pass both startup properties and Spring Shell commands in the same invocation, check how your version's runner separates arguments. For non-interactive CLIs, environment variables or JVM properties usually separate startup configuration from command arguments more cleanly.

## 4. Active Profiles, Default Profiles, and Included Profiles

Profile properties serve different purposes:

| Property | Purpose |
|---|---|
| spring.profiles.active | Selects active profiles |
| spring.profiles.default | Profile used when no active profile is set |
| spring.profiles.include | Adds profiles to the active profiles list |
| spring.profiles.group | Defines a profile group to activate together |

Example:

~~~yaml
spring:
  profiles:
    active: staging
    include:
      - common
      - observability
~~~

In this example, staging is the selected profile; common and observability are added to the active profiles list. Included profiles are added before profiles activated via spring.profiles.active.

You can set a different default profile:

~~~yaml
spring:
  profiles:
    default: local
~~~

If there is no active profile, local is used instead of default. If you want the application not to enable a default profile automatically, you can set:

~~~yaml
spring:
  profiles:
    default: none
~~~

Do not default to production simply because it is the main deployment environment. When run accidentally on a developer machine, a production default profile could connect to live systems or write data to an unintended environment.

### 4.1. Profile Groups

When you have many small profiles, you can group them into a logical group. For example, production needs database, messaging, and metrics:

~~~yaml
spring:
  profiles:
    group:
      production:
        - proddb
        - prodmq
        - metrics
~~~

When activating production:

~~~bash
SPRING_PROFILES_ACTIVE=production java -jar support-cli.jar
~~~

Spring Boot activates production along with its member profiles. This allows launchers and operational docs to use just a single high-level profile name.

### 4.2. Profile Activation Placement Restrictions

spring.profiles.active, spring.profiles.default, spring.profiles.include, and spring.profiles.group must be declared in profile-independent configuration documents. Do not place them inside application-prod.yml or a YAML document already activated by spring.config.activate.on-profile.

If you need to conditionally apply a section of configuration by profile, use spring.config.activate.on-profile:

~~~yaml
support:
  cli:
    color-output: true
---
spring:
  config:
    activate:
      on-profile: prod
support:
  cli:
    color-output: false
    environment-name: production
~~~

The first document is always evaluated. The second document is included in configuration only when the prod profile is active.

Documentation: [Spring Boot Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html).

## 5. Configuration Source Precedence Order

Spring Boot defines a deterministic PropertySource order. Sources listed later have higher precedence and can override values from earlier sources.

The table below shows the order from lowest to highest precedence according to current Spring Boot documentation:

| Order | Source | Example |
|---:|---|---|
| 1 | Default properties | SpringApplication.setDefaultProperties(...) |
| 2 | @PropertySource | File loaded via annotation on @Configuration |
| 3 | Config Data | application.yml, application-prod.yml, imported files |
| 4 | RandomValuePropertySource | random.* |
| 5 | OS environment variables | SUPPORT_BACKEND_BASEURL |
| 6 | Java System properties | -Dsupport.backend.base-url=... |
| 7 | JNDI attributes | java:comp/env/... |
| 8 | ServletContext init parameters | Servlet context parameters |
| 9 | ServletConfig init parameters | Servlet parameters |
| 10 | SPRING_APPLICATION_JSON | JSON passed via env/system property |
| 11 | Command-line properties | --support.backend.base-url=... |
| 12 | Test properties | properties on @SpringBootTest |
| 13 | @DynamicPropertySource | Dynamic properties in tests |
| 14 | @TestPropertySource | Test property source |
| 15 | Devtools global settings | Devtools configuration in home directory |

Spring Shell applications running as CLIs typically do not use JNDI, ServletContext, or ServletConfig. These items still appear in Spring Boot's general order because the same configuration mechanism is used across many application types.

For a typical CLI, focus on these sources:

1. Default properties in code.
2. application.yml and profile files.
3. External configuration files or imported files.
4. Environment variables.
5. JVM system properties.
6. SPRING_APPLICATION_JSON.
7. Spring Boot command-line properties.

Note that the overall order and the order within Config Data are two different levels. A profile-specific file outside the JAR can override a default file outside the JAR; after Config Data is processed, environment variables and higher-precedence sources continue overriding the final value.

Official source: [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

## 6. Precedence Inside Config Data

Within Config Data, Spring Boot searches for and loads files by location. Under default configuration, the important order includes:

1. application.properties or YAML inside the JAR.
2. Profile-specific files inside the JAR, such as application-prod.yml.
3. application.properties or YAML outside the JAR.
4. Profile-specific files outside the JAR.

Values from later locations can override values from earlier locations. Therefore, an application-prod.yml placed next to the JAR can override values in an application-prod.yml packaged inside the JAR.

Default search locations typically include:

- Classpath root.
- The config directory on the classpath.
- The current working directory.
- The config directory under the working directory.
- Direct subdirectories of external config according to the default wildcard location.

This is why the same JAR can be packaged with default configuration and then deployed with an application-prod.yml next to the artifact. Operators can change endpoints or output directories without rebuilding the JAR.

If both application.properties and application.yml exist in the same location, Spring Boot prefers application.properties. To avoid surprises, choose one primary format for the entire application instead of maintaining two equivalent files.

## 7. Environment Variables and Relaxed Binding

Property names in files usually use lowercase and kebab-case:

~~~yaml
support:
  backend:
    base-url: https://api.example.internal
    connect-timeout: 2s
  cli:
    output-directory: /var/lib/support-cli/reports
    max-export-rows: 2000
~~~

When mapping to environment variables, Spring Boot applies relaxed binding. Basic rules:

- Convert the name to uppercase.
- Replace dots with underscores.
- Remove hyphens.
- For list indices, use numbers enclosed between underscores.

| Property | Environment variable |
|---|---|
| support.backend.base-url | SUPPORT_BACKEND_BASEURL |
| support.backend.connect-timeout | SUPPORT_BACKEND_CONNECTTIMEOUT |
| support.cli.output-directory | SUPPORT_CLI_OUTPUTDIRECTORY |
| support.cli.max-export-rows | SUPPORT_CLI_MAXEXPORTROWS |
| spring.profiles.active | SPRING_PROFILES_ACTIVE |
| spring.shell.interactive.enabled | SPRING_SHELL_INTERACTIVE_ENABLED |

Do not keep hyphens in environment variable names. For example, SUPPORT_BACKEND_BASE_URL is not the canonical form specified by relaxed binding for support.backend.base-url; the exact converted form is SUPPORT_BACKEND_BASEURL.

For lists:

~~~yaml
support:
  allowed-environments:
    - dev
    - staging
    - prod
~~~

The corresponding environment variables can use the form:

~~~text
SUPPORT_ALLOWEDENVIRONMENTS_0=dev
SUPPORT_ALLOWEDENVIRONMENTS_1=staging
SUPPORT_ALLOWEDENVIRONMENTS_2=prod
~~~

When binding environment variables into a Map, variable names are converted to lowercase; this can affect Map keys. If keys need case sensitivity or contain hyphens, double-check binding rules and consider a different configuration source.

Documentation: [Binding From Environment Variables](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.relaxed-binding.environment-variables).

## 8. Example of Overriding Configuration Across Multiple Sources

Suppose application.yml has:

~~~yaml
support:
  backend:
    base-url: http://localhost:8081
  cli:
    max-export-rows: 500
~~~

application-prod.yml has:

~~~yaml
support:
  backend:
    base-url: https://api.example.internal
  cli:
    max-export-rows: 2000
~~~

Environment variable:

~~~bash
SUPPORT_CLI_MAXEXPORTROWS=3000
~~~

JVM property:

~~~bash
-Dsupport.cli.max-export-rows=4000
~~~

Spring Boot command-line property:

~~~text
--support.cli.max-export-rows=5000
~~~

If all are supplied together and property names resolve properly, the final value of max-export-rows is 5000. The base-url property is not overridden by sources that only declare max-export-rows, so it remains https://api.example.internal from the prod profile.

| Source | max-export-rows |
|---|---:|
| application.yml in JAR | 500 |
| application-prod.yml | 2000 |
| Environment variable | 3000 |
| JVM system property | 4000 |
| Spring Boot command-line property | 5000 |
| **Final value** | **5000** |

Avoid creating too many override layers for the same property. Use files for default configuration, profiles for environment differences, environment variables for deployments, and command-line properties for intentional one-off runs.

## 9. Using SPRING_APPLICATION_JSON

When property names are complex or you need to pass multiple values at once, Spring Boot supports JSON via spring.application.json or SPRING_APPLICATION_JSON.

Linux/macOS:

~~~bash
SPRING_APPLICATION_JSON='{"support":{"backend":{"base-url":"https://api.example.internal"},"cli":{"max-export-rows":2500}}}' java -jar support-cli.jar
~~~

PowerShell:

~~~powershell
$env:SPRING_APPLICATION_JSON = '{"support":{"backend":{"base-url":"https://api.example.internal"},"cli":{"max-export-rows":2500}}}'
java -jar support-cli.jar
~~~

The JSON is parsed and added to Environment. JSON can also be supplied via a JVM system property or command-line property per Spring Boot's mechanism.

One notable quirk: null values in JSON are added to the PropertySource but treated as missing values during resolution. Therefore, null cannot be used to clear or override a value already present in a lower-precedence source.

Do not place secrets directly on the command line if the OS, process monitors, or operational tools could log command lines. Use a secret store or the deployment platform's secret-provisioning mechanism.

## 10. Locating External Configuration Files

Spring Boot has three properties commonly used to control the location and name of configuration files:

| Property | Effect |
|---|---|
| spring.config.name | Replaces the application basename with another name |
| spring.config.location | Specifies search locations and replaces default locations |
| spring.config.additional-location | Adds locations in addition to default locations |

### 10.1. Renaming Configuration Files

If you want to use support-cli.yml instead of application.yml:

~~~bash
SPRING_CONFIG_NAME=support-cli java -jar support-cli.jar
~~~

Spring Boot will look for files matching basename support-cli and profile variants.

### 10.2. Replacing Default Search Locations

~~~bash
java -Dspring.config.location=file:/etc/support-cli/ -jar support-cli.jar
~~~

spring.config.location replaces the default locations. If specifying a directory, the value should end with a slash so Spring Boot appends config filenames to that location.

When using this property, ensure required default files are placed in the new location or imported. Otherwise, the application may no longer load expected configuration from the classpath.

### 10.3. Adding Extra External Locations

~~~bash
java -Dspring.config.additional-location=optional:file:/etc/support-cli/ -jar support-cli.jar
~~~

additional-location preserves default locations and adds new ones. Values from added locations can override values loaded from default locations.

### 10.4. Optional Locations

The optional: prefix lets the application continue starting when the file does not exist:

~~~bash
java -Dspring.config.additional-location=optional:file:/etc/support-cli/ -jar support-cli.jar
~~~

Only use optional when the file is genuinely non-mandatory. If the configuration contains data needed to connect to production, letting a missing file silently fall back to defaults can cause hard-to-detect errors. For required configuration, let the application fail fast when the file is missing.

spring.config.name, spring.config.location, and spring.config.additional-location are processed very early during application startup. Therefore, provide them via environment variables, JVM system properties, or startup arguments before Config Data is loaded; do not place them inside a file that they themselves determine how to locate.

## 11. Importing Configuration Files

You can declare additional files directly in application.yml using spring.config.import:

~~~yaml
spring:
  config:
    import:
      - optional:file:./config/cli-overrides.yml
      - optional:file:./config/backend.yml
~~~

Spring Boot loads imported files and allows values in imported files to override values in the document that declared the import. If there are multiple imports, the import order affects the final value; imports processed later can override earlier imports.

Imports can use classpath, file, or location types supported by the Config Data API. Examples:

~~~yaml
spring:
  config:
    import:
      - optional:classpath:/defaults/cli.yml
      - optional:file:./config/local.yml
~~~

Do not declare the same file through multiple paths without a clear reason. Properties files are loaded only once, but complex import setups can make it hard for operators to predict where values come from.

## 12. Keeping Secrets Out of Packaged Configuration Files

Do not commit database passwords, API tokens, private keys, or client secrets into application-prod.yml. A JAR can be downloaded, copied, extracted, or inspected by many people; secrets packaged inside are no longer secret.

A simple approach is providing secrets via environment variables:

~~~bash
SUPPORT_BACKEND_API_TOKEN=... java -jar support-cli.jar
~~~

Configuration files can reference environment variables:

~~~yaml
support:
  backend:
    api-token: ${SUPPORT_BACKEND_API_TOKEN}
~~~

You can set a default value for development environments:

~~~yaml
support:
  backend:
    api-token: ${SUPPORT_BACKEND_API_TOKEN:}
~~~

For required secrets in production, do not use an empty default and continue running. Validate configuration at startup so the application fails clearly if a secret is missing.

### 12.1. Configuration Trees

Spring Boot supports config trees to read configuration from a directory tree, often well suited for secrets mounted by containers or deployment platforms.

Example structure:

~~~text
/run/secrets/
  support.backend.api-token
  support.backend.client-secret
~~~

Import:

~~~yaml
spring:
  config:
    import: configtree:/run/secrets/
~~~

Filenames are used as property names and file contents become property values. This lets secrets be mounted as files without writing them into application.yml.

Never log secret contents when debugging configuration. Control read permissions on the secrets directory and never display sensitive values in help, command output, or exceptions.

## 13. Binding Structured Configuration with ConfigurationProperties

For a related group of properties, use @ConfigurationProperties rather than scattering many @Value annotations across commands and services.

Example:

~~~java
package com.example.support.config;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.net.URI;
import java.nio.file.Path;
import java.time.Duration;

@Validated
@ConfigurationProperties(prefix = "support")
public record SupportProperties(
        @NotBlank String environmentName,
        @Valid Backend backend,
        @Valid Cli cli) {

    public record Backend(
            URI baseUrl,
            Duration connectTimeout,
            Duration readTimeout,
            String apiToken) {
    }

    public record Cli(
            Path outputDirectory,
            @Min(1) @Max(100000) int maxExportRows) {
    }
}
~~~

Register configuration properties using scanning:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class SupportCliApplication {
    public static void main(String[] args) {
        SpringApplication.run(SupportCliApplication.class, args);
    }
}
~~~

If not using scanning, register via @EnableConfigurationProperties(SupportProperties.class) on a configuration class.

Inject the bean into a service:

~~~java
@Service
public class ReportExportService {

    private final SupportProperties properties;

    public ReportExportService(SupportProperties properties) {
        this.properties = properties;
    }

    public Path outputPath(String fileName) {
        return properties.cli().outputDirectory().resolve(fileName);
    }
}
~~~

When using Jakarta Bean Validation, include the appropriate validation dependency, such as spring-boot-starter-validation. Constraints like @NotBlank, @Min, and @Max help the application reject invalid configuration at startup.

Do not use bound configuration while skipping validation for dangerous operations. For instance, max-export-rows set to 0 or output-directory pointing to a disallowed location can make commands behave improperly.

## 14. Using @Value When Only a Single Value Is Needed

@Value is suitable for a single simple property:

~~~java
@Component
public class CliBanner {

    private final String environmentName;

    public CliBanner(
            @Value("${support.cli.environment-name:local}") String environmentName) {
        this.environmentName = environmentName;
    }
}
~~~

Placeholders can provide a default value after a colon. The example above uses local if the property does not exist.

For configuration groups with multiple properties, nested objects, lists, or validation, @ConfigurationProperties is usually easier to manage and test.

Note: default values on fields or constructors of a configuration object do not necessarily appear as properties in Environment. If other code calls Environment.getProperty(), understand that defaults in object binding and properties actually present in Environment are two different things.

## 15. Placeholders and Cross-Property References

One property can reference another property:

~~~yaml
support:
  backend:
    host: api.example.internal
    base-url: https://${support.backend.host}
  cli:
    output-directory: ${SUPPORT_OUTPUT_DIR:./reports}
~~~

In this example:

- base-url is built from host.
- output-directory is taken from SUPPORT_OUTPUT_DIR if present, otherwise ./reports.

Placeholders can reference environment variables and other properties. When using default values, pick values that are safe for the runtime environment.

Do not create circular references between properties. Avoid overly complex chains of placeholders that make it hard for operators to understand where the final value comes from.

## 16. Collections and Merge Rules

When the same composite property is declared in multiple sources, merge behavior depends on the data type.

**List:** values from a higher-precedence source replace the entire list from lower-precedence sources rather than appending elements.

Example application.yml:

~~~yaml
support:
  allowed-environments:
    - dev
    - staging
    - prod
~~~

application-prod.yml:

~~~yaml
support:
  allowed-environments:
    - prod
~~~

When the prod profile is active, the list contains only prod.

**Map:** entries with different keys can be combined across multiple sources; if the same key appears in multiple places, the value in the higher-precedence source wins.

This is especially important for permission settings or environment lists. Never assume a list declared in a profile file merely appends elements. If merging is needed, use a map with explicit keys or implement custom merge logic in code.

## 17. Diagnosing Applied Properties

When a command connects to the wrong endpoint or uses an unexpected export limit, the first step is determining the effective value and which source provided it.

In code, you can read via Environment:

~~~java
@Component
public class ConfigurationDiagnostics {

    private final Environment environment;

    public ConfigurationDiagnostics(Environment environment) {
        this.environment = environment;
    }

    public String currentBackendUrl() {
        return environment.getProperty("support.backend.base-url");
    }
}
~~~

Spring Boot Actuator provides endpoints to aid diagnostics:

- env: view Environment and PropertySources.
- configprops: view beans bound via ConfigurationProperties.

These endpoints can expose property names, configuration values, or sensitive metadata. Enable them only in needed environments, protect them with authentication/authorization, and use appropriate sanitization. Do not expose env or configprops endpoints publicly to all CLI users.

In CLI applications without a web server, you can create an internal diagnostics command to display selected allowed properties, while masking tokens, passwords, private keys, and other secrets.

A useful diagnostic table:

| Symptom | Sources to Check |
|---|---|
| Wrong profile | SPRING_PROFILES_ACTIVE, JVM properties, startup arguments |
| Endpoint differs from YAML file | Environment variables, JVM properties, command-line properties |
| External file not loaded | Working directory, spring.config.location/additional-location |
| Imported file missing | spring.config.import and the optional prefix |
| List missing elements | List replacement rule across sources |
| Configuration bean has no values | Prefix, relaxed binding, configuration properties scan/enable |
| Application uses default value | Wrong property name, source not loaded, or placeholder default |

## 18. Profiles Are Not an Authorization Mechanism

Profiles help select configuration or beans per environment. They do not authenticate users and do not replace authorization.

For example, an admin profile might register administrative commands, but a user is not authorized to run a command merely because the process started with the admin profile. If a feature must be restricted by identity, the service must verify the actor's permissions at execution time.

Similarly:

- Do not place secrets directly in application-prod.yml assuming only the prod profile can read them.
- Do not use a dev profile to disable all security checks in shared code.
- Do not treat a profile name as trustworthy proof of the environment.
- Do not let end users freely choose profiles that enable destructive commands without authorization.

Profiles are a deployment-controlled configuration choice. Authorization is a resource-protection policy enforced by the application.

## 19. A Sample Deployment Configuration for Spring Shell

Suppose the application supports commands:

~~~text
report export --format csv --output reports/daily.csv
backend status
customer search --limit 100
~~~

application.yml:

~~~yaml
spring:
  application:
    name: support-cli

support:
  cli:
    environment-name: local
    output-directory: ./reports
    max-export-rows: 500
  backend:
    base-url: http://localhost:8081
    connect-timeout: 3s
    read-timeout: 10s
~~~

application-staging.yml:

~~~yaml
support:
  cli:
    environment-name: staging
    output-directory: /var/lib/support-cli/staging-reports
    max-export-rows: 1500
  backend:
    base-url: https://staging-api.example.internal
~~~

Launching on Linux:

~~~bash
SPRING_PROFILES_ACTIVE=staging \
SUPPORT_CLI_MAXEXPORTROWS=2500 \
java -jar support-cli.jar
~~~

In this example, the staging profile provides the endpoint and output directory. The environment variable overrides max-export-rows to 2500.

If you need a one-off override using a JVM system property:

~~~bash
SPRING_PROFILES_ACTIVE=staging \
java -Dsupport.cli.max-export-rows=3000 -jar support-cli.jar
~~~

JVM properties have higher precedence than environment variables in Spring Boot's order, so the final value is 3000.

With Windows PowerShell:

~~~powershell
$env:SPRING_PROFILES_ACTIVE = 'staging'
$env:SUPPORT_CLI_MAXEXPORTROWS = '2500'
java -Dsupport.cli.max-export-rows=3000 -jar .\support-cli.jar
~~~

Check the working directory if output-directory is a relative path. The value ./reports resolves relative to the process's working directory, not automatically to the directory containing the JAR.

## 20. Testing Profiles and Configuration Source Precedence

Configuration tests should verify both bound values and command/service behavior.

Some approaches:

- Use @ActiveProfiles("test") to activate the test profile.
- Use properties on @SpringBootTest to override properties for a test.
- Use @DynamicPropertySource when supplying dynamic dependency URLs or ports.
- Use ApplicationContextRunner for small configuration tests when suitable for the auto-configuration type.

Example:

~~~java
@SpringBootTest(properties = {
        "support.cli.environment-name=test",
        "support.cli.max-export-rows=25"
})
class SupportPropertiesTests {

    @Autowired
    SupportProperties properties;

    @Test
    void bindsTestProperties() {
        assertThat(properties.environmentName()).isEqualTo("test");
        assertThat(properties.cli().maxExportRows()).isEqualTo(25);
    }
}
~~~

For tests verifying precedence, define the same property in multiple sources and verify that the higher-precedence source wins. Do not test only a single standalone YAML file if deployment behavior relies on environment variables or JVM properties.

Suggested test matrix:

| Scenario | Configuration | Expected Result |
|---|---|---|
| No active profile | application.yml | Uses shared/default configuration |
| Active dev | application-dev.yml | dev values override shared configuration |
| Active prod | application-prod.yml | prod values override shared configuration |
| Env variable present | Env overrides Config Data | Env value is bound |
| JVM property present | JVM property overrides env | JVM value is bound |
| Boot command-line property present | Command-line property overrides lower sources | CLI property wins |
| External profile-specific file present | External profile file overrides file in JAR | External file value is used |
| Required imported file missing | No optional prefix | Startup fails |
| Optional imported file missing | Has optional prefix | Application continues if other config is valid |
| List declared in multiple sources | Higher-precedence source has list | Entire lower list is replaced |

Never put real secrets in test fixtures. Use dummy tokens and check that logs/output do not accidentally print sensitive values.

## 21. Common Mistakes

### Modified application-prod.yml but values did not change

Check environment variables, JVM system properties, SPRING_APPLICATION_JSON, and command-line properties. Higher-precedence sources may be overriding the profile file.

### prod profile is not activated

Check SPRING_PROFILES_ACTIVE, -Dspring.profiles.active, and verify -D is placed before -jar. Check whether the profile is being replaced by a higher-precedence source.

### Placing spring.profiles.active inside application-prod.yml

This is an invalid location for profile-activation properties. Place active profiles in profile-independent configuration documents or external sources like environment/system properties.

### Using spring.config.location and losing default configuration

location replaces default search locations. If you only want to add external files, use additional-location.

### External file is not loaded

Check the working directory, file: URL, trailing slash when specifying a directory, file read permissions, and filename. For optional files, use optional: intentionally.

### Environment variable fails to bind

Check the variable name against relaxed binding rules: uppercase, dots replaced with underscores, hyphens removed, and proper indices for lists. Check the ConfigurationProperties prefix.

### List in profile ends up with only one element

This is list override behavior, not a parser bug. Lists from higher-precedence sources replace the entire lower list.

### @ConfigurationProperties bean is not created

Check @ConfigurationPropertiesScan or @EnableConfigurationProperties, prefix, package scanning, and the validation dependency if using constraints.

### Default value in record does not appear when calling Environment.getProperty

Object binding defaults are not necessarily real properties in Environment. If you need to query Environment, declare default properties in a configuration source or placeholder.

### Secrets appear in diagnostics logs

Mask or sanitize sensitive values, restrict access to env/configprops endpoints, and do not print entire ConfigurationProperties objects in diagnostics commands.

## 22. Configuration and Operations Checklist

- [ ] Shared values live in application.yml or application.properties.
- [ ] Each environment overrides only values that truly differ.
- [ ] Profiles are activated explicitly via the deployment environment.
- [ ] Default profile does not point to production unintentionally.
- [ ] spring.profiles.active/include/group are placed in profile-independent documents.
- [ ] PropertySource and Config Data precedence order is understood.
- [ ] Environment variables have been verified against relaxed binding rules.
- [ ] JVM system properties are placed before -jar.
- [ ] Startup properties are separated from Spring Shell command arguments.
- [ ] Use additional-location to add files, location to replace default locations.
- [ ] Only use optional: for files that are genuinely optional.
- [ ] Secrets are never committed or packaged inside the JAR.
- [ ] ConfigurationProperties have appropriate data types and validation.
- [ ] Profiles are not used as an authorization mechanism.
- [ ] Diagnostics never reveal passwords, tokens, or private keys.
- [ ] Tests exist for profiles, environment variables, system properties, and precedence.

## 23. Self-Check

**Question 1.** Where does Spring Shell obtain profile and environment variable configuration in a Spring Boot application?

**Suggested Answer:** From Spring Environment and Spring Boot's externalized configuration mechanism; commands and services both read the resolved properties.

**Question 2.** Can application-prod.yml override application.yml?

**Suggested Answer:** Yes. When the prod profile is active, the profile-specific file is loaded and overrides matching values in the shared file.

**Question 3.** In Spring Boot's standard precedence order, which has higher precedence: environment variables or JVM system properties?

**Suggested Answer:** JVM system properties have higher precedence than environment variables.

**Question 4.** Which environment variable corresponds to spring.shell.interactive.enabled?

**Suggested Answer:** SPRING_SHELL_INTERACTIVE_ENABLED.

**Question 5.** What is the difference between spring.config.location and spring.config.additional-location?

**Suggested Answer:** location replaces default search locations; additional-location adds locations in addition to default locations.

**Question 6.** Can spring.profiles.active be placed in application-prod.yml?

**Suggested Answer:** No. Active profile properties must be declared in profile-independent configuration documents or external sources such as environment/system properties.

**Question 7.** If a list is declared in both application.yml and application-prod.yml, do elements merge automatically?

**Suggested Answer:** No. A list from a higher-precedence source replaces the entire list from a lower-precedence source.

**Question 8.** Why does the prod profile not replace authorization?

**Suggested Answer:** Profiles only select configuration or beans. Services must still authenticate identity and check permissions on actions/resources at execution time.

## Conclusion

Profiles, environment variables, and configuration source precedence let a single Spring Shell application reuse the same code and artifact across multiple environments. Keep shared values in application.yml, override differences with application-{profile}.yml, and activate profiles from the deployment environment. When multiple sources declare a property, rely on Spring Boot's PropertySource order rather than guessing which source wins.

For structured configuration, use ConfigurationProperties and validation to catch invalid values at startup. Use environment variables or JVM properties for deployment settings, additional-location/import for external files, and config trees or secret managers for secrets. Finally, test both profiles and override precedence in an environment close to deployment. This organization keeps the CLI operating consistently and prevents unintended configuration values from altering command behavior.

## References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot — Properties and Configuration](https://docs.spring.io/spring-boot/how-to/properties-and-configuration.html)
- [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties)
- [Spring Framework — Environment Abstraction](https://docs.spring.io/spring-framework/reference/core/beans/environment.html)
