# Building a Secret Access Service with DTOs and an Error Contract

A Java application using **Spring Vault** typically reads secrets from **HashiCorp Vault** to connect to databases, call internal APIs, or build security configuration. Calling `VaultTemplate` successfully is only the first step: the application must also validate the schema, construct an **internal DTO**, classify permission/configuration/infrastructure errors, define a consistent **HTTP error contract**, and ensure sensitive data is never leaked.

This integrated practice in the `SPRING_VAULT` module builds a **KV v2** reading service via `VaultOperations`, with three verification goals: valid data is mapped accurately; errors are handled with stable codes; and secret values **do not appear in API responses, logs, or error messages**. These principles extend to Transit, PKI, and leased credentials, though you must not apply the same retry or TTL rules across every backend.

## 1. Problem Statement and Acceptance Criteria

Assume `order-api` needs to read database configuration from KV v2: mount `config`, path `app/runtime`, four fields `db-host`, `db-port`, `db-username`, and `db-password`. The application authenticates to Vault with a workload identity granted read access to that exact path; never use a root token.

Requirements:

1. `DbSecrets.read()` returns an **internal `DbConnectionSecret`** after validating all fields and ensuring the port is within `[1, 65535]`.
2. The adapter only calls `opsForKeyValue("config", KV_2).get("app/runtime")`; do not repeat `/data/` in the typed API.
3. Missing secret, missing field, HTTP 403, or network errors are classified distinctly; do not turn every exception into "secret not found."
4. The demo controller returns only `{"status":"ready"}`; **never output credentials**.
5. Error HTTP responses return controlled `code`, `message`, and `requestId` fields without tokens, Vault paths, exception messages, or raw bodies.
6. Include unit tests, API contract tests with MockMvc, and tests against a real Vault instance, including an unauthorized token case.

```mermaid
flowchart LR
    A["Authorized caller"] --> C["SecretCheckController"]
    C --> S["DbSecrets interface"]
    S --> I["VaultDbSecrets adapter"]
    I --> V["VaultTemplate / VaultOperations"]
    V --> KV[("Vault KV v2")]
    I --> DTO["Internal DbConnectionSecret DTO"]
    S -.->|"Classified failure"| EH["ControllerAdvice"]
    EH --> ER["Public ApiError DTO"]
    C --> OK["SecretCheckDto: ready"]
```

**Critical separation:** A DTO containing a password may only enter internal components that require it; a public DTO is an **allowlist of fields**. An immutable DTO or `record` is not automatically safe to return over HTTP.

## 2. Preparing KV v2 and Access Permissions

Bash examples for an isolated lab Vault, with provisioning permissions granted by a test administrator. All credentials in this document are dummy data:

```bash
# Enable KV v2 if the mount does not already exist.
vault secrets enable -path=config -version=2 kv

vault kv put -mount=config app/runtime \
  db-host=db.test.internal db-port=5432 \
  db-username=demo_order db-password=example-only

# Verify read using the provisioning account in the lab environment.
vault kv get -mount=config app/runtime
```

For KV v2, do not confuse the three path forms:

| Component | Example |
| --- | --- |
| Vault CLI | `vault kv get -mount=config app/runtime` |
| HTTP API | `GET /v1/config/data/app/runtime` |
| Policy HCL | `path "config/data/app/runtime"` |
| Spring Vault typed API | `opsForKeyValue("config", KV_2).get("app/runtime")` |

Policy allowing the workload only to read the secret:

```hcl
path "config/data/app/runtime" {
  capabilities = ["read"]
}
```

Attach this policy to a **Kubernetes auth/AppRole** role or an appropriate workload authentication method; do not use a root token in `order-api`. With Vault Enterprise namespaces, the policy, auth mount, and request must all reside in the **correct namespace**. Namespace, mount, and token are independent dimensions: identical paths in two namespaces do not necessarily point to the same secret.

An illustrative Spring Cloud Vault configuration for Kubernetes, when the application uses the corresponding starter and auto-configuration:

```yaml
spring:
  cloud:
    vault:
      uri: ${VAULT_ADDR}
      authentication: KUBERNETES
      kubernetes:
        role: order-api
        kubernetes-path: kubernetes
```

