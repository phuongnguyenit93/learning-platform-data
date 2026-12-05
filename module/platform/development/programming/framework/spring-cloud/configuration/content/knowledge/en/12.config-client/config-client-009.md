# Retry Parameters When the Import Is Placed in a Profile-Specific File

Spring Cloud Config Client typically needs to fetch configuration from Config Server right during application startup. When Config Server is still starting up, the network is unstable, or the connection is temporarily disrupted, the first request may fail even though the server will become ready a few seconds later. Retry helps the client try again using an increasing wait interval before concluding configuration cannot be fetched.

With Spring Boot Config Data, the client declares the Config Server configuration source using `spring.config.import`. When you want to configure retry for an import, the retry parameters must be placed directly on the import string as query parameters. If the import resides in a profile-specific file, such as `application-staging.yml`, those parameters also reside directly inside that file's `spring.config.import` value.

This point matters because Config Server cannot provide remote configuration before the import succeeds. If retry is placed only inside the remote configuration the client has yet to download, the client cannot use data it has not downloaded to know how to retry.

## 1. At What Stage Does Retry Occur?

When an application uses the Config Data API, Spring Boot reads initial configuration, identifies imported sources, and then requests Config Server to provide the Environment by application, profile, and label. If the request fails due to a transient error, the retry mechanism can try again before Config Data loading finishes.

Example startup flow:

```mermaid
flowchart TD
    A[Spring Boot starts up] --> B[Read application.yml and profiles]
    B --> C[Read spring.config.import]
    C --> D[Call Spring Cloud Config Server]
    D --> E{Configuration fetched?}
    E -->|Yes| F[Continue building Environment]
    E -->|No, retries left| G[Wait per backoff]
    G --> D
    E -->|Retries exhausted| H[Apply fail-fast or optional policy]
    F --> I[Initialize beans and application]
```

Retry in an import primarily handles fetching configuration during the Config Data loading phase. It does not automatically turn subsequent HTTP calls, refresh operations, or business queries into retried requests. Other runtime flows require their own retry policies.

## 2. Placing Retry Parameters Directly in `spring.config.import`

Example import from Config Server with retry:

```yaml
spring:
  config:
    import: "configserver:https://config.example.internal?fail-fast=true&max-attempts=8&initial-interval=1000&max-interval=5000&multiplier=1.5"
```

Meaning of the query parameters in the example:

| Parameter | Meaning |
|---|---|
| `fail-fast=true` | Requires configuration loading to fail explicitly if connection cannot be established after retries |
| `max-attempts=8` | Caps the number of connection attempts per the retry configuration |
| `initial-interval=1000` | Initial wait interval between attempts, in milliseconds |
| `max-interval=5000` | Upper bound of the wait interval, in milliseconds |
| `multiplier=1.5` | Multiplier applied to the wait interval after each attempt |

The wait interval increases by the multiplier factor without exceeding max interval. This gradual increase prevents many clients from repeatedly hitting Config Server at high frequency while the backend is recovering.

The values in the example are illustrative choices, not mandatory settings for every system. Choose attempt counts and wait intervals based on Config Server startup duration, network timeouts, the application's startup time budget, and deployment policy.

## 3. Placing the Import in Profile-Specific Configuration Files

Spring Boot can load profile-specific configuration files, such as:

```text
application.yml
application-development.yml
application-staging.yml
application-production.yml
```

If each environment uses a different Config Server or retry policy, you can place `spring.config.import` in the corresponding profile file. For example, `application-staging.yml`:

```yaml
spring:
  config:
    import: "configserver:https://config-staging.example.internal?fail-fast=true&max-attempts=8&initial-interval=1000&max-interval=5000&multiplier=1.5"
```

And `application-production.yml`:

```yaml
spring:
  config:
    import: "configserver:https://config.example.internal?fail-fast=true&max-attempts=12&initial-interval=1500&max-interval=10000&multiplier=2.0"
```

When the `staging` profile is active, Spring Boot loads the import in `application-staging.yml`; when the `production` profile is active, the import in `application-production.yml` is used. Each import string carries the retry parameters for that specific Config Server source.

Activate the profile from profile-independent configuration, an environment variable, or startup arguments, for example:

```bash
SPRING_PROFILES_ACTIVE=staging
```

Or:

```bash
java -jar order-service.jar --spring.profiles.active=production
```

Do not declare `spring.profiles.active` inside a profile-specific file such as `application-production.yml`; that file is only loaded after the profile has already been selected. The profile is the condition selecting the configuration, while retry parameters are options on the selected import.

## 4. Why Must Query Parameters Accompany the Import?

