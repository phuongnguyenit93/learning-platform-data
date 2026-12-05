# Caching Embeddings with Keys Composed of Content, Model, and Configuration

## Context

In the SPRING_AI_EMBEDDINGS_VECTOR_STORE module, Spring AI provides abstractions such as EmbeddingModel to convert text into vectors and VectorStore to store and search vectors by semantic similarity. When ingesting documents or processing queries, the same content can pass through the embedding model multiple times. Repeated model invocations increase latency, processing cost, and request volume sent to the provider.

An embedding cache stores generated vectors so they can be reused whenever the system encounters the same input under the same embedding conditions. A correct cache must accurately identify when two computations can share a result. Using text alone as the key is insufficient: the same text with a different model, model revision, dimensionality, or preprocessing configuration can yield a different vector.

The cache key must therefore represent the full context that affects the output: the effective content sent to the model, model identity, and embedding configuration. This lesson explains how to design keys, store vectors, wrap a cache around the Spring AI flow, handle concurrency, protect data, and measure effectiveness.

## 1. What Problem Does an Embedding Cache Solve?

Suppose an ingestion pipeline splits a document into 40 chunks. Each chunk is sent to the model to generate a vector and then saved to VectorStore. When a document is re-ingested during periodic synchronization, some or all chunks may remain unchanged. If the application always calls the model, the system pays the cost and waits for computations it has already performed.

A cache allows reusing vectors for previously processed inputs. Scenarios that commonly benefit include:

- A document is re-ingested repeatedly while its content stays unchanged.
- Multiple documents contain identical standardized passages, such as shared clauses or instructions.
- A popular query is embedded repeatedly across multiple sessions.
- A processing job is retried after a failure in the VectorStore write step, even though embeddings were already generated successfully.
- Multiple workers process copies of the same data source.

Caching is especially valuable when embedding time or cost is significant and the input repetition rate is sufficiently high. If every input is unique, caching can add operational overhead while barely reducing model calls. Therefore, measure repetition and hit rates on real data before scaling out cache infrastructure.

Distinguish three types of cached data:

| Cache Type | Stored Data | Typical Required Key Components |
|---|---|---|
| Embedding cache | Vector of a piece of content | Effective content, model, embedding configuration |
| Retrieval cache | List of retrieved documents | Vector or query, filters, topK, threshold, index version |
| Response cache | Generated answer | Query, context, prompt, generative model, and relevant parameters |

This lesson focuses on the embedding cache. A retrieval cache additionally requires data/index versions and filter conditions; a response cache must also account for access permissions and conversation context. Never share a single key across all three purposes.

## 2. Designing Keys from Content, Model, and Configuration

A key can be represented logically as follows:

~~~text
embedding-cache:v1:
  hash(
    effective_content,
    provider,
    model_id,
    model_revision,
    dimensions,
    task_type,
    preprocessing_version,
    instruction_version,
    normalization,
    output_format
  )
~~~

This is a logical structure illustrating the components. In a real system, serialize the fields in a canonical format and hash them into a compact key rather than concatenating strings arbitrarily with a delimiter.

### Content Must Be What Is Actually Embedded

The key must use the content after the application applies all preprocessing steps that affect model input, such as:

- Unicode normalization according to the chosen standard.
- Whitespace or line-break normalization if performed by the pipeline.
- Stripping markup, headers, or content excluded from embedding.
- Applying task-specific templates, instructions, or prefixes.
- Truncating inputs to the model's token limit.
- Splitting documents into chunks and determining the exact content of each chunk.

For example, two strings may look identical to a reader yet differ in Unicode representation; or the pipeline may prepend an instruction to one string before dispatch. If the model receives two different inputs, the cache must distinguish them. Conversely, if two texts normalize to the same string and are sent to the exact same model configuration, they can safely share a vector.

Avoid aggressive normalization solely to boost hit rates. Stripping punctuation, lowercasing everything, or removing Vietnamese diacritics can alter semantics and change vectors. Canonicalization rules must be a deliberate part of the embedding pipeline, tested and versioned.

When caching at the chunk level, the final chunk content already reflects how splitting occurred. A chunker version can still be included in the key to proactively isolate caches after changing splitting algorithms. However, if the final content and all embedding parameters are identical, a different chunker version does not necessarily alter the vector; including that field in the key is a conservative invalidation decision that can lower hit rates.

### Model Identity

