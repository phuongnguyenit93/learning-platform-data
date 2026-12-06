# Designing a Secret Access Layer Around Business Needs

In the **Client Architecture** chapter, this lesson focuses on designing a secret access layer so a Java application using **Spring Vault** and **HashiCorp Vault** preserves a clean boundary between business logic and security infrastructure. Spring Vault provides `VaultOperations` / `VaultTemplate` to call Vault; good architecture determines **who can retrieve which secret, when it is fetched, when it must be refreshed, and how the application reacts when Vault fails**.

After this lesson, you can:

- Choose a secret access contract driven by use cases rather than letting business layers pass Vault paths directly.
- Map KV v2 secrets into domain types, validate required fields, and encapsulate errors.
- Wire adapters to `VaultOperations`, workload authentication, and least-privilege Vault policies.
- Determine caching, rotation, token/lease, failure-handling, and observability strategies based on secret characteristics.
- Unit-test the access layer independently and verify real configurations via integration tests.

## 1. Why build a dedicated secret access layer?

Suppose the `payment-api` service needs credentials for a payment gateway. A direct implementation often looks like this:

```java
// Anti-pattern: business code knows the mount, path, and Vault structure.
VaultResponse response = vaultOperations
        .opsForKeyValue("secret", KeyValueBackend.KV_2)
        .get("payments/prod/gateway");
String apiKey = (String) response.getData().get("apiKey");
```

This works when everything goes right, yet forces the service to know storage details: mount name, engine version, path, field names, missing-secret rules, and network failures. Other use cases may copy this snippet, interpret errors inconsistently, or accidentally log secret values. Migrating away from KV v2 to another backend forces changes across every use case.

A business-driven secret access layer places a **narrow contract** between use cases and Vault:

```mermaid
flowchart LR
    A["PaymentService<br/>business use case"] --> B["PaymentCredentialsProvider<br/>business contract"]
    B --> C["VaultPaymentCredentialsProvider<br/>infrastructure adapter"]
    C --> D["VaultOperations / VaultTemplate<br/>Spring Vault"]
    D --> E["HashiCorp Vault<br/>KV v2"]
    F["Workload auth<br/>and session management"] --> D
    G["Vault policy<br/>least privilege"] -. "enforces access" .-> E
```

The service simply requests `PaymentCredentials`; the adapter finds, reads, decodes the structure, and translates errors. Acquiring and renewing Vault tokens belongs to the authentication/session mechanism configured for Spring Vault. Vault policies enforce permissions server-side even if Java code calls the wrong path.

## 2. Designing from business characteristics

Before defining an interface like `SecretService`, determine **the secret type, purpose, lifecycle, and impact of missing data**. Different Vault operations carry very different semantics.

| Business need | Vault engine / mechanism | Contract to expose | What to control |
|---|---|---|---|
Calling partner API with static key pair | KV v2 | `PaymentCredentialsProvider.current()` | Schema, rotation, behavior during Vault outages
Connecting to database with temporary account | Database secrets engine | Leased credential/connection manager | TTL, renew/revoke, timely connection pool rotation
Encrypting or signing data | Transit | `DataProtectionService.encrypt(...)` / `sign(...)` | Keep keys inside Vault; control context and caller permissions
Issuing service certificates | PKI | `CertificateIssuer.issue(...)` | TTL, renewal cycle, secure private key handling
Customer/tenant-specific secret | KV or appropriate engine | `TenantCredentialProvider.forTenant(tenantId)` | Tenant authentication, validated path mapping, permission isolation

Avoid exposing a generic `getSecret(String vaultPath)` helper everywhere. It pushes path decisions onto callers, forces callers to know schemas, and makes application-level access auditing inconsistent. You may reuse an internal infrastructure adapter, yet **business-facing APIs should express domain intent**.

Questions to answer before writing code:

1. Is the secret a long-lived config value, a dynamically issued leased credential, or a cryptographic operation that never returns keys to the client?
2. Does the caller need to read per request, at startup, or when opening a new connection session?
3. Must a missing or expired secret block the transaction? Is any degraded behavior permitted?
4. What latency is acceptable? Are caching, TTLs, refresh, and concurrency limits needed?
5. Which workload owns access rights, and which environment holds the secret? Is tenant isolation required?