Config Data needs to know how to access Config Server while constructing the Environment. Retry properties placed in the remote source can only be read after the client has successfully connected and received configuration. Therefore, for a Config Data import, the reliable way to attach a retry policy to an import is to pass them directly in the import URL.

The example below is not how to configure retry for a Config Data import:

```yaml
spring:
  cloud:
    config:
      retry:
        max-attempts: 8
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
  config:
    import: "configserver:https://config.example.internal"
```

With the Config Data API, do not rely on `spring.cloud.config.retry.*` keys in the same file to replace query parameters on the import. Configure it directly like this:

```yaml
spring:
  config:
    import: "configserver:https://config.example.internal?fail-fast=true&max-attempts=8&initial-interval=1000&max-interval=5000&multiplier=1.5"
```

The `spring.cloud.config.retry.*` properties are commonly seen in guides using the legacy bootstrap mechanism. Distinguish the configuration style based on the initialization mechanism in use; do not mix the two models without checking documentation for the exact Spring Boot and Spring Cloud versions.

## 5. Dependencies Required to Enable Retry

Config Client retry relies on Spring Retry and Spring AOP. With Gradle, declare the corresponding dependencies:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
    implementation 'org.springframework.retry:spring-retry'
    implementation 'org.springframework.boot:spring-boot-starter-aop'
}
```

If the project uses Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.cloud:spring-cloud-starter-config")
    implementation("org.springframework.retry:spring-retry")
    implementation("org.springframework.boot:spring-boot-starter-aop")
}
```

Let the Spring Cloud BOM manage Spring Cloud library versions and use your project's appropriate dependency management for Spring Boot. Avoid pinning versions incompatible with the running release train.

Merely adding dependencies does not mean every error will be retried. The import must be configured with an appropriate fail-fast/retry policy, and the client must use the Config Data mechanism supported by the library version.

## 6. Choosing Attempt Count and Wait Intervals

A retry policy should balance giving Config Server time to recover against the maximum time the application is allowed to take starting up.

| Scenario | Selection approach |
|---|---|
| Config Server typically starts a few seconds slower than clients | Increase attempt count moderately and set a suitable initial interval |
| Internal network has brief interruptions | Use increasing backoff to avoid hammering the server |
| Git backend occasionally responds slowly | Set timeouts and max interval based on observed latency |
| Application runs in an environment requiring fast startup | Keep retry budget low and fail early when exceeding allowed time |
| Config Server is unavailable for an extended period | Retry only delays failure; address availability or decide on fallback |

Total retry time depends on the attempt count, per-request duration, wait intervals, and connection timeouts. For example, 8 attempts with a 10-second request timeout can take far longer than eight 1-second wait intervals. Therefore, account for both HTTP wait time and backoff intervals in your startup budget.

Do not raise `max-attempts` to a huge number to mask a lack of Config Server availability. Retry helps survive transient errors; it cannot fix wrong URLs, wrong DNS, expired TLS certificates, or invalid credentials.

## 7. `fail-fast` and the `optional:` Prefix

These two options govern how the application reacts when Config Server cannot supply configuration.

**Mandatory configuration:**

```yaml
spring:
  config:
    import: "configserver:https://config.example.internal?fail-fast=true&max-attempts=8&initial-interval=1000&max-interval=5000&multiplier=1.5"
```

The application retries according to the policy and then fails if mandatory configuration cannot be retrieved. This is suitable when remote config holds endpoints, policies, or values essential for the application to run safely.

**Optional configuration with designed fallback:**

```yaml
spring:
  config:
    import: "optional:configserver:https://config.example.internal?fail-fast=true&max-attempts=5&initial-interval=1000&max-interval=3000&multiplier=1.5"
```

The `optional:` prefix lets the application continue when the import source is unavailable according to Config Data rules. When you want to retry before skipping an optional source, still declare `fail-fast=true` and the retry parameters on the import; once attempts are exhausted, the optional policy decides whether the application can proceed according to your version's behavior. Test this combination on your actual release train. Only use it when local files or default values are sufficient for the application to work properly. Required keys must be validated before accepting traffic; if critical configuration is missing, the application should fail clearly rather than running with unsafe defaults.

Do not view `optional:` as a substitute for retry. Retry handles re-attempts while fetching the source; optional decides whether the application is permitted to continue when the source cannot be loaded. If configuration is mandatory, omit `optional:` and verify fail-fast.

## 8. Organizing Imports by Environment

With one Config Server per environment, the simplest approach is letting each profile-specific file declare its corresponding import. That way, endpoint and retry policy are selected alongside the active profile.

