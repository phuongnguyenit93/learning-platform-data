# HTTP Mocking to Verify Paths, Headers, and Payloads in Spring Vault

## 1. Why Test Vault HTTP Contracts?

In the **SPRING_VAULT** module, Java applications use `VaultTemplate`/`VaultOperations` to access HashiCorp Vault: workload authentication, reading KV secrets, managing tokens and leases, calling Transit encryption, PKI, and extended secrets engines. Code that runs properly at the Java layer can still invoke the wrong HTTP endpoint due to mixing up KV versions, mounts, namespaces, headers, or JSON formats.

For example, when the KV engine is mounted at `secret` running **KV v2**, reading logical key `orders/config` via the REST API must hit:

```http
GET /v1/secret/data/orders/config
X-Vault-Token: <token>
```

If the code sends `GET /v1/secret/orders/config`, the request is using the KV v1 structure. If it POSTs to `transit/encrypt/orders` with raw plaintext instead of Base64, the body is also wrong even though the HTTP path is right. If the application runs in a Vault Enterprise namespace, omitting `X-Vault-Namespace` can lead to reading the wrong scope or permission denial.

**HTTP mocking/stubbing** tests let you observe the exact request Spring Vault emits and assert:

- **Method**: GET, POST, DELETE corresponding to the API.
- **Path/query**: `/v1/` prefix, exact mount, engine, and segments (e.g., `data` for KV v2).
- **Headers**: `X-Vault-Token`, `X-Vault-Namespace` when using namespaces, `Content-Type` for JSON; no credentials leaked outside required headers.
- **Body**: JSON has the right fields, nested structure, data types, Base64, and parameters such as `cas` and `context`.
- **Response**: maps `data` and metadata accurately, handles `204`, `403`, `404`, `5xx`, timeouts, and malformed bodies.

The goal of this lesson is to **verify the HTTP contract** at the boundary between the Spring Vault application and the Vault API. A mock server can confirm requests are constructed properly, but it does not prove a real Vault has enabled the mount, configured valid ACLs, or that tokens/leases actually work; those aspects require integration testing against a real Vault in a test environment.

## 2. Testing Diagram and Scope

```mermaid
flowchart LR
    T["JUnit 5 test"] --> S["Service using VaultOperations"]
    S --> V["VaultTemplate + TokenAuthentication"]
    V --> H["Spring Vault HTTP client"]
    H --> W["WireMock HTTP server (localhost)"]
    W --> R["Stub response: 200, 204, 403, 404..."]
    W --> A["Verify method/path/header/body"]
    A --> T
    R --> H
```

In this hands-on exercise, **the real `VaultTemplate`** sends requests through Spring Vault's HTTP client to WireMock listening on a random `localhost` port. When tests run, there is no need to start a Vault server, use production tokens, or provision real cloud/database permissions.

This is an important distinction:

| Testing Approach | Actually sends HTTP requests? | Detects | Does not fully detect |
| --- | --- | --- | --- |
| Mock `VaultOperations` with Mockito | No | Which Java methods/logical paths the service calls | Headers, encoding, JSON, HTTP status mapping |
| **WireMock / MockWebServer** | **Yes** | Method, URL, headers, body, how Spring Vault deserializes responses | Real Vault auth backend/ACL/lease semantics |
| `MockRestServiceServer` | Sends requests via a mocked `RestTemplate` | HTTP contract if the test uses the exact `RestTemplate` of `VaultTemplate` | Real transport, TLS, and Vault backend |
| Vault dev/Testcontainers | Yes, calls real Vault | Mounts, policies, tokens, KV, Transit, leases, API semantics | All behaviors of HA/production clusters or real cloud |

**Choice in this lesson:** use WireMock 3 and JUnit 5 because tests verify the full HTTP wire path regardless of whether the application uses `RestTemplate` or a service wrapper layer. Other mocking libraries can be used equivalently as long as the goal of checking requests on the wire is preserved.

## 3. What to Clarify Before Writing Stubs

### 3.1. Logical paths and HTTP paths

`VaultOperations.read(String path)` takes a **logical path without `/v1/`**. Spring Vault prepends the API version prefix when sending to the Vault server.

