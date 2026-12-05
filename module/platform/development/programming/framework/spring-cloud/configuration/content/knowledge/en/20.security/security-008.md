# Masking Secrets in Actuator `env`, `configprops`, Logs, and Error Responses

Spring Cloud Config centralizes many sensitive properties such as database passwords, API tokens, client secrets, and service connection details. Config Server can decrypt `{cipher}` values before returning them to a Config Client, meaning plaintext can appear in the `Environment` and bound beans of the running application. If Actuator, logs, or error messages expose these values, someone without permission to read the repository can still retrieve secrets from operational surfaces.

Spring Boot Actuator provides sanitization for certain endpoints, but sanitization does not replace endpoint restrictions and does not automatically filter application logs or custom error responses. Protection must cover each surface: `env` and `configprops`, management access permissions, application logs and log aggregation platforms, and error responses sent to clients.

## Learning Objectives

After this lesson, you will be able to:

- Identify sensitive data that can appear in `/actuator/env` and `/actuator/configprops`.
- Configure `show-values` to keep values sanitized and restrict visibility when diagnostics are required.
- Extend sanitization rules using `SanitizingFunction` for application-specific keys.
- Distinguish Actuator sanitization from filtering logs and error messages.
- Restrict management endpoints via exposure, endpoint access, Spring Security, and internal networking.
- Avoid writing secrets in logs, request/response bodies, stack traces, and validation errors.
- Test to prove a canary value does not appear across operational surfaces.

## Surfaces That Can Leak Secrets

A secret does not only leak from a repository. Once an application loads configuration, multiple components can read or copy that value:

| Surface | Content That Can Leak | Examples |
|---|---|---|
| Actuator `env` | Property sources, key names, origins, and values in `Environment` | `spring.datasource.password`, `payment.api-token` |
| Actuator `configprops` | Bound `@ConfigurationProperties` beans | `DataSourceProperties`, `PaymentProperties` |
| Application logs | Object contents, headers, request bodies, URLs, exception messages, and stack traces | `Authorization`, JDBC URL with credentials, token in query string |
| Error responses | Messages, exception classes, binding errors, rejected values, and stack traces | Connection error with internal URL or validation echoing password |
| Centralized logs / access logs / APM | Log copies, HTTP exchanges, trace attributes, and context fields | Logs shipped to SIEM or external observability services |

With Spring Cloud Config, audit both Config Server and Config Clients. The server may hold encryption keys and Git credentials; clients may receive plaintext after server decryption. Protecting one side does not stop the other side's endpoints or logs from exposing values.

## Understanding `env` and `configprops`

`/actuator/env` displays property sources in the Spring `Environment`, along with origin and precedence details. This endpoint helps trace whether a value came from Config Server, environment variables, system properties, or local files.

`/actuator/configprops` displays beans bound via `@ConfigurationProperties`. It helps inspect how application configuration bound, yet can also contain fields like usernames, passwords, API keys, or internal endpoints.

Example of a Config Client receiving this configuration from Config Server:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal:5432/orders
    username: order_app
    password: ${ORDER_DB_PASSWORD}

payment:
  gateway:
    api-token: ${PAYMENT_GATEWAY_TOKEN}
```

Once placeholders are resolved and configuration binds, real values can reside in the `Environment` or configuration beans. Therefore, keeping plaintext out of Git alone is not enough to protect them at runtime.

## Sanitizing Values in Actuator

Current Spring Boot documentation for 3.4/3.5 and 4.x specifies that values on sanitized endpoints such as `env`, `configprops`, and `quartz` are masked by default with `******`. Behavior is controlled via `show-values`:

- `never`: always mask values.
- `always`: display values to all callers, unless a `SanitizingFunction` applies.
- `when-authorized`: display values only to authenticated callers holding a configured role, unless a `SanitizingFunction` applies.

In production, explicitly set `never` for both `env` and `configprops`, even when the current version sanitizes by default. Explicit configuration makes policies clear and lowers the risk of unintended behavior changes during upgrades or security configuration edits.

```yaml
management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

