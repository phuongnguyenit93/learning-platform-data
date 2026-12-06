# Batch Processing and Per-Item Errors in Spring Vault Transit

## Objectives and Use Cases

In **Spring Vault**, a Java application can invoke HashiCorp Vault through `VaultTemplate` and `VaultTransitOperations` to encrypt or decrypt data without holding encryption keys inside the application process. When a business request has multiple values to process, Transit allows sending the entire group in a single `batch_input` call. The main benefit is reducing network round trips and per-HTTP-request overhead; **a batch must not be treated as an atomic transaction**.

For example, a service importing 1,000 orders must encrypt recipient information. If one order's data is invalid, the application must record that exact order, preserve confirmed valid results, and identify which items need reprocessing. Checking only the HTTP status or catching a single generic exception loses critical per-item information.

After this lesson, you will be able to:

- Distinguish **request-level** errors from **per-item** errors in a Transit batch.
- Use Spring Vault's batch API for `encrypt`, `decrypt`, and `rewrap`, correlating results back to inputs.
- Understand `batch_input`, `batch_results`, `reference`, `error`, and `partial_failure_response_code` in the Vault HTTP API.
- Design result persistence, retries, monitoring, and testing so errors are never dropped or retried uncontrollably.

## 1. The Transit Batch Contract

Assume Transit is mounted at `transit` and the key `orders-key` already exists:

| Operation | Vault HTTP Endpoint | Input Array | Per-Item Success Value |
|---|---|---|---|
| Encrypt | `POST /v1/transit/encrypt/orders-key` | `batch_input` containing `plaintext` | `ciphertext` |
| Decrypt | `POST /v1/transit/decrypt/orders-key` | `batch_input` containing `ciphertext` | `plaintext` |
| Re-encrypt to new key version | `POST /v1/transit/rewrap/orders-key` | `batch_input` containing `ciphertext` | New `ciphertext` |

In the Vault HTTP API, `plaintext` must be the **Base64 of the original byte sequence**, not a character string placed directly into JSON. The decrypted `plaintext` result is also Base64. Base64 is merely a binary data representation, **not security encryption**. Conversely, `ciphertext` returned by Transit typically looks like `vault:v1:...` and should be stored verbatim for future use.

Example request encrypting two strings `hello` and `world` (Base64 `aGVsbG8=` and `d29ybGQ=` respectively):

```http
POST /v1/transit/encrypt/orders-key HTTP/1.1
X-Vault-Token: <token-issued-by-auth-session>
Content-Type: application/json

{
  "batch_input": [
    {"reference": "order-701", "plaintext": "aGVsbG8="},
    {"reference": "order-702", "plaintext": "d29ybGQ="}
  ]
}
```

A successful response has the `data.batch_results` structure. The **structural illustration** below uses shortened ciphertexts, not decryptable ciphertexts:

```json
{
  "data": {
    "batch_results": [
      {"reference": "order-701", "ciphertext": "vault:v1:<ciphertext-701>"},
      {"reference": "order-702", "ciphertext": "vault:v1:<ciphertext-702>"}
    ]
  }
}
```

Vault **preserves the order** of batch results relative to the input items. The `reference` field is a client-assigned identifier for correlating results and is scoped only to that batch request. Even when `reference` is present, the system should verify the item count and cross-check IDs; do not infer order from the iteration order of a map structure at the business layer.

One Transit key can be used for multiple items in a batch. If the key was created with the *derived* mechanism, each item must supply its corresponding `context` (Base64 in the HTTP API), and decryption/rewrap must use the exact context for that data. `context` is part of the cryptographic input, not merely a grouping label.

### Batch Does Not Equal Atomicity

When some items succeed and some fail, Vault can return individual results per item. There is no "all-or-nothing / full rollback" guarantee. The application should track the state of each business object independently of the overall HTTP request outcome.

```mermaid
flowchart TD
    A[Application builds batch with unique IDs] --> B[Vault Transit]
    B --> C{Valid batch response received?}
    C -->|Yes| D[Read result at each position]
    D --> E[Success: store ciphertext]
    D --> F[Error: store normalized status and reason]
    C -->|No| G[Batch outcome unconfirmed]
    G --> H[Reconcile before retrying]
```

## 2. Three Error Classes to Separate

