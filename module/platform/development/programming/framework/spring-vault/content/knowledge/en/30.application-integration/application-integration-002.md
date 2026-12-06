# Providing VaultOperations via Dependency Injection and Decoupling from Controllers

## 1. Goal and Context

In the **Spring Vault** module, a Java application accesses HashiCorp Vault via `VaultTemplate` to read KV secrets, work with tokens/leases, Transit encryption, PKI, and other engines. A web application typically also includes controllers, services, and external integration components. If a controller directly instantiates the Vault client, manages tokens, and interprets secret payloads, the codebase quickly becomes tightly coupled to Vault, hard to test, and prone to leaking sensitive data.

This **Application Integration** topic focuses on **providing `VaultOperations` via dependency injection (DI) and keeping it out of controllers**. Running example: the `orders-api` service needs to read `signing-key` from KV v2 mount `secret` at logical path `orders/webhook`, then use that key to sign an outbound partner message. The controller only receives the notification request; the secret key is never returned over HTTP.

After this lesson, you will be able to:

- Distinguish `VaultOperations` (interface) from `VaultTemplate` (implementation) and understand why injecting the interface is preferred.
- Design the path `Controller → Application Service → Port → Spring Vault Adapter → Vault`.
- Provide a shared Vault bean via Spring IoC / Spring Cloud Vault with workload authentication and least-privilege policies.
- Read KV v2 using the right mount/path, handle errors without leaking secrets, and unit-test services without a running Vault server.
- Recognize when integration tests against a real Vault are required to verify auth, ACLs, KV versions, and token lifecycles.

## 2. Why Shouldn't Controllers Call Vault Directly?

A common example lacking proper boundaries:

```java
@RestController
class BadOrderController {

    @GetMapping("/orders/debug-key")
    String debugKey() {
        // Anti-pattern: instantiating a client directly and exposing secrets over HTTP.
        var vault = new VaultTemplate(new VaultEndpoint(),
                                     new TokenAuthentication("hard-coded-token"));
        var response = vault.read("secret/data/orders/webhook");
        return response.getData().toString();
    }
}
```

This is an **intentional anti-pattern**, not code to deploy. It introduces multiple problems at once:

1. **Data exposure:** the secret is returned in the HTTP response, and the token is embedded in source code.
2. **Technical coupling:** the controller must know the endpoint, authentication, KV path, response format, and Vault error handling.
3. **Hard to test:** testing the HTTP/controller layer forces creating or mocking a low-level Vault client.
4. **Poor lifecycle management:** creating a client per request bypasses Spring's session/token lifecycle management.
5. **Mixed responsibilities:** business rules (signing notifications), secret operations (Vault), and HTTP transport live in the same class.

A cleaner pattern:

```mermaid
flowchart TD
    H["HTTP POST /orders/{id}/notify"] --> C["OrderNotificationController"]
    C --> S["OrderNotificationService"]
    S --> P["SigningKeyProvider (port)"]
    P -.-> V["VaultSigningKeyProvider (adapter)"]
    V --> O["VaultOperations"]
    O --> T["VaultTemplate + auth/session"]
    T --> KV["Vault KV v2: secret/orders/webhook"]
    S --> N["PartnerNotifier (port)"]
    N -.-> I["HTTP client / message adapter"]
```

The controller knows the **use case**, the service knows **business rules**, the port describes **data needs**, the adapter knows the **Vault protocol**, and Spring manages client lifecycles. If you later switch secret sources or move the KV mount, only the adapter/config layer changes.

### Roles of the Interfaces

| Component | Primary responsibility | Should depend on |
|---|---|---|
| `OrderNotificationController` | Accepts path/DTO, HTTP validation, returns status | `OrderNotificationService` |
| `OrderNotificationService` | Coordinates notification flow, business error rules | `SigningKeyProvider` and `PartnerNotifier` |
| `SigningKeyProvider` | Contract to obtain the signing key | Has no knowledge of Vault |
| `VaultSigningKeyProvider` | Reads and validates the secret in KV v2 | `VaultOperations` |
| `VaultOperations` | Spring Vault interface for engines and operations | Injected by Spring |
| `VaultTemplate` | Implementation of `VaultOperations` using connection and session config | Spring IoC / Spring Cloud Vault |

