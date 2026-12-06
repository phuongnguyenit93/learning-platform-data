# Executing a Read-and-Update Chain Using the Reactive API

> **Spring Vault — Integrated Practice.** This lab connects a Java/Spring WebFlux application to HashiCorp Vault using **ReactiveVaultOperations**. The application reads protected configuration from KV v2, validates data against a business contract, writes a new version with **compare-and-set (CAS)** to prevent concurrent overwrites, and reads back the exact written version to verify. Every step is chained via Reactor **`Mono`** without calling `block()` or arbitrary `subscribe()` on the HTTP handling path. Beyond the happy path, we test missing secrets, 403s, CAS conflicts, timeouts, and safe operations.

## 1. Context and Target Outcomes

The `orders-api` service stores payment routing configuration in Vault KV v2. Examples use **dummy data** under mount `kv-it/` at relative key `it/reactive/orders-api`:

```json
{
  "routing-mode": "primary",
  "retry-limit": 2,
  "marker": "synthetic-only"
}
```

The application provides an internal operation to switch `routing-mode` from `primary` to `backup` while **preserving** `retry-limit` and other fields, without overwriting a concurrent update made by another thread or instance.

After this lab, you will be able to:

1. Distinguish the imperative `VaultOperations` API from the reactive `ReactiveVaultOperations` API.
2. Specify KV v2 mounts and relative paths accurately without double-prefixing `data/`.
3. Build the chain **read → validate → copy and edit → CAS put → read back new version**.
4. Explain why `flatMap` composes asynchronous operations while `map` transforms already-emitted values synchronously.
5. Distinguish `Mono.empty()`, `Mono.error(...)`, and successful emitted values.
6. Prove a new version was written, previous data remains in history, and CAS prevents lost updates.
7. Design ACLs, workload authentication, timeouts, retries, and observability.
8. Write JUnit 5 + Reactor `StepVerifier` tests against a test Vault with proper guards and isolated key cleanup.

**Practice boundary:** never run updates against real secrets or production mounts. Examples assume the lab Vault has a **KV version 2** mount at `kv-it/` and the key sits within an authorized test keyspace/namespace. Never use a Vault root token in the application.

## 2. Architecture: Who Knows Vault vs. Who Knows Business Logic?

A testable layout:

```mermaid
flowchart LR
    A["POST /internal/payment/routing\nSpring WebFlux"] --> B["PaymentRoutingService\napplication contract"]
    B --> C["ReactiveRoutingStore\ninfrastructure adapter"]
    C --> D["ReactiveVaultOperations\nsingleton bean"]
    D --> E["ReactiveVaultVersionedKeyValueOperations"]
    E --> F["Vault KV v2\nkv-it/data/it/reactive/orders-api"]
    D --> G["ReactiveSessionManager\nworkload auth"]
```

| Layer | What it knows | What it must not know |
|---|---|---|
| **Controller** | HTTP request, API-level authorization, input validation | Vault tokens, `kv-it/data/`, raw responses |
| **Application service** | Transitioning route to an allowed mode, update outcome | Vault HTTP payload shapes |
| **Infrastructure adapter** | KV v2 mount, relative path, CAS, and field mapping | Which end users are authorized to make requests |
| **Reactive Vault client** | Session token, HTTP connector, Vault API serialization | Payment-specific business rules |
| **Vault server** | Key versions, CAS, path-level policies | How the app formats REST responses |

Share a single `ReactiveVaultOperations` bean in the Spring ApplicationContext rather than instantiating `new ReactiveVaultTemplate` per request. When separating workloads with distinct policies, create separate beans/sessions per identity; **never** merge privileges just to save a login call.

## 3. Version Prerequisites: Using a Truly Reactive API

Spring Vault **3.1+** provides:

- `ReactiveVaultOperations`, typically implemented by `ReactiveVaultTemplate`.
- `ReactiveVaultKeyValueOperations` for basic KV v1/v2 operations.
- `ReactiveVaultVersionedKeyValueOperations` for KV v2 with version metadata, CAS, delete/undelete/destroy.
- `ReactiveVaultKeyValueMetadataOperations` for KV v2 metadata separate from data.
- `ReactiveSessionManager` managing Vault token lifecycles on reactive infrastructure.

This exercise uses `ReactiveVaultVersionedKeyValueOperations` because CAS is required. Typical usage:

```java
ReactiveVaultVersionedKeyValueOperations kv =
        reactiveVaultOperations.opsForVersionedKeyValue("kv-it");
```

For KV v2, `"kv-it"` is the **mount**, and `kv.get("it/reactive/orders-api")` takes only the **relative path**, without the `kv-it/data/` prefix.

### 3.1. Comparing Imperative and Reactive APIs

