# Specialized Operation Groups in the Reactive API

Spring Vault offers more than synchronous `VaultTemplate` and `VaultOperations`. In Java applications built with Reactor/WebFlux, **`ReactiveVaultTemplate`** implements **`ReactiveVaultOperations`**, allowing operations against HashiCorp Vault to be composed into `Mono` or `Flux` without blocking threads waiting on HTTP responses. Beyond the general `read`, `write`, `delete`, and `list` operations, the reactive API also provides **specialized operation groups** for Key/Value, versioned Key/Value v2, Transit, and part of the System API.

This lesson belongs to the **Reactive API** chapter of the `SPRING_VAULT` module. The goal is to accurately identify the available API groups, when to use each one, which data/paths they map to, and their limitations compared to imperative `VaultOperations`. These skills help Java services use workload authentication and policies to access KV secrets, Transit encryption, and PKI APIs when needed, while managing errors, tokens, and integration testing.

> **Version scope:** `ReactiveVaultOperations` appeared in Spring Vault 2.0; the convenience groups `opsForKeyValue`, `opsForVersionedKeyValue`, `opsForTransit`, and `opsForSys` were introduced in **Spring Vault 3.1**. Signatures below are cross-checked against Spring Vault 3.1–4.1 Javadoc. Check the actual resolved `spring-vault-core` version before copying code; do not infer it solely from the Spring Boot version.

## 1. Diagram of Reactive Operation Groups

```mermaid
flowchart TD
    A["ReactiveVaultOperations<br/>ReactiveVaultTemplate"] --> B["read / write / delete / list<br/>General API"]
    A --> C["opsForKeyValue(mount, KV_1/KV_2)"]
    A --> D["opsForVersionedKeyValue(mount)"]
    A --> E["opsForTransit() / opsForTransit(mount)"]
    A --> F["opsForSys()"]
    A --> G["doWithSession / doWithVault<br/>WebClient callbacks"]
    C --> C1["get / put / patch / list / delete"]
    D --> D1["get version / put CAS / delete / undelete / destroy"]
    D --> D2["opsForKeyValueMetadata()"]
    E --> E1["encrypt / decrypt / rewrap / sign / verify / HMAC"]
    F --> F1["health / isInitialized"]
```

| Group | Obtained from `ReactiveVaultOperations` | Primary return type | When to use |
| --- | --- | --- | --- |
| **General** | `read`, `write`, `list`, `delete` | `Mono<VaultResponse>`, `Flux<String>`, `Mono<Void>` | Vault APIs lacking a dedicated abstraction or simple queries |
| **KV v1/v2 convenience** | `opsForKeyValue("secret", KeyValueBackend.KV_2)` | `ReactiveVaultKeyValueOperations` | Common key-value reads/writes without CAS version control |
| **Versioned KV v2** | `opsForVersionedKeyValue("secret")` | `ReactiveVaultVersionedKeyValueOperations` | Reading specific versions, CAS-guarded writes, restoring or destroying versions |
| **KV v2 metadata** | `opsForVersionedKeyValue("secret").opsForKeyValueMetadata()` | `ReactiveVaultKeyValueMetadataOperations` | Managing metadata and version lists |
| **Transit** | `opsForTransit()` or `opsForTransit("transit-team")` | `ReactiveVaultTransitOperations` | Encrypt, decrypt, rewrap, sign, verify, HMAC, and key management when authorized |
| **System subset** | `opsForSys()` | `ReactiveVaultSysOperations` | Health and Vault initialization status |
| **HTTP callbacks** | `doWithSession(...)`, `doWithVault(...)` | `Publisher` type returned by callback | APIs without helpers such as PKI issue, or when controlling HTTP method/body |

**Important:** the list above reflects the available reactive API, **not a 1:1 mirror of the imperative API**. In the 4.1 `ReactiveVaultOperations` branch, there are no convenience methods like `opsForPki()`, `opsForToken()`, `opsForWrapping()`, or `opsForTransform()`, even though imperative `VaultOperations` includes many such groups. Do not write `reactiveVault.opsForPki()` if the Javadoc for your client version does not declare that method.

