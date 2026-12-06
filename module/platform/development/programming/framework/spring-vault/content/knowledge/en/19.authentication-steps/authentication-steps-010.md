# Testing AuthenticationSteps with Mock Inputs and Responses

## 1. Context and Objectives

In the **Authentication Steps** chapter of the **SPRING_VAULT** module, a Java application needs a Vault client token to access HashiCorp Vault via `VaultTemplate`, read KV secrets, call Transit encryption, or use PKI. For workload authentication methods such as AppRole, Kubernetes, or AWS, obtaining a token takes multiple steps: reading credentials, transforming inputs, sending a request to Vault, receiving the response, and building a token object.

Spring Vault provides `AuthenticationSteps` to **describe the authentication step chain**, along with `AuthenticationStepsExecutor` or `AuthenticationStepsOperator` to **execute** that chain. During development, we can use **mock inputs and mock responses** to verify the flow without needing a live Vault server for every test.

After this lesson, you will be able to:

- Distinguish between testing credential transformations, testing the login flow's HTTP contract, and integration testing with a real Vault.
- Use `fromSupplier`, `map`, `zipWith`, `login(Function)`, `login(String, ...)`, and HTTP mocks to test the pipeline.
- Assert the HTTP method, path, request body, `auth.client_token` response structure, and token metadata.
- Test invalid inputs, `403`, `5xx`, malformed JSON responses, timeouts, rotated credentials, and execution order.
- Use Reactor `StepVerifier` for `AuthenticationStepsOperator` in reactive applications.
- Keep real tokens, JWTs, SecretIDs, and private keys out of source code, fixtures, and logs.

> All hostnames, RoleIDs, SecretIDs, and Vault tokens in the examples are **fake** values. Examples using `RestClient`/`MockRestServiceServer` apply to Spring Framework 6.1+ and the corresponding Spring Vault 4.x line. If your project uses Spring Vault 3.x, adapt them to the synchronous `RestOperations`-based API.

## 2. How Does AuthenticationSteps Work?

### 2.1. Pipeline Stages

| Stage | API | Role | Testing Boundary |
|---|---|---|---|
| Input | `AuthenticationSteps.fromValue(...)` | Uses a direct value; available since Spring Vault 2.3 | Value is passed correctly |
| Input | `AuthenticationSteps.fromSupplier(...)` | Fetches value when the flow runs | Supplier invocation count, current data |
| HTTP input | `fromHttpRequest(...)` | Fetches credential/identity over HTTP outside Vault | Method, URL, body/response from HTTP mock |
| Vault HTTP | `fromVaultRequest(...)` | Fetches data from Vault in an intermediate step | Vault path/headers and returned data |
| Transformation | `map(Function)` | Converts data between states | Format, validation, transformed values |
| Combination | `zipWith(other)` | Combines two sources such as RoleID and SecretID | Does not swap the two inputs |
| Observation | `onNext(Consumer)` | Executes a callback at an intermediate state | Callback runs without leaking secrets |
| Completion | `login(Function)` | Maps current value to a `VaultToken` | Mock token, exceptions when mapping fails |
| Completion | `login("auth/{mount}/login", mount)` | POSTs to Vault endpoint and parses login response | HTTP request/response and actual token parsing |

Since **Spring Vault 4.1**, `loginAt("approle")` is a concise variant for POSTing to `auth/approle/login`. On older versions, use `login("auth/{mount}/login", "approle")`.

`AuthenticationSteps` **only defines the flow**; it does not yet execute requests or read supplier values. Execution happens when:

- `AuthenticationStepsExecutor.login()` runs synchronously and returns a `VaultToken`. The executor implements `ClientAuthentication`, so it can be combined with a session manager.
- `AuthenticationStepsOperator.getVaultToken()` returns a `Mono<VaultToken>` and the steps execute upon reactive subscription.

~~~mermaid
flowchart LR
    A[Supplier / HTTP source] --> B[AuthenticationSteps]
    B --> C[map / zipWith / onNext]
    C --> D[login Function or Vault HTTP]
    D --> E{Executor}
    E --> F[Synchronous: login]
    E --> G[Reactive: getVaultToken]
    F --> H[VaultToken or exception]
    G --> H
    H --> I[Assertions: input, request, response]
~~~

