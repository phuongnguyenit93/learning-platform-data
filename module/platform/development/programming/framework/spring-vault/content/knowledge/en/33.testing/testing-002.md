# Testing Data Mapping Without Real Secrets

Java applications using **Spring Vault** often map HashiCorp Vault responses into DTOs, Spring Boot configuration, or business objects: KV v2 returns data under `data.data`, Database returns credentials along with a lease, Transit returns ciphertext, and PKI returns certificates and possibly private keys. A bug at the mapping layer can cause the application to read the wrong path, lose the TTL, treat `null` as valid data, or accidentally print secrets to logs.

In the **Testing** chapter of the `SPRING_VAULT` module, this lesson focuses on **testing mapping, validation, error handling, and leak prevention without needing production Vault or real secrets**. We use **synthetic fixtures**, JUnit 5, Mockito, and Jackson to test the adapter that reads data via `VaultTemplate`/`VaultOperations`. These tests complement, but **do not replace**, integration tests with a test Vault when you need to verify real ACLs, auth, token/lease behavior, Transit encryption, or PKI.

> **Principle:** Mapping tests only need to know the **structure and meaning of the data**, not a real password, token, certificate, or private key. Whenever you can verify mapping with `FAKE_ONLY_...` values or non-secret data, never copy values from production Vault into the repository.

## 1. Objectives and Testing Boundaries

After this lesson, you will be able to:

1. Identify the **response schema** for each Vault endpoint and which parts need mapping.
2. Create fake JSON fixtures containing all envelope layers, `data`, metadata, leases, and versions.
3. Test Spring Vault adapters using a mock `VaultOperations` without **opening a Vault connection**.
4. Catch nested `data` errors, type mismatches, missing fields, deleted versions, and invalid TTLs.
5. Verify that DTOs and error messages **do not accidentally print secrets**.
6. Distinguish mapping tests, HTTP contract tests with stubs, and integration tests with a Vault lab.

### What is and is not proven?

| Test Type | What it proves | What it **does not** prove |
|---|---|---|
| Pure mapper unit test | JSON/Map fields are parsed correctly, validation, safe DTO | That the Vault server actually returns that schema on every version |
| Mock `VaultOperations` | Adapter calls the right path and handles `VaultResponse` or thrown errors | That the Vault token has the right policy or that TLS/network works |
| Stub HTTP Vault API | HTTP method/path, status, and JSON parsing against the defined contract | Auth methods, ACLs, lease renewal, and cryptography on a real Vault |
| Integration test with Vault dev/test | Engine configuration, policies, auth, KV version, Transit encrypt/decrypt, lease lifecycle | All production conditions or SLAs |
| Testing with production secrets | **Not an appropriate choice for mapping tests** | Increases data exposure risk and is hard to reproduce |

For **testing data mapping without real secrets**, the first three types are usually sufficient for fast feedback; the fourth runs separately when end-to-end contract verification is required.

## 2. Why Synthetic Data Makes Testing Better

Suppose the application must read payment settings from KV v2:

```text
Vault mount: secret/             (KV v2)
Relative key: apps/payments
HTTP endpoint: GET /v1/secret/data/apps/payments
Fields: partner_api_key, partner_base_url, max_attempts
```

You do not need a real API key to know whether the parser reads `partner_api_key` properly, distinguishes nested `data`, or rejects `max_attempts=-1`. You can use:

```json
{
  "partner_api_key": "FAKE_ONLY_NOT_A_REAL_API_KEY",
  "partner_base_url": "https://partner.invalid",
  "max_attempts": 3
}
```

`partner.invalid` uses the `.invalid` TLD reserved for invalid domains; the example will never accidentally become a real partner endpoint. Values prefixed with `FAKE_ONLY` help reviewers, log readers, and scanners recognize data intentionally constructed for testing. They **must not be used as fallback credentials in production**.

Synthetic data also helps create edge cases that are very difficult to reproduce deliberately in production: missing fields, responses containing a `String` instead of an `Integer`, expired tokens, metadata indicating a destroyed version, or `403` responses.

## 3. Fake Data Classification and Fixture Rules

| Data Type | Safe Fixture | What to Avoid |
|---|---|---|
| API key/password | `FAKE_ONLY_NOT_A_REAL_API_KEY` | Any credential taken from a personal machine, shared Vault lab, or production |
| Vault token | `FAKE_ONLY_TOKEN_NEVER_VALID` | Real `hvs...`/`s...`/JWT tokens, even if expired |
| Token accessor | `FAKE_ONLY_ACCESSOR` | Real accessors that could be used for administration when combined with Vault permissions |
| Transit ciphertext | `vault:v3:FAKE_ONLY_NOT_DECRYPTABLE` | Copying real customer ciphertext or testing decrypt with fake ciphertext |
| PKI certificate/private key | `FAKE_CERT_TEXT_NOT_PEM` | Copying production PEM private keys into `src/test/resources` |
| Database username | `fake_readonly_user` | Production usernames that could reveal system details |
| Tenant/request ID | `tenant-test-001` and test UUIDs | Real customer IDs or raw audit traces |
| Lease duration/ID | `database/creds/readonly/FAKE_LEASE` | Lease IDs extracted from a real Vault |

