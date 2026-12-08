# Separating Configuration, Secrets, Clocks, and External Services from Business Logic

A use case may need to know a payment service's address, HTTP timeouts, API keys, time zone, or the current time. These details and capabilities are necessary for the application to operate, yet they vary across environments, providers, or time. Placing them directly inside business logic makes code hard to test, hard to deploy across environments, and tightly coupled to external technologies.

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — learning to organize software using layered architecture — this lesson explains how to separate configuration, secrets, clocks, and external services from business logic. The goal is for the application/domain layer to express rules and needs via stable contracts, while the infrastructure layer and composition root supply configuration values, time sources, and concrete adapters.

These concerns are often called *cross-cutting concerns* because they affect many parts of an application. That does not mean all of them belong in a `common` package or a shared utility class. You must clearly determine who owns policies, who supplies technical details, and where components are wired together.

## 1. Distinguishing Business Policy from Operational Details

Consider a payment feature. A use case may need to decide:

- Which orders are eligible for payment?
- When is charging permitted?
- If payment fails, how does the order state change?
- Under what conditions may a payment be retried?

These are questions of business policy and behavior. Meanwhile, the following are operational details:

- Payment gateway URL in test or production environments.
- API key or authentication certificate.
- HTTP connect timeout, response timeout, and retry count.
- How the HTTP client, TLS, or proxy is constructed.
- The application's time source and default time zone.

The two groups are related, yet they should not be mixed. Business logic can decide that a payment is eligible for retry upon receiving a specific transient outcome; the infrastructure adapter is responsible for executing the HTTP request with timeouts and translating network errors into outcomes understood by the application layer.

| Concern | Question Belonging to It | Typical Owner |
|---|---|---|
| Business policy | Can this order be paid? | Domain or application layer |
| Deployment configuration | Where is the payment gateway located? How long are timeouts? | Application / infrastructure configuration |
| Secrets | Which credential authenticates the call? | Secret manager or deployment platform; adapter receives needed credentials |
| Time | What is the current instant? How are deadline rules calculated? | Injected `Clock` source; time rules belong to business logic |
| External communication | How are HTTP requests, TLS, JSON, and error codes handled? | Infrastructure adapter |

This principle allows changing URLs, authentication keys, providers, or time sources without modifying core rules.

## 2. Moving Configuration Out of Source Code

Configuration values typically differ between local, test, staging, and production environments. For example, the application might call a mock payment gateway in tests, a sandbox in staging, and the live endpoint in production. Hard-coding URLs or timeouts inside services can force source code edits and rebuilds for every environment change.

Move variable values into deployment configuration. With Spring Boot, declare them in `application.yml`:

```yaml
payments:
  client:
    base-url: ${PAYMENT_API_BASE_URL:https://sandbox.example.test}
    connect-timeout: 2s
    response-timeout: 5s
    max-attempts: 2
```

`PAYMENT_API_BASE_URL` can be supplied by the runtime environment; the default value here serves only as an illustrative sandbox configuration. Avoid letting a sandbox URL become the production fallback if deployment configuration is not strictly controlled.

### Use typed configuration instead of reading arbitrary strings

Spring Boot supports `@ConfigurationProperties` to group related configuration into a typed object. The example below uses a record, suited to constructor binding in Spring Boot 3:

```java
@ConfigurationProperties(prefix = "payments.client")
@Validated
public record PaymentClientProperties(
    @NotNull URI baseUrl,
    @NotNull Duration connectTimeout,
    @NotNull Duration responseTimeout,
    @Min(1) @Max(5) int maxAttempts
) {}
```

Register the properties using `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(PaymentClientProperties.class)` in a configuration class:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class PaymentApplication {
    public static void main(String[] args) {
        SpringApplication.run(PaymentApplication.class, args);
    }
}
```

Validation annotations require the corresponding Bean Validation dependency, such as `spring-boot-starter-validation`. When configuration is missing or mistyped, the application can fail immediately at startup instead of running for a while and failing on the first request.

`URI`, `Duration`, and integers express data types more clearly than arbitrary strings. That catches formatting errors, time-unit mistakes, and bounds violations right at the configuration boundary. Choose defaults deliberately; for mandatory values, require explicit declaration and validate on startup.

### Environment-specific configuration

You can use a base configuration file alongside environment profiles:

```yaml
# application.yml
payments:
  client:
    connect-timeout: 2s
    response-timeout: 5s
    max-attempts: 2
```

```yaml
# application-local.yml
payments:
  client:
    base-url: http://localhost:9090
```

```yaml
# application-prod.yml
payments:
  client:
    base-url: ${PAYMENT_API_BASE_URL}
    connect-timeout: 1s
    response-timeout: 3s
    max-attempts: 2