These decisions shape concrete interfaces, error policies, and refresh mechanisms. Avoid routing every secret through a single shared cache or passing raw `Map<String, Object>` structures down the call stack.

## 3. Designing a Java contract tied to the use case

Running example: `PaymentService` needs `apiKey` and `apiSecret` to call a payment gateway. A KV v2 secret can be structured as follows:

| Element | Illustrative value | Meaning |
|---|---|---|
Mount | `secret` | Where KV v2 is mounted in Vault
Logical path | `payments/prod/gateway` | Path **relative to the mount**
Data fields | `apiKey`, `apiSecret` | Schema the adapter must validate
Workload | `payment-api` | Runtime identity authenticated with Vault
Permission | `read` | Read access scoped strictly to the use case secret

This logical path comes from trusted adapter configuration, never directly from incoming request URLs or JSON payloads.

**Step 1 — declare the business interface.**

```java
public interface PaymentCredentialsProvider {
    PaymentCredentials current();
}
```

The name `current()` expresses intent to retrieve valid credentials per the provider's policy. It **does not guarantee** the value is always the latest server version: freshness depends on the caching/refresh strategy covered below.

**Step 2 — return a structurally validated type.**

```java
public final class PaymentCredentials {
    private final String apiKey;
    private final String apiSecret;

    public PaymentCredentials(String apiKey, String apiSecret) {
        if (apiKey == null || apiKey.isBlank()
                || apiSecret == null || apiSecret.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid payment gateway credentials");
        }
        this.apiKey = apiKey;
        this.apiSecret = apiSecret;
    }

    public String apiKey() {
        return apiKey;
    }

    public String apiSecret() {
        return apiSecret;
    }

    @Override
    public String toString() {
        return "PaymentCredentials[REDACTED]";
    }
}
```

Avoid default Java `record` classes for objects holding secrets unless you override `toString()`, because records auto-generate strings containing all fields. Java `String` values cannot be actively wiped from memory; minimize reference lifetimes and keep them out of error messages, traces, metric labels, and logs. Masking `toString()` is only one defense layer, not a substitute for comprehensive sensitive-data handling.

## 4. Implementing the adapter with Spring Vault KV v2

Spring Vault offers `VaultOperations` as its Vault operations interface and `VaultTemplate` as the standard implementation. For KV v2, use `opsForKeyValue(mount, KeyValueBackend.KV_2)` so Spring Vault handles KV v2 API details instead of manually building `/data/` URLs and unwrapping the HTTP `data` envelope.

**Step 3 — build the adapter.** The snippet below focuses on the read path; real applications can place each class in its own Java file.

```java
import java.util.Map;
import java.util.Objects;

import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

public final class VaultPaymentCredentialsProvider
        implements PaymentCredentialsProvider {

    private final VaultKeyValueOperations kv;
    private final String logicalPath;

    public VaultPaymentCredentialsProvider(
            VaultOperations operations, String mount, String logicalPath) {
        Objects.requireNonNull(operations, "operations");
        if (mount == null || mount.isBlank()
                || logicalPath == null || logicalPath.isBlank()) {
            throw new IllegalArgumentException("Missing secret path configuration");
        }
        this.kv = operations.opsForKeyValue(mount, KeyValueBackend.KV_2);
        this.logicalPath = logicalPath;
    }

    @Override
    public PaymentCredentials current() {
        final VaultResponse response;
        try {
            response = kv.get(logicalPath);
        } catch (VaultException ex) {
            // Never log the response, token, or secret contents.
            throw new SecretAccessException(
                    "Unable to access payment gateway credentials", ex);
        }

        if (response == null || response.getData() == null) {
            throw new SecretConfigurationException(
                    "Payment gateway credentials are not configured");
        }
        Map<String, Object> fields = response.getData();
        return new PaymentCredentials(
                requiredString(fields, "apiKey"),
                requiredString(fields, "apiSecret"));
    }

    private static String requiredString(
            Map<String, Object> fields, String name) {
        Object value = fields.get(name);
        if (!(value instanceof String)
                || ((String) value).isBlank()) {
            throw new SecretConfigurationException(
                    "Missing or invalid secret field: " + name);
        }
        return (String) value;
    }
}

class SecretAccessException extends RuntimeException {
    SecretAccessException(String message, Throwable cause) {
        super(message, cause);
    }
}

class SecretConfigurationException extends RuntimeException {
    SecretConfigurationException(String message) {
        super(message);
    }
}
```

