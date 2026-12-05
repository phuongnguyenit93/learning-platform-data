# Configuration Source Precedence with Config Data

Spring Boot can read configuration from multiple locations: an `application.yml` file inside the JAR, files outside the working directory, profile-specific files, imported files, environment variables, JVM properties, and command-line arguments. When the same key appears in multiple places, the application needs a rule to determine which value takes effect.

Since Spring Boot 2.4, Config Data has been the standard mechanism for loading configuration from files and imported sources. This mechanism defines how configuration locations are discovered, how profile-specific documents are combined, and how imported sources are ordered. Once Config Data is loaded, it becomes part of the `Environment`; higher-precedence sources such as environment variables, JVM properties, or command-line arguments can still override values from files.

This lesson focuses on Config Data precedence and how to interpret the effective result when multiple sources declare the same key. This is the foundation for configuring Spring Cloud Config Client, profiles, and externalized configuration in a predictable way.

## Learning Objectives

After this lesson, you can:

- Explain Config Data and its role during Spring Boot startup.
- Distinguish configuration packaged on the classpath from externalized configuration.
- Predict the outcome when both `application.yml` and profile-specific files are present.
- Understand how `spring.config.import` affects precedence order.
- Distinguish between `spring.config.location` and `spring.config.additional-location`.
- Use location groups to control the processing order of profile-specific files.
- Compare Config Data with environment variables, JVM properties, and command-line arguments.
- Diagnose overridden values using `Environment` and the `PropertySource` list.

## 1. What Is Config Data?

Config Data is the mechanism Spring Boot uses to locate, read, and combine configuration before finishing `ApplicationContext` creation. Common configuration sources include:

- `application.properties` or `application.yml`.
- Profile-specific files such as `application-prod.yml`.
- Classpath or filesystem locations.
- Files specified via `spring.config.import`.
- External sources integrated via Config Data, such as Spring Cloud Config Server or a config tree.

Config Data is not a new file syntax. It is a configuration loading pipeline with rules for search locations, profiles, imports, and precedence. Once loaded, values can be read via `Environment`, `@Value`, or bound to `@ConfigurationProperties`.

```text
Config Data locations
  classpath:/application.yml
  classpath:/config/application.yml
  file:./application.yml
  file:./config/application.yml
  application-prod.yml
  spring.config.import
          |
          v
    Config Data processing
          |
          v
   Environment / PropertySources
          |
          v
     Bean configuration
```

Config Data is processed early so that properties critical to startup are known before most beans are created. This is why certain properties that control configuration loading must be placed in an early source rather than inside a regular bean.

## 2. General Rule: Later-Processed Sources Can Override Earlier Ones

When the same key appears in multiple configuration sources, the source with higher precedence supplies the value that gets used. In the Config Data chain, locations and documents are processed in order; a source with higher precedence can override a value from a source with lower precedence.

For example, the application has a default configuration:

```yaml
# application.yml
catalog:
  search:
    base-url: http://localhost:9080
    timeout: 3s
```

And a production configuration:

```yaml
# application-prod.yml
catalog:
  search:
    base-url: https://search.prod.internal
```

When the `prod` profile is active, `catalog.search.base-url` receives the production value. The key `catalog.search.timeout` is not declared in the profile file, so it continues to use the value `3s` from the shared configuration.

Spring does not concatenate strings or combine values for the same key. It selects the value from the highest-precedence source that declares that key. Non-overlapping keys can still be picked up from lower-precedence sources.

## 3. Default Configuration Locations

Without customizing search properties, Spring Boot looks for Config Data in default locations across both the classpath and the filesystem. Common locations are evaluated in order from lowest to highest precedence as follows:

| Order | Location | Example |
|---|---|---|
| 1 | Classpath root | `classpath:/application.yml` |
| 2 | `config` directory on the classpath | `classpath:/config/application.yml` |
| 3 | Current working directory | `file:./application.yml` |
| 4 | External `config` directory | `file:./config/application.yml` |
| 5 | Direct subdirectories of the external `config` directory | `file:./config/*/application.yml` |

Locations outside the application can override configuration packaged inside the JAR. This is a common deployment pattern: build a single artifact, then provide environment-specific configuration files without rebuilding.

Example deployment structure:

```text
deployment/
├── catalog-service.jar
└── config/
    └── application.yml
```

If the JAR contains `application.yml` with `catalog.search.timeout: 3s`, while `./config/application.yml` declares `catalog.search.timeout: 5s`, the value from the external file takes precedence because filesystem locations are processed later in the default order.

External configuration files are well suited for endpoints, timeouts, log levels, and values that vary by environment. Secrets such as passwords or tokens should be supplied from a secret store or protected source rather than committed to a deployment directory.

## 4. Shared Configuration and Profile-Specific Configuration