There is no public API for arbitrarily running a single intermediate node like `executeStep(2)`. To test a transformation in isolation, extract it into a pure Java function; to test node composition, run **the entire flow** with mock data sources.

### 2.2. Different Test Levels Serve Different Purposes

| Test Level | Needs Real Vault? | Best at Catching |
|---|---|---|
| Unit test `Supplier`/`map`/`login(Function)` | No | Normalization, mapping, validation, reading fresh credentials |
| Flow test with HTTP mock | No | Wrong HTTP method, URL, JSON payload, JSON response, error status codes |
| Integration test with Vault dev/Testcontainers | Yes | Role, Vault policy, signature/token, real TTL, KV/Transit permissions |
| System-wide test | Yes, in an isolated test environment | Vault outage, network timeout, token rotation, Pod restarts, session renewal |

Mocking `VaultTemplate.read()` at the application layer **does not test** `AuthenticationSteps`, because KV read requests only happen after a Vault token already exists. To test the login flow, execute the real executor/operator and mock **credential/HTTP sources** at the outer boundary.

## 3. Preparing Testing Tools

Common libraries include **JUnit Jupiter 5**, **Spring Vault Core**, **Spring Test**, **Spring Web** (for `RestClient`), and optionally **Reactor Test**/`StepVerifier` for reactive flows. Mockito is helpful when mocking a client or provider, though not required for the `MockRestServiceServer` examples.

Example dependencies in a compatible Spring Boot project with a BOM managing versions:

~~~groovy
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("io.projectreactor:reactor-test") // If testing reactive flows
}
~~~

If not using Spring Boot, declare the matching test dependencies with compatible versions. `AuthenticationStepsExecutor(steps, RestOperations)` was used in Spring Vault 3.x but is **deprecated in 4.1**; 4.x supports `RestClient` and 4.1 adds a constructor accepting `VaultClient` separately from external `RestClient`.

Use fake hostnames such as `vault.test.invalid` and fake tokens. HTTP tests must configure mocks to intercept every attempted request; any undeclared request should fail the test rather than falling through to a production Vault.

## 4. Testing with Mock Inputs Without Calling Vault

First, use `fromSupplier` to read a mock string, `map` to normalize it, and `login(Function)` to turn the data into a mock token. This test runs the real executor, yet the flow **has no HTTP steps**, so no network call occurs.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.client.RestClient;

class AuthenticationStepsInputTest {

    @Test
    void readsUpdatedInputOnlyWhenFlowIsExecuted() {
        AtomicReference<String> credential =
                new AtomicReference<>(" identity-A ");
        AtomicInteger reads = new AtomicInteger();

        AuthenticationSteps steps = AuthenticationSteps
                .fromSupplier(() -> {
                    reads.incrementAndGet();
                    return credential.get();
                })
                .map(String::trim)
                // Mock terminal, does not log into a real Vault.
                .login(id -> VaultToken.of("fake-token-" + id));

        AuthenticationStepsExecutor executor =
                new AuthenticationStepsExecutor(steps, RestClient.create());

        assertEquals(0, reads.get());

        VaultToken first = executor.login();
        assertEquals("fake-token-identity-A", first.getToken());
        assertEquals(1, reads.get());

        // Simulate credential source rotation after the first login.
        credential.set(" identity-B ");
        VaultToken second = executor.login();
        assertEquals("fake-token-identity-B", second.getToken());
        assertEquals(2, reads.get());
    }
}
~~~

The expected results demonstrate: **defining the flow has not read the credential yet**, each `executor.login()` fetches input anew and maps it via `map`, and updated values are not stuck in a cached string created at bean initialization.

This does not test valid JWTs, real AppRole permissions, or Vault token issuance. `fake-token-identity-A` is synthetic test data and must never be used as an operational token.

### 4.1. Testing the Invalid Input Branch

The flow can actively validate inputs inside `map`. For example, rejecting credentials containing only whitespace:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.client.RestClient;

class AuthenticationStepsValidationTest {

    @Test
    void refusesBlankCredential() {
        AuthenticationSteps steps = AuthenticationSteps
                .fromSupplier(() -> "   ")
                .map(raw -> {
                    String value = raw.trim();
                    if (value.isEmpty()) {
                        throw new IllegalArgumentException(
                                "Test credential is missing");
                    }
                    return value;
                })
                .login(value -> VaultToken.of("fake-" + value));

        AuthenticationStepsExecutor executor =
                new AuthenticationStepsExecutor(steps, RestClient.create());

        assertThrows(IllegalArgumentException.class, executor::login);
    }
}
~~~

