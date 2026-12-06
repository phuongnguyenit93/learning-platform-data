# Choosing Direct Keys vs. Hashed Keys and Handling Collision Risks

> **Chapter:** Keys and Values  
> **Module:** DATA_CACHING  
> **Focus:** Designing accurate, stable cache identifiers that operate safely across Caffeine, Redis, and Spring Cache.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between **direct keys** (composite keys) and **hashed keys** (digest keys), including the pros and operational costs of each.
2. Identify every input that determines a cached value: tenant, locale, filters, access permissions, data version, and algorithm.
3. Canonicalize inputs before generating hashed keys so equivalent requests produce identical keys while semantically different requests never accidentally share one.
4. Distinguish **design-induced key collisions** from **hash function collisions**, estimate risk, and choose mitigations based on correctness severity.
5. Establish consistent key creation and deletion conventions across instances, verifiable in Caffeine, Redis, and Spring Cache.

Caching reduces latency, data source load, and computation cost, yet a cache hit is valuable only when the found entry **actually belongs to the exact same business result**. Optimizing key length with hashing while omitting data identity can cause applications to return wrong results or even another tenant's data.

## 1. A Cache Key Is the Identity of a Stored Result

Consider an API:

```http
GET /api/products/p-17?locale=vi-VN
X-Tenant-Id: tenant-42
```

The application returns product details by tenant and language. Two requests with the same `productId` but different tenants can return different records; two requests in the same tenant with different locales can have different display names.

Therefore, a key consisting only of `productId` is **incomplete**. A fuller key pattern:

```text
product:v2:tenant-42:p-17:vi-VN
```

Where:

- `product` is the data group namespace.
- `v2` is the **cache key format/semantics** version, not necessarily the data version.
- `tenant-42` isolates data scope.
- `p-17` is the product ID.
- `vi-VN` is the language affecting the value.

**Key design invariant:**

> If two invocations use the same cache key, they must share the same valid result under the active data and version conditions, without crossing authorization boundaries.

The converse is also helpful: business-equivalent invocations should yield the same key to raise cache hits. Still, the safety of **never merging by mistake** outweighs optimizing hit rate.

Keys do not replace authorization checks. Users must pass appropriate permission checks before receiving data, even when it already sits in the cache.

## 2. Two Representations: Direct Keys and Hashed Keys

### Direct Keys

Join encoded/canonicalized identifying segments into a readable, reproducible key:

```text
product:v2:tenant-42:p-17:vi-VN
catalog:v3:tenant-42:category-root:vi-VN
policy:v1:region-3:customer-gold
```

For in-JVM caches like Caffeine, "direct" can also be an object with proper `equals()` and `hashCode()` semantics rather than a string.

### Hashed Keys

First construct a **canonical representation of all inputs**, then hash it with SHA-256 or use HMAC when input details must be obscured:

```text
Logical inputs
  -> Rule-based canonicalization
  -> Unambiguous encoding
  -> SHA-256 / HMAC-SHA256
  -> search:v4:hmac-k1:<digest-hex>
```

For example, a search report depends on tenant, filters, ordering, page, and model version. When inputs are too long to serve directly as manageable keys, a digest produces a fixed-length key.

**Key point:** hashing only transforms *how identity is represented*. It does not detect forgotten parameters, refresh stale data, or reduce the number of distinct key combinations.

## 3. Practical Comparison

| Criterion | Direct Key | Hashed Key |
| --- | --- | --- |
| Construction | Join/encode individual identifying fields | Canonicalize and encode all inputs, then compute digest |
| Readability for debugging | Easy to inspect tenant, entity ID, locale when fields are non-sensitive | Hard to deduce inputs from digest; needs tracing or controlled mapping info |
| Size | Grows with field count and filter length | Nearly fixed by digest and prefix length |
| Identity accuracy | Accurate if encoding is unambiguous and fields are complete | Depends on the same conditions **plus** digest collision probability |
| Sensitive data | Must not expose plaintext in Redis keys, logs, metrics | Secret HMAC lowers input-guessing risk; plain SHA does not hide weak inputs |
| Per-object invalidation | Easy to reconstruct keys when fields are known; still hard if one change affects many variants | Must reconstruct exact canonical input, maintain dependency index, or bump version |
| Format changes | Manage prefix/version to avoid old namespace collisions | Must version both canonicalization and algorithm |
| Specific risks | Collisions from missing fields, delimiters, unescaped encoding | Same risks on the left + hash collisions, canonicalization drift across instances |
| Best suited for | Short keys, clear ID fields, ID-based invalidation | Complex filters, long inputs, data to keep out of key names |

