# Separating Configuration by Environment with Spring Profiles

Spring Boot applications integrating AI models typically run across multiple environments such as development machines, testing, staging, and production. Each environment may use different endpoints, models, generation limits, log levels, and credentials. Placing all values in a single configuration file or hardcoding them in Java code makes deployments prone to wrong endpoints, leaked secrets, or tests depending on real external services.

Spring Profiles let you activate a group of configurations or beans based on the runtime environment. Combined with externalized configuration, a Spring AI application can use a local provider during development and an approved provider when deployed. The `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse` APIs remain how the application interacts with models; profiles determine which configuration values and beans are active on each startup.

## 1. What Problem Do Spring Profiles Solve?

A profile is a label used by Spring to select configuration and beans appropriate for a runtime context. For example:

| Environment | AI Configuration You Might Use | Purpose |
|---|---|---|
| `dev` | Local Ollama, experimental model, verbose logging | Feature development and fast prompt iteration |
| `test` | Mock or stub, no real AI service calls in unit tests | Stable business-logic testing with zero cost |
| `staging` | Production-like endpoint and model, controlled test data | Integration verification before release |
| `prod` | Approved provider, model, limits, and secrets | Serving real users under official operational policies |

Profiles organize configuration per environment without modifying source code before every deployment. Any value that varies by environment should live in configuration; business logic should not scatter environment-name checks everywhere to decide endpoints or API keys.

## 2. How Spring Boot Loads Profile-Specific Configuration

Spring Boot can load both a common configuration file and profile-specific files:

- `application.yml`: common configuration used as a baseline.
- `application-dev.yml`: configuration added or overridden when the `dev` profile is active.
- `application-test.yml`: configuration for the `test` profile.
- `application-prod.yml`: configuration for the `prod` profile.

Example layout:

```text
src/main/resources/
  application.yml
  application-dev.yml
  application-test.yml
  application-staging.yml
  application-prod.yml
```

Spring Boot loads the common file and then applies configuration sources for the active profiles. Higher-precedence sources such as environment variables or command-line arguments can override values in files. Therefore, do not treat values in `application-prod.yml` as immutable if the deployment environment also provides overrides.

If no profile is specified, Spring Boot uses the `default` profile (unless the application configures a different default profile name). You can keep `application.yml` safe enough to boot when no specific profile is set, or explicitly require a profile on deployment.

## 3. Creating Common and Environment-Specific Configuration for Spring AI

### 3.1. Placing Shared Values in `application.yml`

The common file should hold settings that are genuinely identical across environments, such as the application name, observability settings, or non-sensitive default limits.

```yaml
spring:
  application:
    name: spring-ai-assistant

logging:
  level:
    root: INFO

app:
  ai:
    request-timeout: 30s
    max-history-messages: 12
```

Properties under `app.ai` are application-defined configuration, not standard Spring AI properties. They can be bound to a `@ConfigurationProperties` class for type checking and centralized access. Never put real API keys or private data in the shared file.

### 3.2. Configuring the Development Environment

Example `application-dev.yml` using Ollama running on a developer workstation:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}

logging:
  level:
    org.springframework.ai: DEBUG
```

The `OLLAMA_CHAT_MODEL` variable must point to a model pulled in Ollama. When running the application inside a container, `localhost` usually refers to the application container itself; configure a reachable hostname or service name instead.

### 3.3. Configuring Production

Example `application-prod.yml` using OpenAI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}

logging:
  level:
    root: INFO
    org.springframework.ai: WARN
```

`OPENAI_API_KEY` and `OPENAI_CHAT_MODEL` must be supplied by the runtime environment, secret manager, or deployment platform. Do not store secret values in Git, bake keys into Docker images, or print keys to logs. The model must be permitted by the production account and endpoint.

Provider property names and configuration capabilities can change across Spring AI releases. Check the documentation for the exact starter you are using. The example above illustrates profile structure; it does not replace verifying versions, permissions, and provider policies.

