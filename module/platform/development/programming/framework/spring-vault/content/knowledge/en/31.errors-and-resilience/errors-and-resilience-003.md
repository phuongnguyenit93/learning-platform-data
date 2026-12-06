# Missing Secrets, Wrong Mounts, and KV Version Mismatches

> **Spring Vault — Errors and Resilience.** A Java application accessing HashiCorp Vault via `VaultTemplate` or `VaultOperations` may receive `null`, HTTP `404`, `403`, or an exception when reading a secret. Those symptoms **are not synonymous** with the key never having existed. You must distinguish between **a secret with no readable value**, **the wrong secrets engine mount**, **the application selecting the wrong KV v1/v2 backend**, **missing policy permissions**, **deleted KV v2 versions**, and **temporary Vault outages**. This lesson walks through evidence-based diagnosis, writing a Java adapter with typed error classification, controlled retries, and testing against a real Vault instance.

## 1. Objectives and Context

After this lesson, you will be able to:

1. Explain accurately why mount, key path, KV v1/v2, and raw API routes are distinct concepts.
2. Distinguish a missing secret from a `404` caused by the wrong endpoint, wrong mount, wrong engine version, or permission masking.
3. Inspect KV v2 versions that are soft-deleted, destroyed, or not yet created via metadata when authorized.
4. Use `VaultOperations.opsForKeyValue(mount, KeyValueBackend.KV_2)` with a **relative** path instead of inconsistently concatenating `data/`.
5. Translate Vault errors into business contracts: missing required secret, invalid schema, access error, infrastructure error.
6. Decide when retrying is allowed and when execution must halt (*fail closed*).
7. Write dedicated tests for missing keys, wrong mounts, KV version mismatches, ACL denials, and timeouts/5xx responses.

Running example: `orders-api` needs to read a payment gateway `api-key` from Vault. The expected mount is `secret/`, **KV version 2**, logical key `apps/orders-api/payment`. All example keys use dummy values, with no real credentials.

## 2. Before Changing Code: Understand the Four Addressing Layers

A KV read request spans multiple layers. A mistake in any single layer can look like a missing secret.

| Layer | Sample Value | Who Is Responsible |
|---|---|---|
| Vault server | `https://vault.example.internal` | Endpoint configuration, TLS, DNS, HA |
| Vault namespace (if used) | `team-a` | Vault Enterprise/HCP and client configuration |
| Secrets engine mount | `secret/` | Operator enabling the KV engine and specifying its version |
| Relative key path | `apps/orders-api/payment` | Owner of the `orders-api` secret contract |

The same logical key maps to different raw HTTP routes:

| Actual Engine at Mount `secret/` | HTTP GET for Secret | Spring Vault Typed Operation |
|---|---|---|
| KV v1 | `GET /v1/secret/apps/orders-api/payment` | `opsForKeyValue("secret", KV_1).get("apps/orders-api/payment")` |
| KV v2 | `GET /v1/secret/data/apps/orders-api/payment` | `opsForKeyValue("secret", KV_2).get("apps/orders-api/payment")` |

The `data/` segment is a **technical detail of the KV v2 HTTP API**. When calling the typed API, Spring Vault prepends this segment automatically. Do not write:

```java
// Wrong: passed mount "secret" and KV_2, yet still passed the raw route.
vaultOperations.opsForKeyValue("secret", KeyValueBackend.KV_2)
        .get("secret/data/apps/orders-api/payment");
```

The right way is:

```java
VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponse response = kv.get("apps/orders-api/payment");
```

Routing diagram:

```mermaid
flowchart LR
    A["Java orders-api"] --> B["VaultOperations"]
    B --> C["Mount: secret"]
    C --> D{"Backend version"}
    D -->|"KV v1"| E["GET /v1/secret/apps/..."]
    D -->|"KV v2"| F["GET /v1/secret/data/apps/..."]
    E --> G["Vault KV data"]
    F --> G
```

A folder named `secret/` in the application does not prove Vault has a mount by that name; a mount named `kv/` does not prove it is KV v1. Only the actual engine configuration metadata confirms it.

