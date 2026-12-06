# Testing Mapping with Dummy Data and Minimal Responses

In Spring Vault, a secret read can succeed at the HTTP layer while the Java data is still wrong: reading the wrong `data` layer, leaving a required field `null`, mistaking metadata for a secret, or swallowing authorization errors. Therefore, mapping tests must verify **Vault response structure → Java object → data-usage rules**, in addition to checking HTTP status codes.

This lesson belongs to the **Data Mapping** chapter, focusing on creating dummy data and minimal responses to test Java applications accessing HashiCorp Vault through `VaultTemplate`/`VaultKeyValueOperations`. The examples use KV secrets v2; the same principles apply when working with tokens, leases, Transit encryption, and PKI. No real Vault credentials need to be stored to run these tests.

## 1. Choosing the Right Testing Boundary

A typical KV v2 read flow looks like this:

```text
Java Application
    |
    v
Service validating data and mapping to business domain type
    |
    v
VaultKeyValueOperations / VaultTemplate
    |
    v
HTTP GET /v1/<mount>/data/<path>
    |
    v
HashiCorp Vault (KV v2, token/workload auth, policy)
```

Three complementary testing levels exist:

| Level | Replaced with Dummy Data | Primary Guarantee | What It Cannot Prove |
| --- | --- | --- | --- |
| Unit test | `VaultKeyValueOperations` or `VaultOperations` | Service accepts the right types, validates required fields, and handles `null`/errors | Whether real JSON is decoded properly by Spring Vault |
| HTTP contract test | Local HTTP server returning mock JSON to a real `VaultTemplate` | KV v2 path, JSON envelope, auth header, and DTO deserialization | ACL policies, engine mounts, or real Vault behavior |
| Integration test | Isolated test Vault, such as Testcontainers or Vault dev | Workload authentication, policies, KV/Transit/PKI, leases, and system behavior | Production environment stability or configuration |

**Principle:** a passing unit test is not enough to conclude the JSON structure is right; an HTTP mock returning `200 OK` does not prove the application is authorized to access a real Vault instance. Use each test level for the specific question it answers.

## 2. Recognizing the KV v2 Response Structure

Suppose a secret resides at mount `secret`, key `payments`, and contains two properties: `username` and `password`.

The corresponding KV v2 request is `GET /v1/secret/data/payments`. A **minimal mock response sufficient to test data mapping** can be:

```json
{
  "data": {
    "data": {
      "username": "demo_reader",
      "password": "fake-password-only"
    },
    "metadata": {
      "version": 1
    }
  }
}
```

The two `data` layers serve different purposes:

- The outer `data` is the Vault API payload.
- `data.data` is the actual key/value pair stored in KV v2.
- `data.metadata` describes version, creation time, deletion status, and so on; it is not the contents of `DatabaseSettings`.

A real Vault response can also include `request_id`, `lease_id`, `renewable`, `lease_duration`, `warnings`, `auth`, and richer metadata. You do not need to copy all of them into a fixture when those fields are unrelated to the behavior under test. However, when testing **secret versions** or lease lifecycles, include the exact metadata/lease fields your code uses and assert their values.

> **KV v1/KV v2 note:** KV v1 typically returns data directly under `data` and uses `/v1/<mount>/<path>`; KV v2 uses `/data/` in the path and nests data under `data.data`. Picking the wrong backend or skipping a nesting layer can make mock tests pass while the real application reads the wrong data.

## 3. Decoupling Data Mapping from Vault Calls

The following example requires Java 17+ and a Jackson version supporting `record`, as in modern Spring projects. `VaultKeyValueOperations` is injected into the service so it can be mocked in tests; at runtime, the bean is created from `vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2)`.

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.support.VaultResponseSupport;

record DatabaseSettings(String username, String password) {}

final class DatabaseSettingsService {
    private final VaultKeyValueOperations kv;

    DatabaseSettingsService(VaultKeyValueOperations kv) {
        this.kv = kv;
    }