The configuration above illustrates the **authentication mechanism**; it omits trust stores, token reviewer/JWT audience, role bindings, and network policies. When configuring `VaultTemplate` manually, use an appropriate `ClientAuthentication` and `SessionManager`; never commit tokens into `application.yml`. Avoid enabling raw HTTP client request/response logging.

## 3. Designing Three DTOs and Internal Error Codes

The service needs three distinct data layers:

| Type | Contains secrets? | Intended consumer |
| --- | --- | --- |
| `DbConnectionSecret` | Yes (`password`, possibly `username`) | **Internal** database adapter/configuration. |
| `SecretCheckDto` | No | Successful HTTP response, status confirmation only. |
| `ApiError` | No | Failed HTTP response under a stable contract. |

Java 17 example, placing each public type in its corresponding Java file:

```java
public record DbConnectionSecret(
        String host, int port, String username, String password) {
    @Override
    public String toString() {
        return "DbConnectionSecret[REDACTED]";
    }
}

public record SecretCheckDto(String status) {}

public record ApiError(String code, String message, String requestId) {}
```

A default record prints all components in `toString()`, so overriding it reduces accidental debug leakage. **However, Jackson can still serialize `password` if a controller returns this record**; a redacted `toString()` is not a security boundary. Do not use `DbConnectionSecret` as a REST DTO, log argument, MDC value, or metric label. `String` instances can also remain in the heap until GC, so limit where and how long secrets are held.

Design an internal enum and exception **without a raw cause** so the API layer cannot accidentally serialize a Vault exception:

```java
public enum SecretFailure {
    SECRET_MISSING,
    SECRET_INVALID,
    VAULT_PERMISSION_FAILURE,
    VAULT_CONTRACT_FAILURE,
    VAULT_UNAVAILABLE
}

public final class SecretAccessException extends RuntimeException {
    private final SecretFailure failure;

    public SecretAccessException(SecretFailure failure) {
        super(failure.name());
        this.failure = failure;
    }

    public SecretFailure failure() {
        return failure;
    }
}

public interface DbSecrets {
    DbConnectionSecret read();
}
```

`failure` is an internal operational code; these codes **do not need to be exposed verbatim** to HTTP callers. If your organization has a dedicated secure exception tracking pipeline, you can retain the cause in a vetted trusted channel; this example prioritizes preventing leaks when frameworks auto-log or serialize exceptions.

## 4. Error Contract Table: Internal vs Public HTTP

| Internal error | Scenario | Suggested public HTTP | Behavior |
| --- | --- | --- | --- |
| `SECRET_MISSING` | `get()` returns no secret/response | `500 INTERNAL_CONFIGURATION_ERROR` | Fix provisioning/data. |
| `SECRET_INVALID` | Missing field, invalid port, wrong data type | `500 INTERNAL_CONFIGURATION_ERROR` | Fail fast; never use malformed DTO. |
| `VAULT_PERMISSION_FAILURE` | Workload token lacks permission (401/403 from Vault) | `500 INTERNAL_CONFIGURATION_ERROR` | Fix ACL/auth; never auto-escalate privileges. |
| `VAULT_CONTRACT_FAILURE` | Wrong path/mount/API, other 400/404 requests | `500 INTERNAL_CONFIGURATION_ERROR` | Check configuration and API version. |
| `VAULT_UNAVAILABLE` | Timeout, 429 quota, upstream 5xx | `503 DEPENDENCY_UNAVAILABLE` | Bounded retry for reads if deadline allows. |

This is **one sample contract choice**: you may adjust public statuses to fit your real API, while keeping consistency and avoiding secret leaks. Do not forward a **Vault ACL** HTTP `403` as an HTTP 403 to the caller as if the caller's principal were forbidden; those are two separate authorization layers.

Example error response for clients:

```json
{
  "code": "DEPENDENCY_UNAVAILABLE",
  "message": "Unable to complete the operation right now",
  "requestId": "e8826337-a6e2-489e-b4b7-1d5ff3b5e744"
}
```

Never place `ex.getMessage()`, `X-Vault-Token`, `VaultResponse.getData()`, or tenant-bearing paths into `ApiError`. `requestId` must be generated by the server/gateway and must not contain user values or tokens.

## 5. Vault Access Adapter and DTO Mapping

`VaultDbSecrets` is the **sole adapter** responsible for Vault KV, restricting logs to fixed event codes and scope aliases:

```java
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

@Service
public final class VaultDbSecrets implements DbSecrets {

    private static final Logger log =
            LoggerFactory.getLogger(VaultDbSecrets.class);
    private static final String SCOPE = "orders-config";
    private final VaultOperations vault;

    public VaultDbSecrets(VaultOperations vault) {
        this.vault = vault;
    }

    @Override
    public DbConnectionSecret read() {
        VaultResponse response;
        try {
            response = vault.opsForKeyValue("config", KeyValueBackend.KV_2)
                    .get("app/runtime");
        } catch (RuntimeException ex) {
            // Translate only Vault/HTTP errors; do not swallow programming bugs.
            if (!(ex instanceof VaultException)
                    && !(ex instanceof RestClientException)) {
                throw ex;
            }
            SecretFailure kind = classifyVaultFailure(ex);
            log.warn("event=vault_read_failed scope={} kind={}",
                    SCOPE, kind.name());
            throw new SecretAccessException(kind);
        }

        if (response == null || response.getData() == null) {
            return fail(SecretFailure.SECRET_MISSING);
        }

        try {
            Map<String, Object> data = response.getData();
            String host = require(data, "db-host");
            String username = require(data, "db-username");
            String password = require(data, "db-password");
            int port = Integer.parseInt(require(data, "db-port"));
            if (port < 1 || port > 65535) {
                return fail(SecretFailure.SECRET_INVALID);
            }

            log.info("event=vault_read_ok scope={}", SCOPE);
            return new DbConnectionSecret(host, port, username, password);
        } catch (IllegalArgumentException ex) {
            // Never log ex.getMessage() or field values.
            return fail(SecretFailure.SECRET_INVALID);
        }
    }

    private static String require(Map<String, Object> data, String key) {
        Object value = data.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException("Invalid secret field");
        }
        return text;
    }

    private static SecretFailure classifyVaultFailure(Throwable error) {
        for (Throwable cause = error; cause != null;
                cause = cause.getCause()) {
            if (cause instanceof RestClientResponseException http) {
                int status = http.getStatusCode().value();
                if (status == 401 || status == 403) {
                    return SecretFailure.VAULT_PERMISSION_FAILURE;
                }
                if (status == 400 || status == 404) {
                    return SecretFailure.VAULT_CONTRACT_FAILURE;
                }
                if (status == 429 || status >= 500) {
                    return SecretFailure.VAULT_UNAVAILABLE;
                }
                return SecretFailure.VAULT_CONTRACT_FAILURE;
            }
        }
        return SecretFailure.VAULT_UNAVAILABLE;
    }

    private static <T> T fail(SecretFailure kind) {
        log.warn("event=vault_data_rejected scope={} kind={}",
                SCOPE, kind.name());
        throw new SecretAccessException(kind);
    }
}
```

The implementation explicitly handles these steps:

1. Reuses `VaultOperations` long-term; does not recreate the client or re-login on each call.
2. Typed KV v2 handles the `/data/` prefix automatically; `"app/runtime"` is the relative key path.
3. `null` responses are distinguished from a Map with an invalid schema.
4. Parses `db-port` from a string: the provisioning data in the example was written via the Vault CLI. If another schema provides port as a `Number`, support that type explicitly in the parser.
5. Catches `RuntimeException` only around the **Vault call** and matches `VaultException`/`RestClientException`; unrelated Java bugs are not turned into "Vault unavailable."
6. `classifyVaultFailure` walks the cause chain because Spring Vault/HTTP client versions wrap exceptions differently; do not rely on substring matching in exception messages.
7. Every log line records only `event`, `scope`, and `kind`; never prints `VaultResponse`, request headers, tokens, or passwords.

**Example limitation:** if Spring Vault converts an HTTP exception without preserving the status code in the cause chain, some failures will be classified as `VAULT_UNAVAILABLE`. Inspect real exceptions thrown by your library version and adjust the adapter accordingly. Do not treat `assertThrows(Exception.class)` as proof of accurate classification.

## 6. Controller Uses the Service Only Without Exposing Secrets