## 3. KV v1 and KV v2: More Differences Than Just `data/`

Both KV modes store key/value pairs, but differ in paths, responses, and lifecycles.

| Property | KV v1 | KV v2 |
|---|---|---|
| Read route | `<mount>/<key>` | `<mount>/data/<key>` |
| Raw response | `data` contains secret fields | `data.data` contains fields; `data.metadata` contains version info |
| History/versions | Does not retain versions like KV v2 | Retains version history up to configured limits |
| CAS | No KV v2 version CAS | Supports compare-and-set on writes by version |
| Soft-delete / undelete | No versions to restore like KV v2 | Supports soft-delete and undelete for non-destroyed versions |
| Metadata/version | No KV v2 equivalent endpoint | `<mount>/metadata/<key>` |
| Listing keys | LIST on KV v1 path | LIST on `<mount>/metadata/<prefix>` |
| Read policy | `<mount>/<key>` | `<mount>/data/<key>` |

Raw KV v1 JSON:

```json
{
  "data": {
    "api-key": "dummy-key-for-testing"
  }
}
```

Illustrative raw KV v2 JSON:

```json
{
  "data": {
    "data": {
      "api-key": "dummy-key-for-testing"
    },
    "metadata": {
      "version": 2,
      "created_time": "2026-11-25T10:00:00Z",
      "deletion_time": "",
      "destroyed": false
    }
  }
}
```

`VaultKeyValueOperations.get(...)` understands KV v2's structure and returns `VaultResponse.getData()` as **the map of secret fields**. When using the typed API, do not unwrap `data.data` a second time as in raw JSON, because those are two different abstraction layers.

## 4. What Do HTTP 404, 403, and `null` Tell You?

No single symptom guarantees that a secret was never provisioned.

| Symptom | Possible Causes | Action |
|---|---|---|
| `kv.get(path) == null` | No readable data at that path/version; some 404 errors may be mapped to `null` by the client | Verify mount, engine version, and ACL before treating as missing |
| HTTP `404` | Missing key, wrong route, wrong mount, KV version mismatch, deleted/destroyed version; Vault can mask state with 404 | Gather configuration and version evidence |
| HTTP `403` | Token/policy cannot read the path; wrong endpoint/namespace permissions | Match workload identity and ACL route |
| HTTP `400` / `405` | Invalid body/route/HTTP method; backend does not support the operation | Check version and technical path |
| HTTP `401` or invalid token | Auth failure, expired/revoked token or session | Check auth method and token lifecycle |
| HTTP `5xx` / timeout | Vault sealed, HA/failover, connectivity, overload, or downstream | Bounded retry with backoff |
| HTTP `200` but missing field | Secret exists, **schema violates business contract** | Stop dependent flow and fix data |
| TLS/x509 error | Java does not trust the server certificate or hostname mismatches | Fix TLS trust; do not disable verification |

HashiCorp describes Vault's HTTP `404` as "invalid path" and in some cases **it may be used to avoid disclosing resource or permission state**. Therefore, do not write:

```java
// Flawed logic: you cannot infer data never existed from every 404.
// catch (HttpClientErrorException.NotFound e) { createDefaultKey(); }
```

Nor should you self-heal with "if `secret/` fails, try reading `secret-prod/`": once a workload has an assigned data source, falling back to another mount can read the wrong environment and violate isolation boundaries.

## 5. Step-by-Step Diagnostic Runbook

```mermaid
flowchart TD
    A["Secret read failed"] --> B["Vault URL + TLS + namespace"]
    B --> C["Workload token + auth method"]
    C --> D["Operator-confirmed mount"]
    D --> E["Actual KV_1 or KV_2"]
    E --> F["Correct HTTP route and relative path?"]
    F --> G["Read policy on exact route?"]
    G --> H["Key/version active, soft-deleted, destroyed?"]
    H --> I["Secret JSON matches schema?"]
    I --> J{"Transient or config/data?"}
    J -->|"Transient"| K["Timeout + bounded retry"]
    J -->|"Config/data"| L["Fail closed + alert + fix source"]
```

### Step 1 — Verify Vault Address, Namespace, and Identity