Spring Boot supports the naming conventions `application-{profile}.properties` and `application-{profile}.yml`. A profile-specific file is only loaded when its corresponding profile is active.

For example:

```text
application.yml
application-local.yml
application-test.yml
application-prod.yml
```

The `application.yml` file provides shared values. The `application-prod.yml` file adds or overrides values for the `prod` profile.

```yaml
# application.yml
catalog:
  search:
    base-url: http://localhost:9080
    timeout: 3s
    retry-count: 2
```

```yaml
# application-prod.yml
catalog:
  search:
    base-url: https://search.prod.internal
    timeout: 2s
```

With `SPRING_PROFILES_ACTIVE=prod`, the result is:

| Key | Effective Value | Source |
|---|---|---|
| `catalog.search.base-url` | `https://search.prod.internal` | `application-prod.yml` |
| `catalog.search.timeout` | `2s` | `application-prod.yml` |
| `catalog.search.retry-count` | `2` | `application.yml` |

Profile-specific documents have higher precedence than their corresponding profile-unspecific documents within the same Config Data process. Therefore, you can keep shared defaults in one file and only declare differences per profile.

### When Multiple Profiles Are Active Together

Multiple profiles can be activated as a comma-separated list:

```bash
SPRING_PROFILES_ACTIVE=prod,observability java -jar catalog-service.jar
```

When multiple profiles provide the same key, the profile processed later can override the profile processed earlier. For example, if `application-prod.yml` sets the log level to `INFO` and `application-observability.yml` sets it to `DEBUG`, the `observability` profile listed later can determine the final value of that key.

Profile ordering is therefore part of your deployment configuration. Avoid having multiple profiles override the same key unintentionally; when necessary, verify with the actual `Environment` instead of inferring from profile names.

## 5. Multiple Documents in One YAML File

A single YAML file can contain multiple documents separated by `---`. Use `spring.config.activate.on-profile` to specify which document applies:

```yaml
# application.yml
catalog:
  search:
    timeout: 3s
    retry-count: 2

---
spring:
  config:
    activate:
      on-profile: prod

catalog:
  search:
    timeout: 2s
```

The first document is not bound to a profile and is always evaluated. The second document only applies when the `prod` profile is active. The result is equivalent to putting shared configuration in `application.yml` and specific configuration in `application-prod.yml`.

Do not declare `spring.profiles.active`, `spring.profiles.default`, `spring.profiles.include`, or `spring.profiles.group` inside a profile-specific document or a document activated via `on-profile`. These properties determine which profiles are active and must reside in a profile-unspecific document.

## 6. Importing a Config Data Source

`spring.config.import` lets you add a configuration source to the Config Data process. For example, importing an external properties file:

```yaml
spring:
  config:
    import: "optional:file:./config/extra.properties"
```

The `optional:` prefix allows the application to continue if the imported source does not exist or cannot be loaded according to the loader's supported conditions. If `optional:` is omitted, the source is required and a loading failure can prevent the application from starting.

An important point about precedence: imported data has higher precedence than the document that declares `spring.config.import`. Therefore, if both declare `catalog.search.timeout`, the value in the imported source overrides the value in the document containing the import statement.

For example:

```yaml
# application.yml
spring:
  config:
    import: "file:./config/extra.yml"

catalog:
  search:
    timeout: 3s
```

```yaml
# ./config/extra.yml
catalog:
  search:
    timeout: 5s
```

The result is `catalog.search.timeout=5s`, because the imported `extra.yml` source has higher precedence than the document declaring the import.

### Multiple Imported Sources

A document can import multiple sources:

```yaml
spring:
  config:
    import:
      - "optional:file:./config/base.yml"
      - "optional:file:./config/override.yml"
```

The import order in the document is preserved as Config Data processes the sources. When multiple imported sources declare the same key, check the actual property source order and test the final value for your Spring Boot version. Avoid relying on confusing import lists or repeatedly declaring the same key unless necessary.

Spring Boot only imports a source once if the same location is declared multiple times. If a source has profile-specific variants, Config Data can locate and load variants matching the active profiles according to the loader's rules.

## 7. Importing Spring Cloud Config Server

Spring Cloud Config Client integrates with Config Data using the `configserver:` location. For example:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "configserver:http://config-server:8888"
```

The client requests remote configuration by application name, profile, and label. Sources from Config Server are inserted into the application's Config Data chain. Data imported from Config Server has higher precedence than the document declaring the import per Config Data rules; sources outside Config Data such as environment variables and command-line arguments can still override them according to Spring Boot's overall precedence order.

If Config Server is not required locally, you can use:

```yaml
spring:
  config:
    import: "optional:configserver:http://localhost:8888"