If operations need to inspect certain non-sensitive values during diagnostics, consider restricting by role while retaining custom sanitization rules for sensitive keys:

```yaml
management:
  endpoint:
    env:
      show-values: when-authorized
      roles: ACTUATOR_ADMIN
    configprops:
      show-values: when-authorized
      roles: ACTUATOR_ADMIN
```

Here, only authenticated users with the `ACTUATOR_ADMIN` role can view values not masked by another sanitization rule. Grant this role strictly to responsible operations teams, never broadly to application accounts or end users.

Note: over JMX, Spring Boot treats all callers as authorized for `when-authorized`. If there is no need to read values via JMX, do not expose these endpoints over JMX or protect JMX with a separate access mechanism. Do not assume HTTP roles also restrict JMX.

## Expose Only Necessary Endpoints

By default, Spring Boot exposes only `health` over HTTP. Do not enable `env` and `configprops` merely for routine convenience. If dashboards only need health and info, restrict exposure:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
```

If a diagnostic procedure requires `env` or `configprops`, enable them temporarily in a protected environment, keep `show-values: never`, restrict permissions, and turn them back off afterward. You can explicitly exclude sensitive endpoints when the include list is broader:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
        exclude: env,configprops,heapdump,logfile
```

`*` has special meaning in YAML and must be quoted. The exclude list takes precedence over include.

Starting with Spring Boot 3.4, you can enforce opt-in endpoint access. For example, allowing only read-only health and disabling `env`/`configprops`:

```yaml
management:
  endpoints:
    access:
      default: none
  endpoint:
    health:
      access: read-only
    env:
      access: none
    configprops:
      access: none
```

An endpoint with `none` access is omitted from the application context. If `env` is needed during an investigation, apply a controlled deployment configuration change and revert it afterward. On older Spring Boot versions lacking endpoint access properties, use `exposure.include`/`exclude` and Spring Security for control.

## Restricting Management via Dedicated Network and Port

Management endpoints can be separated from the business API port:

```yaml
management:
  server:
    port: 9001
    address: 10.20.0.15
```

The address above is merely an internal network example; choose the actual interface for your deployment environment. A separate port does not automatically make endpoints secure. Add firewalls, network policies, security groups, or ingress rules so only the monitoring/operations network can connect. If using a reverse proxy or service mesh, never route the management port to the Internet or let external users reach it via a secondary path.

If management endpoints share a port with business APIs, ensure gateways and security filters create no unauthenticated bypass routes. Check both HTTP and JMX; blocking `/actuator/env` at ingress while leaving JMX open can still expose the same data.

## Protecting Endpoints with Spring Security

When Spring Security is on the classpath and the application defines no custom `SecurityFilterChain`, Spring Boot automatically protects Actuator endpoints other than health. Defining a custom `SecurityFilterChain` causes Actuator's security auto-configuration to back off; the application must explicitly configure rules for Actuator endpoints and the rest of the application.

Example filter chain for Actuator:

```java
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
public class ActuatorSecurityConfiguration {

    @Bean
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        http.securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().hasRole("ACTUATOR_ADMIN"))
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}
```

This chain covers Actuator only. When the application uses custom chains, add dedicated chains with appropriate matchers and rules for business APIs; never allow unmatched requests to fall into an unintended permissive setup. In production, prefer organizational authentication mechanisms such as OAuth2 Resource Server, mTLS, or an identity-aware proxy over shared accounts.

The role in the example is `ACTUATOR_ADMIN`; Spring Security's `hasRole` checks for the `ROLE_ACTUATOR_ADMIN` authority by convention. If configuring `management.endpoint.env.roles`, use the matching role name following Actuator rules.

## Extending Sanitization Rules with `SanitizingFunction`

Default rules recognize many common key names like `password` or `secret`, yet applications may use custom names such as `partner.access-code`, `signingMaterial`, `tenantCredential`, or `x-api-token`. Never assume every sensitive key is detected automatically.

Starting in Spring Boot 3.5, you can declare a `SanitizingFunction` using the `sanitizeValue()` helper and `ifKeyContains()` condition:

