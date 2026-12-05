# Fail-Fast, Retry Libraries, and Retry Backoff Policies

When a Spring Boot application starts up and fetches configuration from Spring Cloud Config Server, the connection may fail because the server is not ready yet, the network is temporarily disrupted, or the Git backend is updating. The development team must decide whether the application should continue running with local configuration, fail startup immediately, or wait and retry connecting within a bounded period.

Spring Cloud Config Client provides two key mechanisms for this decision: **fail-fast** determines whether the application is allowed to start when remote configuration cannot be fetched; **retry** controls the number of retry attempts and the wait interval between attempts. Combining both mechanisms properly prevents starting a service with incomplete configuration while tolerating brief Config Server disruptions.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish optional Config Data imports from mandatory imports and legacy bootstrap mode.
- Configure fail-fast for Config Client according to the integration approach.
- Choose the retry dependency matching your Spring Cloud Config version.
- Configure `max-attempts`, `initial-interval`, `max-interval`, and `multiplier`.
- Explain exponential backoff and the impact of timeouts on total startup duration.
- Distinguish transient failures from configuration or authentication errors that require fixing.
- Combine retry with multiple Config Server addresses and test behavior when the server is unavailable.

## What Happens When Config Client Fails to Fetch Configuration?

During startup, Config Client calls Config Server to fetch property sources by application, profile, and label. If the call fails, the application needs a clear policy:

- **Allow continuation:** the application skips the remote source and uses local or default values. This is only safe when local configuration is sufficient for the application to operate properly.
- **Fail-fast:** the application aborts startup because centralized configuration is a mandatory requirement.
- **Retry then fail:** the application waits and retries a limited number of times. If the server is still unavailable after the configured limit, the application aborts startup.

```mermaid
flowchart TD
    A[Application starts up] --> B[Config Client calls Config Server]
    B --> C{Configuration fetched?}
    C -->|Yes| D[Load property sources]
    D --> E[Continue startup]
    C -->|No| F{Optional import?}
    F -->|Yes| G[Skip remote configuration]
    G --> E
    F -->|No / fail-fast| H{Retries remaining?}
    H -->|Yes| I[Wait per backoff]
    I --> B
    H -->|No| J[Startup fails]
```

Fail-fast and retry are commonly used together: retry handles transient disruptions that can resolve on their own, while fail-fast ensures the application does not keep running once all chances to fetch mandatory configuration are exhausted.

## Config Data Import: Optional or Mandatory?

For Spring Boot 2.4 and above, the default way to connect to Config Server is the Config Data API via `spring.config.import`.

Optional import:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "optional:configserver:http://localhost:8888"
```

The `optional:` prefix allows the application to continue starting up if Config Server is unreachable. This is appropriate when remote configuration is genuinely non-mandatory and local values can be used safely.

Mandatory import:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://localhost:8888"
```

When omitting `optional:`, Config Client cannot complete configuration loading if Config Server is unreachable. This is how fail-fast is expressed for Config Data import. There is no need to create `bootstrap.yml` for this Config Data flow.

For example, `order-service` requires production database addresses and payment connection details from Config Server. If starting with defaults or stale local values could cause the service to write data to the wrong place, a mandatory import is the sensible choice. For a banner or non-essential UI option, an optional import may be more appropriate.

## Legacy Bootstrap and the `fail-fast` Property

Older systems may use the bootstrap context. In that case, enable bootstrap via `spring-cloud-starter-bootstrap` or by setting `spring.cloud.bootstrap.enabled=true` via a system property or environment variable.

Example `bootstrap.yml`:

```yaml
spring:
  cloud:
    config:
      uri: http://localhost:8888
      fail-fast: true
```

In legacy bootstrap, `spring.cloud.config.fail-fast=true` tells the client to throw an exception and abort startup if it cannot retrieve configuration from Config Server. If set to `false`, the client can continue with local property sources.

The two configuration styles must be distinguished:

| Integration approach | How remote config is requested | How fail-fast is enabled |
|---|---|---|
| Config Data API | `spring.config.import=configserver:...` | Omit the `optional:` prefix |
| Legacy bootstrap | `spring.cloud.config.uri` in bootstrap context | `spring.cloud.config.fail-fast=true` |

Do not mix `bootstrap.yml`, `spring-cloud-starter-bootstrap`, and Config Data import out of habit. Identify which flow the project uses before configuring retry.

## Which Library Does Retry Need? Version Dependencies

This is an important detail when upgrading Spring Cloud Config. The retry mechanism changed in version 5.1:

| Spring Cloud Config version | Retry mechanism | Dependencies to add |
|---|---|---|
| Before 5.1, e.g. 4.3.x | Spring Retry | `org.springframework.retry:spring-retry` and `org.springframework.boot:spring-boot-starter-aop` |
| From 5.1 | Spring Framework retry support | No separate retry dependency required |

With the 4.x line, after setting `spring.cloud.config.fail-fast=true`, add the following two dependencies to Config Client:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.retry</groupId>
        <artifactId>spring-retry</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-aop</artifactId>
    </dependency>
</dependencies>
```

Let the compatible BOM manage the versions of these dependencies. Do not manually pick a Spring Retry version incompatible with the Spring Boot/Spring Cloud ecosystem the project is using.

Starting in Spring Cloud Config 5.1, retry is based on Spring Framework's retry support. Enable it with `spring.cloud.config.retry.enabled=true`; you do not need to add Spring Retry or AOP solely for Config Client retry. When upgrading from 5.0 or 4.x to 5.1, review and remove old assumptions about dependencies, and confirm retry configuration is explicitly enabled.

Without customization, the 5.1 documentation describes defaults of six total calls, an initial interval of 1,000 ms, and a multiplier of 1.1. `max-attempts` includes the initial call, so six calls equal one initial attempt and up to five retries. In deployments, explicitly set these values instead of relying on defaults that may change across release trains.

## Configuring Retry for Config Data API

Example for Spring Cloud Config 5.1:

```yaml
spring:
  application:
    name: order-service
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 8
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
      request-connect-timeout: 2000
      request-read-timeout: 5000
```

In this example:

- The import has no `optional:`, so Config Server is a mandatory source.
- `fail-fast: true` explicitly signals intent to abort startup when configuration cannot be retrieved.
- `retry.enabled: true` enables the retry mechanism in Spring Cloud Config 5.1.
- `max-attempts: 8` caps the total number of calls, including the initial attempt.
- `initial-interval: 1000` sets the initial wait interval to 1,000 ms.
- `multiplier: 1.5` multiplies the wait interval after each failure.
- `max-interval: 5000` caps the maximum wait interval at 5,000 ms.
- The two timeout properties set limits for connecting and reading the response; the unit is milliseconds.

Retry here serves Config Client fetching configuration during startup/Config Data resolution. It is not a shared retry policy for business HTTP calls between microservices; those calls need separate timeout/retry policies in their HTTP client or an appropriate resilience library.

For Spring Cloud Config before 5.1, keep the corresponding backoff configuration while adding `spring-retry` and `spring-boot-starter-aop`. Do not use `retry.enabled` as a general requirement for older versions if that release train's documentation does not define this property.

## Configuring Retry for Legacy Bootstrap

With legacy bootstrap and Spring Cloud Config 4.x, you can configure as follows:

```yaml
spring:
  cloud:
    config:
      uri: http://localhost:8888
      fail-fast: true
      retry:
        max-attempts: 8
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
```

Ensure `spring-retry` and `spring-boot-starter-aop` are on the classpath. With the Config Data API, use `spring.config.import` as shown in the previous section; do not copy bootstrap configuration verbatim into Config Data while ignoring import rules.

## Imports Declared in Profile-Specific Files

If `spring.config.import` is inside a profile file such as `application-prod.yml`, the retry properties needed when resolving that import must be passed as URL query parameters according to the Config Client guide.

Example:

```yaml
spring:
  config:
    import: "configserver:https://config.example.com?fail-fast=true&max-attempts=8&max-interval=5000&multiplier=1.5&initial-interval=1000"
