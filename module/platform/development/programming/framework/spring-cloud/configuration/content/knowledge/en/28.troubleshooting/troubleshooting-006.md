# Startup Failures Due to `optional`, `fail-fast`, `retry`, or `timeout`

Spring Cloud Config Client usually fetches remote configuration during application startup. If Config Server is not ready yet, the network is disrupted, authentication fails, or the Git backend cannot read the repository, configuration loading can slow down or fail Spring Boot startup.

The `optional`, `fail-fast`, `retry`, and `timeout` options control how the application reacts to these failures. They address different concerns: `optional` allows skipping an unavailable configuration source under Config Data; `fail-fast` determines whether startup stops when configuration cannot be retrieved in modes that support it; `retry` retries recoverable errors; and `timeout` caps waiting time. Misconfiguration can cause the application to start up with unsafe default values or wait too long before reporting an error.

## 1. Classify the Error Before Changing Configuration

When an application fails to start because of Config Server, first identify which layer failed:

| Layer | Error Examples | Common Symptoms |
|---|---|---|
| DNS/network | Hostname cannot be resolved, connection refused, route blocked | Cannot establish a TCP connection to Config Server. |
| TLS | Untrusted certificate, hostname mismatch, handshake failure | Host is reachable, but HTTPS handshake fails. |
| HTTP/authentication | `401`, `403`, expired token, or wrong credentials | Config Server returns an HTTP response rejecting the caller. |
| Config Server | Server overloaded, request processing failure, or `5xx` responses | Endpoint is reachable, yet requests fail. |
| Backend repository | Git server unreachable, wrong Git credentials, missing branch/label | Config Server receives the request but cannot read the desired property sources. |
| Selector | Wrong application name, profile, or label | Server returns empty/wrongly scoped configuration or document not found. |
| Configuration content | Invalid YAML syntax, invalid data type, missing required property | Remote response may load, yet the application fails during parsing, binding, or validation. |

Do not increase retry counts or timeouts before knowing which group the error belongs to. Retry helps with transient errors; it will not fix wrong passwords, ACLs, paths, branches, or YAML syntax.

## 2. Optional Config Data Import

With the Config Data API, applications normally declare Config Server in `spring.config.import`:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://config-server:8888"
```

This is a required import. If Config Server cannot provide the configuration source during Config Data loading, the application will fail to start.

Add the `optional:` prefix to allow the application to proceed when the Config Server source is unavailable:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

`optional:` is a decision about whether the configuration source is mandatory. When the remote source cannot be loaded under optional rules, Spring Boot can continue with remaining sources such as local files, environment variables, and system properties. As a result, the application may run with defaults or stale values from local config.

Use `optional:` only when the application can genuinely operate safely without remote config. If Config Server supplies database credentials, OAuth issuers, payment endpoints, or required security policies, skipping the configuration source can make the application run against the wrong environment or in an unsafe state.

Do not interpret `optional:` as “ignore all errors.” Source loading failures, content parsing errors, binding/validation failures, and business errors can be handled differently depending on phase and version. Test server unavailability, malformed responses, and missing required properties separately.

## 3. When to Use `fail-fast`

Fail-fast means halting startup early if required configuration cannot be fetched. This is usually the right choice when remote config is a mandatory dependency for the application to function properly.

In legacy bootstrap mode, you can configure:

```yaml
spring:
  cloud:
    config:
      uri: https://config.internal:8888
      fail-fast: true