This second test verifies **validation added by the application**, which does not imply Spring Vault throws that exact exception type and message for all blank sources by default. Through early validation, the test also proves the flow will not attempt to produce a token from bad credentials.

## 5. Testing Mock HTTP Responses for AppRole Login

More importantly, we must test the actual HTTP request generated by `AuthenticationStepsExecutor`. Suppose the AppRole auth mount is `approle`. The flow sends:

~~~http
POST /v1/auth/approle/login
Content-Type: application/json

{"role_id":"role-demo","secret_id":"secret-demo"}
~~~

In response, a successful Vault login typically returns JSON with an `auth` object:

~~~json
{
  "request_id": "request-demo",
  "auth": {
    "client_token": "token-demo",
    "accessor": "accessor-demo",
    "policies": ["payments-kv-read"],
    "token_policies": ["payments-kv-read"],
    "lease_duration": 600,
    "renewable": true,
    "token_type": "service"
  }
}
~~~

In the login response, the primary field to observe is `auth.client_token`. `lease_duration` and `renewable` establish the lifecycle metadata of `LoginToken`. Do not confuse the `data` object of a KV response with the `auth` object of a login response.

### 5.1. JUnit Test with MockRestServiceServer

This test uses Spring Framework 6.1+'s `RestClient`, `MockRestServiceServer.bindTo(RestClient.Builder)` from Spring Test, and Spring Vault 4.x's `AuthenticationStepsExecutor(steps, RestClient)`.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.vault.authentication.LoginToken;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.client.RestClient;

class AuthenticationStepsHttpTest {

    @Test
    void postsPayloadAndParsesFakeVaultLoginResponse() {
        String base = "https://vault.test.invalid/v1";
        RestClient.Builder builder = RestClient.builder().baseUrl(base);
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient restClient = builder.build();

        AuthenticationSteps steps = AuthenticationSteps
                .fromSupplier(() -> Map.of(
                        "role_id", "role-demo",
                        "secret_id", "secret-demo"))
                .login("auth/{mount}/login", "approle");

        server.expect(requestTo(base + "/auth/approle/login"))
                .andExpect(method(HttpMethod.POST))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.role_id").value("role-demo"))
                .andExpect(jsonPath("$.secret_id").value("secret-demo"))
                .andRespond(withSuccess("""
                    {
                      "request_id": "request-demo",
                      "auth": {
                        "client_token": "token-demo",
                        "accessor": "accessor-demo",
                        "policies": ["payments-kv-read"],
                        "token_policies": ["payments-kv-read"],
                        "lease_duration": 600,
                        "renewable": true,
                        "token_type": "service"
                      }
                    }
                    """, MediaType.APPLICATION_JSON));

        AuthenticationStepsExecutor executor =
                new AuthenticationStepsExecutor(steps, restClient);

        VaultToken token = executor.login();
        assertEquals("token-demo", token.getToken());
        assertTrue(token instanceof LoginToken);
        LoginToken loginToken = (LoginToken) token;
        assertTrue(loginToken.isRenewable());
        assertEquals(600, loginToken.getLeaseDuration().getSeconds());

        server.verify();
    }
}
~~~

This test verifies three linked pieces: the **Supplier builds the payload**, the HTTP terminal sends the right URL/method/JSON, and the executor **parses the response** to produce a Vault token with TTL metadata. No Vault server is needed, and no real network traffic goes to `vault.test.invalid`.

**The client's base path must match how the Vault API client is configured.** The example uses base URL `https://vault.test.invalid/v1` and relative route `auth/approle/login`. If your project supplies a dedicated `VaultClient`/`VaultEndpoint` (Spring Vault 4.1+) or prepends `/v1` itself, adjust the mock to match real requests and avoid double-prefixing. You can replace the terminal step with `loginAt("approle")` on Spring Vault 4.1+.

### 5.2. Testing When Vault Rejects Credentials

A login flow can return `403 Forbidden` due to mismatched credentials or rejection by the auth role. The mock response should simulate this error, and the test must assert that the executor **does not successfully produce a token**:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.vault.VaultException;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsExecutor;
import org.springframework.web.client.RestClient;