Use approved deployment metadata to verify the Vault address Spring Vault actually connects to. In Vault Enterprise namespaces, the same mount name in two namespaces can point to completely different data. `vault status` confirms the server can accept requests, but **does not prove the runtime token has permission to read the key**.

Never place `X-Vault-Token`, SecretID, response bodies, or plaintext secrets into tickets, metrics, or logs.

### Step 2 — Identify Mount and KV Version Using an Operator Identity

On a lab Vault or an environment authorized by operations:

```bash
vault status
vault secrets list -detailed
```

Illustrative output:

```text
Path               Type    Options
----               ----    -------
secret/            kv      map[version:2]
legacy-secret/     kv      map[version:1]
```

Check the **exact path** and `options.version`. Workloads that only read a single secret usually should not have permission to list all mounts. Engine configuration metadata is a trusted deployment input, not something guessed at runtime from exceptions.

### Step 3 — Read the Key on the Right Mount Without Manually Assembling Technical Segments

The CLI uses explicit mount flags:

```bash
# Read test data from the verified KV v2 mount.
vault kv get -mount=secret apps/orders-api/payment

# KV v2 only: read a specific version when authorized.
vault kv get -mount=secret -version=1 apps/orders-api/payment
```

If Vault CLI succeeds while Java fails, check whether the operator CLI is using a **higher-privileged identity**, a different namespace, or whether the CLI auto-detected the KV API while Java is pinned to `KV_1`.

Raw HTTP route comparison:

```text
KV v1: GET /v1/secret/apps/orders-api/payment
KV v2: GET /v1/secret/data/apps/orders-api/payment
```

### Step 4 — Check Policies for the **Exact** Route

KV v1 read-only policy for the key:

```hcl
path "secret/apps/orders-api/payment" {
  capabilities = ["read"]
}
```

KV v2 read-only policy for data:

```hcl
path "secret/data/apps/orders-api/payment" {
  capabilities = ["read"]
}
```

If an operator needs to inspect version history, that is a **separate** permission:

```hcl
path "secret/metadata/apps/orders-api/payment" {
  capabilities = ["read"]
}
```

Do not grant `list`, `update`, `delete`, `sudo`, or mount-wide read permissions to a workload that only needs one key. A valid KV v1 policy on `secret/apps/...` **does not automatically apply** to KV v2 at `secret/data/apps/...`.

## 6. KV v2: "Unreadable" Does Not Always Mean "Never Existed"

KV v2 keeps bounded version history. A key can have metadata and versions while the default version no longer has readable data.

| Version State | Indicator | Meaning |
|---|---|---|
| Key never created | No data or metadata for the key | Could be a provisioner or path issue |
| Active version exists | `destroyed=false` and `deletion_time` empty | Readable if policy permits |
| Soft-deleted | `deletion_time` non-empty | Not destroyed; can be undeleted with proper permissions |
| Destroyed | `destroyed=true` | Version data has been permanently destroyed |
| Key metadata deleted | Key and all history deleted | Version API cannot restore the key |
| Version pruned by retention | Older version beyond `max_versions` | Cannot assume infinite historical versions |

Raw HTTP for data and metadata:

```text
GET /v1/secret/data/apps/orders-api/payment
GET /v1/secret/metadata/apps/orders-api/payment
```

The first API reads data; the second reads metadata under a separate permission. If `data` is unreadable, an authorized operations identity can inspect metadata to distinguish *deleted* from *destroyed*.

**Do not let the application auto-undelete just because a request got 404.** A version may have been deleted to contain a compromised credential. Restoring or reading an older version must be approved by the secret owner after confirming the version is still valid and not revoked due to a security incident.

## 7. A Spring Vault Adapter Built Around Business Contracts

A good provider returns a **valid API key** or a **domain-specific error**. It does not leak raw `VaultResponse` to controllers, and it does not conflate missing secrets with network failures.

### 7.1. Provider Contract and Exceptions

```java
// GatewaySecretProvider.java
public interface GatewaySecretProvider {

    /**
     * Returns the current API key; never returns null.
     * Failures are represented by dedicated exceptions.
     */
    String currentApiKey();
}
```

