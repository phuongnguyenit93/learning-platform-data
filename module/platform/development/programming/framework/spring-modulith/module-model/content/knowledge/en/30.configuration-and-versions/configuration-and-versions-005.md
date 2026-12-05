# `spring.modulith.runtime.verification-enabled`

`spring.modulith.runtime.verification-enabled` is a Boolean property that controls whether Spring Modulith verifies the application module arrangement when a Spring Boot application starts up. When the property is set to `true` and `spring-modulith-runtime` is present on the runtime classpath, Spring Boot auto-configuration registers `RuntimeApplicationModuleVerifier`. The verifier checks the module model; if an architectural violation is detected, startup is aborted.

This property defaults to `false`. Therefore, merely adding the runtime artifact does not automatically enable verification. Teams must explicitly configure the property in the environments where it should apply.

## 1. Exact Meaning of the Property

The property's full name is:

```text
spring.modulith.runtime.verification-enabled
```

This is an on/off toggle for runtime module verification:

| Value | Behavior |
| --- | --- |
| `true` | If `spring-modulith-runtime` is on the runtime classpath, the runtime verifier is registered to check the module arrangement at startup |
| `false` | The runtime verifier is not registered; the application can still use other Spring Modulith runtime support |
| Not declared | Uses the default `false` |

The property only controls the runtime verifier. It does not enable a module detection strategy, create modules, modify the dependency graph, or run `ApplicationModules.verify()` inside JUnit. It decides whether to perform the module arrangement verification step during application startup.

## 2. Default Value Is `false`

Spring Modulith 2.2.0 documents this property in the configuration properties table with a default value of `false`. Auto-configuration also uses a Boolean condition with `matchIfMissing = false`, meaning the verifier is created only when the property is explicitly set to `true`.

This lets a project choose when to introduce runtime verification into operations. A codebase may already use `ApplicationModules.verify()` in architecture tests without enabling startup checks yet. In that setup, CI still verifies the architecture via tests, while the runtime application does not yet have a startup guard.

Do not infer that the property is enabled just because the runtime dependency exists. Verify both conditions: the artifact is on the runtime classpath and the property has an effective value of `true`.

## 3. Prerequisite: The Runtime Artifact Must Be on the Classpath

The property does not install runtime support by itself. With Gradle, you can add the dependency:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-runtime")
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
```

If the application already uses `spring-modulith-starter-core`, that starter pulls `spring-modulith-runtime` into the runtime dependency graph. Inspect the dependency graph before declaring it directly to avoid adding unnecessary dependencies.

The `runtime` scope is appropriate when the application only needs runtime support. If the artifact is only in the test scope, setting the property in production configuration cannot activate auto-configuration in production because the runtime support classes are absent from the deployed classpath.

## 4. Enabling the Property with YAML

In `application.yml`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

The nested structure corresponds to the full key:

```text
spring.modulith.runtime.verification-enabled=true
```

If you want to disable it explicitly:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: false
```

When unconfigured, Spring Modulith uses `false`. Explicitly writing `false` can be helpful in profiles where intent should be clear, though it is not required if the team accepts the default.

## 5. Enabling with `application.properties`

If the project uses properties files, declare a single line:

```properties
spring.modulith.runtime.verification-enabled=true
```

To disable:

```properties
spring.modulith.runtime.verification-enabled=false
```

Do not use abbreviated names or custom aliases. The canonical kebab-case property keeps configuration consistent across YAML, properties, command line, and environment variables.

## 6. Enabling per Environment Profile

A common choice is differing configuration between local development and deployed environments. For example, `application.yml` keeps the default off:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: false
```

In `application-staging.yml`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

In `application-production.yml`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

When the `staging` or `production` profile is activated, profile-specific configuration can override the value from the common configuration file according to Spring Boot's externalized configuration rules.

If using a multi-document YAML file, you can bind profiles with `spring.config.activate.on-profile`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: false
---
spring:
  config:
    activate:
      on-profile: staging
  modulith:
    runtime:
      verification-enabled: true
```

Verify that the profile is actually activated in the deployment environment. Having an `application-production.yml` file exist does not mean Spring Boot automatically loads it if the `production` profile is not active.

## 7. Overriding via Command-Line Argument

Spring Boot allows passing properties directly when running the application:

```bash
java -jar shop.jar --spring.modulith.runtime.verification-enabled=true
```