```

The `prod` profile can be activated via `SPRING_PROFILES_ACTIVE=prod` or an equivalent deployment mechanism. Configuration files packaged inside the application should contain only non-sensitive values; production configuration and secrets can be supplied by the environment or configuration management platform. Avoid stacking multiple overriding configuration sources where the team loses track of precedence.

Do not write `if (environment.equals("prod"))` branches inside business logic to select URLs or deployment policies. Environment selection belongs in configuration and the composition root. If genuine business policy differences exist by region or product category, model them as explicit policies rather than hiding them behind profile names.

## 3. Managing Secrets Separately from Regular Configuration

API keys, database passwords, private keys, client secrets, and access tokens are **secrets**. They differ from regular configuration such as URLs, timeouts, or batch sizes because exposing them lets unauthorized parties access or manipulate the system.

Never place secrets directly in:

- Java source code or configuration files committed to Git.
- Docker images, sample files, or publicly shareable documentation.
- Logs, exception messages, metric labels, or trace contents.
- Screenshots, tickets, or support messages without access control.

A simple way to supply secrets in development environments is via environment variables:

```yaml
payments:
  credentials:
    api-key: ${PAYMENT_API_KEY}
```

Do not provide a default value for `PAYMENT_API_KEY`. If the variable is absent, the application should report missing configuration rather than starting payment features in a pretend-working state. In production, use the platform's secret manager, a dedicated secrets service, or secret mounting into containers/VMs. Exact distribution depends on infrastructure; the principle is injecting secrets at runtime with least privilege.

### Binding credentials without leaking them in logs

Use a dedicated configuration class for credentials. Never generate a `toString()` containing secret values and never log the whole configuration object:

```java
@ConfigurationProperties(prefix = "payments.credentials")
@Validated
public class PaymentCredentials {
    @NotBlank
    private String apiKey;

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }

    @Override
    public String toString() {
        return "PaymentCredentials[apiKey=REDACTED]";
    }
}
```

Register `PaymentCredentials` as well via `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`. When logging configuration for diagnostics, log only non-sensitive fields and mask fields that could reveal secrets. Also check HTTP client logging because some wire-logging modes can print `Authorization` headers or bodies containing tokens.

### Secret lifecycle and rotation

Credentials should follow least privilege, carry expiration, and have a revocation process. When rotating an API key, the system may need an overlap period accepting both old and new keys, updating the secret in the deployment platform, restarting or refreshing clients, and revoking the old key. Exact procedures depend on the provider.

Do not store secrets in a business database merely to share them across instances. A secret manager is usually more appropriate because it offers access control, auditing, and rotation mechanisms. If a secret must be stored in a database, establish clear requirements for protection, encryption, permissions, and lifecycle.

## 4. Injecting the Time Source via Clock

Calling `Instant.now()` or `LocalDate.now()` directly inside many classes couples behavior to the real system clock. When testing payment deadlines, expiration dates, or account lockouts, tests become hard to reproduce because time keeps moving.

Java provides `java.time.Clock` to decouple the time source from logic. In Spring, register a UTC bean:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

The application or domain layer receives `Clock` via constructor:

```java
public final class PaymentDeadlinePolicy {
    private final Clock clock;

    public PaymentDeadlinePolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
```

The rule "reaching or passing the deadline means expired" remains business logic. `Clock` only supplies the current instant. Thus, the real clock can be replaced by a fixed clock in tests:

```java
@Test
void deadlineIsExpiredAtTheExactInstant() {
    Instant deadline = Instant.parse("2026-05-10T10:00:00Z");
    Clock fixedClock = Clock.fixed(deadline, ZoneOffset.UTC);
    PaymentDeadlinePolicy policy = new PaymentDeadlinePolicy(fixedClock);

    assertTrue(policy.isExpired(deadline));
}
```

With a fixed clock, tests do not depend on when they execute. You can use `Clock.offset` to simulate elapsed time or `Clock.fixed` for a specific instant. Avoid creating a global static clock that could be mutated arbitrarily across parallel tests.

### Instant, LocalDate, and time zones

Choose temporal types according to business meaning:

- `Instant` represents an absolute point on the timeline, suited for creation times, payments, or event emissions.
- `LocalDate` represents a calendar date without a time zone, suited for birthdates or scheduled workdays.
- `LocalDateTime` represents a local date and time without identifying an absolute instant unless paired with a zone/offset.
- `ZonedDateTime` combines an instant with a time zone, useful when local calendar rules such as opening hours or regional schedules apply.

For technical timestamps, typically store `Instant` and exchange in UTC. For local calendar rules, store or determine a meaningful `ZoneId`, such as `Asia/Ho_Chi_Minh`; do not assume every user or server shares one time zone. `Clock.systemDefaultZone()` can depend on host machine configuration, so choose UTC or an explicit zone to prevent silent shifts across deployments.

Do not use `Clock` to replace every temporal concept in the domain. Work calendars, holidays, or order cutoff times may need a dedicated `BusinessCalendar` or policy because they depend on region, holidays, and organizational rules. `Clock` answers "what time is it now?"; a policy decides "what does that time mean in business terms?".

## 5. External Services Should Be Accessed Through Contracts

The business layer may need capabilities provided by external systems: identity verification, payments, sending emails, fetching exchange rates, or address validation. If business logic directly constructs HTTP clients, assembles URLs, attaches headers, and parses JSON, it becomes coupled to protocols, libraries, and vendors.

Define a port shaped around the caller's needs. For example, the application layer needs to authorize a payment:

```java
public interface PaymentGateway {
    AuthorizationResult authorize(PaymentRequest request);
}
```

The use case depends on the contract:

```java
public final class AuthorizeOrderPayment {
    private final PaymentGateway paymentGateway;

