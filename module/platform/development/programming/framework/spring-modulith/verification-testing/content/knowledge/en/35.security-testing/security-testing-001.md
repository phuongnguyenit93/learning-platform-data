# Do Not Put Real Secrets in Module Tests

## 1. Principle: test boundaries, do not grant external system access

In the `SPRING_MODULITH_VERIFICATION_TESTING` module, an `@ApplicationModuleTest` needs to verify a module's behavior **without real payment API keys, production database passwords, OAuth client secrets, or JWT signing keys**. A valid secret is not "test data" just because it is used in a staging or sandbox environment.

Putting real credentials into module tests creates two problems at once:

- **Security leaks:** secrets can end up in `src/test/resources`, logs, exceptions, HTTP cassettes, JUnit reports, screenshots, or CI artifacts.
- **Testing failures:** tests depend on the network, quotas, accounts, permissions, and changes in external services; tests can fail or pass falsely for reasons unrelated to module logic.

The goal of this lesson in the **Security testing** chapter is to write accurate Java/JUnit examples to isolate credentials at the outbound adapter, verify `@ApplicationModuleTest` without provider keys, and place guards in CI. Boundary checks using `ApplicationModules.verify()`, inter-module dependency rules, events, databases, and integration tests remain important, but **must not replace secret isolation**.

**Rule:** if a module test only needs to prove that a listener called a gateway with the right arguments, granting it permission to call the real gateway is unnecessary and dangerous. Replace the boundary with a mock, fake, or local stub appropriate for the test scope.

## 2. Real secrets, fake data, and sandbox credentials

| Data type | Use in module tests? | Solution |
| --- | --- | --- |
| Valid production API key | **No** | Mock the outbound port |
| Valid sandbox API key | **No for ordinary module tests** | Separate live provider test, if truly required |
| Production/staging database password | **No** | Testcontainers, isolated test schema and account |
| Active OAuth client secret | **No** | Local identity provider / mock OAuth endpoint |
| Real JWT private signing key | **No** | `@WithMockUser`, `jwt()`, or ephemeral keys generated in test |
| Cloud credentials for real resources | **No** | Local emulator or fake client |
| `synthetic-test-only-token` | Yes, because it grants no access | Fixture for local stub |
| UUIDs, BigDecimals, fake business state | Yes | Randomized/controlled test data |

**A sandbox credential is still a secret** if it can actually authenticate with the provider. Do not copy it into `application-test.yml` to make "tests look like production".

Sources through which secrets leak into tests can include source code, `.env` files, environment variables on developer/CI machines, mounted Kubernetes secrets, Spring configuration, build script dependencies, HTTP recordings, or debug logs. The solution is not just deleting hardcoded strings, but also **restricting the test's ability to receive or use real secrets**.

## 3. Designing the boundary for the `payment` module

Suppose `payment` receives `PaymentRequested` and then calls a payment provider. The domain/listener only knows about an outbound port; only the adapter knows about configuring the Authorization header.

```text
com.example.shop
├── ShopApplication.java
└── payment
    ├── PaymentRequested.java
    └── internal
        ├── PaymentGateway.java
        ├── PaymentEventHandler.java
        └── ProviderPaymentGateway.java
```

```mermaid
flowchart TD
    EVT["PaymentRequested"] --> HANDLER["payment.internal.PaymentEventHandler"]
    HANDLER --> PORT["PaymentGateway outbound port"]
    PORT --> TEST["Module test: Mockito mock"]
    PORT --> PROD["Production: ProviderPaymentGateway"]
    PROD --> CONFIG["Secret only in runtime adapter"]
    PROD --> PROVIDER["Payment provider"]
    TEST --> ASSERT["JUnit business verification"]
```

This boundary allows **a module test to verify event handling without making external HTTP requests**. `internal` classes do not need to be made public just so tests can access them; tests can be placed in the same package.

## 4. Domain events and outbound ports must never contain credentials

Public event, containing only business data:

```java
// com/example/shop/payment/PaymentRequested.java
package com.example.shop.payment;

import java.math.BigDecimal;
import java.util.UUID;

public record PaymentRequested(UUID orderId, BigDecimal amount) {
}
```

Internal outbound port:

```java
// com/example/shop/payment/internal/PaymentGateway.java
package com.example.shop.payment.internal;

import java.math.BigDecimal;
import java.util.UUID;

interface PaymentGateway {
    void authorize(UUID orderId, BigDecimal amount);
}
```

Listener:

```java
// com/example/shop/payment/internal/PaymentEventHandler.java
package com.example.shop.payment.internal;

import com.example.shop.payment.PaymentRequested;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
final class PaymentEventHandler {

    private final PaymentGateway gateway;

    PaymentEventHandler(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    @EventListener
    public void on(PaymentRequested event) {
        if (event.orderId() == null
                || event.amount() == null
                || event.amount().signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid payment request"
            );
        }

        gateway.authorize(event.orderId(), event.amount());
    }
}
```

There is no `providerApiToken` in `PaymentRequested`; the token does not pass through `ApplicationEventPublisher`, and is not replicated to the event registry, broker, logs, or subscribing modules.

**If events are externalized to Kafka/RabbitMQ**, this principle becomes even more important: the transport payload must be permitted communication data, not a channel for passing secrets to a receiving adapter.

## 5. Production adapters load secrets only at runtime

Example adapter using Spring Framework 6.1+ `RestClient`:

```java
// com/example/shop/payment/internal/ProviderPaymentGateway.java
package com.example.shop.payment.internal;

import java.math.BigDecimal;
import java.util.Map;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component("providerPaymentGateway")
final class ProviderPaymentGateway implements PaymentGateway {

    private final RestClient client;
    private final String token;

    ProviderPaymentGateway(
            RestClient.Builder builder,
            @Value("${payments.provider.base-url}") String baseUrl,
            @Value("${payments.provider.token}") String token) {

        if (token == null || token.isBlank()) {
            throw new IllegalArgumentException(
                    "Payment provider token is required"
            );
        }
        this.client = builder.baseUrl(baseUrl).build();
        this.token = token;
    }

    @Override
    public void authorize(UUID orderId, BigDecimal amount) {
        client.post()
                .uri("/authorizations")
                .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON)
                .body(Map.of(
                        "orderId", orderId.toString(),
                        "amount", amount
                ))
                .retrieve()
                .toBodilessEntity();
    }
}
```

This is a **technical skeleton**, not a full production payment client; it omits timeouts, retry policies, idempotency keys, and error mapping. What matters here is that **the token appears only in the adapter**, not in events, domain logic, or tests.

- Do not hardcode credentials in Java, YAML, test fixtures, or fallbacks.
- Do not log the token or generate a `toString()` on a configuration object that contains the token.
- An exception when a secret is missing should only describe **missing configuration**, not print the value.
- Production obtains the token via a controlled secret manager or configuration injection.
- Module tests will **replace this bean**, without loading runtime secrets.

## 6. Java/JUnit unit tests with a mocked outbound port

Unit tests do not need a Spring context or provider access:

```java
// src/test/java/com/example/shop/payment/internal/
// PaymentEventHandlerUnitTests.java
package com.example.shop.payment.internal;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.example.shop.payment.PaymentRequested;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PaymentEventHandlerUnitTests {

    @Test
    void validEventCallsPortWithCorrectData() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        var handler = new PaymentEventHandler(gateway);
        UUID orderId = UUID.randomUUID();

        handler.on(new PaymentRequested(
                orderId, new BigDecimal("125000")
        ));

        verify(gateway).authorize(
                orderId, new BigDecimal("125000")
        );
    }

    @Test
    void invalidAmountNeverReachesProvider() {
        PaymentGateway gateway = mock(PaymentGateway.class);
        var handler = new PaymentEventHandler(gateway);

        assertThrows(IllegalArgumentException.class, () ->
                handler.on(new PaymentRequested(
                        UUID.randomUUID(), BigDecimal.ZERO
                ))
        );

        verifyNoInteractions(gateway);
    }
}
```

Both tests verify **business behavior** and the input rejection branch. The tests do not know whether a token exists; there is no need to call `System.getenv` or Spring property resolution.

**Limitation:** this is a plain class unit test and does not verify that Spring has registered `@EventListener`. To verify wiring while still needing no secret, use `@ApplicationModuleTest`.

## 7. `@ApplicationModuleTest` replaces the exact outbound bean with `@MockitoBean`

Example test placed in `payment.internal` so it can see the package-private interface:

```java
// src/test/java/com/example/shop/payment/internal/
// PaymentSecretIsolationModuleTests.java
package com.example.shop.payment.internal;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.example.shop.payment.PaymentRequested;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class PaymentSecretIsolationModuleTests {

    @Autowired
    ApplicationEventPublisher events;

    @MockitoBean(name = "providerPaymentGateway")
    PaymentGateway gateway;

    @Test
    void eventIsHandledWithoutRealProviderCredential() {
        UUID orderId = UUID.randomUUID();
        var amount = new BigDecimal("125000");

        events.publishEvent(new PaymentRequested(orderId, amount));

        verify(gateway).authorize(orderId, amount);
    }

    @Test
    void invalidEventNeverContactsGateway() {
        assertThrows(IllegalArgumentException.class, () ->
                events.publishEvent(new PaymentRequested(
                        UUID.randomUUID(), BigDecimal.ZERO
                ))
        );

        verifyNoInteractions(gateway);
    }
}
```