**Class 1 — per-item data error.** One item has malformed `ciphertext`, wrong `context`, a disallowed key version for decryption, or invalid Base64 data. Remaining items can still be processed. In a readable batch response, the failed item carries an `error` field instead of a success value. The error string returned by Vault is technical information; map it to an application error code before surfacing to users.

**Class 2 — request-level or authorization error.** Expired token, policy denies `transit/decrypt/orders-key`, non-existent key, invalid JSON body, or every item failed. In this case the application may receive a client exception instead of a result list. Never assume any item completed.

**Class 3 — transport error or indeterminate outcome.** Timeout, connection reset, unavailable Vault node, or client cancellation mid-flight leaves the application uncertain how far Vault processed. Do not mark all items `FAILED` and blindly resend; the right initial state is `UNKNOWN`/`PENDING_RECONCILIATION`, allowing checks against storage before deciding on controlled retries.

### Common Pitfall: HTTP 400 When Some Items Still Succeeded

Per the Vault Transit HTTP API, when **some items fail while others succeed**, Vault defaults to HTTP **400**. Depending on the client's HTTP error handling, Spring Vault or a REST layer may throw an exception before application code can read `batch_results`.

Two points to remember:

1. **HTTP 400 is not sufficient to conclude every item failed.** Inspect the response body (if accessible to the client) and preserve confirmed results.
2. For `encrypt` and `decrypt` endpoints, Vault supports the top-level parameter `partial_failure_response_code` to choose a different HTTP code for partial failures. For example, setting `200` lets the client receive the body and inspect `batch_results`; **HTTP 200 here also does not mean every item succeeded**. If all items fail, Vault still returns an error status.

Do not change `partial_failure_response_code` to `200` just to "avoid exceptions" without code checking `error` on **every** result. For sensitive data, a decryption error can signal tampered data, wrong context, or access to an invalid key version and must be investigated.

**Illustrative** example of a decrypt response containing one valid result and one error:

```json
{
  "data": {
    "batch_results": [
      {"reference": "order-701", "plaintext": "aGVsbG8="},
      {"reference": "order-702", "error": "<error-message-from-vault>"}
    ]
  }
}
```

In this example, only `order-701` has valid decrypted data. `order-702` must be kept as a distinct error; do not convert it to an empty string, implicit `null`, or default value to continue business processing.

## 3. Batch Operations with `VaultTemplate` and `VaultTransitOperations`

In real environments, create the Transit key and grant permissions to the workload before running the application. For example, with an initialized Vault and an admin session **used only during provisioning**, create the key via:

```bash
vault secrets enable transit
vault write -f transit/keys/orders-key
```

If the `transit` mount already exists, skip `vault secrets enable`. Example minimal policy for an application that needs both encryption and decryption:

```hcl
path "transit/encrypt/orders-key" {
  capabilities = ["update"]
}

path "transit/decrypt/orders-key" {
  capabilities = ["update"]
}
```

Add `transit/rewrap/orders-key` with `update` when rewrap is genuinely needed. Authenticate the application using a workload-appropriate mechanism (e.g., Kubernetes Auth, AppRole, or an organization-managed method), use short-lived tokens, and configure `VaultTemplate`/Spring Vault session management. Never embed root tokens in source code.

The Java example below assumes Spring already has a `VaultTemplate` bean and the application uses Java 17+ with Spring Vault supporting the batch APIs:

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.VaultException;
import org.springframework.vault.core.VaultTemplate;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.Ciphertext;
import org.springframework.vault.support.Plaintext;
import org.springframework.vault.support.VaultEncryptionResult;

@Service
public class TransitBatchService {

    private static final String KEY = "orders-key";
    private final VaultTransitOperations transit;

    public TransitBatchService(VaultTemplate vaultTemplate) {
        this.transit = vaultTemplate.opsForTransit();
    }

    public record OrderInput(String id, String sensitiveValue) {}
    public record OrderResult(String id, String ciphertext, String errorCode) {}

