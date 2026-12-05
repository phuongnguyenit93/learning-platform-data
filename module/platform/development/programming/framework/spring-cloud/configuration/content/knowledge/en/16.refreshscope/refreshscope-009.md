# Refresh Limitations in Spring AOT and Native Images

Spring Cloud Config helps applications fetch centralized configuration at startup and, in some models, refresh configuration while the application is running. `@RefreshScope`, the refresh endpoint, and Spring Cloud Bus are commonly used to update values without restarting the entire process. However, **Spring Cloud Context's dynamic refresh mechanism is not supported when applications use Spring AOT transformations or native images as specified in the Spring Cloud documentation**.

It is important to distinguish initial configuration loading from changing configuration after the application has started. An AOT/native application may still fetch configuration from Config Server during startup, depending on component versions and compatibility. However, you should not design applications around dynamically mutating the bean graph, rebinding, or recreating beans with `@RefreshScope` after startup in AOT/native environments.

## 1. How Do AOT and Native Images Change the Startup Model?

In a traditional Spring Boot JVM application, many framework tasks occur at runtime. Spring can scan the classpath, process annotations, create bean definitions, set up proxies, and initialize beans while the application runs.

With **Ahead-of-Time (AOT) processing**, Spring analyzes the application at build time and generates code or metadata to assist startup. The goal is to reduce runtime work, optimize startup, and support native compilation.

With **GraalVM Native Image**, the application is compiled into a native executable. The build process analyzes classes, methods, reflection, proxies, and resources that may be needed. Dynamic behaviors that are undeclared or unpredictable at build time may not be available as on a standard JVM.

| Model | Key Characteristics | Impact on Configuration |
| --- | --- | --- |
| Standard Spring Boot JVM | Many framework operations happen at runtime | Can use refresh mechanisms supported by Spring Cloud |
| Spring AOT on JVM | Part of configuration and initialization code is prepared at build time | Must follow AOT restrictions of the framework and libraries |
| Native image | Executable generated at build time under closed-world analysis | Cannot assume all dynamic bean/runtime changes are available |

Native image is not merely a faster way to package a JAR. It changes what the runtime can discover and instantiate. Therefore, features relying on mutating the context or bean definitions after build must be verified separately.

## 2. Why Is Dynamic Refresh Limited?

Spring Cloud Context provides `ContextRefresher` and `@RefreshScope` to update configuration in a running application. On a standard JVM application, refresh can update the `Environment`, publish events, and refresh targets of beans in refresh scope.

`@RefreshScope` typically works via a scoped proxy and target bean cache. When a refresh occurs, the current target can be evicted from the cache; the next call creates a new target and reads current configuration values. This mechanism relies on runtime bean lifecycle and dynamic bean management.

In AOT/native, Spring has already analyzed and prepared the application structure before the executable runs. Dynamically modifying bean structure or running a general context refresh workflow is outside the supported model. Consequently, Spring Cloud documentation requires disabling refresh scope when using Spring AOT transformations via:

```properties
spring.cloud.refresh.enabled=false
```

Or in YAML:

```yaml
spring:
  cloud:
    refresh:
      enabled: false
```

Set this property in configuration loaded at startup or in appropriate build/deployment configuration. Check your Spring Cloud version to confirm the exact features disabled. Do not assume that merely compiling into a native image will keep `@RefreshScope` working as on the JVM.

## 3. Separating Initial Configuration Loading from Post-Startup Refresh

A Config Client can fetch configuration from Config Server during the Config Data phase at application startup:

```yaml
spring:
  application:
    name: billing-api
  config:
    import: "configserver:https://config-server.internal:8888"
  cloud:
    refresh:
      enabled: false
```

This example demonstrates two independent concerns:

- `spring.config.import` declares the configuration source to load during startup.
- `spring.cloud.refresh.enabled=false` disables the refresh scope mechanism per AOT constraints.

If Config Server is unavailable at startup, the application still follows the declared import policy. A mandatory import causes startup to fail when the source cannot be loaded; the `optional:` prefix allows continuing with remaining sources if safe fallback exists.

Do not interpret disabling refresh scope as disabling the entire Config Client or making it impossible to read remote configuration at startup. Verify compatibility for your exact Spring Boot version, Spring Cloud release train, and native image packaging setup.

## 4. Features to Re-Evaluate in AOT/Native