No magic key length automatically mandates hashing. Measure key size, entry count, payload volume, and observability cost. In Redis, long keys add memory, network transfer, and operation cost; in Caffeine, key objects also carry heap and reference-lifecycle cost.

## 4. Questions to Ask Before Choosing an Approach

First answer **"what changes the result?"**, then choose the representation:

| Scenario | Typical Result-Determining Fields | Things to Verify |
| --- | --- | --- |
| Product read | Tenant, product ID, locale, projection/version | Hidden/visible state; view permissions; user-specific data |
| Filtered list | Tenant, filter set, sort, page/size, snapshot | Does filter order matter? How are default filters handled? |
| Shipping quote | Region, weight, unit, customer tier, rulesVersion | Are current rates or feature flags used without being in the key? |
| Rendered document | Document revision, templateVersion, locale, format | Do fonts, external assets, timezone, or engine version alter output? |
| Computed result | All meaningful inputs, algorithmVersion, datasetVersion | Implicit dependence on current time, randomness, or source state? |

A well-designed key must be **detailed enough** to avoid returning wrong results, yet **not overly detailed** to the point where every request creates its own key.

For example, if the order of `color=red&size=M` does not affect the result, both parameter orderings should yield the same key. However, if `sort=price,asc` and `sort=price,desc` produce different lists, they must yield two distinct keys.

For data with strict freshness requirements, key design alone is insufficient: you must specify TTL, invalidation, versioning, or re-reading the authoritative source. That is part of overall correctness.

## 5. Why Direct String Concatenation Can Be Dangerous

Consider this buggy key builder:

```java
String key = tenantId + productId;
```

Two distinct input pairs produce the exact same string:

```text
tenant="ab", productId="c"  -> "abc"
tenant="a",  productId="bc" -> "abc"
```

Adding a delimiter is still insufficient if fields can contain that delimiter:

```text
join("|", ["a|b", "c"]) -> "a|b|c"
join("|", ["a", "b|c"]) -> "a|b|c"
```

This is an **identity-encoding collision**, unrelated to the hash function. Hashing two identical `"a|b|c"` strings still produces the exact same digest and **cannot fix the underlying design flaw**.

Three standard solutions:

1. **Restrict alphabet:** for system-managed IDs, enforce `[A-Za-z0-9_-]` per segment and reject violations.
2. **Rule-based escaping/encoding:** encode each segment so delimiters cannot be confused with data, keeping encode/decode consistent.
3. **Explicit length and type encoding:** record byte lengths per field, number formatting, type tags, and distinguish `null` from empty string.

For complex multi-field keys meant for hashing, explicit length encoding or a strictly specified canonical format is far easier to verify than manual string concatenation.

## 6. Canonicalizing Inputs Before Hashing

Two requests may be business-equivalent while differing in representation:

```text
Request A: tags=["redis","java"], page=1
Request B: tags=["java","redis"], page=1
```

If `tags` is a **filter set**, order may not matter and both requests should share a key. If `tags` represents an **ordered priority sequence**, sorting it breaks the result. Never sort every list automatically.

### Canonicalization Decisions to Specify

| Input Type | Rules to Define | Risk If Unaligned |
| --- | --- | --- |
| Map/JSON object | Field order, Unicode encoding, data types | Two serializers produce different bytes for the same content |
| List/set | Preserve order vs. sort, deduplicate or not | Wrong semantics or reduced hit rate |
| Strings | Trim, case sensitivity, Unicode normalization | Accidentally merging two distinct codes |
| Numbers | Integer/decimal, scale, negative signs, units | `1`, `1.0`, and `1.00` may format differently |
| Time | UTC Instant vs. local time, timezone, precision | Same instant encoded differently or distinct instants merged |
| Optional values | Missing field, `null`, empty string, defaults | Accidentally merging semantically different requests |
| Versions | Algorithm version, ruleset, cache schema | Different versions misusing each other's entries |

Canonicalization rules must reflect **API semantics**, not just "boost hit rate". When changing rules or adding result-affecting inputs, update the key namespace/canonical format version to avoid sharing entries with older versions.

### Recommended Key Generation Pipeline

