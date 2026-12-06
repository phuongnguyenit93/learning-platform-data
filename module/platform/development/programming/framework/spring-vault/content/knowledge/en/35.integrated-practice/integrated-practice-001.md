# Reading Sensitive Configuration from KV Using VaultTemplate

## 1. Practice Scenario and Goals

You are developing `orders-api` in **Java + Spring Boot**. The service needs an API key to call a payment gateway and a `region` value to select the processing region. Putting the key into `application.yml`, source code, a Docker image, or Git is an unsuitable choice: the secret gets copied across multiple environments, is hard to revoke, and has no workload-level access control.

In the **Spring Vault** module, the application uses `VaultTemplate` (an implementation of `VaultOperations`) to read secrets from **HashiCorp Vault**, authenticate per workload, and follow Vault policies. This integrated practice focuses on a specific scenario: **reading sensitive configuration stored in KV version 2, validating the data, and passing it to a Java consumer without exposing the value**.

Sample data (for lab use only):

| Field | Test value | Meaning |
| --- | --- | --- |
| Vault KV mount | `secret/` | KV v2 secrets engine |
| Secret path in mount | `orders/payment` | Payment configuration for `orders-api` |
| `apiKey` | `TEST_ONLY_PAYMENT_KEY_A` | Dummy API key, unusable outside the lab |
| `region` | `sandbox-eu` | Non-sensitive configuration information |
| Java client | `VaultTemplate` | Reads secrets over an authenticated HTTP API |
| Permission | `read` on `secret/data/orders/payment` | Does not grant read access to the entire mount |

**The completed result** is a Java reader that can call `vaultTemplate.read("secret/data/orders/payment")`, unwrap `data.data` correctly, verify the required fields, read the KV version, and never log the API key. Tests must detect misconfiguration, insufficient token permissions, and rotation to a new version.

Transit encryption, PKI, token/lease, and monitoring components remain relevant in a complete system, but **do not mix them into the same KV operation**. KV v2 stores versioned static secrets; it does not issue leased dynamic credentials, perform Transit encryption, or automatically rotate certificates.

## 2. Secret Reading Flow Architecture

~~~mermaid
sequenceDiagram
    participant App as orders-api
    participant VT as VaultTemplate
    participant Auth as ClientAuthentication / SessionManager
    participant Vault as HashiCorp Vault KV v2
    participant Payment as Payment client
    App->>VT: read("secret/data/orders/payment")
    VT->>Auth: Obtain valid workload token
    Auth-->>VT: Vault session token
    VT->>Vault: GET /v1/secret/data/orders/payment
    Note over VT,Vault: X-Vault-Token: <unlogged token>
    Vault->>Vault: Check Vault policy on path
    Vault-->>VT: JSON data.data + data.metadata
    VT-->>App: VaultResponse
    App->>App: Validate apiKey, region, version
    App->>Payment: Provide apiKey internally when needed
~~~

**Two boundaries to remember:**

1. **Vault authenticates and authorizes:** a token can only read when its Vault policy grants the `read` capability on the KV v2 path. Knowing the path does not mean having read permission; a health endpoint returning 200 does not prove KV read permission.
2. **The application is responsible for handling the payload:** `VaultTemplate` returns a `VaultResponse` object, and Java must validate the data and decide when to retain, refresh, or stop using the secret. Never expose `VaultResponse` or a raw `Map` containing secrets in HTTP responses or logs.

## 3. Understand the KV v2 Path Before Writing Java

The Vault KV secrets engine has two API versions: **KV v1** and **KV v2**. In this exercise, the mount is `secret/`, **version 2**.

| Task | Vault CLI command | HTTP API / path for `VaultTemplate` |
| --- | --- | --- |
| Write value | `vault kv put -mount=secret orders/payment ...` | `POST /v1/secret/data/orders/payment` |
| Read value | `vault kv get -mount=secret orders/payment` | `GET /v1/secret/data/orders/payment` |
| Read specific version | `vault kv get -mount=secret -version=2 orders/payment` | `GET /v1/secret/data/orders/payment?version=2` |
| Read key metadata | `vault kv metadata get -mount=secret orders/payment` | `GET /v1/secret/metadata/orders/payment` |

**Do not write `vaultTemplate.read("secret/orders/payment")` for KV v2.** The `data/` segment is part of the KV v2 API path. Also, `read` permission at `secret/data/...` **does not automatically grant** `list` permission at `secret/metadata/...`.

### 3.1. Two `data` Layers in the Response

Illustrative HTTP response from Vault:

~~~json
{
  "request_id": "<opaque-request-id>",
  "data": {
    "data": {
      "apiKey": "TEST_ONLY_PAYMENT_KEY_A",
      "region": "sandbox-eu"
    },
    "metadata": {
      "created_time": "2026-11-25T08:00:00Z",
      "deletion_time": "",
      "destroyed": false,
      "version": 1
    }
  }
}
~~~

When calling `VaultTemplate.read(...)`, `VaultResponse.getData()` already corresponds to the **outermost `data`** of the HTTP response; the result inside it is a `Map`:

~~~text
VaultResponse.getData()
   |
   +-- "data"      -> { "apiKey": "...", "region": "sandbox-eu" }
   |
   +-- "metadata"  -> { "version": 1, "created_time": "...", ... }
~~~

Therefore:

~~~java
VaultResponse response =
        vaultTemplate.read("secret/data/orders/payment");

// The KV v2 response requires unwrapping one more "data" layer.
Map<String, Object> envelope = response.getRequiredData();
Object values = envelope.get("data"); // Not apiKey yet!
~~~

If `response.getData().get("apiKey")` returns `null`, the secret is not necessarily missing: you are very likely unwrapping the **wrong JSON layer**. Another API such as `opsForKeyValue("secret", KV_2).get("orders/payment")` automatically strips the wrapper layer; do not copy a parser from that API to `VaultTemplate.read` without verifying.

### 3.2. KV Version Is Not a Lease TTL

`metadata.version` increments when a new KV version is created. It does not indicate how long the credential remains valid. KV v2 is a **versioned static secrets engine**; if the `apiKey` value is revoked by the payment provider, keeping an old version in Vault does not keep that key valid. Vault session token lifecycle, dynamic credential leases, and certificate expiration are separate concepts.

## 4. Preparing the Vault Lab Environment

### 4.1. Requirements

- Java 17+ and a Spring Boot project with `spring-vault-core`.
- Docker + `vault` CLI on the practice machine, or an isolated dev/test Vault instance under your control.
- `curl` and `jq` to inspect response **structure** when needed; do not use them to print real secrets into logs.
- Connect only to the lab Vault; **do not use a production environment**.

Example of starting a Vault dev container (run in a separate terminal):

~~~bash
docker run --rm --name spring-vault-kv-lab \
  -p 127.0.0.1:8200:8200 \
  -e VAULT_DEV_ROOT_TOKEN_ID=dev-only-root-token \
  hashicorp/vault:1.20 \
  server -dev -dev-listen-address=0.0.0.0:8200
~~~

In the Vault operations terminal:

~~~bash
export VAULT_ADDR="http://127.0.0.1:8200"
export VAULT_TOKEN="dev-only-root-token"

# Inspect mounts and engine versions only; do not write secrets to logs.
vault secrets list
~~~

**Security warning:** Vault dev mode stores data in memory temporarily and uses a broad-privilege test token; HTTP without TLS in the example is **acceptable only for loopback/local lab**. Do not expose the dev mode port on a shared network, and do not copy this token into a production application. Production must use HTTPS, a verified CA, workload auth, and least-privilege Vault ACLs. The pinned Docker tag is an example; in CI, pin the Vault version according to your project's support matrix.

If `secret/` is not yet KV v2 in the test environment, an administrator can create a dedicated mount, for example `secret/` with `vault secrets enable -path=secret -version=2 kv` **only if the mount does not already exist**. Do not disable or delete a mount that holds existing data just to run the lab.

### 4.2. Writing Dummy Secrets via CLI

~~~bash
# Dummy data only; never use real keys.
vault kv put -mount=secret orders/payment \
  apiKey="TEST_ONLY_PAYMENT_KEY_A" \
  region="sandbox-eu"

# Read metadata without displaying the apiKey value.
vault kv metadata get -mount=secret orders/payment
~~~

When running `vault kv get ...` in a dev lab, the CLI may **print the secret value**. For real secrets, never print the full response to a terminal, CI log, or ticket. Read individual fields in a controlled manner only in approved environments.

### 4.3. Writing a Policy to Read Only One Secret

An administrator uses a token with appropriate permissions to create the policy:

~~~bash
vault policy write orders-kv-read - <<'HCL'
path "secret/data/orders/payment" {
  capabilities = ["read"]
}
HCL
~~~

This is the exact policy for the **KV v2 API path**, not `secret/orders/payment`.

| Permission | Lab `orders-kv-read` | Reason |
| --- | --- | --- |
| `read` at `secret/data/orders/payment` | **Allowed** | Application needs to fetch the two fields |
| `create`/`update`/`patch` at that path | Not granted | Application is not the configuration administrator |
| `delete`/`destroy` | Not granted | Prevents deleting data or versions |
| `list` at `secret/metadata/*` | Not granted | No need to list secrets |
| `read` at `secret/data/orders/*` | Not granted | Limits blast radius if the token is compromised |
| `sudo` or admin privileges | Not granted | Not needed for reading KV |

