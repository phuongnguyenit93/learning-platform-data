# Batch Operations and Per-Item Result Inspection

## 1. Context and Objectives

A Java application may need to encrypt thousands of sensitive data fields during data ingestion, database migration, key rotation, or message processing. If every item triggers a separate HTTP request to HashiCorp Vault, network overhead and latency can rise dramatically. Conversely, if multiple items are combined into one request and the code only inspects the HTTP status code, the program can easily miss **specific items that failed**—or lose successful items when the overall request is flagged with an error code.

In the **Spring Vault (SPRING_VAULT)** module, Java applications use `VaultTemplate`/`VaultOperations`, workload authentication, and Vault policies to access secrets engines. This lesson belongs to the **Extended Engines** chapter and explains how to perform **batch operations and inspect per-item results**, using the **Transit batch API** as the primary example.

By the end of this lesson, you will be able to:

- Distinguish engine-provided batch APIs from Java looping over multiple HTTP requests.
- Use `batch_input`, `batch_results`, and `reference` in Transit.
- Identify per-item errors, whole-request errors, and partial-success outcomes.
- Invoke batches via Spring Vault and accurately correlate results back to source records.
- Handle retries, authorization, monitoring, timeouts, and integration testing safely.

## 2. Batch Operations Do Not Share the Same Meaning Across All Engines

Vault has many kinds of secrets engines. You cannot assume every endpoint supports a generic `batch_input` field. Always read each API's contract before applying it.

| Execution Style | Mechanism | Key Considerations |
| --- | --- | --- |
| **In-engine batch API** | One request carries multiple items and returns multiple results | Individual items may fail; inspect response schema carefully |
| **Application-orchestrated batch** | Java sends multiple single requests with bounded concurrency | Each request has its own status, timeout, lease, and retry |
| **Multi-engine workflow** | E.g., read KV, Transit-encrypt, then issue PKI | No automatic atomic transaction across engines |
| **Batch database update** | JDBC batch after calling Vault | Vault success does not guarantee the DB committed |

**Transit** supports `batch_input` on endpoints such as `encrypt`, `decrypt`, and `rewrap`. Some HMAC/signing operations also support batching, though input and output fields differ. Meanwhile, **KV** does not provide an analogous generic multi-path batch API; to read multiple secrets, applications must orchestrate per the corresponding API. **PKI** and **dynamic secrets** can issue new certificates, tokens/leases, or credentials; when sending multiple requests yourself, errors and retries must be evaluated per individual credential.

This lesson uses Transit to clarify the per-item result model and then generalizes the principles.

## 3. Transit Batch Request and Response

### 3.1. Sending Multiple Values to the Same Key

Suppose an administrator has enabled Transit at mount `transit` and created the key `orders-pii`. The workload has a policy permitting calls to the encrypt endpoint. Request:

~~~http
POST /v1/transit/encrypt/orders-pii
X-Vault-Token: <WORKLOAD_TOKEN>
Content-Type: application/json

{
  "batch_input": [
    { "reference": "row-101", "plaintext": "YWxpY2U=" },
    { "reference": "row-102", "plaintext": "Ym9i" },
    { "reference": "row-103", "plaintext": "Y2Fyb2w=" }
  ]
}
~~~

Each `plaintext` is **Base64 of the raw input bytes**: for example, `YWxpY2U=` represents `alice`. Base64 is only a byte encoding for JSON; it **provides no data confidentiality**. For text data, use UTF-8 consistently; for binary data, Base64-encode `byte[]` directly.

`reference` is an application-supplied identifier echoed by Vault in the corresponding result. Use non-sensitive record IDs unique within the batch; never put emails, tokens, or plaintexts into `reference`.

An illustrative response:

~~~json
{
  "data": {
    "batch_results": [
      { "reference": "row-101", "ciphertext": "vault:v1:<A>" },
      { "reference": "row-102", "ciphertext": "vault:v1:<B>" },
      { "reference": "row-103", "ciphertext": "vault:v1:<C>" }
    ]
  }
}
~~~

Strings `<A>`, `<B>`, and `<C>` are placeholders, not real ciphertexts. Vault returns ciphertexts formatted as `vault:v1:...` (the key version may differ).

