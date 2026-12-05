# Inspecting Dependencies, Beans, and the Auto-Configuration Report

## Lesson Objectives

After this lesson, you will be able to:

- Inspect Spring Boot and Spring AI dependencies to detect missing libraries or version mismatches.
- Read a dependency tree and identify which module introduces an unwanted version onto the runtime classpath.
- Diagnose missing bean errors, multiple beans of the same type, and bean creation failures.
- Understand how Spring Boot evaluates auto-configuration conditions.
- Read the Condition Evaluation Report to see which configurations were applied or skipped.
- Inspect Spring AI profiles, properties, and provider configurations.
- Use Spring Boot Actuator to observe beans and conditions in a controlled manner.
- Build a repeatable diagnostic workflow without guessing the root cause from the first error line.

## Why Diagnose Layer by Layer?

A Spring AI application may fail to start or fail to create a `ChatClient` for many different reasons. For example:

- The provider starter has not been added to the project.
- Spring AI modules are using incompatible versions.
- Spring Boot and Spring AI do not form a compatible combination.
- Auto-configuration is not activated due to a missing class or property.
- The active profile does not load the configuration file containing the API key/model.
- The application declares a custom bean that causes auto-configuration to back off.
- Multiple `ChatModel` beans exist, but the injection point does not specify which bean to use.
- The provider bean is created, but the credentials or endpoint configuration is invalid.

These causes belong to different layers. The dependency tree checks the classpath; ApplicationContext and bean diagnostics check dependency injection; the Condition Evaluation Report explains auto-configuration; and configuration diagnostics verify properties and profiles. Using the right tool for each layer shortens troubleshooting time.

## Spring Boot and Spring AI Initialization Overview

When Spring Boot starts, the application creates an ApplicationContext, reads configuration, evaluates auto-configuration, and registers beans. Spring AI starters bring the required libraries onto the classpath and provide auto-configuration for the corresponding provider.

A high-level flow:

```mermaid
flowchart TD
    A[Build dependencies] --> B[Runtime classpath]
    B --> C[Spring Boot auto-configuration]
    C --> D{Class and property conditions?}
    D -- Met --> E[Register provider beans]
    D -- Not met --> F[Skip auto-configuration]
    E --> G[ApplicationContext]
    F --> G
    G --> H{Dependency injection}
    H -- Sufficient and unique --> I[Application starts]
    H -- Missing or ambiguous --> J[Startup exception]
```

Auto-configuration is not a mechanism that always creates every bean. It only registers a configuration when that configuration's conditions are satisfied. A configuration may require a specific class on the classpath, an enabled property, or the absence of an application-declared bean.

## Inspecting Spring AI Dependencies

### Using a BOM to Align Versions

Spring AI includes multiple modules: core abstractions, model providers, vector stores, document readers, and other integrations. These modules need to be managed with compatible versions.

With Maven, you can import the Spring AI BOM and declare starters without specifying individual versions:

```xml
<properties>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

`YOUR_COMPATIBLE_SPRING_AI_VERSION` is a placeholder. Choose a Spring AI release compatible with your Spring Boot version according to that release's compatibility matrix. Starter names may change across Spring AI generations; the example above uses the starter naming convention from newer releases. For older projects, use the exact artifact matching your installed version's documentation, and do not mix old and new starters.

With Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Do not upgrade `spring-ai-core` or an adapter individually using arbitrary version overrides. An adapter may call internal APIs of a core module from a different version; version mismatches can cause `NoSuchMethodError`, `ClassNotFoundException`, or bean creation failures.

### Inspecting the Dependency Tree with Maven

Basic command:

```bash
./mvnw dependency:tree
```

Filter dependencies related to Spring AI:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
```

View the effective POM to find dependency management or profiles taking effect:

```bash
./mvnw help:effective-pom
```

When reading the output, pay attention to:

- Whether the desired provider starter is present.
- Whether multiple `spring-ai-*` versions appear together.
- Which module pulls in an older version via transitive dependencies.
- Whether a dependency has `test` or `provided` scope when the application needs it at runtime.
- Whether there are unexpected exclusions or dependency management overrides.

### Inspecting Dependencies with Gradle

List the runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Find why a module was selected:

```bash
./gradlew dependencyInsight --dependency spring-ai-core --configuration runtimeClasspath
```

You can replace `spring-ai-core` with the provider module name or the specific module under suspicion. `dependencyInsight` reveals which version was selected and which dependency requested that version.

Do not inspect only the compile classpath. An application may compile successfully yet lack a dependency when packaged or run, especially if the dependency was placed in the wrong scope or configuration.