| Operation | Path passed to Spring Vault | HTTP method and path to verify |
| --- | --- | --- |
| Read KV v1 (mount `secret`) | `secret/orders/config` | `GET /v1/secret/orders/config` |
| Read KV v2 with raw `read` | `secret/data/orders/config` | `GET /v1/secret/data/orders/config` |
| Write KV v2 with raw `write` | `secret/data/orders/config` | `POST /v1/secret/data/orders/config` |
| Transit encrypt | `transit/encrypt/orders` | `POST /v1/transit/encrypt/orders` |
| Rewrap ciphertext | `transit/rewrap/orders` | `POST /v1/transit/rewrap/orders` |
| AppRole login | `auth/approle/login` | `POST /v1/auth/approle/login` |
| Renew dynamic lease | `sys/leases/renew` | `POST /v1/sys/leases/renew` |
| Issue PKI certificate | `pki/issue/orders` | `POST /v1/pki/issue/orders` |

With the specialized `opsForKeyValue("secret", KV_2)` API, the library constructs the KV v2 path automatically. With raw `read`/`write`, the caller must include the appropriate `data`/`metadata` segment.

### 3.2. Important headers

| Header | When needed | What to verify |
| --- | --- | --- |
| `X-Vault-Token` | Most authenticated operations | The active token is placed in this header; **not** in query/body |
| `X-Vault-Namespace` | Vault Enterprise/HCP with non-root namespace | Exact namespace value normalized per configuration |
| `Content-Type: application/json` | Requests sending JSON | Proper media type; may include `;charset=UTF-8` |
| `Accept` | When client requires a specific response format | Header matches contract; do not assert it is always present if code does not set it |
| `X-Vault-Wrap-TTL` | When using response wrapping | Present only when caller explicitly requests wrapping |
| `X-Vault-Request` | Certain health/API use cases in Vault | Check if the application actively sends it; do not treat as an auth header |

**Important exception:** when calling login endpoints like `auth/approle/login` or `auth/kubernetes/login`, the client is requesting a token so it **cannot require an existing valid `X-Vault-Token`**. Separate HTTP auth tests from tests of operations using an issued token.

In tests, use a dummy token such as `unit-test-token`. WireMock records received requests for verification, so never point it at production Vault or use real tokens, even "only in CI".

### 3.3. KV v2 and Transit bodies

**KV v2 secret write**:

```json
{
  "data": {
    "apiKey": "TEST_ONLY",
    "mode": "sandbox"
  },
  "options": {
    "cas": 4
  }
}
```

`cas` is KV v2's version-based Check-And-Set mechanism: the server accepts writes only when the CAS condition is valid. Tests must verify this is the **number** `4`, not the string `"4"`.

**Transit encrypt**:

```json
{
  "plaintext": "c2FtcGxl"
}
```

The value above is the Base64 encoding of the UTF-8 bytes of `sample`. Vault Transit accepts Base64-encoded `plaintext`; returned `ciphertext` has the form `vault:vN:...`. For derived keys, `context` can be included, which is also Base64 of the **exact context bytes**; do not arbitrarily send a new context during rewrap.

## 4. Setting Up JUnit 5 and WireMock 3

The Java project needs the JUnit Jupiter test runner and WireMock 3 (which provides a JUnit 5 extension), alongside the Spring Vault dependencies used by the application. With Spring Boot, `spring-boot-starter-test` typically includes JUnit Jupiter; add **`org.wiremock:wiremock`** in test scope with a 3.x version compatible with your current BOM.