    DatabaseSettings read(String key) {
        VaultResponseSupport<DatabaseSettings> response =
                kv.get(key, DatabaseSettings.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Required Vault secret was not found");
        }

        DatabaseSettings settings = response.getData();
        if (settings.username() == null || settings.username().isBlank()
                || settings.password() == null || settings.password().isBlank()) {
            throw new IllegalArgumentException("Vault secret is missing required fields");
        }

        return settings;
    }
}
```

```java
// Wiring at the application's infrastructure boundary:
VaultKeyValueOperations kv =
        vaultTemplate.opsForKeyValue("secret", KeyValueBackend.KV_2);
DatabaseSettingsService service = new DatabaseSettingsService(kv);
DatabaseSettings settings = service.read("payments");
```

`KeyValueBackend` is a nested enum inside `VaultKeyValueOperationsSupport` (`org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend`). The service actively rejects secrets missing required fields; adjust that rule if your application genuinely permits blank passwords or defines defaults. In production code, avoid putting `password`, raw responses, or token values in exceptions or logs.

## 4. Unit Testing with Dummy Data: Verifying Mapping Logic

With JUnit 5 and Mockito, there is no need to start an HTTP server or Vault. Mock the response object to test exactly what the service does after Spring Vault has mapped the data.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.support.VaultResponseSupport;

class DatabaseSettingsServiceTest {

    @Test
    @SuppressWarnings("unchecked")
    void returnsMappedValuesWhenSecretIsValid() {
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        VaultResponseSupport<DatabaseSettings> response =
                mock(VaultResponseSupport.class);
        when(response.getData())
                .thenReturn(new DatabaseSettings("demo_reader", "fake-password-only"));
        when(kv.get("payments", DatabaseSettings.class)).thenReturn(response);

        DatabaseSettings actual = new DatabaseSettingsService(kv).read("payments");

        assertEquals("demo_reader", actual.username());
        assertEquals("fake-password-only", actual.password());
        verify(kv).get("payments", DatabaseSettings.class);
    }

    @Test
    void rejectsMissingSecret() {
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        when(kv.get("missing", DatabaseSettings.class)).thenReturn(null);

        assertThrows(IllegalStateException.class,
                () -> new DatabaseSettingsService(kv).read("missing"));
    }

    @Test
    @SuppressWarnings("unchecked")
    void rejectsResponseWithoutPassword() {
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        VaultResponseSupport<DatabaseSettings> response =
                mock(VaultResponseSupport.class);
        when(response.getData()).thenReturn(new DatabaseSettings("demo_reader", null));
        when(kv.get("payments", DatabaseSettings.class)).thenReturn(response);

        assertThrows(IllegalArgumentException.class,
                () -> new DatabaseSettingsService(kv).read("payments"));
    }
}
```

If using custom exception types (`SecretNotFoundException`, `InvalidSecretException`), replace the example exceptions with your project's types. When the application must distinguish **404 missing secret** from **403 forbidden**, add a test case where the mock throws a Vault exception; the service must not convert authorization errors into `null` or default values.

Remember: Mockito here returns a pre-built `VaultResponseSupport<DatabaseSettings>`, so it **does not yet test** decoding `data.data` JSON. That is why the next HTTP level is necessary.

## 5. Using Minimal HTTP Responses to Test a Real `VaultTemplate`

Start WireMock on a random port, use a dummy test token, and have `VaultTemplate` send HTTP requests to localhost. This kind of test exercises both the REST path and how Spring Vault maps the KV v2 envelope into `DatabaseSettings`.

Illustrative example with JUnit 5, WireMock JUnit Jupiter, and Spring Vault (standard imports simplified):

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.junit.jupiter.api.Assertions.*;

import com.github.tomakehurst.wiremock.junit5.WireMockExtension;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.RegisterExtension;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

class VaultKvMappingHttpTest {
    @RegisterExtension
    static WireMockExtension mockVault = WireMockExtension.newInstance()
            .options(wireMockConfig().dynamicPort())
            .build();