## Recognizing Common Dependency Errors

| Symptom | Common Meaning | Where to Check |
|---|---|---|
| `ClassNotFoundException` | A class was requested, but the classloader could not find it. | Missing dependency, wrong scope, or artifact absent from the runtime package. |
| `NoClassDefFoundError` | A class is unavailable when the JVM needs to load or initialize it; sometimes an earlier initialization failed. | Runtime classpath and the first initialization failure. |
| `NoSuchMethodError` | The class exists, but the method called by the code is missing in the running version. | Version mismatch between Spring AI modules or transitive libraries. |
| `NoSuchFieldError` | The class exists, but the expected field is missing. | Binary version conflict. |
| `UnsupportedClassVersionError` | Bytecode was compiled with a newer Java version than the runtime. | JDK used for building and JRE/JDK used for running. |
| Auto-configuration class-not-found error | A condition or configuration requires a library that is not present. | Starter, optional dependencies, and the condition report. |

`NoClassDefFoundError` is not always just a missing JAR. If a class fails during static initialization on the first attempt, the JVM may report this error on subsequent uses. Look for the first exception in the log, rather than fixing only the last line.

## Checking Spring Boot, Java, and Spring AI Compatibility

A dependency stack must align at least across:

- The Java version required by the Spring Boot release.
- The Spring Boot release.
- The Spring AI release and BOM.
- The Spring Framework version managed by Spring Boot.
- The starters/providers and transitive client libraries.

Do not upgrade Spring Framework independently of Spring Boot's dependency management without a clear requirement. Overriding it can introduce binary incompatibilities between Boot, Framework, and auto-configuration.

If an application uses multiple Spring AI starters, all of them should belong to the same release line managed by the BOM. Do not add a separate version to a single starter just to fix a compile error without inspecting the dependency tree.

## Checking Beans in the ApplicationContext

Once dependencies are correct, you need to verify that beans are created as expected. With Spring AI, types commonly injected by applications include:

- `ChatModel` for the chat provider.
- `ChatClient.Builder` to create a fluent client from the model.
- `EmbeddingModel` when using embeddings.
- `VectorStore` when using RAG.
- Other abstractions such as image, transcription, or speech models when the corresponding starter is configured.

Example configuring a client from a builder provided by auto-configuration:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

The example assumes the application has a single matching `ChatModel` and the Spring AI release in use automatically provides `ChatClient.Builder`. If there are multiple providers or multiple models, you need to identify the source bean with `@Qualifier` and build the corresponding client.

### Checking Beans by Type

You can use a smoke test to verify that the context contains the expected bean:

```java
@SpringBootTest
class AiContextSmokeTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void chatModelIsRegistered() {
        assertThat(applicationContext.getBeansOfType(ChatModel.class))
            .isNotEmpty();
    }
}
```

This test only confirms that at least one `ChatModel` exists; it does not prove that the provider can be called successfully or that credentials are valid. If the design requires exactly two models, check the bean names and count according to the application contract.

Do not invoke real models in every context smoke test. Separate bean configuration checks from integration tests that require network/provider access.

## Distinguishing Dependency Injection Errors

### `NoSuchBeanDefinitionException`

Spring cannot find a bean matching the requested type or name. Common causes include:

- The corresponding starter has not been added.
- Auto-configuration was excluded.
- A `@ConditionalOnClass` condition failed due to a missing class.
- A `@ConditionalOnProperty` condition failed because the property is missing, misspelled, or disabled.
- The bean is only declared under an inactive profile.
- The component or configuration class was not picked up by component scanning.
- The bean is configured under a different name or type than the injection point.

For example, if a service injects `ChatClient` but only `ChatModel` exists, you may need to create `ChatClient` via `ChatClient.Builder` or declare a `ChatClient` bean in your application configuration.

### `NoUniqueBeanDefinitionException`

Spring found multiple beans of the same type, and the injection point does not specify which bean to use. This commonly happens when an application registers multiple providers or multiple `ChatModel` beans.

Use `@Qualifier` to specify the exact bean:

```java
@Bean("primaryChatClient")
ChatClient primaryChatClient(
    @Qualifier("primaryChatModel") ChatModel model
) {
    return ChatClient.builder(model).build();
}
```

`@Primary` can designate a bean as the default choice, but it should not be used to mask the fact that the application needs explicit routing between models. For tasks requiring a specific model, `@Qualifier` is clearer and safer.

### `UnsatisfiedDependencyException`