class AuthenticationStepsForbiddenTest {

    @Test
    void refusesForbiddenLogin() {
        String base = "https://vault.test.invalid/v1";
        RestClient.Builder builder = RestClient.builder().baseUrl(base);
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        AuthenticationSteps steps = AuthenticationSteps
                .fromSupplier(() -> Map.of(
                        "role_id", "role-demo",
                        "secret_id", "invalid-secret-demo"))
                .login("auth/approle/login");

        server.expect(requestTo(base + "/auth/approle/login"))
                .andExpect(method(HttpMethod.POST))
                .andRespond(withStatus(HttpStatus.FORBIDDEN)
                        .contentType(MediaType.APPLICATION_JSON)
                        .body("{\"errors\":[\"permission denied\"]}"));

        AuthenticationStepsExecutor executor =
                new AuthenticationStepsExecutor(steps, builder.build());

        assertThrows(VaultException.class, executor::login);
        server.verify();
    }
}
~~~

The exact exception subtype may vary across Spring Vault versions and HTTP adapters (e.g., subclass `VaultLoginException`). When upgrading releases, verify the exception contract and avoid asserting exact English error message strings. A `403` during login is a **Vault authentication error**, whereas a `403` at `kv-app/data/...` after login is typically a **secret-path authorization error**.

### 5.3. Other Responses to Mock

Add tests for HTTP `500/503`, timeouts, and invalid JSON. For HTTP 200 missing `auth.client_token`, the test must prove the flow **does not accept an empty/invalid token**. Failures may arise during deserialization, response validation, or token creation depending on version; do not couple tests to exception messages not guaranteed by the API.

For timeouts, use a mock client/server with **short, controlled** timeouts rather than sleeping or connecting to a real host to wait for OS timeouts. Tests must have strict deadlines and predictable termination.

## 6. Mocking Two HTTP Steps: Fetch External Identity, Then Log In

Some auth methods must fetch identity evidence from an endpoint outside Vault, such as AWS EC2 identity metadata. In Spring Vault, `AuthenticationSteps.fromHttpRequest(...)` expresses that step, followed by `map` to construct the login payload:

~~~java
import java.util.Map;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationSteps.HttpRequestBuilder;

AuthenticationSteps steps = AuthenticationSteps
        .fromHttpRequest(HttpRequestBuilder
                .get("https://identity.test.invalid/identity-document")
                .as(String.class))
        .map(document -> document.replace("\r", "").trim())
        .map(document -> Map.of(
                "pkcs7", document,
                "nonce", "nonce-demo"))
        .login("auth/aws-ec2/login");
~~~

This flow **illustrates** how to test; it does not replace a real AWS EC2 authentication flow with PKCS#7/nonce/role. A test for this flow needs two HTTP mocks:

1. **Mock identity endpoint** returning text data on `GET /identity-document`. Assert the document is normalized and placed in the `pkcs7` field.
2. **Mock Vault endpoint** receiving `POST /v1/auth/aws-ec2/login` with `pkcs7` and `nonce`, then returning `auth.client_token` JSON.

If the identity endpoint returns `404` or times out, the flow must fail at the identity-retrieval step and **must not send a login request**. In Spring Vault 4.1, the executor constructor taking separate `VaultClient` and external `RestClient` instances makes it easy to separate mocks for the two channels; in other versions, configure HTTP mocks according to the active adapter.

Testing that the HTTP flow succeeds does not prove an EC2/JWT identity has a valid signature or is safe from replay. Cryptographic proof verification and role bindings must be tested against a real test Vault server.

## 7. Combining Two Inputs with zipWith

AppRole may receive `RoleID` and `SecretID` from two different sources. `zipWith` combines two nodes; `map` builds the login JSON payload:

~~~java
import java.util.Map;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationSteps.Node;

Node<String> roleId =
        AuthenticationSteps.fromSupplier(() -> "role-demo");
Node<String> secretId =
        AuthenticationSteps.fromSupplier(() -> "secret-demo");

AuthenticationSteps steps = roleId
        .zipWith(secretId)
        .map(pair -> Map.of(
                "role_id", pair.getLeft(),
                "secret_id", pair.getRight()))
        .login("auth/approle/login");