    @Test
    void mapsMinimalKvV2ResponseToRecord() {
        mockVault.stubFor(get(urlEqualTo("/v1/secret/data/payments"))
                .withHeader("X-Vault-Token", equalTo("test-token"))
                .willReturn(okJson("""
                    {
                      "data": {
                        "data": {
                          "username": "demo_reader",
                          "password": "fake-password-only"
                        },
                        "metadata": {"version": 1}
                      }
                    }
                    """)));

        VaultEndpoint endpoint = VaultEndpoint.create("localhost", mockVault.getPort());
        endpoint.setScheme("http");
        VaultTemplate template =
                new VaultTemplate(endpoint, new TokenAuthentication("test-token"));
        VaultKeyValueOperations kv = template.opsForKeyValue("secret", KeyValueBackend.KV_2);

        DatabaseSettings settings = new DatabaseSettingsService(kv).read("payments");

        assertEquals("demo_reader", settings.username());
        assertEquals("fake-password-only", settings.password());
        mockVault.verify(1, getRequestedFor(urlEqualTo("/v1/secret/data/payments")));
    }
}
```

When integrating with Spring Boot, you can replace manual `VaultTemplate` construction with test properties pointing the endpoint to WireMock. **Never use real tokens in fixtures**: `test-token` is only a dummy string to verify the application sets the expected header. This test also does not prove Vault authenticated the token, because WireMock performs neither authentication nor ACL evaluation.

Add these concise HTTP fixtures as well, each answering a specific question:

```http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"errors": []}
```

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"errors": ["permission denied"]}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"data":{"data":{"username":"demo_reader"},"metadata":{"version":2}}}
```

With `404`, verify missing-secret behavior at the call layer matching your Spring Vault version; with `403`, verify the access error propagates clearly; with `200` missing `password`, verify the service's validation. Never write a test that expects the exact same empty result for all three scenarios.

## 6. Minimizing Fixtures While Preserving Semantics

A good mock JSON preserves **every field that determines the outcome of the case** and omits unrelated fields. For example:

| Case | Minimal Required Response | What to Verify |
| --- | --- | --- |
| Successful KV v2 read | `data.data.username`, `data.data.password` | DTO maps accurately; does not read `data.metadata` by mistake |
| Versioned KV v2 | `data.metadata.version` | Code reads version info properly without confusing it with secret values |
| Secret missing field | `data.data` contains only `username` | Validation rejects if `password` is required |
| Secret does not exist | HTTP `404` with valid JSON error | Clear missing-secret behavior |
| Policy denial | HTTP `403` with `errors` | Not treated as valid data or silently bypassing authorization |
| Transient Vault failure | HTTP `500`/`503` | Proper error handling and bounded retry at the appropriate layer |
| Dynamic credentials | `data.username`, `data.password` plus outer lease fields | TTL/lease ID not confused with secrets; lifecycle managed |
| Transit encryption | `data.ciphertext` | Returns properly formatted ciphertext, not treated as plaintext |

An example **dynamic secret** from the database engine has a different shape from KV v2:

```json
{
  "lease_id": "database/creds/report-readonly/example-lease",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "generated_demo_user",
    "password": "fake-dynamic-password"
  }
}
```

