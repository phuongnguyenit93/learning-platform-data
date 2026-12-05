# Setup

## Inspecting Dependencies and Auto-Configuration on Startup Failure

When a Spring Boot application integrating Spring AI fails to start, the root cause usually lies in one of these layers: dependencies failing to resolve properly, incompatible libraries, inactive auto-configuration, missing or invalid provider properties, or missing/duplicate beans. Reading error signals accurately and inspecting layer by layer helps locate the root cause faster.

Spring AI provides abstractions such as `ChatModel`, `ChatClient`, `Prompt`, and `ChatResponse`. Provider starters bring the concrete integration onto the classpath and typically combine with Spring Boot auto-configuration to register required beans. Consequently, an application can compile cleanly yet fail at startup if the starter is missing from the runtime classpath, configuration conditions are not met, or the provider lacks valid configuration.

```mermaid
flowchart TD
    A[Application fails to start] --> B[Read full exception and deepest cause]
    B --> C{Which error category?}
    C -->|Resolution or linkage| D[Check BOM and dependency graph]
    C -->|Missing or duplicate bean| E[Check auto-configuration and component scan]
    C -->|Property binding or missing property| F[Check provider configuration and profile]
    C -->|Provider connectivity| G[Check endpoint, credentials, network]
    D --> H[Review condition evaluation report]
    E --> H
    F --> H
    G --> H
    H --> I[Fix one evidence-backed root cause]
    I --> J[Build, verify context, and restart]
    J --> K{Does the application work?}
    K -->|No| B
    K -->|Yes| L[Record verified configuration and outcome]
```

### 1. Read Startup Errors in Order

Spring Boot often wraps deep underlying errors inside generic exceptions such as `ApplicationContextException`, `BeanCreationException`, or `UnsatisfiedDependencyException`. The first line in the log may only state that startup failed; the concrete cause typically sits further down in the `Caused by` chain.

When examining logs:

1. Capture the complete stack trace from the failed startup, including all `Caused by` blocks.
2. Locate the deepest meaningful cause, then read backward up through the wrapping exceptions to see which bean or configuration triggered the failure.
3. Identify the failure stage: dependency resolution, application context creation, bean creation, property binding, or network call to the provider.
4. Note the bean name, class, property, or artifact mentioned in the error.
5. Change only one evidence-backed cause at a time and re-run to confirm.

Do not assume a provider failed simply because the outer exception contains the word "AI". For example, `NoSuchMethodError` usually points to mismatched library versions; `NoSuchBeanDefinitionException` indicates Spring could not find a matching bean; connectivity errors only appear when the application actually opens a connection or sends a request to the provider.

### 2. Classify Common Error Categories

| Symptom | Root cause to check first |
| --- | --- |
| `Could not resolve ...` or artifact not found | Wrong group/artifact/version, missing BOM import, or unreachable repository/network |
| `NoClassDefFoundError` or `ClassNotFoundException` | Missing runtime dependency, unintended exclusion, or artifact absent from the classpath |
| `NoSuchMethodError`, `NoSuchFieldError`, `AbstractMethodError` | Modules compiled against different API versions, overridden dependencies, or mixed release trains |
| `NoSuchBeanDefinitionException` | Bean not created, auto-configuration condition did not match, missing starter, or component outside scan scope |
| `NoUniqueBeanDefinitionException` | Multiple beans of the same type, common when registering multiple providers or declaring duplicate beans manually |
| `UnsatisfiedDependencyException` | Required injection bean does not exist or one of its dependencies failed to instantiate; inspect nested cause |
| `ConfigurationPropertiesBindException` or bind failure | Wrong property name, wrong type, wrong structure, or configuration incompatible with the version |
| HTTP 401/403 when calling the model | Invalid API key, missing permissions, wrong project/organization, or unsuitable credentials |
| HTTP 404 or model does not exist | Wrong endpoint, model identifier, or model not authorized by the provider |
| Timeout, DNS, or connection refused | Endpoint, proxy, DNS, firewall, TLS, network restriction, or provider service status |