```

In production, if the application cannot function properly without remote configuration, use a mandatory import and design appropriate readiness/startup handling. `optional:` does not change precedence order; it changes how the application behaves when the source cannot be loaded.

### Local and Remote Sources Declaring the Same Key

When both Config Server and a local file contain `catalog.search.base-url`, the result depends on how the import is configured and the Config Data order. With an import declared in `application.yml`, the value from Config Server can override the value in that document. If you need another local source to override the remote one, place that source at a higher-precedence position in Config Data or supply the value via environment variables/CLI.

Do not assume that every value from Config Server always beats every other source. Inspect the client's `PropertySource` list to see the actual order, especially when the application also uses external files, multiple imports, or legacy bootstrap configuration.

## 8. spring.config.location and spring.config.additional-location

These two properties control where Spring Boot looks for Config Data:

| Property | Behavior |
|---|---|
| `spring.config.location` | Replaces the default search locations with the specified locations. |
| `spring.config.additional-location` | Adds new locations alongside the default locations. |

Example replacing the default locations:

```bash
java -jar catalog-service.jar \
  --spring.config.location=file:./deployment-config/
```

The application searches for configuration in the specified location. Default locations are no longer used automatically unless explicitly re-declared.

Example adding locations:

```bash
java -jar catalog-service.jar \
  --spring.config.additional-location=optional:file:./deployment-config/
```

The application still searches the default locations and adds the `deployment-config` directory. Values in additional locations are processed with higher precedence than the corresponding default locations, so they can override packaged configuration.

These properties must be provided early enough to influence the Config Data process, such as via environment variables, JVM properties, or command-line arguments. Do not declare them inside the very files whose search locations they are meant to determine.

## 9. Location Groups: Commas and Semicolons

When specifying multiple locations, the separator carries meaning:

- A comma `,` separates location groups; groups are processed in order.
- A semicolon `;` places multiple locations in the same group, giving them the same precedence level when processing profile-specific documents.

For example:

```bash
--spring.config.location=classpath:/cfg/,file:./cfg/
```

The two locations belong to two separate groups. When processing multiple profiles, a profile-specific file in the later group can override a profile-specific file in the earlier group.

Compare with:

```bash
--spring.config.location=classpath:/cfg/;file:./cfg/
```

The two locations are in the same group. This grouping is useful when you want profile-specific files across multiple locations to be evaluated at the same level before moving on to the next group.

The difference matters when the application activates multiple profiles. If you need a clear order between shared configuration, profile-specific configuration, and external overrides, use location groups intentionally and verify the actual result.

## 10. Config Data Order Within the Overall PropertySource Hierarchy

Config Data is only one part of Spring Boot's overall configuration precedence order. Common sources, ordered from lowest to highest precedence, include:

| Relative Level | Source | Example |
|---|---|---|
| Low | Application default properties | `SpringApplication.setDefaultProperties(...)` |
| | `@PropertySource` | Files declared on a Spring configuration class |
| | Config Data | `application.yml`, profile-specific files, imports, and Config Server |
| | Random values | `RandomValuePropertySource` |
| | OS environment variables | `CATALOG_SEARCH_TIMEOUT` |
| | JVM system properties | `-Dcatalog.search.timeout=7s` |
| | JNDI, ServletContext, or ServletConfig | Parameters provided by the container in web applications |
| | `SPRING_APPLICATION_JSON` | JSON passed via an environment variable or JVM property |
| High | Spring Boot command-line arguments | `--catalog.search.timeout=9s` |
| | Test property sources | `@DynamicPropertySource`, `@TestPropertySource`, `@SpringBootTest` properties |

The full order may include additional sources depending on the runtime environment, tests, and DevTools. The table above focuses on common sources to illustrate that environment variables and CLI arguments can override Config Data.

For example:

```yaml
# application.yml
catalog:
  search:
    timeout: 3s
```

```bash
CATALOG_SEARCH_TIMEOUT=5s java -jar catalog-service.jar \
  --catalog.search.timeout=9s
```

The effective value is `9s` because command-line arguments have higher precedence than environment variables, and both have higher precedence than Config Data. This is useful for intentional overrides, but can also make troubleshooting harder if a pipeline accidentally passes stale arguments.

## 11. Profile-Control Properties Must Be Declared in the Right Place

Properties that control profile selection affect the Config Data loading process itself:

- `spring.profiles.active`: activated profiles.
- `spring.profiles.default`: default profile when no profile is active.
- `spring.profiles.include`: additional profiles to include.
- `spring.profiles.group`: groups multiple profiles under a single name.

They must be declared in a profile-unspecific document. Do not place `spring.profiles.active` in `application-prod.yml` or an `on-profile: prod` document, because Spring needs to know which profiles are active before deciding to load that document.

For example:

```yaml
# application.yml
spring:
  profiles:
    group:
      production:
        - prod
        - observability
