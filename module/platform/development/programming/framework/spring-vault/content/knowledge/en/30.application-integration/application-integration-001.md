# Building a Secret Provider Layer Behind a Business Contract

> **Spring Vault — Application Integration.** In a Java application, `VaultTemplate` and `VaultOperations` are the tools for communicating with HashiCorp Vault, while the business layer needs **an explicit contract defining the secret data it consumes**. This lesson builds a `PaymentGatewaySecretProvider` with typed output, hiding KV secrets engine details and JSON mapping, while controlling errors, access permissions, configuration lifecycle, and testability. This pattern applies to database credentials, partner API keys, signing keys, or other connection information.

## 1. Why Shouldn't Business Code Call Vault Directly?

Consider an initial snippet in a payment service:

```java
@Service
class CheckoutService {
    private final VaultOperations vault;

    CheckoutService(VaultOperations vault) {
        this.vault = vault;
    }

    public void authorizePayment() {
        // Illustrative example of coupling placed in the wrong layer.
        VaultResponse response = vault.read(
                "secret/data/apps/orders-api/payment-gateway");
        String apiKey = (String) response.getData().get("api-key");

        // Call partner API...
    }
}
```

This snippet mixes several responsibilities:

- **Business contract:** which credentials are required for payment and which fields are mandatory.
- **Storage infrastructure:** KV v1 or KV v2 mount, Vault path, JSON field names, ACL policies.
- **Error conditions:** missing secret, missing `api-key`, Vault returning 403, expired token, timeout, or wrong mount.
- **Security:** secrets can leak into logs, controller responses, exception messages, traces, or `toString()` output.
- **Operations:** secret rotation, cache TTL, token renewal, environment switching, and testing without Vault.

In addition, calling `vault.read("secret/data/...")` manually assembles the KV v2 API path. If the engine version or mount changes later, the entire business layer has to know about and update those details.

A better design: business code calls `PaymentGatewaySecretProvider.current()` and only cares about a **schema-validated `PaymentGatewayCredentials`**, while the Spring Vault adapter reads KV, validates the schema, and returns the object.

```mermaid
flowchart LR
    A["PaymentAuthorizationService\n(domain/application)"] --> B["PaymentGatewaySecretProvider\n(interface)"]
    B <-->|"implements"| C["VaultPaymentGatewaySecretProvider\n(adapter)"]
    C --> D["VaultOperations\nopsForKeyValue"]
    D --> E["HashiCorp Vault\nKV v2 mount: secret/"]
    E --> F["apps/orders-api/payment-gateway\nclient-id / api-key / signing-key"]
```

**Design boundary:** the domain holds business terminology; infrastructure holds the Vault path, secrets engine type, and authentication details. The controller layer or user requests **must never choose an arbitrary Vault path**.

## 2. Define the Business Contract Before Choosing an API

Suppose the `orders-api` system calls a payment gateway and needs three values:

| Business purpose | Field in secret | Meaningful Java name | Required? |
|---|---|---|---|
| Merchant identifier | `client-id` | `clientId` | Yes |
| Authenticate HTTP requests to the gateway | `api-key` | `apiKey` | Yes |
| Sign/verify signatures per gateway protocol | `signing-key` | `signingKey` | Yes |

Callers should not receive a raw `Map<String,Object>` because `get("api-key")` is prone to typos, type-casting errors surface late, and Vault internal details leak into the business layer.

Domain-oriented contract:

```java
// PaymentGatewaySecretProvider.java
public interface PaymentGatewaySecretProvider {

    /**
     * Retrieves the current payment gateway credentials.
     * Never returns null. If missing, malformed, or unreachable,
     * throws a categorized exception for the application to handle.
     */
    PaymentGatewayCredentials current();
}
```

Three rules should be stated explicitly in the contract:

1. **The object is never null:** the caller either receives full valid credentials or an explicit exception.
2. **Never expose infrastructure keys:** the method name is `current()`, not `get("secret/data/...")`.
3. **Never return secrets over HTTP just for debugging:** the object exists strictly to serve authorized internal operations.

If the system supports multiple providers, this can be extended to `current(GatewayId)` where `GatewayId` belongs to an **application-defined allowlist**; never let users pass an arbitrary string to construct a Vault path.