Identify the model specifically enough to avoid reusing vectors produced by a different model. Fields to consider include:

- Provider or deployment platform.
- Exact model ID.
- Immutable version or revision if supported by the provider.
- Deployment ID or deployment region when these can point to different configurations.
- Vector dimensions requested from or returned by the model.

Aliases like `latest` or a deployment name can be repointed to a newer version without changing the name. If the provider does not expose an immutable revision, the application should maintain its own model version in configuration and bump it deliberately whenever changing the model or endpoint. Changing the model version produces a new cache key, preventing old vectors from being used in a new vector space.

### Embedding Configuration

Beyond the model itself, any parameter that can affect the resulting vector must be included in the key. Depending on the provider API, these may include:

- Task type or embedding purpose, such as document embedding versus query embedding.
- Instructions, prefixes, or prompts prepended to content.
- Requested vector dimensionality.
- Vector normalization rules.
- Output representation or encoding if it affects stored values.
- Long-input handling, truncation rules, and preprocessing version.
- Key schema/generation algorithm version.

Some models share one vector space for documents and queries; other configurations or models distinguish the two tasks. Never assume they are equivalent. If task type affects the output, task type must be part of the key.

You can define an immutable configuration record in the application:

~~~java
public record EmbeddingSpec(
    String provider,
    String modelId,
    String modelRevision,
    int dimensions,
    String taskType,
    String preprocessingVersion,
    String instructionVersion,
    String normalization,
    String outputFormat
) {
    public List<String> keyFields() {
        return List.of(
            provider,
            modelId,
            modelRevision,
            Integer.toString(dimensions),
            taskType,
            preprocessingVersion,
            instructionVersion,
            normalization,
            outputFormat
        );
    }
}
~~~

This example describes an application-managed configuration structure. Ensure values are canonical and contain no secrets such as API keys. If a field truly does not apply, represent it with an explicit default value rather than alternating between null and empty strings.

## 3. Generating Stable Keys Without Leaking Content

Do not store raw document or query text inside Redis keys. Content may contain personal data, internal information, or sensitive text; keys also tend to appear in logs, monitoring tools, and admin UIs.

A common approach is combining fields in a fixed order, UTF-8 encoding them, length-prefixing each field, and computing a SHA-256 hash. Add a namespace and format version to separate caches across applications or schemas.

~~~java
public final class EmbeddingCacheKeyFactory {

    private static final String NAMESPACE = "embedding-cache:v1";

    public String create(String effectiveText, EmbeddingSpec spec) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");

            update(digest, NAMESPACE);
            update(digest, effectiveText);

            for (String field : spec.keyFields()) {
                update(digest, field);
            }

            return NAMESPACE + ":" + HexFormat.of().formatHex(digest.digest());
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    private static void update(MessageDigest digest, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(Integer.BYTES)
            .putInt(bytes.length)
            .array());
        digest.update(bytes);
    }
}
~~~

The snippet uses standard Java classes; add the corresponding imports and validate required fields before building keys. Length-prefixing each field eliminates ambiguity when content contains delimiter characters. Field ordering must remain stable across application releases.

SHA-256 produces fixed-length keys with practically negligible collision probability. However, hashing does not anonymize data. For predictable text, someone with read access to the cache can hash guessed inputs to probe matches. To mitigate dictionary-based key probing, use HMAC-SHA-256 with a securely managed secret. When rotating secrets, either version the key namespace or accept cache misses during the transition window.

Never put API keys, tokens, passwords, or provider secrets into cache keys. Those values are not properties of the embedding content and could leak via the cache. Include only parameters that affect the output vector.

## 4. Storing Vectors and Validating Integrity

Cached values are typically floating-point arrays representing embeddings. The system must standardize serialization and deserialization, such as float32 or a defined binary format. Avoid converting vectors to display strings and parsing them back if doing so inflates size or alters precision.

When reading from the cache, verify at minimum:

- The value exists and can be deserialized.
- Element count matches the expected dimensions.
- All elements are finite numbers; reject NaN and infinity.
- The value's schema version is compatible with the current application.
- The vector obeys normalization rules if required by the model contract.

If cached data is invalid, log the error, evict the corrupted entry, and recompute from the model when possible. Do not pass a wrong-dimension vector into VectorStore, as the failure may surface later during write or search and become harder to diagnose.