## 3. Why Inject VaultOperations Instead of Calling new VaultTemplate?

`VaultOperations` is Spring Vault's core interface; **`VaultTemplate` implements `VaultOperations`**. Spring Vault documentation recommends referencing `VaultTemplate` through this interface. Once configured, `VaultTemplate` can be safely reused across concurrent components (thread-safe); applications do not need to instantiate a new client per request.

In Spring, **constructor injection** makes dependencies explicit and allows `final` fields:

```java
import org.springframework.stereotype.Repository;
import org.springframework.vault.core.VaultOperations;

@Repository
public class ExampleVaultAdapter {
    private final VaultOperations vault;

    public ExampleVaultAdapter(VaultOperations vault) {
        this.vault = vault;
    }
}
```

When a single `VaultTemplate` bean is registered, Spring injects it into `VaultOperations` parameters because the class implements the interface. **Do not create extra wrapper beans** just to convert types. If an application defines multiple `VaultOperations` beans for separate Vault clusters or namespaces, select the right bean explicitly with `@Qualifier` or targeted configuration; avoid relying implicitly on `@Primary` when policies differ.

DI makes code testable, but **does not automatically guarantee security**. Auth, ACLs, TLS verification, mount configuration, log redaction, and rotation still must be enforced.

## 4. Who Creates and Manages the VaultOperations Bean?

There are two common setups:

**Scenario A — Spring Boot application using Spring Cloud Vault.** The `spring-cloud-starter-vault-config` dependency provides Vault configuration and client infrastructure. When using the Config Data API (`spring.config.import=vault://`), Spring Cloud Vault initializes components to communicate with Vault during bootstrap and registers them into the application context. Even without Config Data import, the corresponding auto-configuration can create the infrastructure beans. Match the configuration style to your project's **Spring Boot / Spring Cloud version**.

Example in a Kubernetes environment where Vault uses HTTPS and the workload's ServiceAccount is bound to Vault Kubernetes Auth role `orders-api`:

```yaml
spring:
  application:
    name: orders-api
  cloud:
    vault:
      uri: https://vault.example.test:8200
      authentication: KUBERNETES
      kubernetes:
        kubernetes-path: kubernetes
        role: orders-api
        service-account-token-file: /var/run/secrets/kubernetes.io/serviceaccount/token
      kv:
        enabled: false
```

In this example, `kv.enabled: false` only disables automatically loading KV into **Spring `Environment`/`PropertySource`**; it does not disable calling KV directly through `VaultOperations.opsForKeyValue(...)`. This is the right path when secrets are read on demand per use case. If you want Vault secrets as startup properties, configure Config Data import per Spring Cloud Vault documentation and review startup policies.

Example Gradle dependency setup for Spring Cloud Vault using a **compatible Spring Cloud BOM** matching Spring Boot rather than mismatched manual versions:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-vault-config'
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
```

**Scenario B — Application using Spring Vault Core only.** You can configure beans via `AbstractVaultConfiguration` (implementing `vaultEndpoint()` and `clientAuthentication()`), or define a `VaultOperations` bean after preparing `VaultEndpoint` and `ClientAuthentication`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.authentication.ClientAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTemplate;

@Configuration
public class VaultClientConfig {
    @Bean
    VaultOperations vaultOperations(VaultEndpoint endpoint,
                                   ClientAuthentication authentication) {
        return new VaultTemplate(endpoint, authentication);
    }
}
```

This is a **configuration snippet**: you also need `VaultEndpoint` and `ClientAuthentication` beans matching the workload, TLS certificates, and environment-appropriate session/renewal management. Never mix manual configuration with auto-configuration if doing so creates duplicate beans or unintended token selection. For production systems, prefer Spring Vault / Spring Cloud Vault session lifecycle/renewal or Vault Agent aligned with your authentication design.

### Do Not Confuse @Value with VaultOperations

These two integration styles serve different purposes:

- **PropertySource / `@Value` / `@ConfigurationProperties`:** populates values from Vault into Spring `Environment` at bootstrap. Convenient for database configs or HTTP clients initialized once, provided you understand refresh/rotation behavior.
- **`VaultOperations`:** calls Vault on demand from application code to read/write KV, acquire dynamic secrets, use Transit, PKI, etc. Gives explicit control over retrieval timing and error handling per use case.

Never assume `@Value` fields automatically update across all beans when a secret changes in Vault; updates require an explicit refresh/rotation mechanism.

## 5. Designing the Use Case with Ports and Adapters

Scenario: `orders-api` sends notifications to a partner system and must sign payloads with a shared secret. The secret lives in KV v2 at:

| Component | Example value | Notes |
|---|---|---|
| Vault secrets engine mount | `secret` | **KV v2** engine, not KV v1 |
| Logical path inside mount | `orders/webhook` | Used when calling `opsForKeyValue("secret", KV_2).get(...)` |
| Key in payload | `signing-key` | Field name to read from the response |
| Vault ACL path | `secret/data/orders/webhook` | Includes `data` because of KV v2 API |
| Vault workload identity | `orders-api` | Mapped from Kubernetes Auth / AppRole |
| Required capability | `read` | No `list`, `create`, `update`, or `delete` needed |

Example initialization *on a lab Vault only* run by an operator:

```bash
# If the "secret" mount does not exist yet, enable KV v2 once as an operator.
vault secrets enable -path=secret -version=2 kv

# Use dummy values in test environments.
vault kv put -mount=secret orders/webhook signing-key="lab-demo-only"
```

If the `secret` mount already exists, **do not re-enable it**. In production, real secrets should never be typed directly on a command line where they can enter shell history or process listings; use a controlled secret provisioning workflow.

Minimal policy applied to the workload:

```hcl
path "secret/data/orders/webhook" {
  capabilities = ["read"]
}
```

CLI command for an operator to verify with a policy-scoped token:

```bash
vault kv get -mount=secret orders/webhook
```

**Do not mix up the paths:** Spring Vault's `opsForKeyValue("secret", KV_2).get("orders/webhook")` automatically builds the KV v2 HTTP path with the `data` segment. Passing `secret/data/orders/webhook` into `get(...)` at this layer can produce an invalid double path. Conversely, the ACL must spell out `secret/data/orders/webhook` because Vault enforces policies against the actual HTTP path.

### Step 1 — Port Describing Business Needs, Not Vault

```java
package com.example.orders.application;

public interface SigningKeyProvider {
    String requireSigningKey();
}
```

The contract makes no mention of `VaultOperations`, KV v1/v2, or HTTP status codes. This boundary lets the service switch to another secret source if architecture changes, or use fakes/mocks in unit tests.

### Step 2 — Adapter Implementing the Port with VaultOperations

```java
package com.example.orders.infrastructure.vault;

import com.example.orders.application.SigningKeyProvider;
import org.springframework.stereotype.Repository;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

@Repository
public final class VaultSigningKeyProvider implements SigningKeyProvider {

    private static final String MOUNT = "secret";
    private static final String PATH = "orders/webhook";
    private static final String FIELD = "signing-key";

    private final VaultOperations vault;

    public VaultSigningKeyProvider(VaultOperations vault) {
        this.vault = vault;
    }

    @Override
    public String requireSigningKey() {
        final VaultResponse response;
        try {
            VaultKeyValueOperations kv =
                vault.opsForKeyValue(MOUNT, KeyValueBackend.KV_2);
            response = kv.get(PATH);
        } catch (VaultException ex) {
            // Never log bodies, tokens, or secret contents.
            throw new SecretUnavailableException("Vault KV read failed", ex);
        }

        if (response == null || response.getData() == null) {
            throw new SecretUnavailableException("Required secret is missing");
        }

        Object raw = response.getData().get(FIELD);
        if (!(raw instanceof String key) || key.isBlank()) {
            throw new SecretUnavailableException("Signing key is missing or invalid");
        }
        return key;
    }
}
```

Dedicated adapter exception (same package):