To disable for a single run:

```bash
java -jar shop.jar --spring.modulith.runtime.verification-enabled=false
```

Command-line properties take precedence over properties loaded from configuration files. Thus, if the YAML file sets `true` but the startup command passes `false`, the effective value will be `false`.

This is useful when diagnosing configuration, though it can also cause surprises in deployment scripts. Check the process command line and arguments passed by containers or orchestrators when the property does not behave as expected.

## 8. Using an Environment Variable

Spring Boot supports relaxed binding from environment variables. To convert a canonical property into an environment variable name:

1. Replace dots `.` with underscores `_`.
2. Remove hyphens `-`.
3. Convert everything to uppercase.

Therefore:

```text
spring.modulith.runtime.verification-enabled
```

maps to:

```text
SPRING_MODULITH_RUNTIME_VERIFICATIONENABLED=true
```

Note: the hyphen between `verification` and `enabled` is removed; do not replace it with another underscore. The name `SPRING_MODULITH_RUNTIME_VERIFICATION_ENABLED` does not follow the canonical conversion rule described by Spring Boot.

Environment variables fit containers and deployment platforms where configuration is passed through the environment. Check the exact variable name and Boolean value (`true` or `false`) if the verifier is not activated.

## 9. How Does the Property Activate the Verifier During Startup?

When `spring-modulith-runtime` is present, Spring Boot auto-configuration registers Spring Modulith's runtime components. `RuntimeApplicationModuleVerifier` is registered only when the property evaluates to `true`.

Overall flow:

```text
Application starts up
        |
        v
Spring Boot loads Environment
        |
        v
Check spring.modulith.runtime.verification-enabled
        |
        +---- false / missing ----> Do not register runtime verifier
        |
        +---- true ---------------> Register RuntimeApplicationModuleVerifier
                                      |
                                      v
                              Build application module model
                                      |
                                      v
                              Verify module arrangement
                                      |
                         +------------+------------+
                         |                         |
                     Violation                   Valid
                         |                         |
                         v                         v
                  Abort startup             Continue startup
```

The verifier checks the module arrangement and causes application startup to fail if an architectural violation is found. This is a startup guard, not a continuous monitoring mechanism after the application is already running.

## 10. This Property Does Not Replace Architecture Tests

Architecture tests typically call `ApplicationModules.verify()` in JUnit. The runtime property triggers verification during application startup. The two mechanisms have different timing and purposes:

| Mechanism | When it runs | How it is triggered |
| --- | --- | --- |
| Architecture test | Locally or in CI during test execution | Test calls `ApplicationModules.verify()` |
| Runtime verification | During application startup | Runtime artifact present and property is `true` |

Keep architecture tests in CI so developers catch violations before packaging. Runtime verification adds an extra layer of protection for the actual artifact booted in the deployment environment.

The property does not cause tests to run automatically and does not replace custom assertions in architecture tests, such as verifying the expected set of modules when using an explicit or custom detection strategy.

## 11. Distinguishing from Other Runtime Properties

Spring Modulith has properties under the same `spring.modulith.runtime` prefix, but they control different features:

| Property | Role |
| --- | --- |
| `spring.modulith.runtime.verification-enabled` | Verifies the application module arrangement at startup |
| `spring.modulith.runtime.flyway-enabled` | Enables Flyway customization to execute migrations per module and dependency order |

Enabling `verification-enabled` does not automatically enable module-specific Flyway migrations. Enabling `flyway-enabled` also does not automatically enable runtime module verification. If the application needs both features, configure each property for its intended purpose.

This property also does not replace `spring.modulith.detection-strategy`. The detection strategy determines which packages are recognized as modules; `verification-enabled` determines whether to verify the detected arrangement at startup.

## 12. Synchronizing Custom Detection Strategies Between Tests and Runtime

If the application uses a custom `ApplicationModuleDetectionStrategy`, the strategy class and related markers must reside in production sources for runtime support to use them. If the strategy only lives in `src/test/java`, architecture tests might detect modules one way while the runtime verifier lacks the same configuration.