You can store operational metadata alongside the vector, such as schema version, model revision, and creation timestamp. Metadata aids observability and migrations. There is no need to store the full original text in the cache if the key hash suffices for lookup; if business requirements mandate storing content, apply the corresponding data protection policies.

## 5. Integrating Caching Around EmbeddingModel

A controllable design places the cache in a service layer wrapping `EmbeddingModel` calls. The cache-aside flow consists of these steps:

1. Normalize and construct the effective content to be sent to the model.
2. Build the cache key from content, model identity, and embedding spec.
3. Look up the vector in the cache.
4. If a valid entry exists, return the stored vector.
5. Otherwise, call `EmbeddingModel`, validate the vector, and store it in the cache.
6. Return the vector to the next step, typically writing to VectorStore or continuing query processing.

The following example uses application-defined interfaces to show the cache boundary. The `EmbeddingModel` invocation is written simply; adapt it to your Spring AI version and the vector type used by your adapter.

~~~java
public interface EmbeddingVectorCache {
    Optional<float[]> get(String key);
    void put(String key, float[] vector);
}

public class CachedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final EmbeddingVectorCache cache;
    private final EmbeddingCacheKeyFactory keyFactory;
    private final EmbeddingSpec spec;
    private final TextNormalizer normalizer;

    public CachedEmbeddingService(
            EmbeddingModel embeddingModel,
            EmbeddingVectorCache cache,
            EmbeddingCacheKeyFactory keyFactory,
            EmbeddingSpec spec,
            TextNormalizer normalizer) {
        this.embeddingModel = embeddingModel;
        this.cache = cache;
        this.keyFactory = keyFactory;
        this.spec = spec;
        this.normalizer = normalizer;
    }

    public float[] embed(String text) {
        String effectiveText = normalizer.normalize(text);
        String key = keyFactory.create(effectiveText, spec);

        Optional<float[]> cached = cache.get(key);
        if (cached.isPresent() && isValid(cached.get())) {
            return Arrays.copyOf(cached.get(), cached.get().length);
        }

        float[] vector = embeddingModel.embed(effectiveText);
        validate(vector);

        cache.put(key, Arrays.copyOf(vector, vector.length));
        return vector;
    }

    private boolean isValid(float[] vector) {
        return vector != null
            && vector.length == spec.dimensions()
            && Arrays.stream(toDoubleArray(vector))
                .allMatch(Double::isFinite);
    }

    private void validate(float[] vector) {
        if (!isValid(vector)) {
            throw new IllegalStateException("Embedding vector is invalid");
        }
    }

    private double[] toDoubleArray(float[] vector) {
        double[] values = new double[vector.length];
        for (int i = 0; i < vector.length; i++) {
            values[i] = vector[i];
        }
        return values;
    }
}
~~~

This is a skeleton illustrating the flow, not a complete Spring configuration. In production code, avoid converting the entire float array to doubles just to check finiteness; iterate directly over the float elements instead. Also define clearly how the cache adapter returns defensive copies so callers cannot mutate cached arrays. If `EmbeddingModel` returns a different vector type in your Spring AI version, convert at the adapter behind a single boundary.

You can register `CachedEmbeddingService` as a dedicated bean and have ingest/query components call it. If multiple places in the application call `EmbeddingModel` directly, some paths will bypass the cache. Standardize on a single entry point in the architecture or wrap the adapter at the right boundary so teams do not implement caching inconsistently.

For batch embeddings, generate a distinct key for each effective text and preserve exact ordering when mapping results back to inputs. Fetch cache hits first, group misses into a batch call to the model, and then store each vector under its respective key. When a batch returns missing elements or ambiguous ordering, match by request index/identifier if provided by the API rather than assuming unguaranteed ordering.

## 6. Local Cache, Redis, and Choosing a TTL

An in-process memory cache offers low latency, simple deployment, and fits short-lived data or single-instance applications. Its drawback is that cache entries vanish on process restart and are not shared across replicas.

Redis or a distributed cache fits scenarios where multiple workers need to share generated embeddings. Factor in network latency, operational cost, memory limits, eviction policies, serialization, and cache outage resilience.

| Criterion | Local Cache | Distributed Cache |
|---|---|---|
| Read latency | Typically low | Depends on network and cache server |
| Shared across replicas | Not automatic | Yes |
| Lifecycle | Tied to process | Independent of application process |
| Operations | Simpler | Requires monitoring, access control, capacity management |
| Best suited for | Small caches, hot single-instance data | Multiple workers or cross-replica reuse |

