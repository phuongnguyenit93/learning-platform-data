# Configuring HttpTestTarget and HttpsTestTarget

In **Pact provider verification**, a contract published by a consumer is not enough to test a provider. The test suite must know **where the real provider application is listening** and **which protocol to use** to send the HTTP requests described in the Pact. In Pact JVM with JUnit 5, a **test target** object solves this: `HttpTestTarget` is for HTTP targets, while `HttpsTestTarget` is for HTTPS targets in Pact JVM versions that provide that class.

This lesson belongs to the **Pact provider** chapter, in the Java/Spring contract testing module with Pact, Pact Broker, and Spring Cloud Contract. We will build a provider verification for a Spring Boot application, supply a dynamic port from `@LocalServerPort`, assign the target via `PactVerificationContext`, and then extend to HTTPS/TLS, proxies, base paths, provider state, and CI/CD workflows.

**Objective:** Know exactly when to use HTTP or HTTPS targets, how to make verification actually call the running provider, distinguish the target URL from the provider name in the Pact, and avoid configurations that make tests green without testing the real system.

## 1. What Role Does the Test Target Play in Provider Verification?

Suppose `checkout-service` is a consumer of `order-service`. The consumer published a Pact for the interaction:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
```

and expects the response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-42",
  "status": "PAID",
  "totalAmount": 125000
}
```

On the provider side, the Pact verifier must:

1. Fetch one or more Pacts corresponding to the consumers to verify.
2. Prepare the **provider state** declared by the interaction, such as "order ORD-42 is paid."
3. Send `GET /orders/ORD-42` to the **running `order-service` application**.
4. Compare the actual response against the Pact's expectations and matching rules.
5. Report results and optionally publish verification results to Pact Broker with the exact provider version.

`HttpTestTarget` or `HttpsTestTarget` supplies the details to perform **step 3**: host, port, base path, and the corresponding connection method.

```mermaid
flowchart TD
    A["Pact of checkout-service"] --> B["JUnit 5 provider verification"]
    S["Provider state: ORD-42 is paid"] --> B
    B --> C["PactVerificationContext"]
    C --> T{"Configured target?"}
    T -->|HTTP| H["HttpTestTarget"]
    T -->|HTTPS| TLS["HttpsTestTarget"]
    H --> P["Real order-service app"]
    TLS --> P
    P --> R["Actual HTTP response"]
    R --> V["Compare against matching rules"]
    V --> O["Report verification result"]
```

**The test target is not the consumer's mock server.** In consumer tests, `MockServer.getUrl()` lets the real client call a simulated provider. In **provider tests**, the test target directs the verifier to call the **real provider**. If the target accidentally points to a mock/stub returning canned data, the test no longer proves the provider application satisfies the contract.

## 2. Distinguishing Provider Name, Test Address, and Pact Source

Three concepts are often confused:

| Concept | Example | Role |
|---|---|---|
| Pacticipant/provider name | `order-service` | Identifies the provider the Pact was written for |
| Pact source | Pact Broker, local Pact folder, or configured source | Supplies interactions to verify |
| Test target | `http://localhost:<port>` or `https://localhost:<port>` | Where the verifier actually sends HTTP requests |

In Java, `@Provider("order-service")` sets the **provider name**. `@PactBroker` or another Pact source annotation sets **where to fetch contracts**. Calling `context.setTarget(...)` sets the **HTTP/HTTPS address**.

A test with the right `@Provider` name but the wrong target host/port fails the goal. Conversely, a target hitting the right Spring Boot app with a mismatched provider name can prevent the verifier from loading the interactions to run.

### A Practical Request Example

- The Pact specifies method `GET`, path `/orders/ORD-42`, response status `200`, field `status = PAID`.
- Spring Boot starts on **random port** `49157`.
- Provider verification must send to `http://localhost:49157/orders/ORD-42`, not `localhost:8080` or the Pact Broker port.
- If the application only serves HTTPS on that port, the destination URL must be `https://localhost:49157/orders/ORD-42` and the TLS connection must succeed.

## 3. Two Target Types: HTTP and HTTPS