**What is verified:** the `payment` module starts up within the test scope, `PaymentEventHandler` is a Spring bean receiving application events, and the event is translated into the expected port call. `ProviderPaymentGateway` is replaced by a mock by bean name, so there is **no HTTP egress and no real key needed**.

**Version note:** `@MockitoBean` is part of Spring Framework 6.2+ and requires a compatible Spring Boot/Spring Modulith version. On older versions, use the corresponding bean replacement mechanism such as `@MockBean` with the appropriate version configuration.

**Runtime note:** `@EventListener` is synchronous by default. If you use `@Async` or `@TransactionalEventListener(AFTER_COMMIT)`, immediate assertions are no longer sufficient; wait for business side effects with `Scenario`/Awaitility or trigger commit properly, **never use `Thread.sleep`**.

This test should not be "fixed" by injecting a valid API token if the context fails to start. Find the exact bean or configuration requiring the secret.

## 8. Why simply adding a `@Primary` fake bean is not enough

An approach that looks easy:

```java
@TestConfiguration
class FakeGatewayConfiguration {

    @Bean
    @Primary
    PaymentGateway fakeGateway() {
        return (orderId, amount) -> {};
    }
}
```

`@Primary` only prioritizes the bean during autowiring; **it does not guarantee the production adapter bean will not be instantiated**. The adapter might still resolve `@Value("${payments.provider.token}")`, or another background bean might still call the provider.

To remove the production dependency from module tests:

1. Override the exact outbound bean using `@MockitoBean` or the appropriate test bean replacement mechanism.
2. Or exclude the production adapter from the context using a **clearly designed and tested** conditional configuration or profile.
3. Check whether multiple `PaymentGateway` implementations exist; if so, use a bean name/qualifier to target the right one.
4. Audit other independent beans that have `RestClient`, `WebClient`, or auto-starting schedulers.

**Injecting a fake does not automatically make the production dependency disappear.**

## 9. If configuration is validated at startup: use synthetic properties, not real keys

Some systems register `@ConfigurationProperties` with `@Validated`/`@NotBlank`. Even if the outbound adapter is replaced, a configuration bean may still require property values for the Spring context to bootstrap.

For **module tests**, you can supply synthetic values solely to satisfy binding validation:

```java
@ApplicationModuleTest
@TestPropertySource(properties = {
    "payments.provider.base-url=http://127.0.0.1:9",
    "payments.provider.token=synthetic-test-only-token"
})
class PaymentConfigurationIsolationTests {
    // If only testing module behavior, you must still mock/exclude the adapter
    // so that no real HTTP requests are made.
}
```

`127.0.0.1` is loopback; `synthetic-test-only-token` grants no access. This is a **synthetic value**, not a sandbox credential.

**Do not use** fallback properties containing real tokens, such as `${PAYMENT_TOKEN:real-value}`. Do not point tests to production or sandbox URLs when the test question is unrelated to the provider. A mock bean can prevent the adapter from being created while another config bean still validates; handle **configuration scoping** rather than unconditionally disabling production validation.

Production must **fail fast when a required secret is missing**, whereas module tests should be independent of secrets because they do not exercise the egress path.

## 10. HTTP adapter tests using WireMock and a synthetic token

When you need to verify that the adapter sends the right HTTP request, use a **local stub** instead of the real provider. WireMock runs on loopback with a dynamic port; a synthetic token only helps verify the Authorization header.