**Critical invariant:** Transit preserves the **order** of `batch_results` matching `batch_input`. If `reference` is provided, each result carries it back. Applications should verify **array length, ordering, and `reference`** before writing results back to records. If items are missing, references mismatch, or the response is malformed, abort data updates.

### 3.2. A Batch Is Not an Atomic Transaction

A batch can contain both successful and failed items—for instance, one item having invalid Base64 or missing a derived key's `context`. Never treat a batch request as all-or-nothing. Java code must classify **each item individually**, even when the entire batch shares one HTTP status code.

~~~mermaid
flowchart TD
    A[Read items to process] --> B[Group batches by key and operation]
    B --> C[Send Vault batch_input]
    C --> D{Readable response received?}
    D -- No/timeout --> U[UNKNOWN: reconcile request]
    D -- Yes --> E[Read data.batch_results]
    E --> F[Verify count, index, and reference]
    F --> G{What did each item return?}
    G -- valid ciphertext/plaintext --> H[SUCCEEDED: persist item]
    G -- error --> I[FAILED_INPUT: classify and handle]
    G -- Missing/malformed schema --> U
    H --> J[Record per-item status and metrics]
    I --> J
~~~

## 4. Inspecting Per-Element Results and Errors

### 4.1. Partial-Success Response

For example, the second item fails while the first and third receive ciphertexts:

~~~json
{
  "data": {
    "batch_results": [
      {
        "reference": "row-101",
        "ciphertext": "vault:v1:<A>"
      },
      {
        "reference": "row-102",
        "error": "invalid input"
      },
      {
        "reference": "row-103",
        "ciphertext": "vault:v1:<C>"
      }
    ]
  }
}
~~~

The message `invalid input` here is illustrative. The `error` field is what you must check; exact error strings may vary across Vault versions. For successful items, verify `ciphertext` is a valid string. For items containing `error`, never store a dummy ciphertext or mark them as succeeded.

### 4.2. Distinguishing HTTP Status from Per-Item Status

On Transit endpoints supporting `partial_failure_response_code`, if only some items fail, **HTTP 400 may be returned by default**, even though the response contains successful results for other items. You can request another status code, such as **207**, to handle partial failures:

~~~json
{
  "partial_failure_response_code": 207,
  "batch_input": [
    { "reference": "row-101", "plaintext": "YWxpY2U=" },
    { "reference": "row-102", "plaintext": "!!!invalid!!!" },
    { "reference": "row-103", "plaintext": "Y2Fyb2w=" }
  ]
}
~~~

This **does not** mean every failure returns HTTP 207. If all items fail, the key/mount is wrong, the token expired, the policy denies access, or the request is rejected before processing, Vault can still return standard HTTP error status codes.

| Observation | What Can Be Concluded | Required Handling |
| --- | --- | --- |
| HTTP 2xx and every entry in `batch_results` is valid | Per-item results obtained per response | Persist verified items |
| HTTP 207 containing both `ciphertext`/`error` | Partial failure on an API supporting this status | Separate per-item successes and failures |
| HTTP 400 yet body contains `batch_results` | Some items may have been processed successfully | Read body before deciding on retries |
| HTTP 400/403/404 with no valid results | Request-level or configuration failure | Do not infer per-item completion states |
| HTTP 429/5xx or timeout | Infrastructure failure or uncertain state | Keep as `UNKNOWN` and reconcile |
| Missing items, reference mismatch, or corrupted response | Cannot map results safely | Do not write results to DB |

**Spring Vault note:** many HTTP clients throw an exception on HTTP 400 before business code reads the response body. Therefore, use `partial_failure_response_code=207` where verified supported by the endpoint and version, or configure error-body reading appropriately. Never catch an exception and blindly retry the entire batch without checking what already succeeded.

### 4.3. Input Errors vs. Whole-Request Errors

A single item with bad Base64 is completely different from a token lacking policy permissions. Typical handling:

- **Per-item input error:** fix that item's input/context/ciphertext and retry only that item if appropriate.
- **Auth, key, or mount error:** halt the entire batch, inspect workload authentication and configuration; never broaden permissions blindly.
- **Network/load error:** retry with backoff and limits after evaluating prior state.
- **Schema/reference mismatch:** raise a contract error; above all, prevent assigning one customer's ciphertext to another customer.

## 5. Spring Vault: Batch Encryption Adapter

Java 17+ example using `VaultOperations`, implemented by `VaultTemplate`. The client must be configured with TLS, HTTPS endpoint, and workload `ClientAuthentication`. Java passes paths **without the `/v1/` prefix**.

### 5.1. Data Definitions

~~~java
package com.example.orders.crypto;

public record EncryptInput(String itemId, String value) {}

public record EncryptOutcome(
        String itemId,
        boolean success,
        String ciphertext,
        String errorCategory) {}
~~~

IDs must be stable, unique within the batch, and non-sensitive. `errorCategory` is a normalized label rather than a raw error string from Vault.

### 5.2. Sending the Batch and Validating Every Item

~~~java
package com.example.orders.crypto;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.support.VaultResponse;

@Service
public final class TransitBatchEncryptionService {
    private static final String ENCRYPT_PATH = "transit/encrypt/orders-pii";

    private final VaultOperations vault;

    public TransitBatchEncryptionService(VaultOperations vault) {
        this.vault = vault;
    }

    public List<EncryptOutcome> encryptBatch(List<EncryptInput> inputs) {
        Objects.requireNonNull(inputs, "inputs");

        if (inputs.isEmpty()) {
            return List.of();
        }
        if (inputs.size() > 100) {
            throw new IllegalArgumentException("Batch too large");
        }

        Set<String> seen = new HashSet<>();
        List<Map<String, String>> batch = new ArrayList<>();

        for (EncryptInput input : inputs) {
            Objects.requireNonNull(input, "item");
            Objects.requireNonNull(input.itemId(), "itemId");
            Objects.requireNonNull(input.value(), "value");

            if (input.itemId().isBlank() || !seen.add(input.itemId())) {
                throw new IllegalArgumentException("Duplicate/blank itemId");
            }

            String b64 = Base64.getEncoder().encodeToString(
                    input.value().getBytes(StandardCharsets.UTF_8));
            batch.add(Map.of(
                    "reference", input.itemId(),
                    "plaintext", b64));
        }

        // Transit endpoint supports returning HTTP 207 on partial failures.
        // Request-level errors can still cause Spring Vault to throw.
        VaultResponse response = vault.write(
                ENCRYPT_PATH,
                Map.of(
                        "batch_input", batch,
                        "partial_failure_response_code", 207));

        if (response == null || response.getData() == null) {
            throw new IllegalStateException("Missing Transit data");
        }

        Object raw = response.getData().get("batch_results");
        if (!(raw instanceof List<?> results)
                || results.size() != inputs.size()) {
            throw new IllegalStateException("Invalid batch_results length");
        }

        List<EncryptOutcome> outcomes = new ArrayList<>();

        for (int i = 0; i < results.size(); i++) {
            if (!(results.get(i) instanceof Map<?, ?> item)) {
                throw new IllegalStateException("Invalid item shape");
            }

            String id = inputs.get(i).itemId();
            if (!id.equals(item.get("reference"))) {
                throw new IllegalStateException("Reference mismatch");
            }

            Object error = item.get("error");
            if (error instanceof String message && !message.isBlank()) {
                outcomes.add(new EncryptOutcome(
                        id, false, null, "ITEM_REJECTED"));
                continue;
            }

            Object value = item.get("ciphertext");
            if (!(value instanceof String ciphertext)
                    || !ciphertext.startsWith("vault:v")) {
                throw new IllegalStateException("Missing ciphertext");
            }

            outcomes.add(new EncryptOutcome(
                    id, true, ciphertext, null));
        }

        return List.copyOf(outcomes);
    }
}
~~~

The crucial part is **verifying size and `reference` before returning results**. If `batch_results` has an invalid structure, the adapter throws an exception so the orchestrating layer never accidentally persists mismatched data.

The limit of 100 items is only an **application-chosen example threshold**, not a default Vault limit. In production, bound both **request byte size** and concurrent batch count.