Create a test token with that exact policy for the **local lab**, instead of having Java use the root token:

~~~bash
# VAULT_TOKEN remains the lab admin token in this terminal.
# This command creates a child token and passes the value only via an environment variable.
export APP_VAULT_DEV_TOKEN="$(
  vault token create -policy=orders-kv-read -field=token
)"

# Java lab uses the address + read-only token via environment variables.
export APP_VAULT_URL="$VAULT_ADDR"
~~~

Do not run `echo "$APP_VAULT_DEV_TOKEN"` to debug or enable shell tracing with `set -x`. Production workflows should use **Kubernetes auth, controlled AppRole, or workload identity** to obtain short-lived tokens; the environment-variable token example is only for the lab and to illustrate `TokenAuthentication`.

### 4.4. Verifying Lab Token Permissions

Before running Java, test under the read-only token in a subshell:

~~~bash
(
  export VAULT_TOKEN="$APP_VAULT_DEV_TOKEN"
  vault token capabilities secret/data/orders/payment
  vault token capabilities secret/data/orders/other
)
~~~

Expected result: the `payment` path has `read`, and the other path has no access (`deny`). Using the read-only token to attempt `vault kv put` at the same path must be rejected by Vault; **there is no need to perform repeated failed writes**. When checking permissions, pay attention to the Vault Enterprise namespace if the organization uses a non-root namespace.

## 5. Declaring Dependencies and Java Configuration

### 5.1. Minimal Dependencies

In your Spring Boot project, add the Spring Vault module (version managed by the project's BOM/dependency management):

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

This is a **dependency snippet**, not a complete `pom.xml`. You still need an appropriate parent/BOM and compatible Spring Boot/Spring Vault versions. Do not mix arbitrary major versions because client APIs or Spring Framework internals may change.

Spring Cloud Vault provides configuration integration (`spring.config.import=vault://`), but this exercise **deliberately calls `VaultTemplate`** to explicitly control read timing, schema handling, and secret lifecycle. Do not accidentally enable both Vault configuration mechanisms simultaneously without clarifying which bean owns authentication and the session.

### 5.2. Creating a `VaultTemplate` Dedicated to the Local Profile

~~~java
import java.net.URI;
import java.util.Objects;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;

@Configuration
@Profile("local")
public class LocalVaultConfiguration {

    @Bean
    VaultTemplate vaultTemplate() {
        String url = Objects.requireNonNull(
                System.getenv("APP_VAULT_URL"),
                "APP_VAULT_URL is required");

        String token = Objects.requireNonNull(
                System.getenv("APP_VAULT_DEV_TOKEN"),
                "APP_VAULT_DEV_TOKEN is required");

        return new VaultTemplate(
                VaultEndpoint.from(URI.create(url)),
                new TokenAuthentication(token));
    }
}
~~~

The example above is strictly for `local`, using `APP_VAULT_URL` and `APP_VAULT_DEV_TOKEN` exported in the lab. **Never enable the `local` profile or `TokenAuthentication` with a hardcoded token in production**. If the application already has Spring Cloud Vault auto-configuration, align bean configuration to avoid duplicate `VaultTemplate` beans.

In production, the application usually **does not need to parse tokens from env**: the platform provides a workload-appropriate `ClientAuthentication` (Kubernetes/AppRole/JWT, etc.) and configures TLS for the Vault client/session manager. To highlight the wiring, the standard Spring Vault constructor is:

~~~java
// Production configuration pseudocode: authentication and endpoint
// must be created by platform configuration with verified TLS/identity.
VaultTemplate vaultTemplate = new VaultTemplate(
        approvedVaultEndpoint,
        configuredClientAuthentication);
~~~

`VaultTemplate` can be reused across multiple threads once configured. Use dependency injection so services share the instance rather than creating a new client per HTTP request.

## 6. Building a KV v2 Reader with `VaultTemplate`

This is the **core of the exercise**. Read the right path and unwrap two `data` layers; if Vault returns no data, misses fields, or has wrong field types, fail clearly and **do not fall back to an empty API key**.

### 6.1. Internal DTO That Never Exposes the API Key in Logs

~~~java
public record PaymentSettings(
        String apiKey,
        String region,
        long kvVersion) {

    public PaymentSettings {
        if (apiKey == null || apiKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required payment credential");
        }
        if (region == null || region.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing required payment region");
        }
    }

    @Override
    public String toString() {
        return "PaymentSettings[apiKey=REDACTED, region="
                + region + ", kvVersion=" + kvVersion + "]";
    }
}
~~~

This pattern masks `apiKey` when `toString()` is called. It **does not make the object safe for JSON serialization**: the `apiKey()` accessor can still be serialized by frameworks. Keep the DTO in an internal package, never return it directly from a controller, and never place it in log MDC, metrics labels, APM, or exceptions. The secret still remains on the Java heap until the application drops all references; `String` does not guarantee immediate memory erasure.

### 6.2. The `PaymentSettingsReader` Service

~~~java
import java.util.Map;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.support.VaultResponse;

@Service
public final class PaymentSettingsReader {

    // Actual KV v2 API path, not the CLI-style path.
    private static final String VAULT_PATH =
            "secret/data/orders/payment";

    private final VaultTemplate vaultTemplate;

    public PaymentSettingsReader(VaultTemplate vaultTemplate) {
        this.vaultTemplate = Objects.requireNonNull(vaultTemplate);
    }

    public PaymentSettings loadFresh() {
        VaultResponse response = vaultTemplate.read(VAULT_PATH);

        // Some missing-key scenarios may return null;
        // other HTTP/auth errors may throw VaultException.
        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Payment settings are unavailable");
        }

        // VaultResponse.getData() is the outer "data" layer.
        Map<String, Object> envelope = response.getData();

        // KV v2 contains data.data and data.metadata.
        Object valuesObject = envelope.get("data");
        if (!(valuesObject instanceof Map<?, ?> values)) {
            throw new IllegalStateException(
                    "Unexpected KV v2 response structure");
        }

        Object apiKeyObject = values.get("apiKey");
        Object regionObject = values.get("region");

        if (!(apiKeyObject instanceof String apiKey)
                || apiKey.isBlank()) {
            throw new IllegalStateException(
                    "Required payment API key is missing");
        }
        if (!(regionObject instanceof String region)
                || region.isBlank()) {
            throw new IllegalStateException(
                    "Required payment region is missing");
        }

        long version = -1L;
        Object metadataObject = envelope.get("metadata");
        if (metadataObject instanceof Map<?, ?> metadata) {
            Object versionObject = metadata.get("version");

            if (versionObject instanceof Number n) {
                version = n.longValue();
            }
        }

        return new PaymentSettings(apiKey, region, version);
    }
}
~~~