Example properties selecting a custom strategy:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
spring.modulith.runtime.verification-enabled=true
```

The two properties have distinct responsibilities:

- `detection-strategy` selects how the module arrangement is built.
- `runtime.verification-enabled` requests verifying that arrangement at startup.

Place custom strategies and package annotations in the production source set, while maintaining completeness tests to confirm module roots are detected as expected.

## 13. Checking the Effective Value When Configuration Has No Effect

If the runtime verifier does not run, inspect the property value that Spring's `Environment` actually sees. You can read it directly in a diagnostic bean:

```java
package com.acme.shop.diagnostics;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
class ModulithConfigurationDiagnostics {

    private static final Logger log =
            LoggerFactory.getLogger(ModulithConfigurationDiagnostics.class);

    @Bean
    ApplicationRunner logRuntimeVerificationSetting(Environment environment) {
        return args -> {
            boolean enabled = environment.getProperty(
                    "spring.modulith.runtime.verification-enabled",
                    Boolean.class,
                    false
            );

            log.info("Spring Modulith runtime verification enabled: {}", enabled);
        };
    }
}
```

The snippet above logs the effective value after the Spring `Environment` has been constructed. Because `ApplicationRunner` only runs once the application has passed earlier startup steps, if the runtime verifier aborts startup the runner might not be invoked. In that case, check configuration sources, active profiles, environment variables, command-line arguments, or the Spring Boot condition evaluation report.

In environments with Actuator, the `env` and `conditions` endpoints can help diagnose property sources and auto-configuration conditions. Only expose necessary endpoints and secure them according to operational policy; do not expose the entire environment publicly.

## 14. Common Reasons the Verifier Is Not Activated

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Set to `true` but no runtime verification runs | Missing `spring-modulith-runtime` on the runtime classpath | Inspect the dependency graph of the packaged artifact |
| Runtime artifact is present, yet verifier is not registered | Property is missing or effective value is `false` | Check defaults, YAML indentation, profiles, and overriding property sources |
| Works locally, does not run on staging | Different profiles or environment variables | Check active profiles and environment variable names |
| YAML looks correct, yet property does not bind | Wrong indentation level or misspelled key | Compare against `spring.modulith.runtime.verification-enabled` |
| Environment variable has no effect | Used an underscore instead of removing the hyphen in the variable name | Use `SPRING_MODULITH_RUNTIME_VERIFICATIONENABLED` |
| Architecture test passes, but startup fails | Runtime and tests detect different module models, or runtime artifact has different config | Synchronize detection strategy, production sources, and configuration |
| Startup fails after enabling the property | Module arrangement contains an architectural violation | Read the diagnostic output to fix dependencies, package boundaries, or allowlists |

## 15. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| The property defaults to `true` | The default in Spring Modulith 2.2.0 is `false` |
| Adding the runtime artifact is enough | You must also set the property to `true` to register the verifier |
| The property builds the module model | Module detection builds the arrangement; the property only enables the verification step at startup |
| The property enables `ApplicationModules.verify()` in all tests | It controls the runtime verifier, not JUnit architecture tests |
| `verification-enabled` and `flyway-enabled` are the same | One property verifies the module arrangement, while the other customizes Flyway migrations |
| The property only logs warnings | Violations cause the runtime verifier to abort startup |
| The environment variable is `SPRING_MODULITH_RUNTIME_VERIFICATION_ENABLED` | Spring Boot removes hyphens when converting canonical properties into environment variables |
| Disabling runtime verification means modules are no longer checked | Architecture tests can still invoke `ApplicationModules.verify()` independently |

## 16. Key Takeaways

`spring.modulith.runtime.verification-enabled` is a Boolean property that enables runtime module verification. Its default value is `false`. For the verifier to work, the application needs `spring-modulith-runtime` on the runtime classpath and the property set to `true` via YAML, properties, profiles, command line, or environment variables. When enabled, Spring Boot auto-configuration registers `RuntimeApplicationModuleVerifier`; if the module arrangement has a violation, startup is aborted.

This property only controls verification at startup. It does not decide how modules are detected, does not enable module-specific Flyway migrations, and does not replace architecture tests in CI. When using a custom detection strategy, place the strategy in production sources so tests and runtime build the same module model. If the verifier does not run, check the runtime dependency, the effective property value, active profiles, and any overriding configuration sources.

## References

- [Spring Modulith 2.2 — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith 2.2 — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith API — `SpringModulithRuntimeAutoConfiguration`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/SpringModulithRuntimeAutoConfiguration.html)
- [Spring Boot — Externalized Configuration and Environment Variables](https://docs.spring.io/spring-boot/reference/features/external-config.html)