The retry/DB layers are intentionally omitted from this example. If HTTP 400 returns a partial-failure body, a default Spring Vault setup may throw an exception; you need either REST client error-body handling or 207 per API/version before classifying per item. Any exception before reading results must be recorded as **insufficient evidence**, never automatically marking all items as failed.

### 5.3. Writing Results to the Database

~~~java
List<EncryptInput> items = List.of(
        new EncryptInput("c101", "Alice"),
        new EncryptInput("c102", "Bob"),
        new EncryptInput("c103", "Carol"));

List<EncryptOutcome> results = batchService.encryptBatch(items);

for (EncryptOutcome result : results) {
    if (result.success()) {
        // Update only the matching record by itemId.
        repository.saveEncryptedValue(
                result.itemId(), result.ciphertext());
    } else {
        repository.markFailed(
                result.itemId(), result.errorCategory());
    }
}
~~~

This outlines the business layer, where `repository` is an application-defined interface. Use transactions/optimistic locking when saving to avoid overwriting concurrent updates. If Vault succeeded yet the DB write failed, record that state to recover safely.

## 6. Other Batch Operations: Decrypt, Rewrap, HMAC

For **batch decrypt**, the request uses the `ciphertext` field:

~~~json
{
  "batch_input": [
    { "reference": "row-101", "ciphertext": "vault:v1:<A>" },
    { "reference": "row-102", "ciphertext": "vault:v1:<B>" }
  ],
  "partial_failure_response_code": 207
}
~~~

The endpoint is `POST /v1/transit/decrypt/orders-pii`. Successful items in `batch_results[i].plaintext` hold Base64 of the decrypted bytes. Convert to UTF-8 only if the original data was genuinely text. Never return an empty string for a failed item.

For **batch rewrap**, `POST /v1/transit/rewrap/orders-pii` accepts old ciphertexts and returns new ciphertexts encrypted under the current key version. Vault performs decryption/re-encryption internally; the rewrap response never returns plaintext to the application. A migration job may need only `rewrap` permission and persist new ciphertexts using optimistic locking.

| API | Per-Item Input | Success Output | Minimum Vault Permission |
| --- | --- | --- | --- |
| `transit/encrypt/orders-pii` | Base64 `plaintext` | `ciphertext` | `update` on encrypt |
| `transit/decrypt/orders-pii` | `ciphertext` | Base64 `plaintext` | `update` on decrypt |
| `transit/rewrap/orders-pii` | old `ciphertext` | new `ciphertext` | `update` on rewrap |
| Transit HMAC/sign | Base64 `input` and specific params | `hmac` or `signature` | Corresponding endpoint permission |

Never treat HMAC/sign outputs as ciphertexts, and do not assume all endpoints support identical parameters. For **derived keys**, every item must pass the exact Base64 `context` used during encryption. If using **convergent encryption**, assess leakage risks for duplicate values and require distinct nonces; never enable this mode merely to make data searchable.

## 7. Authorization and Workload Identity

Batches remain subject to Vault policies. An encrypt-only job should receive minimal permission:

~~~hcl
path "transit/encrypt/orders-pii" {
  capabilities = ["update"]
}
~~~

A rewrap-only job uses a separate policy:

~~~hcl
path "transit/rewrap/orders-pii" {
  capabilities = ["update"]
}
~~~

An encryption job does not need permission to manage `transit/keys/*` and does not need decrypt permission unless business logic requires decryption. On Kubernetes, use ServiceAccount identities and a Kubernetes auth role to issue workload Vault tokens; in other environments, consider AppRole or JWT/OIDC. Never hardcode root tokens or expose tokens in logs or CI artifacts.

The **TTL of the Vault authentication token** governs when the workload may call Vault. It is distinct from Transit key versions and **dynamic secret leases** in other engines. For long-running jobs, manage token renewal/re-login and classify HTTP 403 as a **request-level** auth/permission failure.

## 8. Per-Item Retries and Consistent State

### 8.1. Never Retry the Whole Batch While Discarding Prior Results