**Step-by-step explanation:**

1. `vaultTemplate.read(VAULT_PATH)` sends a request to `GET /v1/secret/data/orders/payment` through Spring Vault's authentication context. Do not manually attach `X-Vault-Token` in source code.
2. Check for null response to distinguish a missing key from valid data; depending on the HTTP client version, Vault may throw an exception for certain non-2xx codes.
3. `envelope.get("data")` retrieves the value map at the **second KV v2 layer**.
4. Verify that `apiKey` and `region` are **strictly of type String** and non-blank. Do not convert arbitrary objects to strings just to "make it work" (e.g., a map or number violating the schema).
5. `metadata.version` is the KV v2 metadata; `-1` is a sentinel if metadata cannot be read in the expected structure. In systems requiring strict rotation control, **fail** when the version is invalid rather than accepting `-1`.
6. Return the internal DTO; never log the response, map, API key, or HTTP request headers.

In a production system, separate `missing key`, `invalid schema`, `access denied`, and `temporarily unavailable` errors using appropriate exception types and telemetry. The error strings in this example are static and never concatenate secret contents into exception messages.

### 6.3. Why Not Hardcode `VaultOperations.write(...)` in the Reader?

The `orders-api` reader only needs to read; it should not have write capabilities. Data is provisioned via CLI/Terraform/admin pipelines with separate permissions. Even though Java exposes `vaultTemplate.write`, the Vault policy restricts the read token to `read` only, so any write operation is denied. Separating configuration issuers from consumers preserves the **least privilege** principle.

## 7. Calling the Reader at the Right Time in the Application

### 7.1. Reading at Startup If the Secret Is Mandatory

~~~java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PaymentStartupChecks {

    @Bean
    ApplicationRunner verifyPaymentSettings(PaymentSettingsReader reader) {
        return args -> {
            PaymentSettings loaded = reader.loadFresh();
            // Log only the outcome and KV version (if approved).
            // Never log loaded or loaded.apiKey().
            if (loaded.kvVersion() < 1) {
                throw new IllegalStateException(
                        "Payment KV version unavailable");
            }
        };
    }
}
~~~