### 2.1. An Immutable Value with Controlled Representation

Avoid using a plain `record PaymentGatewayCredentials(...)` for sensitive data when there is any risk of logging the object: by default, `record` generates a `toString()` containing all field values. The final class below avoids that risk:

```java
// PaymentGatewayCredentials.java
import java.util.Objects;

public final class PaymentGatewayCredentials {

    private final String clientId;
    private final String apiKey;
    private final String signingKey;

    public PaymentGatewayCredentials(
            String clientId, String apiKey, String signingKey) {
        this.clientId = Objects.requireNonNull(clientId);
        this.apiKey = Objects.requireNonNull(apiKey);
        this.signingKey = Objects.requireNonNull(signingKey);
    }

    public String clientId() {
        return clientId;
    }

    public String apiKey() {
        return apiKey;
    }

    public String signingKey() {
        return signingKey;
    }

    @Override
    public String toString() {
        return "PaymentGatewayCredentials[REDACTED]";
    }
}
```

The class has no setters, so its state cannot mutate after construction. However, Java `String` is immutable and **its contents cannot be reliably wiped from the heap**; this class does not completely solve memory protection. Where the system or library supports `char[]`/`byte[]`, design an appropriate data-zeroing lifecycle while being careful about buffer cloning and passing.

**Note:** `toString()` masks the data, but **the getters still return real values** to trusted callers. Control where the object is serialized: do not attach this class directly to REST responses, log contexts, metric tags, exceptions, or actuator endpoints.

## 3. Preparing the KV v2 Structure and Access Permissions

Suppose Vault has a KV v2 mount named `secret/`. The secret lives at the **logical** path:

```text
secret/
  apps/
    orders-api/
      payment-gateway
         client-id      = <merchant-id>
         api-key        = <sensitive-api-key>
         signing-key    = <sensitive-signing-key>
```

Using the Vault CLI, a provisioner/operator with write access runs on **dev/test Vault**:

```bash
# The strings below are sample fixtures, NOT real credentials.
vault kv put -mount=secret apps/orders-api/payment-gateway \
  client-id=merchant-test-001 \
  api-key=dummy-api-key-for-test-only \
  signing-key=dummy-signing-key-for-test-only

vault kv get -mount=secret apps/orders-api/payment-gateway
```

The KV v2 HTTP API path when reading this secret is:

```text
GET /v1/secret/data/apps/orders-api/payment-gateway
```

However, when using `VaultKeyValueOperations`, pass the mount `secret` and the relative path `apps/orders-api/payment-gateway`. Spring Vault automatically inserts `data/` for KV v2. **Do not include `secret/data/` in the `get(path)` argument.**

### 3.1. Least-Privilege Policy for the `orders-api` Workload

An application that only needs to **read** the credentials must be granted only the `read` capability on the exact KV v2 path:

```hcl
path "secret/data/apps/orders-api/payment-gateway" {
  capabilities = ["read"]
}
```

Do not grant `list`, `create`, `update`, or `delete` unless needed. KV v2 `list` is a separate operation, typically targeting `secret/metadata/...`; reading a known path does not require the application to list all secrets.

In real systems, the workload authenticates to Vault via Kubernetes auth, JWT/OIDC, AppRole, cloud IAM, or another appropriate method. The application token is bound to the policy above. **Never hard-code root tokens, long-lived tokens, or Vault passwords** in code or repositories.

### 3.2. Separate Mounts, Paths, and Identities per Environment

Several possible layouts:

| Environment | Mount/keyspace | Workload identity |
|---|---|---|
| Local/dev | `secret/apps/orders-api/payment-gateway` in lab Vault | Short-TTL dev token |
| Staging | `secret-staging/apps/orders-api/payment-gateway` | Namespace-scoped staging role |
| Production | `secret-prod/apps/orders-api/payment-gateway` or dedicated namespace | Production role, path-scoped policy |

Organization depends on tenants, namespaces, and operational standards. **Never infer mount names from folder/module names in the repository**. The adapter reads the mount and path from securely deployed configuration; across multiple environments, this configuration must not contain raw secret values.

## 4. Implementing the Spring Vault KV v2 Adapter