Transit encryption uses random nonces by default, so encrypting the same plaintext twice can yield **different ciphertexts**. Blind retries can overwrite previously stored ciphertexts and break audit trails. For PKI or dynamic credential APIs, retries can even create duplicate certificates or leases. Always consider **each API's side effects** rather than applying a blind shared retry rule across all engines.

Persist state keyed by `jobId` + `itemId`:

| State | Meaning | Next Step |
| --- | --- | --- |
| `PENDING` | Not yet sent | Pick into a batch |
| `IN_FLIGHT` | Sent, awaiting response | Prevent duplicate processing by other workers |
| `SUCCEEDED` | Valid result received and persisted | Do not reprocess unless newly requested |
| `FAILED_INPUT` | Per-item data error | Fix input and retry only that item |
| `FAILED_AUTH_OR_CONFIG` | Request-level policy/key/mount error | Stop job and fix configuration |
| `UNKNOWN` | Timeout or untrusted response | Reconcile before retrying |
| `PERSIST_FAILED` | Vault succeeded, DB save failed | Recover result or reprocess conditionally |

For example, a job encrypts 90/100 items while 10 items have bad Base64. Only those 10 items need fixing and resending—never bundle the 90 already-succeeded items into the new batch. If a timeout occurs before receiving the response, you do not know which items Vault completed: for encryption, plan controlled recomputation without corrupting overwrites; for operations that issue leases/certificates, enforce stricter reconciliation.

### 8.2. Result Correlation Is a Data-Safety Requirement

If a batch mixes data from multiple customers, assigning a ciphertext to the wrong customer is a severe bug even though Vault encrypted properly. You must:

1. Generate a unique, non-sensitive ID per item and persist it with job state.
2. Match response length, index, and `reference`.
3. Block DB updates if the response is missing, malformed, or mismatched.
4. Use version checks or compare-and-set when updating records.
5. Avoid storing plaintext in staging tables, logs, or job metadata.

## 9. Batch Size, Timeouts, and Resource Limits

Very large batches increase latency, payload size, memory consumption, and the duration a single request occupies Vault resources. Choose batch sizes based on measurements with realistic data.

- **Bound by bytes and item count**: include Base64/JSON overhead; never assume Vault accepts arbitrarily large bodies.
- **Group by key/operation**: a single `transit/encrypt/orders-pii` call targets one key; never mix items for different keys.
- **Backpressure**: cap concurrent batches to avoid overloading Vault or the DB.
- **Realistic timeouts**: measure p50/p95/p99 across batch sizes, set timeouts per SLA, and handle indeterminate outcomes.
- **No data leakage**: plaintexts, SecretIDs, tokens, and private keys must never appear in metric labels, URLs, logs, or external exceptions.
- **For large payloads**: consider envelope encryption with a data encryption key rather than pushing huge payloads directly through Transit requests.

## 10. Metrics, Auditing, and Diagnostics

Monitor at **two levels**: request-level and item-level. One request with 1 failed item and 99 successful items must never be reported as "100 failed items."

| Suggested Metric | Meaning |
| --- | --- |
| `vault_batch_requests_total` | Request count by engine, operation, and HTTP status |
| `vault_batch_items_total` | Item count by SUCCEEDED/FAILED_INPUT/UNKNOWN |
| `vault_batch_partial_failures_total` | Batches containing both successes and failures |
| `vault_batch_size` | Number of items per batch |
| `vault_batch_latency_seconds` | p50/p95/p99 latency |
| `vault_batch_retries_total` | Retries by cause |
| `vault_auth_errors_total` | Request-level token/policy errors |

These are suggested application metric names, not built-in Vault metrics. Never put `itemId`, tokens, or ciphertexts into metric labels due to data leakage and high cardinality.

Common errors:

- **400**: invalid input; with Transit batches, partial results may exist in the body.
- **403**: workload lacks permission, expired token, or wrong role.
- **404**: wrong mount, key, or endpoint.
- **429/5xx**: rate limiting or Vault/infra disruption; requires bounded retries.
- **Timeout**: request outcome indeterminate; never assume nothing was processed.
- **Schema/reference mismatch**: risk of data corruption; raise an error and halt DB writes.

Correlate Vault audit events and application logs by `jobId`, timestamp, and operation type; there is no need to log plaintext-bearing requests. Token lifetimes, leases, and key rotation limits must be monitored separately.