The demo controller returns `SecretCheckDto`, **with no method returning `DbConnectionSecret`**:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class SecretCheckController {

    private final DbSecrets dbSecrets;

    public SecretCheckController(DbSecrets dbSecrets) {
        this.dbSecrets = dbSecrets;
    }

    @GetMapping("/internal/secret-check")
    public SecretCheckDto check() {
        dbSecrets.read(); // Do not log or serialize the sensitive DTO.
        return new SecretCheckDto("ready");
    }
}
```

This is an internal demo endpoint to verify the contract; protect it with Spring Security and network ACLs if deployed. Do not call Vault directly on every liveness/readiness probe in production: multiple pods could generate a spike in load and continuously restart when Vault has a transient issue. In real business logic, pass the DTO to the internal DB connection adapter with credential/rotation lifecycle management and never emit it over HTTP.

If a controller accepts `namespace`, `mount`, or `path` from a caller, **enforce an allowlist and authorization**; never concatenate arbitrary client inputs to query Vault using `order-api`'s token.

## 7. `@RestControllerAdvice`: Centralizing API Error Handling

```java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class SecretApiErrorAdvice {

    @ExceptionHandler(SecretAccessException.class)
    public ResponseEntity<ApiError> onSecretFailure(
            SecretAccessException exception) {

        boolean temporary =
                exception.failure() == SecretFailure.VAULT_UNAVAILABLE;

        HttpStatus httpStatus = temporary
                ? HttpStatus.SERVICE_UNAVAILABLE
                : HttpStatus.INTERNAL_SERVER_ERROR;
        String publicCode = temporary
                ? "DEPENDENCY_UNAVAILABLE"
                : "INTERNAL_CONFIGURATION_ERROR";

        return ResponseEntity.status(httpStatus).body(
                new ApiError(
                        publicCode,
                        "Unable to complete the operation right now",
                        UUID.randomUUID().toString()));
    }
}
```

Never forward raw error bodies from Vault to the client. Even if a `VaultException` message contains a path, SecretID, or token, the API layer sees only `SecretAccessException` with a non-sensitive code.

In systems with distributed tracing, use a **validated correlation ID** from middleware rather than generating new UUIDs at multiple layers; validate the length/characters of client-supplied IDs and never use a token as a request ID. Include a fallback handler for other exceptions, disable default stack traces in REST error responses, and ensure caller authentication/authorization errors are handled independently by Spring Security.

## 8. Unit Testing DTOs with Mockito and a Canary

The test suite creates a **dummy** password with a marker `CANARY-...`. Use JUnit 5 and Spring Boot Test's `OutputCaptureExtension` to verify that the application **still logs safe events** while never logging the password.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@ExtendWith(OutputCaptureExtension.class)
class VaultDbSecretsTest {

    private static final String CANARY = "CANARY-PASSWORD-DO-NOT-LOG";

    @Test
    void validKvMapsToDtoWithoutLeaking(CapturedOutput output) {
        VaultOperations vault = mock(VaultOperations.class);
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        VaultResponse response = mock(VaultResponse.class);

        when(vault.opsForKeyValue("config", KeyValueBackend.KV_2))
                .thenReturn(kv);
        when(kv.get("app/runtime")).thenReturn(response);
        when(response.getData()).thenReturn(Map.of(
                "db-host", "db.test.internal",
                "db-port", "5432",
                "db-username", "demo",
                "db-password", CANARY));

        DbConnectionSecret result = new VaultDbSecrets(vault).read();

        assertEquals("db.test.internal", result.host());
        assertEquals(5432, result.port());
        assertEquals(CANARY, result.password());
        assertFalse(result.toString().contains(CANARY));
        assertTrue(output.getAll().contains("event=vault_read_ok"));
        assertFalse(output.getAll().contains(CANARY));
        verify(kv).get("app/runtime");
    }

    @Test
    void invalidPortBecomesSafeError(CapturedOutput output) {
        VaultOperations vault = mock(VaultOperations.class);
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        VaultResponse response = mock(VaultResponse.class);

        when(vault.opsForKeyValue("config", KeyValueBackend.KV_2))
                .thenReturn(kv);
        when(kv.get("app/runtime")).thenReturn(response);
        when(response.getData()).thenReturn(Map.of(
                "db-host", "db.test.internal",
                "db-port", "99999",
                "db-username", "demo",
                "db-password", CANARY));

        SecretAccessException error = assertThrows(
                SecretAccessException.class,
                () -> new VaultDbSecrets(vault).read());

        assertEquals(SecretFailure.SECRET_INVALID, error.failure());
        assertNull(error.getCause());
        assertTrue(output.getAll().contains("event=vault_data_rejected"));
        assertFalse(output.getAll().contains(CANARY));
    }
}
```