```java
// Place each public class in its own .java file.
public class SecretNotFoundException extends RuntimeException {
    public SecretNotFoundException(String message) {
        super(message);
    }
}

public class SecretContractException extends RuntimeException {
    public SecretContractException(String message) {
        super(message);
    }
}

public class SecretReadFailureException extends RuntimeException {
    public SecretReadFailureException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

`SecretNotFoundException` only describes "**a required secret has no usable data**" within the configured and verified adapter scope. Do not treat this exception as forensic proof that "the key never existed".

### 7.2. Reading KV v2 via the Right Route and Validating Schema

```java
import java.util.Map;

import org.springframework.stereotype.Component;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Component
public final class VaultGatewaySecretProvider
        implements GatewaySecretProvider {

    private static final String MOUNT = "secret";
    private static final String KEY = "apps/orders-api/payment";

    private final VaultKeyValueOperations kv;

    public VaultGatewaySecretProvider(VaultOperations vault) {
        // Version and mount are pre-verified deployment contracts.
        this.kv = vault.opsForKeyValue(MOUNT, KeyValueBackend.KV_2);
    }

    @Override
    public String currentApiKey() {
        VaultResponse response;

        try {
            response = kv.get(KEY);
        } catch (VaultException ex) {
            // 403, 5xx, wrong mount, auth, and API errors may
            // appear in the cause. Do not turn everything into a missing secret.
            throw new SecretReadFailureException(
                    "Required Vault configuration is not readable", ex);
        }

        if (response == null || response.getData() == null) {
            throw new SecretNotFoundException(
                    "Required payment configuration has no readable value");
        }

        Map<String, Object> fields = response.getData();
        Object raw = fields.get("api-key");

        if (!(raw instanceof String key) || key.isBlank()) {
            throw new SecretContractException(
                    "Payment configuration field api-key is absent/invalid");
        }
        return key;
    }
}
```

This sample uses Java 17+ pattern matching `instanceof`. If your project uses an older Java version, rewrite the type check using compatible syntax. Also adjust transport exception handling if your actual Spring Vault and HTTP client versions throw exceptions outside `VaultException`. Do not catch `RuntimeException` broadly around business mapping and classify everything as a network error.

**Do not assume `kv.get(KEY) == null` always has one single root cause.** For a service requiring a secret, `null` is translated into *no usable value* in the contract; confirming that mount/version/ACL are correct is a configuration prerequisite verified separately.

### 7.3. Why Prefer the Typed API Over Raw `VaultOperations.read`?

Spring Vault provides:

```java
VaultKeyValueOperations v1 = vault.opsForKeyValue(
        "legacy-secret", KeyValueBackend.KV_1);

VaultKeyValueOperations v2 = vault.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

// Same relative key path; the library builds different raw API routes.
VaultResponse old = v1.get("apps/orders-api/payment");
VaultResponse current = v2.get("apps/orders-api/payment");
```

If you need to explicitly read/write versions, CAS, or KV v2 metadata, consider `VaultVersionedKeyValueOperations` instead of forcing business code to assemble `data/`, `metadata/`, and `?version=` manually.

### 7.4. Never Leak Credentials via Logs or Exceptions

Avoid:

```java
// Wrong: exposing secrets directly to logs or HTTP responses.
// log.info("Vault data={}", response.getData());
// return ResponseEntity.ok(provider.currentApiKey());
```

Keep logging structured:

```java
log.warn("Payment secret is unavailable; errorType={}",
        ex.getClass().getSimpleName());