| Feature | Standard JVM | AOT/Native |
| --- | --- | --- |
| Reading local config at startup | Supported | Supported per version's Config Data/AOT support |
| Fetching Config Server config at startup | Supported | Depends on version and dependency support; test the native executable |
| `@RefreshScope` to recreate targets after refresh | Usable when beans and versions support it | Not supported with Spring AOT transformations; disable refresh scope |
| General context/bean graph refresh | Bounded by bean types and framework | Do not assume availability after AOT transformation |
| Spring Cloud Bus broadcasting refresh events | Can broadcast and handle events | Events may be delivered, yet this does not make dynamic refresh supported in AOT/native |
| Instance restart/rollout | Supported | The appropriate and predictable way to update runtime configuration |

This table serves as an architectural guide. Exact support for Config Client, endpoints, AOT processing, and native runtime varies across versions. Consult your release train's compatibility matrix and documentation before finalizing build configuration.

## 5. Why Doesn't Spring Cloud Bus Solve This Limitation?

Spring Cloud Bus transmits events over a broker such as RabbitMQ or Kafka. A `RefreshRemoteApplicationEvent` can signal instances to check and refresh configuration.

In a standard JVM application, clients receiving the event can execute the supported refresh workflow. However, Bus only solves **signal distribution**; it does not change the runtime capabilities of the receiving application. If refresh scope and context refresh are unsupported in AOT/native, receiving a Bus event does not make beans dynamically recreatable.

For AOT/native applications, use events or pipelines to trigger a rollout of new instances rather than expecting `busrefresh` to mutate existing beans. If Bus remains enabled for other purposes, clearly separate supported event types from configuration refresh and do not advertise the endpoint as a runtime update mechanism for native executables.

## 6. Designing AOT/Native Applications Around Instance-Immutable Configuration

An easy-to-operate model treats configuration read at startup as fixed for the instance's lifetime. When changes are needed, the pipeline launches new instances with the same executable version receiving the new configuration revision, then replaces old instances via rolling deployment.

For example, Config Server stores:

```yaml
acme:
  billing:
    endpoint: https://billing-v2.internal.example
    connect-timeout: 4s
    retry:
      max-attempts: 5
```

When changing `connect-timeout` from `4s` to `6s`:

1. Review and merge the change into the configuration Git repository.
2. Select an explicit branch, tag, or commit label for the rollout.
3. Start new AOT/native instances; Config Client loads configuration during startup.
4. Check application, profile, label, and Git revision metadata, then verify bound values.
5. Wait for readiness and health checks on the new instances to pass.
6. Shift traffic to the new instances and retire the old instances.

This workflow creates a clear audit trail between application versions and configuration revisions. It also enables rollback by redeploying instances with a previously verified label/revision.

## 7. Configuration and Bean Example Without RefreshScope

For native applications, prefer standard `@ConfigurationProperties` to bind configuration at startup:

```java
@ConfigurationProperties(prefix = "acme.billing")
@Validated
public record BillingProperties(
        @NotNull URI endpoint,
        @NotNull Duration connectTimeout,
        @Min(1) int retryMaxAttempts
) {}
```