Here:

- `mount` is the KV mount name (`secret`), and `logicalPath` is `payments/prod/gateway`. Do not pass `secret/data/payments/...` into `kv.get(...)`, since the KV v2 adapter prepends required API segments.
- `get(...)` returns `VaultResponse` when data exists; validate both empty responses and field types.
- Infrastructure failures and schema errors are separated: one indicates Vault communication/authorization trouble, while the other indicates secret configuration violates the domain contract.
- The example always requires both fields and never substitutes default authentication keys. If a secret is invalid, **fail closed** is appropriate for payment transactions.

Never wrap everything in `catch (Exception)` returning `null` or an empty string: that allows transactions to proceed in an unsafe state while erasing diagnostic signals.

**Step 4 — wire configuration at the composition root.**

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.vault.core.VaultOperations;

@Configuration
class PaymentVaultConfiguration {

    @Bean
    PaymentCredentialsProvider paymentCredentialsProvider(
            VaultOperations operations,
            @Value("${app.vault.kv-mount}") String mount,
            @Value("${app.vault.payment-path}") String path) {
        return new VaultPaymentCredentialsProvider(
                operations, mount, path);
    }
}
```

```yaml
app:
  vault:
    kv-mount: secret
    payment-path: payments/prod/gateway
```

The path is configuration metadata, while `apiKey` / `apiSecret` values remain solely inside Vault. Instead of hardcoding a `prod` path across all environments, inject the environment-specific path via deployment configuration.

This assumes a configured `VaultOperations` bean provided by Spring Vault or Spring Cloud Vault. When instantiating `VaultTemplate` manually, configure the endpoint, HTTPS, authentication/session manager, and timeouts before injecting. Never create a new `VaultTemplate` and perform a fresh login on every request.

**Step 5 — consume the contract in the service.**

```java
public final class PaymentService {
    private final PaymentCredentialsProvider credentialsProvider;
    private final PartnerPaymentClient partnerClient;

    public PaymentService(
            PaymentCredentialsProvider credentialsProvider,
            PartnerPaymentClient partnerClient) {
        this.credentialsProvider = credentialsProvider;
        this.partnerClient = partnerClient;
    }

    public PaymentResult charge(PaymentRequest request) {
        PaymentCredentials credentials = credentialsProvider.current();
        return partnerClient.charge(
                request, credentials.apiKey(), credentials.apiSecret());
    }
}
```

`PartnerPaymentClient`, `PaymentRequest`, and `PaymentResult` are illustrative payment-domain types. `PaymentService` has no Spring Vault imports, knows no Vault paths, and makes no KV v1/KV v2 decisions. Consequently, you can swap in a fake provider during unit tests or change secret retrieval without modifying payment logic.

## 5. Workload authentication and least privilege

Java code only works when Vault grants appropriate permissions. In Kubernetes, Vault's Kubernetes auth method lets workloads acquire Vault tokens via bound service accounts and roles. **Spring Cloud Vault** configuration example:

```yaml
spring:
  cloud:
    vault:
      uri: https://vault.internal.example:8200
      authentication: KUBERNETES
      kubernetes:
        role: payment-api