```

Internal logs can include filtered error codes, operations, and correlation IDs. Never pass raw responses, `Vault token`, API keys, stack traces with sensitive contents, or raw HTTP client internals back to end users.

## 8. Retry Classification: Transient Error or Contract Error?

Reading a secret is in principle retryable, but only after classifying the cause. Retrying does not make a wrong mount right.

| Incident Type | Retry? | Reason |
|---|---|---|
| Transient connection reset/timeout | Yes, **bounded** | May be a temporary infrastructure glitch |
| Vault 500/502/503 | Yes, with backoff and total time cap | Server temporarily unavailable |
| 429 / overload | Honor Retry-After/policy, limit concurrency | Avoid creating a retry storm |
| 412 eventual consistency (if applicable) | Bounded | Data may not have converged yet |
| 401/403 | Do not continuously retry reads | Must inspect auth/role/policy |
| 404 / wrong KV route / wrong mount | Do not retry indefinitely | Must verify config/secret lifecycle |
| 400/405 | No | Usually an invalid request/operation |
| Missing `api-key` / invalid schema | No | Data or contract must be fixed |
| TLS hostname/certificate mismatch | Do not bypass | Fix truststore/certificate through proper channels |

Skeleton Resilience4j configuration example:

```yaml
resilience4j:
  retry:
    instances:
      vaultKvRead:
        maxAttempts: 3
        waitDuration: 200ms
  circuitbreaker:
    instances:
      vaultKvRead:
        slidingWindowSize: 10
        failureRateThreshold: 50
```

This snippet is **not sufficient** on its own for production: add predicates identifying transient failures by exception/status code, deadline caps, jitter, and metrics. Marking every `SecretReadFailureException` as retryable would also retry `403`, adding pointless load.

**Session manager** can manage the Vault client token lifecycle per auth method, but cannot repair a broken policy. If a token is revoked or reaches its max TTL, the application needs proper workload re-authentication—never supply a root token as a bypass.

### Caching and Fallback

A new KV v2 version **does not automatically update** a Java client holding an API key in RAM. Caching is appropriate only with explicit TTLs, stale-use rules, revocation policies, and refresh procedures. Never keep using cached credentials when a secret was revoked/deleted by its owner due to a security incident. Never put fallback API keys in `application.yml`.

## 9. Startup, Readiness, and Operational Observability

A mount/version mismatch can be detected **before** serving traffic if deployment validates engine metadata and credential schemas. Runtime checks should be lightweight and avoid aggressive polling.

| State | Recommended Behavior |
|---|---|
| STARTING | Vault auth and required secrets not yet verified; reject requests depending on secrets |
| READY | Secret read and schema validation succeeded; business client holds valid credentials |
| DEGRADED | Vault temporarily failing; continue only if cache policy allows, within time bounds |
| NOT_READY | Wrong mount/version, missing secret, wrong policy, or invalid schema |

Monitoring should track: read successes/failures by **error category**, HTTP status, p50/p95 latency, retry counts, circuit breaker state, token renew/re-login failures, and secret contract failures. Do not put dynamic paths containing PII into metric labels; use allowlisted logical secret names such as `payment-gateway`.

Avoid exposing secrets engine details, version metadata, tokens, or raw error messages on public health endpoints. Those belong in authorized internal diagnostics.

## 10. Integration Testing with Two Independent Mounts

Unit tests verify mapping and exceptions, but **do not prove** routes, mount versions, Vault ACLs, soft deletes, or HTTP statuses on a real server. Use a dev/test Vault with dummy data and avoid touching production mounts.

### 10.1. Preparing KV v1 and KV v2 Fixtures

In a **test-only** Vault, an operator runs:

```bash
vault secrets enable -path=kv1-it -version=1 kv
vault secrets enable -path=kv2-it -version=2 kv

vault kv put -mount=kv1-it integration/payment api-key=dummy-v1
vault kv put -mount=kv2-it integration/payment api-key=dummy-v2

vault secrets list -detailed
```

Both mounts share the relative key `integration/payment` while using different raw routes.

### 10.2. JUnit 5 Verifying Matching Backends

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@SpringBootTest
class KvBackendVersionIT {

    @Autowired VaultOperations vault;

    @Test
    void readsKvV1WithMatchingBackend() {
        VaultKeyValueOperations kv =
                vault.opsForKeyValue("kv1-it", KeyValueBackend.KV_1);

        VaultResponse response = kv.get("integration/payment");

        assertNotNull(response);
        assertEquals("dummy-v1", response.getData().get("api-key"));
    }

    @Test
    void readsKvV2WithMatchingBackend() {
        VaultKeyValueOperations kv =
                vault.opsForKeyValue("kv2-it", KeyValueBackend.KV_2);

        VaultResponse response = kv.get("integration/payment");

        assertNotNull(response);
        assertEquals("dummy-v2", response.getData().get("api-key"));
    }
}
```