```java
// src/test/java/com/example/shop/payment/internal/
// ProviderPaymentGatewayHttpTests.java
package com.example.shop.payment.internal;

import static com.github.tomakehurst.wiremock.client.WireMock.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class ProviderPaymentGatewayHttpTests {

    static final String DUMMY = "synthetic-test-only-token";

    static final WireMockServer server = new WireMockServer(
            com.github.tomakehurst.wiremock.core
                    .WireMockConfiguration.wireMockConfig()
                    .dynamicPort()
    );

    @BeforeAll
    static void start() {
        server.start();
    }

    @AfterAll
    static void stop() {
        server.stop();
    }

    @BeforeEach
    void reset() {
        server.resetAll();
    }

    @Test
    void sendsDummyAuthorizationOnlyToLocalStub() {
        server.stubFor(post(urlEqualTo("/authorizations"))
                .willReturn(aResponse().withStatus(204)));

        UUID orderId = UUID.randomUUID();
        var adapter = new ProviderPaymentGateway(
                RestClient.builder(),
                server.baseUrl(),
                DUMMY
        );

        adapter.authorize(orderId, new BigDecimal("125000"));

        server.verify(
                postRequestedFor(urlEqualTo("/authorizations"))
                        .withHeader(
                                "Authorization",
                                equalTo("Bearer " + DUMMY)
                        )
                        .withRequestBody(
                                matchingJsonPath(
                                        "$.orderId",
                                        equalTo(orderId.toString())
                                )
                        )
        );
    }
}
```

Requirements: WireMock 3.x or compatible API, Spring `RestClient`, and JUnit Jupiter. No real key or external network is needed. The test sits in the same package to instantiate the package-private adapter.

**Limitation:** a local stub verifies HTTP request formatting, not that the real provider accepts the credential or processes the transaction. A live sandbox smoke test (if required) is a **separate job** with tightly scoped and secured sandbox secrets, not an `@ApplicationModuleTest`.

## 11. Match the test type to the goal

| Goal | Test to run | Fake component | Real secret needed? |
| --- | --- | --- | --- |
| Validate event and call port | JUnit/Mockito | `PaymentGateway` | No |
| Verify Spring event wiring | `@ApplicationModuleTest` | `@MockitoBean` outbound adapter | No |
| Verify HTTP headers/JSON | WireMock adapter test | Local HTTP provider | No |
| Verify event payload | JSON allow-list/contract | DTO/fixture | No |
| Verify transactions | Testcontainers database | Test DB/account | Do not use production credentials |
| Verify access policy | Spring Security Test | Fake principal/token context | No |
| Verify JWT signature | Decoder/verifier + ephemeral key | Key generated inside test | No |
| Live provider sandbox | Separate integration job | No provider stub | **May need sandbox credential**, do not grant to module tests |

Module tests should protect domain + wiring **without permission to perform external side effects**. Adapter tests verify requests via a stub, while live integration has separate policies for credentials, data, quotas, and logs.

## 12. Spring Security test identity without real passwords/JWTs

When the goal is to test **authorization**, Spring Security Test can create a test security context.

```java
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(
    username = "synthetic-user",
    authorities = {"SCOPE_payments.write"}
)
void allowsAuthorizedBusinessAction() {
    // Call real service/controller in the test context and assert
    // authorization decision or business response.
}
```

`@WithMockUser` does not require a real password or OAuth client secret. **However, it also does not verify JWT signatures** or OAuth token exchange.

With Spring Security MockMvc resource server, you can use a request post-processor:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

// Illustrative snippet inside a MockMvc test against a real endpoint:
mockMvc.perform(
        post("/api/payments")
                .with(jwt().jwt(builder ->
                        builder.subject("synthetic-user"))
                        .authorities(
                                new SimpleGrantedAuthority(
                                        "SCOPE_payments.write"
                                )
                        ))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestJson)
);
```

`mockMvc`, `post`, `csrf`, `requestJson`, and the endpoint must be set up according to the application. `jwt()` creates a test authentication; **it does not prove signature verification**. To test cryptography, use dedicated test keys:

```java
import java.security.KeyPair;
import java.security.KeyPairGenerator;

KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
generator.initialize(2048);

KeyPair ephemeralTestKeys = generator.generateKeyPair();
```

Use an in-memory test key pair for JWT signing/verification or a local JWKS server; do not copy production private keys into the repository or fixtures.

**Transition:** The tests above isolate outbound ports and identity; next, protect events, logs, and CI so secrets cannot leak through other observability paths.

## 13. Event payloads must have a data allow-list

An event is data that can pass through multiple listeners, the event publication registry, logging, and potentially be externalized to a message broker. Do not turn it into a vehicle for passing secrets to an adapter.

Example **anti-pattern to avoid**:

```java
// Illustrative anti-pattern, DO NOT use as a public event:
record PaymentRequestedUnsafe(
        UUID orderId,
        BigDecimal amount,
        String paymentProviderApiKey
) {
}
```

Instead, keep `PaymentRequested(orderId, amount)` and attach Authorization at the outbound adapter. This mechanism not only prevents leaks: it also avoids making other modules depend on the `payment` module's security configuration.

A test using an allow-list of published fields:

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.example.shop.payment.PaymentRequested;
import java.math.BigDecimal;
import java.util.HashSet;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class PaymentEventContractTests {

    @Test
    void paymentEventContainsOnlyApprovedFields() {
        var event = new PaymentRequested(
                UUID.randomUUID(), new BigDecimal("125000")
        );

        var tree = new ObjectMapper().valueToTree(event);
        var fields = new HashSet<String>();
        tree.fieldNames().forEachRemaining(fields::add);

        assertThat(fields).containsExactlyInAnyOrder(
                "orderId", "amount"
        );
    }
}
```