Fixtures may **resemble the API structure** but must have **no capability to access real systems**. For ciphertext, you can use a dummy value to verify string prefixes, but never claim `vault:v3:FAKE_ONLY...` can be decrypted by Vault. When you need to verify cryptographic correctness, use a dedicated test Vault with dummy plaintext and a Transit key dedicated to that environment.

### Version control rules

- Only commit test-generated fixtures or data reviewed as synthetic.
- Do not snapshot raw `VaultResponse`, `VaultTokenResponse`, PKI `issue` responses, or Database credentials responses from a real Vault run.
- Do not put `VAULT_TOKEN`, `SECRET_ID`, Transit plaintext, or private keys in `application-test.yml`.
- Disable request/response body logging, or sanitize data before saving fixtures.
- Run secret scanning on pull requests to catch data accidentally added to test sources; scan results do not replace code review.
- Do not use `@Disabled` to keep a test requiring real secrets in the codebase waiting for someone else to re-enable it.

## 4. Mapping Test Strategy Diagram

```mermaid
flowchart TD
    F["Synthetic JSON fixtures<br/>no real credentials"] --> J["Jackson schema tests"]
    F --> H["Stub HTTP API if needed"]
    M["Mockito: VaultOperations<br/>no network"] --> A["Spring Vault Adapter"]
    H --> A
    J --> C["Contract assertions"]
    A --> C
    C --> V{"Required fields and types valid?"}
    V -->|Yes| D["Business DTO<br/>toString() redacted"]
    V -->|No| E["Safe exception<br/>no secret data"]
    D --> R["Unit/contract CI"]
    E --> R
```

Keep the adapter focused on **one clear responsibility**: reading the right path, unwrapping envelope/nested layers properly, validating required fields, and constructing the DTO. The HTTP call part and the mapping part can be tested separately so failures are easy to pinpoint.

## 5. Response Structure Patterns to Remember

Each secrets engine has its own payload even though all are called via the Vault HTTP API:

| Endpoint | Data location in raw JSON | Common mapping pitfalls |
|---|---|---|
| KV v1: `GET legacy/apps/payments` | `data.partner_api_key` | No nested `data` wrapper like KV v2 |
| KV v2: `GET secret/data/apps/payments` | `data.data.partner_api_key` | `data.metadata.version` is not a Transit key version |
| Database: `GET database/creds/readonly` | `data.username`, `data.password` | `lease_id`/`lease_duration` are on the outer envelope outside `data` |
| Transit: `POST transit/encrypt/customer-pii` | `data.ciphertext` | Value is opaque ciphertext, not plaintext |
| Transit decrypt | `data.plaintext` | This field is Base64 of the original data; do not log |
| PKI: `POST pki/issue/server` | `data.certificate`, `data.serial_number` | May include `private_key`; do not snapshot |
| Auth: `POST auth/.../login` | `auth.client_token` | Not `data.client_token` |
| Response wrapping | `wrap_info.token` | Wrapped response **does not contain the underlying secret** for immediate mapping |

The paths above assume mounts `legacy/`, `secret/`, `database/`, `transit/`, and `pki/`. Projects may change mount names; fixtures/paths in tests must match the deployed configuration.

### KV v2: full JSON contract fixture

This is a valid response at the **illustrative structural** level, with all secret values faked:

```json
{
  "request_id": "00000000-0000-4000-8000-000000000001",
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": {
    "data": {
      "partner_api_key": "FAKE_ONLY_NOT_A_REAL_API_KEY",
      "partner_base_url": "https://partner.invalid",
      "max_attempts": 3
    },
    "metadata": {
      "created_time": "2026-01-01T00:00:00Z",
      "deletion_time": "",
      "destroyed": false,
      "version": 4
    }
  }
}
```

With KV v2, `data.data` contains the **secret content**, while `data.metadata` contains the **version state**. Do not treat `lease_duration=0` on the outer envelope as an error for static KV: KV v2 does not issue dynamic leases per entry like the Database secrets engine.

## 6. Designing an Adapter Testable Without Calling Vault

The following example uses `VaultOperations.read(String)` rather than the specialized KV API to clearly illustrate the **two `data` layers**. Production applications can also use `opsForVersionedKeyValue("secret").get(...)` and `Versioned<T>`; in that case, mock the versioned interface directly and do not unwrap `data.data` again.

### 6.1. A DTO that does not print secrets