This is usually a wrapper exception indicating that a bean could not be created because one of its dependencies could not be injected. Follow the `Caused by` chain to find the first bean or constructor that failed.

### `BeanCreationException`

Spring selected the bean to create, but initialization failed. The deeper cause may be an invalid property, missing credentials, an exception thrown by the constructor, a missing driver, or an internal dependency failing to initialize.

Do not draw conclusions solely from the outermost exception name. Find the root cause, bean name, and configuration condition that led to creating that bean.

## Reading the Condition Evaluation Report

Spring Boot can print the auto-configuration condition report when started with `--debug`:

```bash
./mvnw spring-boot:run -Dspring-boot.run.arguments=--debug
```

Or with Gradle:

```bash
./gradlew bootRun --args='--debug'
```

When running a JAR file:

```bash
java -jar app.jar --debug
```

`--debug` enables Spring Boot's condition report in the startup log. It is not a Java debugger mode and does not automatically enable all HTTP logs or provider payload logs.

The report typically contains the following sections:

- **Positive matches:** conditions that matched and whose corresponding configurations were applied.
- **Negative matches:** configurations that were not applied because one or more conditions did not match.
- **Exclusions:** auto-configurations that were excluded.
- **Unconditional classes:** configurations without standard conditions.

### How to Read a Negative Match

When you see a Spring AI auto-configuration under `Negative matches`, read the specific reason. Examples include:

- A required class is missing from the classpath.
- An enabling property is absent or has a different value than required.
- An existing bean caused `@ConditionalOnMissingBean` not to match.
- The active profile or environment configuration prevented the configuration branch from activating.

A negative match is not always an error. If the application declares a replacement bean, having auto-configuration back off via `@ConditionalOnMissingBean` may be the intended behavior. Compare the actual result against the expected architecture.

### Common Conditions

| Annotation | Meaning | Diagnostic Question |
|---|---|---|
| `@ConditionalOnClass` | Applies only when the class is on the classpath. | Is the required starter/module present at runtime? |
| `@ConditionalOnMissingClass` | Applies when the specified class is absent. | Is another library altering the configuration branch? |
| `@ConditionalOnProperty` | Based on a property and its value. | Are the property name, value, profile, and environment variable correct? |
| `@ConditionalOnBean` | Requires another bean to already exist. | Was the dependent bean registered beforehand? |
| `@ConditionalOnMissingBean` | Registers only if no matching bean exists yet. | Is a custom bean causing auto-configuration to back off? |
| `@Profile` | Registers only when the corresponding profile is active. | Which profiles are currently active? |

## Checking Properties and Profiles

Provider starters often require properties to create beans or select a model. Example configuration for an OpenAI adapter:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Property names and structure may differ by provider and Spring AI release. Check the reference documentation for the exact adapter you are using. Do not copy properties from one provider to another.

Check the following points:

- Is the running profile correct, e.g., `local`, `test`, or `prod`?
- Is the `application-{profile}.yml` file being loaded?
- Does the environment variable exist in the process running the application?
- Does the variable name match relaxed binding rules?
- Does the `${...}` placeholder resolve to a value?
- Is the property overridden by command-line arguments, environment variables, or config imports?
- Is the API key provisioned for the corresponding provider/model?

You can pass a profile at startup:

```bash
java -jar app.jar --spring.profiles.active=local
```

Do not print API keys to the console to inspect them. Verify their presence via your secret manager, confirm the variable is injected, and inspect categorized authentication errors. If property diagnostics are needed, display only present/absent status or values masked according to policy.

## Using Spring Boot Actuator to Inspect Beans and Conditions

Actuator provides diagnostic endpoints such as:

- `/actuator/beans`: list of beans in the ApplicationContext.
- `/actuator/conditions`: condition evaluation results.
- `/actuator/configprops`: bound `@ConfigurationProperties` details.
- `/actuator/health`: status of configured health indicators.