```java
import org.springframework.boot.actuate.endpoint.SanitizingFunction;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ActuatorSanitizationConfiguration {

    @Bean
    SanitizingFunction redactApplicationSecrets() {
        return SanitizingFunction.sanitizeValue()
            .ifKeyContains(
                "password",
                "secret",
                "token",
                "credential",
                "api-key",
                "access-code",
                "private-key",
                "signing-material",
                "authorization",
                "client-secret"
            );
    }
}
```

`ifKeyContains()` matches case-insensitively. When a key matches, its value is replaced with the sanitized value. `SanitizingFunction` beans are invoked in order until one modifies the value. Adjust the key list to match your module's and integrated libraries' actual naming conventions.

Before Spring Boot 3.5, `SanitizingFunction` already existed in prior versions, though convenience helpers like `ifKeyContains()` were absent. You can implement it with a lambda over `SanitizableData`:

```java
@Bean
SanitizingFunction redactLegacyKeys() {
    return SanitizingFunction.of(data -> {
        String key = data.getKey().toLowerCase(java.util.Locale.ROOT);
        boolean sensitive = key.contains("password")
                || key.contains("secret")
                || key.contains("token")
                || key.contains("credential")
                || key.contains("api-key")
                || key.contains("private-key");
        return sensitive ? data.withSanitizedValue() : data;
    });
}
```

This example uses `withSanitizedValue()` to preserve Spring Boot's masking mechanism. Test against your application's custom keys; name-based filters cannot recognize a secret stored under an innocuous name like `partner.value`.

`SanitizingFunction` applies to sanitization-capable endpoints such as `env`, `configprops`, and `quartz`. It does not automatically redact logs, business HTTP responses, message brokers, or exception messages. Do not treat it as a system-wide data filter.

## Keeping Secrets Out of Logs

Actuator sanitization does not affect SLF4J, Logback, Log4j2, or library-emitted logs. Applications must control log contents at the source.

### Avoid Logging Configuration Objects and Sensitive Values

Never log an entire `Environment`, `Binder`, `@ConfigurationProperties` bean, request DTO, or object containing credentials. A seemingly convenient `toString()` call can print every field:

```java
// Avoid: the object may contain apiToken or clientSecret
log.debug("Payment configuration: {}", paymentProperties);

// Recommended: log only non-sensitive metadata
log.info("Payment gateway configured; provider={}, timeout={}",
        paymentProperties.getProvider(),
        paymentProperties.getTimeout());
```

For configuration holding secrets, do not auto-generate a `toString()` containing all fields. Exclude sensitive fields from Lombok `@ToString`, log records, debugger renderers, and diagnostic dumps. Never pass passwords or tokens as log arguments even at DEBUG/TRACE levels, because production may enable those levels during investigations.

### Never Log Credentials in Headers, Bodies, or URLs

The following data must not be logged raw:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, and custom API key headers.
- Request/response bodies containing passwords, access tokens, personal data, or payment payloads.
- URLs with userinfo or tokens in query strings.
- JDBC URLs, connection strings, or cloud endpoints with embedded credentials.
- Form validation objects whose `rejectedValue` is a password or token.

If HTTP exchange logging is required, log only an allowlist of fields such as method, route template, status, duration, request ID, and service name. Do not log bodies by default. If body debugging is unavoidable, run it strictly in an isolated environment with fake data, for a short duration, and delete logs afterward.

### Controlled Error Logging

Never concatenate `exception.getMessage()` into responses or logs if the exception might contain URLs, headers, or sensitive payloads. Log the error type, target service, operation, status, and correlation ID; retain stack traces in internal systems only after evaluating exception contents.

```java
try {
    paymentClient.authorize(command);
} catch (PaymentGatewayException ex) {
    log.error("Payment authorization failed; provider={}, requestId={}, causeType={}",
            providerName,
            requestId,
            ex.getClass().getSimpleName());
    throw new PaymentUnavailableException("PAYMENT_PROVIDER_UNAVAILABLE", ex);
}
```

