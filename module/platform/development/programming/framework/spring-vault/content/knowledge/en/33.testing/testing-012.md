# Testing That Logs and Error Messages Contain No Sensitive Values

Java applications using **Spring Vault** access **HashiCorp Vault** via `VaultTemplate` to read KV secrets, authenticate as workloads, call Transit, issue PKI certificates, and manage tokens/leases. Even when Vault uses TLS and ACLs, secrets can still leak through **application logs, stack traces, HTTP error responses, APM traces, proxies, or CI reports** if the application records full requests/responses on success or failure.

This lesson belongs to the **Testing** chapter of the `SPRING_VAULT` module. Its goal is to establish safe logging rules and **automated canary-based tests** proving sensitive data never appears in output while essential observability signals are still recorded.

## 1. Classifying Values That Must Never Be Logged

Fields named `password` are not the only secrets. In the Spring Vault ecosystem, secrets can appear in requests, headers, responses, DTOs, metadata, and exceptions.

| Source | Values to Protect | Common Leak Paths |
| --- | --- | --- |
| Kubernetes/AppRole auth | JWT, `secret_id`, `X-Vault-Token`, `VAULT_TOKEN`, `auth.client_token` | Logging login payloads, headers, session objects. |
| KV v1/v2 | Passwords, API keys, signing keys, connection strings | `log.info("{}", response.getData())`. |
| Database dynamic secrets | Issued username/password, lease metadata | Serializing `VaultResponse` or lease events. |
| Transit | Base64 plaintext, sensitive context, business ciphertext | HTTP DEBUG/TRACE and APM spans. |
| PKI | `private_key`, PEM keys, CSRs, certificate metadata | Logging raw `pki/issue` responses. |
| Response wrapping | `wrap_info.token`, wrapping token passed to `unwrap` | Logging single-use handoff tokens. |
| API/namespaces | Paths containing tenant IDs, internal mounts/roles, request bodies | Access logs, URLs, and dynamic metric labels. |
| Exceptions | Raw bodies, headers, messages, and cause chains | `log.error("Vault error", ex)`; returning `ex.getMessage()` in REST. |

Transit ciphertext or a public certificate does not carry the same sensitivity as a private key. Still, the **default rule** is not to log any content from Vault payloads unless explicitly classified and approved. In particular, never put real tokens into test fixtures, source code, or CI output.

An allowed observability event looks like:

```json
{
  "event": "vault_kv_read_failed",
  "scope_alias": "orders-config",
  "operation": "kv_v2_read",
  "outcome": "error",
  "error_family": "permission",
  "duration_ms": 43,
  "request_id": "req-test-42"
}
```

`scope_alias` is a fixed server-managed identifier; `request_id` must never come from tokens, SecretIDs, or unvalidated input. Never put raw Vault paths containing customer details into events.

## 2. Leak Model: Where Does Data Travel?

```mermaid
flowchart LR
    APP["Java Application"] --> VT["VaultTemplate / HTTP client"]
    VT <--> V[("Vault")]
    VT --> S["Business Service"]
    S --> API["REST response"]
    S -.-> L["Application log"]
    VT -.-> L
    VT -.-> A["APM / trace"]
    API -.-> P["Proxy / gateway"]
    L --> C["Collector / CI"]
```

Each layer maintains its own logs. A service unit test does not observe every `RestTemplate` interceptor, Reactor Netty wiretap, Spring Cloud Vault startup log, gateway access log, APM span, or Vault audit device.

Test **both directions**: secrets returned normally from Vault, and errors raised during authentication/reading/decryption/credential issuance. The success path is often overlooked because developers temporarily log whole responses while debugging.

## 3. Design Up Front: Allowlist Instead of Only Redaction

**Allowlist logging** constructs events solely from approved fields. Do not log entire `VaultResponse`/`Throwable` objects hoping a regex will strip every secret.