| Aspect | Imperative | Reactive |
|---|---|---|
| Entry point | `VaultOperations` / `VaultTemplate` | `ReactiveVaultOperations` / `ReactiveVaultTemplate` |
| Read latest version | `Versioned<Map<...>>` | `Mono<Versioned<Map<...>>>` |
| CAS write | `Versioned.Metadata` | `Mono<Versioned.Metadata>` |
| Composition | Sequential statements on one thread | `map`, `flatMap`, `switchIfEmpty`, and error signals |
| Blocking | Returns result directly | Does not block threads waiting for results |
| Subscription | N/A | Cold publishers normally execute upon subscription |
| Best fit | MVC/blocking services, batch jobs | WebFlux/reactive pipelines, high I/O concurrency |

**Do not fake a reactive API** by wrapping blocking `vaultOperations.read(...)` inside `Mono.just(...)`. That executes I/O eagerly when building the publisher. `Mono.fromCallable(...)` on a bounded scheduler can serve as a temporary bridge for legacy blocking APIs, yet does not make the backend non-blocking and requires bounded thread pools; in this lab, use the **real Spring Vault reactive client**.

### 3.2. Reactive Auth Configuration Must Also Be Compatible

`AbstractReactiveVaultConfiguration` builds `ReactiveVaultTemplate` and `ReactiveSessionManager`. Configured authentication must support `AuthenticationStepsFactory` to drive reactive authentication flows. Not **every** imperative cloud/auth implementation has a reactive counterpart. For instance, synchronous GCP IAM Credentials APIs have limitations with reactive authentication steps; verify support against your auth method and Spring Vault version.

In Spring Vault 4.1+, `ReactiveVaultTemplate` transport uses `ReactiveVaultClient`/reactive connectors; other versions may have different constructors and configuration hooks. **Never copy constructors across major versions** without checking Javadoc and your dependency tree.

This lab assumes the Spring context already exposes a `ReactiveVaultOperations` bean wired to the test Vault with TLS and proper workload identity; application services do not re-configure login per call.

## 4. Safely Preparing a Test Vault

Assume an operator is authorized to create a dedicated KV v2 mount. Run these commands **only on a development/test Vault**, never against production keys.

```bash
# On the lab Vault with matching VAULT_ADDR and operator identity.
vault status

# Enable only if kv-it does not exist; otherwise verify its version.
vault secrets enable -path=kv-it -version=2 kv

vault secrets list -detailed
```

For this specific test, use a dedicated path:

```bash
TEST_KEY="it/reactive/orders-api"

vault kv put -mount=kv-it "$TEST_KEY" \
  routing-mode=primary \
  retry-limit=2 \
  marker=synthetic-only

vault kv get -mount=kv-it "$TEST_KEY"
vault kv metadata get -mount=kv-it "$TEST_KEY"
```

**Note on data types:** `retry-limit=2` passed on the CLI may be parsed as a string; Java code must align with the agreed schema or seed numeric values via JSON. Throughout this lab, we only update the String field `routing-mode` and **preserve all other fields**. Never use real data.

In parallel CI runs, **never use a fixed key**. Test code should generate `it/reactive/<UUID>`, seed data via the reactive API, and clean up only keys owned by that test run.

### 4.1. CAS in KV v2

Vault KV v2 creates a new version on every successful POST to:

```text
POST /v1/kv-it/data/it/reactive/orders-api
```

A raw HTTP body looks like:

```json
{
  "options": {
    "cas": 3
  },
  "data": {
    "routing-mode": "backup",
    "retry-limit": 2,
    "marker": "synthetic-only"
  }
}
```

CAS requires the **current server version to equal the supplied number**:

- `cas=0`: writes only if the key **does not exist yet** (conditional create).
- `cas=N` (positive N): writes only if the current version equals N.
- If another writer already advanced to N+1, a request with CAS=N **must fail**, preventing overwriting the recent update.
- When `cas_required=true` on the engine/key, every write must supply a valid CAS; even when optional, using CAS in read-modify-write flows prevents lost updates.

CAS is an **atomic write-time check** on a single key. The **GET → POST → GET** sequence is not an ACID transaction spanning multiple HTTP requests.

## 5. Domain Contract for the Update Operation

Never expose a generic `updateSecret(String arbitraryVaultPath, Map payload)` endpoint to clients. Instead, define a business contract restricting changes to an allowlist.

```java
// RoutingMode.java
public enum RoutingMode {
    PRIMARY, BACKUP
}
```

```java
// RoutingUpdateResult.java
public record RoutingUpdateResult(
        int previousVersion,
        int writtenVersion,
        RoutingMode appliedMode) {
}
```

```java
// PaymentRoutingService.java
import reactor.core.publisher.Mono;

public interface PaymentRoutingService {

    /**
     * Switches routing mode on the permitted configuration.
     * Result contains only non-sensitive metadata; never returns raw Vault maps.
     */
    Mono<RoutingUpdateResult> changeMode(RoutingMode mode);
}
```

`RoutingMode` and version numbers may be logged per policy; **never place API keys, PII, or secret bodies in the result**, even though the lab KV holds dummy config. Update endpoints must enforce application-level authentication, authorization, and auditing.

