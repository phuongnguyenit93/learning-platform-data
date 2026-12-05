# Preparing Configuration and Secrets per Environment

Spring AI applications typically run across multiple environments: personal development machines, testing environments, staging, and production. Each environment may use different providers, models, endpoints, token limits, timeouts, quotas, and credentials. If these values are hardcoded in source code or configuration files packaged into the application, deployment can easily cause confusion, secret leaks, or requests being sent to the wrong service.

Spring Boot supports externalized configuration so an application can receive configuration from files, profiles, environment variables, JVM arguments, the command line, or config trees. Spring AI uses these properties to configure providers and models. Secrets such as API keys must be supplied from a secret management system or deployment environment, with least privilege and appropriate lifetimes.

This lesson guides you through preparing configuration per environment, separating regular configuration from credentials, validating values at startup, and deploying safely. Examples use Spring Boot with Spring AI; specific property names may vary depending on the provider integration and the Spring AI version in use.

After this lesson, you will be able to:

- Distinguish application configuration, provider configuration, and secrets.
- Use externalized configuration and Spring profiles for local, test, staging, and production.
- Supply API keys from environment variables, config trees, or a secret manager.
- Declare strongly-typed configuration and validate required values at startup.
- Manage models, endpoints, timeouts, token limits, and provider selection per environment.
- Keep secrets out of repositories, images, logs, artifacts, and clients.
- Design access permissions, rotation, and revocation for credentials.
- Test configuration without using production API keys.
- Detect missing, incorrect, or overridden configuration before receiving traffic.

## 1. Distinguishing Configuration and Secrets

Not every property has the same sensitivity level. Classify them before choosing where to store them:

| Category | Examples | Appropriate management location |
|---|---|---|
| Behavioral configuration | Feature flags, prompt limits, timeouts, retry counts | Environment-specific config files or config service |
| Provider configuration | Provider, model ID, base URL, embedding model | Spring Boot configuration, deployment configuration |
| Secret | API key, access token, private key, password | Secret manager, platform secret store, mounted config tree |
| Runtime data | Conversation ID, prompt, response, tool arguments | Request/service layer; not application configuration |

For example, a model name can be non-secret configuration; the API key used to call the model is a secret. A base URL is typically not a credential, yet it still requires control because it determines which service requests are sent to. Do not allow end users to arbitrarily change the base URL unless the application has an allowlist mechanism.

A useful rule of thumb is:

- Configuration describes how the application should behave.
- Secrets prove which resources the application is permitted to access.
- Runtime data describes a specific user request.

Do not place prompts, conversations, or customer data into application YAML purely for configuration convenience. That data belongs to the processing flow and requires its own access control and retention policies.

## 2. Externalized Configuration in Spring Boot

Externalized configuration allows the same artifact to run with multiple configurations without modifying source code. The application reads properties from multiple sources; higher-precedence sources can override lower-precedence ones.

Common sources include:

- Configuration files on the classpath such as `application.yaml`.
- Profile files such as `application-prod.yaml`.
- Configuration files outside the artifact.
- OS environment variables.
- Java system properties.
- Command-line arguments.
- `SPRING_APPLICATION_JSON`.
- Config trees mounted from the deployment platform.

The exact precedence order depends on the source type and Spring Boot version. When a value differs from expectations, check the active profiles, imported configuration sources, and overrides from the deployment environment. Do not assume properties in a file always take precedence over environment variables.

### 2.1. Keeping Shared Configuration in application.yaml

The shared configuration file should contain non-secret values that apply across multiple environments:

~~~yaml
spring:
  application:
    name: spring-ai-service
  ai:
    openai:
      chat:
        options:
          temperature: 0.2

app:
  ai:
    request-timeout: 30s
    max-input-characters: 12000
    max-output-tokens: 1200
    retry:
      max-attempts: 2
~~~

This is an illustrative configuration. Verify which properties are supported by the provider integration in your project version. Do not put real API keys in this file.

### 2.2. Separating Profiles by Environment

A simple structure:

~~~text
src/main/resources/
  application.yaml
  application-local.yaml
  application-test.yaml
  application-staging.yaml
  application-prod.yaml
~~~

Profiles can change models, endpoints, timeouts, token limits, or feature flags:

~~~yaml
# application-local.yaml
app:
  ai:
    request-timeout: 60s
    max-output-tokens: 800
~~~