```

In Config Client 5.1, enable `spring.cloud.config.retry.enabled=true` in configuration loaded before resolving the profile-specific import. The URL parameters above adjust fail-fast and backoff for that import. Check your exact version's documentation if using multiple import locations or per-server authentication settings.

Do not place usernames, passwords, or long-lived tokens in URL query parameters. URLs can appear in logs, diagnostic output, or deployment history. Use supported credential mechanisms and proper secret injection.

## How Does Exponential Backoff Work?

If many clients retry continuously at the same rate after an error, they can keep flooding Config Server right as it is recovering. Exponential backoff progressively increases the wait interval after each failure.

With this configuration:

- Initial interval: `I = 1,000 ms`
- Multiplier: `m = 1.5`
- Maximum interval: `M = 5,000 ms`

The wait interval after the $n$-th failure can be approximated by:

\[
T_n = \min(I \times m^{n-1}, M)
\]

Illustrative wait schedule:

| Wait # | Wait interval |
|---:|---:|
| 1 | 1,000 ms |
| 2 | 1,500 ms |
| 3 | 2,250 ms |
| 4 | 3,375 ms |
| 5 onward | 5,000 ms |

With `max-attempts: 8`, the client makes at most eight calls—that is, one initial attempt and up to seven retries. Total startup time also includes the time each request spends connecting/reading the response; therefore, you cannot simply sum the backoff intervals to deduce total startup timeout.

Some versions of Spring Retry support random exponential backoff to spread retry timing across multiple clients. However, `spring.cloud.config.retry.useRandomPolicy` has been marked deprecated in Spring Cloud Config 5.1. When upgrading, follow current documentation and avoid building new policies dependent on deprecated properties.

## Choosing a Sensible Retry Policy

There is no single set of values right for every system. Choose based on Config Server readiness time, network timeouts, and deployment requirements:

| Scenario | Configuration approach |
|---|---|
| Config Server typically starts a few seconds slower than clients | Fail-fast combined with a few retries and short backoff |
| Config Server depends on Git or a cloud backend that can have brief glitches | Increase retry time limit while keeping a clear overall cap |
| Many instances start simultaneously after node recovery | Use increasing backoff; consider jitter if supported by the version |
| Config Server is a mandatory production configuration source | Mandatory import or fail-fast; do not allow running with missing configuration |
| Remote configuration is supplementary and local defaults are tested | Can use optional import while monitoring skipped remote config events |

Do not set `max-attempts` too high to mask prolonged outages. An application that waits too long can stall rollouts, autoscaling, and recovery. Align startup budgets with your orchestration platform, readiness/liveness probes, and deployment timeouts.

## Retry Cannot Fix Configuration Errors

Retry is useful for errors likely to resolve on their own, for example:

- Config Server just started and has not opened its HTTP port yet.
- Temporary DNS or network connectivity failure.
- One Config Server instance is temporarily unresponsive.
- Git backend is recovering from a brief disruption.

Retry does not replace fixing persistent errors:

- Wrong URL or context path.
- Wrong username/password, expired token, or missing permissions (401/403).
- Wrong application, profile, label, or non-existent repository.
- Syntax errors in configuration files or invalid values.
- Misconfigured TLS certificate or truststore.

In these cases, retry only makes the application wait longer before failing. Read the root exception, HTTP status, and Config Server logs, and inspect network/authentication configuration.

## Combining Multiple Config Server Addresses

Retrying one endpoint and failing over to multiple Config Servers are two different layers of protection. With legacy bootstrap, you can declare multiple comma-separated URIs:

```yaml
spring:
  cloud:
    config:
      uri: http://config-a:8888,http://config-b:8888
      multiple-uri-strategy: connection-timeout-only
      fail-fast: true