```mermaid
flowchart TD
    A["Result input set"] --> B["Identify fields affecting output and permissions"]
    B --> C["Canonicalize per defined semantics"]
    C --> D["Encode with explicit types / lengths"]
    D --> E{"Direct or hashed?"}
    E -- "Direct" --> F["Prefix + version + safe segments"]
    E -- "Hashed" --> G["SHA-256 or HMAC-SHA256"]
    G --> H["Prefix + version + digest"]
    F --> I["Cache lookup / write"]
    H --> I
```

The encoding step needs comparison tests confirming: equivalent inputs → identical bytes; semantically different inputs → distinct bytes. Never use `Object.toString()`, `Map.toString()`, or serialization with non-deterministic iteration order as an identifier for multi-instance Redis.

## 7. Java 17 Example: Direct Keys and HMAC Keys

The code below illustrates the same principle on two different inputs:

- Product keys have short, safe segments → use direct keys.
- Search keys combine many fields including user queries → use HMAC-SHA256 with length-prefixed encoding.

Examples assume input data has passed business validation; tag lists are defined as **unordered sets insensitive to duplicates**.

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.HexFormat;
import java.util.TreeSet;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class CacheKeys {
    private CacheKeys() {}

    public record ProductId(String tenantId, String productId, String locale) {}

    public record SearchRequest(
        String tenantId,
        String query,
        java.util.List<String> tags,
        int page,
        String sort,
        String indexVersion
    ) {}

    // Use directly only when every segment matches the allowed character set.
    private static String safeSegment(String value) {
        if (value == null || !value.matches("[A-Za-z0-9_-]+")) {
            throw new IllegalArgumentException("Invalid key segment");
        }
        return value;
    }

    public static String directProductKey(ProductId id) {
        return "product:v2:"
            + safeSegment(id.tenantId()) + ":"
            + safeSegment(id.productId()) + ":"
            + safeSegment(id.locale());
    }

    // Length-prefix distinguishes ("ab", "c") from ("a", "bc").
    private static void writeString(DataOutputStream out, String value)
        throws IOException {
        if (value == null) {
            out.writeInt(-1); // null differs from empty string (length 0)
            return;
        }
        byte[] data = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(data.length);
        out.write(data);
    }

    public static byte[] canonicalSearchBytes(SearchRequest request) {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream out = new DataOutputStream(buffer)) {
            writeString(out, "search-canonical-v1");
            writeString(out, request.tenantId());
            writeString(out, request.query());

            // Valid only because the API defines tags as a set.
            TreeSet<String> canonicalTags = new TreeSet<>(request.tags());
            out.writeInt(canonicalTags.size());
            for (String tag : canonicalTags) {
                writeString(out, tag);
            }

            out.writeInt(request.page());
            writeString(out, request.sort());
            writeString(out, request.indexVersion());
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return buffer.toByteArray();
    }

    public static String hashedSearchKey(
        SearchRequest request,
        SecretKey hmacKey
    ) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(hmacKey);
        byte[] digest = mac.doFinal(canonicalSearchBytes(request));
        return "search:v4:hmac-k1:" + HexFormat.of().formatHex(digest);
    }
}
```

**Points to note when applying:**

- `SearchRequest` must contain every dependency determining the output. If output also varies by locale, permissions, or algorithm version, add them accordingly.
- `TreeSet` is valid only when tags are genuinely a set containing no nulls; if tag order or multiplicity matters, preserve sequence and counts.
- HMAC keys must use the same secret and same canonicalization across all instances; retrieve secrets from a secret manager and **never hardcode them in source**.
- `hmac-k1` is the secret version ID. When rotating secrets, update the ID/namespace simultaneously and let old entries expire or actively purge them. Never put the secret value into key names.
- The example uses the full 256-bit digest. Truncating digests requires risk analysis and quantifying collision probability.
- This code only constructs keys. Authorization, TTL, invalidation, and value serialization remain the application/cache provider's responsibility.

If there is no need to protect input identities from guessing, SHA-256 over canonical bytes is a solid choice for **key stability**. For low-cardinality inputs like emails, phone numbers, or guessable customer IDs, plain SHA-256 **is not** anonymization: anyone holding the digests can dictionary-test candidate values. HMAC with a protected secret key makes offline guessing harder when the secret is guarded, yet does not replace access control, sensitive-data encryption, or logging policies.

## 8. Distinguishing Three Kinds of "Collision"

### 8.1. Semantic Collision from Missing Key Components

```text
tenant-A / product-123 -> cache key "product-123"
tenant-B / product-123 -> cache key "product-123"
```

Two different results share one key because **tenant is missing**. Applying SHA-256 to `"product-123"` still yields one digest. Fix by including all result-determining inputs in key identity and keeping permission checks.

### 8.2. Encoding Collision

Two different sets of fields flatten into the exact same string/bytes before hashing:

```text
("ab", "c") -> "abc"
("a", "bc") -> "abc"
```

Fix using canonical encoding that preserves field and length boundaries, not by switching hash functions.

### 8.3. True Hash Function Collision

Two **different** canonical byte sequences produce the same digest:

```text
canonical(A) != canonical(B)
hash(canonical(A)) == hash(canonical(B))
```

Because the input space is vast while digests have finite bits, this collision type always exists in theory. Choose an algorithm with good distribution, sufficient digest length, and verification measures proportional to business impact.

**Distinction in Caffeine/Java:** two key objects with the same `hashCode()` are **not automatically** treated as the same key. Map structures apply `equals()` to distinguish them; `hashCode` collisions mainly impact performance. However, if an application turns `hashCode()` itself into the **entire cache key**, two distinct objects can share an entry and return wrong data. Never use `String.hashCode()` or `Objects.hash(...)` as a unique key in Redis.

## 9. Quantifying Digest Collision Probability

Assuming a `b`-bit uniformly distributed digest and `n` distinct input values, the probability of **at least one colliding pair** approximates via the birthday paradox:

\[
P(\text{at least one collision})
\approx 1 - \exp\left(-\frac{n(n-1)}{2^{b+1}}\right)
\]

When the probability is very small:

\[
P \approx \frac{n(n-1)}{2^{b+1}}
\]

Illustrative examples:

| Distinct Inputs `n` | 64-bit Digest | 128-bit Digest |
| ---: | ---: | ---: |
| 1 million | About 2.7 × 10⁻⁸ | About 1.5 × 10⁻²⁷ |
| 1 billion | About 2.7% | About 1.5 × 10⁻²¹ |

These probabilities apply to **any pair across the entire set**, not the per-lookup error rate. They are mathematical estimates for uniform digests and independent inputs, excluding key design flaws, implementation bugs, or adversarial inputs.

**Lesson:** truncating digests to 32 or 64 bits just to save a few dozen bytes per key can introduce unacceptable risk at scale. Full SHA-256/HMAC-SHA256 digests are usually easier to operate than complex collision-resolution protocols, especially for multi-tenant data.

Do not treat 128 or 256 bits as an absolute guarantee of "zero collisions ever". For systems where returning wrong data carries severe consequences, verify full identity or design without relying purely on probability.

## 10. Handling Collisions and Verifying Correctness

Mitigation choices depend on business requirements and risk scope:

1. **Eliminate semantic collisions:** audit all fields affecting output; tenant, locale, permission scope, and version must all be covered.
2. **Eliminate serialization collisions:** use canonical representations with explicit types/lengths and test stability across instances and releases.
3. **Minimize digest collisions:** use modern cryptographic hashes of sufficient length; avoid short digests and non-cryptographic hashes not designed for collision resistance.
4. **Verify identity when impact is severe:** upon reading an entry found by digest, compare a stored protected full canonical identity or a carefully designed independent identifier.
5. **Treat mismatches as cache misses:** never return the value; emit controlled metrics/alerts; reload/recompute from the authoritative source. Never blindly overwrite and keep serving wrong data when two inputs contend for one digest.

If you **must** distinguish every distinct input with absolute data-structure certainty, use direct keys with unambiguous encoding, or design digest *buckets* that store and compare **full canonical identities** per element. Buckets require synchronized updates, size limits, and sensitive-content controls; not every cache needs them.

Conceptual identity-checking envelope example:

```text
cache key: search:v4:hmac-k1:<digest>
cache value:
  canonicalIdentity: <protected identity representation>
  payload: <result>