To use these endpoints, the application needs the `spring-boot-starter-actuator` dependency and must expose the corresponding endpoints. Example diagnostic configuration for an internal environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,beans,conditions,configprops
```

You can then inspect:

```text
GET /actuator/beans
GET /actuator/conditions
GET /actuator/configprops
```

Do not expose these endpoints publicly on the Internet. They can reveal bean names, application structure, property names, and configuration details. Protect them with Spring Security, network policies, a dedicated management port, or an internal profile. Verify `configprops` sanitization for your Spring Boot version and current configuration; do not treat default value masking as a reason to leave endpoints publicly open.

In production, enable only the endpoints that are strictly necessary and audit access. Do not enable `/actuator/env` or broader sensitive endpoints just for convenience in viewing configuration without proper protection controls.

## Checking Under Which Conditions a Bean Is Created

When a bean does not appear, combine three sources:

1. **Dependency tree:** confirm the classes and auto-configuration module are present at runtime.
2. **Condition report:** determine which conditions matched or did not match.
3. **Bean inventory:** confirm which beans actually exist along with their names and types.

Example: `ChatModel` is not created.

- If the provider starter is absent from the dependency tree, fix dependencies first.
- If the starter is present but auto-configuration does not appear, check packages/versions or exclusions.
- If the auto-configuration appears under `Negative matches`, read the specific condition.
- If the condition matched but the bean is missing, check for a deeper initialization failure or a bean that was replaced/renamed.
- If multiple `ChatModel` beans exist, fix injection using qualifiers or routing configuration.

Do not immediately declare a bean manually as soon as you see `NoSuchBeanDefinitionException`. Doing so may bypass a failing auto-configuration and produce an object missing required options, provider clients, or lifecycle handling.

## Checking Custom Configuration and Auto-Configuration Back-Off

Spring Boot often allows applications to replace default beans with custom-declared beans. Some auto-configurations use `@ConditionalOnMissingBean` to back off when a matching bean is already present.

This is useful when customization is needed, but it is also a common reason a default bean does not appear.

For example, an application declaring its own `ChatModel` bean can cause the provider auto-configuration to stop creating the default model. Check:

- Whether the custom bean has the expected type and qualifier.
- Whether the custom bean is created in the active profile.
- Whether multiple configuration classes register the same type of bean.
- Which bean is causing auto-configuration to back off.
- Whether `@Primary` and `@Qualifier` are consistent with service injection points.

Do not use `@Primary` indiscriminately just to make the application start when multiple models exist. If business logic needs models per task, create clearly named `ChatClient` beans and inject them by qualifier.

## Enabling Targeted Logging

When the condition report is not enough, you can increase logging for relevant packages during diagnosis:

```yaml
logging:
  level:
    org.springframework.boot.autoconfigure: DEBUG
    org.springframework.ai: DEBUG
```

Exact log levels and categories depend on the release. Do not leave `DEBUG` enabled long-term without reviewing log contents; some clients or integrations may log sensitive request metadata. Do not enable wire logging or HTTP body logging in production without a data-masking policy.

Prefer targeted logging: auto-configuration decisions, bean creation, and adapter errors. Once the root cause is found, restore log levels to normal operational settings.

## Distinguishing Startup Errors from Provider Call Errors

An application may start successfully and only fail on the first request to the provider. The two cases require different diagnostics:

| Timing | Example | What to Check |
|---|---|---|
| Startup | Failed to create `ChatModel` or `ChatClient.Builder`. | Dependencies, conditions, profiles, property binding, and bean graph. |
| Request time | 401/403 from the provider. | API key, permissions, project/account, and endpoint. |
| Request time | 404 model or deployment does not exist. | Model ID, deployment name, and region. |
| Request time | 429 or quota error. | Rate limit, quota, retry policy, and concurrency. |
| Request time | Timeout or DNS/connect error. | Network, proxy, endpoint, timeout, and provider health. |
| Response handling | JSON parsing or mapping error. | Output contract, converter, and schema. |

The existence of a bean does not prove that credentials are valid or that the endpoint is reachable. You can add an integration smoke test that calls the provider with non-sensitive data under a separate profile, but there is no need to invoke a real model on every production startup.

## Step-by-Step Diagnostic Workflow

When an application reports a Spring AI-related error, proceed in order:

1. **Identify when the error occurs:** build, startup, injection, or first request.
2. **Read the exception chain:** find the deepest `Caused by` and the first bean/class that failed.
3. **Check dependencies:** use dependency tree/insight to verify starters and versions.
4. **Check Java/Boot/AI compatibility:** ensure the BOM and runtime JDK match.
5. **Enable `--debug`:** read positive/negative matches for the relevant auto-configuration.
6. **Check profiles/properties:** confirm the right files, environment variables, and placeholders; never print secrets.
7. **Check the bean inventory:** inspect beans by type/name and injection qualifiers.
8. **Check custom configuration:** find application-declared beans causing auto-configuration to back off.
9. **If startup succeeds, check the request:** credentials, endpoint, model, quota, and network.
10. **Disable diagnostic logging:** keep necessary error codes and details, remove sensitive logs.

```mermaid
flowchart TD
    A[Spring AI error] --> B{When does the error occur?}
    B -- Build/runtime linkage --> C[Dependency tree and version alignment]
    B -- Startup/bean creation --> D[Exception chain + --debug]
    D --> E[Conditions + properties + profiles]
    E --> F[Bean inventory and qualifiers]
    B -- Provider request --> G[Credentials, model, endpoint, quota, network]
    C --> H[Fix and run smoke test]
    F --> H
    G --> H