## 11. Integration Testing and Failure Scenarios

Unit tests can verify mapping and state machines, but **integration tests against an isolated test Vault** are essential to verify actual batch contracts and policies. Never use production credentials in tests.

Scenarios to verify:

1. **All items valid**: send three Unicode strings, receive three ciphertexts, verify references and accurate decrypt round-trip.
2. **One bad item**: place invalid Base64 between two valid items; confirm per-item error while the other items still succeed.
3. **Partial HTTP status**: verify default 400 behavior and `partial_failure_response_code=207` on your Vault version.
4. **All items invalid**: ensure code does not treat the request as successful merely because 207 was specified.
5. **Insufficient permissions**: an encrypt-only token cannot call decrypt or rewrap.
6. **Rotation and rewrap**: encrypt under an old key version, rotate, batch-rewrap, and verify decryption still succeeds.
7. **Reference/length mismatch**: use a synthetic response to confirm the mapper rejects it and writes no corrupted data.
8. **Timeout and DB write failure**: mark `UNKNOWN` or `PERSIST_FAILED` without wiping previously succeeded results.
9. **Load test**: measure batch size, throughput, concurrency, and latency against test Vault.

JUnit 5 + AssertJ sketch:

~~~java
@Test
void batchEncryptPreservesReferences() {
    List<EncryptInput> inputs = List.of(
            new EncryptInput("row-a", "Hello"),
            new EncryptInput("row-b", "Data"));

    List<EncryptOutcome> results = batchService.encryptBatch(inputs);

    assertThat(results).hasSize(2);
    assertThat(results)
            .extracting(EncryptOutcome::itemId)
            .containsExactly("row-a", "row-b");
    assertThat(results).allMatch(EncryptOutcome::success);
    assertThat(results).allSatisfy(result ->
            assertThat(result.ciphertext()).startsWith("vault:v"));
}
~~~

This is a test sketch; Spring Vault beans, test keys, and Vault fixtures must be supplied by the project. The most critical test for this topic is **one item failing while valid items still map cleanly to their results**.

## 12. Practice Exercise: Encrypting a Customer List

**Context:** a Java job needs to encrypt a personal data field for 5,000 customers before writing to a new data store.

1. In test Vault, create Transit key `orders-pii` and a workload policy permitting only encrypt.
2. Take 20 test records, generate stable `reference` values, and split into small batches.
3. Call Spring Vault with `batch_input` and verify the partial-failure status code setting.
4. Inject one invalid Base64 value in a manual test request; inspect both the HTTP status and `batch_results`.
5. Persist ciphertexts of successful items by ID; isolate failed items for data remediation.
6. Simulate 403 errors, timeouts, duplicate references, and DB save errors; verify safe job handling.
7. Measure throughput, latency, and error rates as batch size varies without logging plaintext.

**Self-check questions:**

1. Why can an HTTP 400 batch response still contain successfully encrypted items?
2. Why should you check both index and `reference`?
3. When one item reports `error`, should you mark the entire batch as failed?
4. What does `partial_failure_response_code=207` solve, and what does it not solve?
5. Why does a Transit batch not guarantee atomic DB updates?
6. Why should encrypt and decrypt policies be separated?
7. Upon a timeout, what information determines whether retrying is safe?
8. Why can't you assume KV, PKI, or dynamic secrets share Transit's batch API?

## 13. Summary

**Batch operations** reduce HTTP round trips to Vault, yet demand **per-element result inspection**. In Transit, `batch_input` carries items to process, `batch_results` responds in order, `reference` aids correlation, and `error` flags failed items. HTTP status codes—even 207 or 400—never replace reading every element.

In **Spring Vault**, use `VaultTemplate`/`VaultOperations` with workload authentication, least-privilege policies, schema and reference verification, selective retries, `UNKNOWN` state tracking, and integration tests. When extending to other engines, always verify each endpoint's contract and corresponding token/lease/secret lifecycle.

**API Reference:** [HashiCorp Vault Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit). Verify `batch_input`, `batch_results`, and `partial_failure_response_code` against your deployed Vault version.