If someone adds `providerApiKey`, `accessToken`, or another new field to the event, the allow-list test forces the change to be reviewed instead of slipping into the contract unnoticed.

**Limitation:** a field name allow-list does not prove that the value of an allowed field is free of credentials or PII. Consider data classification and test mapping/serialization when events are sent externally.

## 14. Prevent leaking Authorization via logs and exceptions

A secret might not be in an event yet still appear in:

- Request/response logging of `RestClient`/`WebClient` or HTTP interceptors.
- `Throwable.getMessage()`, stack traces containing sensitive URLs/query parameters.
- Lombok `@Data`, record `toString()`, or logging an entire config bean.
- `MockMvc` print output, JUnit assertions whose actual/expected values are tokens.
- HTTP cassettes, snapshots, test reports, container logs, and CI artifacts.
- Actuator `env`/`configprops` if masking and access permissions are misconfigured.

Controls to verify:

1. **Never log Authorization/Cookie/key headers**, even at DEBUG level.
2. Never include tokens in exception messages; only report missing/invalid configuration or a sanitized status code.
3. Never serialize configs containing secrets into events or DTOs.
4. When using recorded HTTP fixtures, strip credentials **before saving the file**.
5. Use a **synthetic marker**, not a real token, to test error logging paths.

Example assertion portion of a test with `OutputCaptureExtension` or a test appender:

```java
String dummy = "synthetic-test-only-token";

// 1. Configure the adapter to accept only dummy and the local provider stub.
// 2. Have the stub return HTTP 503 to trigger the real exception/log path.
// 3. Capture logs of the exact code path under test.

assertThat(capturedLogs).doesNotContain(dummy);
```

`capturedLogs` is **an illustrative variable supplied by the log-capture test fixture**, not a built-in Spring Modulith API. A test that merely asserts an empty string does not contain a token is meaningless: you must **trigger the error path you want to protect** and inspect the actual captured output.

**Caution:** log redaction verified on one execution path does not automatically guarantee that all request interceptors, background threads, and other log levels are safe. Combine logging configuration reviews, secret scanning, and tests for risky branches.

## 15. Production fail-fast does not conflict with secret-free module tests

In production, missing a required credential should cause the system to **refuse to start the outbound adapter** or report a controlled error, instead of fabricating an empty Authorization header.

Example deployment configuration using runtime variables:

```yaml
payments:
  provider:
    base-url: ${PAYMENTS_PROVIDER_BASE_URL}
    token: ${PAYMENTS_PROVIDER_TOKEN}
```

This is placeholder syntax, not a recommendation to store values in the repository. The actual mechanism can be a secret manager, orchestrator injection, or vault provided by operations.

If using `@ConfigurationProperties` with Bean Validation to check `@NotBlank`, a dedicated test can intentionally omit the token and verify fail-fast behavior. **You do not need a real token to test the missing-token branch.**

Distinguish three contexts:

| Context | Secret requirement | Correct behavior |
| --- | --- | --- |
| Production outbound adapter config | Valid credential required | Fail-fast if missing or invalid |
| Module test with mocked outbound port | No credential needed | Context starts, tests business behavior |
| Local adapter test with WireMock | Syntactically sufficient dummy token | Request goes to loopback, assert header and JSON |

**Do not weaken production validation** just to make module tests pass. Fix bean registration or test context scope. If a config bean is still bound even though the adapter is mocked, supply synthetic test-only properties or adjust configuration loading conditions—do not hunt for a developer's real key.

## 16. Block unintended egress in the test environment

Even when a test does not directly call a provider, some beans can initiate network requests on their own:

- Schedulers, health checkers, startup listeners, or recovery jobs.
- Auto-configured HTTP clients using default endpoints.
- A second adapter that was not mocked.
- Event externalization to Kafka or an external broker.
- `@SpringBootTest` tests bootstrapping the entire application instead of the relevant module.

**Goal:** module tests must have **zero unnecessary egress**. Ways to achieve this:

1. Audit the beans actually bootstrapped by `@ApplicationModuleTest`.
2. Replace every outbound port the scenario might touch.
3. For network integration tests, point to WireMock, a local emulator, or Testcontainers, never real URLs.
4. In CI, restrict job network egress if infrastructure permits.
5. Run tests with provider credentials **unset** to uncover hidden dependencies.
6. When tests must access a dependency repository, separate those permissions from permissions to call business providers.

A fake token may prevent authentication errors, but **it does not automatically make outbound HTTP calls safe**. Ensure endpoints only target loopback or test containers, or block requests before they are sent.

## 17. Testcontainers database without production passwords

If the `payment` module needs to verify transactions or idempotency, you can use PostgreSQL Testcontainers. Data and credentials belong strictly to the ephemeral database:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PaymentDatabaseTests {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", POSTGRES::getJdbcUrl
        );
        registry.add(
                "spring.datasource.username", POSTGRES::getUsername
        );
        registry.add(
                "spring.datasource.password", POSTGRES::getPassword
        );
    }

    // When running under a Spring test context, add @SpringBootTest
    // or the appropriate application/test slice configuration.
}
```

This snippet illustrates lifecycle and properties; you need a Spring Test context (`@SpringBootTest` or equivalent configuration), a JDBC/JPA driver, and suitable schema fixtures for a complete DB integration test.

**Test container** credentials are not production credentials; even so, they should not be logged. Ensure there is no fallback that accidentally connects to a staging or production database if Docker fails to start. A dedicated test DB does **not** automatically guarantee the outbound payment adapter is isolated.

### Transactions and events without real secrets

When testing `@TransactionalEventListener(AFTER_COMMIT)` or an outbox, verify commit/rollback with database tests and corresponding event publication tests. The HTTP provider's secret is unrelated to verifying **transaction boundaries**; do not allow tests to "pass through" to the real provider just because an event was committed.

## 18. CI: the module tests job must not inject provider secrets

Example GitHub Actions workflow for unit, module, and architecture tests:

```yaml
name: spring-modulith-security-tests

on:
  pull_request:

permissions:
  contents: read

jobs:
  module-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Run unit, module and architecture tests
        run: ./mvnw -B test