    public List<OrderResult> encrypt(List<OrderInput> inputs) {
        if (inputs.isEmpty()) {
            return List.of();
        }

        List<Plaintext> request = inputs.stream()
            .map(item -> Plaintext.of(item.sensitiveValue(), StandardCharsets.UTF_8))
            .toList();

        final List<VaultEncryptionResult> results;
        try {
            results = transit.encrypt(KEY, request);
        } catch (VaultException ex) {
            // Request failed or no reliable batch result was returned.
            // Orchestrator marks UNKNOWN and reconciles before retrying.
            throw new IllegalStateException("Unable to confirm Transit batch", ex);
        }

        if (results == null || results.size() != inputs.size()) {
            throw new IllegalStateException("Transit result count does not match input");
        }

        List<OrderResult> output = new ArrayList<>(results.size());
        for (int i = 0; i < results.size(); i++) {
            VaultEncryptionResult result = results.get(i);
            String id = inputs.get(i).id();

            if (result.isSuccessful()) {
                Ciphertext encrypted = Objects.requireNonNull(result.get());
                output.add(new OrderResult(id, encrypted.getCiphertext(), null));
            } else {
                // result.getCause() holds the technical cause for telemetry.
                // Do not call result.get() when isSuccessful() == false.
                output.add(new OrderResult(id, null, "TRANSIT_ITEM_FAILED"));
            }
        }
        return List.copyOf(output);
    }
}
```

Key takeaways from this snippet:

- `Plaintext.of(text, StandardCharsets.UTF_8)` converts characters to bytes with the right charset; Spring Vault handles Base64 when building the HTTP payload. **Do not Base64-encode a second time** when using `Plaintext`.
- `encrypt(KEY, List<Plaintext>)` is a Transit batch call; the resulting `List<VaultEncryptionResult>` matches input order.
- `isSuccessful()` is checked before `get()`. On an individual error, `getCause()` exposes the exception; `get()` may throw `VaultException` if called on a failed element.
- Business `id` is kept outside the `Plaintext` list and correlated by index. Spring Vault's strongly typed interface does not replace checking `reference` when using the JSON API directly.
- An exception thrown for the entire request **before receiving the list** is fundamentally different from a failed `VaultEncryptionResult` at one index. Callers need separate handling and state persistence branches for the two cases.

### Batch Decryption and Rewrap

Relevant signatures on `VaultTransitOperations`:

```java
List<VaultDecryptionResult> decrypt(String keyName, List<Ciphertext> batchRequest);
List<VaultEncryptionResult> rewrap(String keyName, List<Ciphertext> batchRequest);
```

Decryption example once valid ciphertexts are available:

```java
List<Ciphertext> cipherBatch = encryptedValues.stream()
    .map(Ciphertext::of)
    .toList();

List<VaultDecryptionResult> results = transit.decrypt("orders-key", cipherBatch);
for (int i = 0; i < results.size(); i++) {
    VaultDecryptionResult item = results.get(i);
    if (item.isSuccessful()) {
        byte[] clearBytes = item.get().getPlaintext();
        // Use clearBytes directly; only decode UTF-8 when original data is text.
        String clearText = new String(clearBytes, StandardCharsets.UTF_8);
        // Associate clearText with the input ID at index i and use within authorized scope.
    } else {
        // Associate DECRYPT_FAILED with the exact ID at index i.
    }
}
```

The snippet above is an **integration fragment**: `encryptedValues`, `transit`, result persistence, and input validation are provided by application code. For `rewrap`, call `transit.rewrap("orders-key", cipherBatch)` and inspect each `VaultEncryptionResult` similarly to encryption. Rewrap produces ciphertexts under the current key version without returning plaintext to the application; it does not automatically update ciphertexts stored in the database.

If the key has `derived` enabled, construct a context as follows and **supply that exact context again** on decryption:

```java
var context = VaultTransitContext.fromContext(
    "tenant-A".getBytes(StandardCharsets.UTF_8));