```

With the bootstrap context, `spring.cloud.config.fail-fast=true` instructs Config Client to fail when it cannot connect to or read configuration from Config Server according to the mechanism of the version in use. Leaving fail-fast disabled allows the client to continue startup without remote property sources, depending on configuration and errors.

With the Config Data API, an import without `optional:` already carries required semantics. Do not blindly copy legacy bootstrap assumptions over to Config Data. Use `optional:` to express explicitly whether the source is allowed to be absent; import query parameters can enable fail-fast for retry as shown below.

### Decide Based on Configuration Criticality

| Configuration Type | Typically Appropriate Policy |
|---|---|
| Required secrets or credentials | Not optional; fail startup if unavailable. |
| Production database endpoints | Not optional if a missing endpoint prevents safe operation. |
| Non-critical feature flags with safe defaults | Can be optional if fallbacks are clearly defined. |
| Optional logging/tracing | Can use local defaults when the remote source is temporarily absent. |
| Shared configuration affecting multiple services | Decide per consumer; do not allow all clients to skip by default. |

Fail-fast prevents the “green startup but wrong configuration” state. In exchange, the deployment platform needs retry/backoff and enough readiness/startup budget for Config Server to recover within the allowed window.

## 4. Retry Handles Transient Failures

Retry lets Config Client try again when Config Server is temporarily unavailable. Recoverable scenarios include:

- Config Server is starting up or just restarted.
- Temporary network drops or connection resets.
- Reverse proxy/load balancer has no healthy backends yet.
- Config Server or Git backend temporarily returns `5xx` errors.
- A request times out due to a brief load spike.

Retries should have upper bounds and increasing backoff so they do not add load to a struggling server. A common policy is exponential backoff: each retry waits longer than the previous one, capped at a maximum wait interval.

Errors such as `401`, `403`, bad tokens, bad Git credentials, wrong application/profile/label, or invalid YAML usually require fixing the root cause. Retrying repeatedly only lengthens startup time and clutters logs. Depending on the HTTP client and retry policy, some errors may still be retried; if needed, configure the policy to separate transient errors from permanent errors.

## 5. Enable Retry With the Config Data API

With the Config Data API, retry parameters can be passed directly in the `configserver:` URI. Example:

```yaml
spring:
  config:
    import: "configserver:https://config.internal:8888?fail-fast=true&max-attempts=8&initial-interval=1000&max-interval=5000&multiplier=1.5"
```

Meaning:

| Parameter | Meaning |
|---|---|
| `fail-fast=true` | Instructs connection failures to follow fail-fast mode so retry can apply. |
| `max-attempts=8` | Caps total attempt count per the retry implementation's counting semantics. |
| `initial-interval=1000` | Initial pause interval, in milliseconds. |
| `max-interval=5000` | Maximum pause interval between retries. |
| `multiplier=1.5` | Factor by which the wait interval increases after each attempt. |

For retry to work, the project needs Spring Retry and Spring AOP dependencies per the guidance of the release train in use. Gradle example:

```gradle
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
    implementation 'org.springframework.retry:spring-retry'
    implementation 'org.springframework.boot:spring-boot-starter-aop'
}
```

Keep the URI in quotes because the query string contains `&`. Parameter names and retry support depend on the Spring Cloud Config version; verify against your project's release train when upgrading.

With the Config Data API, do not place retry properties only inside the remote repository because Config Client needs those parameters before it can load remote configuration. Declare retry in an appropriate local/bootstrap location, or use import query parameters as shown above.

## 6. Retry in Legacy Bootstrap Context

Legacy applications using the bootstrap context can configure retry with `spring.cloud.config.retry.*` properties:

```yaml
spring:
  cloud:
    config:
      uri: https://config.internal:8888
      fail-fast: true
      retry:
        max-attempts: 8
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
```

Place this configuration in `bootstrap.yml` or a local bootstrap source loaded before Config Client calls Config Server. Add `spring-retry` and Spring AOP as required by your version. If retry config lives only in the remote Config Server, it cannot help the initial connection because the client has not yet loaded the source containing that very retry config.

Do not mix legacy bootstrap configuration with the Config Data API without understanding initialization order. If the application uses `spring.config.import`, prefer configuring retry using that version's Config Data syntax.

## 7. Calculate the Retry Budget and Startup Time

Total wait time is not just the sum of backoff intervals. Each attempt also consumes time for DNS, TCP connect, TLS handshake, HTTP request, Config Server processing, and Git backend reads.

You can estimate it as:

```text
Startup config budget
  = sum of request durations
  + sum of backoff intervals between attempts
  + config parse/bind/validation time
  + remaining application initialization time