```

**Key point:** this job **does not pass** `PAYMENTS_PROVIDER_TOKEN`, OAuth client secrets, or production JWT signing keys into `env`. It only needs minimal permissions to check out, build, and test.

In an organization, CI may need permissions to pull private dependencies or Docker images; still grant least privilege to the specific job and do not pass those credentials into business code. Check reusable workflows, `secrets: inherit`, and automatic injection to avoid unintentionally receiving hidden secrets.

A **live sandbox smoke job**, if needed, must be separated from `@ApplicationModuleTest`:

- Have a clear owner, access policy, and schedule.
- Use dedicated, narrowly scoped, rotatable sandbox credentials.
- Never expose secrets to untrusted pull requests.
- Have quotas, test data cleanup, and mechanisms to limit external impact.
- Never put responses containing credentials into logs or artifacts.

**Never use production CI secrets to fix a "Could not resolve placeholder" error in module tests.**

## 19. Secret scanning and regression tests must complement each other

Secret scanning can detect API-key-like patterns in source, history, or artifacts depending on the tool; it **does not prove tests do not call real services**. Conversely, unit/module tests that require no keys can still miss a token committed in a fixture.

At least three gates are needed:

1. **Static/secret scanning:** detect and block valid secrets or suspicious data; review false positives.
2. **Runtime module isolation:** run `@ApplicationModuleTest` with no provider secrets supplied; outbound beans mocked and zero egress.
3. **Output contract/log tests:** event payloads, wire DTOs, logs, and errors contain no credentials.

One way to verify gate effectiveness on a test branch:

- Add a field outside the allow-list to `PaymentRequested` → the event contract test must fail.
- Remove the module test's mock bean while the production adapter still requires a secret → the test must fail clearly, not pick up a token from the environment.
- Modify adapter logging to deliberately print the synthetic token in the test error path → the redaction test must fail.
- Attempt to change a module to import a `payment.internal` implementation from another module → the architecture test must fail.

There is no need to create or write **real credentials** into the repository to prove the scanner works. Use synthetic test markers per the tool's documentation and organizational policy.

## 20. `ApplicationModules.verify()` checks structure, not secret values

Structural verification test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesStayWithinPublicBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In this example:

- `payment.PaymentRequested` is the module's public event API.
- `payment.internal.PaymentGateway` and `ProviderPaymentGateway` are implementations.
- Other modules should not import the adapter or internal secret configuration types.
- Package boundaries/`allowedDependencies` can be verified by `verify()` according to application configuration.

**Limitation:** `ApplicationModules.verify()` does not scan tokens in fixtures, check environment URLs, or read logs for Authorization headers. If needed, add ArchUnit/static analysis rules such as "domain does not depend on `RestClient`/`HttpHeaders`" or "event APIs do not declare `apiKey`"; these are **project-designed supplementary rules**, not default checks of `verify()`.

### Combined verification matrix

| Guarantee | Tool | Evidence |
| --- | --- | --- |
| No module dependency violations | `ApplicationModules.verify()` | Architecture test passes |
| Business events are handled | `@ApplicationModuleTest` | Mock port receives expected calls |
| No external provider calls | Mock/adapter isolation + CI egress policy | No outbound external HTTP |
| No tokens in messages | JSON event allow-list | Fields/schema match |
| HTTP adapter formats correctly | WireMock + synthetic token | Headers/path/body match on local stub |
| No token leaked on error | Log capture/redaction test | No synthetic marker found |
| No real credentials stored in repo | Secret scanning/review | Changed files scanned/reviewed |
| Database idempotency/transactions | Testcontainers DB | Commit/rollback/invariants hold |
| CI job has no provider credentials | CI permission/secret policy | Workflow configured with least privilege |

## 21. Anti-patterns to catch during review

| Anti-pattern | Risk | Alternative |
| --- | --- | --- |
| Copying production API keys into `application-test.yml` | Credentials end up in Git/history/CI | Mock outbound port |
| Using sandbox keys in every module test | Exposes sandbox key, wastes quota, flaky | Local stub + dummy token |
| Test calls `System.getenv("PAYMENTS_PROVIDER_TOKEN")` | Accidentally uses developer or CI key | Inject test double, never read real secrets |
| `@Primary` fake bean while production bean is still created | Adapter still resolves secret/egress | Override/exclude the exact bean |
| Hardcoding provider base URL in tests | Unintended external requests | WireMock/Testcontainers |
| Logging the full Authorization header | Credentials enter logs/artifacts | Redaction/sanitized logging |
| Passing tokens in events/DTOs | Secrets spread across modules/brokers | Only outbound adapter uses tokens |
| Using real private signing keys to test JWT | Test tokens may be trusted by real systems | Fake JWT context/ephemeral keys |
| Disabling production validation so tests pass | Production runs misconfigured without key | Split test scope, keep fail-fast |
| Running only `verify()` and assuming secret safety | Does not check runtime data | Secret scan + payload/log/egress tests |
| Setting `continue-on-error: true` on security jobs | CI stays green even when tests fail | Mandatory required checks |
| Recording live HTTP request cassettes | Credential headers saved in fixtures | Local stubs, scrub all recordings |

A good test must **not depend on real credentials** even when a developer has access to the production environment. That way, changing environments, machines, or CI runners never inadvertently changes what the test is authorized to access.

## 22. Diagnosing "module test requires a secret" errors

Example exception:

```text
Could not resolve placeholder 'payments.provider.token'
```

Do not add a real secret to the environment. Check in order:

```mermaid
flowchart TD
    ERROR["@ApplicationModuleTest demands provider token"] --> BEAN{"Which bean resolves the secret?"}
    BEAN -->|"Provider adapter"| MOCK["@MockitoBean or scope-exclude bean"]
    BEAN -->|"Validated config bean"| CONFIG["Test-only synthetic property / split config"]
    MOCK --> MULTI{"Any other adapters?"}
    MULTI -->|"Yes"| EGRESS["Audit beans, schedulers, listeners"]
    MULTI -->|"No"| VERIFY["Run module test without credentials"]
    CONFIG --> VERIFY
    EGRESS --> VERIFY
    VERIFY --> OUT{"HTTP egress or log leak?"}
    OUT -->|"Yes"| FIX["Fix boundary and redaction"]
    OUT -->|"No"| PASS["Check assertions and CI"]
