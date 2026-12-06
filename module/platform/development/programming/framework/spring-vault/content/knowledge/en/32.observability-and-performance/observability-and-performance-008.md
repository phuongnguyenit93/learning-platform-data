# Batching Requests When the Engine Supports It

## 1. The Performance Problem in Spring Vault

A Java application using **Spring Vault** may invoke **`VaultTemplate`/`VaultOperations`** to read KV secrets, perform Transit encryption, request PKI certificates, or manage tokens and leases. Under high data volumes, calling Vault individually for each item adds extra HTTP round trips, network latency, authentication/routing overhead, and pressure on Vault.

**Batching** means sending multiple elements **in a single request to an endpoint that supports batching**, rather than issuing one request per element. The clearest example in HashiCorp Vault is the **Transit Secrets Engine**: its encrypt, decrypt, rewrap, and several other cryptographic APIs accept a **`batch_input`** field. Spring Vault provides corresponding batch methods for encrypt/decrypt/rewrap.

Lesson objectives:

- Understand the differences between batching, concurrency, and retries.
- Identify endpoints that support batching, avoiding the assumption that every secrets engine supports it.
- Build list-encryption/decryption requests using **`VaultTransitOperations`** in Java.
- Preserve item ordering and identifiers while checking both per-item and whole-request errors.
- Design limits for batch size, byte size, wait time, and concurrency.
- Measure latency, throughput, p95/p99, CPU, request count, and error rates.
- Protect sensitive data, enforce per-workload authorization policies, and write integration tests.

Illustrative scenario: the **`orders-api`** service needs to encrypt 70 order identifier strings before saving them to the database. Sample values like **`order-001`** and **`order-002`** are dummy data containing no real secrets.

## 2. True Batching Differs from Sending Concurrent Individual Requests

~~~mermaid
flowchart TB
    subgraph Single["70 individual calls"]
        S["Application"] --> R1["HTTP: encrypt item 1"]
        S --> R2["HTTP: encrypt item 2"]
        S --> R3["... 68 other HTTP requests"]
    end
    subgraph Batch["Batching 32 items/batch"]
        B["Application"] --> T1["HTTP: batch 1 - 32 items"]
        B --> T2["HTTP: batch 2 - 32 items"]
        B --> T3["HTTP: batch 3 - 6 items"]
    end
~~~

In the 70-item example, with a limit of 32 items/batch, the application sends **3 batch requests** when there are no errors or retries. Using 70 individual calls via **`CompletableFuture`** still produces **70 HTTP requests**, even though they execute concurrently.

A theoretical cost model helps visualize this:

- Calling N items individually: cost approximates **N × (L + C)**.
- Sending one batch of N items: cost approximates **L + N × C + B**.

Here **L** is the fixed per-request overhead, **C** is the computation cost per item, and **B** is the batch serialization/parsing cost. This is only an explanatory model; real performance depends on the Vault cluster, TLS, HSM, data sizes, concurrency, CPU, and network. Batching cuts round trips but **does not skip cryptographic work for each item**.

| Factor | Individual Calls | Batch Request |
| --- | --- | --- |
| HTTP calls for N items | N | Potentially 1 or a few requests |
| Fixed request overhead | Repeated many times | Paid fewer times |
| Cryptographic cost | Processed per item | Still processed per item |
| Payload size | Small per request | Scales with item count |
| Single-item error | Isolated to one request | Can become a per-element error |
| Item wait time | No waiting to accumulate | May wait for full batch or max wait |
| Observability | Request latency | Measure both request latency and item latency |
| Retries | Per request | Must account for partially succeeded results |

**Do not equate batching with caching:** batching reduces calls for items processed together; caching reduces calls when data may be reused. Secret caching requires separate handling of TTL, revocation, rotation, and consistency.

## 3. Choosing the Right Engine and Endpoint

**Batching is valid only when the endpoint contract allows it.** You cannot arbitrarily add **`batch_input`** to any request and expect Vault to perform multiple operations.