onRead(request):
  requestedIdentity = canonicalize(request)
  entry = cache.get(hash(requestedIdentity))
  if entry == null:
      return loadAndCache(request)
  if not identityEqual(entry.canonicalIdentity, requestedIdentity):
      recordCollisionWithoutSensitiveInput()
      return loadWithoutUsingThisEntry(request)
  return entry.payload
```

Comparing the **key's digest** against a digest stored in the value will not detect collisions, since both colliding inputs share the same digest. If storing full identities with sensitive data, protect cached values and their access paths accordingly. On mismatch, enforce a safe policy such as serving from source without polluting the colliding slot until resolved.

## 11. Invalidation: Direct Keys Are Usually Easier to Target

For ID-based data, when all key-forming parts are known:

```text
product:v2:tenant-42:p-17:vi-VN
```

When updating the Vietnamese translation, the application can recompute the key and invalidate that exact entry. Still, if many variants exist (locale, filters, permissions), you need to know **all affected keys**.

For hashed keys of complex queries:

```text
search:v4:hmac-k1:18e0...d5b2
```

Knowing `productId=p-17` changed is not enough to derive every search query key containing that product. Common approaches:

- Cache query results with TTLs matching freshness requirements.
- Include dataset version/snapshot in key inputs so post-update requests choose a new version.
- Track dependencies between data and generated cache keys if index maintenance cost is acceptable.
- Proactively invalidate small-scoped cache groups on data publishes with safeguards against mass deletes and stampedes.

Never default to `KEYS search:*` to find and delete keys in production Redis. Scanning large keyspaces carries heavy operational cost; even `SCAN` requires careful throttling and design rather than replacing an accurate invalidation strategy. When group deletion is needed, design namespaces/versions or indexes for it upfront.

Also handle **races**: request A misses and begins reading stale source; request B updates source and invalidates; A finishes late and writes stale data back. Versioning, data generation checks, or load coordination may be required depending on correctness guarantees.

## 12. Applying with Caffeine, Redis, and Spring Cache

### Caffeine: Key Objects with Value Equality

In an in-JVM cache, use immutable types representing full identity:

```java
record ProductCacheKey(String tenantId, String productId, String locale) {}