One error can cascade into others. For example, a missing provider starter prevents `ChatModel` from being created, causing a service bean injecting `ChatClient` to fail. Fix the earliest root error first rather than adding manual beans to mask upstream failures.

### 3. Inspect the Maven Dependency Graph

First, confirm the Maven Wrapper runs on the intended JDK:

```bash
./mvnw -version
```

Then inspect the dependency tree and effective POM:

```bash
./mvnw help:effective-pom
./mvnw dependency:tree -Dscope=runtime -Dverbose -Dincludes=org.springframework.ai:*
./mvnw dependency:tree -Dscope=runtime -Dverbose -Dincludes=org.springframework:*,io.projectreactor:*
```

On Windows, use `mvnw.cmd` instead of `./mvnw`.

When reviewing the output, check:

- Whether the Spring AI BOM is imported under `dependencyManagement` with the intended release train.
- Whether the provider starter appears on the runtime classpath; declaring it only in `test` or `provided` scope can omit the dependency from packaged artifacts.
- Whether Spring AI modules are pulled at mismatched versions.
- Whether any dependency is marked `omitted for conflict`, excluded, or overridden by another parent/BOM.
- Whether direct version declarations for Spring Framework, Reactor, or Spring Boot-managed libraries skew the dependency set.

`help:effective-pom` shows the resolved Maven configuration after parent inheritance and profile activation. This helps when actual versions differ from what is visible in `pom.xml`. If a dependency fails to resolve, verify exact artifact coordinates and repositories before clearing caches.

### 4. Inspect the Gradle Dependency Graph

Verify Gradle's JVM and inspect runtime dependencies:

```bash
./gradlew -version
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-ai --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-boot --configuration runtimeClasspath
```

On Windows, use `gradlew.bat`.

`dependencies` shows the overall dependency tree; `dependencyInsight` explains why a module resolved to its current version and which dependency requested it. If a Spring AI version is unexpectedly upgraded or downgraded, examine the constraints, resolution strategies, platforms/BOMs, and transitive dependencies that introduced it.

With Gradle Kotlin DSL, importing the BOM via `platform(...)` is the standard way to manage a suite of Spring AI artifacts:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:SPRING_AI_PROVIDER_STARTER")
}
```

`SPRING_AI_PROVIDER_STARTER` is a placeholder, not an artifact name to copy verbatim. Replace it with the starter published in your release train. Starter naming conventions change across Spring AI generations; consult the documentation for your exact version rather than copying dependencies from an outdated guide.

### 5. Enable the Condition Evaluation Report

Spring Boot auto-configuration relies on conditions such as classpath classes, property values, existing beans, and application type. When debug mode is enabled, Spring Boot prints the **Condition Evaluation Report**, showing which auto-configurations matched (positive matches) and which conditions failed (negative matches).

You can run the application with the debug flag:

```bash
./mvnw spring-boot:run -Dspring-boot.run.arguments=--debug
```

Or with a packaged JAR:

```bash
java -jar app.jar --debug
```

In an IDE, add `--debug` to program arguments. You can also enable verbose logging for auto-configuration in development:

```yaml
logging:
  level:
    org.springframework.boot.autoconfigure: DEBUG
```

Condition names and details vary by Spring Boot and Spring AI version. Search the report for sections mentioning the model/provider configuration or the missing class, then read the specific reason: missing class on classpath, unset property, existing bean, or another unmet condition.

Examples of how to interpret it:

- If provider auto-configuration was skipped due to a missing class, check the starter and runtime dependencies.
- If it was skipped because a property was not set, check property names, active profiles, and configuration sources.
- If it was skipped because a bean of the same type already exists, inspect custom-declared beans and the `@ConditionalOnMissingBean` condition on the relevant configuration.
- If auto-configuration matched yet bean creation still failed, inspect the factory method exception or bound configuration properties.

Avoid enabling global DEBUG logging in production for routine diagnostics. Excessive logging increases volume and risks accidentally exposing configuration details.

### 6. Inspect the Actuator Conditions Endpoint

If the project already includes Spring Boot Actuator, the `conditions` endpoint exposes auto-configuration evaluation results over HTTP. In development, you can configure exposure as follows:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,conditions
```