| Engine / Operation | Relevant Batch Support | How to Apply |
| --- | --- | --- |
| **Transit encrypt/decrypt/rewrap** | Supports **`batch_input`** and Spring Vault `List` overloads | Primary scope of examples |
| **Transit HMAC/sign/verify** | Certain HTTP endpoints accept **`batch_input`** | Read the exact algorithm and schema docs |
| **KV v1/v2 multi-path reads** | Standard KV API reads by single path; no generic batch-get | Do not fake batching with multi-path bodies |
| **Database dynamic credentials** | Reading credentials can issue new leases | Never batch or retry as pure reads |
| **PKI issue** | Issues individual certificates per role and request | Never assume batch support unless the endpoint provides it |
| **Token/lease and wrapping** | Distinct lifecycles, permissions, and side effects | Use dedicated APIs; never mix into Transit batches |
| **System API** | Manages config, mounts, auth, and policies | Never arbitrarily batch administrative requests |

If using a custom secrets engine plugin or a specific Vault version, verify the request/response schema from docs for **the exact endpoint and exact version**. Raising concurrency does not create a batch API and can overload the cluster.

## 4. Transit HTTP API with `batch_input`

Suppose an administrator enabled Transit at mount **`transit`** and created key **`orders`**. Endpoints:

~~~text
POST /v1/transit/encrypt/orders
POST /v1/transit/decrypt/orders
POST /v1/transit/rewrap/orders
~~~

A request encrypting three items:

~~~json
{
  "batch_input": [
    {"plaintext": "b3JkZXItMDAx", "reference": "item-001"},
    {"plaintext": "b3JkZXItMDAy", "reference": "item-002"},
    {"plaintext": "b3JkZXItMDAz", "reference": "item-003"}
  ]
}
~~~

The **`plaintext`** value must be **Base64-encoded plaintext bytes** when calling Vault HTTP directly. The three strings above represent **`order-001`**, **`order-002`**, and **`order-003`**. Base64 is merely an encoding for safe JSON transport, **not a security mechanism**.

A successful response has the shape:

~~~json
{
  "data": {
    "batch_results": [
      {"ciphertext": "vault:v1:<demo-1>", "reference": "item-001"},
      {"ciphertext": "vault:v1:<demo-2>", "reference": "item-002"},
      {"ciphertext": "vault:v1:<demo-3>", "reference": "item-003"}
    ]
  }
}
~~~

**Strings with `<` and `>` are descriptive placeholders**, not valid ciphertexts for decryption. When calling real Vault, ciphertext entries hold encrypted results returned by the engine.

Key points to remember:

1. **One endpoint binds to one key** via **`orders`** in the URL. Items using another key must be grouped into a separate request.
2. **`batch_results` preserves order** matching **`batch_input`**; raw HTTP supports an optional **`reference`** field for correlation.
3. If the key uses **key derivation**, each item may need a properly formatted **`context`**; the same context must be provided when decrypting.
4. When using **`batch_input`**, top-level plaintext/context parameters may be ignored; populate the per-item schema accurately.
5. One bad element can cause **a single item to fail** while others succeed. Error handling in Section 8 is mandatory.

### Per-Workload Authorization

Grant permissions only for required paths:

~~~hcl
path "transit/encrypt/orders" {
  capabilities = ["update"]
}

path "transit/decrypt/orders" {
  capabilities = ["update"]
}
~~~

An encrypt-only service **does not need** decrypt permission. Batching does not bypass ACLs; Vault enforces policies on the endpoint just as for single calls. Never use a root token in applications.

For lab setup (administrator only, and only when the mount/key does not yet exist):

~~~bash
vault secrets enable -path=transit transit
vault write -f transit/keys/orders
~~~

Do not put mount-enabling or key-creation commands into a business application's startup hook. Applications should only use keys provisioned through administrative workflows.

## 5. Calling Batch APIs with Spring Vault

Spring Vault exposes these methods:

~~~java
List<VaultEncryptionResult> encrypt(
        String keyName, List<Plaintext> batchRequest);

List<VaultDecryptionResult> decrypt(
        String keyName, List<Ciphertext> batchRequest);