Illustrative Gradle configuration:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    // Choose a WireMock 3.x version approved by your project.
    testImplementation("org.wiremock:wiremock:3.10.0")
}
```

The Gradle snippet above is an example to understand dependencies, not a replacement for checking locked versions/compatibility in your project. For WireMock 2, package names and extension usage may differ. The sections below use WireMock 3.

In this lesson we use:

- `@RegisterExtension` with `WireMockExtension` to start a random-port HTTP server for tests.
- `VaultEndpoint` pointing to `localhost` and the WireMock port.
- `TokenAuthentication` with a fixed dummy token to focus on testing the HTTP contract.
- Real `VaultTemplate` sending requests to the mock server.

**Only use plain HTTP without TLS on `localhost` for isolated tests.** For staging/production environments, Vault must use TLS with appropriate truststores/certificates. HTTP tests cannot prove TLS handshakes, mTLS, or certificate validation work properly.

## 5. Complete Test Example: Path, Token Header, KV Body, and Transit

The following example intentionally uses **raw `VaultOperations`** to clearly expose the paths and bodies sent by the application. JSON fields in stubs are fixtures, not real secrets. The entire example fits in a single Java test file.

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.*;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

import com.github.tomakehurst.wiremock.junit5.WireMockExtension;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.RegisterExtension;
import org.springframework.vault.VaultException;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

class VaultHttpContractTest {

    private static final String TOKEN = "unit-test-token";

    @RegisterExtension
    static WireMockExtension mockVault = WireMockExtension.newInstance()
            .options(wireMockConfig().dynamicPort())
            .build();

    private VaultTemplate vault;

    @BeforeEach
    void createClient() {
        VaultEndpoint endpoint = new VaultEndpoint();
        endpoint.setHost("localhost");
        endpoint.setPort(mockVault.getPort());
        endpoint.setScheme("http");

        // Mock token: no network login and no real token used.
        vault = new VaultTemplate(endpoint, new TokenAuthentication(TOKEN));
    }

    @Test
    void kvV2Read_hasCorrectPathAndAuthHeader() {
        mockVault.stubFor(get(urlEqualTo(
                "/v1/secret/data/orders/config"))
                .withHeader("X-Vault-Token", equalTo(TOKEN))
                .willReturn(okJson("""
                    {
                      "data": {
                        "data": {
                          "mode": "sandbox",
                          "apiKey": "TEST_ONLY"
                        },
                        "metadata": { "version": 4 }
                      }
                    }
                    """)));

        VaultResponse response = vault.read("secret/data/orders/config");

        assertNotNull(response);
        assertNotNull(response.getData());
        assertInstanceOf(Map.class, response.getData().get("data"));

        Map<?, ?> secret = (Map<?, ?>) response.getData().get("data");
        assertEquals("sandbox", secret.get("mode"));

        mockVault.verify(1, getRequestedFor(urlEqualTo(
                "/v1/secret/data/orders/config"))
                .withHeader("X-Vault-Token", equalTo(TOKEN)));

        // Prove code does not mistakenly hit the KV v1 route.
        mockVault.verify(0, getRequestedFor(urlEqualTo(
                "/v1/secret/orders/config")));
    }

    @Test
    void kvV2Write_hasNestedDataAndNumericCas() {
        mockVault.stubFor(post(urlEqualTo(
                "/v1/secret/data/orders/config"))
                .willReturn(okJson("""
                    { "data": { "version": 5 } }
                    """)));

        vault.write("secret/data/orders/config", Map.of(
                "data", Map.of("apiKey", "TEST_ONLY", "mode", "sandbox"),
                "options", Map.of("cas", 4)));

        mockVault.verify(1, postRequestedFor(urlEqualTo(
                "/v1/secret/data/orders/config"))
                .withHeader("X-Vault-Token", equalTo(TOKEN))
                .withHeader("Content-Type", containing("application/json"))
                .withRequestBody(equalToJson("""
                    {
                      "data": {
                        "apiKey": "TEST_ONLY",
                        "mode": "sandbox"
                      },
                      "options": { "cas": 4 }
                    }
                    """)));
    }

    @Test
    void transitEncrypt_base64EncodesPlaintextAndUsesPost() {
        String base64 = Base64.getEncoder().encodeToString(
                "sample".getBytes(StandardCharsets.UTF_8));

        mockVault.stubFor(post(urlEqualTo(
                "/v1/transit/encrypt/orders"))
                .willReturn(okJson("""
                    { "data": { "ciphertext": "vault:v1:FAKE_TEST" } }
                    """)));

        VaultResponse response = vault.write("transit/encrypt/orders",
                Map.of("plaintext", base64));

        assertNotNull(response);
        assertEquals("vault:v1:FAKE_TEST",
                response.getData().get("ciphertext"));

        mockVault.verify(1, postRequestedFor(urlEqualTo(
                "/v1/transit/encrypt/orders"))
                .withHeader("X-Vault-Token", equalTo(TOKEN))
                .withRequestBody(equalToJson("""
                    { "plaintext": "c2FtcGxl" }
                    """)));
    }

    @Test
    void forbiddenRead_throwsInsteadOfReturningMissingSecret() {
        mockVault.stubFor(get(urlEqualTo(
                "/v1/secret/data/orders/config"))
                .willReturn(aResponse()
                        .withStatus(403)
                        .withHeader("Content-Type", "application/json")
                        .withBody("""
                            { "errors": ["permission denied"] }
                            """)));

        assertThrows(VaultException.class,
                () -> vault.read("secret/data/orders/config"));

        mockVault.verify(1, getRequestedFor(urlEqualTo(
                "/v1/secret/data/orders/config")));
    }

    @Test
    void missingOptionalKvSecret_returnsNull() {
        mockVault.stubFor(get(urlEqualTo(
                "/v1/secret/data/orders/optional"))
                .willReturn(aResponse()
                        .withStatus(404)
                        .withHeader("Content-Type", "application/json")
                        .withBody("""
                            { "errors": [] }
                            """)));

        assertNull(vault.read("secret/data/orders/optional"));
    }
}
```