Application-defined exception types:

```java
// Application exceptions; place each public class in its own file.
public final class RoutingConfigurationMissing extends RuntimeException {
    public RoutingConfigurationMissing() {
        super("Required routing configuration is missing");
    }
}

public final class RoutingConfigurationInvalid extends RuntimeException {
    public RoutingConfigurationInvalid() {
        super("Routing configuration schema invalid");
    }
}

public final class RoutingVerificationFailed extends RuntimeException {
    public RoutingVerificationFailed() {
        super("Vault write could not be verified");
    }
}
```

These carry zero secret values. Infrastructure/ACL/CAS errors must still be classified from client exceptions in a dedicated error-handling layer; never collapse every failure into `RoutingConfigurationMissing`.

## 6. Implementing the Reactive Read → CAS Write → Readback Chain

This is the main lab implementation. **Code uses Java 17+, Spring Vault 3.1+, and Reactor**, assuming `ReactiveVaultOperations` is already configured.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

import reactor.core.publisher.Mono;

@Service
public final class ReactivePaymentRoutingService
        implements PaymentRoutingService {

    // Strictly scoped to the specific key owned by this service.
    private static final String KEY = "it/reactive/orders-api";

    private final ReactiveVaultVersionedKeyValueOperations kv;

    public ReactivePaymentRoutingService(
            ReactiveVaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForVersionedKeyValue("kv-it");
    }

    @Override
    public Mono<RoutingUpdateResult> changeMode(RoutingMode mode) {
        Objects.requireNonNull(mode, "mode");

        // defer: each subscription starts a fresh read chain.
        // Never put put() inside map(): put() returns an async Mono.
        return Mono.defer(() -> kv.get(KEY)
                .switchIfEmpty(
                        Mono.error(new RoutingConfigurationMissing()))
                .flatMap(current -> updateUsingVersion(current, mode)));
    }

    private Mono<RoutingUpdateResult> updateUsingVersion(
            Versioned<Map<String, Object>> current,
            RoutingMode mode) {

        Map<String, Object> previous = current.getData();

        if (previous == null ||
                !(previous.get("routing-mode") instanceof String) ||
                !previous.containsKey("retry-limit")) {
            return Mono.error(new RoutingConfigurationInvalid());
        }

        // KV v2 PUT writes the full document for the new version.
        // Copy the entire map to preserve unmodified fields.
        Map<String, Object> updated = new HashMap<>(previous);
        updated.put("routing-mode", mode.name().toLowerCase(
                java.util.Locale.ROOT));

        int oldVersion = current.getVersion().getVersion();

        // Versioned.create(..., currentVersion) enforces CAS on write.
        Versioned<Map<String, Object>> guardedWrite =
                Versioned.create(updated, current.getVersion());

        return kv.put(KEY, guardedWrite)
                .flatMap(writeMetadata -> {
                    int writtenVersion =
                            writeMetadata.getVersion().getVersion();

                    // Read the EXACT version just written, avoiding confusion
                    // with latest if another writer wrote immediately afterward.
                    return kv.<Map<String, Object>>get(
                                    KEY, writeMetadata.getVersion())
                            .switchIfEmpty(Mono.error(
                                    new RoutingVerificationFailed()))
                            .map(readback -> {
                                Map<String, Object> actual =
                                        readback.getData();

                                if (actual == null ||
                                        !updated.equals(actual)) {
                                    throw new RoutingVerificationFailed();
                                }

                                return new RoutingUpdateResult(
                                        oldVersion, writtenVersion, mode);
                            });
                });
    }
}
```

**Note:** The `Map` fetched from Vault may contain sensitive fields. The code keeps them in memory solely to preserve the schema without logging or serializing the map. If certain fields become disallowed, validate the schema explicitly rather than silently stripping unknown keys.

### 6.1. Why `flatMap` Instead of `map`?

Reactor's `map` transforms `T -> R` **synchronously**, suited for validation or constructing DTOs. `flatMap` flattens an asynchronous step returning `Mono<R>`.

Wrong:

```java
Mono<Mono<Versioned.Metadata>> nested = kv.get(KEY)
        .map(current -> kv.put(KEY, someVersionedPayload(current)));
// Produces a Mono of a Mono; the write never chains properly.
```

Right:

```java
Mono<Versioned.Metadata> flat = kv.get(KEY)
        .flatMap(current -> kv.put(KEY, someVersionedPayload(current)));