~~~

These are actual overloads on **`VaultTransitOperations`**. **`Plaintext`** and **`Ciphertext`** are Spring Vault value objects; result objects provide **`isSuccessful()`**, **`getCause()`**, and **`get()`**.

Short Java 17 example:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.List;

import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.Plaintext;
import org.springframework.vault.support.VaultEncryptionResult;

VaultTransitOperations transit = vaultOperations.opsForTransit();

List<Plaintext> input = List.of(
        Plaintext.of("order-001", StandardCharsets.UTF_8),
        Plaintext.of("order-002", StandardCharsets.UTF_8),
        Plaintext.of("Order 003 — €", StandardCharsets.UTF_8));

List<VaultEncryptionResult> encrypted = transit.encrypt("orders", input);

if (encrypted.size() != input.size()) {
    throw new IllegalStateException("Invalid batch result count");
}

for (int i = 0; i < encrypted.size(); i++) {
    VaultEncryptionResult item = encrypted.get(i);

    if (!item.isSuccessful()) {
        throw new IllegalStateException(
                "Encryption failed at index " + i, item.getCause());
    }

    // Value to store comes from item.get().getCiphertext().
    // Never log full ciphertext or plaintext.
}
~~~

**Specify UTF-8 explicitly** with **`Plaintext.of(value, StandardCharsets.UTF_8)`** to avoid charset mismatches. For binary data, use **`Plaintext.of(byte[])`**. Spring Vault handles the required encoding when calling Transit; do not manually Base64-encode a string before passing it to **`Plaintext.of`**.

If Transit is mounted at a path other than **`transit`**, use **`vaultOperations.opsForTransit(mountPath)`**. The library and authentication still require proper Vault endpoint/TLS configuration.

## 6. Java Service Splitting 32-Item Batches and Preserving Order

The example below sets **`MAX_ITEMS_PER_BATCH = 32`** as an **application decision**, not a default Vault-imposed limit. Both encrypt and decrypt split lists into batches, checking result counts and per-item status.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.stereotype.Service;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultTransitOperations;
import org.springframework.vault.support.Ciphertext;
import org.springframework.vault.support.Plaintext;
import org.springframework.vault.support.VaultDecryptionResult;
import org.springframework.vault.support.VaultEncryptionResult;

@Service
public class OrderTransitBatchService {

    private static final String KEY_NAME = "orders";
    private static final int MAX_ITEMS_PER_BATCH = 32;

    private final VaultTransitOperations transit;

    public OrderTransitBatchService(VaultOperations operations) {
        this.transit = operations.opsForTransit();
    }

    public List<String> encrypt(List<String> values) {
        Objects.requireNonNull(values, "values");

        // Validate all inputs before sending anything to Vault.
        for (String value : values) {
            if (value == null || value.isEmpty()) {
                throw new IllegalArgumentException(
                        "Plaintext must be non-null and non-empty");
            }
        }

        List<String> output = new ArrayList<>(values.size());

        for (int start = 0; start < values.size();
                start += MAX_ITEMS_PER_BATCH) {
            int end = Math.min(start + MAX_ITEMS_PER_BATCH, values.size());

            List<Plaintext> batch = new ArrayList<>(end - start);
            for (int i = start; i < end; i++) {
                batch.add(
                        Plaintext.of(values.get(i), StandardCharsets.UTF_8));
            }

            List<VaultEncryptionResult> results =
                    transit.encrypt(KEY_NAME, batch);

            if (results.size() != batch.size()) {
                throw new IllegalStateException(
                        "Transit returned fewer or more results than sent");
            }

            for (int i = 0; i < results.size(); i++) {
                VaultEncryptionResult result = results.get(i);

                if (!result.isSuccessful()) {
                    throw new IllegalStateException(
                            "Encrypt failed at index " + (start + i),
                            result.getCause());
                }

                Ciphertext value = Objects.requireNonNull(result.get(),
                        "Missing ciphertext in successful result");
                output.add(value.getCiphertext());
            }
        }
        return List.copyOf(output);
    }