| Right Approach | What to Avoid |
| --- | --- |
| `log.warn("event=vault_read_failed scope=orders")` | `log.warn("vault: {}", response)` |
| Log `error_family=permission` and classified status | `log.error("failed", exception)` when cause may hold payloads. |
| Fixed API error codes, generic messages | Returning raw error bodies from Vault. |
| Metrics by operation and scope alias | Attaching tokens, raw paths, or tenant IDs as labels. |
| Synthetic canaries in test environments | Using real credentials hoping tests will not leak them. |

Examples of **unsafe** code:

```java
// Do not use:
log.debug("KV secrets: {}", vaultResponse.getData());
log.error("Vault read failed", originalException);
throw new ResponseStatusException(
        HttpStatus.SERVICE_UNAVAILABLE, originalException.getMessage());
```

A `Throwable` carries messages and a cause chain; an HTTP client exception can hold raw responses or URLs. Redacting only `"password"` is insufficient because secrets can appear in `client_token`, wrapping tokens, private keys, nested JSON, or Base64/URL-encoded forms.

Appender regex redaction can soften incidents, but **never replaces** avoiding sensitive log generation in the first place.

## 4. Spring Vault Service: Log Status, Never Log Secrets

Suppose a `VaultOperations` bean (usually `VaultTemplate`) is configured with TLS, namespace, workload authentication, and minimal Vault ACLs. The service reads KV v2 at mount `config`, key `app/runtime`, exposing only the hostname to internal logic.

```java
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Service
public final class SafeVaultConfigReader {

    private static final Logger log =
            LoggerFactory.getLogger(SafeVaultConfigReader.class);

    private final VaultOperations vault;

    public SafeVaultConfigReader(VaultOperations vault) {
        this.vault = vault;
    }

    public String readDbHost() {
        try {
            VaultResponse response = vault.opsForKeyValue(
                    "config", KeyValueBackend.KV_2).get("app/runtime");

            if (response == null || response.getData() == null) {
                log.warn("event=vault_kv_missing scope=orders-config");
                throw new SecretBackendUnavailableException();
            }

            Map<String, Object> data = response.getData();
            Object value = data.get("db-host");
            if (!(value instanceof String host) || host.isBlank()) {
                log.warn("event=vault_kv_invalid scope=orders-config");
                throw new SecretBackendUnavailableException();
            }

            log.info("event=vault_kv_read_ok scope=orders-config");
            return host; // Internal only; controller never returns this field to users.
        } catch (VaultException ex) {
            // Never log ex, ex.getMessage(), raw HTTP body, or tokens.
            log.warn("event=vault_kv_failed scope=orders-config");
            throw new SecretBackendUnavailableException();
        }
    }
}

final class SecretBackendUnavailableException extends RuntimeException {
    SecretBackendUnavailableException() {
        super("SECRET_BACKEND_UNAVAILABLE");
    }
}
```

The example **does not preserve `VaultException` as the cause** of the exception propagated toward API boundaries, because many logging systems automatically print causes when exceptions are caught upstream. In exchange, collect safe diagnostic metadata such as event codes, classified status, latency, and correlation IDs. Programming errors outside `VaultException` must be handled by a safe global error handler rather than swallowed or retried endlessly.

This example covers log hygiene and does not yet manage credential TTLs/leases. Never expose `VaultResponse` or passwords through API DTOs simply because the service avoided logging them.

## 5. Returning REST Errors Under a Stable Contract

With Spring MVC, return a body restricted to allowlisted fields (`code`, `message`, a controlled `requestId`); never include exceptions, stack traces, raw Vault paths, headers, or responses in JSON.

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class SafeVaultApiErrors {

    @ExceptionHandler(SecretBackendUnavailableException.class)
    ResponseEntity<Map<String, String>> unavailable() {
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
                .body(Map.of(
                    "code", "DEPENDENCY_UNAVAILABLE",
                    "message", "Unable to process request right now"));
    }
}