## 2. Distinguishing `Mono`, `Flux`, and Execution Timing

| Type | Meaning | Examples in Spring Vault |
| --- | --- | --- |
| `Mono<T>` | Zero or **one** element, or an error | Reading a secret, encrypting plaintext, checking health |
| `Flux<T>` | Potentially **many** elements, or an error | Listing key names, Transit key lists, batch results |
| `Mono<Void>` | Only indicates completion or error | Deleting data, creating keys, or writes with no payload |

Example:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;

class BasicReactiveExamples {
    private final ReactiveVaultOperations vault;

    BasicReactiveExamples(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    Mono<VaultResponse> readOne() {
        return vault.read("secret/data/orders");
    }

    Flux<String> listKeys() {
        return vault.list("secret/metadata/apps");
    }
}
```

In the snippet above, `read("secret/data/orders")` targets the general Vault API at a specific path, while `list` requires the `list` capability on the corresponding path. **It does not mean** either request has executed when the Java method returns `Mono`/`Flux`. Typically, the pipeline starts only when subscribed to by WebFlux, `StepVerifier`, or another subscriber.

Never call `.block()` on a WebFlux event-loop thread to force synchronous results; that destroys non-blocking benefits and can stall requests or throw runtime exceptions. The reactive API also **does not automatically make blocking JDBC/HSM/SDK operations non-blocking**. If a blocking library must be integrated, isolate it off the event-loop appropriately and evaluate load; prefer genuine reactive APIs whenever available.

## 3. Standard KV Group: `opsForKeyValue`

`ReactiveVaultKeyValueOperations` supports both KV v1 and KV v2 via the `VaultKeyValueOperationsSupport.KeyValueBackend` enum. Example reading a KV v2 credential from mount `secret` and logical key `payments`:

```java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;
import reactor.core.publisher.Mono;

record PaymentSecret(String username, String password) {}

class PaymentSecretService {
    private final ReactiveVaultKeyValueOperations kv;

    PaymentSecretService(ReactiveVaultOperations vault) {
        this.kv = vault.opsForKeyValue("secret", KeyValueBackend.KV_2);
    }

    Mono<PaymentSecret> load() {
        return kv.get("payments", PaymentSecret.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Secret not found")))
                .map(VaultResponseSupport::getRequiredData)
                .map(secret -> {
                    if (secret.username() == null || secret.username().isBlank()
                            || secret.password() == null || secret.password().isBlank()) {
                        throw new IllegalStateException("Secret is incomplete");
                    }
                    return secret;
                });
    }
}
```

`kv.get("payments", PaymentSecret.class)` abstracts the REST path `GET /v1/secret/data/payments` and KV v2's `data.data` JSON wrapper. `payments` is only the **relative key inside the mount**—do not pass `secret/data/payments` to `get()`. `Mono.empty()` can represent a non-existent secret; the code uses `switchIfEmpty` to distinguish it from a payload missing fields. An HTTP `403` due to insufficient ACLs is an **error** and should not be turned into `Mono.empty()`.

Core methods:

| Method | Return type | Meaning and notes |
| --- | --- | --- |
| `get(path)` | `Mono<VaultResponse>` | Reads generic data |
| `get(path, T.class)` | `Mono<VaultResponseSupport<T>>` | Reads and maps payload to a domain type |
| `put(path, body)` | `Mono<Void>` | Writes secret; avoid blind retries when unsure if server wrote |
| `patch(path, Map<String, ?>)` | `Mono<Boolean>` | Partial data update; requires KV v2 supporting atomic patch |
| `list(path)` | `Flux<String>` | Lists keys; requires `list` policy on the proper path |
| `delete(path)` | `Mono<Void>` | On KV v2, typically soft-deletes the latest version, not destroy |

Example of a write ready to compose into a pipeline:

```java
import java.util.Map;
import reactor.core.publisher.Mono;

Mono<Void> saved = vault
        .opsForKeyValue("secret", KeyValueBackend.KV_2)
        .put("orders", Map.of("mode", "readonly"));
```

This expression assumes a `vault` variable of type `ReactiveVaultOperations` exists. Do not call `subscribe()` just to "trigger" the write and ignore errors: return the `Mono` to the layer responsible for responses and observe success/failure.

## 4. Advanced KV v2 Group: `opsForVersionedKeyValue`

KV v2 stores more than a single map—it tracks **versions**. `ReactiveVaultVersionedKeyValueOperations` returns `Versioned<T>` instead of `VaultResponseSupport<T>`, enabling reading specific versions, inspecting version metadata, and applying write preconditions. It applies exclusively to **KV v2**.

```java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;
import reactor.core.publisher.Mono;

record EndpointConfig(String url, String apiKey) {}

class VersionedConfigReader {
    private final ReactiveVaultVersionedKeyValueOperations versioned;