This example focuses on the **HTTP contract**: if the code changes `secret/data/orders/config` to `secret/orders/config`, the test no longer matches the stub and assertions/verifications catch it. Similarly, omitting `X-Vault-Token` or changing `cas` to a string causes verification to fail.

**Compatibility details to check when using in a project:** Text block syntax `"""..."""` requires Java 15+; the example assumes Java 17. The `VaultTemplate` constructor, `VaultEndpoint`, and specific exception types depend on your Spring Vault/BOM version; if library versions differ, consult the corresponding Javadoc. The assertions about `404 → null` apply to the standard raw `VaultOperations.read` contract; with `readRequired` or specialized APIs, the result may be an exception.

### 5.1. Why check both stub matchers and post-call `verify`?

A conditional stub:

```java
mockVault.stubFor(get(urlEqualTo("/v1/secret/data/orders/config"))
        .withHeader("X-Vault-Token", equalTo("unit-test-token"))
        .willReturn(okJson("{\"data\":{}}")));
```

only states "when a matching request arrives, return this response". **It does not by itself guarantee the request was sent exactly once.** If the code skips calling the endpoint, or calls it twice due to a retry, the stub still succeeds. Therefore, add:

```java
mockVault.verify(1, getRequestedFor(urlEqualTo(
        "/v1/secret/data/orders/config")));
```

Counting invocations is very useful for endpoints that **issue tokens, PKI certificates, or dynamic database credentials**: extra retries can allocate unintended resources/leases. For requests carrying secrets, avoid printing full `ServeEvents`/unmatched requests in CI logs; WireMock retains request bodies and headers in test memory by default.

### 5.2. Why use `equalToJson`?

`equalToJson` checks JSON structurally, independent of field ordering in a Java `Map`. For example:

```json
{"data":{"mode":"sandbox","apiKey":"TEST_ONLY"}}
```

and:

```json
{"data":{"apiKey":"TEST_ONLY","mode":"sandbox"}}
```

are the same JSON object semantically. Using `equalTo` on raw JSON strings produces false negatives when field order or whitespace differs.

**Note:** optional parameters of `equalToJson` can allow ignoring extra fields or array order. For critical contracts, use **strict structural comparison** as in the example and add explicit assertions for headers/query params. Do not simply search for `"apiKey"` in the body string: you could miss the key being at the wrong JSON nesting level.

## 6. Checking Namespace Headers, Custom Mounts, and URL Encoding

### 6.1. Vault Enterprise namespace

With Vault Enterprise/HCP, a namespace can be passed via the `X-Vault-Namespace` header. Example verifying the server **accepts only the expected namespace**:

```java
mockVault.stubFor(get(urlEqualTo("/v1/secret/data/orders/config"))
        .withHeader("X-Vault-Namespace", equalTo("team-a/"))
        .withHeader("X-Vault-Token", equalTo("unit-test-token"))
        .willReturn(okJson("{\"data\":{\"data\":{\"mode\":\"sandbox\"}}}")));
```

For this test to PASS, you must **configure the namespace on the Spring Vault client in the test**, matching how the production application is configured (e.g., a Vault endpoint provider or request interceptor supporting namespaces in your version). Do not add the header manually in test code while forgetting to configure the application under test. Also do not assume every system requires a namespace header: the root namespace usually does not require it.

In multi-tenant applications, **a namespace is not an arbitrary tenant name supplied by the caller**. The namespace must be bound to an authenticated workload/tenant identity; test that misconfigured namespaces do not "fall back" to another namespace.

### 6.2. Custom mounts