This test requires a Spring context configured to connect/authenticate to the lab Vault instance. The names `kv1-it` and `kv2-it` come from **fixtures with verified versions**, not a rule for guessing versions from digits in mount names.

### 10.3. Mandatory Failure Test Matrix

| ID | Setup | Expectation |
|---|---|---|
| K01 | Valid KV v1/path/read ACL | Returns `dummy-v1` |
| K02 | Valid KV v2/path/read ACL | Returns `dummy-v2` |
| K03 | KV v2 key not yet created | Provider reports missing once config/ACL are verified |
| K04 | Nonexistent mount | Route/config error; do not assume key never existed |
| K05 | Calling `KV_1` on a KV v2 mount | Fails; do not fall back to another engine |
| K06 | Calling `KV_2` on a KV v1 mount | Fails; do not add/strip `data/` in the service |
| K07 | Token missing `read` on KV v2 `data/` | Permission error; do not return fake credentials |
| K08 | KV v2 latest version soft-deleted | Unreadable via data route; metadata explains when authorized |
| K09 | KV v2 version destroyed | Cannot undelete; recover only via backup/rotation process |
| K10 | Secret has `api-key` = null/number | Contract error; do not coerce types |
| K11 | Expired token or wrong namespace | Must not be marked as a missing secret |
| K12 | Vault 5xx/timeout | Bounded retry/backoff and alert |
| K13 | Secret rotated while client cache holds old value | Detect staleness, verify refresh against SLA |
| K14 | Concurrent requests retrying while Vault overloaded | Do not create a retry storm |

### 10.4. Unit Test for the `null` Branch

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.core.VaultOperations;

class VaultGatewaySecretProviderTest {

    @Test
    void missingValueIsAnExplicitFailure() {
        VaultOperations vault = mock(VaultOperations.class);
        VaultKeyValueOperations kv = mock(VaultKeyValueOperations.class);

        when(vault.opsForKeyValue("secret", KeyValueBackend.KV_2))
                .thenReturn(kv);
        when(kv.get("apps/orders-api/payment")).thenReturn(null);

        GatewaySecretProvider provider = new VaultGatewaySecretProvider(vault);

        assertThrows(SecretNotFoundException.class, provider::currentApiKey);
    }
}
```

Mockito only proves application branching; it cannot test an actually misconfigured mount. Run separate integration tests before concluding that configuration and policies work against Vault.

## 11. Two Real-World Investigation Scenarios

### Scenario A — CLI Works, Java Fails After KV Upgrade

An operator runs `vault kv get -mount=secret apps/orders-api/payment` successfully, while legacy Java code:

```java
vaultOperations.read("secret/apps/orders-api/payment");
```

throws an error. The likely cause is that the mount was upgraded from KV v1 to KV v2 while Java still calls the old raw route. Switch to:

```java
vaultOperations.opsForKeyValue(
        "secret", KeyValueBackend.KV_2)
        .get("apps/orders-api/payment");