~~~yaml
# application-prod.yaml
app:
  ai:
    request-timeout: 30s
    max-output-tokens: 1600
    retry:
      max-attempts: 2
~~~

Activate a profile from the deployment environment:

~~~text
SPRING_PROFILES_ACTIVE=prod
~~~

Do not treat a profile as a security boundary. The `application-prod.yaml` file may reside inside the artifact and be readable by anyone with access to the artifact. Only put non-secret configuration in profile files; supply credentials from a secret store.

### 2.3. Avoiding Too Many Overlapping Profiles

Profiles should represent intentional differences between environments. If you have multiple profiles such as `prod`, `region-a`, and `provider-x`, document clearly which profiles are activated together and which properties override which.

Do not create a profile solely to store an API key. Credentials must be managed via a secret mechanism, rather than relying on a developer remembering to enable the right profile.

## 3. Configuring the Spring AI Provider

Spring AI provides properties for each provider integration. Illustrative example for OpenAI:

~~~yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: example-model
          temperature: 0.2
~~~

The model ID in the example is illustrative only. In a real application, credentials and the model can be bound from runtime sources as follows:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY}
      chat:
        options:
          model: ${SPRING_AI_OPENAI_CHAT_MODEL}
~~~

Properties like `spring.ai.openai.api-key` and `spring.ai.openai.chat.options.model` are examples for the OpenAI integration. Other providers have their own namespaces and property names; check the reference documentation for the exact Spring AI version in your project.

### 3.1. Configuring Endpoints and Models Explicitly

If using a custom endpoint or internal gateway, set the base URL via the provider integration's configuration and allow only approved endpoints. Do not take the provider URL directly from user requests.

Model IDs should be explicitly configured per environment. Avoid relying on implicit default models because defaults can change across library versions or provider configurations. When upgrading versions, verify the model ID, capabilities, context window, structured output, streaming, and multimodal support.

### 3.2. Configuring Multiple Providers

If the application supports multiple providers:

- Provision separate credentials for each provider.
- Select the provider via controlled backend configuration.
- Verify that the model ID matches the provider.
- Never forward one provider's API key to another provider's request.
- Record the selected provider/model in observability metadata, without logging credentials.
- Test fallback behavior when the primary provider is unavailable.

Do not automatically fall back to another provider if switching processing regions or data terms has not been approved. Fallback can change where data is sent and the model's capabilities.

## 4. Supplying Secrets via Environment Variables

For simple environments, the deployment platform can provide secrets as environment variables. Configuration files reference the variable name instead of containing the value:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY}
~~~

At runtime, the platform populates the `SPRING_AI_OPENAI_API_KEY` variable. The actual value does not need to appear in the repository or image.

Environment variables are a common approach, but they are not a secret vault. Anyone with permission to inspect the process environment, container configuration, or diagnostic dumps can read the value. Restrict host/container access and avoid printing the environment in logs.

Do not place secret values in:

- Source code or committed test fixtures.
- `application.yaml` or profile YAML files in the repository.
- Dockerfile `ARG`/`ENV`.
- Docker build arguments.
- Command lines that may appear in process listings or shell history.
- CI logs, artifacts, caches, crash dumps, or support bundles.

For local development, you can use a personal secret store or a local file outside the repository. Example files such as `.env.example` should only contain variable names and placeholders; files containing real values must be excluded from version control and protected by machine permissions.

## 5. Supplying Secrets with a Config Tree

Spring Boot supports config trees to read properties from files inside a mounted directory. This is useful when the platform provides secrets as files.

For example, a secret directory mounted at `/run/secrets/`:

~~~text
/run/secrets/
  spring.ai.openai.api-key
~~~

The `spring.ai.openai.api-key` file contains the secret value. Import configuration:

~~~yaml
spring:
  config:
    import: configtree:/run/secrets/
~~~

Spring Boot reads the filename as the property key and the file contents as the property value. The filename in the example must match the property used by the provider integration.

If a secret is required in production, avoid using the `optional:` prefix on config import. Using optional can allow the application to keep starting when the secret has not been mounted, only to fail when the first request calls the model. Failing fast helps detect deployment errors early.

Mount secrets in read-only mode, restrict the user/group allowed to read them, and do not bake the secret directory into the image. Do not copy secret files into the working directory or log file contents during diagnostics.

## 6. Secret Managers and Deployment Platforms

In production, prefer a secret manager or the platform's native secret management mechanism:

- Cloud provider secret managers.
- Kubernetes Secrets protected by RBAC and encryption at rest.
- Docker/Swarm secrets.
- Vault or an organization-managed credential system.
- Workload identity or short-lived credential issuance if supported by the provider.

Typical flow:

1. The workload authenticates with the platform.
2. The workload is permitted to read only the secrets needed for that service.
3. The platform supplies the secret via a file mount or environment variable.
4. Spring Boot binds the property at startup.
5. The application uses the credential when calling the provider.
6. Read permissions, access history, and secret lifecycle are managed centrally.

Do not share a single key across local, staging, and production. Create separate credentials so you can limit quotas, revoke, and investigate per environment.

### 6.1. Kubernetes Secrets

A Kubernetes Secret can be mounted as a file or injected as an environment variable. Configure RBAC so only the required workloads can read the secret; enable encryption at rest for secret data in etcd per cluster policy; and restrict node and namespace access.

Do not place secrets in a ConfigMap. Do not commit manifests containing base64-encoded secret values: base64 is encoding, not encryption. For GitOps, use an external secrets operator or an encryption/secret-reference mechanism approved by your organization.

### 6.2. Workload Identity

If the provider or gateway supports identity-based authentication, consider short-lived credentials instead of long-lived API keys. In that case, configure the audience, scope, role binding, and token lifetime properly. Do not generate tokens inside prompts or let the model handle credential-issuance flows.

## 7. Creating Typed Configuration and Failing Fast at Startup

Application-specific properties should be grouped using `@ConfigurationProperties` rather than scattering `@Value` annotations across classes. This helps group configuration, enforce type checking, and apply validation.

Example:

~~~java
@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiRuntimeProperties(
    @NotBlank String provider,
    @NotBlank String model,
    @NotNull Duration requestTimeout,
    @Min(1) @Max(100000) int maxInputCharacters,
    @Min(1) @Max(8192) int maxOutputTokens
) {}
~~~