    VersionedConfigReader(ReactiveVaultOperations vault) {
        this.versioned = vault.opsForVersionedKeyValue("secret");
    }

    Mono<EndpointConfig> latest() {
        return versioned.get("apps/orders", EndpointConfig.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("No KV v2 version found")))
                .map(Versioned::getRequiredData);
    }

    Mono<EndpointConfig> versionTwo() {
        return versioned.get(
                "apps/orders", Versioned.Version.from(2), EndpointConfig.class)
                .map(Versioned::getRequiredData);
    }
}
```

Specialized methods on versioned operations:

| API | Effect | Caution |
| --- | --- | --- |
| `get(path)`, `get(path, T.class)` | Reads the latest version | May be `Mono.empty()` if the key does not exist |
| `get(path, Version, T.class)` | Reads a specific version | A deleted/destroyed version may have no data |
| `put(path, body)` | Writes a new version; returns `Mono<Versioned.Metadata>` | Use `Versioned` with CAS to prevent concurrent overwrites |
| `delete(path, Version...)` | Soft-deletes selected versions | Can be `undelete`d if not yet destroyed |
| `undelete(path, Version...)` | Restores soft-deleted versions | Cannot restore destroyed versions |
| `destroy(path, Version...)` | Permanently destroys specified versions | Never use arbitrarily as casual cleanup |
| `opsForKeyValueMetadata()` | Accesses metadata operations | Usually requires separate `secret/metadata/*` permissions |

Example of **compare-and-set (CAS)** to guard an update:

```java
import java.util.Map;
import org.springframework.vault.support.Versioned;
import reactor.core.publisher.Mono;

// Write only if the key's current version is 3.
Versioned<Map<String, String>> candidate = Versioned.create(
        Map.of("mode", "readonly"), Versioned.Version.from(3));

Mono<Versioned.Metadata> result = vault
        .opsForVersionedKeyValue("secret")
        .put("apps/orders", candidate);
```

`vault` here is an injected `ReactiveVaultOperations`. The argument `Versioned.Version.from(3)` is the expected version precondition for CAS, **not an instruction to overwrite version 3 in place**. When Vault enforces CAS, writes without a matching precondition are rejected by Vault.

### KV v2 Metadata

`ReactiveVaultKeyValueMetadataOperations` provides `get(path)`, `put(path, VaultMetadataRequest)`, and `delete(path)`. Example reading metadata only:

```java
import org.springframework.vault.core.ReactiveVaultKeyValueMetadataOperations;
import org.springframework.vault.support.VaultMetadataResponse;
import reactor.core.publisher.Mono;

ReactiveVaultKeyValueMetadataOperations metadataOps = vault
        .opsForVersionedKeyValue("secret")
        .opsForKeyValueMetadata();

Mono<VaultMetadataResponse> metadata = metadataOps.get("apps/orders");
```

The **metadata** lives under `/v1/secret/metadata/apps/orders`, not `/v1/secret/data/apps/orders`. A policy granting `read` on KV v2 data does not imply `read` or `delete` on metadata. In particular, `metadataOps.delete(path)` can **wipe every version** of a key; restrict permissions and evaluate carefully before using it.

## 5. Transit Group: `opsForTransit`

The Transit secrets engine performs cryptographic operations without the application downloading **Transit keys** out of Vault. `ReactiveVaultTransitOperations` works with the default `transit` mount or a custom mount name:

```java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultTransitOperations;
import reactor.core.publisher.Mono;

class OrderCryptoService {
    private final ReactiveVaultTransitOperations transit;

    OrderCryptoService(ReactiveVaultOperations vault) {
        this.transit = vault.opsForTransit("transit-app");
    }

    Mono<String> encrypt(String text) {
        return transit.encrypt("orders", text);
    }

    Mono<String> decrypt(String ciphertext) {
        return transit.decrypt("orders", ciphertext);
    }

    Mono<String> rewrap(String oldCiphertext) {
        return transit.rewrap("orders", oldCiphertext);
    }
}
```

With `opsForTransit("transit-app")`, `encrypt("orders", ...)` calls an endpoint like `POST /v1/transit-app/encrypt/orders`. `orders` is the **Transit key** name, not an auth role, KV logical key, or PKI role. `encrypt(String, String)` converts plaintext into Vault's required format; when strict charset or binary control is required, use overloads taking `Plaintext` or `byte[]` with an appropriate `VaultTransitContext`. Ciphertext typically starts with a prefix like `vault:v1:...`.

Capability groups of `ReactiveVaultTransitOperations`:

| Task | Representative methods | Return types |
| --- | --- | --- |
| Encrypt/decrypt single value | `encrypt`, `decrypt` | `Mono<String>`, `Mono<Plaintext>`, or `Mono<byte[]>` depending on overload |
| Batch encryption/decryption | `encrypt(key, List<Plaintext>)`, `decrypt(key, List<Ciphertext>)` | `Flux<VaultEncryptionResult>`, `Flux<VaultDecryptionResult>` |
| Upgrade ciphertext to new key version | `rewrap` | `Mono<String>` or `Flux<VaultEncryptionResult>` |
| Sign and verify signatures | `sign`, `verify` | `Mono<Signature>`, `Mono<Boolean>`, or `Mono<SignatureValidation>` |
| Generate HMAC | `getHmac` | `Mono<Hmac>` |
| Inspect key list/properties | `getKeys`, `getKey` | `Flux<String>`, `Mono<VaultTransitKey>` |
| Key administration | `createKey`, `configureKey`, `rotate`, `deleteKey`, `exportKey` | Varies by method; **sensitive permissions** |

Separate **application policies** (allowing only required encrypt/decrypt/rewrap) from **operator policies** (allowed to rotate, export, or delete keys). For instance, permission on `transit-app/encrypt/orders` does not grant access to `transit-app/keys/orders`. Never log plaintext, decrypted data, private key material, or full sensitive responses. `rewrap` upgrades ciphertext to a newer key version **without returning plaintext**, though persisting the rewrapped ciphertext remains the application's responsibility.

## 6. System Group: `opsForSys`

`ReactiveVaultSysOperations` in Spring Vault 3.1–4.1 exposes only a small subset of methods:

```java
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultHealth;
import reactor.core.publisher.Mono;

class VaultStatusService {
    private final ReactiveVaultOperations vault;

    VaultStatusService(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    Mono<Boolean> initialized() {
        return vault.opsForSys().isInitialized();
    }

    Mono<VaultHealth> health() {
        return vault.opsForSys().health();
    }
}
```

These two APIs correspond to `GET /v1/sys/init` and `GET /v1/sys/health`. They are useful for checking Vault status and certain operational/monitoring workflows, **not a substitute for verifying policies, secrets engines, or application readiness**. A Vault cluster may report healthy while the application's token still lacks KV read permissions.

Do not confuse `ReactiveVaultSysOperations` with imperative `VaultSysOperations`: the reactive interface **does not expose the full set** of initialize, seal, unseal, mount, or policy management helpers. The absence of a convenience method does not mean Vault lacks the endpoint; it simply means using another invocation path with appropriate admin permissions.

## 7. When the Reactive API Lacks a Specialized Group: WebClient Callbacks

`ReactiveVaultOperations` offers two callbacks:

- `doWithSession(callback)`: uses `WebClient` within an **authenticated session**, convenient for Vault endpoints requiring a token.
- `doWithVault(callback)`: sends a request **without attaching a session token**, suitable for unauthenticated endpoints such as certain initialization/status checks.

Example: an application needs **PKI issuance**, yet its reactive interface has no `opsForPki()`. You can call the PKI endpoint directly via a callback:

```java
import java.util.Map;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.support.VaultResponse;
import reactor.core.publisher.Mono;

class ReactivePkiIssuer {
    private final ReactiveVaultOperations vault;

    ReactivePkiIssuer(ReactiveVaultOperations vault) {
        this.vault = vault;
    }

    Mono<VaultResponse> issueForTest() {
        return vault.doWithSession(client -> client.post()
                .uri("pki_int/issue/service-short")
                .bodyValue(Map.of(
                        "common_name", "orders.internal.example",
                        "ttl", "30m"))
                .retrieve()
                .bodyToMono(VaultResponse.class));
    }
}
```

`pki_int` is the **PKI mount**, and `service-short` is the Vault-managed **PKI role**. The issue response can contain the certificate, CA chain, serial number, and **private key** when Vault generates keys. Never send that data to logs, traces, or metric labels. Authorization requires the `update` capability on `pki_int/issue/service-short`; holding a valid Vault token does not automatically permit issuing certificates.

If you need `auth/token/lookup-self`, response wrapping, or another specialized endpoint, follow the same rule: **check the Javadoc first, then call the callback with the exact path, method, and body**. `ReactiveVaultOperations.write(path, body)` can also serve general POST endpoints, while callbacks give clearer control over response types, status handling, and custom HTTP methods.

**URI security warning:** `ReactiveVaultTemplate` may accept full paths/URIs. A callback API configured with a Vault session can attach authentication headers. Never take arbitrary URIs or hosts from user input and pass them through an authenticated client, as that risks **leaking the Vault token to unintended servers**. Use fixed mounts/paths or strict allowlists, keeping trusted Vault endpoints and TLS verification intact.

## 8. Reactive Authentication and Token Lifecycle

Most operations above require a valid `X-Vault-Token`. In the reactive API, Spring Vault uses `VaultTokenSupplier` and `ReactiveSessionManager` (such as `ReactiveLifecycleAwareSessionManager`) to manage tokens instead of forcing service code to copy tokens into HTTP headers.

```mermaid
sequenceDiagram
    participant Web as WebFlux handler
    participant Ops as ReactiveVaultOperations
    participant Session as ReactiveSessionManager
    participant Auth as Vault auth endpoint
    participant KV as Vault KV v2
    Web->>Ops: Mono returned from opsForKeyValue.get()
    Note over Web,Ops: Subscriber triggers pipeline
    Ops->>Session: Obtain valid token
    opt No token yet / re-login needed
        Session->>Auth: Login using workload identity
        Auth-->>Session: Vault token + TTL
    end
    Ops->>KV: GET /v1/secret/data/payments + X-Vault-Token
    KV-->>Ops: data.data + metadata
    Ops-->>Web: Mono<PaymentSecret>
```

Auth methods supported by the reactive client must be verified against your **Spring Vault version** and dependencies, especially when initial tokens come from Kubernetes JWT, AppRole, AWS, Azure, or TLS certificates. Do not mix an imperative `SessionManager` into a reactive pipeline assuming it will manage tokens non-blockingly.

A Vault login token has its own TTL, distinct from the `lease_duration` of dynamic database credentials. A successful reactive KV/Transit call does not automatically renew dynamic leases elsewhere. When an API lacks a reactive lifecycle helper, design lifecycle handling at a supported layer rather than assuming every imperative capability is mirrored in reactive.

## 9. Error Handling, Retries, Timeouts, and Backpressure

Reactor lets you compose `timeout`, `onErrorResume`, and `retryWhen`, with error type governing the policy:

| Scenario | Characteristic | Recommended response |
| --- | --- | --- |
| `Mono.empty()` when reading KV | Key does not exist or API returned no payload | `switchIfEmpty(Mono.error(...))` if secret is mandatory |
| HTTP `403` due to policy | Token lacks capability or path is wrong | Investigate ACL/auth mount; do not retry login infinitely |
| Expired/revoked token | Renewal or business request may fail | Rely on reactive session lifecycle; do not blindly retry every request |
| HTTP `429`, `502/503` | Rate limit / overload or temporary Vault disruption | Conditional retry with backoff, jitter, and total deadline |
| HTTP `404` on KV v2 | Wrong mount/path or non-existent secret | Distinguish missing data from misconfiguration |
| Uncertain KV v2 write outcome | Server may have created a version before client timed out | Check CAS/version before retrying |
| PKI issue timeout | Unclear whether certificate was already issued | Do not auto-POST infinitely; may mint duplicate serials |
| Repeated Transit encrypt | Ciphertext may differ due to nonce/mode | Do not infer idempotent retries solely from identical plaintext |

Example setting a timeout on a read operation:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<PaymentSecret> result = secrets.load()
        .timeout(Duration.ofSeconds(3))
        .onErrorMap(ex -> new IllegalStateException(
                "Could not load payment configuration", ex));
```

Only apply `retryWhen(Retry.backoff(...))` to **classified transient errors**, avoiding retries on policy `403`s, schema mismatches, and non-idempotent side effects. `Flux` provides backpressure across publisher/subscriber boundaries, yet it **does not** grant unbounded server-side streaming/flow control on Vault: HTTP requests and batches still need reasonable sizes, concurrency caps, and rate limits.

## 10. Testing Reactive Groups with StepVerifier

A unit test can mock `ReactiveVaultOperations` and KV groups. No live Vault is needed to verify that a service selects the right mount/backend and handles `Mono` results:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.ReactiveVaultKeyValueOperations;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class PaymentSecretServiceTest {

    @Test
    void readsPaymentSecretUsingKv2() {
        ReactiveVaultOperations vault = mock(ReactiveVaultOperations.class);
        ReactiveVaultKeyValueOperations kv = mock(ReactiveVaultKeyValueOperations.class);
        VaultResponseSupport<PaymentSecret> response = new VaultResponseSupport<>();
        response.setData(new PaymentSecret("readonly", "test-only"));

        when(vault.opsForKeyValue("secret", KeyValueBackend.KV_2)).thenReturn(kv);
        when(kv.get("payments", PaymentSecret.class)).thenReturn(Mono.just(response));

        StepVerifier.create(new PaymentSecretService(vault).load())
                .assertNext(secret -> assertEquals("readonly", secret.username()))
                .verifyComplete();

        verify(kv).get("payments", PaymentSecret.class);
    }

    @Test
    void rejectsMissingSecret() {
        ReactiveVaultOperations vault = mock(ReactiveVaultOperations.class);
        ReactiveVaultKeyValueOperations kv = mock(ReactiveVaultKeyValueOperations.class);
        when(vault.opsForKeyValue("secret", KeyValueBackend.KV_2)).thenReturn(kv);
        when(kv.get("payments", PaymentSecret.class)).thenReturn(Mono.empty());

        StepVerifier.create(new PaymentSecretService(vault).load())
                .expectError(IllegalStateException.class)
                .verify();
    }
}
```

This example uses Java 17+, JUnit 5, Mockito, and `reactor-test`. It verifies only **service-level composition**, not HTTP methods, KV v2 JSON envelopes, token headers, or Vault ACLs. Further tests should use a mock HTTP server and an isolated Vault test instance.

| Level | What to verify | Suitable tools |
| --- | --- | --- |
| Unit | `Mono.empty()`, validation, error mapping, picking the right `opsFor...` | Mockito + `StepVerifier` |
| HTTP contract | KV v2 `/data/` paths, Transit requests, `X-Vault-Token` header, response mapping | MockWebServer/WireMock via WebClient |
| Integration | Workload login, KV v2 CAS/policy, Transit encrypt/decrypt, metadata access, `sys/health` | Test Vault instance with test mounts and roles |
| Failure | 403, 404, timeouts, 429, 5xx, expired tokens, callback errors | Fake HTTP + real Vault scenarios where appropriate |
| Concurrency | Multiple subscribers, parallelism bounds, cancellation, retries | StepVerifier/virtual time and request-count assertions |

In particular, each subscription to a cold `Mono` can emit a new HTTP request. If a test calls `subscribe()` once and then `StepVerifier.create(mono)` a second time, do not be surprised to observe two requests. Track exact subscription timing and never assume method invocation alone calls Vault.

## 11. Permission and Limitation Matrix to Remember

| Group | Example Vault path | Capabilities to consider |
| --- | --- | --- |
| KV v2 data read | `secret/data/payments` | `read` |
| KV v2 data write | `secret/data/payments` | `create` or `update` depending on case |
| KV v2 metadata | `secret/metadata/apps/orders` | `read`, `list`, `update`, or `delete` per operation |
| Transit encrypt | `transit-app/encrypt/orders` | `update` |
| Transit decrypt | `transit-app/decrypt/orders` | `update` |
| Transit key rotate | `transit-app/keys/orders/rotate` | Appropriate operator permission, typically `update` |
| PKI issue via callback | `pki_int/issue/service-short` | `update` and PKI role constraints |
| Vault sys health | `sys/health` | Depends on Vault listener and policy; many configs permit unauthenticated checks |

Do not confuse **auth role**, **secrets engine mount**, **secret key**, and **policy**. The reactive API does not relax Vault authorization requirements.

## 12. Practice Exercise

**Scenario:** A WebFlux app `orders-api` authenticates to Vault via Kubernetes workload identity, needs to read KV v2 `secret/payments`, use Transit mount `transit-app` key `orders`, check health, and occasionally request a PKI certificate at `pki_int/issue/service-short`.

1. List the available `ReactiveVaultOperations` groups; explain why you should not call `opsForPki()` if your version does not provide it.
2. Write a `Mono<PaymentSecret>` service using `opsForKeyValue("secret", KV_2)`, handling `Mono.empty()` and mandatory fields.
3. Use `opsForVersionedKeyValue("secret")` to read version 2 of `apps/orders`; add a CAS-guarded write and read metadata via `opsForKeyValueMetadata()`.
4. Run `opsForTransit("transit-app").encrypt("orders", plaintext)`, `decrypt`, and `rewrap`; verify the granted policies for each endpoint.
5. Call `opsForSys().health()` and `isInitialized()`; explain why Vault health OK does not prove KV policies are valid.
6. Use `doWithSession` to build a controlled PKI issue request; never log private keys and never retry ambiguous POSTs infinitely.
7. Write `StepVerifier` tests for the happy path, `Mono.empty()`, `403`, timeout, and two subscribers; count actual requests hitting a mock HTTP server.
8. Inspect `spring-vault-core` dependencies and Javadoc; compare against imperative `VaultOperations` to identify groups lacking reactive counterparts.

**Completion criteria:** learners choose the right API group for KV v1/v2, versions/metadata, Transit, and sys; understand `Mono`/`Flux`, token lifecycles, and subscriptions; know how to use callbacks when helpers are absent; and test non-blocking flows without exposing credentials.

## References

- [Spring Vault — Reactive Infrastructure](https://docs.spring.io/spring-vault/reference/vault/reactive-template.html)
- [ReactiveVaultOperations JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html)
- [ReactiveVaultKeyValueOperations JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperations.html)
- [ReactiveVaultVersionedKeyValueOperations JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultVersionedKeyValueOperations.html)
- [ReactiveVaultKeyValueMetadataOperations JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueMetadataOperations.html)
- [ReactiveVaultTransitOperations JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultTransitOperations.html)
- [ReactiveVaultSysOperations JavaDoc](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultSysOperations.html)
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2)
- [HashiCorp Vault — Transit API](https://developer.hashicorp.com/vault/api-docs/secret/transit)