```java
package com.example.orders.infrastructure.vault;

public final class SecretUnavailableException extends RuntimeException {
    public SecretUnavailableException(String message) {
        super(message);
    }

    public SecretUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Here, `VaultSigningKeyProvider` **does not instantiate** `VaultTemplate`, does not extract tokens from HTTP requests, and does not decide access permissions. Those belong to infrastructure auth/session configuration. The adapter's responsibility is calling the right engine and path and validating the returned data.

`VaultKeyValueOperations.get(...)` can return `null` when the secret does not exist; auth/policy failures, network errors, or Vault unavailability usually surface as exceptions. **Never return an empty string as a default secret**, because signing with an empty key can cause silent security failures. This example also assumes the secret is a `String`; if you need a binary key, define a separate contract specifying bytes and encoding.

### Step 3 — Application Service Coordinating Business Logic

```java
package com.example.orders.application;

import org.springframework.stereotype.Service;

@Service
public final class OrderNotificationService {

    private final SigningKeyProvider keys;
    private final PartnerNotifier notifier;

    public OrderNotificationService(SigningKeyProvider keys,
                                    PartnerNotifier notifier) {
        this.keys = keys;
        this.notifier = notifier;
    }

    public void notifyPartner(String orderId) {
        if (orderId == null || !orderId.matches("[A-Za-z0-9-]{1,64}")) {
            throw new IllegalArgumentException("Invalid order id");
        }
        String signingKey = keys.requireSigningKey();
        notifier.sendNotification(orderId, signingKey);
    }
}
```

Port for sending notifications to the partner:

```java
package com.example.orders.application;

public interface PartnerNotifier {
    void sendNotification(String orderId, String signingKey);
}
```

`PartnerNotifier` will be implemented by the real system's HTTP/message adapter, with its own signing protocol, timeouts, retries, and key identifiers. It is kept separate so this lesson focuses on **DI and Vault authorization**; when wiring the application, register a `@Component` or `@Bean` implementation of `PartnerNotifier` so the context starts cleanly.

The service knows it needs a key to sign the notification, but **does not know where Vault lives**, never receives `VaultOperations`, and never parses KV v2 JSON. If Vault KV is later replaced by another key management service, only the `SigningKeyProvider` implementation changes.

### Step 4 — Controller Only Forwards HTTP Requests to the Use Case

```java
package com.example.orders.web;

import com.example.orders.application.OrderNotificationService;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public final class OrderNotificationController {

    private final OrderNotificationService service;

    public OrderNotificationController(OrderNotificationService service) {
        this.service = service;
    }

    @PostMapping("/{orderId}/notify")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void notifyPartner(@PathVariable String orderId) {
        service.notifyPartner(orderId);
    }
}
```

The controller **has no `VaultOperations` field**, knows nothing about `secret/data/...`, never returns `signing-key`, and holds no Vault token. The web component handles HTTP request/response only. The method returns HTTP 204 when the use case succeeds; errors are mapped by a separate `@RestControllerAdvice`.

### Step 5 — Translating Infrastructure Failures into Safe Responses

```java
package com.example.orders.web;