Register the properties with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(AiRuntimeProperties.class)`:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class AiApplication {
    public static void main(String[] args) {
        SpringApplication.run(AiApplication.class, args);
    }
}
~~~

This example requires a Jakarta Bean Validation implementation on the classpath. If a required property is missing or a value is out of range, the application should fail at startup rather than running with a half-valid configuration.

### 7.1. Validating Required Provider Configuration

API key properties are managed by Spring AI. Ensure the corresponding property is present in the provided configuration sources. Do not log the key value during validation. You may check presence/absence status, but never write a prefix, suffix, or hash of the secret to logs unless there is an explicit security procedure for doing so.

Do not use dummy defaults like an empty string or `"changeme"` in production. If the application needs to run without a provider in some environments, express that explicitly with a feature flag and conditional bean creation; do not let errors appear only when the first endpoint is called.

### 7.2. Restricting Configuration by Capability

Data-type validation is not enough to confirm the model supports a configuration. For example, a numerically valid token limit might exceed the model's limit. At startup or deployment time:

- Verify the provider/model is permitted for use.
- Cross-check token limits and the context window.
- Verify required streaming/structured output/multimodal features.
- Determine appropriate timeouts and retries.
- Determine quota/budget and concurrency limits.

Capability checks can live in deployment validation or a startup check. Avoid making billable model calls on every health check.

## 8. Configuration per Environment

A configuration matrix helps review differences across environments:

| Component | Local | Test/CI | Staging | Production |
|---|---|---|---|---|
| Provider | Mock or sandbox | Fake/mock by default | Approved test provider | Approved provider |
| Credential | Personal secret | Do not use production keys | Dedicated key, low quota | Dedicated key, least-privilege scope |
| Model | Suitable dev model | Stub or test model when needed | Near-production model | Capability-verified model |
| Timeout | Flexible for debugging | Short and deterministic | Near-production | Aligned with SLO |
| Retry | Few attempts | Usually disabled with fakes | Bounded | Backoff, jitter, and budget |
| Logging | Debug with redaction | Do not log real secrets/prompts | Controlled metadata | Minimal metadata, strict retention |
| Data | Synthetic/sample | Synthetic | Approved data | Subject to policy and access control |

Do not use production credentials to run local or CI tests. Do not send real customer data to experimental providers unless approved.

## 9. Protecting Secrets in CI/CD

Build/deploy pipelines need to fetch secrets from a protected store at deploy time:

- Use your CI's secret store/credential binding.
- Restrict which jobs and branches are allowed to read production secrets.
- Mask values in logs, but do not rely on masking as the sole defense.
- Do not write secrets into artifacts, caches, or build output files.
- Do not pass secrets into Docker build args.
- Separate image-build permissions from production-deploy permissions.
- Use short-lived credentials if the platform supports them.
- Audit which users/runners have read secrets.

The build artifact should be identical across environments; configuration and secrets are injected at runtime. This reduces the risk of a staging image accidentally containing production credentials.

Example pipeline referencing only secret names:

~~~yaml
env:
  SPRING_AI_OPENAI_API_KEY: ${CI_SECRET_SPRING_AI_OPENAI_API_KEY}
  SPRING_PROFILES_ACTIVE: prod
~~~

This illustrates generic syntax; each CI provider has its own way of referencing secrets. Never place real values in pipeline YAML.

## 10. Rotating, Revoking, and Scoping Credentials

Long-lived API keys can be exposed via logs, developer machines, images, or third-party systems. A lifecycle process is needed:

1. Create separate keys per environment and workload.
2. Grant least privilege, appropriate quotas, and budgets.
3. Store in a secret manager.
4. Supply keys to workloads at runtime.
5. Monitor usage and alert on anomalies.
6. Rotate on schedule or upon signs of exposure.
7. Revoke old keys after the workload successfully uses the new key.

When rotating, avoid revoking the old key before the new key has been provisioned and verified. If the application only reads secrets at startup, perform a controlled restart/rollout to load the new value. Do not assume Spring Boot automatically reloads every secret mount or that provider clients replace credentials already held in memory.

If key exposure is suspected:

- Revoke the affected credential.
- Issue a new key and redeploy the workload.
- Inspect usage, anomalous requests, and costs.
- Identify the leak source and remove copies you control.
- Do not paste the exposed key into tickets or support chats.

## 11. Preventing Secret Exposure via Actuator, Logs, and Diagnostics

Spring Boot Actuator can expose configuration and environment information endpoints. Endpoints such as `env` and `configprops` may reveal property names, configuration sources, or values if exposure/masking settings are misconfigured.

Principles:

- Expose only the endpoints you need.
- Protect them with authentication/authorization and network policies.
- Never expose environment/configuration endpoints to the public internet.
- Verify masking/sanitization on your exact Spring Boot version.
- Never log the entire `Environment` or configuration beans containing secrets.
- Never print exceptions/provider requests containing authorization headers.
- Never place secrets into trace baggage, metric labels, or health responses.

Health endpoints should return overall status, not API keys, internal endpoints, or detailed causes that could aid an attacker. Diagnostic bundles must be redacted before sharing.

## 12. Testing Configuration and Secrets

Configuration tests must verify that the application receives the right values for each environment without depending on real credentials.

### 12.1. Testing Binding and Validation

Use `ApplicationContextRunner` or `@SpringBootTest` with test properties:

~~~java
class AiRuntimePropertiesTest {

    @Test
    void bindsValidProperties() {
        new ApplicationContextRunner()
            .withUserConfiguration(AiPropertiesTestConfig.class)
            .withPropertyValues(
                "app.ai.provider=openai",
                "app.ai.model=test-model",
                "app.ai.request-timeout=5s",
                "app.ai.max-input-characters=4000",
                "app.ai.max-output-tokens=500"
            )
            .run(context -> {
                assertThat(context).hasNotFailed();
                AiRuntimeProperties properties =
                    context.getBean(AiRuntimeProperties.class);
                assertThat(properties.model()).isEqualTo("test-model");
            });
    }

    @TestConfiguration
    @EnableConfigurationProperties(AiRuntimeProperties.class)
    static class AiPropertiesTestConfig {}
}
~~~

Also test missing models, null/invalid timeouts, zero token limits, and out-of-bounds values. The goal is for the application to report clear configuration errors right at startup.

### 12.2. Testing Profiles and Precedence

Create tests verifying:

- The local profile uses the local endpoint/model.
- The test profile uses a fake provider or mock bean.
- Staging and production profiles do not use unintended default models.
- Environment variables/overrides are applied with the expected precedence.
- Production configuration missing a secret makes deployment fail fast.

Do not test by printing all property sources to logs. Assert non-sensitive values and assert only secret presence/absence without reading or printing the actual contents.

### 12.3. Testing That Secrets Never Appear in Logs

In tests, use a unique dummy secret such as `test-secret-never-log`. Capture logs via a test appender, trigger provider error branches, and verify the marker never appears. Never use real keys in this test.

### 12.4. Testing Providers with Fakes

Routine unit/integration tests should use a fake `ChatModel` or adapter to test application flows. Tests that call real providers must be isolated, use dedicated test credentials, have bounded quotas, and use synthetic data.

Do not make regular builds depend on a developer's API key. If integration credentials are absent, real-provider tests can be tagged/marked separately so they run only in the appropriate pipeline.

## 13. Checklist for Provisioning a New Environment

When rolling out a new environment, follow this sequence:

1. Select an approved provider and model.
2. Confirm the model has the capabilities required by the application.
3. Select the base URL/region and permitted network egress.
4. Create dedicated credentials for the environment.
5. Store credentials in the secret manager.
6. Grant workload identity/least-privilege secret read permissions.
7. Set up profiles and non-secret configuration.
8. Verify binding, validation, and startup fail-fast behavior.
9. Run smoke tests with synthetic data.
10. Verify logs/Actuator do not reveal secrets.
11. Monitor usage, latency, errors, and budget after rollout.
12. Record the owner, rotation date, and revocation procedure.

Do not enable real user traffic until credentials, models, endpoints, and data policies have been verified.

## 14. Common Configuration Mistakes

| Practice | Problem | Improvement |
|---|---|---|
| Committing API keys to YAML | Secrets remain in Git history and artifacts | Use a secret manager/runtime injection |
| Sharing one key across all environments | Hard to limit quotas and revoke | Dedicated credentials per workload/environment |
| Putting secrets in profile files | Profiles are not secret vaults | Profiles should contain only non-secret config |
| Using Docker ARG for API keys | Build metadata/layers can retain values | Inject secrets at runtime |
| Relying on implicit default models | Version upgrades may change behavior | Declare model IDs explicitly |
| Using optional config tree for required secrets | Application starts without credentials | Fail fast in production |
| Logging the entire Environment | Secret leakage | Log filtered metadata |
| Exposing Actuator env publicly | Internal configuration exposure | Restrict endpoints and protect access |
| Rotating keys without reloading workloads | Application continues using old key | Controlled rollout/reload |
| Unreviewed provider fallback | Data may shift to another processing location | Approve provider/region and test fallback |

## 15. Hands-on Exercise

Prepare configuration for a Spring AI service running in local, test, and production:

1. Create `application.yaml` for shared non-secret configuration.
2. Create `local`, `test`, and `prod` profiles with clear differences.
3. Configure the provider/model via the corresponding Spring AI properties.
4. Reference the API key via an environment variable or config tree.
5. Create `AiRuntimeProperties` using `@ConfigurationProperties` and validation.
6. Write tests for valid binding, missing properties, and out-of-range values.
7. Write tests verifying the test profile does not use production credentials.
8. Use a fake provider for regular tests.
9. Create a dummy secret and verify logs/diagnostics do not print that value.
10. Write a short runbook describing how to issue, rotate, and revoke keys.
11. Verify the container image contains no real secret files or `.env`.
12. Run smoke tests with synthetic data before enabling traffic.

You are done when the same artifact can run across environments via runtime configuration, the application refuses to start when required properties are missing, and no real secrets exist in source, images, logs, or tests.

## 16. Key Takeaways

- Externalized configuration allows the same artifact to run with different configurations.
- Spring profiles separate environment configurations; they are not a place to store secrets.
- Providers, models, and base URLs must be declared explicitly and controlled per environment.
- API keys must be supplied from a secret manager or runtime secret store.
- Config trees are useful when the platform mounts secrets as files; required secrets should make the application fail fast if missing.
- Use `@ConfigurationProperties` and validation for application-specific configuration.
- Never commit secrets or put secrets into Docker build args, logs, or public Actuator endpoints.
- Use separate credentials, least privilege, and a rotation/revocation process.
- Test profiles, property precedence, and provider adapters using dummy/fake data.
- Enable traffic only after verifying the provider, model, endpoint, credentials, and data policy.

## References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot — Configuration Metadata and @ConfigurationProperties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties)
- [Spring Boot — Config Data Imports and Configuration Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.importing)
- [Spring AI — Model API](https://docs.spring.io/spring-ai/reference/api/)