| Comparison point | `HttpTestTarget` | `HttpsTestTarget` |
|---|---|---|
| Protocol | HTTP without TLS | HTTPS with TLS |
| Typical case | Local Spring Boot test with HTTP server | Provider testing HTTPS endpoint or TLS-enabled server |
| Host | `localhost`, hostname/container host as appropriate | Similar, but must match certificate name validation |
| Port | Started HTTP port | Started HTTPS port |
| Base path | Appropriate prefix for application routes | Same prefix role |
| TLS verification | No TLS handshake | Includes TLS handshake, certificate/trust/hostname |
| Common mistake | Using HTTP to call a port accepting only HTTPS | Treating HTTPS target as automatically bypassing invalid certificates |

Depending on the **Pact JVM** version, constructors and options for HTTPS targets may differ. Examples in this lesson use a common three-argument constructor pattern: **host, port, base path**. When integrating into a project, check the API of your chosen `au.com.dius.pact.provider:junit5` or `junit5spring` artifact. Some versions and setups offer different SSL or target options, yet the principle holds: **the target must match the provider's actual protocol and TLS policy**.

### Selection Rules

- Provider app starts directly over HTTP in the test environment → use `HttpTestTarget`.
- Provider app genuinely accepts HTTPS → use `HttpsTestTarget` (or the HTTPS target mechanism matching your Pact JVM version).
- HTTPS terminates at a **reverse proxy/gateway**, while Spring Boot inside receives plain HTTP → choose the target matching **the entry point verification is intended to test**, not blindly copying the public URL.
- Want to test both provider logic and TLS/gateway configuration → you may need two separate test layers: direct provider contract verification and an integration test through the ingress/gateway.

## 4. Basic Structure of a Pact JUnit 5 Provider Test

A typical JUnit 5 provider test combines:

- `@Provider` to identify the provider.
- `@PactBroker` or another Pact source.
- `PactVerificationContext` to set the target and run interactions.
- `@BeforeEach` to configure the target once Spring Boot has a port.
- `@TestTemplate` with `PactVerificationInvocationContextProvider` so Pact supplies verification runs.
- `@State` to set up data for each interaction.

Test skeleton with Spring Boot:

```java
import au.com.dius.pact.provider.junit5.HttpTestTarget;
import au.com.dius.pact.provider.junit5.PactVerificationContext;
import au.com.dius.pact.provider.junit5.PactVerificationInvocationContextProvider;
import au.com.dius.pact.provider.junitsupport.Provider;
import au.com.dius.pact.provider.junitsupport.State;
import au.com.dius.pact.provider.junitsupport.loader.PactBroker;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.TestTemplate;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderProviderPactVerificationTest {

    @LocalServerPort
    int port;

    @Autowired
    OrderFixture fixture;

    @BeforeEach
    void setUp(PactVerificationContext context) {
        context.setTarget(new HttpTestTarget("localhost", port, "/"));
    }

    @State("order ORD-42 is paid")
    void paidOrderExists() {
        fixture.preparePaidOrder("ORD-42", 125000L);
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verifyPact(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

`OrderFixture` is an **application-defined helper**, not a built-in Pact class. Imports here match Spring Boot 3 for `@LocalServerPort`; older projects may use a different Spring Boot package. Annotation/provider classes must also be checked against your project's Pact JVM, JUnit 5, and Spring Boot versions.

In practice, the test also needs Pact Broker URL/authentication configuration, dependencies, test runtime, and fixture data. **The snippet illustrates how to attach the target**, rather than providing a standalone complete application.

## 5. Why Must You Use Spring Boot's Dynamic Port?

`@SpringBootTest(webEnvironment = RANDOM_PORT)` starts an **embedded web server** on an available port. The `@LocalServerPort` value is only known once the server starts.

```java
@LocalServerPort
int port;

@BeforeEach
void setUp(PactVerificationContext context) {
    context.setTarget(
        new HttpTestTarget("localhost", port, "/")
    );
}
```

With this approach:

1. Developers do not need to ensure port `8080` is free.
2. Two modules can run tests concurrently with fewer port conflicts.
3. CI does not rely on port setups from local developer machines.
4. The target points to **the exact Spring Boot instance the test just started**.
5. Test data can be isolated per test context/fixture.

Do not write:

```java
// Wrong if Spring Boot uses RANDOM_PORT.
context.setTarget(new HttpTestTarget("localhost", 8080, "/"));
```

This code can fail because nothing runs on `8080`, or worse: **call a different server already listening on `8080`** and produce misleading test results.

### Distinguishing `@LocalServerPort` from Other Ports

| Port | Meaning | Should it be used as target? |
|---|---|---|
| `@LocalServerPort` | Embedded application server port of the test context | **Yes**, if it is the provider under test |
| Standard configured `server.port` | Port set in application config | Do not target if the test overrides to random port |
| Management/Actuator port | Admin port when configured separately | No, unless the Pact specifically verifies the management API |
| Pact MockServer port | Consumer test mock port | **No**, because this is not the real provider |
| Pact Broker port | Pact storage service port | **No**, because it does not serve business endpoints |

## 6. Choosing the Right Time to Configure the Target

In the JUnit 5 pattern, `@BeforeEach` is the standard place to set the target after the test server has started and before `context.verifyInteraction()` is called.

Simplified lifecycle:

```text
Spring Test: create ApplicationContext
    |
    v