// Endpoint illustrating calling the reader and mapping errors.
@RestController
class SafeDemoController {
    private final SafeVaultConfigReader reader;

    SafeDemoController(SafeVaultConfigReader reader) {
        this.reader = reader;
    }

    @GetMapping("/internal/config-ready")
    Map<String, String> ready() {
        reader.readDbHost();
        return Map.of("status", "ready");
    }
}
```

Sample error response:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{"code":"DEPENDENCY_UNAVAILABLE",
 "message":"Unable to process request right now"}
```

This is not a readiness design to copy blindly into production: if a probe hits Vault too frequently, it can add unnecessary load. Real API HTTP status choices must follow business contracts; **not every Vault failure warrants `503`**. If the application throws other exceptions, use a catch-all error handler returning non-sensitive codes instead of a stack trace page.

## 6. Unit Tests: Using Canaries and Capturing Real Logs

Spring Boot Test's `OutputCaptureExtension` captures test output. Combine it with Mockito to mock `VaultOperations` and inject fake **canaries** into responses and exceptions. The test must prove **the safe event was logged** while **the canary never appeared**.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@ExtendWith(OutputCaptureExtension.class)
class VaultSensitiveLogTest {

    static final String FAKE_PASSWORD = "CANARY-PASSWORD-TEST-91";
    static final String FAKE_TOKEN = "CANARY-TOKEN-TEST-92";
    static final String FAKE_SECRET_ID = "CANARY-SECRET-ID-TEST-93";

    @Test
    void successDoesNotLogKvValues(CapturedOutput output) {
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        VaultResponse response = mock(VaultResponse.class);

        when(response.getData()).thenReturn(Map.of(
                "db-host", "db.test.internal",
                "db-password", FAKE_PASSWORD));
        when(kv.get("app/runtime")).thenReturn(response);

        assertEquals("db.test.internal", readerUsing(kv).readDbHost());
        assertTrue(output.getAll().contains("event=vault_kv_read_ok"));
        assertFalse(output.getAll().contains(FAKE_PASSWORD));
    }

    @Test
    void failureDoesNotLogExceptionValues(CapturedOutput output) {
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        when(kv.get("app/runtime")).thenThrow(new VaultException(
                "X-Vault-Token=" + FAKE_TOKEN
                + ", secret_id=" + FAKE_SECRET_ID));

        SecretBackendUnavailableException error = assertThrows(
                SecretBackendUnavailableException.class,
                () -> readerUsing(kv).readDbHost());

        assertEquals("SECRET_BACKEND_UNAVAILABLE", error.getMessage());
        assertNull(error.getCause());
        assertTrue(output.getAll().contains("event=vault_kv_failed"));
        assertFalse(output.getAll().contains(FAKE_TOKEN));
        assertFalse(output.getAll().contains(FAKE_SECRET_ID));
    }