Here the data sits directly inside `data` (without KV v2's `data.data`), while `lease_id`, `lease_duration`, and `renewable` sit outside the payload. If the application holds credentials longer than the lease, a test that only maps `username`/`password` is insufficient: integration or lifecycle tests are needed to check lease renewal, revocation, and expiration handling.

Minimal **Transit encrypt** example:

```json
{
  "data": {
    "ciphertext": "vault:v1:FAKE_CIPHERTEXT_FOR_TEST"
  }
}
```

Transit decrypt typically returns `data.plaintext` as **Base64**, not a decoded UTF-8 string. Explicitly test the Base64 decoding step if the application layer returns raw data. PKI issuance contains fields like `data.certificate`, `data.private_key`, `data.ca_chain`, and serial/lease fields depending on the endpoint; include only the fields the application actually maps, and verify `private_key` is never logged. Each engine has its own JSON contract: never force KV v2 fixtures onto every endpoint.

## 7. Essential Test Case Matrix

| Category | Mock Input / Vault Response | Expectation |
| --- | --- | --- |
| Happy path | Secret contains all fields with valid types | Java object matches every field |
| JSON nesting | Valid `data.data`, separate `data.metadata.version` | Data layer and metadata layer are not confused |
| Missing | `null`, `404`, or missing `data` | Classified as missing secret per service contract |
| Partial data | Missing `password`, empty string, `null` value | Rejected if field is required |
| Wrong type | Number/boolean where string expected, invalid date | Validation or mapper handles deliberately; never silently accepts bad data |
| Forward compatibility | Extra unused JSON field present | Behavior explicitly determined by Jackson/DTO configuration |
| Authentication/ACL | `401` or `403` | Auth/permission failure never masked as empty data |
| Service error | `500`, `503`, timeout | Error propagated or retried per policy without logging secrets |
| Version/lease | Vary `version`, `lease_duration`, `renewable` | Metadata-dependent code receives accurate values |
| Security | Dummy password string as sentinel value | Secret/token contents never appear in logs or client errors |

Several checks deserve standalone tests:

1. **Do not depend on JSON field ordering.** Reorder `username`, `password`, and metadata and verify results remain identical.
2. **Distinguish missing from empty.** `"password": null`, missing key, and `"password": ""` may require three different business messages depending on requirements.
3. **Test extra fields.** If a DTO must guard against schema drift, configure Jackson to reject unknown fields; if supporting forward-compatible schema evolution, ignore only unused fields while keeping validation on required ones.
4. **Do not test Vault policies with mocks.** To prove a role or token can read only permitted paths, use a real Vault environment with the corresponding policy and test both allowed and denied accesses.

## 8. Organizing Dummy Test Data Effectively

Name fixtures by **behavior**—such as `kv2-success.json`, `kv2-missing-password.json`, `kv2-403.json`, `dynamic-lease.json`—rather than sharing one giant JSON file across all tests. Fixture names and contents should be clear enough that when a test fails, readers immediately see which contract changed.

When using separate `.json` files, note that a `200` fixture for KV v2 should hold only the response body, while HTTP status codes and headers belong in the mock server setup. Use unmistakable dummy strings such as `fake-password-only` and `test-token`; never copy production responses because they can contain usable tokens, sensitive ciphertexts, private keys, or active lease IDs. For system errors, simulate delays or timeouts at the HTTP layer rather than abusing invalid JSON to represent every failure mode.

Tests should run independently and clearly target your active Spring Vault, Jackson, and WireMock/JUnit versions. When mocking HTTP beneath a real `VaultTemplate`, assert the exact path and, when applicable, `X-Vault-Token`, `X-Vault-Namespace` (when using Vault Enterprise namespaces), HTTP method, and request body. Do not hardcode the Vault namespace into the path when your actual configuration sends it via a header.

When a test Vault instance is available, add at least one integration test that creates a KV v2 secret, writes data, reads it back via Spring Vault, and then deletes/revokes the test resource. Use a dedicated test role, namespace, and policy to verify exact permission boundaries. Test lease renewal/revocation or PKI certificate issuance only when the application actually uses those features.

## 9. Practice Exercise

**Task:** Extend `DatabaseSettingsService` to support an optional `host` property with an application-defined default, while still requiring `username` and `password`.

- Write unit tests covering three scenarios: all fields present, missing `host`, and missing `password`.
- Create a KV v2 `200 OK` HTTP fixture containing `data.data` and `data.metadata.version`; verify that the layer using `VaultTemplate` maps the DTO.
- Create `404` and `403` responses; demonstrate that the service distinguishes a nonexistent secret from a denied request.
- Add an unused JSON property; decide and document your unknown-field handling policy.
- Verify that test reports and logs contain no `fake-password-only` or tokens, aside from explicit test assertions in test code.

**Completion criteria:** each test verifies one specific behavior, fixtures are minimal yet preserve the endpoint's exact envelope, no network calls reach production Vault, and outcomes clearly distinguish successful mapping, invalid data, missing secrets, and insufficient permissions.