```java
import java.net.URI;
import java.util.Objects;

record PaymentSettings(
        String partnerApiKey,
        URI partnerBaseUrl,
        int maxAttempts,
        int kvVersion) {

    PaymentSettings {
        Objects.requireNonNull(partnerApiKey, "partnerApiKey");
        Objects.requireNonNull(partnerBaseUrl, "partnerBaseUrl");
        if (partnerApiKey.isBlank()) {
            throw new IllegalArgumentException("API key must not be blank");
        }
        if (!"https".equalsIgnoreCase(partnerBaseUrl.getScheme())) {
            throw new IllegalArgumentException("HTTPS partner URL is required");
        }
        if (maxAttempts < 1 || maxAttempts > 10 || kvVersion < 1) {
            throw new IllegalArgumentException("Invalid settings range");
        }
    }

    @Override
    public String toString() {
        return "PaymentSettings[partnerApiKey=REDACTED, "
                + "partnerBaseUrl=REDACTED, maxAttempts="
                + maxAttempts + ", kvVersion=" + kvVersion + "]";
    }
}
```

This is an **illustrative** DTO using a Java record. A record's default `toString()` prints all components, including `partnerApiKey`; overriding it is a defensive measure. Avoid logging/serializing the DTO even when `toString()` is overridden because a JSON serializer can still output credential fields if a developer returns the DTO from a REST API.

### 6.2. Adapter reading Vault responses and validating schemas

```java
import java.net.URI;
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

final class PaymentSettingsAdapter {

    static final String PATH = "secret/data/apps/payments";
    private final VaultOperations vault;

    PaymentSettingsAdapter(VaultOperations vault) {
        this.vault = Objects.requireNonNull(vault);
    }

    PaymentSettings readRequired() {
        VaultResponse response = vault.read(PATH);
        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Required KV key not found");
        }

        // VaultResponse#getData() already unwraps the outermost envelope.
        // For KV v2, this map still contains "data" and "metadata".
        Map<String, Object> outer = response.getData();
        Map<?, ?> secret = requiredMap(outer.get("data"), "data");
        Map<?, ?> metadata =
                requiredMap(outer.get("metadata"), "metadata");

        Object destroyed = metadata.get("destroyed");
        Object deletionTime = metadata.get("deletion_time");
        if (Boolean.TRUE.equals(destroyed)
                || deletionTime instanceof String time
                        && !time.isBlank()) {
            throw new IllegalStateException("KV version is not readable");
        }

        String apiKey = requiredText(secret, "partner_api_key");
        String baseUrl = requiredText(secret, "partner_base_url");
        int attempts = requiredPositiveInt(secret, "max_attempts");
        int version = requiredPositiveInt(metadata, "version");

        // URI and range are validated inside PaymentSettings.
        return new PaymentSettings(
                apiKey, URI.create(baseUrl), attempts, version);
    }

    private static Map<?, ?> requiredMap(Object value, String name) {
        if (!(value instanceof Map<?, ?> map)) {
            throw new IllegalStateException("Invalid KV v2 " + name);
        }
        return map;
    }

    private static String requiredText(Map<?, ?> map, String name) {
        Object value = map.get(name);
        if (!(value instanceof String s) || s.isBlank()) {
            // Do not include the actual value in the error message.
            throw new IllegalStateException("Invalid field " + name);
        }
        return s;
    }

    private static int requiredPositiveInt(
            Map<?, ?> map, String name) {
        Object value = map.get(name);
        if (!(value instanceof Integer n) || n <= 0) {
            throw new IllegalStateException("Invalid field " + name);
        }
        return n;
    }
}
```

**Key point when testing:** `VaultResponse.getData()` is the map corresponding to the `data` field of the JSON envelope, so unit tests must stub it as:

```text
Map returned by VaultResponse#getData():
  data:
    partner_api_key: FAKE_ONLY_...
    partner_base_url: https://partner.invalid
    max_attempts: 3
  metadata:
    version: 4
    destroyed: false
    deletion_time: ""
```

Do not stub it as the entire HTTP response with outer `request_id` and `lease_id`. Doing so makes the adapter test "off by one layer" even when the original JSON fixture is right.

## 7. JUnit 5 + Mockito: Testing Mappers Without a Vault Server

### 7.1. Happy-path test case