~~~

To test changing credentials, use two independent `AtomicReference<String>` holders:

| Scenario | Mock RoleID | Mock SecretID | What to Verify |
|---|---|---|---|
| Both have data | `role-A` | `secret-A` | JSON body has exact two keys and matching values |
| Rotate only SecretID | `role-A` | `secret-B` | Next login uses the new SecretID |
| Rotate only RoleID | `role-B` | `secret-A` | New RoleID value is not cached stale |
| Supplier throws error | `role-A` | Throws intentional error | No token returned successfully |
| Vault rejects credential pair | `role-B` | `secret-B` | HTTP 403 propagates to caller, no infinite retry in flow |

Do not rely on the side-effect ordering of two independent branches as a fixed API contract across synchronous and reactive executors. Assert the **combined output values**; if one step genuinely depends on a prior step, express that sequential dependency in the flow rather than relying on incidental execution order of two suppliers.

## 8. Reactive: Testing with AuthenticationStepsOperator

If an application uses Spring WebFlux or `ReactiveVaultTemplate`, `AuthenticationStepsOperator` interprets the flow as `Mono<VaultToken>`. The key difference in reactive tests is that **subscription triggers execution**. Reactor `StepVerifier` can verify:

- `onNext` carrying the expected token when the flow completes.
- `onComplete` upon successful completion.
- `onError` when the supplier, transformation, or HTTP login fails.

Example test using mock input/token without sending HTTP:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.AuthenticationSteps;
import org.springframework.vault.authentication.AuthenticationStepsOperator;
import org.springframework.vault.support.VaultToken;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class ReactiveAuthenticationStepsTest {

    @Test
    void createsTokenWhenSubscribed() {
        AtomicInteger calls = new AtomicInteger();

        AuthenticationSteps steps = AuthenticationSteps
                .fromSupplier(() -> {
                    calls.incrementAndGet();
                    return "jwt-demo";
                })
                .map(String::trim)
                .login(jwt -> VaultToken.of("fake-token-" + jwt));

        AuthenticationStepsOperator operator =
                new AuthenticationStepsOperator(
                        steps, WebClient.builder().build());

        var result = operator.getVaultToken();
        assertEquals(0, calls.get(),
                "Not yet subscribed, so input has not been read yet");

        StepVerifier.create(result)
                .assertNext(token ->
                        assertEquals("fake-token-jwt-demo", token.getToken()))
                .verifyComplete();

        assertEquals(1, calls.get());
    }
}
~~~

This test shows why you should not call `block()` in production reactive code just to wait for Vault login. For flows with HTTP calls, use `WebClient` with a mock `ExchangeFunction` or MockWebServer/WireMock to return JSON responses. An error test must configure the HTTP mock to return an error before asserting:

~~~java
// Only valid when the operator has been configured with an HTTP mock returning an error.
StepVerifier.create(operator.getVaultToken())
        .expectError()
        .verify();
~~~

Do not use `expectError()` on a pure `login(Function)` flow that returns a valid token like the preceding example. When asserting errors, prefer **error types or stable public conditions** over raw exception messages.

In a reactive runtime, Spring Vault may offload synchronous suppliers onto a scheduler to avoid blocking the event loop. Therefore, tests should not hardcode thread names or depend on callback ordering not guaranteed by the API contract.

## 9. Test Matrix for Inputs and Responses

A thorough test suite should cover both success and failure cases:

| Case | Mock Input / Response | Assertion |
|---|---|---|
| Successful login | Mock RoleID, SecretID; HTTP 200 with `auth.client_token` | Right method/path/body, token created |
| TTL and renewability parsed | HTTP 200 with `lease_duration=600`, `renewable=true` | `LoginToken` has matching TTL and renewable status |
| RoleID/SecretID rotated | Supplier reads input B on next run | Next body contains the new input |
| Missing credential | Supplier returns blank or null in test | Validation rejects before creating a token |
| Wrong JSON body key | Mapping mistakenly uses `roleId` instead of `role_id` | HTTP mock catches contract mismatch |
| Vault rejects login | HTTP 403 and `errors` JSON | Returns no token; caller receives error |
| Vault transient failure | HTTP 500/503 | Flow errors; application decides bounded retries |
| Network timeout | Mock HTTP client simulates timeout | Flow errors without hanging indefinitely |
| HTTP 200 missing `auth.client_token` | JSON has empty/missing `auth` field | Rejects empty token |
| Malformed JSON | Unparseable body | Response conversion fails; returns no token |
| External identity HTTP error | HTTP 404/500 in `fromHttpRequest` step | Does not send subsequent login request |
| Two credential sources | `zipWith` combines two suppliers | Result preserves exact RoleID/SecretID pair |
| Login succeeds, KV read 403 | Real token, ACL lacks `read` | Classified as KV authorization error |
| Reactive success | Mock `Mono` creates token | `onNext` then `onComplete` |
| Reactive failure | HTTP response or mapping errors | `onError` and no `onNext` token |