import com.example.orders.infrastructure.vault.SecretUnavailableException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiErrorHandler {

    public record ApiError(String code, String message) {}

    @ExceptionHandler(SecretUnavailableException.class)
    public ResponseEntity<ApiError> vaultUnavailable(
            SecretUnavailableException ex) {
        // Internal errors may record metrics/correlation IDs in operations tooling.
        // Never expose ex.getMessage()/getCause() in the response.
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(new ApiError("DEPENDENCY_UNAVAILABLE",
                               "Unable to complete the operation"));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<ApiError> invalidInput(
            IllegalArgumentException ex) {
        return ResponseEntity.badRequest()
            .body(new ApiError("INVALID_INPUT", "Invalid request"));
    }
}
```

HTTP 503 in this example indicates the use case cannot complete due to a secret dependency failure. Operationally, you must still **distinguish 403 policy errors, 404 missing-secret errors, and 5xx/timeout errors**; a 403 is usually a configuration bug to fix, not something to retry endlessly just because the external API returned 503. Also restrict who can call `/orders/.../notify` per application authorization rules; Vault ACLs only protect access to Vault and do not replace HTTP API authentication/authorization.

### DI Flow at Application Startup

```mermaid
sequenceDiagram
    participant Spring as Spring ApplicationContext
    participant Config as Vault Auto-config
    participant Adapter as VaultSigningKeyProvider
    participant Service as OrderNotificationService
    participant Controller as OrderNotificationController
    Config->>Spring: Register VaultTemplate / VaultOperations
    Spring->>Adapter: Inject VaultOperations
    Spring->>Service: Inject SigningKeyProvider and PartnerNotifier
    Spring->>Controller: Inject OrderNotificationService
    Note over Spring,Controller: Controller has no direct knowledge of Vault
```

At runtime, a `POST /orders/123/notify` request flows from controller to service; the service obtains the secret through the port and calls the notifier. Spring Vault applies the workload token/policy when performing `get`; sensitive values remain confined to the layers that require them.

## 6. Testing Each Layer Without Pulling Vault into Controllers

A direct benefit of DI is that tests can verify behavior at the **exact responsible layer**:

- Service unit tests: mock `SigningKeyProvider` and `PartnerNotifier`, focusing on use-case orchestration.
- Controller web tests: mock `OrderNotificationService`, verifying HTTP mappings, status codes, and validation without creating a Vault client.
- Adapter tests: mock `VaultOperations`/`VaultKeyValueOperations` to verify mount/path, missing data, and exception mapping.
- Integration tests: use a real dev/test Vault to verify KV v2, ACL paths, workload auth, token lifecycles, and failure modes.

### Application Service Unit Test with Mockito

```java
package com.example.orders.application;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderNotificationServiceTest {

    @Mock SigningKeyProvider keys;
    @Mock PartnerNotifier notifier;
    @InjectMocks OrderNotificationService service;

    @Test
    void sendsUsingKeyFromPort() {
        when(keys.requireSigningKey()).thenReturn("dummy-test-key");

        service.notifyPartner("order-123");

        verify(keys).requireSigningKey();
        verify(notifier).sendNotification("order-123", "dummy-test-key");
        verifyNoMoreInteractions(notifier);
    }

    @Test
    void rejectsInvalidIdBeforeReadingSecret() {
        assertThrows(IllegalArgumentException.class,
            () -> service.notifyPartner("../other-path"));

        verifyNoInteractions(keys, notifier);
    }
}
```

The test contains no `VaultTemplate` or Vault URL. It proves the service only depends on **the port and use case**, rather than needing an external system running to test Java logic. `dummy-test-key` is fake test data.

### Web Test Without Starting Vault

```java
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.example.orders.application.OrderNotificationService;
import com.example.orders.web.OrderNotificationController;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class OrderNotificationControllerTest {

    @Test
    void respondsNoContentWhenServiceSucceeds() throws Exception {
        OrderNotificationService service = mock(OrderNotificationService.class);
        var mvc = MockMvcBuilders.standaloneSetup(
            new OrderNotificationController(service)).build();

        mvc.perform(post("/orders/order-123/notify"))
            .andExpect(status().isNoContent());

        verify(service).notifyPartner("order-123");
    }
}
```

Here `MockMvcBuilders.standaloneSetup` initializes only the MVC adapter for testing without loading the full `ApplicationContext` or calling Vault. The snippet requires a `spring-boot-starter-test` dependency compatible with your Spring Boot version.

### Meaningful Adapter Tests

For `VaultSigningKeyProvider`, verify three distinct behaviors:

| Simulated input at the Vault layer | Required adapter outcome |
|---|---|
| `get("orders/webhook")` returns an object with valid string `data.signing-key` | Returns the exact **internal** key to the service without logging or altering it |
| `get(...)` returns `null` or `data` lacks `signing-key` | Throws `SecretUnavailableException`, never passes an empty string to the notifier |
| `VaultOperations` client throws `VaultException` | Wraps failure in a meaningful adapter exception, keeping the cause for secure technical analysis |

Adapter unit tests do not prove the KV v2 HTTP path is right or the policy has sufficient permissions; **integration tests against a real Vault** verify those.

### Integration Test Matrix with Vault

Spin up an isolated dev/test Vault (Testcontainers can be used if your stack supports it) with KV v2 mounted at `secret`, seed test data, and **authenticate using a token bound to the workload's exact policy**, rather than always testing with a root token.

| Test case | What to verify |
|---|---|
| Secret exists at `secret/orders/webhook` | `opsForKeyValue("secret", KV_2).get("orders/webhook")` reads the right field |
| Token has `read` on `secret/data/orders/webhook` | Adapter reads successfully |
| Token lacks permission or only has a KV v1 path | Access is denied; alerts on ACL/KV version mismatch |
| Secret missing, or field missing/wrong type | Adapter detects and fails cleanly |
| Vault unreachable, timeout, or 5xx | API never leaks secrets; system records dependency failure |
| Workload token expired, session with/without renewal | Application exhibits expected auth/lifecycle behavior and alerts |
| Secret updated in Vault | Per-request design picks up new value on next read; if caching is enabled, test invalidation policy |
| HTTP request with invalid `orderId` | Service rejects before invoking the secret adapter |
| Successful controller HTTP request | Returns HTTP 204 and never includes the secret in body/headers |

If using `@SpringBootTest` for integration testing, isolate Vault endpoint/auth settings under a test profile so it never accidentally connects to production. Keep pure web and service unit tests fast and independent before running conditional integration tests.

## 7. Auth, Policies, Rotation, and Operational Boundaries

### Let Spring Manage the Client and Sessions

Spring Vault infrastructure provides `ClientAuthentication` and `SessionManager` to attach credentials to requests; when configured appropriately, session management handles workload token renewal and re-login. `VaultTemplate` is reusable, so let Spring manage its bean lifecycle and share it across requests.

However, **injecting `VaultOperations` does not automatically create a privileged token**. On Kubernetes, an operator must configure a Vault Kubernetes Auth role bound to the proper ServiceAccount and namespace, attaching a Vault policy with `read` on the KV v2 path. For AppRole, manage `role_id`/`secret_id` and their lifecycles per organizational policy. Never hard-code root tokens in controllers, services, bean configs, or repositories.

Each environment needs the proper Vault URI, CA trust bundle, namespace (if applicable), timeouts, and authentication. Connections to Vault must use TLS with proper certificate/hostname verification; never disable TLS verification to fix lab issues.

### Caching and Secret Rotation

The `VaultSigningKeyProvider` example reads Vault on every request, so it immediately sees a new key after an operator updates it. This is simple to reason about, but adds Vault traffic and latency/dependency to HTTP requests.

At higher traffic, consider bounded caching or active refresh mechanisms:

1. Define the **maximum acceptable window for using an old key** per business and rotation policy.
2. Specify cache TTL and behavior when Vault is unreachable; do not default to holding expired secrets indefinitely.
3. For webhook signing, design a **key transition window** so partners can verify messages signed with either the old or new key when needed.
4. Never cache secrets casually in Redis or logs; protect process memory and read permissions.

With dynamic secrets (e.g., database credentials), **lease TTL and revoke/renewal mechanics** matter more than typical cache TTLs. The KV v2 code in this lesson illustrates static secrets; do not blindly apply this caching style to dynamic credentials or PKI certificates.

### Categorizing Errors by Layer

| Failure | Who handles it? | Appropriate action |
|---|---|---|
| Wrong KV v2 path or missing field | Vault adapter / operator | Check mount, version, field name, and data configuration |
| Vault HTTP 403 | IAM/Vault + operations | Inspect workload auth and ACLs; avoid infinite retries |
| Token expired | Client/session infrastructure | Review login/renewal mechanism and new token permissions |
| Timeout, 429, 5xx | Infrastructure and service | Bounded retries with backoff/jitter, circuit breaker as needed |
| Secret rotated but cache stale | Secret provider / operations | Controlled TTL/invalidation/rotation |
| Invalid `orderId` | Service/web | Return HTTP 400; do not call Vault |
| Partner system rejects signature | Partner adapter / use case | Check key version, signing algorithm, and rotation sync |

**Never let a controller catch `VaultException` directly and send `ex.getMessage()` over HTTP.** Infrastructure error messages may expose paths, connection targets, and details not meant for clients. Standardize public error codes in `@RestControllerAdvice` and emit minimal metrics/logs into controlled observability channels.

## 8. Common Mistakes

| Practice | Problem | Fix |
|---|---|---|
| `new VaultTemplate(...)` inside a controller | Per-request client creation, token exposure, hard to test | Create bean in config layer; inject `VaultOperations` into adapter |
| Controller directly calls `vault.read(...)` | HTTP logic coupled to KV paths and responses | Controller calls service; adapter encapsulates Vault reads |
| Injecting `VaultOperations` into every business service | Every service learns secret paths/engines, broadening privilege | Place `SigningKeyProvider` or domain port between service and Vault |
| Reading KV v2 with KV v1 path string or double `data` | Wrong endpoint, errors or unexpected payloads | Use `opsForKeyValue(mount, KV_2)` with the logical path |
| Returning `VaultResponse` from a REST controller | May leak secrets/metadata to callers | Return minimal business DTOs containing no credentials |
| Logging `response.getData()` | Leaks secrets and widens blast radius | Log standardized error codes and correlation IDs only |
| Using an admin token to "fix" 403 errors | Breaks least privilege, hides broken roles/policies | Fix workload auth and path-scoped ACLs |
| Mocking every layer and claiming Vault is tested | Leaves auth, ACLs, mounts, and real payloads unverified | Separate unit tests from real Vault integration tests |
| Defining `@Bean VaultOperations` when auto-config already creates one | Duplicate beans or inconsistent connection config | Choose one clear client-creation mechanism |

### Practice Scenario for Self-Assessment

Suppose an application has a controller `GET /config/vault/{path}` taking a user-supplied `path`, calling `vault.read(path)`, and returning `data` as JSON. Even with Vault ACLs in place, this design turns the API into **an arbitrary secret-reading proxy across the entire scope of the application token's permissions**.

Fix it by: (1) deleting the Vault-exposing endpoint; (2) defining a concrete use case such as `notifyPartner`; (3) pinning a fixed KV path or strict allowlist in the adapter; (4) granting only the Vault permissions required by the use case; and (5) testing that the API never returns secrets, even when Vault fails.

## 9. Implementation Checklist

1. **Configuration:** chosen either Spring Cloud Vault auto-config or manual Spring Vault Core; exactly one intended `VaultOperations` bean injected with valid session lifecycle.
2. **Workload auth:** Kubernetes Auth / AppRole or equivalent; policy grants only `read` on the specific KV v2 data path.
3. **Architecture:** controller depends on service; service depends on business port; Vault adapter is the only place knowing `VaultOperations` and Vault paths.
4. **Data safety:** secrets never appear in responses, public exceptions, logs, traces, or metrics, and are never stored in source code.
5. **Reliability:** missing secrets, 403, timeouts, expired tokens, and rotation are handled distinctly; any caching has an explicit policy.
6. **Testing:** service/controller unit tests run without Vault; real integration tests verify KV version, ACLs, auth, and secret updates.

Injecting `VaultOperations` into an adapter via **constructor injection** keeps controllers focused on HTTP, services focused on business logic, and Vault policies properly isolated in infrastructure. This boundary continues to work cleanly as the module expands to Transit, PKI, or other secret engines.

## Official References

1. [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): `VaultTemplate` implements `VaultOperations`, thread-safety, and Spring bean registration.
2. [Spring Vault — VaultOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `read`, `write`, and `opsForKeyValue` operations through the interface.
3. [Spring Vault — KV secrets engine](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1/v2 and `VaultKeyValueOperations`.
4. [Spring Cloud Vault — Quick Start](https://docs.spring.io/spring-cloud-vault/reference/quickstart.html): dependencies, Config Data API, and connecting to Vault.
5. [Spring Cloud Vault — Config Data API](https://docs.spring.io/spring-cloud-vault/reference/config-data.html): infrastructure auto-configuration and property sources.
6. [Spring Cloud Vault — Authentication](https://docs.spring.io/spring-cloud-vault/reference/authentication.html): workload authentication, Kubernetes, AppRole, and token auth.
7. [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data` paths and `read` capability for versioned secrets.