```

Concrete checklist:

1. Inspect the **bean creation stack trace** to identify the class resolving the property.
2. If it is an outbound adapter, mock or exclude the **actual bean**; do not merely inject a fake elsewhere.
3. If it is properties validation, separate the configuration or supply a **synthetic value** only in tests.
4. If multiple implementations exist, use an explicit bean name/qualifier.
5. Check related `@Configuration` classes, schedulers, listeners, and auto-configurations.
6. Confirm `@ApplicationModuleTest` bootstraps only the intended module, not inadvertently the entire application.
7. Confirm any synthetic token used in adapter tests goes only to loopback.
8. Confirm events/contracts contain no credential fields.
9. Confirm CI does not automatically inject provider secrets.
10. Run the tests and inspect the report to be sure they were actually discovered, not skipped.

**A missing-secret error in a module test is usually a signal that the test boundary is not yet isolated**, not an invitation to supply real credentials.

## 23. Self-check exercises

**Question 1.** Why is a sandbox API key still inappropriate for an `@ApplicationModuleTest` checking `PaymentEventHandler`?

**Answer:** It is still a valid secret. The test only needs to verify which port the handler calls and with what data; the port can be replaced with a mock.

**Question 2.** A test has a `@Primary` fake gateway, yet Spring still reports `payments.provider.token` is missing. Why?

**Answer:** The production gateway bean can still be instantiated; `@Primary` only selects the preferred injection candidate. You must override or exclude the exact adapter or adjust bean registration.

**Question 3.** An adapter test needs to verify the Authorization header. Is a real key needed?

**Answer:** No. WireMock loopback and a synthetic token are sufficient to verify header formatting.

**Question 4.** Does `@WithMockUser` prove JWT signature verification?

**Answer:** No. It supplies a fake principal/authorities; test the JWT decoder separately with an ephemeral test key if you want to verify signatures.

**Question 5.** An externalized event has `providerApiKey` added to it, yet the module test still passes. Which check is missing?

**Answer:** Event payload contract/allow-list testing and data classification; never pass secrets inside events.

**Question 6.** A module test only passes when CI injects `PAYMENTS_PROVIDER_TOKEN`. What should be done?

**Answer:** Identify which bean requires the secret, decouple the outbound adapter from the module test, use synthetic config if required, and do not supply real tokens.

**Question 7.** A WireMock test uses a dummy token, but HTTP logging prints the entire Authorization header. Does it still need fixing?

**Answer:** Yes. In production, that exact logging path would expose the real token. Tests use a synthetic marker to detect the issue, after which redaction must be fixed.

**Question 8.** If `ApplicationModules.verify()` passes, does that guarantee all secret fixtures are safe?

**Answer:** No. `verify()` checks static dependencies; secret scanning, event/log tests, and CI policies protect other dimensions.

**Question 9.** Does using a Testcontainers database automatically isolate the adapter that calls the payment provider?

**Answer:** No. It only isolates the database; the HTTP port must still be mocked or pointed to a local stub.

**Question 10.** A real API key was committed and then deleted in the next commit. Is it safe now?

**Answer:** No. Treat the key as potentially compromised, rotate/revoke it, audit usage, and clean up history/artifacts according to organizational procedures.

## 24. Pre-merge checklist

- **Domain boundary:** events, module APIs, and domain services contain no `apiKey`, OAuth client secret, or private key.
- **Port/adapter:** outbound secrets belong only to production adapters, never passed across modules.
- **Module tests:** `@ApplicationModuleTest` replaces real outbound beans with mocks or test doubles; no provider key needed.
- **Bean replacement:** exact bean name/qualifier verified and no other egress adapters remain active.
- **Test properties:** no real credentials or real-value fallbacks in `application-test.yml`.
- **Local integration:** WireMock/local emulator with dummy token, loopback URL, no calls to external providers.
- **Security:** `@WithMockUser`/`jwt()` tests authorization; ephemeral keys used when testing signatures.
- **Event contract:** contains only approved fields, with allow-list tests as required.
- **Logs:** Authorization/tokens/passwords do not appear in exceptions, captured logs, snapshots, or artifacts.
- **Database:** uses test database/container, no production DB credentials.
- **Production config:** preserves fail-fast when required secrets are missing.
- **Architecture:** `ApplicationModules.verify()` protects dependency direction and `allowedDependencies`.
- **CI:** secret scanning, module tests, local HTTP tests, and required checks actually run; the module tests job receives no provider secrets.
- **Incidents:** if a real secret was exposed, rotate/revoke and audit rather than merely deleting the line of code.

**Conclusion:** Module tests must prove **Spring Modulith behavior without permission to affect real systems**. The approach is to place secrets behind outbound ports, replace adapters with `@MockitoBean` in `@ApplicationModuleTest`, use WireMock with synthetic tokens when testing HTTP, use security contexts/ephemeral keys for authentication, and protect events, logs, and CI with allow-lists, redaction, and least privilege. `ApplicationModules.verify()` helps maintain structural boundaries; secret scanning and runtime tests maintain data and access boundaries. **Never use real secrets as a condition for a module test to pass.**