    static SafeVaultConfigReader readerUsing(VaultKeyValueOperations kv) {
        VaultOperations vault = mock(VaultOperations.class);
        when(vault.opsForKeyValue("config", KeyValueBackend.KV_2))
                .thenReturn(kv);
        return new SafeVaultConfigReader(vault);
    }
}
```

These two tests verify the mocked code path; they **do not yet** verify logging from real HTTP clients, proxies, APMs, or Spring Cloud Vault. If tests use a logging backend that writes elsewhere than `CapturedOutput` observes, configure test logging appropriately. When testing exception throwable proxies, MDC, or JSON encoders, use a `Logback ListAppender` or inspect serialized events at the collector, not merely `getFormattedMessage()`.

## 7. Unit Testing HTTP Responses: `MockMvc` and Logs Simultaneously

Inject the same dummy canary into an exception, invoke the controller, and verify **both the HTTP body and log output**. Omitting secrets from the response is not enough if logs still leak them.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;

@ExtendWith(OutputCaptureExtension.class)
class VaultHttpErrorSafetyTest {

    @Test
    void apiAndLogsMustNotContainToken(CapturedOutput output)
            throws Exception {
        String canary = "CANARY-VAULT-TOKEN-TEST-94";

        VaultOperations vault = mock(VaultOperations.class);
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        when(vault.opsForKeyValue("config", KeyValueBackend.KV_2))
                .thenReturn(kv);
        when(kv.get("app/runtime")).thenThrow(
                new VaultException("X-Vault-Token=" + canary));

        SafeVaultConfigReader reader = new SafeVaultConfigReader(vault);
        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(new SafeDemoController(reader))
                .setControllerAdvice(new SafeVaultApiErrors())
                .build();

        String body = mvc.perform(get("/internal/config-ready"))
                .andExpect(status().isServiceUnavailable())
                .andReturn().getResponse().getContentAsString();

        assertTrue(body.contains("DEPENDENCY_UNAVAILABLE"));
        assertTrue(output.getAll().contains("event=vault_kv_failed"));
        assertFalse(body.contains(canary));
        assertFalse(output.getAll().contains(canary));
        assertFalse(body.contains("X-Vault-Token"));
    }
}
```

You can tighten assertions by parsing the JSON and **asserting the key set contains only `code` and `message`** rather than merely substring matching. Also check whether HTTP response headers carry sensitive details. The test canary is a dummy string; never use a real token to "test closer to production".

## 8. Success Paths That Require Dedicated Testing

Many systems test logs only when Vault calls fail and miss the success paths:

- **KV v2:** secrets containing passwords, API keys, connection strings; never log `getData()`, JSON, or `VaultResponse` objects.
- **AppRole/Kubernetes auth:** successful responses contain `.auth.client_token`; login payloads carry SecretIDs/JWTs; never print requests/responses.
- **Transit:** `plaintext` before Base64, sensitive `context`, returned ciphertext, and decrypt inputs; forbid payloads in HTTP traces.
- **PKI:** PEM `private_key`, CSR/certificate chains, or issued data; never serialize responses to loggers.
- **Database dynamic credentials:** never log username/password, even when recording lease/rotation events.
- **Response wrapping:** never print `.wrap_info.token` or tokens passed to `sys/wrapping/unwrap`; single-use tokens are still secrets.

Success-path tests must place canaries into the **exact returned data fields**, then inspect logger/HTTP instrumentation output rather than mocking only a secret-free exception.

## 9. Log Security Test Matrix

| Code | Scenario | Sink Inspected | PASS When |
| --- | --- | --- | --- |
| S01 | Successful KV returns fake `password` | Application logs | No canary present; success event logged. |
| S02 | Vault exception holds fake `X-Vault-Token` | App logs & serialized cause chain | Token not printed; safe error code logged. |
| S03 | `403` reading KV | REST body/headers | No path, token, or raw Vault body exposed. |
| S04 | AppRole login with SecretID | Client/auth logs | SecretID not printed. |
| S05 | Auth response carries `client_token` | Startup logs | Session token not logged. |
| S06 | Transit plaintext/ciphertext/context | Application/APM logs | Contains no business data. |
| S07 | PKI response holds private-key marker | Logs + CI artifacts | No PEM private key present. |
| S08 | Dynamic DB password | Leases/metrics | Non-sensitive state metadata only. |
| S09 | Wrapping token issued and unwrapped | Logs + error responses | Token not recorded. |
| S10 | Namespace/path holds fake tenant ID | Traces/metric labels | Sensitive IDs omitted from tags. |
| S11 | Vault `429`, `503`, timeout | Retry/error logs | No raw responses/headers logged. |
| S12 | JSON encoder with MDC/throwables | Log collector | Allowlisted fields only, no payloads. |
| S13 | Actuator `/env`, `/configprops` | Admin endpoints | No tokens/config secrets exposed. |
| S14 | Proxy or HTTP wire logging | Ingress/APM test backend | No bodies/auth headers logged. |
| S15 | Intentional JUnit failure | CI reports | No real credentials dumped into artifacts. |
| S16 | Multiple tenants/namespaces | Aggregated logs | No sensitive values mixed across scopes. |