```java
import java.net.URI;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class PaymentSettingsAdapterTest {

    private final VaultOperations vault = mock(VaultOperations.class);
    private final VaultResponse response = mock(VaultResponse.class);
    private final PaymentSettingsAdapter adapter =
            new PaymentSettingsAdapter(vault);

    private void stubData(Map<String, Object> value) {
        when(vault.read(PaymentSettingsAdapter.PATH))
                .thenReturn(response);
        when(response.getData()).thenReturn(value);
    }

    private static Map<String, Object> metadata() {
        return Map.of(
            "version", 4,
            "destroyed", false,
            "deletion_time", ""
        );
    }

    private static Map<String, Object> validSecret() {
        return Map.of(
            "partner_api_key", "FAKE_ONLY_NOT_A_REAL_API_KEY",
            "partner_base_url", "https://partner.invalid",
            "max_attempts", 3
        );
    }

    @Test
    void readsKvV2DataAndMetadataCorrectly() {
        stubData(Map.of(
                "data", validSecret(),
                "metadata", metadata()));

        PaymentSettings settings = adapter.readRequired();

        assertEquals("FAKE_ONLY_NOT_A_REAL_API_KEY",
                settings.partnerApiKey());
        assertEquals(URI.create("https://partner.invalid"),
                settings.partnerBaseUrl());
        assertEquals(3, settings.maxAttempts());
        assertEquals(4, settings.kvVersion());

        verify(vault).read("secret/data/apps/payments");
        verifyNoMoreInteractions(vault);
    }

    @Test
    void rejectsMissingNestedData() {
        stubData(Map.of("metadata", metadata()));
        assertThrows(IllegalStateException.class,
                adapter::readRequired);
    }

    @Test
    void rejectsBlankSecretValueWithoutEchoingIt() {
        stubData(Map.of(
            "data", Map.of(
                "partner_api_key", "",
                "partner_base_url", "https://partner.invalid",
                "max_attempts", 3),
            "metadata", metadata()));

        IllegalStateException error = assertThrows(
                IllegalStateException.class, adapter::readRequired);
        assertEquals("Invalid field partner_api_key", error.getMessage());
    }

    @Test
    void redactsSecretFromToString() {
        stubData(Map.of(
                "data", validSecret(),
                "metadata", metadata()));
        PaymentSettings settings = adapter.readRequired();

        assertFalse(settings.toString().contains(
                "FAKE_ONLY_NOT_A_REAL_API_KEY"));
        assertTrue(settings.toString().contains("REDACTED"));
    }
}
```

**Why does this test not connect to Vault?** `vault` is a Mockito mock; `read(...)` sends no network request. The data in `when(...).thenReturn(...)` is a Map built by the test, not coming from a real Vault. Thus the test runs fast, needs neither `VAULT_ADDR` nor `VAULT_TOKEN`, and can run in offline CI.

### 7.2. Error cases that must be added

| Simulated input | Expected outcome |
|---|---|
| `vault.read(PATH)` returns `null` | Do not create DTO; report missing key per contract |
| `response.getData()` is `null` | Report missing data; do not use default values |
| `data` contains a `String` instead of a `Map` | Reject invalid schema |
| `metadata` missing or not a `Map` | Reject; do not default version = 0 |
| `partner_api_key` missing or blank | Reject without putting the value in the exception |
| `max_attempts` = `"3"` (String) | Reject if the contract requires Integer; do not silently coerce |
| `max_attempts` = -1 | Reject due to invalid range |
| `partner_base_url` is not HTTPS | Reject per application policy |
| `metadata.version` = 0 | Reject invalid version |
| `metadata.destroyed` = true | Do not treat the version as usable data |
| `metadata.deletion_time` non-empty string | Do not treat the version as available |
| Spring Vault throws exception on read | Propagate/map to a safe error; do not fall back to real secrets |

Values must be chosen from the **actual data contract**. If configuration allows `max_attempts=0`, adjust validation and tests to match business rules instead of copying the illustrative range.

## 8. Testing JSON Structure with Jackson Without a Spring Context

