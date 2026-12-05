# Enabling `spring.modulith.runtime.verification-enabled`

Spring Modulith can verify the application module structure as soon as the application starts. As a result, an artifact with an invalid dependency, internal package access, or a cycle between modules will be rejected at startup, even when the artifact is started outside the normal test pipeline.

To enable this mechanism, the application needs the `spring-modulith-runtime` artifact on the runtime classpath and `spring.modulith.runtime.verification-enabled=true` configured. The property defaults to `false`, so merely adding the runtime library does not automatically cause the application to fail when violations exist. This lesson guides you through configuring the dependency, enabling the property, choosing target environments, and diagnosing startup failures caused by module verification.

## Objectives

After this lesson, you will be able to:

- Explain what runtime verification checks when Spring Boot starts up.
- Add `spring-modulith-runtime` with the proper runtime scope.
- Enable `spring.modulith.runtime.verification-enabled` via properties, YAML, profiles, or environment variables.
- Understand the default value and the conditions required for the verifier to be registered.
- Distinguish runtime verification from model tests using `ApplicationModules.verify()`.
- Ensure custom module detection is included in the production runtime.
- Diagnose startup failures caused by dependencies, module detection, or architectural violations.
- Integrate runtime verification into CI/CD and deployment workflows.

## What is runtime verification?

During development, teams often verify architecture with a test like:

```java
@Test
void verifiesApplicationModuleStructure() {
    ApplicationModules.of(Application.class).verify();
}
```

This test builds the module model from source and checks architectural rules. It is useful in CI, but only runs when the test task is executed.

Runtime verification brings the same module arrangement check into the application startup process. When enabled, Spring Modulith builds `ApplicationModules` from the running application and verifies the structure. If violations are detected, startup is aborted.

The default rules include:

- Dependencies between application modules must form a directed acyclic graph.
- A module may only access types in another module's exposed API packages; access to internal packages is rejected unless the module is configured as open.
- If `allowedDependencies` is declared, dependencies must adhere to the list of allowed modules or named interfaces.
- Additional classpath-based verifications, such as jMolecules DDD rules, may also be performed when the corresponding integration is present.

Runtime verification protects module structure when the application starts. It does not replace unit tests, integration tests, or business testing; it adds an architectural guardrail at startup.

## Two mandatory conditions to enable the verifier

Declaring the property alone is not enough. Both conditions must be met simultaneously:

1. The `spring-modulith-runtime` artifact must be on the runtime classpath so Spring Boot registers runtime support.
2. The `spring.modulith.runtime.verification-enabled` property must be set to `true` to register `RuntimeApplicationModuleVerifier`.

| Runtime artifact | Property | Result |
|---|---|---|
| Absent | `false` or `true` | No Spring Modulith runtime verifier |
| Present | `false` or not declared | Runtime support is loaded, but module verification does not run |
| Present | `true` | Verifier is registered and checks the module arrangement on startup |

The default value of `spring.modulith.runtime.verification-enabled` is `false`. Teams must enable it explicitly to avoid assuming that merely adding the dependency activates verification.

## Adding `spring-modulith-runtime`

With Gradle, declare it in the runtime scope:

```groovy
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

If the project uses `spring-modulith-starter-core`, this starter already pulls `spring-modulith-runtime` onto the runtime classpath. In that case, you do not need to declare the runtime artifact redundantly. Inspect the dependency tree of the exact Spring Modulith version you are using.

Use the Spring Modulith BOM or dependency management so artifacts share the same version. The runtime artifact must be present in the deployed artifact; a dependency that exists only in test scope will not enable the verifier in the production application.

## Enabling the property in `application.properties`

Add the following configuration to `src/main/resources/application.properties`:

```properties
spring.modulith.runtime.verification-enabled=true
```

When the application starts with `spring-modulith-runtime` on the classpath, Spring Boot auto-configuration registers runtime support and the verifier. If the module arrangement violates rules, startup fails instead of continuing with an invalid structure.

## Enabling the property in `application.yml`

If the project uses YAML, the equivalent configuration is:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

Only one effective configuration source is needed. If the same property is declared in multiple places, Spring Boot applies its property source precedence rules; check profiles, environment variables, and command-line arguments when the effective value differs from expectations.

## Enabling by profile or deployment environment

Teams can enable runtime verification in every environment or select a specific profile. For example, configure `application-verify.yml`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

Start the application with the profile:

```bash
java -jar application.jar --spring.profiles.active=verify
```

Another option is to enable it in the production or staging profile. The choice depends on how the team wants to manage risk:

- **Local development:** enable to detect invalid dependencies early right when running the application.
- **CI or deployment testing environments:** enable to verify the artifact can start with the actual runtime configuration.
- **Staging/production:** enable if the team wants every instance to refuse startup when the module arrangement is violated.

If enabled only in a dedicated profile, ensure the pipeline actually starts the application with that profile. An unused profile will not create a runtime gate.

## Enabling via environment variable

Spring Boot supports relaxed binding for environment variables. Property:

```text
spring.modulith.runtime.verification-enabled
```

According to Spring Boot's environment variable naming conversion rules, the hyphen in `verification-enabled` is removed rather than replaced with an underscore. Therefore, the exact variable name is:

```text
SPRING_MODULITH_RUNTIME_VERIFICATIONENABLED=true
```

Example running the application:

```bash
SPRING_MODULITH_RUNTIME_VERIFICATIONENABLED=true java -jar application.jar
```

In Docker or Kubernetes, you can declare this environment variable in container/deployment configuration. There is no need to rebuild the artifact just to toggle the setting across environments.

## How does Spring Modulith register the runtime verifier?

When `spring-modulith-runtime` is present, Spring Boot auto-configuration registers several runtime components:

- `ApplicationModulesRuntime` provides the application module model at runtime.
- `SpringBootApplicationRuntime` helps identify the main application class.
- `RuntimeApplicationModuleVerifier` verifies the module arrangement when the property is enabled.
- A listener for `ApplicationStartedEvent` invokes beans implementing `ApplicationModuleInitializer`, if the application declares any initializers.

The verifier is registered only when the property has the value `true`. This mechanism is conditioned by boolean configuration with `matchIfMissing=false`; hence omitting the property means the verifier does not run.

When the verifier finds violations, Spring Modulith throws `Violations` and Spring Boot halts startup. Spring Modulith's failure analyzer can provide root-cause analysis to make logs easier to read. Read the list of modules and dependencies in the message instead of merely increasing the log level or disabling the verifier.

## Which module detection does runtime verification use?

The runtime verifier needs to build the model from the packaged application. Therefore, any customization affecting module detection must be present in production sources or production configuration.

For example, if the project has a custom `ApplicationModuleDetectionStrategy`, the strategy class and its registration mechanism must be present in the runtime artifact. A strategy declared only in `src/test/java` can cause test models to see a different structure than the real application.

Check that:

- The root package and application class are recognized correctly by the runtime.
- `@ApplicationModule`, `@NamedInterface`, and `allowedDependencies` are present in production bytecode.
- Any custom detection strategy is on the runtime classpath and registered using the mechanism appropriate for the version.
- Additional package configuration or module metadata does not exist solely in the test source set.
- Deployment profiles do not override detection-related properties in a way that alters the model.

If model tests pass while runtime verification fails, one cause to investigate is whether the two environments use different module detection or classpaths.

## Example: an e-commerce application with an invalid dependency

Suppose the application has two modules:

```text
com.acme
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── JpaOrderRepository.java
└── shipping
    └── ShippingService.java
```

`ShippingService` directly imports `JpaOrderRepository` from `orders.internal`. The `orders` module has not exposed this repository as an API, so the dependency violates the boundary.

In tests, `ApplicationModules.of(Application.class).verify()` will detect the violation. If runtime verification is enabled, the same structure will also cause the application to fail on startup:

```properties
spring.modulith.runtime.verification-enabled=true
```

The fix is to expose a business API such as `OrderLookup` in the root package or a named interface of `orders`, and then have `ShippingService` depend on that contract. Once the module arrangement is valid, both the model test and the runtime verifier can complete successfully.

Runtime verification does not fix dependencies and does not automatically move classes. It only detects violations and refuses to run the application when the current structure breaks the rules.

## Combining runtime verification with CI

You should not wait until the production application starts to discover architectural errors. A pipeline can use both model tests and runtime verification:

```mermaid
flowchart TD
    Commit[Pull request / commit]
    Model[Model test: ApplicationModules.verify]
    Package[Build artifact]
    Startup[Start artifact with runtime verification enabled]
    Publish[Publish artifact]
    Deploy[Deploy]
    Commit --> Model --> Package --> Startup --> Publish --> Deploy