```

For example, if each request can take several seconds and retries occur many times, the application may exceed the platform's startup deadline before finishing. Set attempt counts, timeouts, and the startup budget together.

Practical guidelines:

- Set per-request timeouts long enough for normal latency and reasonable load spikes.
- Cap retries so startup does not wait indefinitely.
- Use backoff to avoid hammering the server with rapid requests.
- Ensure startup probe/deployment timeouts exceed the expected startup budget.
- Do not raise timeouts so high that they mask a hung server or a prolonged Git backend outage.

When deploying many replicas simultaneously, add jitter if the retry mechanism supports it so instances do not retry in lockstep. This reduces thundering herd risk right when Config Server recovers.

## 8. Distinguish Timeout Layers

No single timeout controls the entire configuration fetching process:

| Timeout Layer | Scope | What to Check |
|---|---|---|
| DNS resolution | Resolving Config Server hostname | DNS resolver, search domains, records, and response latency. |
| TCP connect | Establishing socket to host/port | Network policies, firewalls, routes, and HTTP client connect timeout. |
| TLS handshake | TLS negotiation and certificate verification | CA, truststore, hostname, certificate expiry, and handshake timeout. |
| HTTP read/response | Waiting for Config Server response body | Read timeout, server processing, proxy timeout, and Git backend latency. |
| Config Server backend | Config Server reading Git/Vault/Consul or another backend | Backend timeout, repository availability, auth, and server logs. |
| Orchestrator startup | Time the platform waits for process/container readiness | Startup probe, readiness probe, deployment progress deadline. |

Config Client provides request timeout properties such as `spring.cloud.config.request-connect-timeout` and `spring.cloud.config.request-read-timeout` in supported versions. Units are typically milliseconds; verify exact property names and support for the Config Client version and HTTP transport in use.

Illustrative example:

```yaml
spring:
  cloud:
    config:
      request-connect-timeout: 3000
      request-read-timeout: 10000
```

If using a custom HTTP client, load balancer, or service mesh, timeouts may be configured at multiple layers. Avoid scenarios where a proxy cuts off requests after 5 seconds while the client waits 10 seconds, or where retry starts before the previous request has actually terminated.

## 9. Optional Mode and Safe Fallbacks

If you choose `optional`, design fallbacks explicitly. For example, an application may tolerate missing tracing config, but must not tolerate a missing database endpoint or signing key.

A local configuration may provide non-sensitive defaults:

```yaml
app:
  observability:
    tracing-enabled: false
    sample-rate: 0.0
```

However, do not provide fake credentials or default production endpoints just to let the application “keep running.” For required properties, use startup validation:

```java
@Validated
@ConfigurationProperties(prefix = "app.payment")
public class PaymentProperties {

    @NotBlank
    private String endpoint;

    @NotBlank
    private String credentialReference;

    // getters and setters
}
```

If remote config does not arrive and local fallback lacks `endpoint` or `credentialReference`, validation will fail application startup. This catches situations where an optional source was skipped even though the configuration was actually mandatory.

For secrets, prefer pulling from a secret manager or Vault. Do not use default strings like `password: changeme` in production. Fallbacks must be evaluated against your threat model and environment, not merely by whether they let the process start.

## 10. Config Server Is Up While the Git Backend Is Not Ready

A common source of confusion is when Config Server's HTTP port is open, yet the Git backend has not cloned or fetched the repository. Process-level health checks may report the server is running while config requests continue failing.

Common causes:

- The Git server is not ready or DNS cannot resolve it.
- Config Server's SSH key/token expired or has wrong permissions.
- The branch/tag requested by the client does not exist.
- The repository is very large, clone/fetch is slow, or the network between Config Server and Git is disrupted.
- Config Server is serving an old local clone cache or cannot update to the new revision.

During investigation, call the exact Environment endpoint with application/profile/label:

```bash
curl -i \
  -H "Authorization: Bearer ${CONFIG_SERVER_TOKEN}" \
  "https://config.internal:8888/orders-service/prod/release-stable"