```

Also audit policies: a `read` permission previously on `secret/apps/...` must be updated for `secret/data/apps/...`. An operator identity succeeding **does not** guarantee the application token can read it.

### Scenario B — After Rotation, Secret Appears to Vanish

An application fails after deployment; the operator sees the KV v2 key still has metadata, but the latest version was soft-deleted during a rollback step. The right analysis is:

1. Verify endpoint, namespace, mount, and engine version.
2. Verify data read and metadata read policies for an **appropriate identity**.
3. Inspect history/versions: which versions are deleted/destroyed, and which remain usable?
4. Confirm with the secret owner whether the credential was intentionally revoked or accidentally rolled back.
5. Only when authorized, restore or publish a new version; verify caches and downstream clients pick up the change.

Never automatically read "the previous version" to rescue requests if the newer version was revoked due to a compromise.

## 12. Dangerous Quick Fixes to Avoid

| Bad Quick Fix | Risk | Right Approach |
|---|---|---|
| On 404, try both `KV_1` and `KV_2` | Masks misconfiguration, may hit wrong route | Version verified by deployment |
| On 404, probe `secret/`, `kv/`, `prod/` | Crosses environment/data boundaries | Fixed mount per workload |
| On 403, use a root token | Hides broken policies, creates cluster-wide risk | Fix scoped ACL/identity |
| On missing, create a default API key | May send transactions with fake credentials | Fail closed, provision properly |
| On network failure, cache indefinitely | Uses revoked credentials | Explicit cache TTL and policy |
| Log full `VaultResponse` | Leaks secrets into observability | Log safe error codes/correlation IDs |
| Retry every error 10 times | Amplifies load without fixing misconfig | Retry only transient errors with backoff |
| Disable TLS verification | Exposes tokens/secrets to MITM | Fix truststore and hostname |
| Auto-undelete KV v2 on 404 | Restores intentionally revoked credentials | Operator approval and audit |
| Return raw exceptions to HTTP clients | Leaks Vault internals | Safe domain error mapping |

## 13. Self-Check Exercises

1. Mount `secret/` was upgraded to KV v2. Why can `vault kv get` succeed while `VaultOperations.read("secret/apps/...")` fails?
2. With `opsForKeyValue("secret", KV_2)`, why is `kv.get("secret/data/apps/...")` wrong?
3. Is `read` permission on `secret/apps/orders-api/payment` enough for KV v2? Write the correct policy.
4. Why is HTTP `404` insufficient to prove a key never existed? Name at least three causes.
5. A KV v2 version has a non-empty `deletion_time` and `destroyed=false`. How does that differ from `destroyed=true`?
6. If the secret returns JSON where `api-key` is a number instead of a String, which error type should the provider throw?
7. Token receives 403 vs. Vault returns 503: which case should be retried automatically? What limits are needed?
8. Why does `LifecycleAwareSessionManager` successfully renewing a token still not update an API key cached in an HTTP client?
9. Should an application try multiple mounts and pick the first one that succeeds on read?
10. You need to test missing, wrong mount, and version mismatch separately. Why is a mock returning `null` insufficient to verify all three states?

**Hints:** (1) KV CLI detects the engine version, while the raw Java route still targets KV v1; (2) mount and version are already supplied, so the library adds `data/`; (3) KV v2 policies target `secret/data/...`; (4) wrong mount, wrong version, deleted versions, missing permissions, or namespace mismatch; (5) soft-delete can be undeleted, destroyed cannot; (6) `SecretContractException`; (7) 503 can use bounded backoff, 403 requires fixing auth/policy; (8) client secret caching has a separate lifecycle from the token; (9) no; (10) mocks do not verify routes, server behavior, or ACLs.

## 14. Official Documentation

- [Spring Vault — Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): accessing KV v1 and KV v2 via typed operations.
- [Spring Vault — VaultKeyValueOperations Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html): relative paths, `get`, `put`, and version limitations.
- [Spring Vault — KeyValueBackend Javadoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperationsSupport.KeyValueBackend.html): `KV_1` and `KV_2`.
- [Spring Vault — Authentication](https://docs.spring.io/spring-vault/reference/vault/authentication.html): workload auth, token lifecycle, and session manager.
- [HashiCorp Vault — KV secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv): KV v1/v2 semantics.
- [HashiCorp Vault — KV v1 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v1): unversioned raw routes.
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data/`, `metadata/`, soft-delete/destroy, and retention.
- [HashiCorp Vault — HTTP API response codes](https://developer.hashicorp.com/vault/api-docs): distinguishing 400/403/404/412/429/5xx.
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): capabilities/paths for least privilege.

> **Remember:** before explaining away `404`, `null`, or a secret read failure, verify **Vault endpoint + namespace → mount → KV version → route and ACL → key/version lifecycle → schema**. In Java, use `opsForKeyValue(mount, KV_1/KV_2)` with a **relative key path**, separate misconfiguration from transient errors, fail closed when a required secret cannot be read, and retry only with solid justification.