When enabled and the application starts far enough to serve Actuator, you can inspect `/actuator/conditions`. This endpoint lets you inspect positive and negative matches without reading full startup logs.

Expose diagnostic endpoints only in appropriate environments and protect them with authentication, authorization, or network restrictions. Never expose internal configuration conditions, beans, or environment details to the public Internet. If the application crashes before the web server and Actuator start, use `--debug` and startup logs instead.

### 7. Diagnose Why ChatModel or ChatClient Was Not Created

`ChatClient` is a high-level API built on top of `ChatModel`. In supported Spring AI configurations, the provider starter and required properties allow auto-configuration to register the model and related beans. If injection fails, check in order:

1. Is the provider starter for the right release on the runtime classpath?
2. Is the artifact excluded, given the wrong scope, or involved in a version conflict?
3. Does the corresponding auto-configuration appear in the condition report?
4. Are classpath, property, and existing-bean conditions satisfied?
5. Are properties loaded from the active profile or intended config source?
6. Did an exception occur while instantiating a provider bean before `ChatClient` was created?

A few typical cases:

| Symptom | What to check |
| --- | --- |
| `ChatModel` not found | Check provider starter, auto-configuration match, and required properties |
| `ChatClient.Builder` not found | Verify Spring AI configuration creates `ChatModel` and client auto-configuration is active in the current release |
| Multiple `ChatModel` beans exist | Determine which provider to use; configure explicit beans or qualifiers at injection points |
| Custom bean disables auto-configuration | Check bean types and missing-bean conditions; confirm the custom bean is fully configured |
| App starts but model calls fail | Check properties, credentials, endpoint, model identifier, and connectivity; this is likely a runtime error rather than a bean creation error |

Do not add an empty `@Bean ChatModel` or construct `ChatClient` manually just to silence `NoSuchBeanDefinitionException`. Understand why the provider configuration failed to match first. If you genuinely need multiple providers or custom configuration, define clearly named beans and select the appropriate bean in your service.

### 8. Check Properties, Profiles, and Credentials

Spring Boot can load configuration from YAML/properties files, environment variables, command-line arguments, profiles, or secret stores. A value visible in `application.yml` is not guaranteed to be the effective value if another profile overrides it or a higher-priority config source takes precedence.

When verifying provider configuration:

- Confirm the active profile, such as `dev`, `test`, or `prod`.
- Match exact prefixes and property names against the documentation for your provider starter version.
- Verify required properties actually bind and hold non-empty values.
- Verify URL/endpoint, model identifier, timeouts, and options supported by the provider.
- Ensure credentials exist in the runtime process, container, or secret store; check environment variable names and secret read permissions.
- Never print API keys, access tokens, or full environment dumps in logs or stack traces.