TTL is not inherently a correctness refresh mechanism for embeddings. If the model revision and entire configuration are immutable, the same effective content produces results reusable for a long time under the model's contract. TTL remains useful for bounding storage, meeting data retention policies, limiting exposure of sensitive data, or expiring entries from old configurations.

Choose TTL based on repetition frequency, recomputation cost, retention requirements, and storage capacity. Too short a TTL increases cache misses; too long a TTL may retain data beyond policy limits. With distributed caches, configure memory limits and appropriate eviction policies. The system should also support deleting entries by namespace, model revision, or tenant when needed.

Do not rely on TTL as the sole mechanism for model upgrades. When model revision changes, a new key automatically isolates the cache space. Old entries can then expire via TTL or be cleaned up via a separate administrative job.

## 7. Handling Concurrent Access and Cache Stampedes

When multiple workers concurrently receive uncached content, all of them may invoke the model before the first worker writes the result. This phenomenon is called a cache stampede or thundering herd. It erases most cache benefits during traffic spikes and can push the system past provider request limits.

Mitigation techniques:

- **In-process single-flight:** requests sharing the same key share one in-flight computation. Only one request calls the model while the others wait for its result.
- **Time-bounded distributed locks:** across multiple replicas, use a per-key lease/lock to reduce redundant computations by multiple workers. Locks must have timeouts and safe release mechanisms.
- **Contention-safe writes:** without locks, allow multiple workers to compute the same vector only when computation is safely repeatable and duplicate cost is acceptable; cache writes should be idempotent.
- **Concurrency limits and batching:** throttle requests to the model and coalesce misses appropriately to reduce overhead.
- **Bounded timeouts and retries:** limit lock wait time, retry counts, and backoff so load is never amplified.

Never hold a distributed lock indefinitely. If the lock-holding worker crashes, the lease must expire automatically. When a waiting worker observes an expired lock, it can attempt to acquire the lock and recompute. If two workers still compute the vector simultaneously, the final write must be validated against the model spec and schema; never store a result with incompatible dimensions or configuration.

Provider errors such as timeouts, rate limits, or authentication errors must not be cached as valid vectors. Avoid caching transient failures for long periods. If using negative caching for provably invalid inputs, distinguish data validation failures from infrastructure failures and set an intentional, short TTL.

## 8. Tenant Scoping, Privacy, and Security

A vector cache stores numerical representations of content. Even when keys are hashes, vectors themselves can still reveal semantic information and must be treated as protected data under system policies.

Decide the sharing scope of the cache:

- If data may be shared and policies permit cross-tenant reuse, a shared namespace keyed by content and model spec can be used.
- If tenants have strict data isolation boundaries, include tenant scope in the key or use separate namespaces/caches.
- If the same content has different access permissions per user or organization, sharing a cache must never bypass authorization checks.
- When deleting documents per business requests or retention policies, identify and purge related cache entries if the cache counts as a data copy requiring deletion.

Hashing keys does not replace encryption, authorization, or access control. For distributed caches, enforce TLS connections, client authentication, namespace-level permissions, encryption at rest where required, and dedicated secret management. Do not log raw text, full vectors, or reversible keys in application logs.

If using HMAC for keys, manage and rotate secrets on a schedule. HMAC prevents cache readers without the secret from running simple lookup-table attacks, but it does not protect vector values and does not substitute for cache read authorization.

## 9. Measuring Effectiveness and Operations

Do not evaluate a cache solely by rising entry counts. Metrics to monitor include:

| Metric | Meaning |
|---|---|
| Hit count / miss count | Number of cache lookups found vs. not found |
| Hit rate | Hits divided by total lookups |
| Model invocation count | Actual number of calls made to the model |
| Embedding latency | Embedding latency, split by hit and miss |
| Cache read/write latency | Cache access overhead |
| Bytes stored / eviction count | Capacity consumption and entry eviction rate |
| Serialization/validation failures | Entries failing decoding or vector validation |
| Duplicate computation count | Cases where multiple workers computed the same key |
| Provider throttling/errors | Impact on provider quotas and stability |

Hit rate is calculated as:

~~~text
hit_rate = hits / (hits + misses)
~~~