```

Check the HTTP status, response `version`, and `propertySources` list. Perform this only from management networks; responses may contain sensitive data, so do not paste them verbatim into tickets or public logs.

If Config Server returns old configuration, it may be a fetch/cache/backend issue rather than a Config Client timeout. Inspect Config Server logs, repository revision, and the Git backend refresh mechanism before raising client-side retries.

## 11. Distinguish Transient Errors From Errors Requiring Fixes

| Scenario | Should You Retry? | Primary Action |
|---|---|---|
| Config Server is restarting | Yes, within limits | Back off and wait for health/readiness recovery. |
| Brief connection reset or network timeout | Possibly | Check network and cap attempt count. |
| HTTP `502`, `503`, `504` | Possibly | Verify upstream is recovering; avoid unbounded simultaneous retries. |
| HTTP `401` or `403` | Usually no | Fix credentials, tokens, roles, or authorization. |
| Wrong application/profile/label | No | Fix selectors and confirm the document exists. |
| Wrong Git credentials or ACL | No | Fix backend access permissions. |
| Invalid YAML syntax or wrong property type | No | Fix content and run validation. |
| Required property missing | No | Add configuration or update contract under review. |
| Config Server returns old revision | Retrying alone is not enough | Check fetch/cache/label and backend revision. |

Default retry behavior may not distinguish every case cleanly. For critical systems, configure retry policies or error handling tailored to exception/status types, and log root causes so permanent errors are not mistaken for transient network blips.

## 12. Readiness, Liveness, and Startup Probes

Deployment platform probes serve different roles:

- **Startup probe:** gives the application enough time to complete initial startup before the platform begins regular liveness/readiness checks.
- **Readiness probe:** decides whether an instance should receive traffic. If an application starts in optional mode without required config, readiness must reflect that it is not safe to serve yet.
- **Liveness probe:** detects a stuck or unrecoverable process. Liveness should not depend directly on transient Config Server disconnections if the application can still run safely with already-loaded configuration.

If liveness fails every time Config Server drops for a few seconds, the orchestrator may restart instances en masse, increasing load and prolonging the outage. Conversely, if `optional` allows an application to start with missing config while readiness reports healthy, traffic may hit an impaired instance.

Design probes around actual serving capability and fallback policy. Do not use startup probes to hide permanent credential or repository errors.

## 13. Diagnostic Procedure When Startup Fails

Follow this order to pinpoint the root cause:

1. **Identify loading mechanism:** does the application use Config Data `spring.config.import` or legacy bootstrap context?
2. **Identify import policy:** is Config Server a required source or allowed to be optional?
3. **Read the root exception:** distinguish DNS, TCP, TLS, HTTP status, backend, and parse/binding errors.
4. **Check selectors:** are `spring.application.name`, active profiles, and Config Server label accurate?
5. **Check Config Server directly:** call the Environment endpoint from the same network/runtime if possible.
6. **Check backend:** has Config Server read the expected Git/Vault/Consul revision?
7. **Check authentication:** tokens, Basic credentials, mTLS certificates, and read permissions.
8. **Evaluate timeouts:** are request connect/read, proxy, and backend limits consistent?
9. **Evaluate retry:** are required dependencies present, is fail-fast configured properly, and do attempts plus backoff fit within the startup budget?
10. **Verify fallback:** if optional, does the application have all required properties and does readiness block traffic if any are missing?

Do not raise timeouts, retries, and probe delays all at once without evidence. Changing one parameter group at a time reveals what actually resolves the issue.

## 14. Testing Startup Scenarios

Tests should verify startup policy across representative scenarios:

| Scenario | Expected Configuration | Assertion |
|---|---|---|
| Config Server available | Required import | Application starts up and receives remote properties. |
| Config Server unreachable | Required import | Startup fails after the configured retry/timeout budget. |
| Config Server unreachable | Optional import with safe fallback | Application can start; readiness reflects serving capability. |
| Config Server responds slowly | Bounded retry and timeout | Startup finishes within deadline or fails with clear diagnostics. |
| Server returns `401`/`403` | Bad credentials | Does not retry indefinitely; logs show auth/authz failure. |
| Wrong application/profile/label | Non-existent selector | Application detects missing required property or invalid response. |
| Invalid remote YAML | Malformed content | Startup fails at parse/validation step, not misreported as network error. |
| Git backend not ready | Config Server port open but repo unreadable | Test confirms backend error and recovery behavior. |

You can use WireMock or a mock HTTP server to simulate timeouts, delays, `5xx`, `401`, `403`, and bad responses. For integration tests against a real backend, use a fixed repository fixture rather than depending on a branch actively modified by developers.

Retry tests should assert request counts and total duration within an allowed margin, rather than asserting timestamps down to the millisecond. Optional-mode tests should verify not only that the application starts, but also that it does not serve traffic with unsafe missing configuration.

## 15. Configuration Examples for Both Modes

### Mode A: Required Remote Config

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:https://config.internal:8888?fail-fast=true&max-attempts=8&initial-interval=1000&max-interval=5000&multiplier=1.5"
```