```

## Testing Auto-Configuration

Beyond manual checks, you can write tests to catch configuration errors early.

### Context Smoke Test

```java
@SpringBootTest
class AiApplicationContextTest {

    @Autowired
    ApplicationContext context;

    @Test
    void expectedAiBeansExist() {
        assertThat(context.getBeansOfType(ChatModel.class))
            .isNotEmpty();
        assertThat(context.getBeansOfType(ChatClient.class))
            .containsKey("chatClient");
    }
}
```

This test is suitable when the application explicitly declares a `chatClient` bean with that name. If you only inject `ChatClient.Builder` and create clients per service, assert on the builder or the actual beans matching your design instead of applying this assertion verbatim.

### Checking Configuration in the Test Environment

- Use the `test` profile with dummy properties or a mock provider.
- Do not require production API keys in unit tests.
- Verify multiple models using bean names and qualifiers.
- Test auto-configuration back-off when a custom bean is present.
- Use a separate test for real provider configuration with secrets from a protected CI environment.
- Do not let tests depend on public provider endpoints on every build.

For custom auto-configurations written by your application, `ApplicationContextRunner` can evaluate conditions in a lightweight context and assert that beans appear or are skipped depending on properties/classpath. This is a useful way to test `@ConditionalOnProperty`, `@ConditionalOnClass`, and `@ConditionalOnMissingBean`.

## Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ChatModel` not found | Missing starter or unmet condition. | Check dependency tree and condition report. |
| `ChatClient.Builder` not found | Missing corresponding model/auto-configuration or different release API. | Check starter, positive/negative matches, and version docs. |
| Multiple `ChatModel` beans | Multiple providers or custom bean. | Use `@Qualifier`, create clients per model. |
| `NoSuchMethodError` | Spring AI module version mismatch. | Use a BOM for alignment and inspect dependencyInsight/tree. |
| Bean fails during initialization | Invalid property, credentials, or internal dependency. | Read the root cause and check profiles/properties. |
| Condition not met | Missing class, wrong property, or another bean already exists. | Read the reason in the `--debug` report. |
| App starts but provider returns 401 | Wrong credentials or missing permissions. | Check secret and provider permissions, do not modify beans. |
| App starts but model returns 404 | Incorrect model/deployment/region. | Verify model ID and endpoint. |
| Actuator endpoint missing | Starter not added, endpoint not exposed, or blocked by security. | Check dependency, exposure, and access rules. |

## Diagnostic Checklist

- [ ] Spring AI modules are managed by a compatible BOM.
- [ ] The provider starter is present on the runtime classpath.
- [ ] No Spring AI version is unexpectedly overridden.
- [ ] Java and Spring Boot align with the Spring AI release.
- [ ] Determined whether the error occurs at build, startup, or request time.
- [ ] Read the exception chain down to the root cause.
- [ ] Checked the Condition Evaluation Report using `--debug`.
- [ ] Profiles and provider properties are loaded properly; secrets are not logged.
- [ ] Required beans exist and injection is unambiguous.
- [ ] Checked custom beans and auto-configuration back-off.
- [ ] Actuator diagnostics are secured and exposed only within the required scope.
- [ ] Separate context smoke tests and provider integration tests exist.
- [ ] Sensitive diagnostic logging was disabled after troubleshooting.

## Key Takeaways

- Dependency trees verify libraries and versions; bean diagnostics inspect the ApplicationContext; the Condition Evaluation Report explains auto-configuration.
- Use the Spring AI BOM to keep modules compatible and inspect the runtime classpath, not just the compile classpath.
- `NoSuchBeanDefinitionException` usually relates to an unregistered bean; `NoUniqueBeanDefinitionException` is typically caused by multiple beans of the same type.
- `--debug` displays positive/negative matches and why conditions failed; a negative match can be the intended back-off behavior.
- Check profiles, properties, and environment variables before creating beans manually.
- The existence of a bean does not prove provider credentials, endpoints, or quotas are working.
- Actuator `/beans`, `/conditions`, and `/configprops` are useful but must be secured; do not expose them publicly.
- Diagnose in order: dependencies → conditions → properties → beans → provider request to pinpoint the exact failing layer.