Spring Vault provides `VaultOperations.opsForKeyValue(mount, KeyValueBackend.KV_2)`, which returns `VaultKeyValueOperations`. This API supports `get(path)`, `get(path, type)`, `put`, `delete`, and `list`, though the adapter only needs **read**.

Below is an implementation for Java 17+ using `VaultResponse` and separating error cases semantically. Assume the Spring context already has a `VaultOperations` or `VaultTemplate` bean with endpoint, TLS, authentication, and session manager configured.

```java
// VaultPaymentGatewaySecretProvider.java
import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Component
public final class VaultPaymentGatewaySecretProvider
        implements PaymentGatewaySecretProvider {

    // Relative path inside the KV mount. Do not include "secret/data/".
    private static final String SECRET_PATH =
            "apps/orders-api/payment-gateway";

    private final VaultKeyValueOperations kv;

    public VaultPaymentGatewaySecretProvider(VaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    @Override
    public PaymentGatewayCredentials current() {
        VaultResponse response;
        try {
            response = kv.get(SECRET_PATH);
        } catch (VaultException ex) {
            // Do not include tokens, API keys, raw responses, or request bodies
            // in the message. Cause is preserved for redacted logging systems.
            throw new SecretReadException(
                    "Cannot read payment gateway credentials from Vault", ex);
        }

        // KV path does not exist or current version has been soft-deleted.
        if (response == null || response.getData() == null) {
            throw new SecretMissingException(
                    "Payment gateway credentials are not configured");
        }

        Map<String, Object> fields = response.getData();

        // Map to domain-oriented object only when all fields are valid.
        return new PaymentGatewayCredentials(
                requiredString(fields, "client-id"),
                requiredString(fields, "api-key"),
                requiredString(fields, "signing-key"));
    }

    private static String requiredString(
            Map<String, Object> fields, String name) {

        Object raw = fields.get(name);

        if (!(raw instanceof String value) || value.isBlank()) {
            // Field name is not a secret; do not log "raw".
            throw new SecretContractException(
                    "Payment gateway field missing or invalid: " + name);
        }

        return value;
    }
}
```

Define dedicated exceptions so callers can distinguish **Vault unreadable**, **missing secret**, and **invalid contract data**:

```java
// SecretReadException.java
public class SecretReadException extends RuntimeException {
    public SecretReadException(String message, Throwable cause) {
        super(message, cause);
    }
}

// SecretMissingException.java
public class SecretMissingException extends RuntimeException {
    public SecretMissingException(String message) {
        super(message);
    }
}

// SecretContractException.java
public class SecretContractException extends RuntimeException {
    public SecretContractException(String message) {
        super(message);
    }
}
```

Each `public` class in the example belongs in its **own Java file** per Java rules; they are shown together here to illustrate how they fit together.

### 4.1. Why Use `VaultKeyValueOperations` Instead of `VaultTemplate.read`?

| Read approach | Who has to know KV v2 `data/`? | Recommendation |
|---|---|---|
| `vault.read("secret/data/apps/...")` | Caller must assemble the technical route | Use when there is a reason to call the raw API |
| `vault.opsForKeyValue("secret", KV_2).get("apps/...")` | Library handles KV v2 routing | Best fit for KV v2 adapters |
| `vault.opsForKeyValue("secret", KV_1).get("apps/...")` | Library handles KV v1 routing | Only when the actual mount is KV v1 |
| `vault.opsForVersionedKeyValue("secret")` | Library handles version metadata/CAS | When business logic needs version selection or optimistic locking |

With KV v2, `get(path)` returns a `VaultResponse` whose `getData()` contains the **map of secret fields** when using the KV v2 API. If the secret does not exist, the method may return `null`; 403, 5xx, network errors, or auth errors normally surface as exceptions. Never treat 403 as "key not found".

### 4.2. Manual Mapping or Automatic Type Mapping?

Spring Vault also provides:

```java
VaultResponseSupport<PaymentGatewayDocument> response =
        kv.get(SECRET_PATH, PaymentGatewayDocument.class);

PaymentGatewayDocument document =
        response == null ? null : response.getData();
```

Type mapping reduces per-key extraction boilerplate, but requires a class with constructors, fields, or annotations compatible with the configured converter. If the Vault key is `api-key` and the Java field is `apiKey`, you must configure mapping or aliases supported by the converter. Tests must prove the mapping works; **never assume `kebab-case` fields automatically match Java camelCase**.