```

`someVersionedPayload` is a hypothetical helper building the CAS payload, not a Spring Vault API. In the main implementation, all logic is shown inline, so no placeholder helper is needed.

### 6.2. Why `Mono.defer`?

A `Mono` represents a **recipe for work**, not eagerly fetched data at declaration time. `Mono.defer` clarifies that each subscription must **read the latest version** before writing. If multiple subscribers subscribe to the same publisher, each subscription runs the read chain again and can trigger a separate write. Therefore, controllers must return the publisher to WebFlux instead of calling `subscribe()` manually.

**One subscription triggers one side effect; multiple subscriptions can trigger multiple writes.** For write endpoints, design business-command idempotency rather than assuming reactive types automatically deduplicate calls.

## 7. Step-by-Step Signal Trace Example

Suppose `current_version=4` and `routing-mode` is `primary`. A `changeMode(BACKUP)` call flows as:

```mermaid
sequenceDiagram
    participant H as HTTP handler
    participant S as ReactivePaymentRoutingService
    participant V as Vault KV v2

    H->>S: changeMode(BACKUP) -> Mono
    Note over H,S: WebFlux subscribes once
    S->>V: GET /kv-it/data/it/reactive/orders-api
    V-->>S: version=4, routing-mode=primary
    S->>S: Validate, copy map, mode=backup
    S->>V: POST /kv-it/data/... cas=4
    V-->>S: written version=5
    S->>V: GET /kv-it/data/...?version=5
    V-->>S: version=5, mode=backup
    S-->>H: RoutingUpdateResult(4, 5, BACKUP)
```

At the end, the application **has confirmed version 5 holds the update it wrote**, though nothing guarantees version 5 stays latest forever. If another writer creates version 6 right after, reading version 5 by number succeeds while latest is already 6. If your contract requires "still current as of the response," design additional consistency controls rather than inferring it from a versioned readback.

Suggested HTTP output, **containing no raw secrets**:

```json
{
  "previousVersion": 4,
  "writtenVersion": 5,
  "appliedMode": "BACKUP"
}
```

## 8. Safe WebFlux Controller Integration

Example internal endpoint accepting only `RoutingMode` enum values. Authentication, role checks, rate limiting, and auditing must be enforced at the API layer before invoking the service.

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/internal/payment")
public final class RoutingController {

    private final PaymentRoutingService routing;

    public RoutingController(PaymentRoutingService routing) {
        this.routing = routing;
    }

    @PutMapping("/routing")
    public Mono<ResponseEntity<RoutingUpdateResult>> update(
            @RequestBody Mono<RoutingModeRequest> request) {

        return request.flatMap(body ->
                routing.changeMode(body.mode())
                        .map(ResponseEntity::ok));
    }

    public record RoutingModeRequest(RoutingMode mode) {
    }
}
```

**Configure reactive security** (e.g., Spring Security WebFlux) so only authorized internal admins can call the endpoint. Never let callers pass arbitrary `mount`, `path`, or `cas` values. If using method security annotations, verify reactive method security is enabled and add negative authorization tests. WebFlux does not automatically enforce auth simply because a path starts with `/internal/`.

### 8.1. Handling HTTP Errors

| Failure source | API handling | What never to do |
|---|---|---|
| Missing secret | Return config-dependency error/503 per contract | Synthesize a default secret from user input |
| Invalid schema | Operational 500 or readiness FAIL | Return raw Vault data |
| CAS conflict | 409 Conflict, prompt caller to re-read state | Pretend the update succeeded |
| Workload Vault token/policy 403 | Internal 502/503 per classification + alert | Return exceptions containing tokens or paths publicly |
| Transient Vault 5xx/timeout | 503 with operation-appropriate bounded retries | Blindly retry writes after timeout |
| Invalid request enum | 400 Bad Request | Silently coerce to a default mode |
| Unauthorized caller | 403 at the application API | Defer end-user permission checks to Vault |

Vault does not distinguish your application's end users; it only checks the **workload token**. Your controller/service must enforce end-user business authorization rather than relying solely on Vault ACLs.

## 9. Concurrent Updates: CAS Prevents Lost Updates

If two requests A and B both read version 4:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant V as Vault KV v2

    A->>V: GET latest
    B->>V: GET latest
    V-->>A: version=4
    V-->>B: version=4
    A->>V: PUT data (cas=4)
    V-->>A: success, version=5
    B->>V: PUT data (cas=4)
    V-->>B: CAS mismatch, write rejected