Register with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class BillingApplication {
    public static void main(String[] args) {
        SpringApplication.run(BillingApplication.class, args);
    }
}
```

The bean receives loaded values before the context finishes starting up. Do not put `@RefreshScope` on the bean if the application must respect AOT/native limitations. If configuration changes, deploy new instances to consistently rebind all configuration.

For values that change frequently without wanting application restarts, consider separating them as business data read via a service/API with an explicit runtime contract, rather than treating them as refreshable Spring bean configuration. For example, feature flags can be read from a dedicated flag service using a native-compatible client and a well-defined caching policy. This requires independent design, security, and testing.

## 8. Checking Dependencies and Configuration Before AOT Processing

Before building AOT or native images, audit components related to refresh:

- Search for `@RefreshScope` annotations on beans and configurations.
- Verify `spring.cloud.refresh.enabled` is set to `false` in configuration used for AOT.
- Confirm no pipeline or health check relies on `/actuator/refresh` or `/actuator/busrefresh` to update beans.
- Check Spring Cloud dependencies against the compatible release train.
- Identify beans requiring runtime proxies, reflection, or dynamic registration and verify whether AOT supports them.

You can search for annotations in source code using the project's search command, for example:

```bash
rg "@RefreshScope|RefreshScope|ContextRefresher|busrefresh" src
```

If the application has multiple modules, search across all modules actually packaged into the executable. After auditing, build the AOT and native image with your project's plugin/toolchain; do not infer that passing JVM tests guarantees identical native executable behavior.

## 9. Testing on JVM, AOT, and Native Executables

Maintain a dedicated test matrix because the three modes have different characteristics:

| Test | Standard JVM | AOT JVM | Native Image |
| --- | --- | --- | --- |
| Startup with local config | Yes | Yes | Yes |
| Loading Config Server via import | Test | Test | Test executable directly |
| Initial `@ConfigurationProperties` values | Test | Test | Test |
| Refresh endpoint updating Environment | Test per design | Do not rely on context refresh | Do not rely on context refresh |
| `@RefreshScope` recreating beans | Test on JVM if supported | Do not use in AOT transformations | Do not use in native per refresh limits |
| Instance rollout with new revision | Test | Test | Test |

Recommended testing procedure:

1. Build and run the standard JVM application to verify initial configuration.
2. Enable AOT processing, set `spring.cloud.refresh.enabled=false`, and rebuild.
3. Verify startup, binding, and validation in AOT mode.
4. Build the native executable using a compatible toolchain.
5. Run the native executable against a real Config Server or equivalent test environment.
6. Change the Git label/revision and start a new instance to verify the new configuration loads.
7. Test the rollout and rollback pipeline instead of calling refresh to update an old instance's beans.

Recorded artifacts should include JDK version, Spring Boot, Spring Cloud, native build toolchain, configuration Git revision, profile, label, and startup logs. Never put secrets into logs or test artifacts.

## 10. Common Pitfalls

| Symptom | Possible Cause | How to Resolve |
| --- | --- | --- |
| AOT build reports errors related to refresh scope | Refresh scope is still enabled or beans use unsupported features | Set `spring.cloud.refresh.enabled=false`, audit `@RefreshScope`, and rebuild |
| Native image runs, yet beans do not receive new values after refresh | Runtime refresh is unsupported in the AOT/native model | Use restart/rollout to load new configuration |
| Bus event published, yet instances do not change config | Successful event transport does not mean bean refresh is available | Use Bus to trigger rollouts or supported tasks |
| Config Server has new revision, yet old instances keep old values | Instances loaded configuration at startup and do not refresh at runtime | Launch new instances with the new revision |
| Native startup fails to fetch configuration | URI, DNS, TLS, credentials, or Config Client/version mismatch | Inspect startup logs, dependencies, and connectivity from the native environment |
| JVM run succeeds, yet native fails | Differences in AOT, reflection, proxies, resources, or runtime hints | Inspect native build reports and test the actual executable |

## 11. Security and Change Governance

With a restart/rollout model, new configuration is loaded during new instance startup. Therefore, pipelines must specify the permitted configuration revision and validate that source before shifting traffic.

- Protect Config Server with TLS and authentication.
- Grant minimal read credentials to Config Client; pass secrets via a secret manager or deployment platform.
- Attach the Git label/revision to release metadata for traceability.
- Verify validation and readiness before admitting new instances to serve traffic.
- Use rolling deployments to minimize disruption; prepare rollback to a known configuration revision.
- Do not let refresh endpoints or Bus events create the illusion that a native instance updated configuration when no underlying support exists.

## 12. Pre-Deployment Checklist for AOT/Native

- [ ] Confirm Spring Boot and Spring Cloud versions support AOT/native per project requirements.
- [ ] Locate and evaluate all `@RefreshScope`, `ContextRefresher`, and refresh endpoint usages.
- [ ] Set `spring.cloud.refresh.enabled=false` for AOT transformations per Spring Cloud guidance.
- [ ] Do not rely on `/actuator/refresh` or Spring Cloud Bus to recreate beans at runtime.
- [ ] Verify Config Client can load initial configuration at startup inside the native executable.
- [ ] Use `@ConfigurationProperties` and validation for startup configuration.
- [ ] Test new revisions by starting new instances.
- [ ] Set up readiness checks, rolling deployment, and rollback.
- [ ] Record application, profile, label, Git revision, and executable version.
- [ ] Secure credentials, endpoints, and configuration logs.

In Spring AOT and native image applications, treat Spring configuration as startup-time input. Config Server can still serve as the centralized configuration source at startup when supported by your versions and dependencies, yet dynamic refresh via `@RefreshScope` and context refresh is not a supported strategy. Organizing updates through new instances, readiness checks, and controlled rollouts yields far more predictable and traceable behavior.