## 4. Activating a Profile When Running the Application

There are several ways to activate a profile. Choose the one suited to your development tools and deployment platform.

### 4.1. Using Command-Line Arguments

For an application packaged as a JAR:

```bash
java -jar app.jar --spring.profiles.active=dev
```

For production, the deployment platform passes `prod` instead of `dev`. Command-line arguments are a high-precedence configuration source, useful for overriding profile selection at runtime.

### 4.2. Using Environment Variables

Spring Boot maps the `SPRING_PROFILES_ACTIVE` environment variable to the `spring.profiles.active` property:

```bash
# Linux/macOS
export SPRING_PROFILES_ACTIVE=dev
java -jar app.jar
```

In PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
java -jar app.jar
```

In containers or deployment systems, set `SPRING_PROFILES_ACTIVE` through the workload's environment configuration. Avoid baking the production profile into the artifact, because the same artifact should be deployable through staging and then production via appropriate configuration.

### 4.3. Using `application.yml` in Development

You can set a default profile in `application.yml` when working locally:

```yaml
spring:
  profiles:
    active: dev
```

Do not commit this default if it could accidentally cause a deployed environment to run `dev`. Typically, profiles are set by the IDE, environment variables, command-line arguments, or the deployment platform.

### 4.4. Confirming the Active Profile

At startup, Spring Boot normally logs active profiles. You can also inspect them directly from `Environment`:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class ActiveProfileReporter {
    public ActiveProfileReporter(Environment environment) {
        String[] profiles = environment.getActiveProfiles();
        if (profiles.length == 0) {
            profiles = environment.getDefaultProfiles();
        }
        // Log only profile names, never secrets or the full configuration.
        System.out.println("Active profiles: " + String.join(", ", profiles));
    }
}
```

In a real application, use the application logger instead of `System.out`. Never log the entire `Environment` or all `spring.ai` properties because that can leak sensitive details.

## 5. Profiles in a Single Multi-Document YAML File

Besides creating separate files, Spring Boot supports splitting `application.yml` into multiple documents using `---` and the `spring.config.activate.on-profile` condition:

```yaml
spring:
  application:
    name: spring-ai-assistant

app:
  ai:
    max-history-messages: 12

---
spring:
  config:
    activate:
      on-profile: dev
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}

---
spring:
  config:
    activate:
      on-profile: prod
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Each document after a separator applies only when its profile condition matches. For projects with many environments or properties, splitting into `application-{profile}.yml` files is usually easier to read and maintain. Avoid defining the same property in multiple places without clear conventions.

## 6. Combining Profiles with Spring AI and Multiple Providers

### 6.1. Profiles Control Configuration, Not Dependencies

An important point: Spring Profiles control configuration and beans at application startup; profiles do not add or remove Maven/Gradle dependencies from the classpath. If both OpenAI and Ollama starters are declared in the build, both remain present in the artifact regardless of which profile is active.

When there is only one default provider, the corresponding profile supplies configuration for that provider. If multiple starters are present simultaneously, verify auto-configuration for your exact Spring AI version and inspect the `ChatModel` beans created. Multiple models of the same type can cause ambiguous injection errors or prevent `ChatClient.Builder` from selecting the desired model.

Common organizational patterns include:

- **One provider per artifact:** include only the needed starter in the packaged application's runtime dependencies. This is simple when each deployment requires only one provider.
- **Multiple providers in the same application:** configure model beans explicitly, name them, and use `@Qualifier` when injecting. Build `ChatClient` instances from the specific model rather than relying on an ambiguous default bean.
- **Profile-specific beans:** use `@Profile("dev")` or `@Profile("prod")` on Java configuration classes when different application beans are needed per environment. Dependencies and provider auto-configuration still must be managed explicitly.

Do not assume that simply adding `application-dev.yml` and `application-prod.yml` causes Spring to drop unused providers. Check auto-configuration logs and the bean list when designing multi-provider setups.

### 6.2. Example of a Profile-Specific Application Bean

`@Profile` can restrict a bean so it is only created when the corresponding profile is active. For example, an extra debug helper component used only in development:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("dev")
public class DevelopmentAiConfiguration {

    @Bean
    PromptDebugDescription promptDebugDescription() {
        return new PromptDebugDescription("Development profile is active");
    }
}

record PromptDebugDescription(String value) {}
```