**Do not force every failure case into the same exception class:** JSON parsing errors, credential validation errors, and HTTP `403` errors are handled at different layers. The common goal is never issuing/accepting an invalid token and surfacing the error to the caller to decide recovery.

## 10. Positioning Tests Relative to VaultTemplate and SessionManager

`AuthenticationStepsExecutor` implements `ClientAuthentication`. When Spring Vault needs a Vault token, a `SessionManager` such as `LifecycleAwareSessionManager` can call login, cache the token, renew before expiration, and re-log in when needed. `VaultTemplate` receives the token through the session manager to access KV, Transit, and PKI.

~~~mermaid
sequenceDiagram
    participant T as Unit/HTTP mock test
    participant S as AuthenticationStepsExecutor
    participant H as HTTP mock
    participant M as SessionManager
    participant V as VaultTemplate

    T->>S: login()
    S->>H: POST auth/approle/login
    H-->>S: Mock JSON auth.client_token
    S-->>T: VaultToken
    Note over T,S: This test stops at the authentication boundary
    M->>S: login() when session needs a token
    S-->>M: Fresh VaultToken
    V->>M: getSessionToken()
    M-->>V: Token used for request
~~~

An `executor.login()` test only proves the **login flow**. It **does not prove**:

- That `LifecycleAwareSessionManager` renews or revokes tokens on schedule and per TTL.
- That Kubernetes projected JWTs rotate across Pod lifecycles, AppRole SecretIDs are safely re-issued, or mTLS certificates are reloaded into the JVM.
- That Vault policies permit reading secrets at KV v2 path `data/` or calling Transit/PKI.
- That dynamic secret leases are renewed or cached KV data in the app is refreshed.

Those behaviors require session-lifecycle tests, integration tests against a real Vault, or corresponding system tests. At the first stage, HTTP mocks catch formatting/URL bugs quickly and deterministically before connecting to Vault.

## 11. Common Pitfalls

### 11.1. Mocking the Executor Itself and Concluding AuthenticationSteps Works

For example, `when(executor.login()).thenReturn(VaultToken.of("fake-token"))` only tests the **caller**. None of the `fromSupplier`/`map`/HTTP terminal steps actually execute. For this lesson's purpose, run the real executor and mock **input sources or HTTP responses**.

### 11.2. Mocking VaultTemplate to Test Login

Mocking `VaultTemplate.read(...)` to return a fake KV response never triggers `AuthenticationSteps`. That tests business logic or secrets-engine consumers, not the authentication flow.

### 11.3. Using Real Credentials in Fixtures

Real JWTs, SecretIDs, client certificate private keys, or Vault tokens must never be committed to a repo or printed in test logs. With HTTP mocks, fake literals suffice; for integration tests, use an isolated workload/role/lab Vault and issue short-lived credentials per CI policy.

### 11.4. Misunderstanding Lazy Execution

Defining `AuthenticationSteps.fromSupplier(...)` does not mean the supplier runs immediately. Conversely, reading a JWT file once and embedding it with `fromValue(...)` means the next login **will not read the current JWT**. Whenever credentials can change, use a supplier that re-reads the source at execution time.

### 11.5. Checking Only HTTP 200

An HTTP 200 can still carry a body missing `auth.client_token`, missing required fields, or invalid JSON. Tests must assert meaningful token values and metadata, not just the status code. The `client_token` JSON key in the response lives under **`auth`**, not `data.token`.

### 11.6. Catching Errors and Retrying Infinitely in map or Callbacks