**To prevent false positives**, each test needs: (1) the canary actually flowing through the code path; (2) a positive control event/status proving the branch executed; (3) checks at the final sink rather than just intermediate loggers; (4) clear separation between Vault-returned errors and test-environment DNS/TLS/timeout failures.

## 10. Spring Boot Configuration: Shrinking the Logging Surface

Baseline configuration should keep HTTP client/Vault logging at appropriate levels, suppress error messages/stack traces in responses, and restrict Actuator:

```yaml
logging:
  level:
    root: INFO
    org.springframework.vault: INFO
    org.springframework.web.client: INFO
    reactor.netty.http.client: INFO

server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    env:
      show-values: never
```

**This is not an absolute secret shield.** `INFO` can still print passwords if a service actively logs them. HTTP interceptors, `WebClient` filters, Reactor Netty wiretap, proxies, API gateways, agents, and APMs each have independent controls. Actuator requires Spring Security/network ACLs; `health`/`info` outputs must also be reviewed.

Inspect `logback-spring.xml`, JSON encoders, MDC, Spring Cloud Vault bootstrap, and real error serialization behavior. If DEBUG must be enabled for diagnostics, never enable raw bodies or token-bearing headers in environments holding real secrets.

## 11. Integration Testing with a Real Vault

Mockito proves service logic; **integration tests** verify real Spring Vault/HTTP logging paths. Use Vault dev/Testcontainers in an **isolated environment** with test-only tokens and canary data.

1. Provision test KV v2 with a dummy password and API key. Issue a least-privilege workload token.
2. Initialize `VaultTemplate` with the real HTTP client; read KV successfully and verify application logs contain no canary.
3. Trigger controlled failures: missing ACL, 404 path, invalid Transit ciphertext, wrong PKI role, revoked token, timeout.
4. Capture app stdout/stderr, encoder-processed logs, HTTP error bodies, and trace/proxy output if present.
5. Scan for the canary in raw, Base64, URL-encoded, and JSON-escaped forms, including inside stack traces and metadata.
6. Verify safe event codes, accurate HTTP statuses, and zero credentials in CI artifacts.

Dummy-value-only example:

```bash
# Assumes KV v2 mount "config-test" is enabled in lab Vault.
vault kv put -mount=config-test log-check \
  password=CANARY-DB-PASSWORD-ONLY-FOR-TEST \
  api-key=CANARY-API-KEY-ONLY-FOR-TEST

# Run only with a test token holding read permission.
vault kv get -mount=config-test log-check
```

The final command **prints the canary to the terminal**, suitable strictly for dummy fixtures; never substitute a real password for the canary. Avoid `set -x` or CI artifacts capturing raw stdout of secret-management commands.

`CapturedOutput` does not see gateway or APM logs. End-to-end tests must inspect test-sink outputs without copying production Vault requests into a new log system just for testing. **Vault audit logs** are a separate channel: Vault HMACs many fields depending on audit device configuration, yet you must check un-HMAC'd exempt fields, sink read permissions, and retention policies; never assume all audit logs are non-sensitive by default.

## 12. Checking Variants and Transformed Data

Secrets can be transformed across multiple encodings/formats. Searching only for the literal raw string can miss leaks.

| Variant | How to Check |
| --- | --- |
| Raw value | Search logs/APIs/traces for exact canary. |
| Base64 | Search for Base64-encoded canary when Transit plaintext is encoded. |
| URL-encoded | Search URLs/queries for encoded values in case clients misbehave. |
| JSON escaped | Parse structured logs and check all fields post-decoding. |
| PEM multiline | Search for `BEGIN PRIVATE KEY` markers and dummy content. |
| Cause chain | Inspect serialized stack traces/throwable proxies. |
| MDC/APM baggage | Inspect attributes/tags, not just log messages. |
| Truncated logs | Search for distinguishing substrings/prefixes of the canary. |