Embedded web server starts on random port
    |
    v
JUnit/Pact: create invocation for Pact interaction
    |
    v
@BeforeEach: context.setTarget(...)
    |
    v
@State: prepare state matching interaction
    |
    v
@TestTemplate: context.verifyInteraction()
    |
    v
Verification result
```

This diagram shows **conceptual order**. Exact callback/state-handler ordering is governed by the Pact JUnit 5 extension and can vary by version. What is mandatory is that the target is registered **before the verifier needs to send requests**.

### Why Not Read the Port into a Static Variable in `@BeforeAll`?

At the `@BeforeAll` stage, the server/context may not have finished starting; instance field `@LocalServerPort` is also not naturally accessible from a static method. Workarounds using a shared static port easily cause race conditions when multiple test classes run in parallel.

Prefer `@BeforeEach` with the port injected by Spring into the test instance, or another lifecycle setup **proven compatible** with your test framework version.

If `PactVerificationContext` is `null` in a custom setup callback, check the Pact extension lifecycle API you are using; do not rush to replace it with a static or hardcoded port target.

## 7. Base Path and Request Paths in Pacts

A constructor like:

```java
new HttpTestTarget("localhost", port, "/")
```

has a final parameter commonly used for the target's **base path**. This part matters greatly when the Spring app runs under a context path or a gateway adds a prefix.

Suppose the Pact requires:

```text
GET /orders/ORD-42
```

and the app under test runs at:

```text
http://localhost:49157/orders/ORD-42
```

Then target prefix `"/"` fits. If the real app runs under Spring context path `/api`, the URL may be:

```text
http://localhost:49157/api/orders/ORD-42
```

Choose **one consistent way** to represent the prefix:

- Pact path is `/orders/ORD-42` and target base path is `/api`, if your Pact version's path-joining behavior behaves as expected.
- Or Pact path already records `/api/orders/ORD-42` and target base path is `/`, if that is the URL consumers actually call.

**Do not add `/api` to both the Pact path and the target base path** if joining them turns the actual request into `/api/api/orders/ORD-42`.

### Path Distinction Table

| Pact request path | Target base path | Resulting path received |
|---|---|---|
| `/orders/ORD-42` | `/` | `/orders/ORD-42` |
| `/orders/ORD-42` | `/api` | `/api/orders/ORD-42`, if target version joins as expected |
| `/api/orders/ORD-42` | `/` | `/api/orders/ORD-42` |
| `/api/orders/ORD-42` | `/api` | Risk of duplicating `/api` |

Do not guess about trailing `/`, URL encoding, or `path` joining across multiple proxy layers. Inspect the actual request received by the provider in tests and align paths with the interface consumers use.

## 8. When to Use `HttpsTestTarget`?

If the provider only serves **HTTPS** at the address the verifier calls, requests must go over TLS. For example, a Spring Boot instance configured with SSL:

```text
https://localhost:52341/orders/ORD-42
```

Conceptual Pact JVM configuration:

```java
import au.com.dius.pact.provider.junit5.HttpsTestTarget;

@BeforeEach
void setUp(PactVerificationContext context) {
    context.setTarget(
        new HttpsTestTarget("localhost", port, "/")
    );
}
```

`HttpsTestTarget` plays a role analogous to `HttpTestTarget`, using HTTPS when the target is executed. Import/constructor syntax **must be checked against your Pact JVM version**. The snippet illustrates selecting an HTTPS target, not a guarantee that every Pact JVM version exposes the exact same constructor or SSL configuration API.

**Important:** Using `HttpsTestTarget` does not mean Pact automatically provisions certificates, trusts self-signed certificates, or skips hostname validation. Those concerns belong to the server's TLS configuration and the verifier's HTTP client.

## 9. Enabling HTTPS on the Spring Boot Test Server

For `HttpsTestTarget` to work, the provider app must genuinely listen on HTTPS. A Spring Boot test environment can be configured conceptually as follows:

```yaml
# Example configuration dedicated to a test environment, not a file to create in this lesson.
server:
  port: 0
  ssl:
    enabled: true
    key-store: classpath:certs/provider-test.p12
    key-store-type: PKCS12
    key-store-password: REPLACE_WITH_TEST_SECRET