If Transit is mounted under `cryptography`, the expected endpoint is:

```text
POST /v1/cryptography/encrypt/orders
```

Stubs must verify the exact configured mount; do not assume it is always `transit`. Likewise, KV may be mounted at `config` instead of `secret`, and PKI may be mounted at `pki-int`.

### 6.3. Query parameters and encoding

For APIs with query parameters such as KV v2's `?version=3`, separate path and query checks:

```java
mockVault.stubFor(get(urlPathEqualTo(
        "/v1/secret/data/orders/config"))
        .withQueryParam("version", equalTo("3"))
        .willReturn(okJson("{\"data\":{\"data\":{\"mode\":\"sandbox\"}}}")));
```

`urlPathEqualTo` excludes the query string; use `withQueryParam` to verify each parameter. For paths containing spaces, `/` within segments, or Unicode, distinguish the **logical data path** from URL encoding on the wire. Do not concatenate user-supplied input into URLs without validation or encoding; tests should include special characters actually supported by the application.

## 7. Deliberately Simulating HTTP Errors

A good HTTP stub does not only return `200`. It simulates the response paths the service must handle explicitly:

| Status | Mock Body | Expected Application Behavior |
| --- | --- | --- |
| `200 OK` | Valid `data` JSON | Parse structure properly and do not leak secrets to logs |
| `204 No Content` | Empty body | Accepted if successful endpoint returns no body |
| `400 Bad Request` | `{"errors":["invalid request"]}` | Do not retry identical payload endlessly |
| `403 Forbidden` | `{"errors":["permission denied"]}` | Classify as permission/token error, not "missing secret" |
| `404 Not Found` | `{"errors":[]}` | Interpret per API; raw read may return `null` |
| `429 Too Many Requests` | Error JSON | Backoff/rate-limit; do not retry uncontrollably |
| `500/503` | JSON or other body | Bounded retry **only when operation is safe** |
| Timeout | Server delays or drops connection | May have no HTTP status; handle transport error |
| JSON missing fields | Malformed `data` schema | Report contract/invalid response error |

Example stub for `503`:

```java
mockVault.stubFor(get(urlEqualTo("/v1/secret/data/orders/config"))
        .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"errors\":[\"vault temporarily unavailable\"]}")));
```

Then test that your service **throws a clear dependency error**, rather than falling into a branch returning `Optional.empty()` or a dummy default secret. If a retry policy exists, verify the call count is bounded with `verify(n, ...)`, total retry time stays within deadlines, and sustained failures trigger alerts.

For timeouts, WireMock supports `withFixedDelay(...)` to delay responses or appropriate fault simulators. Configure the **timeout of the HTTP client used by VaultTemplate** to be shorter than the delay and assert the actual error type/cause chain. Do not test timeouts by calling `Thread.sleep()` in a business service and calling it an HTTP error.

### 7.1. Testing idempotency on retries

**The HTTP method alone is not enough to decide whether retrying is safe.** For example, `GET database/creds/{role}` can **create new credentials and a new lease**, even though it is a GET. `POST pki/issue/{role}` can issue another certificate. If the response is lost after Vault processed it, blind retries allocate extra resources.

Therefore, add assertions:

- For pure read KV GETs, bounded retries on `503` up to the configured limit are reasonable.
- For dynamic credential GETs, verify **no automatic duplicate issuance** without a reconciliation/cleanup strategy.
- For Transit encrypt, each encryption can yield a different ciphertext due to randomness; mocks only check the request contract and do not assume repeated calls yield identical ciphertext.
- For KV v2 with CAS, verify the `options.cas` body is accurate and the application handles version conflicts instead of blindly overwriting.

WireMock supports **scenario state** to return an error on the first attempt and succeed on the next. This mechanism is helpful for testing retries, though you still need to assert call counts and business outcomes, not just that `200` was eventually received.

## 8. Testing Workload Authentication Headers

In the section 5 example, `TokenAuthentication` lets tests focus on token-authenticated requests without simulating login. In real systems, applications may authenticate to Vault via Kubernetes auth, AppRole, JWT, or cloud auth.

**To test the login flow**, replace the static dummy token with the actual `ClientAuthentication` implementation in use and stub the corresponding endpoint, for example:

```http
POST /v1/auth/approle/login
Content-Type: application/json

{
  "role_id": "test-role-id",
  "secret_id": "test-secret-id"
}
```