Suitable when the application cannot function properly without remote config. Requires Spring Retry/AOP per version, sensible timeouts, and a sufficiently large startup budget.

### Mode B: Remote Config May Be Absent

```yaml
spring:
  application:
    name: local-tool
  config:
    import: "optional:configserver:http://config-server:8888"
```

Suitable for tools or workloads with a verified safe local fallback. For production services, validate required properties and readiness before accepting traffic.

These two modes represent two different operational decisions. Do not enable `optional` merely to avoid red deployment pipelines, and do not raise retries so high that they mask a misconfigured Config Server or backend.

## 16. Common Mistakes

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| App starts even when Config Server is down, then fails on database | Optional import and fallback lacks required properties. | Remove `optional` or add validation/readiness gates. |
| App fails immediately even though Config Server was only slow by a few seconds | Required import without retry or timeout is too short. | Configure bounded retry and timeout aligned with startup budget. |
| App waits a very long time before failing | Many retries combined with large request timeouts and backoff. | Calculate total budget; reduce attempts or timeouts appropriately. |
| Retry does not trigger | Missing Spring Retry/AOP, bad Config Data URI syntax, or fail-fast not enabled for the mode used. | Check dependencies and declaration syntax for your release train. |
| `401`/`403` repeats many times | Retry is being applied to permanent errors. | Fix credentials/ACLs and refine retry policy if needed. |
| Config Server health is green yet clients still fail | Git/Vault/Consul backend is not ready or selector is wrong. | Call the Environment endpoint and inspect backend logs. |
| App uses old config after server recovers | Optional source was skipped at startup; client has not re-fetched or restarted/refreshed. | Trigger appropriate refresh/restart and verify revision. |
| Kubernetes keeps restarting pods during Config Server outage | Liveness/readiness tied improperly to transient dependency or startup budget too tight. | Separate startup/readiness/liveness by serving capability. |

## 17. Summary

- `optional:configserver:` allows Config Data imports to be absent under optional policy; use only when fallbacks are safe.
- An import without `optional:` is a required source; in legacy bootstrap, `spring.cloud.config.fail-fast` controls fail-fast behavior under the legacy mechanism.
- Retry helps survive transient errors; requires Spring Retry/AOP and attempt/backoff/fail-fast settings matching the loading mode.
- With the Config Data API, retry can be declared via query parameters on the `configserver:` URI; with legacy bootstrap, use `spring.cloud.config.retry.*` in local bootstrap config.
- Separate DNS, TCP, TLS, HTTP, backend, selector, and parse/binding failures before modifying retry settings.
- Calculate total startup budget from request timeouts, attempt counts, backoff, and application initialization time.
- Do not retry indefinitely on `401`, `403`, wrong paths/labels, or invalid YAML; fix the root cause.
- Design startup, readiness, and liveness probes so instances never accept traffic with unsafe missing config and do not mass-restart on brief dependency blips.
- Test server unavailability, delayed responses, auth errors, bad selectors, unready backends, and optional fallbacks before production.