```

In a real environment:

- The test keystore must exist and hold a valid private key/certificate.
- Passwords come from controlled test config or a secret store, never committing real passwords into the repository.
- `server.port: 0` requests a random port; `@LocalServerPort` receives the assigned port.
- The certificate must match the host used by the target (e.g., having a Subject Alternative Name for `localhost` if the verifier calls `localhost`).
- The certificate's trust chain must be accepted by the verifier via a proper truststore/TLS configuration.
- If using mutual TLS, the verifier needs a client certificate as required by the server.

This snippet only explains HTTPS prerequisites; it cannot run from YAML alone without supplying the keystore, trust configuration, and Spring Boot application.

### Example JUnit 5 Test Using an HTTPS Target

```java
@Provider("order-service")
@PactBroker
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class HttpsOrderProviderPactTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void configure(PactVerificationContext context) {
        context.setTarget(
            new HttpsTestTarget("localhost", port, "/")
        );
    }

    @TestTemplate
    @ExtendWith(PactVerificationInvocationContextProvider.class)
    void verify(PactVerificationContext context) {
        context.verifyInteraction();
    }
}
```

The class above intentionally focuses only on the target; running it completely still requires Pact interactions, corresponding provider states, SSL test config, imports, and appropriate dependencies. **Enabling SSL is Spring/server's responsibility; choosing the HTTPS target is the Pact verifier's responsibility.** Both must align.

## 10. SSL/TLS: Why Does the Right Target Still Hit Connection Errors?

With HTTP, a client can connect immediately to host/port once the server is ready. With HTTPS, a **TLS handshake** stage precedes exchanging HTTP requests/responses.

Common errors:

| Error/symptom | Possible meaning | Resolution |
|---|---|---|
| `SSLHandshakeException` | Untrusted certificate chain, incompatible TLS version/cipher, or mTLS failure | Check certificate, truststore, mTLS, and handshake logs |
| `PKIX path building failed` | Client cannot find a trusted CA chain | Configure test truststore with the right CA/certificate |
| Hostname verification failed | Certificate is invalid for the host the verifier calls | Use matching SAN/hostname; do not spoof hosts |
| `NotSslRecordException` or similar | Sending TLS traffic to a plain HTTP port | Use HTTP target or enable TLS on that port |
| Server reports `plain HTTP request sent to HTTPS port` | Sending plain HTTP to an HTTPS port | Use HTTPS target |
| `Connection refused` | Wrong port/host or server not listening yet | Read `@LocalServerPort`, check readiness |
| Timeout during handshake | Network, proxy, TLS config, or overloaded server | Inspect connection path and controlled timeouts |
| HTTP 404 after TLS succeeds | TLS works, but path/prefix is wrong | Check base path and Pact request path |

Do not "fix" TLS errors by **globally disabling certificate verification** or trusting all certificates in an HTTP client reused by production code. Doing so hides critical misconfigurations and creates security risks.

### Safer Configuration for Tests

- Use test certificates with matching SANs signed by a team-managed test CA.
- Supply that CA/certificate to the **JVM/verifier truststore in the test environment**.
- If client certificates are required, configure a verifier-specific keystore with secure access.
- Separate test TLS config from production; never pull real secrets to run contract tests.
- Only use an "insecure" option if explicitly approved for experimentation, confined strictly to the test process, and proven not to leak into production runtime.

JVM system properties like `javax.net.ssl.trustStore` and `javax.net.ssl.trustStorePassword` are familiar Java TLS mechanisms, yet how a Pact target/HTTP client honors them depends on the transport implementation. When configuring, verify **the client actually uses the intended truststore**, rather than merely seeing a property set in the application test.

## 11. HTTPS Termination at a Reverse Proxy: Where Should the Target Point?

A production system often looks like:

```text
consumer
   |
   | HTTPS
   v
ingress / API gateway / reverse proxy
   |
   | internal HTTP
   v