```

Vault KV v2 checks CAS against the current version. Without CAS, B would silently overwrite A's update.

Specifically:

- `Versioned.create(updated, current.getVersion())` sends the **expected matching version** on `put`.
- `kv.put(KEY, updated)` with a plain map **does not enforce CAS** when the backend allows non-CAS writes.
- When `cas_required=true`, writes missing a matching CAS are rejected by Vault.
- `cas=0` is for **create-if-absent**; never use it for read-modify-write on existing keys.
- CAS mismatches are surfaced by Vault as HTTP errors (often 400). Never lump every 400 into CAS conflict—it could be malformed JSON, bad schema, or a wrong mount.

### 9.1. Handling Conflicts Properly

A valid choice for admin operations is to **return 409 and ask the caller to retry**. If automatic retries are desired, you must:

1. Positively identify **CAS mismatch**, distinct from 403 or other 400 errors.
2. **Re-read latest** inside a fresh subscription/retry attempt.
3. Recompute the update from the new state (respecting merge rules).
4. Write using the new CAS version.
5. Cap retry count and total deadline; emit conflict metrics.
6. Guard against duplicate submissions via business-command idempotency.

Never write `retryWhen(Retry.max(3))` around **`kv.put(KEY, previouslyBuiltVersioned)` alone**, as that replays the same stale CAS and keeps failing without updating state.

## 10. Failure Modes and Recovery Rules

Reactive pipelines do not make Vault or the network immune to failure. `Mono` signals must propagate or be mapped explicitly:

| Scenario | Reactor signal | Right response |
|---|---|---|
| `kv.get(KEY)` finds no data | `Mono.empty()` or error per endpoint/client | `switchIfEmpty(Mono.error(...))`; never auto-create the key |
| Wrong field type / null | Validation error | Fail closed; fix schema |
| CAS mismatch | Error from `kv.put` | Return conflict or bounded re-read/retry |
| Vault 403 | HTTP/client error | Investigate ACL/workload auth; never retry infinitely |
| Transient Vault 429/5xx | Error | Bounded backoff/jitter depending on operation |
| Timeout **before** write | Error, no state change if request definitely unsent | Safe to evaluate retry |
| Timeout **after** POST write | Error, yet Vault **may have written** | Read metadata/version to reconcile before retrying |
| Readback fails after successful write | Verification error; data may have changed | Never claim "write definitely failed"; verify version via audit |
| Token TTL expired | Auth/session error | Reactive session manager re-logs in per capability; never use root token |

**Strictly avoid:**

```java
// WRONG: swallows all errors and completes as if update succeeded.
return routingService.changeMode(mode)
        .onErrorResume(e -> Mono.empty());

// WRONG in WebFlux event loop: blocks thread and breaks cancellation.
RoutingUpdateResult value = routingService.changeMode(mode).block();

// WRONG: fire-and-forget; HTTP handler loses write outcome.
routingService.changeMode(mode).subscribe();
```

When using `onErrorMap`, map only errors you can classify with certainty. Depending on the HTTP client, Spring Vault may surface errors as `VaultException` or WebClient exceptions; inspect the cause/status in integration tests against your exact library version.

### 10.1. Clarifying "Atomic" Boundaries

CAS protects **a single write on one KV key**. It does not turn three requests into a multi-step transaction. A successful write followed by a failed readback **does not roll back** the written version; any compensation requires a new write with its own version and CAS.

If two keys must change together, KV v2 offers no multi-key transactions. Design explicit consistency, idempotency, or orchestration; never combine two `Mono`s with `Mono.when(...)` assuming it behaves like an atomic transaction.

## 11. Security Contract for the Read/Update Flow

Vault ACLs for KV v2 must target the `data/` route:

```hcl
# Workload permitted to read and update only this lab key.
path "kv-it/data/it/reactive/orders-api" {
  capabilities = ["read", "update"]
}
```

If a workflow genuinely needs to **create new keys**, a separate provisioner identity should hold `create` on that path. `read` does not imply `update`, and `update` does not grant access to view metadata history.

A **CI fixture** policy may be slightly broader within a dedicated test prefix:

```hcl
path "kv-it/data/it/reactive/*" {
  capabilities = ["create", "read", "update"]
}

# Strictly for cleaning up test-owned fixtures.
path "kv-it/metadata/it/reactive/*" {
  capabilities = ["read", "delete"]
}
```

**Never grant metadata delete to business applications.** `DELETE /kv-it/metadata/<key>` permanently erases all metadata and version history—it is not a normal update operation.

Additional safeguards:

- Authenticate via workload identity (Kubernetes/JWT/AppRole/IAM) with least-privilege path policies.
- Enforce TLS with Vault CA and hostname verification; never disable certificate checks.
- Enforce RBAC/business authorization on controllers, auditing actor and request ID.
- Never log secret maps, tokens, JWTs, SecretIDs, response bodies, raw API keys, or PII.
- Never derive mount or path directly from user input; keep them fixed or strictly allowlisted.
- Share one Spring-managed `ReactiveVaultOperations` instance rather than logging in per request.
- On timeouts, reconcile write state before re-issuing commands; separate metrics for read, put, and readback.

## 12. Testing the Flow with HTTP and Vault CLI

After setting up the lab key in section 4, inspect the initial version first:

```bash
vault kv metadata get -mount=kv-it it/reactive/orders-api
vault kv get -mount=kv-it it/reactive/orders-api
```

Send an internal request (example API; enforce environment user auth):

```http
PUT /internal/payment/routing HTTP/1.1
Host: orders-api.test.internal
Content-Type: application/json
Authorization: Bearer <application-user-token>

{"mode":"BACKUP"}
```

Illustrative success response:

```json
{
  "previousVersion": 1,
  "writtenVersion": 2,
  "appliedMode": "BACKUP"
}
```

Exact version numbers depend on fixture history; **do not hardcode `1 → 2` assertions** if the key already has prior versions. Next, verify the new version via the Vault CLI:

```bash
vault kv metadata get -mount=kv-it it/reactive/orders-api