The illustrative bean contains no real prompts or secrets. If you add a bean that records prompt contents for debugging, consider user data privacy, access controls, and retention periods. Do not enable full-content logging in production merely for troubleshooting convenience.

### 6.3. Do Not Use Profiles as Your Sole Security Mechanism

Profiles select configuration, but they are not a security boundary. Do not place production keys inside a committed `application-prod.yml` file and rely on only the `prod` profile reading it. Secrets remain in the repository and can leak via Git history or build artifacts.

Supply secrets using protected environment variables, a secret manager, or the platform's secret management mechanism. Restrict secret read access per workload, rotate keys when necessary, and never pass production secrets into development environments. If the application supports multiple providers, routing rules must ensure sensitive data goes only to approved providers.

## 7. Separating Application Configuration with `@ConfigurationProperties`

When you have many AI business properties, group them into a typed class instead of reading string properties everywhere.

For example, `application.yml` and `application-dev.yml` can both define values under the `app.ai` prefix:

```yaml
# application.yml
app:
  ai:
    max-history-messages: 12
    request-timeout: 30s
```

```yaml
# application-dev.yml
app:
  ai:
    max-history-messages: 4
    request-timeout: 60s
```

Declare the configuration class:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.ai")
public record AiApplicationProperties(
        int maxHistoryMessages,
        Duration requestTimeout) {
}
```

Register the properties via `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(AiApplicationProperties.class)` in a configuration class. Values from the active profile bind into the same typed structure. You can add Bean Validation annotations such as `@Min(1)` or `@NotNull` if validation is configured in the project to catch invalid settings at startup.

Do not bundle secrets into a configuration record and expose a debug endpoint returning that object. Typed configuration makes managing values easier, but masking and protecting secrets still must be handled separately.

## 8. Testing Profile-Based Configuration

Do not verify profiles only by running the application manually. Use `@ActiveProfiles` in Spring Test to confirm the right configuration group is loaded.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("dev")
class AiProfileConfigurationTest {

    @Autowired
    private Environment environment;

    @Test
    void loadsDevelopmentProfile() {
        assertThat(environment.getActiveProfiles()).contains("dev");
        assertThat(environment.getProperty("spring.ai.ollama.base-url"))
                .isEqualTo("http://localhost:11434");
    }
}
```

This test verifies configuration loading without calling a model. If starting the Spring context initializes a provider that requires additional properties or beans, supply safe test values or use an appropriate test slice. Never place real API keys in tests.

For unit tests of business services, prefer mocking `ChatClient` or an application-defined adapter interface to test logic without network dependencies. Separate tests that call real providers into integration tests with dedicated configuration, enabled deliberately, and using secrets from the test environment. That keeps regular tests free of model costs and immune to transient external outages.

Include separate checks for these scenarios:

- `dev` loads development endpoints and models.
- `test` uses mocks or configuration that does not call real providers.
- `prod` requires necessary secret variables and does not silently fall back to development values.
- When no profile is set, the application uses the default profile as designed.
- If conflicting profiles are accidentally activated simultaneously, the application detects or handles them clearly per convention.

## 9. Profile Groups and Composite Configuration

When an environment needs to enable multiple configuration groups at once, use profile groups. For example, a `production` profile can activate both `prod` and `observability`:

```yaml
spring:
  profiles:
    group:
      production:
        - prod
        - observability
```

When running with `--spring.profiles.active=production`, the profiles in the group are also activated. You can place `prod` settings in `application-prod.yml` and monitoring settings in `application-observability.yml`.