order-service (Spring Boot)
```

In this diagram, there are **two valid test points that answer two different questions**.

**Provider verification directly against Spring Boot:**

```text
HttpTestTarget("localhost", randomPort, "/")
```

Goal: prove the **provider application** satisfies requests/responses per Pact, independent of gateway TLS or routing configuration.

**Testing through the HTTPS ingress/gateway:**

```text
HttpsTestTarget("test-gateway.example", 443, "/orders-api")
```

Goal: test the path through the gateway, including routing, path rewrites, certain headers, and entry-point TLS, if the test environment actually provides the gateway.

The results of these two approaches **are not equivalent**:

- Direct tests can pass while gateway configuration is broken.
- Gateway tests can fail due to TLS/certificates, rate limits, or auth without the backend app being wrong.
- Contract verification can complement integration tests through the gateway, yet does not automatically prove every infrastructure behavior unless explicitly specified and executed.

**Decide the target based on the boundary you want to verify**, not merely because the production URL starts with `https://`.

## 12. Do Not Confuse `HttpsTestTarget` with Full Security Testing

HTTPS provides an encrypted channel and endpoint authentication when properly configured. Pact verification checks **the application's HTTP behavior against the contract**, and using an HTTPS target proves the verifier can send requests over TLS to the tested endpoint.

It **does not automatically prove**:

- The server disabled all weak TLS versions/ciphers.
- Production certificates have proper lifecycle/renewal.
- Real clients enforce certificate pinning per their policy.
- The API enforces authorization accurately across all roles.
- mTLS identities and access policies of other services work.
- OAuth tokens carry proper scopes in every scenario.
- The gateway does not expose unintended endpoints.

These cases require appropriate **security tests, TLS configuration tests, integration tests, or operational checks**. If consumers need an `Authorization` header in HTTP contracts, Pact can test how the provider responds across certain auth scenarios, yet you should not use real production tokens or treat the mere presence of a header as full authorization proof.

## 13. Provider State Is Still Needed Even with the Right Target

Setting `HttpTestTarget` or `HttpsTestTarget` only solves connectivity. If the Pact expects a response for a paid order while the database has no such order, provider verification can still return `404` instead of `200`.

Suppose an interaction has:

```text
given: "order ORD-42 is paid"
request: GET /orders/ORD-42
response: 200 + status PAID
```

The provider must set up state:

```java
@State("order ORD-42 is paid")
void preparePaidOrder() {
    fixture.resetOrder("ORD-42");
    fixture.insertPaidOrder("ORD-42", 125000L);
}
```

Here `fixture` is an illustrative helper. It can use repositories, data builders, or internal setup APIs in the test environment.

### Why Does Data Need Isolation?

1. Multiple interactions may use the same ID while requiring different states.
2. Parallel CI jobs may create or delete records simultaneously.
3. A failing provider state can mislead reviewers into suspecting a URL/target error.
4. Transactions on the test thread do not automatically roll back changes processed on HTTP server threads.
5. Auxiliary file/object storage and queues may require cleanup outside the database.

A target with the right address still will not keep tests stable if fixtures rely on shared data. Distinguish **connection failure**, **state setup failure**, and **contract mismatch** in logs.

## 14. Do Not Turn the Target into a Direct Dependency of Business Logic

`HttpTestTarget` and `HttpsTestTarget` belong to **provider test infrastructure**. Production domain/service/controller code should know nothing about Pact target classes.

Reasonable layout:

```text
src/main/java/
    OrderController
    OrderService
    OrderRepository

src/test/java/
    OrderProviderPactVerificationTest
    OrderFixture
```

The production app handles HTTP requests, validates, queries, and returns data normally. Pact tests create the Spring application context, start the server, and direct the verifier to that port.

Similarly, consumer code must not import `HttpTestTarget`: consumer tests have their own `MockServer` to test the client. This separation keeps test libraries out of production artifacts and lets test stages evolve independently.

## 15. Maven/Gradle: Essential Dependencies

For Spring Boot/JUnit 5 projects, Pact provider tests typically need the appropriate JUnit 5 provider artifact. Example **Maven snippet**:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>au.com.dius.pact.provider</groupId>
        <artifactId>junit5spring</artifactId>
        <version>REPLACE_WITH_COMPATIBLE_PACT_VERSION</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

And **Gradle Kotlin DSL** in a project already using the Spring Boot plugin/BOM:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation(
        "au.com.dius.pact.provider:junit5spring:REPLACE_WITH_COMPATIBLE_PACT_VERSION"
    )
}