    public List<String> decrypt(List<String> values) {
        Objects.requireNonNull(values, "values");

        List<String> output = new ArrayList<>(values.size());

        for (int start = 0; start < values.size();
                start += MAX_ITEMS_PER_BATCH) {
            int end = Math.min(start + MAX_ITEMS_PER_BATCH, values.size());

            List<Ciphertext> batch = new ArrayList<>(end - start);
            for (int i = start; i < end; i++) {
                batch.add(Ciphertext.of(values.get(i)));
            }

            List<VaultDecryptionResult> results =
                    transit.decrypt(KEY_NAME, batch);

            if (results.size() != batch.size()) {
                throw new IllegalStateException(
                        "Transit returned fewer or more decrypt results");
            }

            for (int i = 0; i < results.size(); i++) {
                VaultDecryptionResult result = results.get(i);

                if (!result.isSuccessful()) {
                    throw new IllegalStateException(
                            "Decrypt failed at index " + (start + i),
                            result.getCause());
                }

                Plaintext value = Objects.requireNonNull(result.get(),
                        "Missing plaintext in successful result");
                output.add(value.asString(StandardCharsets.UTF_8));
            }
        }
        return List.copyOf(output);
    }
}
~~~

Example usage in application logic:

~~~java
List<String> original = List.of(
        "order-001", "order-002", "Order 003 — €");

List<String> ciphertexts = batchService.encrypt(original);
List<String> recovered = batchService.decrypt(ciphertexts);

if (!original.equals(recovered)) {
    throw new IllegalStateException("Round-trip mismatch");
}
~~~

**Preserving order:** Spring Vault returns a result list matching the input order. The caller must map index **`i`** back to the original **business ID**. If reordering, filtering, or grouping items by key/tenant, maintain an ID -> index mapping. Never assign ciphertexts to records by assuming database query order matches request order.

**Failure boundaries:** the service above accumulates results in memory and returns only when all chunks finish, yet earlier requests were already processed by Vault. If the third batch fails after two succeeded, there is no cross-batch transaction on Vault. The database persistence layer must decide whether to write atomically or persist per chunk with explicit status tracking.

**Size limits:** this code bounds only **item count**; production requires adding **max bytes**, max wait, deadlines, and concurrency limits as detailed in Section 9.

## 7. Grouping Data Before Batching

Blindly combining arbitrary items into one batch can violate security boundaries and corrupt results.

~~~text
tenant-a / transit key orders-a -> batch A
tenant-b / transit key orders-b -> batch B

One /transit/encrypt/orders-a request
cannot simultaneously use key orders-b.
~~~

Attributes to check when grouping:

- **Operation:** encrypt, decrypt, and rewrap are distinct requests.
- **Mount + keyName:** each endpoint binds to a single Vault-managed key.
- **Workload/tenant/security boundary:** never mix items from different tenants into the same queue if doing so leaks metadata or violates isolation policies.
- **Key configuration:** derived keys or convergent encryption may require per-item context/nonce values.
- **Deadline:** high-priority or near-deadline items should not be held long just to fill a batch.
- **Payload size:** one oversized item can push the entire batch over the byte threshold.

When using derived keys, create **`Plaintext.with(VaultTransitContext)`** per item per Spring Vault documentation. Supply the matching context on decrypt via **`Ciphertext.with(VaultTransitContext)`**. Never reuse a nonce with the same key/context in modes requiring unique nonces.

## 8. Whole-Request Errors vs. Per-Element Errors

A batch request must inspect both the **HTTP response** and **each individual item's result**.

| Situation | Consequence | How to Handle |
| --- | --- | --- |
| Token lacks **`update`** permission | Whole request rejected, typically 403 | Check workload ACL; do not widen permissions arbitrarily |
| Wrong mount/key | Whole request fails | Verify mount/key/config |
| Vault timeout or 5xx | Results may be lost | Do not blindly retry the whole batch |
| Payload too large | Request rejected at listener/proxy | Split batches by both item count and bytes |
| One item has invalid context/ciphertext | Partial success may occur | Inspect per-item index and error |
| Result count mismatch | Cannot map safely back to input | Abort persistence and alert |
| Decrypt fails | Invalid ciphertext/key/context | Do not substitute an empty string; investigate data source |