```

This assumes Vault has the Kubernetes auth method configured, role `payment-api` bound to the expected service account/namespace, and the workload able to read its service account token per environment setup. Ensure TLS connections are verified; never disable certificate verification to work around environment issues. On VMs or other clouds, consider AppRole or corresponding workload/identity auth methods; never hardcode a long-lived Vault token in source code.

With KV v2 mounted at `secret`, the minimal policy to read only this example credential is:

```hcl
path "secret/data/payments/prod/gateway" {
  capabilities = ["read"]
}
```

This policy applies to the **actual KV v2 API path** (including `data`). Conversely, `kv.get(...)` in Java takes the logical path **without** that segment. The two paths serve two different layers.

Do not grant `list` on `secret/metadata/*`, `create`, `update`, or `delete` if the use case only needs to read one key. Each environment and workload should have separate roles and policies. If a rotation workflow uses another workload to write secrets, `payment-api` needs no write permissions.

## 6. Choosing read timing and caching policy

`current()` may read from Vault every time or serve from cache. No single approach fits every secret; choose based on latency budgets, request volume, rotation frequency, and availability targets.

| Strategy | Suitable when | Trade-offs |
|---|---|---|
Read Vault on demand | Low call volume, need updates quickly, can depend on Vault per request | Higher latency and Vault load; requests fail if Vault is unavailable
Short-lived TTL cache | High traffic, bounded rotation visibility delay is acceptable | May serve stale values within TTL; must manage invalidation and refresh
Load at startup + active refresh | Secret mandatory across all instances, designed operational rotation workflow | Must handle refresh failures, readiness, and cross-instance sync after rotation

When designing a cache, answer explicitly:

- What is the **maximum allowed staleness**? Cache TTL must be shorter than the grace window during which old credentials stay valid on rotation, plus a safety margin.
- Which keys may be cached? Permit only configured paths; in multi-tenant systems, bind cache keys to the authenticated tenant.
- When multiple requests hit a cache miss simultaneously, should fetches coalesce to avoid request spikes to Vault?
- If refresh fails, is using the previous value allowed? That is valid only if the partner still accepts old credentials and business policy permits it.
- On shutdown or eviction, do copies of the secret linger in thread-locals, logs, dumps, or long-lived objects?

Crucially, **KV v2 and leased dynamic secrets do not share the same lifecycle**. A KV v2 value is versioned and does not inherently carry a renewable lease. Database secrets engine credentials typically include a TTL, lease ID, and renew/revoke semantics. Never apply the same arbitrary cache TTL to both. For dynamic credentials, use proper lease management (such as `SecretLeaseContainer` with Spring Vault) and ensure connection pools rotate credentials on expiry/rotation schedules.

The Vault token used to access secrets also has a lifetime and may be renewed or revoked; the session manager or Spring Cloud Vault must manage that lifecycle. Never reuse a workload JWT as a Vault token, store raw tokens in business singletons, or treat credential caching as a substitute for session management.

## 7. Errors and application behavior

How the application responds when Vault returns no data is part of the business contract. Distinguish **missing secret**, **invalid schema**, **insufficient permissions**, and **transient failures** instead of collapsing everything into `null`.

| Situation | Meaning | Recommended handling |
|---|---|---|
KV path does not exist | Secret has not been provisioned | Report configuration error; never fabricate secrets or fall back to defaults
Missing `apiKey` / `apiSecret` | Vault entry violates schema | Stop affected use case; alert configuration issue with field name, never log values
Vault returns `403` permission error | Wrong workload/role/policy or invalid token | Classify as auth/authorization error and alert ops; never retry continuously to bypass permissions
Timeout, connection drop, transient server error | Vault or network may recover | Bounded retry with backoff and jitter if operation is safe; circuit break if needed
Secret rotated, partner rejects old key | Cache unrefreshed or rollout out of sync | Invalidate cache per rotation workflow; verify overlap validity window
Leased credential revoked/expired | Connections using old credential may fail | Re-issue via lease manager and recreate/swap connection pool

The adapter example above separates general access failures from configuration errors. In production, you can **classify HTTP status/causes** from Spring Vault exceptions in the infrastructure layer to produce meaningful telemetry codes and retry decisions; prevent sensitive details from surfacing in client-facing HTTP responses.

For payments, you cannot return a dummy credential and keep calling partner APIs. For an optional feature (such as non-critical report export), temporarily disabling that feature may be acceptable per business rules. Two use cases warrant two error policies even when sharing Spring Vault.

## 8. Observability, operations, and data protection

To troubleshoot issues without exposing secrets, emit **payload-free signals**:

- Secret read successes/failures tagged by **bounded use-case code** (e.g., `payment-gateway`), error category, and environment.
- Vault read latency and cache hit/miss ratios if cached.
- Token renewal/authentication status and lease renewal/revocation status for dynamic credentials.
- Timestamp of last successful refresh, age of the active credential version, and consecutive refresh failures.
- Alerts on spikes in permission errors, schema errors, timeouts, or secrets nearing staleness limits.

Never use secret values, tokens, raw Vault responses, user-supplied tenant paths, or sensitive ciphertexts as metric labels. Avoid `log.debug(response)`, printing Vault exception bodies to public logs, or placing secrets in URLs, message queues, business audit events, or HTTP errors. When tracing is enabled, scrub headers like `X-Vault-Token` and request/response payloads before exporting spans.

For rotation, run a verified procedure: issue new credentials, update Vault, ensure providers/caches observe the new value, verify downstream acceptance, then revoke old credentials after an agreed overlap window. Test staggered updates when multiple `payment-api` instances refresh asynchronously.

## 9. Testing across each boundary

**Adapter unit tests** need no live Vault. Mock `VaultOperations` and `VaultKeyValueOperations` to verify mapping from the data map to `PaymentCredentials`. Example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

class VaultPaymentCredentialsProviderTest {
    @Test
    void readsAndValidatesPaymentCredentials() {
        VaultOperations vault = mock(VaultOperations.class);
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);
        when(vault.opsForKeyValue("secret", KeyValueBackend.KV_2))
                .thenReturn(kv);

        VaultResponse response = new VaultResponse();
        response.setData(Map.of(
                "apiKey", "test-key",
                "apiSecret", "test-secret"));
        when(kv.get("payments/prod/gateway")).thenReturn(response);

        PaymentCredentials credentials =
                new VaultPaymentCredentialsProvider(
                        vault, "secret", "payments/prod/gateway")
                        .current();
        assertEquals("test-key", credentials.apiKey());
        assertEquals("test-secret", credentials.apiSecret());
        verify(kv).get("payments/prod/gateway");
    }
}
```

Valuable follow-up unit tests include: `kv.get(...)` returning `null`; missing field; wrong field type; `VaultException` thrown; `toString()` redacting secrets; service depending solely on the provider interface. Mocking Vault's HTTP wire details is unnecessary in this unit test because Spring Vault handles the protocol.

**Integration tests** should run against an isolated test Vault (e.g., a Vault container), configuring a KV v2 mount, policies, and auth, then verifying:

1. Successful read by logical path; confirm the adapter does not mishandle `data/`.
2. A workload with `read` permission reads the intended key; reading other keys or writing is denied.
3. Deleting/hiding a key or breaking schema causes the app to return expected errors without leaking values.
4. After updating the KV version, the new value surfaces within the app's refresh/cache SLA.
5. When Vault times out or becomes unresponsive, retry counts, latency, and alerts match policy.
6. With dynamic secrets, expire/revoke a lease and verify new connections never reuse expired credentials.

Test secrets must be dummy data. Test accounts and policies must be isolated from production, and test tokens/leases must be revoked during teardown.

## 10. Common design mistakes

| Poor design | Consequence | Fix |
|---|---|---|
Use case injects `VaultTemplate` directly | Coupled to paths, schema, engine version | Inject `PaymentCredentialsProvider` interface
Utility `getSecret(path)` exposed codebase-wide | Arbitrary access; hard to audit by domain | Split domain-specific providers with paths from trusted config
Read once at startup with no refresh on rotation | Keeps using revoked keys | Design TTL/refresh or controlled restarts
Cache dynamic credentials indefinitely | Uses expired leases | Bind lifecycle to TTL and lease manager
Mix `mount` and KV v2 API path | `404` even though secret exists | `opsForKeyValue(mount, KV_2).get(logicalPath)`
Log entire `VaultResponse` | May expose credentials | Log error code, use case, and timing; never payloads
Policy `secret/*` with write/delete rights | Workload holds excess privileges | Narrow to `read` on exact `secret/data/...`
Use fallback default key on Vault error | Wrong access, leaks, or bypassed controls | Fail closed for critical transactions

## 11. Practice exercise: designing two more providers

**Scenario A — Partner webhook secret.** A service needs a secret to verify webhook signatures. Propose a `WebhookSigningSecretProvider` interface, a schema with field `signingSecret`, rotation rules (optionally supporting current and previous keys concurrently during a brief window), and how to test signatures without logging the secret. Explain why a TTL cache is more or less suitable than reading Vault on every webhook.

**Scenario B — Dynamic PostgreSQL account.** A service acquires leased username/password pairs from Vault's Database secrets engine. Describe which components own the lease and connection pool, what happens when credentials expire, and which Vault permissions are required. Show why you cannot simply reuse `VaultPaymentCredentialsProvider` and cache results indefinitely.

A solid design demonstrates: **interfaces driven by business needs**, isolated Spring Vault adapters, **controlled secret paths and policies**, lifecycles matched to secret types, classified errors enabling sound application decisions, and tests verifying all of these properties.