tasks.test {
    useJUnitPlatform()
}
```

`REPLACE_WITH_COMPATIBLE_PACT_VERSION` is a placeholder, not a directly downloadable version. Pick a Pact JVM version compatible with your JDK/JUnit/Spring and matching the target API in use. If tests do not require Spring-specific integration, `au.com.dius.pact.provider:junit5` can be used with appropriate configuration.

With Spring Cloud Contract, the test/stub ecosystem differs: SCC generates provider tests from a contract DSL and does not use Pact JVM's `HttpTestTarget`/`HttpsTestTarget` as a shared configuration block. Do not mix classes from the two tools merely because both make HTTP calls.

### Why a Green Build Is Not Enough

A build that adds dependencies without a matching `@TestTemplate` may run zero verifications. Check **how many interactions were tested**, the Pact source, provider states, target port, and matching results; do not look solely at `BUILD SUCCESS`.

## 16. Provider Verification Against an Externally Started Server

Not every provider is started via `@SpringBootTest(RANDOM_PORT)`. A provider may run in a container, a shared test environment, or a separate process.

Example scenarios:

```text
Provider service:
    host = order-service.test.internal
    port = 8080
    protocol = HTTP
    basePath = /api

Pact verifier:
    HttpTestTarget("order-service.test.internal", 8080, "/api")
```

Or:

```text
Provider service:
    host = api.test.example
    port = 443
    protocol = HTTPS
    basePath = /orders

Pact verifier:
    HttpsTestTarget("api.test.example", 443, "/orders")
```

With external targets:

- Ensure the service is **ready** before running Pact verification.
- Do not use local ports if the service sits inside a Docker network unreachable that way by the test JVM.
- Do not assume `localhost` inside a container means the host or another container.
- Hostnames/ports must come from controlled test configuration.
- In shared environments, provider state data and cleanup must avoid affecting other tests.
- Do not point contract verification at production when interactions write data, unless under a dedicated controlled workflow and safe test design.

### Choosing Hosts for Containers

In a CI job, `localhost` always refers to **the network namespace where the verifier runs**, not necessarily where the provider runs. If verifier and provider are in separate containers, use the service/container DNS name and internal port reachable from the verifier. If running JVM tests on the host with forwarded container ports, use the host-published hostname/port.

This is a frequent cause of `Connection refused` even when the provider container reports "healthy."

## 17. Request Headers, Authentication, and Host Header

The target determines the connection destination, while Pact interactions may require HTTP headers:

```http
GET /orders/ORD-42 HTTP/1.1
Accept: application/json
Authorization: Bearer <test-token>
```

If the API requires authentication, the test environment needs a consistent strategy:

- The consumer Pact describes headers or value patterns the client must send.
- Provider tests can use mock tokens accepted by the test environment or approved test authentication mechanisms.
- Never copy real production tokens into Pact files.
- If dynamic tokens are needed, apply a header generation/injection approach compatible with your Pact JVM version and security guidelines.
- Real access-control testing should be supplemented across relevant roles and states.

### Virtual Hosts and HTTPS

With HTTPS, the hostname plays a critical role in **TLS certificate validation and SNI**. If an API only serves requests targeting `api.test.example`, changing the host to `127.0.0.1` even with the right port can fail the handshake or virtual-host routing.

Avoid "fixing" this by disabling hostname verification. If you need to test a local server over HTTPS, use a certificate with SANs for the test host or set up matching DNS/host mappings and truststore.

## 18. Reading Logs: Target Error or Contract Error?

Divide failures into three layers:

### Layer 1 — Unable to Connect

Example:

```text
Connection refused: localhost/127.0.0.1:8080
```

Check host, port, provider readiness, HTTP/HTTPS scheme, proxy, and container networking. Do not edit matching rules yet because **the verifier has not received a response to match**.

### Layer 2 — Connected, but Wrong API URL or Precondition

For example, a `404` response due to wrong path or missing data from provider state. Check target base path, context path, controller mappings, fixtures, and the Pact request path.

If the provider returns `401` or `403`, check test authentication, permissions, headers, and handlers; do not automatically attribute status errors to matchers.

### Layer 3 — Real Response Violates the Pact

For example, status `200` and body:

```json
{"id":"ORD-42","status":"PAID","amount":125000}
```

while the Pact requires field `totalAmount`. Here connection and routing are both working; the issue is **contract compatibility**.

Do not change the target when the real response has the wrong type or missing fields. If the provider intentionally changed the API, coordinate with consumers, verify relevant versions, and roll out under a compatibility plan.

### Diagnostic Table

| Symptom | Where to check first | What not to do |
|---|---|---|
| `Connection refused` | Port, host, server startup, container DNS | Hardcode `8080` to avoid random port |
| TLS handshake error | HTTPS target, truststore, certificate, hostname | Disable certificate validation globally |
| `404` on all interactions | Base path, context path, route mappings | Edit Pact paths without checking what consumers call |
| `404` on just one interaction | Provider state/fixture or requested resource ID | Immediately change status expectation from 200 to 404 |
| `401/403` | Security, test token, headers, roles | Put production tokens inside Pacts |
| `500` | Provider exception/logs, fixture data | Relax body matchers to mask errors |
| Body missing field | Provider serializer/API behavior | Blame `HttpTestTarget` protocol mismatch |
| Pact has zero interactions | Provider name, Pact source/selectors/Broker | Mark as pass because "0 tests" |
| Test passes without calling real app | Target points to a stub/mock | Treat result as valid provider verification |

## 19. Relationship Between Target and Pact Broker

Pact Broker is not the provider application's HTTP target; it supplies Pacts so the verifier knows **which interactions to test**.

A clear flow:

```mermaid
flowchart TD
    A["Consumer test"] --> B["Publish Pact with consumer version"]
    B --> C["Pact Broker"]
    D["Provider build/test version"] --> E["Provider verification"]
    C --> E
    E --> F{"Choose target"}
    F -->|HTTP| G["HttpTestTarget"]
    F -->|HTTPS| H["HttpsTestTarget"]
    G --> I["Running provider"]
    H --> I
    I --> J["Compare real response against Pact"]
    J --> K["Publish verification + provider version"]
    K --> C
    C --> L["Evaluate deployability"]