If stack traces are required for investigation, ensure exceptions carry no secrets or wrap them to strip sensitive details. Never log the raw request command. Internal logs must still be protected with access controls, retention limits, encryption, and auditing; "internal logs only" does not mean data is safe.

### Controlling Structured Logging and Log Aggregation Systems

Spring Boot supports JSON structured logging. Specific fields can be omitted from JSON output via `logging.structured.json.exclude`, yet that option filters members by JSON path; it does not locate and mask secrets embedded inside message strings. Therefore, do not treat exclude settings as a substitute for never logging sensitive data in the first place.

Audit the entire log pipeline: console/stdout, files, rolling archives, container runtimes, sidecars, log forwarders, APM, traces, SIEM, and backups. A value hidden in a dashboard may still sit in raw events or archives. Set appropriate retention, restrict read access, and establish deletion/investigation procedures when leaks are discovered.

## Masking Information in Error Responses

Spring Boot can return error details via `/error`, including messages, exceptions, binding errors, or stack traces depending on configuration. In production, never return those details to clients. With Spring Boot 3.x, configure:

```yaml
server:
  error:
    include-message: never
    include-binding-errors: never
    include-exception: false
    include-stacktrace: never
```

In Spring Boot 4.x, error properties moved under the `spring.web.error` prefix:

```yaml
spring:
  web:
    error:
      include-message: never
      include-binding-errors: never
      include-exception: false
      include-stacktrace: never
```

Setting `never` prevents the default error response from exposing messages, binding errors, and stack traces. `include-exception: false` omits the exception class name from responses. Verify the property prefix for your Spring Boot major version; never copy Boot 3 properties to Boot 4 without checking version metadata.

For application-handled API errors, use `@RestControllerAdvice` or Problem Details to return stable error codes and safe messages:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(PaymentUnavailableException.class)
    ResponseEntity<ProblemDetail> handlePaymentUnavailable(
            PaymentUnavailableException ex) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        problem.setTitle("Payment service unavailable");
        problem.setDetail("The payment request could not be completed.");
        problem.setProperty("code", ex.getErrorCode());
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE).body(problem);
    }
}
```

Never use `ex.getMessage()` as `detail`, never return stack traces, and never add request bodies to extension properties. If support correlation is needed, include a correlation ID so operations can inspect internal logs. For validation errors, return only the field name and standardized error code; never return `rejectedValue` as it may be a password or token.

## Reviewing Related Endpoints and Logs

Beyond `env` and `configprops`, review all endpoints and components capable of leaking data:

| Endpoint / Component | Risk | Mitigation |
|---|---|---|
| `/actuator/env` | `Environment` values and property sources | Keep `show-values: never`, do not expose by default |
| `/actuator/configprops` | Bound bean values | Keep `show-values: never`, restrict role/exposure |
| `/actuator/logfile` | Reads the entire log file | Do not expose unless needed; protect like log storage |
| `/actuator/httpexchanges` | Request/response metadata, may hold URIs/headers depending on repository/filter | Never record sensitive headers/bodies in repository |
| `/actuator/heapdump` | Heap may hold plaintext secrets, tokens, and runtime objects | Never expose publicly; restrict access and store securely |
| `/actuator/threaddump` | May reveal thread details, arguments, and internal state | Grant only to operations teams |
| `/actuator/info` | May display `info.*` and custom metadata | Never place secrets in `info.*` |
| JMX | Can access endpoints outside HTTP | Control JMX separately or disable unnecessary exposure |

Heap dumps are especially sensitive: even when HTTP responses omit passwords, memory dumps can contain plaintext objects and strings. Restrict dump creation/download permissions, encrypt storage, and delete dumps per retention policy.

## Testing to Prove Zero Leakage

Do not rely merely on configuration looking right. Create a fake canary value—never a real secret—and test every surface:

```yaml
app:
  integration:
    api-token: ACTUATOR_SECRET_CANARY_7f3d9a