The stub must return an `auth` response containing `client_token`, `lease_duration`, `renewable`, and policy details required by the session manager. Then verify **subsequent business requests** carry `X-Vault-Token` matching the newly issued mock client token, and that the session does not mistakenly put `role_id`/`secret_id` in headers.

Illustrative login response structure:

```json
{
  "auth": {
    "client_token": "unit-test-issued-token",
    "accessor": "unit-test-accessor",
    "policies": ["orders-reader"],
    "token_policies": ["orders-reader"],
    "lease_duration": 600,
    "renewable": true
  }
}
```

Values in tests must be fixtures. For Kubernetes login, payloads typically contain `role` and `jwt`; ensure the JWT fixture is not a real CI cluster service account token. Do not hard-assert login request counts if the session manager performs lookup/renew/re-login; separate initialization tests from token lifecycle tests by goal.

For endpoints returning tokens/secrets, **do not print raw HTTP requests/responses** if WireMock's logger, RestTemplate debug logging, or CI failure reporters might capture bodies containing credentials. Verify fields exist with matchers using dummy data, and sanitize logs before uploading test artifacts.

## 9. Common Mistakes When Writing HTTP Mock Tests

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Stub does not match and WireMock returns 404 | Wrong `/v1` prefix, mount, path, method, or query | Use `urlPathEqualTo` and inspect the exact expected path |
| Test with `withHeader("Content-Type", equalTo("application/json"))` fails | Client appends `;charset=UTF-8` | Use a media-type matcher like `containing("application/json")` |
| KV v2 reads response but secret is missing | JSON is missing one `data` layer | Stub exact envelope: `data.data` is the KV map |
| JSON body test fails intermittently | Raw string comparison depends on `Map` iteration order | Use `equalToJson` or JSONPath |
| Test uses a real token to verify auth headers | CI/logs might capture the token | Use dummy literals, clear/redact request journal as needed |
| Timeout test hangs for a long time | Client timeout not set, stub delay too large | Configure bounded connect/read timeouts in tests |
| Spring Boot test calls real Vault | Mock URL not injected before bean creation | Check endpoint properties and context initialization timing |
| Test passes even though request ran twice | Only defined stub without verifying count | Add `verify(1, ...)` or expected count |
| Mocking `VaultOperations` misses wrong headers | No real HTTP transport involved | Use a mock HTTP server with real `VaultTemplate` |
| Tests pass in isolation, fail as a suite | Leftover stubs/request journal/state between tests | Reset server between tests, use random ports and isolated fixtures |
| Test receives HTTP 403 but code treats it as missing | Overly broad exception handling | Distinguish permission errors from `read() == null` |
| Mock passes but staging Vault fails | Mocks ignore policies/engine semantics | Add integration tests running against a real Vault |

### Tip for avoiding wrong test scope

**Do not weaken matchers just to make a test pass.** For example, changing `urlEqualTo("/v1/secret/data/orders/config")` to `urlMatching(".*orders.*")` can hide mount/KV version bugs the test was designed to catch. If a field is truly optional, relax the matcher only for that field and document why.

Conversely, do not write tests forcing the client to send a header **not in the contract**, or asserting arbitrary JSON object key ordering. The goal is enforcing business and security invariants, not locking down meaningless implementation details.

## 10. Separating Test Layers and Protecting Test Fixtures

A reliable Spring Vault test suite typically has three layers:

1. **Service unit tests:** mock `VaultOperations` when testing path-selection/domain logic, without testing wire formats.
2. **HTTP contract tests:** WireMock/MockWebServer to check methods/paths/headers/bodies, response parsing, and error mapping without a real Vault.
3. **Integration tests:** Vault dev or Testcontainers to check auth methods, ACLs, KV v1/v2 mounts, Transit keys, token/lease lifecycles, and PKI end-to-end.

Keep test data as dummy fixtures: `unit-test-token`, `TEST_ONLY`, `vault:v1:FAKE_TEST`. Do not use copies of production secrets or real certificate private keys. You can add a "no leak" check verifying logs/test reports do not contain `unit-test-token` or private key fixtures, while inspecting how the test runner prints WireMock journals on assertion failures.

### Minimum contract matrix to cover