Wrong credentials or incorrect Vault policies/roles usually cannot be cured by retries. Let the flow emit the error; configure backoff, jitter, retry caps, and deadlines in the proper session/request management layer. Never invoke parallel logins inside callbacks and corrupt session state.

### 11.7. Writing Implementation-Dependent Assertions

Do not lock tests to the invocation order of two independent suppliers in `zipWith` or to thread names in a reactive pipeline. With HTTP mocks, assert the published contract: HTTP method, path, body, response, and result. Detailed exception messages or extra internal client calls may change across versions; when differences arise, identify the real requirement before editing the test.

## 12. Hands-On Exercises

**Exercise A — Input rotation:** create an `AtomicReference` holding a mock credential, and build a flow with `fromSupplier`/`map`/`login(Function)`. Call `executor.login()` twice, change the value between calls, and assert the mock token reflects the new input.

**Exercise B — AppRole HTTP contract:** build a flow sending `role_id`/`secret_id`; use `MockRestServiceServer` to verify `POST /v1/auth/approle/login`, return a token JSON, and verify `LoginToken` TTL and renewability.

**Exercise C — Two consecutive outcomes:** mock a success response for the first login and `403` for the second. Verify the first produces a token, the second throws an exception, and each sends the expected request. Never reuse the first mock token to mask the second login failure.

**Exercise D — External identity:** add `fromHttpRequest`, returning mock identity data; verify string transformation and the login body. Try returning HTTP `500` at the identity step and confirm Vault login is never called.

**Exercise E — Reactive:** use `AuthenticationStepsOperator` with mock data, verify `onNext/onComplete` with `StepVerifier`; replace the mock source with an error response and verify `onError`.

**Exercise F — Integration on a lab Vault:** create an AppRole with only `read` permission on `kv-app/data/payments/config`; log in through the real flow and use `VaultTemplate` to read that key. Try an unauthorized path to verify KV `403` separately.

### Acceptance Checklist

- [ ] All tokens, RoleIDs, SecretIDs, and JWTs in unit/HTTP mock tests are fake data.
- [ ] Unit tests cover mapping, validation, lazy execution, and changing inputs.
- [ ] HTTP contract tests verify the right HTTP method, path, body, request count, and response structure.
- [ ] Tests exist for successful login, `403` error, `5xx` error, timeout, and missing/malformed JSON.
- [ ] TTL/renewable is tested when the response produces a `LoginToken` with that metadata.
- [ ] Reactive tests use `StepVerifier`, and no `block()` is used in production logic.
- [ ] Login flow tests are separated from Vault ACL and token/secret lease lifecycle tests.
- [ ] No raw credentials/tokens or real login bodies appear in logs, screenshots, or CI artifacts.
- [ ] Integration tests target only an isolated test Vault and clean up credentials per procedure.

## 13. Summary

In **SPRING_VAULT**, testing `AuthenticationSteps` with **mock inputs and responses** verifies the path **credential → transform → HTTP login → VaultToken** before the system depends on a real Vault. Use `fromSupplier`/`map`/`login(Function)` to test the pure pipeline, `MockRestServiceServer` to verify the executor's HTTP contract, and `StepVerifier` to verify the reactive operator's signals.

Once flow tests pass, integration tests confirm real Vault roles and policies, token TTLs, how `VaultTemplate` accesses KV/Transit/PKI, and operational edge cases. Keeping test boundaries sharp makes failures easy to isolate, reduces test execution overhead, and catches risks like stale credential caching or malformed response parsing early.

## References

- Spring Vault Reference — [Authentication Methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html), Authentication Steps section.
- Spring Vault API — [`AuthenticationSteps`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.html).
- Spring Vault API — [`AuthenticationSteps.Node`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.Node.html).
- Spring Vault API — [`AuthenticationSteps.HttpRequestBuilder`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationSteps.HttpRequestBuilder.html).
- Spring Vault API — [`AuthenticationStepsExecutor`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsExecutor.html).
- Spring Vault API — [`AuthenticationStepsOperator`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/authentication/AuthenticationStepsOperator.html).
- Spring Framework Reference — [MockRestServiceServer](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html).
- Reactor Reference — [Testing with StepVerifier](https://projectreactor.io/docs/core/release/reference/testing.html).
- HashiCorp Vault API — [AppRole login](https://developer.hashicorp.com/vault/api-docs/auth/approle#login-with-approle).