Plaintext input = Plaintext.of("secret", StandardCharsets.UTF_8).with(context);
Ciphertext encrypted = transit.encrypt("derived-orders-key", input);
Plaintext decrypted = transit.decrypt("derived-orders-key", encrypted.with(context));
```

Here `VaultTransitContext` belongs to package `org.springframework.vault.support`. The `derived-orders-key` key must be **pre-configured** for derivation; the snippet only illustrates attaching context, not creating that key.

## 4. Reading Per-Item Errors from the HTTP API: Using `VaultTemplate.write`

The strongly typed `VaultTransitOperations` API is convenient for common tasks, but does not directly expose passing the top-level `partial_failure_response_code` parameter. If business requirements need to inspect `batch_results` on partial failures and want HTTP 200 for that branch, call the specific endpoint using `VaultTemplate.write(path, body)` with the configured Spring Vault session.

The example below sends two values to encrypt and **actively inspects each result**. Required imports are `java.util.*`, `java.nio.charset.StandardCharsets`, `org.springframework.vault.core.VaultTemplate`, `org.springframework.vault.support.VaultResponse`:

```java
List<Map<String, Object>> batchInput = List.of(
    Map.of("reference", "order-701", "plaintext",
        Base64.getEncoder().encodeToString("hello".getBytes(StandardCharsets.UTF_8))),
    Map.of("reference", "order-702", "plaintext",
        Base64.getEncoder().encodeToString("world".getBytes(StandardCharsets.UTF_8)))
);

Map<String, Object> body = Map.of(
    "batch_input", batchInput,
    "partial_failure_response_code", 200
);

VaultResponse response = vaultTemplate.write("transit/encrypt/orders-key", body);
if (response == null || response.getData() == null) {
    throw new IllegalStateException("Vault returned no data");
}

Object raw = response.getData().get("batch_results");
if (!(raw instanceof List<?> batchResults)
        || batchResults.size() != batchInput.size()) {
    throw new IllegalStateException("Missing or mismatched batch_results count");
}