Example illustrating environment variable references in `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Set the environment variable before running the application (PowerShell):

```powershell
$env:OPENAI_API_KEY = "<API_KEY>"
./mvnw spring-boot:run
```

The application reads the secret value from `OPENAI_API_KEY` and binds it to the provider property. Verify the exact prefix and property name in your release's documentation; do not assume all providers share the same naming. In deployment environments, prefer a secret store or the platform's secret management mechanism over committing keys in config files.

If a property is missing, auto-configuration may skip creating the model, or the model may be created only for requests to be rejected by the provider when called. Distinguish the two cases using the condition report and exception: bean creation failures typically occur at startup; HTTP authentication failures typically occur when dispatching a request.

### 9. Distinguish Configuration Errors from Provider Connection Errors

Some applications start up cleanly even when the provider endpoint is unreachable because network connections are only opened when the first request is sent. In that case, a clean context startup does not prove the AI integration works.

Run a smoke test in a test environment:

1. Confirm model/client beans are created.
2. Verify endpoint and credentials with a small request to an authorized model.
3. Configure reasonable timeouts and capture status codes and request correlation IDs if supported by the provider.
4. Distinguish authentication errors, quota/rate limits, unavailable models, timeouts, and network errors.
5. Never retry indefinitely; apply bounded retries only for appropriate transient errors.

Never log sensitive prompt contents or credentials. When testing network reachability, use the configured hostname and endpoint, verifying DNS/TLS/proxy/firewall from the exact environment running the application. Reachability from a developer machine does not guarantee reachability from a container or CI runner.

### 10. Commonly Overlooked Causes

**Component scan misses application packages.** `@SpringBootApplication` defines the default root package for component scanning. If a service or configuration resides outside that package tree, beans may go undetected. Place the main class in an appropriate root package or explicitly declare scan packages.

**Different profiles between local and CI.** A local workstation may have config files or environment variables that CI lacks. Record the active profile and validate required properties in each environment.

**Multiple providers on the classpath.** Multiple starters can create multiple model beans. Single-type injection then becomes ambiguous. Select a specific provider via explicit bean configuration or qualifiers with clear names.

**Custom beans alter conditions.** Auto-configuration typically backs off when a matching bean already exists. A custom bean missing properties or registered prematurely can prevent default configuration from running as expected. Compare the condition report before and after adding custom beans.

**Java version mismatch between build and runtime.** Building with a newer JDK while running in an older container runtime can trigger class version errors or missing API failures. Check `java -version`, Maven/Gradle JVMs, and base images.

**Artifact names change across releases.** Starter names and property prefixes can evolve across Spring AI generations. Using dependency snippets from documentation for a different release is a frequent cause of invalid coordinates or broken configuration.

### 11. Practical Diagnostic Workflow

When encountering a new startup failure, follow this checklist:

1. **Gather evidence:** save the full stack trace, JDK version, active profile, launch command, and failure stage; mask credentials and sensitive data.
2. **Identify the failure layer:** dependency resolution, linkage, bean creation, property binding, or provider connectivity.
3. **Inspect dependencies:** review Maven effective POM/tree or Gradle dependency insight; verify the BOM, starter, and runtime scope.
4. **Enable the report:** run with `--debug` or inspect Actuator `conditions` if the endpoint is safe and available.
5. **Cross-check conditions:** find why auto-configuration was skipped or why a bean factory method failed.
6. **Verify configuration:** confirm active profile, property prefixes, credentials, endpoint, and model identifier.
7. **Apply the smallest fix:** adjust the specific problematic dependency, property, or bean configuration.
8. **Verify:** run the build, context tests, application startup, and a single AI smoke test call.
9. **Document the outcome:** record the verified version set, non-secret configuration, and reproduction command for future reference.

If the error persists, build a minimal reproducer containing only Spring Boot, the Spring AI BOM, one provider starter, and minimal configuration. Remove unrelated dependencies or config step by step to isolate the conflicting component. Do not wipe all caches or change multiple versions at once without evidence pointing to caching or multiple dependencies.

### Summary of Symptoms and Actions

| Inspection layer | Tool or evidence | Goal |
| --- | --- | --- |
| Dependency | Maven `effective-pom`, `dependency:tree`; Gradle `dependencies`, `dependencyInsight` | Confirm exact artifacts, versions, and runtime scope |
| Auto-configuration | `--debug`, Condition Evaluation Report, Actuator `conditions` | See which configurations matched and why others were skipped |
| Bean | Stack trace, bean name/type, component scan, qualifiers | Identify missing, duplicate, or failing beans |
| Property | Active profile, bound configuration, environment variables, secret store | Confirm the exact values the application actually receives |
| Provider runtime | HTTP status, endpoint, timeout, DNS/TLS, and quota | Separate configuration errors from service or network errors |
| Verification | Build, context tests, startup, and smoke test | Ensure the fix resolves the root cause rather than hiding symptoms |

When integrating Spring AI into Spring Boot, the dependency graph determines which classes and auto-configurations are present; the condition evaluation report explains why beans were or were not created; and provider configuration determines whether real requests can be sent. Combining these three sources of evidence enables systematic diagnosis, application recovery, and reproducible dependency sets.