```

In the provider pipeline:

1. Start the right provider application/version.
2. Prepare networking and the matching HTTP/HTTPS target.
3. Fetch relevant Pacts via Broker or selected source.
4. Run provider verification with provider state and target.
5. Publish results tagged with the **provider version**.
6. Use results to evaluate consumer/provider versions expected to work together.

A passing verification on an **older provider version** is not evidence for a new provider version. Likewise, switching the target to a different gateway after tests pass can alter the verified boundary; explicitly document the environment and target tested.

## 20. Connecting to `can-i-deploy` and API Changes

When Pact Broker supports version-based compatibility checks, a deployment decision can rely on:

- Consumer versions running or slated to run in the environment.
- Provider version about to deploy.
- Relevant Pacts and version-matched verification results.
- Up-to-date environment/deployment records.

`can-i-deploy` relies on published **verification evidence**. It does not send requests to `HttpTestTarget` or `HttpsTestTarget` at evaluation time. Therefore, if a provider pipeline "passed" without publishing results with the right version, the Broker may lack compatibility evidence.

Conversely, if tests only hit a demo server that does not correspond to the release build, published verification results should not be used as safe deployment evidence either. **Pact source, provider build, and test target must be traceable within the same workflow.**

## 21. Comparing Pact Targets with Other Tools

In the Java/Spring ecosystem:

| Tool/mechanism | Target of test | How it differs from `HttpTestTarget`/`HttpsTestTarget` |
|---|---|---|
| Pact consumer `MockServer` | Simulated server receiving requests from real client | Does not verify real provider |
| Pact provider `HttpTestTarget` | Real HTTP provider | Provides destination path for verifier requests |
| Pact provider `HttpsTestTarget` | Real HTTPS provider | Also sends to provider, requiring proper TLS |
| Spring `MockMvc` | MVC layer inside application context, may not open network socket | Does not need real HTTP host/port for that test style |
| Spring `WebTestClient`/`TestRestTemplate` | HTTP client testing application per config | An API-calling client, does not run Pact verification itself |
| Spring Cloud Contract Verifier | Provider tests generated from contract DSL | Separate toolset and config style, does not use Pact targets |
| Pact Broker | Repository of Pacts/versions/verifications | Not a server exposing business endpoints |

Never put a Pact `MockServer` in the provider target slot just because both are HTTP servers. Using `MockMvc` also does not mean Pact `HttpTestTarget` connects automatically; pick the target type matching how the app is run.

## 22. Practice Scenarios: Choosing the Right Target

Consider four test environments:

**A. Spring Boot running with RANDOM_PORT and HTTP.**

```text
@LocalServerPort = 49157
server.ssl.enabled = false
```

**Answer:** `HttpTestTarget("localhost", 49157, "/")`.

**B. Spring Boot enabling TLS directly on RANDOM_PORT.**

```text
@LocalServerPort = 52341
server.ssl.enabled = true
test certificate has SAN localhost
```

**Answer:** `HttpsTestTarget("localhost", 52341, "/")` in supported versions, alongside appropriate truststore/SSL configuration.

**C. HTTP application serving only under `/api/v1`.**

```text
provider HTTP port = 49157
controller route = /api/v1/orders/ORD-42
Pact path = /orders/ORD-42
```

**Answer:** You can use `HttpTestTarget("localhost", 49157, "/api/v1")` if your target version joins paths properly. Or update contract/context path definitions to match **the interface consumers actually call**. Inspect the final request to avoid duplicating prefixes.

**D. HTTPS ingress connecting to Spring Boot over internal HTTP.**

```text
external = https://api.test.example/orders
internal = http://order-service:8080/
```

**Answer:** Use `HttpTestTarget` if the goal is solely direct verification of the internal provider. Use `HttpsTestTarget` if you want to verify the endpoint through the HTTPS ingress. Ensure hostname/TLS/base path align with the chosen direction.

### Additional Exercise

Test snippet:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ProviderTest {

    @LocalServerPort
    int port;

    @BeforeEach
    void before(PactVerificationContext context) {
        context.setTarget(
            new HttpTestTarget("localhost", 8080, "/api")
        );
    }
}
```