Mocking `VaultOperations` proves how the adapter handles `VaultResponse`, but does not prove that the HTTP fixture contains the right number of `data` layers. You can add pure JSON contract tests with Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class VaultResponseShapeTest {

    private static final ObjectMapper MAPPER = new ObjectMapper();

    // All values are illustrative test-generated data only.
    private static final String KV2_JSON = """
        {
          "data": {
            "data": {
              "partner_api_key": "FAKE_ONLY_NOT_A_REAL_API_KEY",
              "max_attempts": 3
            },
            "metadata": {
              "version": 4,
              "destroyed": false,
              "deletion_time": ""
            }
          }
        }
        """;

    @Test
    void kvV2HasTwoDataLevelsAndVersionMetadata() throws Exception {
        JsonNode json = MAPPER.readTree(KV2_JSON);

        assertEquals("FAKE_ONLY_NOT_A_REAL_API_KEY",
                json.at("/data/data/partner_api_key").asText());
        assertEquals(3, json.at("/data/data/max_attempts").asInt());
        assertEquals(4, json.at("/data/metadata/version").asInt());
        assertTrue(json.at("/data/partner_api_key").isMissingNode());
    }
}
```

The test uses `JsonNode.at(...)` with JSON Pointers. If the API key is mistakenly read at `/data/partner_api_key`, the path is missing one layer and `isMissingNode()` makes the error clear. `JsonNode.asInt()` can convert strings to numbers; if the contract requires a JSON number, also check `isInt()`/`isIntegralNumber()` before reading the number. Do not let silent coercion hide schema bugs.

### KV v1 and KV v2 cannot share the same JSON path

```json
{
  "data": {
    "partner_api_key": "FAKE_ONLY_V1_KEY"
  }
}
```

This is the KV v1 structure, where the secret is at `/data/partner_api_key`. In KV v2, the secret is at `/data/data/partner_api_key`. Tests should verify **both the right path and the wrong path** to avoid using the wrong mapper when migrating a backend from KV v1 to KV v2.

## 9. Testing Engine-Specific Responses

### 9.1. Database: fake credentials, accurate lease

Synthetic fixture:

```json
{
  "lease_id": "database/creds/readonly/FAKE_LEASE",
  "lease_duration": 3600,
  "renewable": true,
  "data": {
    "username": "fake_readonly_user",
    "password": "FAKE_ONLY_PASSWORD_DO_NOT_USE"
  }
}
```

Important assertions:

- `username` and `password` are mapped from `data`, while `lease_id` and `lease_duration` are read from the **outer envelope**.
- If the application requires **dynamic credentials**, reject a missing `lease_id` or non-positive TTL. For **static database credentials**, the contract/expiry may differ; do not apply this rule to every `database/*` endpoint.
- Do not serialize credential DTOs to logs or return them directly from a REST controller.
- Test the conversion of `lease_duration` from **seconds** to `Duration`; avoid mistaking 3600 for milliseconds.
- Test expiry/renewal at the clock/lifecycle layer using a fake `Clock`, not with a real password or by waiting an entire hour.

Sample Jackson test code:

```java
String json = """
    {
      "lease_id": "database/creds/readonly/FAKE_LEASE",
      "lease_duration": 3600,
      "renewable": true,
      "data": {
        "username": "fake_readonly_user",
        "password": "FAKE_ONLY_PASSWORD_DO_NOT_USE"
      }
    }
    """;

JsonNode root = new ObjectMapper().readTree(json);
assertEquals(3600, root.path("lease_duration").asInt());
assertEquals("fake_readonly_user",
        root.at("/data/username").asText());
assertTrue(root.path("renewable").asBoolean());
assertTrue(root.path("data").path("lease_id").isMissingNode());
```

This is a **snippet inside a test method** and requires JUnit/Jackson imports as in section 8. Do not use `Thread.sleep(3600_000)` to test lease expiration; test timeout calculations with `Clock.fixed(...)` and then run integration tests with a short-TTL lease in a dedicated Vault lab environment.

### 9.2. Transit: cryptography cannot be verified with fake ciphertext

Fake encrypt response:

```json
{
  "data": {
    "ciphertext": "vault:v3:FAKE_ONLY_NOT_DECRYPTABLE",
    "key_version": 3
  }
}
```

Valid mapping tests can verify:

- The `ciphertext` field is a non-empty string preserving the `vault:vN:` prefix.
- `key_version` is the **Transit key** version, not `KV v2 metadata.version`.
- The prefix is not stripped when storing ciphertext.
- The adapter does not log input plaintext, output ciphertext, or Vault tokens.
- An encrypt-only token lacking decrypt permission is a **security invariant**, though mocks only check that code does not call decrypt; they do not prove real Vault ACLs.

**Do not** write tests expecting Vault to successfully decrypt `FAKE_ONLY_NOT_DECRYPTABLE`. To verify encrypt → decrypt, use a Transit key and two tokens issued in a **test Vault** with non-sensitive data:

```text
plaintext: "hello-from-test" (UTF-8)
Vault Transit encrypt -> real ciphertext belonging only to the test environment
Vault Transit decrypt -> original bytes
assert decrypted bytes == original bytes
```

Encryption output can differ between two calls due to IV/nonce; do not compare ciphertext with `equals` to assert two plaintexts are identical.

### 9.3. PKI: distinguishing field mapping from cryptographic validity

Fixture to test **field names**:

```json
{
  "data": {
    "certificate": "FAKE_CERT_TEXT_NOT_PEM",
    "issuing_ca": "FAKE_CA_TEXT_NOT_PEM",
    "serial_number": "01:02:03",
    "private_key": "FAKE_PRIVATE_KEY_NEVER_VALID",
    "private_key_type": "rsa"
  }
}
```

Mapping tests can verify `certificate`/`serial_number` are parsed properly and `private_key` is not logged or exposed to other APIs. **The fixture above is not valid PEM/X.509** and must not be used to test `CertificateFactory` or TLS handshakes.

If you need to test **X.509 parsing**, generate a **test-only self-signed** certificate using an isolated CA/test tool or use a public-test certificate with no real credentials attached, checking `notBefore/notAfter`/SAN explicitly. With the PKI `sign` API, the private key is typically generated client-side beforehand via CSR, so do not assume every PKI response includes `private_key`.

If production code uses `VaultPkiOperations`/`CertificateBundle`, mock results at the operations layer or build fixtures compatible with `issue/sign` responses. Do not make PKI integration tests work by committing usable real private keys into the repository.

### 9.4. Authentication and response wrapping

Two structures that are easily confused:

```json
{
  "auth": {
    "client_token": "FAKE_ONLY_TOKEN_NEVER_VALID",
    "policies": ["fake-readonly"],
    "lease_duration": 600,
    "renewable": true
  }
}
```

```json
{
  "wrap_info": {
    "token": "FAKE_ONLY_WRAPPING_TOKEN",
    "ttl": 300,
    "creation_path": "auth/token/create"
  }
}
```

Tests must make clear that the **actual auth token** is at `/auth/client_token`, whereas the wrapping token is at `/wrap_info/token` and is only for single-use unwrapping. **Do not** pass a wrapping token into a mock session as if it were a token with KV read permissions. Mapping tests do not prove real TTLs or one-time unwrap behavior; a Vault lab is required to confirm that.

## 10. HTTP Contract Tests with a Stub Server, Still Without a Real Vault

Unit tests mocking `VaultOperations` do not touch the transport layer, so they will not catch wrong HTTP methods/paths or real deserialization bugs. When you need to test the HTTP layer, use **WireMock**, `MockWebServer`, or `MockRestServiceServer` matching the project's Spring HTTP client:

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant A as Spring Vault adapter/client
    participant S as Local HTTP stub
    T->>S: Register GET /v1/secret/data/apps/payments
    Note over S: Return synthetic JSON fixture
    T->>A: Call readRequired()
    A->>S: HTTP GET + fake token (if needed)
    S-->>A: HTTP 200 + data.data, metadata
    A-->>T: Validated PaymentSettings
    T->>S: Verify request method/path
```

Example **descriptive stub contract**:

```text
stub:
  method: GET
  path: /v1/secret/data/apps/payments
  response:
    status: 200
    content-type: application/json
    body: <synthetic KV v2 fixture from section 5>

assert:
  - client calls exact path and method
  - DTO has partnerBaseUrl https://partner.invalid
  - version == 4
  - does not call /v1/secret/apps/payments (KV v1 path)
  - no connection to real Vault
```

A prerequisite is **pointing the test client's VaultEndpoint to the stub's localhost**, rather than inheriting a production URL from `VAULT_ADDR` on the CI machine. The stub can accept a fake token provided by `SimpleSessionManager` or test configuration; that token exists solely to satisfy the mock HTTP contract and is not used with a real Vault.

When testing `403`/`404`/`429` or `5xx`, the stub returns the corresponding status code and the adapter must preserve the error classification. **Do not** convert every `403` into "key not found" or retry a `400` caused by a schema error. Verify exceptions do not contain JSON bodies with credentials.

### Limitations of HTTP stubs

- Stubs **do not enforce Vault ACLs**; a fake token can "succeed" even with no real policies.
- Stubs **do not manage leases or TTLs**; all timestamps are fabricated by the test.
- Stubs **do not validate Transit ciphertext/PKI certificates**.
- Stubs **provide no evidence** about Vault version, storage backend, network TLS, or production performance.

To verify those aspects, you must run separate integration tests with Vault dev/test and least-privilege tokens.

## 11. Organizing the Test Suite in a Project

```text
src/
  main/java/com/example/payment/
    PaymentSettings.java
    PaymentSettingsAdapter.java
  test/java/com/example/payment/
    PaymentSettingsAdapterTest.java
    VaultResponseShapeTest.java
    VaultHttpContractTest.java
  test/resources/
    vault-fixtures/
      kv-v1-payment.json
      kv-v2-payment.json
      kv-v2-deleted.json
      database-credentials-fake.json
      transit-encrypt-fake.json
      pki-issue-fake.json
```

The paths above are a **suggested structure**, not a requirement to create these files in this lesson. If the project does not yet have those files, defining test fixtures with Java text blocks inline is fine; avoid spreading real credential values just to build snapshots.

### Test dependencies

A Spring Boot application typically has:

```gradle
dependencies {
    implementation("org.springframework.vault:spring-vault-core")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

`spring-boot-starter-test` usually provides JUnit Jupiter, AssertJ, and Mockito; check the dependency management of your actual Spring Boot version. If using an HTTP stub, add a **test-only** dependency for your chosen tool (WireMock/MockWebServer) compatible with the project's HTTP stack. Never include fake server libraries or fixtures in production artifacts.

## 12. Security Testing: Exceptions, Logs, and JSON Serialization

Do not rely on a DTO's `toString()` to display credentials. Check in a unit test:

```java
PaymentSettings settings = adapter.readRequired();
String marker = "FAKE_ONLY_NOT_A_REAL_API_KEY";

assertFalse(settings.toString().contains(marker));
```

However, this assertion is **not enough**: Jackson serializes records via accessors and can still output `partnerApiKey`. To avoid leaking secrets via REST responses, keep secret DTOs package-private/internal and never return them from controllers; if a public DTO is needed, create a **separate type without secret fields**. A test can verify the serialized public DTO does not contain the marker.

Example checking the public type:

```java
record PublicPaymentConfig(String partnerBaseUrl, int maxAttempts) {}

PublicPaymentConfig publicView = new PublicPaymentConfig(
    settings.partnerBaseUrl().toString(), settings.maxAttempts()
);
String publicJson = new ObjectMapper().writeValueAsString(publicView);

assertFalse(publicJson.contains(marker));
assertFalse(publicJson.contains("partnerApiKey"));
```

This is also a **snippet inside a test method** using imports/Jackson as above.

**Log safety** must be tested at the actual logging sink, not just by inspecting `toString()`: using a test log appender, trigger a success/error path containing the fake marker and assert logs/traces do not contain the marker. Do not log raw `VaultResponse` when debugging `404`, because on the same code path for a successful call it could contain real secrets. HTTP client tracing configuration must disable capturing the `X-Vault-Token` header and request/response bodies of endpoints carrying secrets.

### Preventing tests from accidentally connecting to production Vault

| Defense Layer | How to Apply |
|---|---|
| Do not read `VAULT_ADDR` from environment in unit tests | Inject mock `VaultOperations` or fixed stub URL |
| Do not read real `VAULT_TOKEN` | Use an invalid fake token or no token |
| Separate test profile | `@ActiveProfiles("test")`, properties containing only safe fixtures |
| Block external network for pure mapper tests | Run tests in a CI container/network sandbox if needed |
| Credential scanner | Check fixtures, source, test reports, and artifacts |
| Cleanup | If integration tests create secrets/tokens/leases in a Vault lab, revoke/clean up afterward |

Do not use `@SpringBootTest` by default to test pure mappers if it automatically starts the full Vault connection/config import; larger tests more easily acquire accidental environment dependencies. Only create a Spring context when you genuinely need to verify wiring/configuration.

## 13. Minimum Test Matrix for a Project Team

| Component | Positive Path | Negative Path | Security Scenarios |
|---|---|---|---|
| KV v1 | Map `data.partner_api_key` | Missing key / wrong type | Do not log secrets |
| KV v2 | Map `data.data` + `metadata.version` | Missing nested data, soft delete/destroyed | Do not read `metadata` path by mistake |
| Database dynamic | Map username/password + `lease_id`/TTL | Missing lease, expired, wrong parser unit | Redact password and lease metadata |
| Transit encrypt | Map `ciphertext`/`key_version` | Blank/malformed ciphertext | Do not log plaintext/ciphertext |
| Transit decrypt | Map fake response at contract layer only | Invalid Base64, missing context | Do not expose plaintext |
| PKI | Map certificate/serial fields | Missing certificate, wrong field type | Do not commit private keys |
| Auth | Map `auth.client_token` | Missing auth or invalid TTL | Do not log tokens |
| Wrapping | Map `wrap_info.token`/TTL | Wrong `creation_path`, missing wrap info | Do not unwrap against real server in unit tests |
| HTTP contract | GET exact `/secret/data/...` | `403`, `404`, `429`, `5xx` | Stub localhost, never call production endpoints |
| DTO/API | Valid DTO per validation rules | Missing values / invalid range | Public responses contain no credentials |

### Recommended rollout order

1. **Pure schema/mapper tests** running in milliseconds, no Docker and no network needed.
2. **Mockito adapter tests** verifying Vault paths, typed results, and errors.
3. **HTTP stub contract tests** confirming methods/paths/statuses/deserialization.
4. **Vault dev/Testcontainers integration tests** running in a separate suite to test auth, ACLs, KV versioning, Transit, and leases; all using synthetic secrets provisioned by the test.
5. **Security scan + CI reporting** before merge, while avoiding printing raw fixtures that could hold real secrets in reports.

You do not need to run a Vault integration test just to catch a `data.data` bug. Conversely, do not conclude "ACLs work" simply because Mockito returned `403`.

## 14. Step-by-Step Lab

**Context:** a team receives a Spring Vault module with an adapter reading `secret/data/apps/payments`, but the CI environment is not allowed to reach staging Vault and has no token to use.

1. Build `PaymentSettings` and `PaymentSettingsAdapter` as in section 6 with `VaultOperations` injection.
2. Add the happy-path test `readsKvV2DataAndMetadataCorrectly()` using `FAKE_ONLY_NOT_A_REAL_API_KEY`.
3. Change the fixture to KV v1 format while keeping the KV v2 adapter; verify the test reports an invalid schema instead of mapping `null`.
4. Create tests for missing `data`, `max_attempts` as a String, `destroyed=true`, and non-empty `deletion_time`. Each test must verify the error message contains no credentials.
5. Use Jackson JSON tests to check `/data/data/partner_api_key` and `/data/metadata/version`.
6. Add a dynamic Database fixture and verify the lease is read from the outer envelope and TTL converts properly from seconds to `Duration`.
7. Add **non-usable fake** Transit/PKI fixtures to verify field names; do not run decrypt or X.509 parsing on those dummy strings.
8. Verify `toString()` and public response DTOs contain no secret marker; if a test logger appender is available, assert logs contain no marker.
9. Run the entire unit test suite with **no `VAULT_ADDR` or `VAULT_TOKEN` set** and no network connection.
10. Only afterward, build an independent Vault dev suite for ACLs and server behaviors that cannot be mocked.

When done properly, the test suite **reproduces every mapping error while remaining independent of real credentials**, with a clear boundary between fast tests and integration tests.

## 15. Common Testing Mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Copying real JSON responses into fixtures | May contain passwords, tokens, certs/private keys | Construct synthetic data from the schema and perform redaction review |
| Mocking only the final DTO | Misses envelope/nested data bugs | Mock `VaultResponse` or use JSON contract tests |
| Making `getData()` return the entire JSON envelope | Wrong boundary for the Spring Vault response object | Stub only the `data` portion matching Spring Vault's type |
| Testing KV v2 with `/secret/apps/...` | Wrong HTTP path for KV v2 | Use `/secret/data/apps/...` |
| Using `JsonNode.asInt()` without type checking | String `"3"` can be coerced to `3` | Assert number type first |
| Treating `null` as an optional missing secret without error | Production service may start with missing config | Validate required fields, fail closed |
| Asserting only redacted `toString()` | JSON serializer may still output secrets | Create a separate public DTO and test serialization |
| Using fake ciphertext for `Transit decrypt` | Ciphertext was not generated by Vault so it cannot be decrypted | Test mapping only; run crypto tests against a Vault lab |
| Using fake PEM text to test X.509 parsing | Plain text is not a certificate | Generate valid test certificates in an isolated environment |
| Using `MockRestServiceServer` and claiming ACLs are tested | Stubs have no knowledge of policies | Verify ACLs with a real test Vault |
| Running `@SpringBootTest` that accidentally imports real `vault://` | Tests may call staging or fail due to missing token | Use an isolated test profile and mock/stub config |
| Failed tests printing raw Vault responses to logs | Fixtures leak easily if ever replaced with real data | Disable body logging and verify with log assertions |

## 16. Self-Check Questions

1. Why can KV v2 mapper tests run completely offline without `VAULT_TOKEN`?
2. In KV v2 HTTP JSON, is `partner_api_key` at `/data/partner_api_key` or `/data/data/partner_api_key`?
3. Does `VaultResponse.getData()` return the full HTTP JSON envelope or the `data` portion of the envelope?
4. Why do tests with fake data still catch type mismatches, missing fields, or missed metadata versions?
5. Does a `record` with a redacted `toString()` guarantee Jackson will not serialize `apiKey`?
6. Why must a dynamic Database response be checked for both `lease_id` and `lease_duration`, unlike KV v2?
7. Why can you not test Transit decrypt with a string starting with `vault:v1:` that you made up?
8. Does a Mockito unit test returning `403` prove that a Vault policy on the server blocked the request?
9. When running HTTP stub contract tests, how do you ensure the client does not point to production Vault?
10. If you need to test a certificate with a specific `notAfter`, do you choose fake PEM text or an actual test certificate generated in an isolated environment?
11. Why do tests need cases for KV v2 `metadata.destroyed=true` or non-empty `deletion_time`?
12. When fixtures appear in CI reports or logs, how do you ensure real staging secrets were not accidentally included?

**Takeaway:** Spring Vault mapping tests are best built on **structurally accurate synthetic fixtures**, strict validation in the mapper, and fully offline **Mockito/Jackson** tests. Vault server behaviors such as ACLs, lease renewal, Transit cryptography, and PKI require **dedicated isolated integration tests**, never "proven" by stubs.

## Official Documentation

- [Spring Vault — VaultTemplate / VaultOperations](https://docs.spring.io/spring-vault/reference/vault/core.html)
- [Spring Vault — VaultResponse Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponse.html)
- [Spring Vault — VaultResponseSupport Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultResponseSupport.html)
- [Spring Vault — VaultVersionedKeyValueOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultVersionedKeyValueOperations.html)
- [Spring Vault — KV and Transit secrets engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html)
- [HashiCorp Vault — KV v2 API response schema](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Database secrets engine API](https://developer.hashicorp.com/vault/api-docs/secret/databases)
- [HashiCorp Vault — Transit API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
- [HashiCorp Vault — PKI API](https://developer.hashicorp.com/vault/api-docs/secret/pki)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Mockito — Documentation](https://site.mockito.org/)
- [Jackson — JsonNode API](https://fasterxml.github.io/jackson-databind/javadoc/2.17/com/fasterxml/jackson/databind/JsonNode.html)