# Use the actual version returned in the response:
vault kv get -mount=kv-it -version=2 it/reactive/orders-api
```

At version 2, expect `routing-mode=backup`, while `retry-limit` and `marker` stay intact. An update creates a new version rather than mutating version 1's history in place.

### 12.1. Triggering a CAS Conflict

Using two test clients authorized to update the same key in the **lab Vault**:

1. Clients A and B both read latest version N.
2. Client A writes new data with `cas=N`, advancing to N+1.
3. Client B attempts to write different data with `cas=N`; Vault must reject it.
4. Inspect latest version and payload: only one write from CAS=N succeeded.
5. Client B either returns 409 or re-reads latest and submits a new update with `cas=N+1`, per business rules.

Crucially, **never test this by forcing a production app into a race**. Use isolated test fixtures/keys and precise assertions.

## 13. Testing Java with Reactor StepVerifier

Unit tests can mock `ReactiveVaultVersionedKeyValueOperations`; integration tests must hit a **real Vault KV v2** to prove CAS and ACL enforcement. This section uses Spring Boot test context and `reactor-test`.

### 13.1. Simple Unit Test for a Missing-Read Path

In production code, the store path is a constant; you can unit-test error handling by mocking the reactive operations interface:

```java
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultVersionedKeyValueOperations;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactivePaymentRoutingServiceTest {

    @Test
    void missingConfigIsNotSilentlyCreated() {
        ReactiveVaultOperations vault = mock(ReactiveVaultOperations.class);
        ReactiveVaultVersionedKeyValueOperations kv =
                mock(ReactiveVaultVersionedKeyValueOperations.class);

        when(vault.opsForVersionedKeyValue("kv-it")).thenReturn(kv);
        when(kv.get("it/reactive/orders-api")).thenReturn(Mono.empty());

        var service = new ReactivePaymentRoutingService(vault);

        StepVerifier.create(service.changeMode(RoutingMode.BACKUP))
                .expectError(RoutingConfigurationMissing.class)
                .verify();

        verify(kv, never()).put(
                anyString(), any());
    }
}
```

This is a **contract unit test**; it does not prove the Vault server runs KV v2 or enforces policies. Verify a single subscription via `StepVerifier`; never write a test that calls `service.changeMode(...)`, discards the publisher, and expects Vault to update.

### 13.2. Integration Test Creating an Isolated UUID Key

To avoid colliding with other paths, the integration test exercises the reactive API directly against a random UUID key. Requires an isolated test Vault, `kv-it` KV v2 mount, write permissions under `it/reactive/*`, and cleanup of only the key created by the test.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.vault.core.ReactiveVaultOperations;
import org.springframework.vault.core.ReactiveVaultVersionedKeyValueOperations;
import org.springframework.vault.support.Versioned;

import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@SpringBootTest
class ReactiveKvCasIT {

    @Autowired ReactiveVaultOperations vault;

    @Test
    void readThenCasUpdateAndVerifyExactVersion() {
        Assumptions.assumeTrue(Boolean.getBoolean("vault.reactive.it"),
                "Needs isolated Vault KV v2 test environment");

        var kv = vault.opsForVersionedKeyValue("kv-it");
        String path = "it/reactive/" + UUID.randomUUID();

        // block() ONLY in JUnit setup/teardown, NEVER inside WebFlux handlers.
        try {
            Versioned.Metadata initial = kv.put(path,
                    Map.of("routing-mode", "primary",
                           "retry-limit", 2,
                           "marker", "synthetic-only"))
                    .block(Duration.ofSeconds(5));
            assertNotNull(initial);

            Mono<Versioned.Metadata> update =
                    kv.get(path)
                        .switchIfEmpty(Mono.error(
                                new IllegalStateException("Fixture missing")))
                        .flatMap(found -> {
                            Map<String, Object> copy =
                                    new HashMap<>(found.getRequiredData());
                            copy.put("routing-mode", "backup");

                            return kv.put(path, Versioned.create(
                                    copy, found.getVersion()));
                        });

            StepVerifier.create(update)
                    .assertNext(written -> {
                        assertTrue(written.getVersion().getVersion() >
                                initial.getVersion().getVersion());
                    })
                    .verifyComplete();

            StepVerifier.create(kv.get(path))
                    .assertNext(latest -> {
                        assertEquals("backup",
                                latest.getRequiredData().get("routing-mode"));
                        assertEquals("synthetic-only",
                                latest.getRequiredData().get("marker"));
                    })
                    .verifyComplete();
        } finally {
            // NEVER run cleanup outside this test's UUID key on the lab mount.
            kv.opsForKeyValueMetadata()
                    .delete(path)
                    .block(Duration.ofSeconds(5));
        }
    }
}
```

**Test scope limits:** this helper proves *read → CAS put → get*, not concurrent contention between two writers on the same version or post-write readbacks under load. Add concurrent integration tests and simulated 403/timeout tests for production readiness. If cleanup fails, fail the test and print only the **test path** for safe operator removal; never delete the mount or unrelated keys.

### 13.3. Integration Test Matrix

| ID | Setup | Expected outcome |
|---|---|---|
| R01 | New KV v2 key, latest version N | `kv.get` returns data + version N |
| R02 | `kv.put` with `Versioned.create(data, Version.from(N))` | Writes N+1 with valid payload |
| R03 | Re-read exact version returned by put | Contents match submitted payload |
| R04 | Two writers both send CAS=N | At most one put succeeds; zero lost updates |
| R05 | Key does not exist | `switchIfEmpty` emits error; never silently creates key |
| R06 | `routing-mode` field has wrong type | Validation error; no write executed |
| R07 | Identity lacks `update` capability | Vault 403/exception; no new version written |
| R08 | Mount is KV v1 while client uses versioned KV v2 | Fails without falling back to another path |
| R09 | Latest version soft-deleted | Never auto-restores or serves stale data out of contract |
| R10 | Vault times out before GET | Zero writes; retry read per SLA |
| R11 | Timeout after POST already processed | Reconcile actual version; avoid blind duplicate writes |
| R12 | Concurrent subscriptions on same Mono | Each subscription may write; idempotency required |
| R13 | Cancellation between write and readback | Never assume the write rolled back |
| R14 | Missing valid authentication | Error propagates to caller; never uses root token |
| R15 | UUID key cleanup | Test metadata removed; unrelated keys untouched |

### 13.4. Deterministic CAS Conflict Testing

Instead of hoping two threads collide in a race, in the lab you can:

1. Create version N.
2. Write version N+1 using valid CAS=N.
3. Submit a different payload using **now-stale** CAS=N.
4. Assert Vault rejects it and latest remains N+1.

This test is far more deterministic than racing two concurrent subscriptions. When asserting errors, do not stop at `expectError()` without confirming **the error truly came from CAS mismatch**: check the HTTP status/operation and safe error details for your server version, while testing 403 and wrong-mount errors separately.

## 14. Reactive Observability and Performance

In reactive pipelines, metrics should separate:

| Metric | Meaning |
|---|---|
| `vault.kv.read.duration` | Latency of GET latest and verification GET version |
| `vault.kv.write.duration` | Latency of CAS POST |
| `vault.kv.cas.conflict` | Count of writes rejected by Vault for stale version |
| `vault.kv.update.success` | Count where **both write and readback** succeeded |
| `vault.kv.update.ambiguous` | Write may have succeeded, yet readback/timeout failed |
| `vault.auth.login/renew.failure` | Auth/session issues, distinct from schema errors |
| `vault.http.inflight` | In-flight request count and connector/pool pressure |
| `vault.kv.retry.count` | Retry counts tagged by operation |

These are **suggested metric names**, not claims that Spring Vault emits them verbatim out of the box. Implement via Micrometer, HTTP connector instrumentation, and authorized Vault audit/telemetry. Never tag with tokens or secret contents; use constant labels such as `engine=kv`, `operation=cas_put`, `result=conflict`.

Optimization guidelines:

- Share `ReactiveVaultOperations` and its reactive session; avoid re-logging in on every subscription while the token is valid.
- Cap concurrency under heavy write traffic; `flatMap` does not globally serialize requests across the app.
- Never size HTTP pools unboundedly; watch latencies, pending queue times, 429/5xx rates, and upstream backpressure.
- Set distinct timeouts/deadlines for **read**, **write**, and **verify**, distinguishing pre-commit errors from ambiguous post-commit failures.
- Never log full `Versioned<Map<...>>` or `VaultResponse` objects.
- Verify token policies stay narrow, and truststores and Vault addresses match the environment.
- Reactive I/O uses threads efficiently while waiting; **it does not make Vault process writes faster or eliminate CAS conflicts**.

## 15. Common Mistakes and Fixes

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Blocking `VaultTemplate` inside WebFlux event loop | Blocks I/O threads, stalls requests | Use genuinely non-blocking `ReactiveVaultOperations` |
| `block()` inside a controller | Thread blocking, poor timeout/cancellation handling | Return `Mono<ResponseEntity<...>>` |
| Calling `subscribe()` inside a service | Fire-and-forget, loses error/trace propagation | Return publisher to caller/WebFlux |
| `kv.put(path, Map)` for read-modify-write | Risks lost updates | Use `Versioned.create(..., currentVersion)` |
| Including `kv-it/data/` in relative path | Wrong route or duplicated segments | Pass only `it/reactive/...` |
| `map` returning a nested Mono | Fails to compose async steps | Use `flatMap` when mapper returns a Publisher |
| `onErrorResume(e -> Mono.empty())` | Can report success even when write failed | Explicit error mapping, fail closed |
| Retrying full POST on timeout | Writes multiple versions ambiguously | Reconcile version/status before retrying |
| Retrying stale CAS with identical payload/version | Keeps conflicting, amplifies load | Re-read latest and recompute with new version |
| Returning raw Vault map over API | Leaks secrets/PII | Result DTO carries version/status only |
| Creating a Vault client per request | Login and connection overhead | Share singleton bean and session manager |
| Using root token to test permissions | False green tests masking ACL bugs | Scoped workload identity + dedicated deny tests |
| Deleting metadata on shared keys | Wipes other teams' version history | Per-test UUID keys and exact-path cleanup in test Vault |
| Assuming GET→PUT→GET is a transaction | Ignores races and partial failures | CAS on PUT + reconciliation/readback |

## 16. Self-Practice Exercises

1. Given version N=3, write the raw HTTP JSON update body carrying CAS=3 and explain why CAS=0 is wrong here.
2. A `Mono<Versioned<...>>` Vault read completes empty. Should you use `switchIfEmpty`, `map`, or `onErrorResume(Mono.empty())` to signal a missing mandatory secret?
3. Suppose requests A and B both read version 3, and A updates it to 4. Can B create version 5 using CAS=3?
4. After `kv.put` returns version 4, why should verification call `kv.get(path, Version.from(4))` instead of always calling latest?
5. If a PUT succeeds but the verification GET times out, can the app truthfully report "the write definitely failed"?
6. Why is `kv.put(path, plainMap)` unsafe for read-modify-write?
7. What is the difference in responsibility between `map` and `flatMap`?
8. What happens if a controller calls `subscribe()` and also returns that same `Mono` to WebFlux?
9. Does a `StepVerifier` test prove Vault policies are valid when all Vault operations are mocked?
10. Why must HTTP clients never choose arbitrary raw Vault paths and mounts in requests?
11. Does `ReactiveVaultOperations` automatically support every imperative cloud auth method? What capability must you verify?
12. Is a reactive chain writing two keys with `Mono.when(kv.put(a,...), kv.put(b,...))` guaranteed to be atomic?
13. If the runtime uses a workload-identity Vault token and its TTL expires, which component handles re-authentication?
14. Why do create/update/delete tests in a Vault lab require dedicated UUID keys and isolated cleanup permissions?

**Hints:** (1) body `{"options":{"cas":3},"data":{...}}`; (2) `switchIfEmpty(Mono.error(...))`; (3) no, must recompute and send CAS=4; (4) reads the exact written version rather than accidentally inspecting a newer concurrent write; (5) no, the write may have committed; (6) lacks version matching; (7) `map` is synchronous, `flatMap` flattens a Publisher; (8) may trigger duplicate writes; (9) no; (10) least privilege + SSRF/route tampering risk; (11) requires reactive authentication steps support; (12) no; (13) reactive session manager per auth capability; (14) prevents deleting data outside test scope.

## 17. Official References

- [Spring Vault — ReactiveVaultOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultOperations.html): entry point, `opsForVersionedKeyValue`, `read/write`, and Reactor API.
- [Spring Vault — ReactiveVaultVersionedKeyValueOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultVersionedKeyValueOperations.html): `Mono<Versioned<...>>`, `put`, CAS, versioned get, delete/undelete/destroy.
- [Spring Vault — ReactiveVaultKeyValueOperations](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/ReactiveVaultKeyValueOperations.html): basic KV v1/v2 operations and CAS limitations.
- [Spring Vault — Versioned](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.html): `Versioned.create(data, version)`, `getData`, and `getVersion`.
- [Spring Vault — Versioned.Version](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Versioned.Version.html): `Version.from(n)`.
- [Spring Vault — AbstractReactiveVaultConfiguration](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/config/AbstractReactiveVaultConfiguration.html): reactive template bean, reactive session manager, and authentication.
- [HashiCorp Vault — KV v2 HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data/`, `options.cas`, versioned read/write, status, and lifecycle.
- [HashiCorp Vault — KV versioning and CAS](https://developer.hashicorp.com/vault/tutorials/secrets-management/versioned-kv): creating versions and compare-and-set.
- [Project Reactor — Mono](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html): `map`, `flatMap`, `switchIfEmpty`, `defer`.
- [Project Reactor — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): verifying publisher signals.
- [Spring Framework — WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): reactive request handling, non-blocking I/O, and error flows.
- [HashiCorp Vault — Policies](https://developer.hashicorp.com/vault/docs/concepts/policies): least privilege on `kv-it/data/...` and `kv-it/metadata/...`.

> **Key takeaway:** the standard reactive chain is **GET latest → validate schema → copy and edit → PUT with CAS=currentVersion → GET exact writtenVersion → return safe metadata**. `ReactiveVaultOperations` avoids blocking threads on I/O, while CAS prevents lost updates **at write time**. Never treat multiple requests as a transaction, never blindly retry writes on timeout, never log secrets, and practice strictly on a **test Vault with an isolated keyspace**.