Illustrative **raw HTTP response** where the second item failed:

~~~json
{
  "data": {
    "batch_results": [
      {"ciphertext": "vault:v1:<success-1>"},
      {"error": "invalid input"},
      {"ciphertext": "vault:v1:<success-3>"}
    ]
  }
}
~~~

**Crucial detail of the Transit HTTP API:** the **`partial_failure_response_code`** parameter for encrypt/decrypt defaults to **`400`** when some items fail while others succeed. Consequently, even though Vault includes **`batch_results`** in the raw response, the HTTP client or Spring Vault may throw an exception on HTTP 400 **before** returning a `List<VaultEncryptionResult>` to the application. Never assume Java code always receives a `List` on partial failures.

If Spring Vault does return **`List<VaultEncryptionResult>`**, check **`isSuccessful()`**, **`getCause()`**, and list length; calling **`get()`** on a failed item can throw **`VaultException`**. If the HTTP request fails earlier, catch the error at the request call site and handle it per your deployed library/API contract.

**Never treat partial success as whole-batch success.** If business rules require all-or-nothing semantics, persist only after every element is confirmed. If partial success is allowed, build a dedicated result model containing business ID, status, sanitized error code, and per-item retry handling.

### Retries and Idempotency

With standard Transit encryption, resending the same plaintext generates a different ciphertext due to random nonces. If the previous attempt succeeded on Vault but the client lost the response, retrying the whole batch produces extra cryptographic outputs without proving records were stored cleanly.

Do not resend an entire batch solely on timeout without checking business-side outcomes. Attach a **business ID** to each element, separate the database write step, and retry only items with proper idempotency/reconciliation. In particular, never ignore a per-item decryption failure, as it may indicate tampered ciphertext or a mismatched context.

## 9. Batch and Queue Limits to Prevent Overload

Larger batches are not always faster. As batch size increases, request/response payload sizes and item wait times can rise noticeably.

| Limit to Configure | Purpose |
| --- | --- |
| **`maxItems`** | Caps the number of elements in a single request |
| **`maxBytes`** | Caps UTF-8 bytes + Base64/JSON overhead |
| **`maxWait`** | Prevents the first item from waiting too long to fill a batch |
| **`maxConcurrentBatches`** | Caps simultaneous in-flight batch requests |
| **`queueCapacity`** | Prevents unbounded memory growth when Vault is slow |
| **request timeout** | Prevents HTTP calls from pinning threads indefinitely |
| **overall deadline** | Covers both queue wait time and Vault processing time |
| **per-tenant quota** | Stops one tenant from starving the batcher |

Common flush pattern:

~~~text
flush when maxItems is reached
OR adding the next item would exceed maxBytes (flush before appending)
OR oldestItemWait >= maxWait
~~~

The **32-item** threshold in the example is an illustrative application choice. For large items, 32 items can exceed byte limits. Base64 expands data size and JSON adds overhead; Vault or proxies may enforce request body limits. Transit docs note a default HTTP request body limit of **32 MB** on the server side, which is configurable; never design production workloads anywhere near that ceiling.

**Measure concurrency limits:** a 64-item batch still consumes cryptographic CPU for all 64 items. If Transit uses an HSM or Vault is near saturation, raising batch size or concurrent batches can worsen p99 latency. When queues fill up, prefer backpressure or controlled rejection over unbounded buffering.

For continuous online streams, pick a **small `maxWait`** so end-to-end latency stays within SLA; for offline processing, larger batches can pay off because throughput outweighs single-item latency.

## 10. Observing Per-Item and Per-Batch Performance

One HTTP batch holding **32 items** represents **1 request** and **32 operations**. Watching only requests/second easily misrepresents throughput.

Metrics to build with **Micrometer** around the batcher layer:

| Suggested Metric | What It Answers |
| --- | --- |
| **`vault_transit_batch_requests_total`** | How many actual HTTP batch requests occurred? |
| **`vault_transit_batch_items_total`** | How many items entered batching? |
| **`vault_transit_batch_size`** | What is the distribution of items per request? |
| **`vault_transit_batch_item_failures_total`** | How many individual items failed? |
| **`vault_transit_batch_request_failures_total`** | How many HTTP requests failed? |
| **`vault_transit_batch_duration_seconds`** | What is batch p50/p95/p99 latency? |
| **`vault_transit_item_latency_seconds`** | How long does each item take from queue entry to result? |
| **`vault_transit_batch_queue_wait_seconds`** | How long do items wait to be grouped into a batch? |
| **`vault_transit_batch_inflight`** | How many batches are executing concurrently? |
| **`vault_transit_batch_payload_bytes`** | Are batches approaching the byte threshold? |
| **`vault_transit_batch_retries_total`** | Is a retry storm happening? |

These are **suggested metric names**, not metrics automatically generated by Spring Vault. Measure them with Timers, Counters, and DistributionSummaries, and cross-check with Vault telemetry and audit logs.

Distinguish:

~~~text
item end-to-end latency =
  queue wait
  + concurrency wait
  + Vault HTTP round trip
  + parse result
  + store/consume result
~~~

Batching cuts HTTP calls, yet can make early items wait for batch assembly. Always track **item p95/p99 latency** alongside **batch latency**, **items/s**, CPU, and memory.

**Never attach plaintext, full ciphertext, Vault tokens, sensitive secret names, or arbitrary business IDs to metric labels.** Keep tags low-cardinality, such as **`operation=encrypt/decrypt`**, **`outcome=success/error`**, **`batch_size_bucket`**, and approved key groups.

## 11. Benchmarking: Choosing Batch Size from Data

Test on a lab Vault with a Transit key, TLS, and production-like workload authentication:

1. Prepare an identical set of dummy items with consistent sizes and UTF-8 distribution across runs.
2. Warm up the JVM and HTTP connection pool, excluding key creation from latency measurements.
3. Compare **batch sizes 1, 8, 16, 32, 64** under identical concurrency and total item counts.
4. Collect **HTTP requests**, **items/s**, **batch p50/p95/p99**, **item p50/p95/p99**, and Vault/client CPU and memory.
5. Repeat at low traffic to spot **`maxWait`** effects, then ramp load to find the saturation point.
6. Measure error rates, partial failures, proxy latency, HTTP timeouts, and retry behavior.
7. Pick settings matching application SLAs and re-verify after rollout.

**Theoretical** request counts for 320 items, assuming full batches and zero errors:

| Batch Size | Request Count |
| ---: | ---: |
| 1 | 320 |
| 8 | 40 |
| 16 | 20 |
| 32 | 10 |
| 64 | 5 |

This is simple division of item counts, **not an executed throughput benchmark**. In practice, `maxWait` flushes, grouping by key, retries, or failures will push request counts higher.

If traffic is **1 item every 300 ms**, waiting for 32 items adds huge latency; single calls or time-based flushes fit better. For offline workloads processing millions of items, larger batches can help if tested under load.

## 12. Integration Testing with Vault

These test examples require a test Vault with Transit enabled, key **`orders`** present, and a token holding **`update`** capability on **`transit/encrypt/orders`** and **`transit/decrypt/orders`**.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.stream.IntStream;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class OrderTransitBatchServiceIT {

    @Autowired
    OrderTransitBatchService batchService;

    @Test
    void batchRoundTripPreservesOrderAndUnicode() {
        List<String> input = List.of(
                "order-001", "Order 002 — €", "order-003");

        List<String> encrypted = batchService.encrypt(input);
        List<String> restored = batchService.decrypt(encrypted);

        assertThat(encrypted).hasSize(input.size());
        assertThat(encrypted).allSatisfy(ciphertext ->
                assertThat(ciphertext).startsWith("vault:v"));
        assertThat(restored).containsExactlyElementsOf(input);
    }

    @Test
    void splitsSeventyItemsWithoutLosingOrder() {
        List<String> input = IntStream.range(0, 70)
                .mapToObj(i -> "order-" + i)
                .toList();

        assertThat(batchService.decrypt(batchService.encrypt(input)))
                .containsExactlyElementsOf(input);
    }
}
~~~