for (int i = 0; i < batchResults.size(); i++) {
    if (!(batchResults.get(i) instanceof Map<?, ?> item)) {
        throw new IllegalStateException("Malformed batch item");
    }

    String expectedId = (String) batchInput.get(i).get("reference");
    if (!Objects.equals(expectedId, item.get("reference"))) {
        throw new IllegalStateException("Result does not match reference");
    }

    if (item.get("error") instanceof String) {
        // Persist FAILED state for expectedId, encoding the reason code for tracking.
    } else if (item.get("ciphertext") instanceof String ciphertext
            && !ciphertext.isBlank()) {
        // Persist ciphertext for expectedId using a safe/idempotent write mechanism.
    } else {
        throw new IllegalStateException("Batch item missing valid result");
    }
}
```

`VaultTemplate.write` can throw exceptions on HTTP errors such as 403, 5xx, full-batch errors, or timeouts; the snippet only illustrates the **readable-response branch**. In a real application, wrap this call with request-level exception handling, enforce unique IDs, bound batch sizes, and persist state so partial writes interrupted midway can still be reconciled.

For `decrypt`, the approach is similar except each item sends `ciphertext`, and the success branch reads Base64 `plaintext` and decodes it via `Base64.getDecoder().decode(...)`. Do not turn every decryption error into an automatic retry: tampered ciphertext or wrong context requires investigating the data source and integrity.

## 5. State Management, Retries, and Performance

A practical design tracks state per **item ID**, such as `PENDING`, `SUCCEEDED`, `FAILED_VALIDATION`, `FAILED_CRYPTO`, `UNKNOWN`. You can record `batchId`, `itemId`, `attempt`, `operation`, `keyAlias`, `durationMs`, `reasonCode`, and update timestamp, while avoiding logging plaintext, tokens, full ciphertexts, or error bodies containing sensitive data.

| Scenario | What Can Be Concluded | Appropriate Action |
|---|---|---|
| Valid `batch_results[i].ciphertext` read | Encryption of item `i` succeeded | Store ciphertext alongside ID and success status |
| `batch_results[i].error` read | Only item `i` reported an error | Record error code, classify error before retrying |
| HTTP 400 with some successful results | Mixed outcomes may exist | Preserve detailed response if available; do not treat all items identically |
| HTTP 403 or access permission error | Workload is not permitted to perform operation | Fix authentication/policy; do not retry aggressively |
| Timeout/connection drop, no reliable response | Exact outcome of request is unknown | Mark `UNKNOWN`, reconcile state, and retry with control |
| All items fail or malformed response body | No verified result set exists | Mark request failure, investigate input/contract |

Recommended retry workflow:

1. **Generate a stable `itemId`** and persist the task record before sending the batch; split data into moderately sized chunks.
2. **Process the response per item**; persist successes by ID with duplicate-write protection (e.g., unique key / conditional upsert).
3. **Classify errors**: invalid input data, wrong context, disallowed key version, or missing permissions typically require fixing data/configuration; 429/503 or network errors can be retried with bounded exponential backoff and jitter.
4. **Resend only items that genuinely need retrying** after reconciliation. For `UNKNOWN` state, check the database, queue, and task records first before calling again.
5. **Cap retry attempts**, routing persistently failing items to a dead-letter/review queue so one item does not stall the entire pipeline.

Standard Transit encryption can generate **different ciphertexts for the same plaintext** across separate calls. Thus, retrying an encryption does not guarantee identical output to the previous attempt. Idempotency must be enforced at the **data storage / business ID layer**, not by comparing two ciphertexts. Rewrap also needs conditional update rules to prevent overwriting newer ciphertext with older results under concurrent processing.

### Choosing Batch Size

The number of items per batch is an operational parameter that must be measured. Batches that are too small increase HTTP overhead; batches that are too large increase memory, body size, wait times, and the blast radius needing reconciliation on request failure. Vault's HTTP API has a default request size limit of **32 MB**, configurable at the listener; this is not a recommendation to send batches close to that limit.

Start with a moderate chunk size, measure `p50/p95/p99` latency, per-item error rates, request sizes, and Vault load. If multiple tenants or keys have different policies, group batches cleanly by **key and context requirements**, without mixing scenarios that require different policies/keys in the same endpoint call.

## 6. Monitoring and Integration Testing

The system should expose at least metrics distinguishing `batch_request_total`, `transit_item_success_total`, `transit_item_failure_total`, `transit_batch_unknown_total`, `transit_request_duration`, and items per batch. Label by operation, approved key alias, and normalized error category; avoid per-record unique ID labels to prevent cardinality explosion.

Integration test matrix against a test Vault (dev server or Testcontainers if infrastructure supports it):

| Test Case | What Must Be Verified |
|---|---|
| Encrypt three valid strings then decrypt back | All three results present, right order/IDs, original bytes match round-trip |
| Decrypt batch with one valid and one invalid ciphertext | Record per-item results; do not lose the successful item if response is readable |
| Use `partial_failure_response_code: 200` with partial failure | Must still check `error` on every item despite HTTP 200 |
| All items invalid | Application handles request-level error; does not assume a complete list |
| Token lacks `transit/decrypt/<key>` | Returns appropriate permission error, does not retry as transient network fault |
| Derived key with right context and wrong context | Right context decrypts; wrong context must be treated as cryptographic error |
| Simulated duplicate ID, missing element, or mismatched `reference` | Detects contract violation and prevents mis-saving records |
| Timeout after request was sent | Transitions to unconfirmed state, does not record false success |

For hands-on practice, encrypt a batch using `VaultTransitOperations.encrypt`, decrypt it back with batch `decrypt`, then intentionally include one invalid ciphertext in the decrypt batch. Observe **HTTP status**, `batch_results` (when accessing the HTTP API), and `isSuccessful()` results (when Spring Vault returns the list). Finally, revoke `decrypt` permission from the workload token to see the difference between per-item failures and request-wide authorization failures.

## 7. Key Rules to Remember

- Transit batching reduces network calls, but **is not atomic** and does not handle retries automatically.
- `reference` in the HTTP API and business IDs must be explicitly correlated; Spring Vault's strongly typed batch APIs preserve result ordering so the application can pair results with input IDs.
- **Check per-item status**: `error` in the JSON API or `isSuccessful()`/`getCause()` in the Java API; never rely solely on HTTP status.
- `partial_failure_response_code` changes how HTTP reports partial errors for `encrypt`/`decrypt`; even if `200` is chosen, the application must still check `batch_results` for errors.
- When no reliable response is received, store an unconfirmed state, reconcile, and retry with bounds; keep tokens, plaintext, and sensitive details out of logs.

## Official References

1. [HashiCorp Vault — Transit secrets engine HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit): `batch_input`, `reference`, `batch_results`, `partial_failure_response_code`, `encrypt`/`decrypt`/`rewrap`.
2. [Spring Vault — `VaultTransitOperations`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html): batch encryption, decryption, and rewrap APIs.
3. [Spring Vault — `AbstractResult`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/AbstractResult.html): `isSuccessful()`, `getCause()`, `get()` for reading per-item errors.
4. [Spring Vault — `Plaintext`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Plaintext.html) and [`Ciphertext`](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Ciphertext.html): representing binary inputs, ciphertext, and context.