Do not assert only `assertFalse(log.contains(CANARY))`: if the read branch never ran or the logger was disabled, the test would pass falsely. You need a **positive control** such as `verify(kv).get(...)` and `event=vault_read_ok`. With custom JSON/Logback logging, verify the serialized formatted message, throwable, and MDC, not just stdout.

## 9. Testing the HTTP Contract with MockMvc

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class SecretApiContractTest {

    @Test
    void successDoesNotReturnPassword() throws Exception {
        DbSecrets secrets = mock(DbSecrets.class);
        when(secrets.read()).thenReturn(
                new DbConnectionSecret("db.test", 5432, "demo",
                        "CANARY-PASSWORD-API-TEST"));

        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(new SecretCheckController(secrets))
                .setControllerAdvice(new SecretApiErrorAdvice())
                .build();

        String body = mvc.perform(get("/internal/secret-check"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("ready"))
                .andReturn().getResponse().getContentAsString();

        assertFalse(body.contains("CANARY-PASSWORD-API-TEST"));
        assertFalse(body.contains("db.test"));
        verify(secrets).read();
    }

    @Test
    void dependencyFailureHasStableErrorContract() throws Exception {
        DbSecrets secrets = mock(DbSecrets.class);
        when(secrets.read()).thenThrow(
                new SecretAccessException(SecretFailure.VAULT_UNAVAILABLE));

        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(new SecretCheckController(secrets))
                .setControllerAdvice(new SecretApiErrorAdvice())
                .build();

        String body = mvc.perform(get("/internal/secret-check"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.code")
                        .value("DEPENDENCY_UNAVAILABLE"))
                .andExpect(jsonPath("$.requestId").isNotEmpty())
                .andReturn().getResponse().getContentAsString();

        assertFalse(body.contains("X-Vault-Token"));
        assertFalse(body.contains("config/data/app/runtime"));
        assertFalse(body.contains("VaultException"));
    }
}
```

Add tests verifying that `SECRET_MISSING` and `SECRET_INVALID` return HTTP 500 with `INTERNAL_CONFIGURATION_ERROR` and only the allowed fields. `MockMvcBuilders.standaloneSetup` **does not enable Spring Security automatically**, so add a separate test with the real filter chain to confirm internal endpoints reject unauthorized callers.

## 10. Integration Testing Against a Real Test Vault

Mocked unit tests cannot verify that `VaultTemplate`, TLS, authentication, or real policies work. Set up a dev/Testcontainers Vault or an isolated test cluster with two identities:

- **Reader:** has `read` policy on `config/data/app/runtime`.
- **Denied:** lacks `read` permission on that path, but still authenticates successfully.

Do not use a root token to run the 403 case. Steps: provision KV, run reader successfully, modify fields to test validation, run denied, test wrong path/mount, simulate timeout then recover and re-run the positive control. Never put real tokens or passwords into logs or CI output.

| Test | Action | Expected outcome |
| --- | --- | --- |
| I01 | Reader reads valid-schema KV | Correct DTO, no secrets in application logs. |
| I02 | KV does not exist | `SECRET_MISSING` or verified library contract failure. |
| I03 | Missing password | `SECRET_INVALID`; no DTO created. |
| I04 | Port `0`, `65536`, non-numeric | `SECRET_INVALID`. |
| I05 | Denied identity calls valid path | Rejected by ACL, not due to network error. |
| I06 | Wrong KV v1/v2 or mount | Does not fall back to another mount. |
| I07 | Vault returns 429/5xx or times out | Dependency error; bounded read retry if implemented. |
| I08 | Token expired/renewal fails | Distinguishes session lifecycle from missing KV data. |
| I09 | API success | Only `status`; no `password`. |
| I10 | API failure | Only approved `code`, `message`, `requestId`. |
| I11 | Logs and CI output | No raw canary, Base64, or raw body. |
| I12 | Multiple namespaces/identities | No mixing of tokens, caches, or DTOs across boundaries. |

**Common mistake:** negative tests pass simply because *some* exception was thrown. If the request never reached Vault due to DNS/TLS failure, you cannot conclude that the ACL denied it. Every negative case needs a **positive control** proving the target endpoint, client, and test identity are operational.

## 11. Handling Retries, Rotation, and Other Secrets Engines

For **KV read** operations, bounded retries are reasonable on network/5xx/429 failures with exponential backoff + jitter, per-request timeouts, and an overall deadline. For `400`, `403`, missing fields, or wrong paths, infinite retries only amplify load without fixing configuration. A `429` from `/sys/health` indicates a standby node by default, so do not apply quota rules uniformly across all endpoints.

The service in this exercise **does not automatically cache or rotate credentials**. If the database password changes, objects already handed to a connection pool may still hold the old value; you need a pool refresh mechanism and safe rotation rollout. If moving to **dynamic database credentials**, manage `lease_id`, TTL, and renew/revoke properly; a DTO must never be used beyond the credential's validity.

Extensions by backend:

| Backend | Internal data model | Specific considerations |
| --- | --- | --- |
| KV v2 | Validated DTO | `/data/` path, version, deleted/destroyed status, read permission. |
| Transit | Ciphertext/Base64 input | `context`, derived key, never log plaintext; do not blindly retry wrong-key errors. |
| PKI | Certificate/key material DTO | `notAfter`, private key, role policy, TLS reload and renewal. |
| Database dynamic secrets | Credential + lease metadata | Lease TTL, revoke, consumer update. |
| Response wrapping | One-time wrapped response | `unwrap` consumes the token; a timeout does not mean it is safe to retry. |

Do not extend the adapter by accepting `mount`, `namespace`, or `path` from an HTTP client and querying Vault with a broad-privilege token. Instead, map **one authorized business operation -> one fixed Vault scope**.

## 12. Observability and Data Protection

A reasonable internal event:

```text
event=vault_read_failed
scope=orders-config
kind=VAULT_PERMISSION_FAILURE
operation=kv_v2_read
duration_ms=42
request_id=req-generated-42
```

These values are controlled metadata and contain neither `ex.getMessage()` nor responses. With structured logging/APM, inspect both MDC and span attributes. Never place passwords, `X-Vault-Token`, SecretIDs, ciphertext, `VaultResponse`, leased credentials, or PII-bearing paths in logs or metrics.

Apply defense in depth: workload auth + least-privilege Vault ACLs, HTTPS/TLS with CA verification, Spring Security on endpoints, non-serializable internal DTOs, allowlisted HTTP error schemas, bounded timeouts/retries, and controlled log retention and access paths. Also check Actuator endpoints and tracing proxies, as leaks can occur outside the service logger.

## 13. Completion Checklist

- [ ] Mount/namespace/auth role/policy provisioned properly; workload can read while an unauthorized test token is rejected.
- [ ] Adapter uses typed KV v2 and returns a DTO after field/port validation; never passes raw Maps to controllers.
- [ ] Credential DTO is strictly internal, `toString` is redacted, and APIs never serialize it.
- [ ] HTTP error contract has stable `code/message/requestId`, with no Vault payload or stack traces.
- [ ] Distinguishes missing/invalid data, Vault permission failure, and transient failures; never auto-escalates privileges or tries alternate paths.
- [ ] JUnit/Mockito/MockMvc and integration tests have positive controls; canaries never appear in logs or responses.
- [ ] Token/lease lifecycle, ACLs, TTL, rotation, and readiness are reviewed before production use.

**Review questions:** Why must a password-bearing DTO never be returned over HTTP even when `toString` is redacted? How do CLI paths, API paths, and Spring Vault typed paths differ for KV v2? Why does a Vault HTTP 403 not necessarily map to a caller HTTP 403? How should the service handle `read()` returning null, a missing `db-password`, or a timeout? When Vault permissions are revoked, do caches or connection pools holding the old secret update automatically?

**Passing criteria:** you can design a KV access service with a safe internal DTO, map failures into an HTTP contract, test with dummy data, and verify **zero secret leakage** on both success and failure paths.

## References

- Spring Vault — [VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html), [KV Secrets](https://docs.spring.io/spring-vault/reference/vault/vault-key-value.html), and [Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- HashiCorp Vault — [KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2), [Policies](https://developer.hashicorp.com/vault/docs/concepts/policies).
- Spring Framework — [MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html) and [Exception Handling](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-exceptionhandler.html).
- Spring Boot — [OutputCaptureExtension](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/system/OutputCaptureExtension.html).
