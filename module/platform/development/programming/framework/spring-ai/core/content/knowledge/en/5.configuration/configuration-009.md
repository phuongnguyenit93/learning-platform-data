# Validating Required Configuration and Failing Fast on Misconfiguration

A Spring Boot application can start up successfully yet fail on the very first AI call due to a missing API key, wrong model ID, invalid endpoint, or wrong provider selection. When configuration values are scattered across `@Value` fields and only checked when execution reaches a specific branch, errors surface late and are hard to trace.

With `SPRING_AI_CORE`, group application-owned configuration into a typed object, explicitly declare required values, and validate them as soon as Spring creates the application context. Then use a controlled smoke test to check real connectivity when an environment needs to verify credentials, endpoints, and models together. These two steps check two distinct kinds of issues: whether the configuration is structurally valid, and whether the AI service is actually ready.

## 1. Distinguishing Configuration Validation from Connectivity Checks

Configuration errors typically fall into three groups:

| Group | Examples | Best Time to Detect |
|---|---|---|
| Missing or invalid values | Blank API key, empty model ID, invalid provider | During startup configuration binding and validation |
| Inconsistency across values | OpenAI selected without an API key; Ollama selected with an invalid URL | When validating the configuration group as a whole |
| External dependency unavailable | DNS failure, revoked key, quota exhausted, model does not exist | When running a connectivity check or real call |

`@ConfigurationProperties` combined with Bean Validation handles the first two groups. It cannot verify whether an API key is accepted by the provider or whether the account has access to a model ID without sending a request. Therefore, do not treat a successful Spring context startup as complete proof of AI connectivity.

## 2. Declaring Typed Configuration with ConfigurationProperties

First, add the validation starter to the application alongside the model starter for your provider. Maven example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Spring AI module versions should be managed via a BOM compatible with your project's Spring Boot version. If deploying with Ollama, use the Ollama starter instead of the OpenAI starter in the single-provider setup shown here. Artifact names may differ on older Spring AI releases.

Create a record to group the application's AI properties:

```java
package com.example.ai.config;

import java.net.URI;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "app.ai")
@Validated
public record AiProperties(
        @NotNull Provider provider,
        @NotBlank String model,
        OpenAi openai,
        Ollama ollama) {

    @AssertTrue(message = "app.ai.openai.api-key is required when provider is OPENAI")
    public boolean isOpenAiConfigured() {
        return provider != Provider.OPENAI
                || (openai != null && hasText(openai.apiKey()));
    }

    @AssertTrue(message = "app.ai.ollama.base-url must be an absolute HTTP(S) URL when provider is OLLAMA")
    public boolean isOllamaConfigured() {
        if (provider != Provider.OLLAMA || ollama == null || ollama.baseUrl() == null) {
            return provider != Provider.OLLAMA;
        }

        URI uri = ollama.baseUrl();
        String scheme = uri.getScheme();
        return uri.isAbsolute()
                && uri.getHost() != null
                && ("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme));
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    public enum Provider {
        OPENAI,
        OLLAMA
    }

    public record OpenAi(String apiKey) {
    }

    public record Ollama(URI baseUrl) {
    }
}
```

Key points to note:

- `@ConfigurationProperties(prefix = "app.ai")` binds properties prefixed with `app.ai` into a Java object.
- `@Validated` instructs Spring to run Bean Validation after binding configuration.
- `@NotNull` requires selecting a provider; `@NotBlank` requires a non-blank model ID.
- The two `@AssertTrue` methods check cross-field rules depending on the selected provider. When OpenAI is chosen, the API key must have text; when Ollama is chosen, the base URL must be a valid HTTP or HTTPS URI.
- Nested records group properties per provider. The unselected provider's block can be omitted without failing validation.

This validates application configuration. Having a non-blank API key does not mean the key is valid; having a valid URI does not mean the endpoint is running. External checks must be performed separately.

## 3. Enabling ConfigurationProperties Scanning

Register scanning for `@ConfigurationProperties` classes on the application package:

```java
package com.example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class Application {

    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

`@ConfigurationPropertiesScan` scans for configuration properties classes in the application class's package and subpackages. If the project already uses `@EnableConfigurationProperties(AiProperties.class)` on a configuration class, use that instead; do not register the same properties bean twice via both mechanisms.

When binding or validation fails, Spring Boot halts application context creation and reports the invalid property. This surfaces configuration errors right at startup instead of waiting until the first request.

## 4. Separating Provider Configurations with Profiles

Different environments may use different providers. Profiles keep environment-specific configurations separate and avoid mixing non-shared values in one file.

In `application.yml`, place only shared options:

```yaml
app:
  ai:
    startup-check:
      enabled: false
```

Example `application-remote.yml` for OpenAI:

```yaml
app:
  ai:
    provider: OPENAI
    model: ${OPENAI_CHAT_MODEL:}
    openai:
      api-key: ${OPENAI_API_KEY:}

spring:
  ai:
    openai:
      api-key: ${app.ai.openai.api-key}
      chat:
        options:
          model: ${app.ai.model}
```

Example `application-local.yml` for Ollama:

```yaml
app:
  ai:
    provider: OLLAMA
    model: ${OLLAMA_CHAT_MODEL:llama3.2}
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}

spring:
  ai:
    ollama:
      base-url: ${app.ai.ollama.base-url}
      chat:
        options:
          model: ${app.ai.model}
```

Select a profile via an environment variable:

```bash
SPRING_PROFILES_ACTIVE=remote
```

Or for a local runtime:

```bash
SPRING_PROFILES_ACTIVE=local
```

In the remote example, missing `OPENAI_CHAT_MODEL` or `OPENAI_API_KEY` values resolve to empty strings so Bean Validation can report a clear error. In the local example, the model and endpoint have defaults suited for development; other environments should provide values via environment variables.

Activate only one provider profile for this simple setup. If the application keeps both starters on the classpath to switch providers dynamically, explicitly control which `ChatModel` bean is created and injected—for example via conditional configuration, `@Profile`, `@Qualifier`, or `@Primary`. Switching YAML profiles alone does not remove another starter's auto-configuration from the classpath.

## 5. Using AiProperties in the Application

Once configuration is bound and validated, you can inject `AiProperties` into components that need to know the selected model or provider:

```java
package com.example.ai;

import com.example.ai.config.AiProperties;
import org.springframework.stereotype.Component;

@Component
public class AiConfigurationSummary {

    private final AiProperties properties;

    public AiConfigurationSummary(AiProperties properties) {
        this.properties = properties;
    }

    public String selectedModel() {
        return properties.model();
    }

    public AiProperties.Provider selectedProvider() {
        return properties.provider();
    }
}
```

Do not expose a public endpoint returning the entire `AiProperties` object, because configuration may contain secrets. When diagnostics are needed, display only the provider, model, configuration status, and approved metadata; never return API keys or authentication headers.

## 6. Distinguishing Fail-Fast Configuration from Real Connectivity Checks

Once `AiProperties` passes validation, the application knows required fields are present and consistent. However, the following issues can still only be detected when calling the provider:

- The API key is expired, revoked, or lacks permission for the model.
- The model ID does not exist or has not been granted access.
- The endpoint is wrong, DNS fails to resolve, a firewall blocks connections, or TLS fails.
- The provider is overloaded, out of quota, or temporarily unavailable.
- The local runtime is not running or the model has not been pulled yet.

Therefore, you can add an optional startup probe for environments that need to verify connectivity before accepting traffic. Do not call the model on every startup by default: a probe sends a real request, consuming tokens and quota while slowing down startup time.

Example enabling the probe via a property:

```yaml
app:
  ai:
    startup-check:
      enabled: true
```

Declare a runner created only when the property is enabled:

```java
package com.example.ai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
        prefix = "app.ai.startup-check",
        name = "enabled",
        havingValue = "true")
public class AiStartupCheckConfiguration {