```

Model tests typically run early and quickly during the test task. After packaging, CI can start the artifact with the property enabled to confirm that the runtime classpath, production configuration, and module detection all work as expected. Only when the startup verification step succeeds should publishing or deployment proceed.

Runtime verification can also run in every environment when the application starts. The CI gate and the startup gate serve different roles:

| Gate | Timing | Value |
|---|---|---|
| Model test | During the test task | Early feedback on source structure and dependencies |
| Runtime verification | When Spring Boot starts | Verifies the deployed artifact, runtime classpath, and active configuration |

If you only use runtime verification, errors are discovered later than with model tests. If you only use model tests, the team has not verified that the actual runtime artifact loads runtime support and configuration properties properly.

## Diagnosing when the property has no effect

If the application still starts even when the team expects a violation, check in order:

1. **Dependency:** Is `spring-modulith-runtime` in the artifact's runtime dependency tree?
2. **Property:** Is the effective value actually `true`? Check `application.yml`, profiles, environment variables, and command-line arguments.
3. **Profile:** Is the profile containing the property actually activated in the running command?
4. **Artifact:** Does the deployed image or JAR contain the right dependencies and configuration?
5. **Module detection:** Does the runtime recognize the same root package and custom strategy as the model test?
6. **Violation:** Does the structure under test actually contain a violating dependency under the current APIs and module metadata?

If the application fails on startup after enabling the property, read the Failure Analysis section. Classify the error as a dependency cycle, internal package access, or disallowed dependency, then fix the source code or module metadata accordingly.

### Common issues table

| Symptom | Common cause | Resolution |
|---|---|---|
| Property is `true` but the verifier does not run | `spring-modulith-runtime` is missing from the runtime classpath | Add the artifact in runtime scope or use the appropriate starter-core |
| Dependency is present but the application starts when property is omitted | Default value is `false` | Enable the property explicitly |
| Works locally, staging does not run verification | Profile or environment variable is not configured | Check the effective configuration of the staging environment |
| Model test passes but runtime fails | Runtime uses a different classpath or module detection | Move metadata/strategy into production sources and synchronize dependencies |
| Startup fails with `Violations` | Dependency cycle or invalid API access exists | Fix boundaries, named interfaces, or allowed dependencies |
| Tests run the verifier but the artifact does not | Runtime artifact is only in test scope or not packaged | Inspect the artifact's runtime dependency tree |
| Property enabled but no messages appear | Current structure is valid or logs do not show details | Inspect the module model and adjust logging configuration if needed |

## Should it be enabled in production?

Runtime verification incurs structural analysis overhead at startup and can render the application unavailable if violations are found. That behavior is intentional: an instance should not serve traffic when its module arrangement fails to meet the established architectural rules.

A team may decide to enable it in production to ensure each instance self-verifies before serving. Consider:

- Whether the added startup time fits scaling and restart requirements.
- Whether the runtime artifact contains complete bytecode and metadata for analysis.
- Whether all instances run the same artifact version and module detection configuration.
- Whether the deployment platform properly handles startup failure status and keeps unready instances out of service.
- Whether model tests and CI startup checks already catch most violations before artifacts reach production.

If the team is not ready to enable it in production, you can enable it in CI or staging to verify artifacts before release. Regardless of the environment chosen, document where the property is managed and avoid letting differing profiles create ambiguous expectations.

## Implementation checklist

Before enabling runtime verification, confirm:

- [ ] `spring-modulith-runtime` is on the runtime classpath.
- [ ] Artifact versions are managed consistently with the Spring Modulith BOM.
- [ ] `spring.modulith.runtime.verification-enabled=true` is set in an active property source.
- [ ] Profiles or environment variables are passed correctly when running the artifact.
- [ ] Custom detection strategies and module metadata reside in production sources.
- [ ] The `ApplicationModules.verify()` model test runs in CI.
- [ ] CI can start the artifact with runtime verification enabled before publishing/deploying.
- [ ] The team knows how to read Failure Analysis when startup is rejected.

## Self-assessment exercise

A Spring Boot application has a passing `ApplicationModules.of(Application.class).verify()` model test. When deploying the image to staging, the team wants the application to self-verify its module arrangement before receiving traffic. After configuring the property, the application still starts even though the team intentionally created a dependency on an `internal` package in a test environment.

Answer the following:

1. Why might adding only `spring.modulith.runtime.verification-enabled=true` not be enough?
2. Which artifact must be present on the runtime classpath?
3. What is the default value of the property?
4. If a custom detection strategy resides only in the test source set, will the runtime verifier use it?
5. Which property sources and dependencies will you inspect in the staging image?
6. When the verifier detects a violation, what happens to startup and deployment?

One approach is to confirm the image includes `spring-modulith-runtime`, enable the property in the profile or environment variable that is actually activated, and move any custom detection strategy into production sources. When a violation exists, the runtime verifier throws `Violations` and Spring Boot halts startup. CI should run the model test and perform a test startup of the artifact with the same staging configuration before allowing deployment.

## Conclusion

To enable runtime verification, `spring-modulith-runtime` must be on the runtime classpath and `spring.modulith.runtime.verification-enabled=true` must be set; the property defaults to `false`. When activated, Spring Modulith verifies the module arrangement at startup and refuses to start if violations are detected. Keep module detection and metadata synchronized between tests and production, combining model tests in CI with startup verification on the artifact to protect boundaries from development through deployment.

## References

- [Spring Modulith Reference — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith Reference — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith API — `SpringModulithRuntimeProperties`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/SpringModulithRuntimeProperties.html)
- [Spring Modulith API — `SpringModulithRuntimeAutoConfiguration`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/SpringModulithRuntimeAutoConfiguration.html)
- [Spring Boot Reference — Externalized Configuration and Environment Variables](https://docs.spring.io/spring-boot/reference/features/external-config.html)