For example, if 10,000 lookups yield 7,500 hits and 2,500 misses, the hit rate is 75%. This does not mean cost drops by exactly 75% in every scenario: batched requests, token-based pricing, cache infrastructure costs, retries, and varying input lengths all affect net savings. Measure actual model invocations and billable tokens/units to quantify savings.

To protect privacy, metric labels should only use low-cardinality values such as provider, model revision, or environment. Never include query text, cache keys, tenant IDs, or document IDs as labels, as doing so risks leaking data and exploding metrics cardinality.

Set up dashboards or alerts for unexpected drops in hit rate, rising cache latency, surging evictions, model calls exceeding baselines, serialization failures, and provider errors. A rollout changing preprocessing or model revisions can cause a sudden spike in misses; record configuration versions to explain such shifts.

## 10. Testing the Cache

Tests should verify both key correctness and cache behavior within the pipeline:

1. Identical effective content and model spec produce identical keys across runs.
2. Changing content changes the key.
3. Changing provider, model ID, revision, dimensions, task type, or affecting config changes the key.
4. Formatting variations defined as equivalent by canonicalization yield the same effective content; meaningful changes produce different keys.
5. Cache hits return the stored vector without calling `EmbeddingModel`.
6. Cache misses invoke the model the exact required number of times, validate the vector, and write to cache.
7. Wrong-dimension vectors, NaN/infinity values, or undeserializable entries are never returned as valid results.
8. Concurrent requests for the same key do not trigger more model calls than allowed by the chosen single-flight/lock policy.
9. Expired or evicted entries are safely recomputed.
10. When the cache is unreachable, the system executes the defined fallback behavior and records appropriate metrics.
11. Tenant boundaries and access controls cannot be bypassed through a shared cache.
12. Bumping model revision or changing key schema prevents old entries from being misread as new vectors.

Use a mock embedding model returning deterministic vectors in unit tests to verify cache hit/miss behavior without calling external services. Integration tests against Redis or a real cache verify serialization, TTL, eviction, and connection-loss behavior. For concurrency tests, assert actual model invocation counts rather than merely checking the final cached value.

## 11. Common Design Pitfalls

- **Using content alone as the key:** identical text across two model revisions or two dimensionalities can return mismatched vectors.
- **Using unstable aliases:** providers may repoint aliases to new versions while the key stays unchanged.
- **Hashing content before preprocessing:** the cache no longer represents the actual string sent to the model.
- **Over-normalizing:** inflating hit rates by stripping punctuation or Vietnamese diacritics can distort input semantics.
- **Joining fields with arbitrary delimiters:** different value combinations can produce identical concatenated strings; use length-prefixed encoding or canonical serialization.
- **Storing vectors without validating dimensions:** corrupt entries only surface later when writing to or querying VectorStore.
- **Ignoring cache stampedes:** multiple workers simultaneously call the model for the exact same content.
- **Using TTL to hide versioning:** model revisions and configurations must be encoded directly in the key.
- **Treating hashes as anonymization:** hashed keys do not protect vector payloads and do not replace access controls.
- **Not measuring actual cost:** a high hit rate brings little benefit if the cache is slow, data rarely repeats, or operational costs dominate.

## 12. Recommended Implementation Workflow

When adding an embedding cache to an existing Spring AI pipeline, roll it out in this sequence:

1. Identify the `EmbeddingModel` call boundary and profile input types, repetition frequency, lengths, and model specs.
2. Standardize effective-content construction and define an immutable `EmbeddingSpec`.
3. Build a key factory with namespace, schema version, and stable hash/HMAC generation.
4. Create a backend-agnostic cache interface with dimension and vector-format validation.
5. Wrap embedding calls with cache-aside logic; support both single texts and batches if needed by the pipeline.
6. Add TTL, eviction, capacity limits, tenant isolation, and data deletion policies.
7. Handle concurrent misses with single-flight or replica-appropriate leasing.
8. Add metrics for hits/misses, model calls, latency, errors, and cost; never log sensitive data.
9. Run unit tests, integration tests, and trials on representative datasets; compare cost, latency, and retrieval quality before/after.
10. Roll out incrementally by traffic group, monitor cache misses, and maintain rollback capability if the cache backend fails.

Caching should only be enabled broadly once you have verified vectors are reused under matching configurations and retrieval quality does not degrade. Model or preprocessing changes require an explicit versioning process so the system generates new keys and re-indexes when needed. When keyed by effective content, model identity, and embedding spec, an embedding cache eliminates redundant computation while preserving vector space consistency.