```

Testing checklist:

1. Call `/actuator/env` and `/actuator/configprops` with a standard account; confirm endpoints are not exposed or the canary value is masked.
2. Repeat with an operations account; verify roles and `show-values` behave per policy.
3. If JMX is enabled, test JMX access paths and ensure no unintended canary exposure.
4. Trigger validation errors and upstream errors on business APIs; confirm responses contain no canary, internal messages, or stack traces.
5. Send requests with simulated headers/bodies; verify application logs, access logs, HTTP exchanges, traces, and centralized logs contain no canary.
6. Enable DEBUG/TRACE in a test environment and rerun; verify logs still record no sensitive values.
7. Check log archives, backups, and log search tools, not only live console output.
8. Test custom application key names to confirm `SanitizingFunction` catches keys omitted by defaults.
9. Confirm management endpoints are unreachable from end-user networks.
10. Remove the canary and test artifacts once finished.

You can search test logs for the canary string:

```bash
grep -R "ACTUATOR_SECRET_CANARY_7f3d9a" ./logs
```

On Windows, you can use `Select-String` against the test log directory. Never run searches across production log stores with a command that might accidentally print real secrets to the terminal or save them in shell history.

## When a Secret Leak Is Detected

If a secret appears in an Actuator response, log, trace, or error response, treat it as a credential incident:

1. Revoke or rotate the credential on the target system before scrubbing data copies.
2. Identify the key, value, timestamp, instance, endpoint, and who may have accessed it.
3. Inspect access logs, reverse proxies, JMX, log pipelines, APM, archives, and backups.
4. Disable or restrict the leaking endpoint; fix sanitizers, logging code, or error handlers.
5. Scrub log copies per retention policies and incident response procedures while preserving protected forensic evidence.
6. Retest with a new canary and confirm all instances received the protective configuration.
7. Document root cause and add regression tests to prevent recurrence.

Simply deleting log lines or hiding an endpoint after an incident does not make an exposed credential safe. If the secret could have been read, rotate/revoke it and assess the blast radius.

## Production Configuration Checklist

- [ ] Expose only strictly necessary Actuator endpoints.
- [ ] `env.show-values` and `configprops.show-values` default to `never` in production.
- [ ] If using `when-authorized`, assign specific roles strictly to authorized groups.
- [ ] JMX does not inadvertently reveal values to unauthorized callers.
- [ ] `SanitizingFunction` covers custom application key names.
- [ ] Management port/address is reachable only from management networks.
- [ ] Spring Security protects endpoints; custom `SecurityFilterChain` covers both Actuator and business APIs.
- [ ] Never log configuration objects, secrets, authorization headers, cookies, bodies, or tokenized URLs.
- [ ] Error responses omit messages, exceptions, binding values, and stack traces.
- [ ] Logs, traces, HTTP exchanges, archives, and backups enforce appropriate access controls and retention.
- [ ] Heap dump and logfile endpoints are not broadly exposed.
- [ ] Canary testing confirms zero leakage across all surfaces.
- [ ] Rotation/revocation procedures are ready when a secret leak is detected.

## Conclusion

Actuator `env` and `configprops` can expose values loaded and bound by Config Client, including secrets decrypted by Config Server. Spring Boot supports sanitization and `show-values`, yet production should keep `never`, restrict exposure, protect with roles and network boundaries, and extend `SanitizingFunction` for custom key names.

Actuator sanitization does not filter logs or error responses. Applications must proactively avoid logging secrets, sensitive headers, bodies, or exception messages; error responses should return error codes and correlation IDs rather than internal details. Testing with a canary across Actuator, logs, traces, and responses is how you verify the policy actually works.

## References

- [Spring Boot – Actuator Endpoints and Sanitization](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot – Customizing Sanitization](https://docs.spring.io/spring-boot/how-to/actuator.html#actuator.endpoints.customizing-sanitization)
- [Spring Boot – Logging](https://docs.spring.io/spring-boot/reference/features/logging.html)
- [Spring Boot – Servlet Error Handling](https://docs.spring.io/spring-boot/reference/web/servlet.html#web.servlet.spring-mvc.error-handling)
- [Spring Boot 3.5 – Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties.html)
- [Spring Boot 4.0 – Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties.html)