// Example:
var cache = com.github.benmanes.caffeine.cache.Caffeine.newBuilder()
    .maximumSize(10_000)
    .build(); // generic types inferred from usage context

var key = new ProductCacheKey("tenant-42", "p-17", "vi-VN");
```

`record` generates `equals()`/`hashCode()` from its components for semantic key comparison. When writing custom key classes, never use objects with fields that mutate after cache insertion; mutated keys cause unpredictable lookup/eviction behavior. This snippet illustrates only the key; declare full cache types in real applications.

If pre-hashing inputs to a string before inserting into Caffeine, weigh whether saving key length justifies collision risk and loss of debuggability.

### Redis: Every Instance Must Produce the Same Key

Redis accepts string/byte keys, so key conventions must stay stable across encoding, versions, and parameters. Services across different languages or releases must share the exact canonicalization spec.

Operational notes:

- Use namespaces and versions, e.g., `search:v4:...`; separate data groups with distinct TTL/eviction policies.
- Avoid putting sensitive data directly into key names since keys appear in logs, diagnostics, backups, and admin tools.
- Both key size and entry count consume memory. Shorter digests do not fix **cardinality explosions** when every request has unique inputs.
- In Redis Cluster, hash tags like `{tenant-42}` control **hash slot** placement; this is **unrelated** to result-identity digests and does not prevent business collisions.
- For HMAC, distribute the same secret key across instances via a secret manager; update key version explicitly on rotation.

### Spring Cache: Align Read and Invalidation Logic

Spring Cache caches method results via `@Cacheable`; use a `KeyGenerator` when a shared canonicalization strategy is needed. Design-level example:

```java
// canonicalSearchKeyGenerator is a KeyGenerator bean provided by the app.
@Cacheable(
    cacheNames = "search-results",
    keyGenerator = "canonicalSearchKeyGenerator"
)
public SearchResult search(SearchRequest request) {
    return searchRepository.execute(request);
}
```

The `KeyGenerator` bean must invoke the same canonicalization standard used above; when deleting entries, invalidation logic must recompute the **exact same key**. Notably, `@CacheEvict` on an update method with different parameters from the read method will not produce the matching key if the `KeyGenerator` blindly consumes all method parameters.

With typical Spring proxies, calls within the same bean bypass the cache interceptor. Therefore test real invocation paths, `CacheManager` configuration, and invalidation routes. Spring Cache integrates caching operations; it does not verify that keys include sufficient access scope or freshness controls.

## 13. Testing Key Generation Rules

You do not need to manufacture a SHA-256 collision in tests to prove a design sound. Instead, test controllable invariants.

| Test Case | Expectation |
| --- | --- |
| Same input, repeated runs or across compatible instances | Identical canonical bytes and identical key |
| Different tag order when tags are a set | Same key |
| Different sort order when order affects results | Different key |
| Different tenant/locale/revision/version | Different key |
| Pairs `("ab","c")` and `("a","bc")` | Different canonical bytes |
| Empty string vs. `null` when API distinguishes them | Different canonical bytes |
| Inputs containing delimiters, Unicode, or special characters | Stable encoding, no field confusion |
| Data mutated after key creation | Key immutable; new request builds appropriate identity |
| Changed rule/algorithm version | Does not reuse entries created under older rules |
| Identity mismatch on cached envelope check | Never returns payload of mismatched entry |
| Rotated HMAC secret/secret version | New key namespace; never silently reads old keys |

Load tests must also measure impact on hit rate, unique key count, key size, memory, evictions, and key-creation time. When hashing is relatively expensive on tiny payloads with ultra-fast hits, canonicalization/HMAC cost can be a noticeable fraction of each lookup.

### Verification via Traces

From an anonymized request trace, compute keys per request and analyze:

- How many business-equivalent requests yield the same key?
- Do any requests from different tenants or permission scopes collide due to missing fields?
- How many keys are read exactly once before expiring?
- What are the average and p95/p99 key lengths? How much memory do keys and values consume?
- When source data changes, are all affected keys accurately identified for invalidation?

Even a "clean" key design will not reduce origin load if every read generates a brand-new key.

## 14. Hands-On Exercise: Designing Keys for Distributed Search

An application exposes:

```http
GET /search?term=cache&tags=java,redis&sort=relevance&page=0
X-Tenant-Id: tenant-42
Accept-Language: vi-VN
```

Results depend on tenant, language, keyword, tag set, sort order, page, and current index version. Tags are defined as a set; parameter order does not affect output. Keywords are **case-sensitive** per this API's contract.

**Requirements:**

1. Propose mandatory components of the canonical input and explain why.
2. Propose when to use direct keys vs. hashed keys.
3. Demonstrate how to prevent encoding collisions when keywords contain `:`, `|`, or Unicode.
4. Describe how to handle a new index version release.
5. Choose an approach when results may be retained at most 60 seconds and the API shares Redis across replicas.
6. Describe how to detect and respond if metadata in a cached envelope does not match request identity.

### Suggested Answers

**Canonical input** includes: namespace/schema version, tenant, locale, raw keyword preserving case-sensitivity rules, sorted & deduplicated tags, `sort`, `page`, relevant pagination params, `indexVersion`, and permission/feature-flag params if they alter content. Parameters with defaults must be normalized consistently before key generation.

**Direct keys** work when fields are few, easy to escape, non-sensitive, and debugging visibility is helpful. **Hashed keys** usually fit long filter sets and free-form keywords better; use unambiguous canonical encoding and HMAC when reducing keyword-guessing risk matters. Never run SHA-256 on unseparated concatenated strings.

**Updating `indexVersion`** causes new requests to generate new keys; old-version entries clear via TTL or eviction. Ensure replicas use the matching index version for new requests during transition, rather than tagging a new version in keys while still reading old source data.

**A 60-second TTL** meets freshness only if business policy permits it and no path serves older stale values. Redis shares results across replicas; if many requests miss a hot key together, still consider request coalescing, concurrency limits, or appropriate coordination.

**Identity mismatch** must be treated as a cache miss and investigated; never return mismatched payloads and never log sensitive query values. Metrics can record `cacheName`, key format version, error type, and occurrence count.

## 15. Production Readiness Checklist for Keys

- [ ] Fully documented all output-changing fields and access permission boundaries.
- [ ] Separated ordered inputs from unordered sets.
- [ ] Specified canonical encoding, null/default handling, Unicode, numbers, and time.
- [ ] Added namespace/version to evolve schemas or algorithms without mixing results.
- [ ] If hashing, chose algorithm and digest length proportional to key volume and collision impact.
- [ ] If inputs are sensitive, evaluated HMAC, secret rotation, and logging/metric restrictions.
- [ ] Defined how to invalidate every affected variant after data mutations.
- [ ] Tested keys across instances and read/write/delete flows with Caffeine, Redis, or Spring Cache.
- [ ] Measured hit rate, key cardinality, key memory, evictions, and miss origin load.
- [ ] Implemented mismatch/error handling that never leaks data across tenants or users.

## Conclusion

**Direct keys** are readable and straightforward when identity consists of a few clear fields. **Hashed keys** represent long, complex inputs as a fixed-length digest, yet require strict canonicalization and collision awareness. In most systems, the greatest risk comes from **omitting identity fields or using ambiguous encoding**, not from SHA-256 digest collisions alone.

Sound cache key design underpins effective TTL, eviction, invalidation, stampede prevention, and distributed caching. After selecting a representation, measure both latency/origin-load gains and real-world correctness and capacity in operation.
