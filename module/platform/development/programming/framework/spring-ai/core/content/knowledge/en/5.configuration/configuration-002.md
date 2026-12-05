# Loading Configuration from application.yml, Environment Variables, and Launch Arguments

## Learning Objectives

After this lesson, you will be able to:

- Explain Spring Boot's externalized configuration mechanism and why configuration should be separated from source code.
- Declare Spring AI provider configuration in `application.yml`.
- Override configuration using profiles, environment variables, Java system properties, and command-line arguments.
- Understand the precedence order among configuration sources and how Spring Boot maps environment variable names.
- Load additional configuration, manage secrets, and diagnose the effective configuration values.

## 1. Why Is Externalized Configuration Needed?

Spring Boot applications typically run in multiple environments such as developer machines, testing, staging, and production. Each environment may use different endpoints, model names, timeouts, resource limits, and credentials. If these values are embedded directly in source code, changing environments may force modifying and repackaging the application, and secrets can easily be committed to the repository.

Spring Boot provides **externalized configuration**: the application reads values from multiple external sources and maps them into a unified property system. Application code can use a stable property name while the actual value varies by deployment environment.

With Spring AI, this allows services to call `ChatModel` or `ChatClient` without knowing whether the API key came from a configuration file, an environment variable, or a secret management system. The provider integration receives the corresponding properties to establish connections and model options.

## 2. Declaring Basic Configuration in application.yml

Spring Boot automatically looks for configuration files following standard conventions, most commonly `application.properties` and `application.yml`. YAML supports hierarchical structure, making it easier to read when there are multiple property groups.

For example, configuring the OpenAI provider for Spring AI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:example-model}
```

In this example:

- `spring.ai.openai.api-key` is the property holding the provider's authentication credential.
- `spring.ai.openai.chat.options.model` selects a model name supported by the provider.
- `${OPENAI_API_KEY}` resolves the value from the property named `OPENAI_API_KEY`.
- `${OPENAI_CHAT_MODEL:example-model}` uses the environment variable if present; otherwise it falls back to the illustrative default `example-model`.

Exact property names and structure depend on the provider and Spring AI version. This example is for the OpenAI integration; do not apply it verbatim to another provider. Check the documentation for the corresponding starter to confirm property names, model options, and endpoint configuration.

Never place real API keys in an `application.yml` committed to Git. Configuration files in the repository should only contain variable names, placeholders, or non-sensitive values.

## 3. Configuration Sources and Precedence Order

Spring Boot aggregates property sources into an `Environment`. When multiple sources declare the same property, the source with higher precedence determines the value used.

At a high level, for a typical Spring Boot application, the common precedence order from highest to lowest is:

1. Command-line arguments in the form `--property=value`.
2. Java system properties passed with `-Dproperty=value`.
3. Process environment variables.
4. Config data, including `application.yml`, profile-specific files, and imported configuration locations.
5. Other default configuration sources such as `@PropertySource` and default properties.

This is a simplified view covering commonly used deployment sources. Spring Boot also has other property sources depending on the application type, such as JNDI, servlet context, `SPRING_APPLICATION_JSON`, and test-specific sources. Detailed precedence can vary by version and environment; when facing hard-to-explain conflicts, consult the externalized configuration documentation for your exact Spring Boot version.

For example, the same property declared in a YAML file and an environment variable:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: model-from-file
```

```powershell
$env:SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL = "model-from-environment"
```

When starting the application in a process that receives this environment variable, the value from the environment variable overrides the value in config data. If you also pass `--spring.ai.openai.chat.options.model=model-from-command-line`, the command-line argument has higher precedence and will be selected.

Precedence lets you adjust the application without editing packaged configuration files. However, avoid defining the same property in multiple sources without a clear reason; duplicate configuration makes tracing the final value difficult.

## 4. Environment Variables and Relaxed Binding

Environment variables are convenient in containers, CI/CD systems, and deployment platforms. Spring Boot supports **relaxed binding**, allowing property names to be mapped according to specific rules instead of requiring every source to use the exact same spelling.

For environment variables mapped directly under Spring Boot's rules, the canonical name is converted by:

- Replacing dots `.` with underscores `_`.
- Removing hyphens `-`.
- Converting everything to uppercase.

Examples:

| Canonical Property | Corresponding Environment Variable |
| --- | --- |
| `spring.ai.openai.chat.options.model` | `SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL` |
| `spring.ai.openai.api-key` | `SPRING_AI_OPENAI_APIKEY` |
| `spring.profiles.active` | `SPRING_PROFILES_ACTIVE` |