    public AuthorizeOrderPayment(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    public AuthorizationResult authorize(PaymentRequest request) {
        // Business rules can verify order eligibility before this call.
        return paymentGateway.authorize(request);
    }
}
```

The infrastructure adapter implements the port using an HTTP client or provider SDK:

```java
@Component
@RequiredArgsConstructor
class HttpPaymentGateway implements PaymentGateway {
    private final PaymentHttpClient httpClient;
    private final PaymentClientProperties properties;
    private final PaymentCredentials credentials;

    @Override
    public AuthorizationResult authorize(PaymentRequest request) {
        ProviderPaymentResponse response = httpClient.authorize(
            properties.baseUrl(),
            properties.responseTimeout(),
            credentials.getApiKey(),
            request.idempotencyKey(),
            request.amount(),
            request.currency()
        );

        return mapResult(response);
    }

    private AuthorizationResult mapResult(ProviderPaymentResponse response) {
        // Translate provider codes and payload into internal types.
        return switch (response.status()) {
            case "APPROVED" -> AuthorizationResult.approved(response.reference());
            case "DECLINED" -> AuthorizationResult.declined(response.reasonCode());
            default -> AuthorizationResult.pending(response.reference());
        };
    }
}
```

`PaymentHttpClient` and `ProviderPaymentResponse` are illustrative infrastructure types; they represent the HTTP client and provider-specific API DTOs. The adapter uses URLs, timeouts, and credentials from configuration, then maps external outcomes into types understood by the application layer. Business logic does not need to know auth headers, JSON fields, or vendor-specific status names.

Not every external service needs a separate interface if an application is small and has no boundary requiring isolation. However, when an external service affects multiple use cases, has multiple implementations, requires independent testing, or may change providers, a port/adapter creates a valuable boundary.

## 6. Client Configuration and Error Handling in Adapters

The adapter is the right place to centralize communication details:

- Base URLs and endpoint paths.
- Authentication headers, credentials, and TLS.
- Connect timeout, response timeout, and payload size limits.
- Request and response encoding/decoding.
- Mapping protocol error codes into errors understood by the application layer.
- Retries, circuit breakers, and rate limits when configured and aligned with operation semantics.

For example, network timeouts should be configured using `Duration` rather than scattering raw millisecond numbers across many methods. When the adapter receives a timeout, it passes that value into the HTTP client during initialization or request creation as supported by the client. Verify whether the client applies timeouts at the connection level, request level, or both; property names alone do not guarantee identical behavior.

### Retries must consider operation safety

Retrying a read request is usually less risky than retrying a write request. If the client sends a payment command, a timeout can occur after the provider processed the request yet before the application received the response. Resending a new request without an idempotency key can charge twice.

Therefore:

- Retry only potentially transient errors, such as specific connection errors, timeouts, or policy-designated HTTP codes.
- Do not blindly retry authentication failures, malformed requests, or business rejections.
- For write operations, supply a stable idempotency key for the same business intent if the provider supports it.
- Bound attempt counts, total time, and use backoff with jitter to avoid request storms.
- Keep business decision authority in the application/domain layer; the adapter only executes configured communication policies and returns clear outcomes.

A circuit breaker can temporarily halt calls to a consistently failing service to avoid exhausting resources and slowing the entire system. It does not replace timeouts, bounded retries, or business outcome handling. When the circuit opens, the application layer must receive an interpretable error or state, such as "payment service temporarily unavailable", to decide whether to hold the order pending, retry later, or require intervention.

Never catch every exception in the adapter and return `null` or a fake success result. Distinguish communication failures, authentication errors, data errors, and business outcomes such as a declined payment. This mapping is part of the port contract.

## 7. Wiring Configuration, Clock, and Adapters at the Composition Root

The composition root is where the application creates and wires components together. In Spring, the container manages beans and injects dependencies via constructors. Configuration example:

```java
@Configuration
@EnableConfigurationProperties({
    PaymentClientProperties.class,
    PaymentCredentials.class
})
class PaymentInfrastructureConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    PaymentGateway paymentGateway(
            PaymentHttpClient httpClient,
            PaymentClientProperties properties,
            PaymentCredentials credentials) {
        return new HttpPaymentGateway(httpClient, properties, credentials);
    }
}
```

If `HttpPaymentGateway` is already registered with `@Component`, do not declare another `PaymentGateway` bean returning the same adapter in configuration. Pick one registration mechanism per implementation to avoid competing beans. Also ensure `PaymentHttpClient` is constructed in infrastructure and configured with appropriate timeouts, TLS, and connection pooling.

In a large application, client configuration, adapters, and bean factories can live in the corresponding infrastructure module. The application layer only knows `PaymentGateway`, `Clock`, or other contracts it requires. The composition root can reside in a bootstrap module or application configuration class; the exact location depends on project layout.

## 8. Testing When Dependencies Are Replaceable

Separating configuration, time, and external services makes tests much more reproducible. Each dependency type has a suitable testing approach:

| Dependency | In Unit Tests | In Integration Tests |
|---|---|---|
| Configuration | Pass properties objects with explicit values | Verify Spring context binding, validation, and profiles |
| Secrets | Use dummy credentials, never production keys | Verify secrets load from test sources and never appear in logs |
| Clock | Use `Clock.fixed` | Test integration with databases or schedulers if timestamps affect processing |
| External services | Use fake/mock ports to test policies | Use HTTP stub servers or provider sandboxes to test adapters |

Example testing a policy with a fixed clock:

```java
@Test
void paymentCanBeRetriedOnlyBeforeRetryDeadline() {
    Instant now = Instant.parse("2026-07-01T10:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    RetryWindow policy = new RetryWindow(clock);

    assertTrue(policy.isOpenUntil(now.plusSeconds(60)));
    assertFalse(policy.isOpenUntil(now.minusSeconds(1)));
}
```

The test does not wait for real time to pass. For external services, a fake `PaymentGateway` can return controlled outcomes to test the use case. The HTTP adapter needs dedicated tests for URLs, headers, payloads, timeouts, and response mapping using a stub server. Domain unit tests should never depend on the network or live APIs.

### Testing misconfiguration

Test both valid and missing configurations:

- URL is not a valid URI.
- Timeout is zero or negative when positive values are required.
- Retry count exceeds allowed bounds.
- Mandatory credential is not supplied.
- Production profile accidentally points to a sandbox endpoint.

Failing fast at startup is usually easier to diagnose than an error surfacing mid-request. However, never include secret values in validation messages or error logs.

## 9. Common Pitfalls

- **Hard-coding endpoints and timeouts in services:** Changing environments forces code edits and makes tests hard to configure.
- **Committing API keys to Git:** Secrets remain in commit history even after removal in a later commit; revoke and rotate if exposed.
- **Logging full configuration objects:** `toString()` or debug logs can print credentials and tokens.
- **Calling `Instant.now()` everywhere:** Tests depend on the real clock and become flaky near time boundaries.
- **Using the machine's default time zone:** The same data can be interpreted differently across environments.
- **Letting the domain layer create HTTP clients:** The business model becomes coupled to libraries, protocols, and vendors.
- **Returning provider DTOs through the application layer:** External API changes leak into internal logic.
- **Retrying all errors:** Write operations can duplicate side effects while permanent errors waste load.
- **Swallowing exceptions or returning null:** The application layer cannot distinguish technical failures from business outcomes.
- **Creating a global `Utility` class:** Unrelated concerns get lumped together, obscuring ownership.

## 10. Process for Introducing a New Dependency

When a use case needs configuration, time, or an external service, follow these steps:

1. Identify which part is business policy and which part is changeable implementation detail.
2. Put URLs, timeouts, limits, and deployment options into typed configuration; validate them on startup.
3. Supply secrets via a secret manager or controlled runtime mechanism; restrict permissions and never log values.
4. If logic needs the current time, inject `Clock` and choose `Instant`, `LocalDate`, or time zones according to meaning.
5. If an external service is needed, define a port tailored to the consumer's needs and place the adapter in infrastructure.
6. Centralize authentication, timeouts, retries, circuit breakers, and error mapping in the adapter; keep business policies in their owning layer.
7. Wire implementations at the composition root and clearly specify profiles/beans used per environment.
8. Test with dummy configurations, fixed clocks, fake ports, and HTTP stubs; also verify binding and production configuration.

Separating configuration, secrets, clocks, and external services keeps each layer focused on its proper responsibility. The business layer expresses what the system must do and which conditions must hold; the infrastructure layer knows how to talk to the outside world; the composition root supplies environment-appropriate values and implementations. When these boundaries are clear, the application is easier to test, easier to switch providers in, and safer to deploy.