Throughout this example, manually mapping the 3 fields has clear advantages: contract changes require editing **one place**, and tests catch missing keys immediately.

## 5. Separating Non-Sensitive Configuration from Secret Data

A multi-environment system can configure the mount/path via `@ConfigurationProperties` or deployment platform variables while still reading **secret values** from Vault. For example, in Spring Boot:

```yaml
# application.yml — location metadata only, contains no credentials
app:
  payment-gateway:
    vault:
      mount: secret
      path: apps/orders-api/payment-gateway
```

Configuration class containing no secrets:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.payment-gateway.vault")
public record GatewayVaultLocation(String mount, String path) {
}
```

Register `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(GatewayVaultLocation.class)` in the Spring Boot application. You can replace the adapter constructor with:

```java
public VaultPaymentGatewaySecretProvider(
        VaultOperations vault, GatewayVaultLocation location) {

    // mount and path must be managed by trusted deployment, never HTTP input.
    this.kv = vault.opsForKeyValue(
            location.mount(), KeyValueBackend.KV_2);
    this.path = location.path();
}
```

To use this variant, replace `SECRET_PATH` in the adapter with an instance field `private final String path;` and call `kv.get(path)`. **This is a configurable variant** of the class in Section 4—do not paste a second constructor while leaving an out-of-sync `SECRET_PATH` field.

Validate `mount` and `path` at application startup: non-null/non-blank, no `../`, no redundant `data/` segment, and within the allowed prefix for the workload. Never expose `public GET /?path=...` to let users pick arbitrary secret paths. Even if Vault ACLs restrict access, allowing arbitrary path selection increases data exposure and probing risks.

### 5.1. How Does Spring Vault Differ from Spring Cloud Vault?

- **Spring Vault Core**: classes such as `VaultOperations`, `VaultTemplate`, `VaultKeyValueOperations`, and `SessionManager`; the application actively calls Vault.
- **Spring Cloud Vault Config**: integrates Vault into Spring `Environment` property sources using bootstrap or config import mechanisms depending on version.
- **Domain provider**: an application-defined abstraction that preserves business semantics and avoids coupling to property names or Vault paths.

If you only need to populate bean properties at **startup**, Spring Cloud Vault can be suitable. If business logic needs to **fetch secrets on demand**, handle controlled rotation, and perform typed mapping, a domain provider backed by Spring Vault Core expresses the contract much more clearly. These two approaches are not mutually exclusive; choose intentionally based on the application lifecycle.

## 6. How Does the Business Layer Call the Provider?

The application service only depends on the interface:

```java
// Typed pseudocode example: PaymentGatewayHttpClient
// and PaymentCommand are application-specific domain/service classes.
@Service
public final class PaymentAuthorizationService {

    private final PaymentGatewaySecretProvider secretProvider;
    private final PaymentGatewayHttpClient gateway;

    public PaymentAuthorizationService(
            PaymentGatewaySecretProvider secretProvider,
            PaymentGatewayHttpClient gateway) {
        this.secretProvider = secretProvider;
        this.gateway = gateway;
    }