The rule that removes hyphens can be surprising compared to the more natural spelling `API_KEY`. An easier approach that avoids memorizing transformed variable names is to define a dedicated variable such as `OPENAI_API_KEY` and reference it in YAML using `${OPENAI_API_KEY}`.

Example setting variables in PowerShell for the current process:

```powershell
$env:OPENAI_API_KEY = "<secret-from-secret-store>"
$env:OPENAI_CHAT_MODEL = "<model-name>"
```

On Linux or macOS, variables can be passed when running the command:

```bash
OPENAI_API_KEY='<secret-from-secret-store>' \
OPENAI_CHAT_MODEL='<model-name>' \
java -jar app.jar
```

Strings inside angle brackets are placeholders only; replace them with values supplied by a secure environment. Never place real values into documentation, shared terminal history, or logs.

Environment variables are typically inherited by child processes at launch time. If a variable is changed after the application has already started, do not assume the application's `Environment` updates automatically. For standard configurations, restart the application or use a dedicated refresh mechanism if your deployment architecture supports it.

## 5. Java System Properties and Command-Line Arguments

Beyond environment variables, properties can be overridden directly in the launch command.

**Java system properties** use the JVM `-D` option. This option must be placed before `-jar`:

```bash
java \
  -Dspring.ai.openai.chat.options.model=<model-name> \
  -jar app.jar
```

**Spring Boot command-line arguments** use the `--property=value` form after the JAR name:

```bash
java -jar app.jar \
  --spring.ai.openai.chat.options.model=<model-name>
```

Command-line arguments have higher precedence than Java system properties in the standard order. Both approaches are useful for testing or overriding a value for a single run. For stable environment configuration, manage settings through the deployment system so every launch is reproducible.

Do not pass real API keys directly on the command line when avoidable. Depending on the OS and operational setup, arguments may appear in shell history, process lists, or deployment system logs. Prefer a secret store, mounted secrets, or properly managed environment variables.

## 6. Splitting Configuration by Profile

**Profiles** allow enabling groups of beans and settings suited for a specific environment. Spring Boot supports profile-specific files such as `application-dev.yml`, `application-test.yml`, and `application-prod.yml`.

Example shared configuration in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:example-model}
```

In `application-dev.yml`, you can put non-sensitive values specific to the development environment:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          temperature: 0.2
```

Activate a profile via an environment variable:

```bash
SPRING_PROFILES_ACTIVE=dev java -jar app.jar
```

Or via a command-line argument:

```bash
java -jar app.jar --spring.profiles.active=dev
```

The profile-specific file is loaded alongside the common configuration file and can override matching properties. Higher-precedence sources, such as environment variables or command-line arguments, can still override values in the profile file.

Multiple profiles can be used, such as `dev,local`. When multiple profiles declare the same property, activation order and the Spring Boot version's processing rules determine the final value. Avoid creating many overlapping profiles if they make configuration hard to predict.

### Activating Configuration Within the Same YAML File

YAML supports multiple documents separated by `---`. A document can be tied to a profile:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          temperature: 0.1
---
spring:
  config:
    activate:
      on-profile: prod
  ai:
    openai:
      chat:
        options:
          temperature: 0.0
```

The second document applies only when the `prod` profile is active. Do not declare `spring.profiles.active` inside a document that is itself activated by a profile; select the profile from an external configuration source such as an environment variable or command-line argument.

## 7. Loading Configuration from Other Locations and Config Import

By default, Spring Boot searches for config data in standard locations such as the current directory and classpath. You can add or change search locations using `spring.config.*` properties.

- `spring.config.additional-location` adds configuration locations, and additional locations typically have higher precedence than default locations.
- `spring.config.location` specifies locations to use and can replace the default search locations.
- `spring.config.import` lets a configuration file import additional config data from another source.

Example adding an external configuration directory:

```bash
java -jar app.jar \
  --spring.config.additional-location=optional:file:./config/
```

The `optional:` prefix allows the application to continue starting if the specified location does not exist. Use it only when configuration at that location is truly optional. If the file contains essential configuration, omit `optional:` so missing configuration fails early.

Example importing a directory of secrets mounted as a config tree:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
```

Inside `/run/secrets/`, a filename can be `spring.ai.openai.api-key`; the file contents are mapped as the value of the corresponding property. This is useful when the deployment platform mounts secrets as files. File paths and read permissions must be properly configured in the runtime environment.