| Scenario | Method + Path | Headers/Body | What to Verify |
| --- | --- | --- | --- |
| Read KV v2 | `GET /v1/secret/data/orders/config` | `X-Vault-Token` | Returns `data.data` map, never calls KV v1 |
| Write KV v2 | `POST /v1/secret/data/orders/config` | `data`, numeric `options.cas` | Does not write wrong envelope or omit CAS |
| Transit Encrypt | `POST /v1/transit/encrypt/orders` | Base64 `plaintext` | Receives `data.ciphertext`, never sends raw plaintext |
| Transit Rewrap | `POST /v1/transit/rewrap/orders` | `ciphertext=vault:vN:...`, `context` when required | Does not manually alter ciphertext prefix |
| AppRole login | `POST /v1/auth/approle/login` | `role_id`, `secret_id` in fixture body | Extracts token from `auth.client_token` |
| Token API revoke | `POST /v1/auth/token/revoke` | Target `token`, caller header | Called once, token not logged |
| Renew lease | `POST /v1/sys/leases/renew` | `lease_id`, `increment` when present | Handles TTL/renewable per response |
| PKI issue | `POST /v1/pki/issue/orders` | `common_name`, `ttl` | Receives certificate/private key fixtures; no blind retries |
| Permission denied | `403` from business endpoint | `errors` body | Not interpreted as optional missing secret |
| Not found | `404` | Fake error JSON | Interpreted per invoked API |
| Network error/timeout | Delay or dropped connection | No valid HTTP status | Classified as transport error, retry per operation semantics |

## 11. Completion Criteria and Hands-On Exercise

To complete this lesson, choose a service using `VaultOperations` and write at least three HTTP contract tests:

1. **KV v2 read path:** stub only `GET /v1/secret/data/orders/config` with the right token header; assert the returned map is accurate and no KV v1 calls occurred.
2. **KV v2 write path:** verify `POST`, `Content-Type` containing `application/json`, numeric `options.cas`, and `data.apiKey` at the right nesting level.
3. **Error paths:** stub `403` and `404` for the same read path in two independent tests; assert the application layer distinguishes **ACCESS_DENIED** from **NOT_FOUND**, rather than returning a fake success result.

Advanced exercise: switch the test from `TokenAuthentication` to mock AppRole login; verify the first request sends `role_id`/`secret_id`, the second request uses the token from the login response, then simulate token expiration and enforce re-login according to your session manager's mechanism. If you need to test real permissions, follow up with integration tests against a test Vault with real policies.

When reviewing a test, answer four questions: **what does the server stub; what does the client actually send; what does the test verify; and what still requires a real Vault to confirm?** If you cannot answer all four, the test may pass without protecting the necessary contract.

## 12. References

- [Spring Vault — VaultTemplate and VaultOperations](https://docs.spring.io/spring-vault/reference/vault/vault-template.html): `read`/`write` methods, paths, and response handling.
- [Spring Vault — Vault Client Access](https://docs.spring.io/spring-vault/reference/vault/vault-client.html): configuring `VaultEndpoint`, HTTP transport, authentication, and TLS.
- [Spring Vault — Key Value Secrets](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1/v2 operations and corresponding APIs.
- [HashiCorp Vault — HTTP API](https://developer.hashicorp.com/vault/api-docs): `/v1/` prefix, response envelopes, and error semantics.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data`, `metadata`, `options.cas` paths.
- [HashiCorp Vault — Transit API](https://developer.hashicorp.com/vault/api-docs/secret/transit): `plaintext`, `ciphertext`, `context` bodies.
- [WireMock — JUnit Jupiter](https://wiremock.org/docs/junit-jupiter/): `WireMockExtension`, dynamic ports, and test lifecycle.
- [WireMock — Request Matching](https://wiremock.org/docs/request-matching/): checking URLs/paths/queries/headers and `equalToJson`.
- [WireMock — Verifying Requests](https://wiremock.org/docs/verifying/): `verify(n, ...)` and request journal.
- [Testcontainers — Vault Module](https://java.testcontainers.org/modules/vault/): integration testing with a real Vault when verifying policies and engines.

**Takeaway:** HTTP mocking in Spring Vault is most valuable for testing **exact methods, `/v1/` prefixes and mounts, headers, and JSON/body encoding**, then verifying request counts and error responses. Use WireMock to catch bugs at the HTTP boundary, then use a real test Vault to verify authentication, policies, tokens/leases, and secrets engine semantics.