Identify the flaws:

1. `RANDOM_PORT` is used, yet the target hardcodes `8080`.
2. Prefix `/api` may be right or wrong depending on the Pact path and server context path.
3. If the app enables HTTPS, an HTTP target is the wrong protocol.
4. The snippet lacks `@Provider`, Pact source, `@TestTemplate`, and `verifyInteraction()`, so it is not yet a complete provider verification.

Port fix for HTTP tests:

```java
@BeforeEach
void before(PactVerificationContext context) {
    context.setTarget(
        new HttpTestTarget("localhost", port, "/api")
    );
}
```

This only fixes the **connection destination**. You still must complete the Pact verification parts and verify the actual base path.

## 23. Pre-Run Checklist for Provider Verification

- [ ] Read Pact interactions and confirmed provider name matches `@Provider`.
- [ ] Selected the right Pact source for relevant consumer versions.
- [ ] `@SpringBootTest(RANDOM_PORT)` starts the embedded web server when testing the Spring app locally.
- [ ] Target receives **`@LocalServerPort`**, never assuming `8080` with random ports.
- [ ] `HttpTestTarget` is used for plain HTTP; `HttpsTestTarget` is used for HTTPS per supported version.
- [ ] For HTTPS, certificates, SANs, truststore, TLS version, and mTLS (if any) are configured properly without recklessly disabling security checks.
- [ ] Target base path and Pact request path neither duplicate nor drop prefixes.
- [ ] For containers/CI, `localhost`, hostnames, and ports are understood within the real network namespace.
- [ ] `PactVerificationContext.setTarget(...)` is called before `verifyInteraction()`.
- [ ] `@TestTemplate` with the Pact JUnit 5 extension actually executes each interaction.
- [ ] Provider state creates deterministic, isolated data with cleanup where needed.
- [ ] Target points to the **real** provider app of the right build, not a stub, Pact Broker, or consumer mock server.
- [ ] On failures, connection/TLS errors, path/fixture errors, and responses violating matching rules are distinguished.
- [ ] Results are published with the right provider version to support Pact Broker/CI/CD deployment decisions.
- [ ] Gateway, performance, security, or TLS requirements beyond contract scope are tested at appropriate layers.

**Remember:** `HttpTestTarget` and `HttpsTestTarget` bridge the **Pact provider verifier** and the **running provider application**. Both require accurate host, port, and base path; HTTPS also requires trusted TLS setup. With Spring Boot, combining `@SpringBootTest(RANDOM_PORT)`, `@LocalServerPort`, and `context.setTarget(...)` decouples tests from fixed ports. A properly configured target lets Pact genuinely catch breaking changes at the HTTP boundary; provider state data, matching rules, Pact Broker, and CI/CD complete the compatibility evidence for deployed versions.