Distinguish `spring.config.location` from `spring.config.additional-location`: use `location` when you intentionally want to replace the default locations; use `additional-location` when you want to keep standard locations and add external sources. Properties controlling config data discovery are processed very early during startup, so pass them via environment variables, system properties, or the command line rather than placing them in a file the application does not yet know how to find.

## 8. Placeholders and Reusing Configuration Values

Placeholders `${...}` allow a property to reference a value from `Environment`. A default value can be specified with `${property:default}`.

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:example-model}
```

If `OPENAI_API_KEY` is missing and no default value is declared, the application may throw an unresolved placeholder error when the property is resolved or bound. For required secrets, this is usually the desired behavior: the application catches missing configuration instead of silently running with a fake value.

Only provide defaults for properties that have safe, sensible defaults. Never set a dummy string as a default API key to mask a missing secret error. Placeholders can be used to reuse a value across multiple properties, but avoid circular references or overly deep chains that are hard to trace.

## 9. Applying Configuration to Spring AI Core

After Spring Boot loads and merges property sources, Spring AI's auto-configuration reads properties for the selected provider to create integration beans. Services still work with abstractions like `ChatModel` or `ChatClient`; connection configuration is handled at the provider layer.

Example service using a configured `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .system("Answer concisely, and clearly state when there is insufficient information.")
                .user(question)
                .call()
                .content();
    }
}
```

The service does not read the API key or endpoint name directly. When the environment changes, Spring Boot loads the corresponding values and the provider integration uses that configuration. This is why connection configuration belongs at the application and deployment layer, while services focus on business logic.

If the application uses multiple providers or multiple `ChatModel` instances, organize properties and beans clearly for each integration. Avoid letting two different configurations inadvertently overwrite the same provider property. For each model, explicitly define its credentials, endpoint, model name, and dedicated options.

## 10. Protecting Secrets and Controlling Configuration

API keys, access tokens, and passwords are sensitive data. Apply the following principles:

- Never commit real secrets to `application.yml`, `.env` files, or source code.
- Use the platform's secret manager, managed environment variables, or mounted secret files.
- Grant least-privilege permissions to credentials and separate credentials by environment where appropriate.
- Never write API keys or the entire `Environment` to logs.
- Restrict access to management endpoints such as Actuator `env` and `configprops`; these endpoints can expose property names or sensitive configuration info even when values are masked.
- Rotate credentials if compromise is suspected and update the deployment environment's secret source.

Environment variables can also leak through process management tools, CI logs, or pipeline configurations if operated carelessly. Moving secrets from YAML to environment variables does not automatically solve the entire security problem; you must protect both the storage location and the delivery path to the process.

## 11. Diagnosing Effective Configuration Values

When the application uses the wrong model or connects to an unexpected endpoint, check in this order:

1. Identify the canonical property the provider actually reads, such as `spring.ai.openai.chat.options.model`.
2. List all sources declaring that property: common file, profile file, environment variables, system properties, or command line.
3. Determine which source has the highest precedence for the running version and application type.
4. Check active profiles and config locations/imports.
5. Inspect startup logs and configuration reports selectively, without printing secrets.
6. Verify that the model and endpoint are supported by the provider, then test a request in an appropriate test environment.

You can enable debug mode at startup to view Spring Boot's auto-configuration condition evaluation report. This report helps explain why a configuration was applied or skipped; it does not replace verifying the final value of each property.

With Actuator, enable and expose only necessary endpoints. If using `/actuator/env` or `/actuator/configprops` for investigation, restrict access, configure sensitive data sanitization, and avoid copying output containing internal details into tickets or public logs.

## 12. Key Takeaways

Spring Boot merges multiple configuration sources into `Environment`. Among common sources, command-line arguments take precedence over Java system properties, environment variables, and config data. Profiles let you tailor configuration per environment; relaxed binding maps property names across YAML, Java, and environment variables.

In Spring AI Core, provider starters read loaded configuration to create beans such as `ChatModel` and `ChatClient.Builder`. Thanks to externalized configuration, the same application can run across multiple environments with the appropriate model and credentials without modifying source code. Manage secrets through secure sources, control profiles, and check overriding sources whenever effective values differ from expectations.

## Self-Check Questions

1. Why should API keys and model names be separated from source code?
2. When the same property appears in `application.yml`, environment variables, and the command line, which source usually has the highest precedence?
3. According to what rules does Spring Boot convert the property `spring.ai.openai.api-key` into an environment variable name?
4. Under what circumstances can a profile-specific file override shared configuration?
5. When should `spring.config.additional-location` be used instead of `spring.config.location`?
6. Why should you avoid printing the entire `Environment` or Actuator output to logs?