A startup hook helps **detect wrong paths, ACLs, or schemas early**. If the secret is mandatory to serve traffic, readiness must fail when the secret is missing; do not rely solely on the web server port being bound to decide whether requests can be served. Simply checking and discarding the DTO does not mean the consumer is ready: in a real application, you must **install the snapshot into the payment client** and verify that it is usable.

### 7.2. Reading On-Demand If the Secret Is Only Used by One Feature

~~~java
public final class PaymentGatewayFacade {

    private final PaymentSettingsReader reader;
    private final PaymentProviderClient provider;

    public PaymentGatewayFacade(
            PaymentSettingsReader reader,
            PaymentProviderClient provider) {
        this.reader = reader;
        this.provider = provider;
    }

    public Receipt charge(ApprovedPayment payment) {
        // Business authentication/authorization checks occur before this point.
        PaymentSettings settings = reader.loadFresh();

        // Pass apiKey internally; never put it in request URLs or logs.
        return provider.charge(
                settings.apiKey(), settings.region(), payment);
    }

    // Application interface, not a Spring Vault API.
    public interface PaymentProviderClient {
        Receipt charge(String apiKey, String region, ApprovedPayment data);
    }
    public record ApprovedPayment(String orderId) {}
    public record Receipt(String receiptId) {}
}
~~~

With on-demand reads, the first request pays Vault latency and Vault failures surface on the business path. If payment frequency is high, reading KV on every request causes unnecessary load; you can cache the snapshot **with a TTL and invalidation** according to policy. However, an API key rotated or revoked in an external system may no longer be valid, so do not use unbounded stale-if-error caching.

### 7.3. Read Cadence and Refresh Mechanisms

| Strategy | Strengths | Controls needed |
| --- | --- | --- |
| Startup snapshot | Detects missing secrets early, fast requests | Needs refresh if the secret changes |
| On-demand per call | Always queries Vault on each use | Latency, quota, risk if Vault is temporarily down |
| On-demand + TTL cache | Reduces calls, balances latency | Stale data during TTL, invalidation, and single-flight |
| Startup + scheduled refresh | Ready at startup, proactive updates | Requires atomic swap and handling failed reloads |

**Do not confuse KV version with expiration.** KV v2 tracks version history, while API key validity is determined by the payment provider. For dynamic credentials at `database/creds/...` with `lease_id`/`lease_duration`, Spring Vault's `SecretLeaseContainer` is more suitable than a plain TTL cache. For Transit, the application must call Vault to encrypt/decrypt instead of downloading raw encryption keys from KV. For PKI, you must track `notAfter` and reload the TLS identity properly.

## 8. Error Handling Without Exposing Secrets

A successful read lab must be extended to cover real failure modes:

| Symptom | Possible cause | Action |
| --- | --- | --- |
| `read(...)` returns null or path not found | Wrong path, key not created, soft-deleted version | Check mount/key/version via admin channel; do not synthesize an empty default key |
| HTTP `403` | Workload token lacks `read` permission on `secret/data/orders/payment` | Fix role policy/auth; do not switch to root token to bypass |
| HTTP `404` | Wrong KV mount/version/path or data does not exist | Check `vault secrets list` and KV version; do not retry infinitely |
| Inner `data` is not a Map | Code confused KV v1/v2 or malformed response schema | Fail closed; verify JSON structure, avoid blind casts |
| Missing `apiKey`/`region` | Incomplete write or wrong field type | Reject invalid configuration |
| Vault sealed or uninitialized | Health `503`/`501` on system endpoint | Do not auto-unseal/initialize; alert operations |
| Network timeout / HA failover | DNS/TLS/LB/leader change | **Bounded** retry for KV reads; deadline, backoff/jitter |
| Token expired | Workload authentication/session lifecycle | Renew/re-login via proper mechanism; do not reuse expired token indefinitely |
| Secret rotated but app still uses old value | Cache or startup snapshot not refreshed | Reload by TTL/version/event, swap consumer atomically |

**Do not log raw `VaultResponse` objects or exceptions that may contain HTTP bodies/headers.** Instead, emit safe structured events like `operation=kv_read_payment`, `outcome=failure`, `failure_category=permission_denied`, `duration_ms=...` with a controlled correlation ID. Never include the API key in `IllegalStateException` messages, HTTP responses, metrics, tracing baggage, or tickets.

### 8.1. Retries Must Account for Idempotency

KV v2 `GET` only reads values, so bounded retries are safe on transport errors or transient 5xx responses. However, **not every Vault GET API is side-effect free**: reading a dynamic database credential endpoint can **issue a new user/lease**. Do not attach a blanket retry interceptor to every `VaultTemplate` API. PKI issue and AppRole SecretID issue can also generate new secrets if retried after a timeout.