The second test uses **70 items**, exceeding the service's 32-item limit so it runs across **3 batches**. The assertions here verify round-trip content and order. To assert **exactly 3 HTTP requests**, instrument the HTTP client/proxy or add a test adapter counting Transit invocations.

Additional test cases:

| Test Case | Expectation |
| --- | --- |
| Empty list | Returns empty list; makes zero Vault calls |
| Null/empty entry in encrypt input | Rejected before sending a request |
| 32/33/64/65 items | Chunks cleanly, preserves count and order |
| Unicode or binary data | Preserves UTF-8 or `byte[]` accurately |
| Unauthorized token | Rejected by Vault; nothing persisted |
| Invalid ciphertext/context | Reports item or request error; never returns empty strings |
| One bad item in batch | Verifies partial failure behavior at HTTP and Spring Vault layers |
| Timeout after processing | Does not blindly retry the whole batch |
| Byte limit exceeded | Splits batches or fails cleanly before sending |
| High concurrent load | Queue/inflight/p99 remain within budget |

### Testing Real Partial Failures

Construct a raw HTTP request against the test Vault with at least one invalid item and compare **status** and **`batch_results`** with Spring Vault's behavior. Because Transit's default partial failure response returns **HTTP 400**, never assume the Java method always returns a `List` when a batch contains a bad item. Tests should distinguish **failed HTTP responses** from **per-item results** wherever the library exposes them.

Never use production secrets or write request bodies containing plaintext/ciphertext into test reports. When operations fail, log only error category, index, operation, and sanitized correlation IDs.

## 13. Checklist for Shipping Batching to Production

1. Verify the exact **engine + endpoint** supports batching; never assume KV/PKI/token endpoints share batch APIs.
2. Group by **mount, key, operation, tenant, and context**, respecting workload ACLs.
3. Use **`VaultTransitOperations.encrypt/decrypt(List)`** with properly typed `Plaintext`/`Ciphertext` and explicit UTF-8.
4. Check **`size`/`isSuccessful`/`getCause`** per item; handle both HTTP errors and partial failures.
5. Preserve **business ID + index**; never scramble order or persist partial state when business rules require all-or-nothing.
6. Bound **`maxItems`, `maxBytes`, `maxWait`, `queueCapacity`, `concurrent batches`**, and overall deadlines.
7. Never retry a whole batch when previous outcomes are ambiguous; enforce business-level idempotency.
8. Never log plaintext, tokens, request bodies, or full ciphertexts; protect data in memory and over TLS.
9. Benchmark by **items/s, HTTP requests, item latency, batch latency, p95/p99, errors, and CPU**.
10. Test 70-item chunking, Unicode, invalid inputs, missing permissions, wrong contexts, timeouts, and partial failures.

**Key takeaway:** batching in **SPRING_VAULT** pays off when the **Vault secrets engine offers an official batch API**, notably **Transit `batch_input`**. Cutting HTTP requests does not eliminate cryptographic work or guarantee every element succeeds. A solid design measures latency at both batch and item levels, bounds load, and handles errors per element.

## Official References

- [Spring Vault — VaultTransitOperations API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultTransitOperations.html).
- [Spring Vault — Plaintext API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Plaintext.html).
- [Spring Vault — Ciphertext API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/Ciphertext.html).
- [Spring Vault — VaultEncryptionResult API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultEncryptionResult.html).
- [Spring Vault — VaultDecryptionResult API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/support/VaultDecryptionResult.html).
- [HashiCorp Vault — Transit HTTP API](https://developer.hashicorp.com/vault/api-docs/secret/transit).
- [HashiCorp Vault — Transit Secrets Engine](https://developer.hashicorp.com/vault/docs/secrets/transit).