```

By default, the client tries URIs in order until a request succeeds. `multiple-uri-strategy: connection-timeout-only` restricts switching to the next URI to cases where the server is down or the connection times out. A 401 or 500 error is not necessarily treated as a connection error that triggers failing over to another server.

With the Config Data API, multiple locations can be declared in `spring.config.import`. Locations are processed in order. When fail-fast is enabled, an error on the first location can stop the client immediately; if fallback is needed, design imports and error policies according to the documentation for your version. Do not assume `multiple-uri-strategy` on `spring.cloud.config.uri` applies identically to an import list.

## Timeouts and Total Startup Duration

Retry is only meaningful when each request has finite timeouts. If a connection lacks proper timeouts, a single attempt can hang for too long and make the entire retry schedule uncontrollable.

Commonly used properties:

```yaml
spring:
  cloud:
    config:
      request-connect-timeout: 2000
      request-read-timeout: 5000
```

Connection timeout limits the time to establish the connection. Read timeout limits the time spent waiting for response data after connecting. Concrete values should reflect network and backend latency. Calculate the startup budget including maximum request time multiplied by attempt count, backoff intervals, and profile resolution passes Config Data may execute.

If the application runs in Kubernetes or another orchestration platform, set startup/readiness probes and rollout timeouts wide enough for the retry policy. An overly short liveness probe can repeatedly kill a process waiting for Config Server, preventing retries from ever completing.

## Testing Fail-Fast and Retry

Test the following scenarios in a staging or test environment:

1. **Server ready:** application fetches configuration and starts normally.
2. **Server initially unready:** start the client first, then start Config Server; verify the client retries and proceeds once configuration is received.
3. **Server never becomes ready:** verify the client stops after `max-attempts` and logs clearly indicate the final error.
4. **Optional import:** stop Config Server and verify the application continues only when local configuration is sufficient to run safely.
5. **Wrong credentials:** verify retry is bounded, does not stall indefinitely, and logs indicate an authentication error.
6. **Multiple URIs:** break one endpoint while keeping the other running; verify fallback behavior per `multiple-uri-strategy` or import locations.
7. **Timeout:** delay server responses and verify wait times stay within the startup budget.

You can simulate an unready server by pointing to an unopened port in a local environment, for example:

```yaml
spring:
  config:
    import: "configserver:http://localhost:18888"
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 4
        initial-interval: 500
        max-interval: 1500
        multiplier: 2
      request-connect-timeout: 500
      request-read-timeout: 1000
```

This example uses the `retry.enabled` property from Config 5.1. For versions prior to 5.1, add the corresponding Spring Retry/AOP dependencies and omit `retry.enabled` if the release train does not support it. After testing, check logs to count attempts, wait times, and the final error.

## Operations and Observability

For retry to help in production, monitor:

- Startup failures caused by inability to fetch configuration.
- Config Server request success/failure rate and HTTP statuses.
- Connection time, response read time, and total startup duration.
- Average retry count, `max-attempts` exhaustion count, and instances requiring restart.
- Status of Config Server, Git backend, DNS, network, and secrets/credentials.

Do not log tokens, passwords, or secret contents in exceptions or diagnostic output. When Config Server is unavailable, distinguish client-side errors from backend errors so the operations team can fix the right layer.

## Conclusion

Fail-fast determines whether an application may start when centralized configuration cannot be retrieved. Retry helps tolerate transient disruptions using bounded attempts and controlled backoff. With Config Data API, mandatory imports are expressed by omitting `optional:`; with legacy bootstrap, use `spring.cloud.config.fail-fast=true`.

Retry dependencies depend on version: before Spring Cloud Config 5.1, Spring Retry and Spring AOP are required; from 5.1 onward, Spring Framework's retry support is used and enabled with `spring.cloud.config.retry.enabled=true`. Combine backoff, timeouts, multiple URIs, and an appropriate startup budget, and fix authentication or configuration errors rather than repeating requests guaranteed to fail.

## References

- [Spring Cloud Config Client – current 5.1 reference](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config Client – 4.3 reference](https://docs.spring.io/spring-cloud-config/reference/4.3/client.html)
- [Spring Retry](https://github.com/spring-projects/spring-retry)