## 9. Integration Testing with Testcontainers Vault

The goal of integration testing is to run **real Vault in dev/test mode**, write a dummy secret, and read it back via `VaultTemplate`. Do not mock Vault responses for this test, because the purpose is to verify the `secret/data` path, HTTP authentication, and `data.data` unwrapping together.

### 9.1. Test Dependencies

In addition to `spring-boot-starter-test`, add the **Testcontainers Vault module** and JUnit Jupiter integration (versions aligned with the project's Testcontainers BOM):

~~~xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-vault</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
~~~

This snippet uses artifact names for Testcontainers **2.x**; for Testcontainers 1.x, the JUnit Jupiter module coordinates may differ. Check the dependency documentation for your chosen version and declare the appropriate BOM so versions are not mixed. Spring Boot Starter Test already provides JUnit Jupiter for these examples.

### 9.2. Real KV v2 Read Test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;

import org.junit.jupiter.api.Test;
import org.springframework.vault.authentication.TokenAuthentication;
import org.springframework.vault.client.VaultEndpoint;
import org.springframework.vault.core.VaultTemplate;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.vault.VaultContainer;

@Testcontainers
class PaymentSettingsReaderIT {

    private static final String TEST_TOKEN = "test-only-root-token";

    @Container
    static final VaultContainer<?> VAULT =
            new VaultContainer<>("hashicorp/vault:1.20")
                    .withVaultToken(TEST_TOKEN)
                    .withInitCommand(
                            "kv put secret/orders/payment "
                            + "apiKey=TEST_ONLY_PAYMENT_KEY_A "
                            + "region=sandbox-eu");

    @Test
    void readsRequiredFieldsAndVersion() {
        URI address = URI.create(VAULT.getHttpHostAddress());
        VaultTemplate client = new VaultTemplate(
                VaultEndpoint.from(address),
                new TokenAuthentication(TEST_TOKEN));

        PaymentSettingsReader reader = new PaymentSettingsReader(client);
        PaymentSettings settings = reader.loadFresh();

        assertEquals("sandbox-eu", settings.region());
        assertTrue(settings.kvVersion() >= 1);
        assertEquals(
                "TEST_ONLY_PAYMENT_KEY_A", settings.apiKey());

        // DTO converted to text must mask the API key.
        assertFalse(settings.toString().contains(settings.apiKey()));
    }
}
~~~

**Requirements:** Testcontainers requires Docker and the `testcontainers-vault` module; the Vault dev-mode test container uses **HTTP** and a root token **strictly within test scope**. Because the test class constructs `VaultTemplate` manually, no Spring Boot context is required to verify the API path/response; you can extend this with `@SpringBootTest` and `@DynamicPropertySource` to test dependency injection if desired.

Do not put the test root token into production configuration, and do not run integration tests against a production `VAULT_ADDR`. When Testcontainers or Vault versions change, re-verify that the `secret/` mount is KV v2 and init commands run properly; never modify the Java parser to hardcode a wrong schema just to make a broken test pass.

### 9.3. Testing Access Control and Failure Scenarios

A solid integration suite should separate these test cases:

| Test | Fixture setup | Assertion |
| --- | --- | --- |
| Success | KV v2 has `apiKey` and `region` | DTO returns expected test values, valid version |
| Missing secret | Read `secret/data/orders/missing` | Reader reports missing data, does not synthesize fallback values |
| Insufficient token permissions | Create test token whose policy denies reading path | Vault returns proper permission error; not masked as "not found" |
| Invalid schema | Write KV missing `apiKey` or wrong field type | Parser fails closed, does not print map |
| Wrong KV v1 path | Intentionally call `secret/orders/payment` on KV v2 | Fails to unwrap secret; test exposes path error |
| Secret rotation | Write version B then call `loadFresh()` | Reader receives new version, not stale cached value |
| Token expired/revoked | Revoke test token or use short TTL | Next read fails; auth/session handles per design |
| Write denied | Read-only token attempts `put` | Vault rejects (negative ACL test) |
| TLS/timeout | Use alternate test endpoint or simulate network fault | Categorize transport error separately, do not log secret |
| Concurrency | N concurrent requests sharing `VaultTemplate` reader | All read accurately; no mutable per-request state leaks |
| No secret leakage | Capture application log appender/HTTP responses | Sentinel `TEST_ONLY_PAYMENT_KEY_A` never appears |

**Note on fixture setup:** Positive read tests may use the root token **only to initialize the container**, whereas negative ACL tests must use an **actually restricted token**. Testing with a root token cannot prove least privilege. Create a separate restricted test token instead of reusing the fixture seeding token.

### 9.4. Simple Rotation Exercise

In the CLI lab with the admin test token:

~~~bash
vault kv put -mount=secret orders/payment \
  apiKey="TEST_ONLY_PAYMENT_KEY_B" \
  region="sandbox-ap"

# Inspect version without printing the API key:
vault kv metadata get -mount=secret orders/payment
~~~

Running `reader.loadFresh()` again must return `region=sandbox-ap` and an incremented `kvVersion`. The new API key value must still **not be logged**; in tests, assert only against dummy test data. With a caching application, wait for TTL/invalidation or trigger a controlled refresh: `VaultTemplate` does not automatically "push" new secrets into previously read variables.

## 10. Least Privilege and Lifecycle-Safe Data Handling

### 10.1. Separation of Responsibilities

| Component | Vault permissions | Responsibility |
| --- | --- | --- |
| Config administrator / trusted CI pipeline | Create/update KV at specific paths | Provision and rotate API keys |
| `orders-api` workload | Only `read` on `secret/data/orders/payment` | Fetch configuration at runtime |
| Monitoring | Approved health/metrics scope | Observe errors, latency, and versions |
| Vault administrator | Manage auth mounts/policies/seal/audit | Platform operations, not business code |

Production should authenticate applications via workload identity, scoping Vault policies by service and environment. Never use root tokens, and never commit AppRole SecretIDs or Vault tokens into Git, Dockerfiles, logs, or tickets. If a single workload serves multiple tenants, add isolation in **application authorization** and/or Vault identity/policies; never let external requests pick arbitrary raw Vault paths.

### 10.2. Caching, TTL, and Resilience

- **KV version** reflects configuration history; it is not a credential TTL.
- **Cache TTL** is an application decision on how long stale data is tolerated, not a TTL enforced by Vault on KV.
- **Vault token TTL** determines whether the client is still permitted by Vault to read; use a session manager or workload re-authentication.
- **Lease TTL** for dynamic secrets must be renewed/rotated, not extended merely by caching KV.
- **PKI `notAfter`** determines certificate validity; reissue and reload before expiration.
- **Transit** executes operations inside Vault; if Vault is sealed or unreachable, no new encrypt/decrypt operations succeed even if a KV cache is warm.

Choose **startup fail-fast** if the API key is mandatory for serving any request. Choose **on-demand** if only a secondary feature needs the secret. For frequently accessed KV entries, a short cache TTL with single-flight coalescing reduces read volume; any **stale-if-error** policy must be time-bounded and account for revocation.

### 10.3. Readiness, Errors, and Auditing

`orders-api` readiness should reflect whether the payment consumer holds valid configuration; liveness should not repeatedly restart the JVM when Vault temporarily loses connectivity. When `vaultTemplate.read` fails, log the operation type and safe error category, never the raw `VaultResponse`. Vault audit logs can be used to trace requests by authorized staff, but they do not replace application error logging checks.

## 11. Common Pitfalls and How to Verify

### 11.1. "Put Succeeded, but Java Reads Null"

Walk through this checklist in order:

1. Is the `secret/` mount using **KV v2**, not KV v1?
2. Did `vault kv put -mount=secret orders/payment` actually succeed?
3. Is Java using `secret/data/orders/payment` without omitting `data/`?
4. Is Java pointing to the right Vault URL/namespace and environment?
5. Does Java's token have `read` on the **API path** `secret/data/orders/payment`?
6. Does the code read `response.getData().get("data")` before looking up `apiKey`?
7. Was the secret soft-deleted, destroyed, or requested at a nonexistent version?

Do not print the API key to answer these questions. Metadata, HTTP status codes, and dummy test fixtures are usually enough to diagnose.

### 11.2. "CLI Works, Java Gets 403"

The CLI may be using the admin `VAULT_TOKEN`, while Java uses the narrowly scoped `APP_VAULT_DEV_TOKEN`. Always inspect the **workload's own token**, rather than treating admin CLI success as proof that Java has access. Compare `vault token capabilities` and mount paths; avoid granting `secret/*` just to "make it work."

### 11.3. "Java Throws ClassCastException"

Most likely the code casts `VaultResponse.getData()` directly to `Map<String, String>` while forgetting the KV v2 wrapper layer, or a value was stored as a non-String type. Use `instanceof Map<?, ?>` and validate each field as in the reader. Never silently coerce non-String objects to Strings when the schema requires a String.

### 11.4. "Rotated Secret, but App Still Calls with the Old Key"

`vaultTemplate.read` always issues a fresh read when called. However, if you only read at startup and store it in a singleton or connection pool, that object **does not auto-update**. Add controlled refresh logic, update consumers atomically, and stop using the old key before the provider invalidates it.

### 11.5. "Added Debug Logs to Troubleshoot, and Secrets Appeared in Logs"

Disable HTTP body/wire logging, `VaultResponse.toString()`, raw maps, raw exceptions, and tracing payloads. Use only metrics and error enums. If a real secret is exposed, investigate copy scope and rotate/revoke it per runbook rather than just deleting a log line.

## 12. Self-Check Extension Exercises

1. **Schema:** Change `region` to missing or an empty String. The reader must reject the payload.
2. **Path:** Intentionally omit `data/` from `VAULT_PATH`; confirm tests catch the failure, then fix it.
3. **Policy:** Test a read-only token; ensure Java has no KV write path. Add a negative `403` test on another path.
4. **Rotation:** Write two versions A/B; `loadFresh()` receives B and an incremented version without logging A or B.
5. **Concurrency:** Fire 32–50 concurrent reads sharing one `VaultTemplate` using `ExecutorService` and a deadline; do not create a new client per thread.
6. **Startup vs on-demand:** Test missing the secret before startup and when invoking an optional feature; pick an appropriate readiness policy.
7. **Log sentinel:** Assert `TEST_ONLY_PAYMENT_KEY_A` never appears in stdout, traces, API errors, or exception messages.
8. **Vault failures:** Using a test Vault, simulate timeout/sealed state; the app must not auto-initialize/unseal or retry infinitely.
9. **KV v2 versioned API:** Switch to `vaultTemplate.opsForVersionedKeyValue("secret")` to read a specific version and compare how its data model differs from `vaultTemplate.read(...)`.
10. **Workload auth:** Replace local `TokenAuthentication` with AppRole/Kubernetes auth in a test environment, verifying token TTL and permissions.

## 13. Lab Completion Checklist

- [ ] Isolated dev/test Vault exists; root token is used only for fixture setup, never in production Java code.
- [ ] Mount `secret/` is KV v2, and key `orders/payment` holds dummy `apiKey`/`region` fields.
- [ ] Workload token only has `read` on `secret/data/orders/payment`.
- [ ] `VaultTemplate` is configured once with appropriate `VaultEndpoint` and `ClientAuthentication`.
- [ ] Reader calls `vaultTemplate.read("secret/data/orders/payment")` accurately.
- [ ] Parser extracts `response.getData().get("data")` and validates types/values of all fields.
- [ ] Reads `metadata.version` without confusing version with lease TTL.
- [ ] DTO containing API key is never logged/serialized to APIs; errors do not include raw Vault responses.
- [ ] 403, missing path, invalid schema, expired token, and unavailable Vault have clear handling.
- [ ] Startup/on-demand/cache TTL strategy and refresh/rotation rules are defined.
- [ ] Testcontainers integration tests use dummy tokens/secrets and do not depend on production Vault.
- [ ] Negative tests prove least privilege; rotation tests verify the new version.
- [ ] Monitoring tracks only status/category/latency and keeps secrets out of logs/metrics/traces.
- [ ] For real deployments, TLS/CA/workload auth/policies and token lifecycle are approved by the platform team.

## 14. References

- Spring Vault, [Vault Secrets Engines — KV v1/v2](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html) — comparing `VaultTemplate.read`, `opsForKeyValue`, and `opsForVersionedKeyValue`.
- Spring Vault, [VaultTemplate Java API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTemplate.html), [VaultOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultOperations.html) — Java client and `VaultResponse` object.
- Spring Vault, [Authentication methods](https://docs.spring.io/spring-vault/reference/vault/authentication.html) — workload authentication, tokens, and session manager.
- HashiCorp Vault, [KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2) — `GET secret/data/...`, `data.data`, `data.metadata`, and versions.
- HashiCorp Vault, [KV secrets engine](https://developer.hashicorp.com/vault/docs/secrets/kv) — distinguishing CLI paths from HTTP paths and KV v1/v2.
- HashiCorp Vault, [Vault policies](https://developer.hashicorp.com/vault/docs/concepts/policies) — least-privilege capabilities per path.
- HashiCorp Vault, [`vault kv` CLI](https://developer.hashicorp.com/vault/docs/commands/kv) — `-mount`, versions, and metadata commands.
- Testcontainers for Java, [HashiCorp Vault Module](https://java.testcontainers.org/modules/vault/) — `VaultContainer` and `withInitCommand`.
- Spring Vault, [SecretLeaseContainer API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/lease/SecretLeaseContainer.html) — contrasting leased dynamic secrets with static KV.