If an application needs multiple Config Data imports, each location can have its own optionality, endpoint, and retry requirements. Use the multi-location syntax supported by the running Spring Boot version, attach parameters to the right import string, and inspect property source ordering. Do not treat multiple Config Server imports as automatic failover or load balancing; explicitly design which source is authoritative and how to handle one source succeeding while another fails.

When placing imports in profile-specific files, keep URLs and retry policies aligned with their respective environments. For example, staging may use the staging endpoint and shorter wait times; production may have a different retry budget based on startup SLOs. Changes to retry policies should be reviewed alongside endpoint and fallback changes.

## 9. Common Errors

| Symptom | Common cause | Resolution |
|---|---|---|
| Client does not retry when Config Server starts slowly | Retry parameters placed in `spring.cloud.config.retry.*` instead of query params on Config Data import | Move `fail-fast` and retry parameters into the `spring.config.import` string |
| Profile-specific file is not applied | Profile is not activated or filename does not match | Check `SPRING_PROFILES_ACTIVE` and `application-{profile}.yml` naming |
| Client retries for too long before failing | `max-attempts`, timeout, or max interval is too large | Calculate startup budget and reduce retry budget accordingly |
| Application continues despite failing to fetch configuration | Import is marked `optional:` and local fallback allows startup | Check required keys and decide if the source is truly optional |
| Retry does not resolve `401` or `403` errors | Wrong credentials or permissions | Fix authentication/authorization; avoid pointless repeated requests |
| Client cannot connect even though URL is right | DNS, TLS, firewall, proxy, or timeout | Check network path and certificates from the application's actual runtime |
| Changing retry in remote config has no effect | Client needs retry policy before remote config is loaded | Place parameters on the local import selected before connecting |

When investigating, record the active profile, the selected import string, HTTP status, and attempt count. Do not write credentials or full configuration responses into logs. If you need to verify the server returns the right profile/label, use a safe API check and output only necessary metadata.

## 10. Complete Example for `order-service`

Suppose `order-service` uses a shared application name and differs only in the Config Server endpoint per environment.

`application.yml`:

```yaml
spring:
  application:
    name: order-service
```

`application-staging.yml`:

```yaml
spring:
  config:
    import: "configserver:https://config-staging.example.internal?fail-fast=true&max-attempts=8&initial-interval=1000&max-interval=5000&multiplier=1.5"
```

`application-production.yml`:

```yaml
spring:
  config:
    import: "configserver:https://config.example.internal?fail-fast=true&max-attempts=12&initial-interval=1500&max-interval=10000&multiplier=2.0"
```

Deploy staging with:

```bash
export SPRING_PROFILES_ACTIVE=staging
```

Deploy production with:

```bash
export SPRING_PROFILES_ACTIVE=production
```

When staging starts, it uses the staging Config Server with the configured 8-attempt max retry policy. Production uses the production endpoint with its own retry budget. Both still send the application name `order-service`; the profile is selected from the deployment environment and Config Server returns the corresponding configuration.

## 11. Deployment Checklist

Before rolling a retry policy into a live environment, verify:

- [ ] Project uses Config Data import and compatible Spring Boot/Spring Cloud versions.
- [ ] `spring.config.import` resides in the common file or appropriate profile-specific files.
- [ ] Retry parameters are attached directly to the import string as query parameters.
- [ ] Spring Retry and Spring AOP dependencies are present per the guide for your version.
- [ ] Profile is activated from a profile-independent configuration source.
- [ ] Decided whether Config Server is mandatory or optional.
- [ ] Total retry time fits within the startup budget.
- [ ] Tested slow server, timeout, 401/403, and DNS/TLS failure scenarios.
- [ ] Logs contain only necessary operational metadata, no credentials or response secrets.
- [ ] Mandatory keys are validated before the application accepts traffic.

## 12. Learning Outcomes After This Lesson

After this lesson, learners should be able to:

- Explain when Config Client executes retries while importing remote configuration.
- Write `spring.config.import` with retry query parameters.
- Place imports and retry policies in `application-{profile}.yml` appropriate for each environment.
- Distinguish Config Data API retry declarations from the legacy bootstrap mechanism.
- Explain the roles of `fail-fast`, `optional:`, max attempts, and exponential backoff.
- Choose a retry budget based on timeouts and allowed startup time.
- Diagnose cases where retry has no effect due to misconfiguration, missing dependencies, or authentication/network errors.

**Self-check:** `order-service` uses `application-production.yml` to import the production Config Server. Write an import string with `fail-fast=true`, a maximum of 10 attempts, an initial wait of 1 second, a maximum wait of 8 seconds, and a multiplier of 2.0. Explain why placing these parameters in remote config is too late, and when the `optional:` prefix can be used.