`spring.profiles.active`, `spring.profiles.default`, `spring.profiles.include`, and `spring.profiles.group` declarations should live in configuration documents not restricted to a specific profile. Do not put `spring.profiles.active` inside `application-prod.yml` or a document activated only for `prod`, because it controls profile loading and must not be declared inside a profile-specific document.

Avoid creating too many tiny profiles just to categorize individual properties. Draw boundaries around operationally meaningful environments or capability groups, and document profile conventions to avoid accidentally combining conflicting settings.

## 10. Common Pitfalls When Using Spring Profiles

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Always uses the default endpoint | Profile is not activated or filename is wrong | Check `SPRING_PROFILES_ACTIVE`, launch arguments, and `application-{profile}.yml` naming |
| Environment variable is not substituted | Wrong variable name, variable not passed to process, or placeholder lacks default | Inspect the environment of the exact process/container; never print secrets to logs |
| Production configuration is overridden | Environment variable, CLI argument, or external config source has higher precedence | Audit active configuration sources and unify where values are managed |
| Profile not applied in tests | Missing `@ActiveProfiles` or test uses another profile | Declare the profile explicitly in tests and assert `Environment.getActiveProfiles()` |
| Multiple `ChatModel` beans cause injection errors | Multiple starters/auto-configurations create models or app bean config is ambiguous | Use `@Qualifier`, explicit configuration beans, and check auto-configuration conditions |
| `spring.profiles.active` has no effect | Placed inside a profile-specific file or document | Move profile activation properties to a non-profile-restricted configuration source |
| Production app calls local Ollama | `dev` configuration is active or override values are wrong | Confirm the production profile and effective endpoint before serving traffic |
| Tests unexpectedly call a real provider | Test uses default configuration or context creates a real client | Use mocks, test properties, or a dedicated `test` profile |

When diagnosing, check active profiles first, then check configuration sources and bound endpoint/model values. Log only necessary non-sensitive values; never emit API keys, authorization headers, or the full environment.

## 11. Recommended Deployment Workflow

A straightforward workflow for a Spring AI application looks like this:

1. Create `application.yml` for shared, non-sensitive configuration.
2. Create separate files for `dev`, `test`, `staging`, and `prod` where real differences exist.
3. Set appropriate endpoints, models, timeouts, and log levels inside each profile.
4. Move API keys and credentials to a secret manager or secure environment variables.
5. Configure IDEs or local scripts to activate `dev`; configure CI to activate `test`.
6. Set `staging` or `prod` via the deployment environment without modifying the artifact between environments.
7. Test configuration loading, bean initialization, and a controlled integration request.
8. Record profile, model, timing, and usage metrics needed for observability while protecting sensitive data.

For systems with multiple providers, add checks for bean wiring and routing rules. Before sending traffic to production, verify that the actual endpoint and provider belong to the approved environment.

## 12. Completion Checklist

- [ ] Separated shared configuration from environment-specific configuration.
- [ ] Selected a profile activation method suited for IDE, CI, and deployment platforms.
- [ ] Verified that `application-{profile}.yml` loads properly.
- [ ] Used environment variables or a secret manager for API keys and credentials.
- [ ] Checked overriding configuration sources and final bound endpoint/model values.
- [ ] Understood that profiles only control configuration/beans and do not change Maven/Gradle dependencies.
- [ ] Handled multiple `ChatModel` instances or multiple providers explicitly.
- [ ] Tested configuration with `@ActiveProfiles` and tested business logic without relying on real providers.
- [ ] Verified that secrets and sensitive prompts are never written to logs.
- [ ] Confirmed the right profile, model, and provider before releasing to production.

## Conclusion

Spring Profiles separate endpoints, models, limits, and operational settings across environments without requiring code edits. Put shared settings in `application.yml`, environment-specific settings in `application-{profile}.yml`, and activate profiles via environment variables or runtime arguments. With Spring AI, remember that profiles do not alter dependencies and do not automatically resolve multi-provider conflicts; define model beans explicitly, protect secrets outside the repository, and test profiles before deployment.