    public PaymentResult authorize(PaymentCommand command) {
        PaymentGatewayCredentials credentials =
                secretProvider.current();

        // Internal gateway client signs/attaches credentials when calling partner API.
        // Never return credentials inside PaymentResult.
        return gateway.authorize(command, credentials);
    }
}
```

`PaymentGatewayHttpClient`, `PaymentCommand`, and `PaymentResult` are hypothetical application types, not Spring Vault APIs. What matters is that the service **has no knowledge of** the KV mount, secret path, map keys, or Vault token.

Also consider how the credentials are used: if a gateway SDK stores the token inside a long-lived HTTP client, merely calling the provider on every authorization while the SDK keeps using the old credential will fail rotation requirements. Credential updates must be **propagated to the actual consumer** by updating or safely recreating the client.

### 6.1. Distinguishing Who Is Authorized to Read Secrets

- **Vault identity** (`orders-api` workload): Vault policy permits reading the KV path.
- **Payment service end-user**: authorized by the application to perform payment actions, not authorized to read Vault secrets directly.
- **Internal gateway client**: receives the API key to sign outbound HTTP requests to the third party; must not log authorization headers or secret payloads.
- **Operator/CI**: may manage or rotate values, without exporting secrets into source code.

**Vault ACLs are a workload-level boundary, not a substitute for end-user business authorization.** A service allowed to read credentials must still verify whether the calling user is authorized to execute a payment.

## 7. Handling Errors by Contract Without Hiding Root Causes

A provider is responsible for translating technical failures into states the application layer can handle. Never turn every failure into `null`, or turn a Vault failure into an HTTP 404 for the end customer.

| Scenario | In adapter | Desired behavior in business layer |
|---|---|---|
| Secret path does not exist | `SecretMissingException` | Report configuration/deployment error, halt secret-dependent operation |
| Missing `api-key` or wrong type | `SecretContractException` | Fail closed; investigate schema, never fall back to empty string |
| 403 permission denied | Usually `VaultException` → `SecretReadException` | Alert on ACL/auth, do not retry endlessly or auto-escalate permissions |
| Token expired / unrenewable | Client/session/auth exception | Re-authenticate via Spring Vault session mechanism; never bypass with a root token |
| Vault 5xx / timeout | `SecretReadException` | Retry with backoff and bounded attempts suited to the operation |
| KV v1/v2 mismatch | Exception or malformed response | Verify mount and `KV_2` selection; do not guess missing keys |
| Malformed data / rotated out | Contract check or gateway error | Monitor versions and plan rollout/rollback |

A simple error mapping in the service layer might look like:

```java
try {
    PaymentGatewayCredentials credentials = secretProvider.current();
    // Proceed with internal operation using credentials...
} catch (SecretMissingException | SecretContractException ex) {
    // Broken configuration: update readiness/alert appropriately, do not blindly retry.
    throw ex;
} catch (SecretReadException ex) {
    // Vault infrastructure unreachable: apply circuit breaker/backoff.
    throw ex;
}
```

Never send `ex.getCause().toString()` directly to external clients; HTTP client exceptions may contain paths, hosts, request details, or response metadata. Internally, you may log **error type, HTTP status code, correlation ID, and allowlisted secret source name** under a redaction policy. Never log tokens, keys, raw JSON, `VaultResponse`, or credential objects.

### 7.1. Retries and Fail Closed

- When a **secret is missing or has an invalid schema**, infinite retries will not fix the problem.
- When **Vault returns 5xx or times out**, bounded retries may be used according to Vault availability and SLAs; avoid creating retry storms.
- When **403/401** occurs, inspect token sessions and policies. `LifecycleAwareSessionManager` can manage renewable tokens and re-login per the auth method, but it cannot fix a misconfigured policy.
- When Vault is unavailable, do not silently keep using stale credentials indefinitely. Only use a cache if there is an **explicit policy** covering TTL, security, and revocation behavior.

## 8. Caching, Rotation, and Token Lifecycle: Separating Three Clocks

A common mistake is conflating three separate lifecycles:

| Lifecycle | Who controls it | Impact on provider |
|---|---|---|
| **Vault client token** | Auth method, policy, token TTL/renewal | Can lose permission to call Vault if expired/revoked |
| **KV v2 secret version** | Operator or rotation job writing the secret | Reading the current path returns the active version per KV semantics |
| **Application in-memory/client credential** | Provider cache, HTTP SDK, connection pool | Stale values may persist even after Vault has updated the secret |

KV v2 **is not a dynamic secret lease**: rotating an API key by writing a new version **does not automatically notify** beans holding old credentials. Likewise, a `LifecycleAwareSessionManager` renewing the Vault token **does not replace business API keys** cached in an HTTP client.

### 8.1. Three Secret-Reading Strategies

**Option A — Read on every use:** simple freshness and minimal state, at the cost of higher latency and more requests to Vault. The code above uses this approach to keep the contract clear.

**Option B — Short-TTL cache:** reduces I/O and latency, at the cost of a stale-secret window. Explicitly define the TTL, refresh policy, concurrency handling, metrics, and error behavior when Vault is down.

**Option C — Active refresh on rotation:** receive an authenticated deployment or version-change signal, refresh credentials, and safely update the HTTP client or pool. Define transition states and rollback handling.

For leased credentials such as those from the database secrets engine, the model differs: secrets have a TTL, lease ID, and renew/revoke semantics. Spring Vault provides lease mechanisms such as `SecretLeaseContainer`; however, it **does not automatically guarantee the application's pool or client has swapped credentials**. Design explicit consumer refresh logic.

### 8.2. Two-Phase Rotation When Supported by Partner APIs

1. The gateway/operator issues new credentials while **old credentials remain valid during a transition window**.
2. The secret in Vault is updated; the provider/adapter refreshes according to the agreed strategy.
3. Verify the service calls the gateway using the new credentials.
4. Revoke the old credentials once all instances have switched over.
5. Monitor authentication failures and maintain a rollback plan.

If the partner only allows one active key at a time, rotation requires coordinated cutover; simply writing a new key into Vault does not guarantee in-flight requests aren't using the old key.

## 9. Operating with Least-Privilege Policies and Controlling Secret Sprawl

Before using the provider in production, confirm:

1. **Schema ownership:** define the three required fields, data types, renaming rules, and schema versioning if needed.
2. **Write access:** CI/operator rotation identity has `create/update` on the exact path; the application has `read` only.
3. **Read access:** the `orders-api` workload, scoped by path/namespace and specific environment.
4. **Authentication:** Kubernetes/JWT/AppRole/IAM matching the cluster; bind audience, service account, TTL, and policy.
5. **Secret transport:** TLS with Vault server verification, auditing enabled, never passed via application properties or CLI logs.
6. **Secret usage:** confined to internal services/gateway clients; never serialized to REST, message buses, or dashboards.
7. **Rotation procedure:** Vault update workflow, instance refresh, old-key revocation, and rollback testing.
8. **Failure behavior:** missing secrets or schema violations trigger alerts/health status rather than fake defaults.
9. **Test safety:** test fixtures use dummy credentials and never print secrets to CI stdout.
10. **Path discipline:** the application uses fixed/allowlisted paths and never accepts raw Vault paths from user requests.

Avoid building a `GenericSecretService.getSecret(String path)` where every business module passes arbitrary paths, even if it reduces boilerplate. It creates hidden coupling, makes access audits hard to prove, complicates contract testing, and opens up data exfiltration if authorization fails.

## 10. Testing the Contract Without Vault in Unit Tests

The benefit of an interface is that the application service can be tested with a stub provider:

```java
final class StubPaymentGatewaySecretProvider
        implements PaymentGatewaySecretProvider {

    @Override
    public PaymentGatewayCredentials current() {
        return new PaymentGatewayCredentials(
                "merchant-test",
                "dummy-api-key",
                "dummy-signing-key");
    }
}
```

Business-layer unit tests only need to verify:

- User authorization runs **before** calling the gateway.
- The payment client receives the expected credentials and request data per the contract.
- When the provider throws, the application does not call the gateway with `null` or placeholder strings.
- No secrets appear in REST responses, messages, logs, or public exceptions.

These are **business unit tests** and do not prove real Vault connectivity or ACL/KV v2 behavior.

### 10.1. Unit Testing the Adapter with Mockito

The adapter is a translation layer; you can test missing-path handling without a Vault server:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;

class VaultPaymentGatewaySecretProviderTest {

    @Test
    void missingSecretCausesExplicitError() {
        VaultOperations operations = mock(VaultOperations.class);
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);

        when(operations.opsForKeyValue("secret", KeyValueBackend.KV_2))
                .thenReturn(kv);
        when(kv.get("apps/orders-api/payment-gateway"))
                .thenReturn(null);

        var provider = new VaultPaymentGatewaySecretProvider(operations);

        assertThrows(SecretMissingException.class, provider::current);
        verify(kv).get("apps/orders-api/payment-gateway");
    }
}
```