A filter that masks only `"password"` misses tokens under `client_token` or renamed SecretIDs. Regex redaction must have tests for nested JSON, Base64, escaped content, and PEM, yet remains strictly a fallback defense.

## 13. Classifying Errors While Preserving Observability

You can log **approved metadata**, for example:

```text
event=vault_kv_failed
operation=kv_v2_read
scope_alias=orders-config
error_family=permission
http_status=403
duration_ms=79
correlation_id=req-server-generated-42
```

`error_family` must be classified from verified status/exception types, **not** by forwarding raw `ex.getMessage()`. `403` may stem from ACLs, tokens, namespaces, or auth; avoid unsupported assumptions. `429` on `/sys/health` can indicate HA standby, differing from business-API quota `429`s.

Avoid storing `VaultResponse`, `HttpHeaders`, or raw `Throwable` inside a JSON `data` field. To monitor infrastructure failures, track latency, failure rates, operation types, and internal request IDs. Never use raw Vault tokens, SecretIDs, plaintext, or user-identifying paths as correlation IDs.

## 14. Responding When Secrets Appear in Logs

If tests detect a canary: **FAIL** and fix the exact emission site; never silence logs in tests just to "pass". Add a regression test exercising both success and failure paths.

If a **real secret** leaked into logs or HTTP errors:

1. Immediately restrict access to log stores, CI artifacts, traces, proxies, and systems that may have replicated the data.
2. Revoke/rotate the affected Vault tokens, SecretIDs, database passwords, or private keys per runbook. Some credentials require revocation on target systems.
3. Correlate audit logs and access timestamps to assess abuse risk.
4. Purge/restrict exposed copies in log stores per policy, while never treating log deletion as a substitute for rotation.
5. Fix code/config, re-run unit/integration tests, and update review gates; restrict who can enable DEBUG/TRACE.
6. Audit Vault ACLs, token TTLs, Actuator exposure, log-read permissions, and artifact retention windows.

The single-use nature of a response wrapping token offers no protection if an attacker reads the log and unwraps it before the real workload. Distinguish consumed tokens from expired tokens and verify via audit logs before drawing conclusions.

## 15. Checklist and Completion Criteria

- [ ] Never serialize `VaultResponse`, auth responses, raw HTTP bodies/headers, or secret-bearing exceptions.
- [ ] API error schemas contain allowlisted fields only; never emit stack traces, raw exception messages, or sensitive tenants/paths.
- [ ] Unit tests use dummy canaries on **both success and error paths**, with positive controls proving branches actually execute.
- [ ] Inspect log formatters/MDC/throwables and HTTP responses, not merely a single `log.info`.
- [ ] Integration tests use a real Spring Vault client, inspecting proxies/APMs/collectors and CI outputs when applicable.
- [ ] Check raw, Base64, JSON, URL-encoded, PEM, and cause-chain variants.
- [ ] Control DEBUG/TRACE settings, Actuator, gateways, and log-read access.
- [ ] Have rotation/revocation, containment, and investigation procedures ready if real data ever leaks.

**Completion criterion:** tests demonstrate that sensitive canaries injected into Vault requests, responses, and exceptions **never appear in logs or error messages within the test scope**, while safe observability events and expected business error details remain present.

## References

- Spring Vault — [VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html) and [Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html).
- HashiCorp Vault — [Audit devices](https://developer.hashicorp.com/vault/docs/audit).
- Spring Boot — [OutputCaptureExtension](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/test/system/OutputCaptureExtension.html), [Actuator](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html), and [Logging](https://docs.spring.io/spring-boot/reference/features/logging.html).
- Spring Framework — [MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html) and [Exception Handling](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-exceptionhandler.html).