    @Bean
    ApplicationRunner aiProviderStartupCheck(ChatClient.Builder builder) {
        ChatClient chatClient = builder.build();

        return args -> {
            String content = chatClient.prompt()
                    .user("Reply with exactly one word: OK")
                    .call()
                    .content();

            if (content == null || content.isBlank()) {
                throw new IllegalStateException(
                        "AI provider returned an empty response");
            }
        };
    }
}
```

If the call fails or returns an empty response, the runner throws an exception and the application aborts startup. Use this probe in staging or in a deliberate deployment check. In production, consider checking connectivity via a dedicated job or bounded readiness probe with explicit timeouts so you do not generate unnecessary load.

The synchronous `.call()` in this example must be bounded by HTTP client/provider timeouts suited to your Spring AI version. Do not assume `app.ai.startup-check.enabled` sets HTTP request timeouts automatically; it only toggles the probe.

## 7. Testing Configuration Validation

You can verify both valid and invalid configurations using context tests. Example using `ApplicationContextRunner` to confirm an OpenAI configuration missing a key fails context startup:

```java
package com.example.ai.config;

import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class AiPropertiesValidationTest {

    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withUserConfiguration(TestConfiguration.class);

    @Test
    void shouldRejectOpenAiConfigurationWithoutApiKey() {
        contextRunner
                .withPropertyValues(
                        "app.ai.provider=OPENAI",
                        "app.ai.model=test-model",
                        "app.ai.openai.api-key=")
                .run(context -> assertThat(context).hasFailed());
    }

    @Test
    void shouldAcceptValidOllamaConfiguration() {
        contextRunner
                .withPropertyValues(
                        "app.ai.provider=OLLAMA",
                        "app.ai.model=llama3.2",
                        "app.ai.ollama.base-url=http://localhost:11434")
                .run(context -> {
                    assertThat(context).hasNotFailed();
                    assertThat(context.getBean(AiProperties.class).provider())
                            .isEqualTo(AiProperties.Provider.OLLAMA);
                });
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(AiProperties.class)
    static class TestConfiguration {
    }
}
```

`ApplicationContextRunner` requires `spring-boot-starter-test` in test scope. The first test proves validation rejects configuration missing an API key; the second confirms a valid URI and model bind into properties. These are configuration tests and do not send requests to OpenAI or Ollama.

Add test cases for missing providers, blank models, invalid URI schemes, and provider configurations mismatched with the active profile. For tests that call real providers, use a dedicated integration tag, credentials from a secret store, and bounded request budgets.

## 8. Reading Configuration Errors and Handling Them Early

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `NotBlank` on `app.ai.model` fails | Model variable not injected or profile lacks model | Check active profile and environment variable name |
| `isOpenAiConfigured` fails | Provider is OPENAI but API key is blank | Check `OPENAI_API_KEY` in the exact process |
| `isOllamaConfigured` fails | Provider is OLLAMA but base URL is not a valid HTTP(S) URI | Check `OLLAMA_BASE_URL` and URL syntax |
| `AiProperties` bean not found | Missing `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties` | Check package scanning and bean registration config |
| Multiple `ChatModel` beans cannot be injected | Multiple provider auto-configs create models simultaneously | Enable only one provider or disambiguate beans via profile/qualifier/primary |
| Validation passes but requests fail with `401`/`403` | Secret is non-blank but invalid or lacks permissions | Check credentials and permissions at the provider without logging keys |
| Validation passes but requests time out | Endpoint or network is unreachable | Check DNS, proxy, firewall, TLS, and runtime status |

When investigating, record property names, active profiles, and error types. Avoid writing resolved secret values to logs or error messages. You may enable appropriate binding diagnostic logs in development, but never enable dumping full sensitive configuration in production.

## 9. Principles for Managing AI Configuration

- Use `@ConfigurationProperties` to group related properties and create a typed contract for configuration.
- Use Bean Validation for required fields, bounds, and cross-field dependencies.
- Set default values only when they are safe and meaningful in the target environment. For secrets or required models, leaving values empty and failing fast is usually clearer than picking an implicit fallback.
- Separate profiles by environment or provider while explicitly controlling model beans when multiple starters are present.
- Obtain secrets from environment variables or a secret manager; never commit, log, or expose secrets via diagnostic APIs.
- Distinguish configuration validation from connectivity checks. Run startup probes only when the value of verifying connectivity outweighs request cost and startup latency.
- Test both valid and invalid configurations to ensure the application halts with a helpful message before serving traffic.

When these principles are applied, a Spring Boot application catches missing or conflicting AI configuration early while maintaining a separate verification step for real connectivity. That isolates provider errors more clearly and reduces the risk of an application appearing ready only to fail when the first user sends a request.