You can add tests where `VaultResponse.getData()` contains all three fields to verify mapping, tests with blank or numeric `api-key` to assert `SecretContractException`, and tests where Vault throws `VaultException` to assert `SecretReadException`. Use mocks only to test the **adapter contract**, never claim network or auth is tested.

## 11. Integration Testing with a Real Vault: What to Verify

Integration tests must use a **test-only Vault instance** with KV v2 mounted at `secret/` and a restricted workload identity or test token. Never use a root token when testing policies.

Prepare an illustrative fixture on the test Vault:

```bash
# Prerequisite: VAULT_ADDR and test Vault authentication are configured.
# Dummy data; never use real payment gateway accounts.
vault kv put -mount=secret apps/orders-api/payment-gateway \
  client-id=merchant-test-001 \
  api-key=dummy-rotate-me \
  signing-key=dummy-signing
```

JUnit 5 example assuming Spring Boot has configured `VaultOperations` against the test Vault:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PaymentGatewaySecretProviderIT {

    @Autowired PaymentGatewaySecretProvider provider;

    @Test
    void loadsCompleteContractFromKvV2() {
        PaymentGatewayCredentials value = provider.current();

        assertEquals("merchant-test-001", value.clientId());
        assertEquals("dummy-rotate-me", value.apiKey());
        assertEquals("dummy-signing", value.signingKey());

        // toString must not contain sensitive values.
        assertEquals("PaymentGatewayCredentials[REDACTED]",
                value.toString());
    }
}
```

The test intentionally uses a **static fixture in an isolated environment**. If tests run in parallel, use a per-run mount/prefix and configure the adapter with the test-provisioned path; never let concurrent pipelines overwrite or delete another run's path.

### 11.1. Integration Test Matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| I01 | Complete KV v2 secret | Returns object with exact `clientId`, `apiKey`, `signingKey` |
| I02 | Secret path does not exist | `SecretMissingException`, never returns null |
| I03 | Secret missing or blank `api-key` | `SecretContractException` |
| I04 | Secret field has wrong type | Rejected; no unsafe casting |
| I05 | Workload token with `read` on exact path | Reads fixture successfully |
| I06 | Token lacking `read` | Fails with `403`/exception; **never bypass with root token** |
| I07 | Wrong mount or KV v1/KV v2 mismatch | Clear error, no random path guessing |
| I08 | Vault timeout or temporarily unavailable | `SecretReadException`, controlled retry/backoff |
| I09 | Secret rotated from version 1 to 2 | Next read retrieves current version per KV v2 |
| I10 | API gateway client caching credentials | Client must refresh/replace, not only provider reading v2 |
| I11 | Client token expired/revoked | Re-authenticates via auth/session manager or raises error |
| I12 | Controller response/logs | Contains no plaintext secret, `VaultResponse`, or wrapping token |

**Key verification:** calling the provider again after an operator writes a new version and seeing new output is different from proving the **live gateway client is using the new credentials**. Tests must cover actual client/connection pool behavior when rotation is required.

### 11.2. Inspecting Stored Data on Mapping Failures

When a test fails due to field names or response shape, an operator can run `vault kv get -mount=secret ...` in the test environment. For KV v2, the raw HTTP response wraps data inside `data.data`, whereas `VaultKeyValueOperations.get(...).getData()` is normalized by Spring Vault's API. Avoid manually unwrapping `data.data` a second time when using the typed KV v2 API.

Never print real sensitive test data into CI output. If analysis is needed, log **field names and data types**, never values.

## 12. Common Architectural Mistakes and How to Fix Them

| Pitfall design | Consequence | Fix |
|---|---|---|
| Controller directly calls `vault.read(...)` | API leaks path/mount knowledge, risks writing secrets to responses | Controller calls service, service calls provider |
| Returning `Map<String,Object>` to domain | Field typos, runtime casts, tight coupling | Typed DTO/POJO validated inside the adapter |
| Returning `null` on Vault errors | NPEs or silent fallback to wrong credentials | Categorized exceptions and fail closed |
| Reading `secret/data/...` via KV typed API | Duplicated `data/`, hard to switch KV versions | Pass relative path only to `opsForKeyValue` |
| Public `GenericSecretProvider.get(path)` | Callers choose arbitrary paths, widening privileges and coupling | Business-specific contracts + path allowlist |
| Logging `record Credentials` directly | `record.toString()` can expose API keys | DTO with redacted `toString`, log redaction |
| Caching credentials indefinitely | Vault rotations never reach the application | TTL/refresh and end-to-end rotation tests |
| Running app with root token | Bypasses least privilege, cluster-wide risk | Workload auth with path-scoped policies |
| Treating KV v2 as leased like DB dynamic secrets | Broken rotation/expiration handling | Separate KV versioning from lease/token lifecycles |
| Testing only with mocked `VaultOperations` | Leaves ACLs, TLS, mounts, and networking untested | Integration tests against real Vault |
| Retrying all errors blindly | Retry storms, hides 403/schema failures | Categorize errors and bound retries |
| Modifying secrets directly from app | Hard to audit and sync across instances | Centralize rotation at Vault/secret owner |

What distinguishes a good provider is not line count, but **a clear, immutable, testable contract that stays stable as Vault infrastructure evolves**. The domain can swap in test implementations or another secret service without modifying core business logic.

## 13. Design Exercises and Suggested Answers

**Context:** A Spring Boot system has three modules: payments, email, and database access. Credentials live in KV v2; operations uses Kubernetes auth for services and wants to rotate secrets without leaking sensitive information.

1. Why do we need three contracts like `PaymentGatewaySecretProvider`, `MailCredentialProvider`, and `DatabaseCredentialProvider` instead of one generic API accepting a raw Vault path?
2. Trace the dependency path from `PaymentAuthorizationService` to the Vault adapter. Which layer needs to know about `secret/data`?
3. Design a DTO with `apiKey` and `signingKey` to reduce the risk of leaking secrets in logs. What drawback remains when using `String`?
4. A KV v2 secret is missing `signing-key` while the other two fields are present. Should you return null, use an empty string, or fail? Why?
5. A Pod receives `403` after deployment. Which Vault paths/policies/auth settings and namespaces do you check before widening permissions?
6. The operator rotated the API key in Vault, yet the gateway SDK still sends the old key. Which part of the operational lifecycle is the provider contract missing?
7. `LifecycleAwareSessionManager` successfully renewed the Vault token. Does it automatically refresh secrets cached inside the HTTP client?
8. You want to test "missing `api-key` field" and "token lacks permission" in two different test setups. What fixture does each test require?
9. If moving from KV v2 to dynamic credentials with a lease TTL, what metadata and lifecycle hooks must be added to the DTO/provider?
10. Propose a `readiness` evaluation criterion when the payment system strictly requires the secret and Vault is unavailable.

**Hints:** (1) typed business contracts, scoped permissions, and lower coupling; (2) domain interface in application, adapter in infrastructure, `secret/data` belongs strictly to HTTP KV v2 and is added by the library; (3) immutable class with redacted `toString`, `String` cannot be reliably wiped; (4) fail closed because incomplete credentials are invalid; (5) KV v2 `secret/data/...`, matching service account role/namespace, and `read` capability; (6) TTL/refresh/client replacement; (7) no; (8) unit test mapping with fake response and integration policy test with a narrowly scoped real token; (9) lease ID, `expiresAt`, renewal/revocation; (10) check business serviceability and return 503 when transactions cannot proceed safely.

## 14. Official References

- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1/v2 APIs, typed `VaultKeyValueOperations`, and versioned operations.
- [Spring Vault Javadoc — `VaultKeyValueOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html): `get(String)`, `get(String, Class<T>)`, `put`, `patch`.
- [Spring Vault Javadoc — `VaultOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html): `opsForKeyValue`, `opsForVersionedKeyValue`, and read/write APIs.
- [Spring Vault — Authentication methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html): workload auth, `SessionManager`, `LifecycleAwareSessionManager`, and token renewal.
- [Spring Vault — Secret Lease Container](https://docs.spring.io/spring-vault/reference/vault/lease-renewal.html): distinguishing static/dynamic secrets and lease management.
- [HashiCorp Vault — KV secrets engine version 2](https://developer.hashicorp.com/vault/docs/secrets/kv/kv-v2): versions, soft delete, CAS, retention, and secret lifecycle management.
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data/`, `metadata/`, `read`, and version routes.
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): `read`, `update` capabilities and the least-privilege principle.
- [Spring Cloud Vault](https://docs.spring.io/spring-cloud-vault/reference/): property-source/config integration for Spring applications.

> **Remember:** the secret provider layer should return **business-contract objects** and report categorized errors. Only the adapter knows the Vault mount, KV version, path, and field names; application services only consume validated data. Never confuse **Vault token/lease management** with **the lifecycle of credentials already loaded into application clients or caches**.