```

When running `--spring.profiles.active=production`, Spring activates the group and its member profiles. Both `application-prod.yml` and `application-observability.yml` are evaluated according to profile-specific rules.

## 12. Diagnosing Overridden Values

When a bean receives an unexpected value, identify the exact key and inspect in sequence:

1. Confirm the active profiles using `Environment.getActiveProfiles()`.
2. Confirm which Config Data locations were loaded, including classpath, filesystem, and imports.
3. Check whether a profile-specific file overrides the shared file.
4. Check the order of location groups and imports.
5. Check environment variables, JVM properties, `SPRING_APPLICATION_JSON`, and command-line arguments.
6. Read the `PropertySource` list in precedence order and identify the first source containing the key.
7. If using Config Server, verify the application name, profile, label, and remote property sources.

You can read the final value through `Environment`:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.env.ConfigurableEnvironment;
import org.springframework.stereotype.Component;

@Component
public class SearchConfigurationReporter {
    private static final Logger log =
        LoggerFactory.getLogger(SearchConfigurationReporter.class);

    public SearchConfigurationReporter(ConfigurableEnvironment environment) {
        String timeout = environment.getProperty("catalog.search.timeout");
        log.info("catalog.search.timeout is configured: {}", timeout != null);

        environment.getPropertySources().forEach(source ->
            log.debug("Property source: {}", source.getName())
        );
    }
}
```

The example above only logs whether the key is configured to avoid exposing sensitive values. In a local test with non-sensitive data, you can read and verify the value directly.

Do not log the entire contents of every source. They may contain passwords, tokens, internal URLs, or encryption keys. If you enable Actuator's `env` endpoint for diagnostics, restrict access and configure sanitization for sensitive values.

## 13. Common Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| External file does not override JAR file | Misconfigured `spring.config.location` or path not loaded | Check the path, trailing `/` on directories, and use `additional-location` if you want to append. |
| Profile does not apply | Wrong profile name or not activated | Check `SPRING_PROFILES_ACTIVE` and the `application-{profile}.yml` filename. |
| Import fails to load | Missing loader, invalid URI, or required source unavailable | Check dependencies, URI scheme, and Config Data logs. |
| Imported value is unexpected | Misunderstood precedence between imported document and importing document | Inspect the property sources and import order. |
| CLI argument has no effect | Wrong argument syntax or passed to the JVM instead of the application | Use `--key=value` after `-jar` for Spring Boot arguments. |
| Client uses a different value than Config Server | Local file, env var, or CLI overrides remote | Inspect the final `Environment` on the client. |

When troubleshooting, change one factor at a time. Changing profiles, locations, imports, and environment variables simultaneously makes it hard to tell which change altered the outcome.

## 14. End-to-End Example: Same JAR for Local and Production

Suppose the JAR contains default configuration:

```yaml
# application.yml in JAR
catalog:
  search:
    base-url: http://localhost:9080
    timeout: 3s
```

The production deployment directory contains:

```yaml
# ./config/application-prod.yml
catalog:
  search:
    base-url: https://search.prod.internal
    timeout: 2s
```

Startup command:

```bash
SPRING_PROFILES_ACTIVE=prod java -jar catalog-service.jar
```

Spring Boot discovers packaged and external configuration, then applies the `prod` profile. The external and profile-specific file overrides the corresponding values in the JAR. If the deployment also passes:

```bash
--catalog.search.timeout=5s
```

then the final timeout is `5s`, because command-line arguments have higher precedence than Config Data.

This workflow lets you build an artifact once and deploy it across multiple environments. Environment differences are supplied via external configuration and profiles; temporary overrides can be passed via CLI or environment variables, though they should be managed carefully so they do not produce hard-to-reproduce configurations.

## 15. Key Takeaways

- Config Data is the mechanism Spring Boot uses to locate, read, and combine configuration before finishing ApplicationContext creation.
- External files can override configuration packaged in the JAR according to the default location order.
- Profile-specific files override corresponding values in profile-unspecific documents.
- Data imported via `spring.config.import` has higher precedence than the document declaring the import.
- `spring.config.location` replaces default locations; `spring.config.additional-location` adds locations.
- Commas create separate location groups; semicolons place multiple locations within the same group.
- Environment variables, JVM properties, and command-line arguments can override Config Data according to the overall PropertySource order.
- Inspect active profiles, locations, imports, and property sources whenever an effective value differs from expectations.

Understanding Config Data precedence helps you predict final values before deployment. When configuration is intentionally organized across shared files, profiles, imports, and external locations, the same Spring Boot application can run consistently across environments and remain easy to inspect when values are overridden.

## References

- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot – Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Cloud Config – Config Data Import](https://docs.spring.io/spring-cloud-config/reference/client.html)
