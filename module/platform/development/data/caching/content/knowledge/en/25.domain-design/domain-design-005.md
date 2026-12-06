# Caching Expensive Deterministic Computations

> **Chapter:** Business Design  
> **Module:** DATA_CACHING

A product-configuration quoting service must evaluate thousands of pricing rules, validate component combinations, and optimize packaging options. Each calculation can take hundreds of milliseconds of CPU. When multiple users request **the exact same configuration, same rule set, and same rounding policy**, the business output does not change: recomputing it repeatedly wastes CPU and inflates latency. This is a strong candidate for **caching expensive computations with deterministic inputs**.

However, if a developer builds the cache key solely from `productId` while the output also depends on **tenant, quantity, currency, price list, discount policy, algorithm version, and effective timestamp**, the system gets faster yet **returns wrong quotes**. This hazard differs from ordinary record caching: what you store here is not just an object, but **proof that an equivalent invocation can genuinely reuse the exact same result**.

This lesson belongs to the **DATA_CACHING** module: learning how to design caches to cut latency and data source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching; applying **Caffeine, Redis, and Spring Cache**; and measuring operational effectiveness. In the **Business Design** chapter, we move from *determinism* conditions to cache key structure, input versioning, Java/Spring integration, economic modeling, concurrency races, and test suites proving **we never reuse the result of a different problem**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify **deterministic** computations, *pure functions*, and **hidden dependencies** that cause superficially identical calls to return different outputs.
2. Draw the boundary between **loading/preparing data snapshots** and **running expensive computation over frozen snapshots**.
3. Design cache keys carrying **tenant, normalized inputs, algorithm version, and rule/source fingerprints**.
4. Choose how to canonicalize lists, sets, monetary values, timezones, Unicode, and JSON without altering business semantics.
5. Use Caffeine, Redis, and Spring Cache to reuse results without accidentally keying on incomplete parameters or bypassing proxies.
6. Distinguish **version-immutable caches** from **TTL-and-invalidation caches**, knowing when both are needed.
7. Prevent stampedes and stale results overwriting newer ones during concurrent computation; handle timeouts, retries, and errors consistently.
8. Estimate benefits from hit probability, compute cost, result size, and cache storage/retrieval cost.
9. Test determinism, key collisions, tenant isolation, rule set changes, rounding, concurrency, and multi-JVM deployments.

## 2. Essence: Memoizing a Business Computation

Consider the function:

\[
y=f(x,c,v)
\]

Where:

- \(x\): **all meaningful inputs**, e.g., configured items and quantities.
- \(c\): **frozen context**, e.g., currency, tenant, price list, rule set, or reference data.
- \(v\): **algorithm/schema version**, governing calculation logic and result representation.
- \(y\): computed output.

A computation is sufficiently deterministic for reuse if, within contract bounds:

\[
(x_1,c_1,v_1)=(x_2,c_2,v_2)
\quad\Rightarrow\quad
f(x_1,c_1,v_1)=f(x_2,c_2,v_2)
\]

We can then store:

~~~text
cacheKey = canonical(x, c, v)
cacheValue = f(x, c, v)
~~~

Next time the **exact same problem** arrives, the system returns the precomputed result instead of re-running CPU-heavy logic. This idea is known as *memoization*; combined with Redis, Caffeine, eviction, TTL, and multiple processes, it becomes a cache design with distinct operational requirements.

### Deterministic differs from pure function

A **pure function** produces no side effects and always yields the same output for the same inputs. **Deterministic** emphasizes repeatable outcomes; a function can be deterministic over immutable data while still emitting logs/metrics. To cache safely, verify two questions:

1. **Is the result deterministic?** Do two calls with full inputs produce identical outputs per contract?
2. **Are there mandatory per-call side effects?** If the method deducts stock, sends emails, charges cards, or writes per-request audits, a cache hit skips the method body and breaks business logic.

**Cache only the computation**, never wrap side effects that must execute on every request.

## 3. “Deterministic Inputs” Mean More Than Java Parameters

Two calls can look identical:

~~~java
PriceQuote quote(String productCode, int quantity);
~~~

Yet the implementation reads:

~~~text
database.product.price
database.discount_rules
current tenant in SecurityContext
currency exchange rate
current time
feature flag
algorithm version
rounding configuration
~~~

If any of those values changes, the output changes. The function only *looks* like `quote(productCode, quantity)`; in reality it is:

~~~text
quote(
    tenant, product, quantity,
    priceSnapshot, discountRuleSnapshot,
    fxRateSnapshot, effectiveTime,
    featureConfig, engineVersion, roundingPolicy
)
~~~

### Hidden dependencies are a frequent source of bugs

| Hidden dependency | Why does it alter results? | How to bring into the cache contract |
| --- | --- | --- |
| `Clock.now()` | Rules vary by date/hour | Pass explicit business time or effective period |
| Random number generator | Sampling/tie-breaking differs | Fixed seed, algorithm/version, or do not cache |
| Active price list | Prices can change after commit | Snapshot ID/version or content fingerprint |
| Discount/tax rules | Formula/tax brackets change | Rule set version and effective window |
| Tenant/market | Region/customer-specific rules | Tenant/market in key or snapshot identity |
| Currency/rounding | Conversions/rounding differ | Currency, scale, rounding mode, FX snapshot |
| Locale/timezone | Formatting/day boundaries may differ | Include in key only if output changes |
| Feature flag | Engine branches differently | Experiment/flag configuration version |
| Data from DB replica | Snapshot may lag | Trustworthy source version/watermark |
| External service | Responses can change | Materialize and version responses, or skip caching |
| Software/solver | Implementation, algorithm, or bug fixes change | Engine version and result schema version |

Do not try to jam unmeasurable values manually into keys. A cleaner design separates loading source data from running the calculation:

~~~mermaid
flowchart LR
    R[Request] --> V[Validate tenant, permission, input]
    V --> S[Load consistent immutable snapshots]
    S --> N[Normalize inputs + dependency versions]
    N --> K[Derive deterministic cache key]
    K --> C{Cache lookup}
    C -->|Valid hit| O[Result]
    C -->|Miss| F[Pure expensive computation]
    F --> P[Cache publish]
    P --> O
~~~

**The `Load consistent immutable snapshots` step may still need to read the source every time** if no trustworthy version token exists yet; caching computation does not eliminate all source consistency checks.

## 4. When Is a Computation a Good Candidate?

A worthwhile candidate generally exhibits:

- **High cost**: CPU, DB aggregations, rule evaluation, rendering, or I/O to specialized compute engines.
- **Substantial repetition**: identical inputs recur multiple times within the cache reuse window.
- **Deterministic results**: relevant input changes alter the key/version.
- **Reasonable output size**: not so large that storing/deserializing costs more than recomputing.
- **No mandatory side effects inside the cached scope**.
- **Clear version/freshness boundaries**: immutable inputs can live long; volatile sources require clear versioning/invalidation.
- **No sensitive-data/permission violations** when multiple users share the cache.

| Example | Caching opportunity | Design pitfalls |
| --- | --- | --- |
| Packaging optimization from item/dimension lists | High when configurations repeat | Input order, seed, solver version |
| Evaluating fixed quoting rule sets | High when rule snapshots are frozen | Tenant, currency, rounding, price list version |
| Document conversion from immutable source bytes | High if file/hash and renderer version stay fixed | Fonts/templates/versions, user permissions |
| Summary reports over fixed data snapshots | High if snapshot ID is reliable | Query membership, isolation level, freshness |
| Deterministic-mode ML inference | Possible by input/model/version | Preprocessing, model weights, nondeterministic hardware |
| Charging cards or deducting stock | **Never cache the whole operation** | Side effects must run on every valid attempt |
| Reading real-time market prices | Only with explicit quote snapshot/version/TTL | Continuously changing feed, unverified values |

A **very expensive computation whose inputs appear only once** is a poor cache candidate. Conversely, a 5 ms calculation repeated millions of times with a tiny result can deliver huge savings.

## 5. Business Boundary: Compute First, Apply Later

Consider an order creation command:

~~~text
POST /orders
    1. Authenticate/authorize request.
    2. Verify latest price, stock, business rules.
    3. Compute deterministic price breakdown from fixed snapshot.
    4. Validate order acceptance / current stock.
    5. Persist order, reserve stock, charge payment.
~~~

Only step 3 can use caching as **pure computation**. Steps 1, 2, 4, and 5 must still follow transaction/authorization contracts. **Preview quotes** can tolerate a versioned older snapshot, yet **order checkout pricing** must re-verify sources/rules/stock as required by policy.

### Service separation

~~~text
QuotePreparationService:
    authorize -> load source snapshot -> normalize -> build key

CachedQuoteCalculator:
    find result by key -> expensive deterministic engine

OrderCommandService:
    verify quote/current invariants -> commit side effects
~~~

Separation prevents Spring `@Cacheable` hits from **skipping side effects or permission checks placed inside a cached method body**.

## 6. Running Example: Quoting Against a Frozen Rule Set

Suppose a pricing rule engine runs thousands of condition checks, discount allocations, and compatibility checks. One full calculation takes roughly 180 ms of CPU in hypothetical testing. Input:

~~~json
{
  "tenantId": "acme",
  "currency": "VND",
  "items": [
    {"sku": "KEY-01", "quantity": 2, "unitPrice": "149000"},
    {"sku": "CASE-05", "quantity": 1, "unitPrice": "390000"}
  ],
  "rulesRevision": "price-rules-2026-12-05-v3",
  "fxSnapshotId": "fx-2026-12-05-am",
  "roundingPolicy": "HALF_EVEN_SCALE_0",
  "engineVersion": "quote-engine-7",
  "resultSchema": "quote-result-v2"
}
~~~

Why so many fields?

- `tenantId`: different tenants may have distinct price/promo terms.
- `currency` and `fxSnapshotId`: avoid mixing currency rates across days or currencies.
- `items`: values, quantities, and SKUs/attributes affect the calculation.
- `rulesRevision`: pricing contract locked to the **actual snapshot revision**.
- `roundingPolicy`: monetary totals depend on rounding location and mode.
- `engineVersion`: algorithm changes must not reuse older results.
- `resultSchema`: newer consumers must not deserialize/misread older output shapes.

### Revisions must be immutable

A `rulesRevision` string is reliable only if it **identifies a rule set whose contents can never be modified in place**. If an admin edits a rule row while keeping the same revision string, keys stay unchanged while results diverge. You need immutable post-commit revisions, content fingerprints, or verified source version control.

## 7. Ordered vs. Unordered Inputs: Decide Before Canonicalizing

Suppose the engine totals over a **set of items** where item order does not affect output:

~~~text
A = [KEY-01 × 2, CASE-05 × 1]
B = [CASE-05 × 1, KEY-01 × 2]
~~~

Then A and B can share **the same cache key** if the engine truly ignores order. You can sort by `(SKU, price, options)` once semantics are confirmed.

However, if the engine applies “discount first item” or order-dependent discount allocation, **sorting changes the problem**. In that case A and B must not canonicalize to the same key unless business rules explicitly define order independence.

| Input type | Potentially suitable canonicalization | Pitfall |
| --- | --- | --- |
| Unordered tags/flags set | Sort + dedupe per set semantics | Wrong dedup if duplicates have meaning |
| Multiset of items | Sort while preserving counts/quantities | Merging two lines breaks per-line rules |
| Ordered step sequence | Preserve exact order | Sorting changes the result |
| Attribute map | Sort keys, encode typed values | Mixing number `1` and string `"1"` |
| Decimal/amount | Canonical scale per business rules | `1.00` and `1` may differ if scale matters |
| Text | Unicode normalization if specified | Lowercasing breaks case-sensitive IDs |
| Time | Explicit instant/zone/effective period | Local dates depend on timezone |

**Canonicalization is a domain decision**, not just “sort JSON to boost cache hits”.

## 8. Money, Floating Point, and Rounding: Determinism Must Be Defined

For money, prefer decimal `BigDecimal` paired with currency and scale/rounding policy. Never use `double` for money and concatenate `Double.toString` into keys when exact results are required.

~~~java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal total = a.add(b); // 0.30
~~~

Floating-point operations can differ by addition order, associativity, libraries/vectorization, or hardware. When bitwise reproducibility is needed, define the arithmetic and execution environment explicitly; hashing identical inputs does not automatically guarantee bitwise-identical outputs.

### When are 1.0 and 1.00 the same input?

- Domain cares only about **numeric value**: you may `stripTrailingZeros()` and serialize consistently.
- Domain uses scale/precision in logic or display: **never** collapse arbitrarily.
- Specify where rounding occurs: per line, per group, or after summation, with explicit decimal scale.
- `HALF_EVEN` and `HALF_UP` differ at midpoints, making them distinct calculation policies.
- `BigDecimal.equals` compares scale as well, whereas `compareTo` compares numeric value; canonicalizers must pick per domain contract.

### Do not “normalize” away meaning

If the engine distinguishes `1.00 kg` from `1.00 unit`, canonicalizing down to `1.00` is wrong. Units, currencies, tax regimes, and calendar contexts can all be vital parts of the calculation.

## 9. Time, Randomness, and External Data

### Current time

~~~java
BigDecimal calculate(List<Item> items) {
    if (LocalDate.now().getDayOfWeek() == DayOfWeek.FRIDAY) {
        // Friday discount...
    }
    ...
}
~~~

This function is **not deterministic solely on `items`**. Replace with explicit inputs:

~~~java
PriceQuote calculate(
        List<Item> items,
        LocalDate businessDate,
        String marketZoneId,
        RulesSnapshot rules);
~~~

When bucketing a full day, specify **timezone and effective boundaries**. Do not bucket by UTC day when promotions start at 00:00 in each market’s local timezone.

### Randomness

If a heuristic algorithm uses random tie-breaking, passing a `seed` and `algorithmVersion` enables reproducibility only if execution is truly deterministic for that seed and runtime. If randomness requires **fresh entropy per request** for security/lotteries, do not cache results from reused seeds.

### External APIs

An external FX rate or shipping fee call can change between requests. **Materialize responses into versioned snapshots** before pure compute, or cache strictly within the provider’s contract/TTL if unversioned. Never label a calculation deterministic while it makes ad-hoc external calls inside the calculator body.

## 10. Data Dependencies: Which Snapshot Is Sufficient?

Suppose quoting depends on:

~~~text
Product prices revision 241.
Discount rules revision 17.
Tax table revision 35.
Exchange-rate snapshot FX-09.
Engine version 7.
~~~

A **dependency fingerprint** can combine those revisions:

~~~text
deps = price:241|discount:17|tax:35|fx:FX-09|engine:7
~~~

Yet the fingerprint is valid only if revisions come from **one consistent snapshot/transaction** per business contract. Reading price revision 241 on replica A, rule revision 17 on replica B, and stale data on DB C can form a combination that **never consistently existed**.

### Ways to freeze dependencies

1. **Versioned immutable reference tables:** each revision is a non-mutated snapshot; commits create new revisions.
2. **Transaction/snapshot isolation:** load required inputs in one consistent source snapshot, carrying a source watermark.
3. **Content fingerprint:** hash canonical contents actually used in computation, not just revision names.
4. **Configuration release ID:** a deployment/rule bundle ID mapping immutably to a rule set.
5. **CDC/outbox generation:** advance derived dataset generations after commit when a reliable consistency path exists.

When inputs reference an **aggregate query**, recording only versions of rows **already in the result** is insufficient: INSERT/DELETE operations change set membership without updating surviving rows’ versions. You need query/snapshot generations, index watermarks, or proper dependency tracking.

## 11. Cache Keys Must Represent the Entire Problem

A structured format:

~~~text
calc:{service}:{namespace-version}:{tenant}:{engine-version}:{rules-fingerprint}:{input-digest}
~~~

Example:

~~~text
calc:quote:v3:acme:e7:rules-a91b2c:sha256-7d3e...
~~~

Do not treat this format as mandatory: keys may require hashing/HMAC instead of exposing plaintext tenant/business identifiers in Redis. What matters is **unambiguous namespaces/versions/type tags and input identity**.

### Key correctness principles

- **Complete inputs:** every field affecting output is present directly or via an authoritative snapshot identity.
- **Stable:** domain-equivalent inputs map to the same key, independent of arbitrary JSON/hash-table ordering.
- **Distinct:** semantically different inputs never collide on the same key.
- **Versioned:** engine, rule set, or serializer/schema changes bump keys or invalidate cleanly.
- **Size-bounded:** never stuff megabytes of raw input into a Redis key; hash canonical bytes.
- **Scoped by permission/tenant:** shared keys only when results are legitimately shareable across users/tenants and authorization always runs outside the cache.
- **Secret-free:** Redis keys can appear in logs/metrics/diagnostics.

A famous bug:

~~~text
key = tenant + ":" + a + ":" + b
tenant=acme, a=x:y, b=z   -> acme:x:y:z
tenant=acme, a=x, b=y:z   -> acme:x:y:z
~~~

Never naively concatenate strings containing delimiters. Use length/type encoding, provable escaping, or canonical serialization before hashing. **Hashing never repairs ambiguity already present in the canonical bytes.**

## 12. Canonical Bytes First, SHA-256 Second

To turn a large structured input into a compact cache key:

1. **Validate** all fields against schema and domain constraints.
2. **Normalize** semantically meaningless variations, such as order in a truly order-independent multiset.
3. **Encode cleanly with explicit structure, types, and lengths** under a versioned canonical protocol.
4. **Hash** the bytes with SHA-256 under a dedicated namespace/revision.

~~~text
Raw input -> validate -> normalize -> canonical bytes
          -> SHA-256 -> calc:quote:v3:...
~~~

Never hash uncanonicalized JSON where property order, decimal formatting, map iteration, Unicode normalization, or list order can vary across processes. Never join raw values with `:` when values themselves can contain `:`.

### Canonical encoding example in Java

~~~java
record ItemInput(String sku, int quantity, BigDecimal unitPrice) { }

record QuoteInput(
    String tenantId,
    String currency,
    List<ItemInput> items,
    String rulesDigest,
    String fxSnapshotId,
    String roundingPolicy,
    String engineVersion,
    String resultSchema
) {
    QuoteInput {
        items = List.copyOf(items);
    }
}
~~~

`rulesDigest` must come from an **authoritative rule snapshot**, never accepted blindly from clients. If results depend on extra config, add its version/fingerprint to the input schema.

~~~java
final class QuoteCacheKey {
    static String from(QuoteInput input) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(bytes);

        field(out, "quote-key-v3"); // canonical protocol version
        field(out, input.tenantId());
        field(out, input.currency());
        field(out, input.rulesDigest());
        field(out, input.fxSnapshotId());
        field(out, input.roundingPolicy());
        field(out, input.engineVersion());
        field(out, input.resultSchema());

        List<ItemInput> items = new ArrayList<>(input.items());
        // Sort ONLY if business rules confirm order-independence!
        items.sort(Comparator.comparing(ItemInput::sku)
            .thenComparing(i -> canonicalDecimal(i.unitPrice()))
            .thenComparingInt(ItemInput::quantity));
        out.writeInt(items.size());
        for (ItemInput i : items) {
            field(out, i.sku());
            out.writeInt(i.quantity());
            field(out, canonicalDecimal(i.unitPrice()));
        }
        out.flush();

        byte[] digest;
        try {
            digest = MessageDigest.getInstance("SHA-256")
                .digest(bytes.toByteArray());
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
        return "calc:quote:v3:" + HexFormat.of().formatHex(digest);
    }

    static String canonicalDecimal(BigDecimal value) {
        return value.signum() == 0
            ? "0"
            : value.stripTrailingZeros().toPlainString();
    }

    private static void field(DataOutputStream out, String s)
            throws IOException {
        byte[] utf8 = s.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length); // prevents separator ambiguity
        out.write(utf8);
    }
}
~~~

Illustrative code targeting Java with `HexFormat`; add imports and validation in real projects. It is **not** a universal canonical protocol for all domains. Before production:

- Reject `null`, negative quantities, oversized inputs, excessive item counts, and invalid duplicate rules.
- Pin version `quote-key-v3` and test Golden Vectors across JVMs/deployments.
- Sort only when order is meaningless; if `lineId`/per-line discounts matter, encode `lineId` as well.
- `canonicalDecimal` strips scale intentionally; change it if scale carries semantics.
- Cap input bytes/CPU; never hash giant JSON payloads on unguarded request/event-loop threads.
- Java records and `List.copyOf` do not deep-copy mutable nested fields; keep snapshots genuinely immutable.

### Hash collisions and information security

SHA-256 has negligible practical collision risk for keys, yet **hashing is not encryption**. For low-entropy sensitive inputs, anyone able to list Redis keys can guess digests. When hiding input-to-digest mappings is needed, use **HMAC-SHA-256 with a protected secret**, namespaces, and ACLs; never treat HMAC as replacing authorization/encryption of cached values. Rotating HMAC keys requires a namespace migration plan.

## 13. Revision-Based Keys vs. Fingerprint-Based Keys

**Versioned key:**

~~~text
calc:quote:rules-v17:engine-v7:tenant-acme:input-hash
~~~

If `rules-v17` is an **immutable, trustworthy** revision, editing rules must produce a new revision. Older keys can age out via TTL/eviction without sweeping the whole namespace.

**Content-addressed key:**

~~~text
calc:quote:sha256(canonical(input + immutable-rules + engine-version))
~~~

For large snapshots, hash the content **once when creating the snapshot** and reuse that digest inside every key. Never assume an ID reflects a snapshot if the source can overwrite data under the same ID.

| Aspect | Revision/version key | Content-addressed key |
| --- | --- | --- |
| Key generation cost | Light once revision is known | Hash canonical bytes or reuse computed content digest |
| On rule change | Bump revision after commit | Digest changes when content changes |
| Correctness | Depends on revision governance | Depends on canonicalizer and content identity |
| Debugging | Readable revision tags | Opaque digests require controlled tracing |
| Cleanup | TTL/capacity/namespace retirement | Similar TTL/capacity/retention |
| Tenant isolation | Must be explicitly designed | Still must be explicitly designed |

Both can be combined: `calc:quote:e7:rules-v17:sha256-input`. **Key versioning reduces invalidation needs**, yet does not prove rules are current when requests demand the latest revision.

## 14. Result Schema and Algorithm Changes

A bug fix can alter outputs even when inputs and rules stay unchanged:

~~~text
Engine v7: discount rounded before tax.
Engine v8: fixed to compute tax before rounding discount.
~~~

If keys lack `engineVersion`, v7 results may keep returning after deploying v8. If DTO serializers change while keys stay identical, new services can fail deserialization, miss fields, or misread semantics.

### Versions to keep distinct

- **Engine semantics version:** bump on logic fixes affecting outputs.
- **Rule bundle version:** bump when rules/reference data affecting calculations change.
- **Canonical key format version:** bump when normalization/encoding changes.
- **Result schema version:** bump on incompatible representation/serialization changes.
- **Experiment/config version:** bump when feature flags branch calculation logic.

You do not have to bump everything for behavior-preserving refactors; whenever equivalence is hard to prove, **a new namespace** is safer than accidentally reusing old cache entries.

### Rolling deployment

App A runs engine v7 while App B runs v8, both sharing Redis. When cache keys and result schemas are versioned, A’s results are never misread by B. In return, two namespaces coexist briefly, raising memory/warm-up CPU; monitor cleanup, rollbacks, and Redis capacity.

## 15. Result Immutability and JVM Aliasing

A Caffeine cache hit can return **the exact same object reference**:

~~~java
List<QuoteLine> cached = caffeine.getIfPresent(key);
cached.clear(); // Mutates the cached object if it is a mutable list!
~~~

Subsequent requests will see empty results for the same key. That breaks memoization even when compute is pure.

- Use immutable DTOs/records, `List.copyOf(...)`, and deep-immutable nested fields.
- Never return mutable internal accumulators/arrays directly to callers.
- Perform defensive copies or store serialized immutable bytes if legacy APIs force mutable DTOs.
- Include `resultSchema`/checksums on Redis deserialization when correctness is critical.
- For sensitive computation outputs, apply encryption/ACLs; key hashing does not conceal payloads.

**Domain equality differs from byte equality:** two semantically identical JSON objects may serialize with different field order or decimal formatting. If cached outputs back strong HTTP ETags, verify representation serialization stability too.

## 16. Cache-Aside for Expensive Computations

~~~mermaid
sequenceDiagram
    participant U as Caller
    participant P as QuotePreparationService
    participant C as Cache adapter
    participant R as Redis L2
    participant F as Deterministic quote engine
    participant DB as Authoritative rule store
    U->>P: Request + authenticated tenant
    P->>DB: Load/verify immutable rule snapshot
    DB-->>P: rules revision + values
    P->>P: Validate + normalize + derive key
    P->>C: Get result(key)
    C->>R: Read if L1 MISS
    alt Cache HIT and version valid
        R-->>C: Quote result
        C-->>U: Result
    else Cache MISS
        P->>F: Calculate(snapshot, normalized input)
        F-->>P: Immutable result
        P->>C: Publish result if still valid
        C->>R: Store with TTL/capacity policy
        C-->>U: Result
    end
~~~

Cost concern: **reading the full rule snapshot from the DB before every cache hit** can erase caching benefits. A refined design:

1. Verify a **cheap authoritative revision token** first.
2. Build the input key from the revision and normalized request; look up the cache.
3. Load the full immutable rules bundle only on misses.
4. Bind the snapshot ID into both computation and cached value; verify validity contracts before publishing.
5. If the caller requires the current revision, never serve a different revision merely on cache hit.

The cheap token must reflect committed authoritative state—never trust a lagging replica to assert “this is the current revision”.

## 17. Java: Pure Engine and Orchestration Are Separate Responsibilities

General model:

~~~java
record RulesSnapshot(
    String revision,
    String contentDigest,
    List<DiscountRule> rules
) {
    RulesSnapshot {
        rules = List.copyOf(rules);
    }
}

record PreparedQuote(
    QuoteInput canonicalInput,
    RulesSnapshot rules,
    String cacheKey
) { }

record QuoteResult(
    String currency,
    BigDecimal total,
    List<QuoteLine> lines,
    String engineVersion,
    String rulesDigest
) {
    QuoteResult {
        lines = List.copyOf(lines);
    }
}
~~~

`DiscountRule`, `QuoteLine`, and calculator implementations are assumed domain types; the goal is highlighting **explicit snapshot and version inputs**.

~~~java
final class QuoteEngine {
    QuoteResult calculate(PreparedQuote prepared) {
        QuoteInput request = prepared.canonicalInput();
        RulesSnapshot rules = prepared.rules();

        if (!rules.contentDigest().equals(request.rulesDigest())) {
            throw new IllegalArgumentException("Rule snapshot mismatch");
        }

        // Evaluate rules and compute totals using a deterministic rounding policy.
        // Never call Clock.now(), repositories, unseeded randoms,
        // HTTP clients, or perform side effects here.
        return runDeterministicRules(request, rules);
    }
}
~~~

`runDeterministicRules` is a placeholder for the real engine. Production needs input bounds, snapshot validation, rounding, and overflow/CPU limits. **Never assume an engine is pure just because the method is named `calculate`**; static state, feature flags, or external lookups may hide inside.

### Orchestrator must run on every request

~~~java
@Service
class QuoteApplicationService {
    private final QuotePreparer preparer;
    private final CachedQuoteCalculator cachedCalculator;

    QuoteApplicationService(QuotePreparer preparer,
                            CachedQuoteCalculator cachedCalculator) {
        this.preparer = preparer;
        this.cachedCalculator = cachedCalculator;
    }

    QuoteResult preview(QuoteRequest request, AuthenticatedPrincipal user) {
        // Permissions and current rule revision must be checked per request
        // per contract, even on cache hits.
        PreparedQuote prepared = preparer.prepareAuthorized(request, user);
        return cachedCalculator.calculate(prepared);
    }
}
~~~

Do not cache `preview` itself if it runs mandatory authorization checks. Place caching on the dedicated calculator bean while `prepareAuthorized` enforces metadata and permissions.

## 18. Caffeine L1: Cache by Key, Not Object Identity

A local adapter:

~~~java
final class LocalQuoteCache {
    private final Cache<String, QuoteResult> l1 =
        Caffeine.newBuilder()
            .maximumWeight(128 * 1024 * 1024L)
            .weigher((String key, QuoteResult value) ->
                (int) Math.max(1L, Math.min((long) Integer.MAX_VALUE,
                    estimateBytes(key, value))))
            .expireAfterWrite(Duration.ofMinutes(20))
            .recordStats()
            .build();

    QuoteResult getOrCalculate(PreparedQuote prepared, QuoteEngine engine) {
        return l1.get(prepared.cacheKey(), ignored ->
            engine.calculate(prepared));
    }
}
~~~

`estimateBytes` is an application helper that **estimates weight**; Caffeine’s `weigher` accepts `int` and does not measure exact JVM heap retention. Depending on workload, account for keys, object graphs, metadata, and RAM budgets rather than entry counts alone.

### Conditions for `Cache.get(key, mappingFunction)` correctness

- Within a single Caffeine instance, concurrent callers for the same key can coalesce during mapping execution; **not single-flight across JVMs**.
- If two callers’ `PreparedQuote`s share a key yet carry different snapshots, the bug is **key identity**; Caffeine will share the output and mask the discrepancy.
- `expireAfterWrite` does not mean business validity expired at that timestamp; check source versions/deadlines if contracts require.
- The mapping function must hold **no mandatory side effects**: cache hits skip it completely.
- Compute failures must not be stored as valid results; classify exceptions/timeouts per contract.

### Caffeine L1 does not imply Redis L2 is used

`LocalQuoteCache` is strictly **local caching**. To add L2, the adapter must explicitly perform L1 → Redis → compute/publish; Spring’s `CompositeCacheManager` does not construct a two-tier read-through pipeline.

## 19. Redis L2: Sharing Results Across Processes

In Redis, a key can store:

~~~json
{
  "cacheSchema": "quote-result-v2",
  "engineVersion": "quote-engine-7",
  "rulesDigest": "sha256:...",
  "computedAt": "2026-12-05T03:00:00Z",
  "hardDeadline": "2026-12-05T03:20:00Z",
  "value": {"currency": "VND", "total": "688000"}
}
~~~

This is **application-designed serialization**; Redis provides none of these fields automatically. Metadata must be verified before returning values. If `rulesDigest`/`engineVersion` mismatches the request, treat the entry as invalid and recompute at the proper version; never silently coerce versions.

### Basic Redis commands

~~~redis
SET calc:quote:v3:7d3e... "{serialized-result}" EX 1200
GET calc:quote:v3:7d3e...
TTL calc:quote:v3:7d3e...
~~~

Keys/values above are illustrative. `EX 1200` is a Redis retention cap; **it does not guarantee the entry survives 20 minutes** if eviction/memory pressure or explicit deletes happen. Results from immutable inputs may stay mathematically valid beyond TTL, yet TTL bounds storage and retires namespaces across deployments.

### Race when two JVMs miss together

~~~text
App A: Redis MISS key K -> compute K.
App B: Redis MISS key K -> compute K.
App A: SET K result.
App B: SET K result.
~~~

If the key truly identifies the exact same deterministic problem, both results should be **equivalent** (up to defined representation rules), so duplicate work mainly wastes CPU. If A and B used different rule sources under the same key, that is a **correctness bug**, not merely duplicate work.

To avoid overwriting existing entries, `SET key value NX EX ...` can be used, though `NX` alone **does not lock computation beforehand** and does not turn Redis into a fenced distributed lock.

## 20. Spring Cache: Annotate Only Pure Compute on a Proxied Bean

Spring Cache separates lookup/put from the method body:

~~~java
@Service
class CachedQuoteCalculator {
    private final QuoteEngine engine;

    CachedQuoteCalculator(QuoteEngine engine) {
        this.engine = engine;
    }

    @Cacheable(
        cacheNames = "quoteResults",
        cacheManager = "redisCacheManager",
        key = "#p0.cacheKey()",
        sync = true
    )
    public QuoteResult calculate(PreparedQuote prepared) {
        return engine.calculate(prepared);
    }
}
~~~

`QuoteApplicationService` in section 17 **injects the `CachedQuoteCalculator` bean**, so cross-bean calls route through the Spring AOP proxy when `@EnableCaching` and `CacheManager` are configured properly.

### Three limits you must not ignore

1. **Self-invocation:** calling `this.calculate(prepared)` inside `CachedQuoteCalculator` **bypasses cache advice** in proxy mode. Switching from JDK proxies to CGLIB does not fix self-invocation.
2. **Untrusted cache keys:** `#p0.cacheKey()` is safe only when `PreparedQuote` comes from a trusted preparer and the key fingerprints the **exact inputs the engine uses**. Never accept arbitrary client-supplied `cacheKey`s.
3. **`sync=true` is not a cluster-wide distributed lock:** Spring passes same-key synchronization intent to supporting providers; synchronization scope and publish timing must be tested per provider. Never treat it as cluster-wide exactly-once computation across Redis Cluster/all JVMs.

### What can `@Cacheable` skip?

On hits, `calculate`’s body does not run, so **never put permission checks, billing, event emission, or mandatory audits** inside it. For `condition` and `unless`, note that `sync=true` restricts combining cache operations/conditions depending on Spring version and API; never stack annotations without testing.

### Default keys do not fit this problem?

Using `@Cacheable("quoteResults")` without `key` makes Spring use `PreparedQuote` itself as the key for a single-argument method. Record `equals`/`hashCode` over lists/snapshots may not align with canonical business semantics, and Redis key serializers vary in output format. Use an **explicit versioned cache key** and test JDK/Caffeine/Redis behavior rather than relying on incidental object equality.

## 21. TTL in Deterministic Caches: Mathematically Correct vs. Timely

Two questions are often conflated:

1. **Is this result still mathematically valid for the original inputs/snapshot?** If deterministic, inputs immutable, and algorithm/version fixed, it remains valid indefinitely.
2. **May new requests still use that original input/snapshot?** Once active rules change, requests asking for “current policy” **must not** pick the old cache key.

### Versioned immutable results

~~~text
K_old = hash(cart + rules-v17 + engine-v7)
K_new = hash(cart + rules-v18 + engine-v7)
~~~

Cached `K_old` remains accurate for historical `rules-v17` queries, yet cannot answer new queries requiring `rules-v18`. `K_old`’s TTL can be tuned for **memory/retention cost** rather than “switching to v18”; selecting the right revision belongs to request preparation.

### Under-versioned inputs

If the cache key carries only `cartHash` while the engine reads “current discount rules”, the system is forced to rely on invalidation and TTL against staleness. That is riskier: dropped events or late loaders leave stale results active after updates. **Fix dependency identity before using TTL as a bandage.**

### TTL is not a retention guarantee

Redis can evict keys early; Caffeine can evict on size/weight pressure. Thus TTL is an **upper retention/freshness cap per tier**, not a guarantee that results stay stored for N minutes or reflect the current business revision.

## 22. Invalidation and Versioned Namespaces

When a rule set commits from v17 to v18:

~~~mermaid
flowchart TD
    A[Commit rules revision v18] --> B[Publish revision/version event]
    B --> C[Preparation service resolves current v18]
    C --> D[Derive key containing v18]
    D --> E{Cache v18 available?}
    E -->|Yes| F[Return result computed with v18]
    E -->|No| G[Compute v18 and cache under new key]
    A --> H[Old v17 entries remain for history until eviction/TTL]
~~~

Benefits of versioned keys:

- No need to scan all Redis keys to delete entries on a rule change.
- Mitigates writer-vs-old-loader races: a v17 loader can finish, yet **only publishes under a v17 key**.
- Supports historical quotes/reproducibility if business permits.
- Simplifies rolling back engine/rules by selecting a specific revision.

### Yet “current revision” itself gets cached!

If App A learns about v18 while App B retains a local `currentRulesRevision=v17` due to a lost Pub/Sub message, B will still build `K_old` for new requests. Versioned keys **cannot rescue stale version resolution**.

Choose revision-token consistency per contract:

| Contract | How to resolve revision |
| --- | --- |
| Eventual catalog/preview | Local revision cache with TTL/hard deadline + event fast path |
| Read-your-writes for admin just editing rules | Carry committed revision/minVersion; reject lower revisions |
| Checkout price under current rules | Primary/authoritative source with proper snapshot/version barrier |
| Historical quote | Explicit revision with immutable retention |

Even with outbox/CDC and distributed event relays, handle event gaps, reconnects, and duplicates. Never rely on a single Redis Pub/Sub message to prove every JVM holds the current revision.

## 23. Invalidation by Dependency Graph

A calculation can depend on multiple tables/groups:

~~~text
Quote result K
  ├─ Product price snapshot P-241
  ├─ Discount rules D-17
  ├─ Tax table T-35
  ├─ FX snapshot FX-09
  └─ Engine E-7
~~~

When all dependency identities live in the key, any change to P or D generates a **different key** once the preparer resolves the new revision. When keys **lack** full identity, you must track dependent result keys for targeted invalidation.

### Reverse dependencies and set results

Consider caching summary reports over existing rows:

~~~text
Report cache K holds results for rows [1,2,3].
INSERT row 4 changes aggregate result.
~~~

A reverse index tracking only that K depends on rows 1/2/3 **cannot detect** that newly inserted row 4 also invalidates K. You need fingerprints of **query definition + snapshot version/index watermark/group generation**, not merely read row IDs.

### Do not tie business keys blindly to Redis key names

Domain events should say “product 42 price changed at revision 242”, not “delete every key containing substring 42”. Substring `42` hits `142`, other tenants, and other schemas. Use explicit namespace/group mappings or version identities; avoid `KEYS calc:*` and mass scan-deletes in production.

## 24. L1 and L2: What Belongs in Each Tier?

Example layout:

| Tier | Data | Benefit | Cost/risk |
| --- | --- | --- | --- |
| Caffeine L1 | Small, immutable hot `QuoteResult`s | Zero network, ultra-low latency | Per-JVM heap/GC, unshared across pods |
| Redis L2 | Shared CPU-heavy results | Reused across nearby JVMs/regions | Serialization, network, Redis RAM, eviction |
| DB/object store | Immutable rule bundles/snapshots | Authoritative source and version history | Query/IO, consistency |
| Client/HTTP cache (if any) | Public, non-personalized responses | Cuts requests hitting the app | Independent browser/CDN TTLs and access rules |

### Two-tier flow

~~~text
PreparedQuote versioned key K.
  -> Caffeine L1 get(K).
       HIT? Validate result/version -> return.
  -> Redis L2 get(K).
       HIT? Deserialize/validate -> promote immutable value to L1.
  -> Compute pure engine with exact prepared snapshot.
  -> Conditional publish Redis L2.
  -> Populate Caffeine L1.
  -> Return immutable result.
~~~

**L1 HITs emit zero Redis GETs**; therefore a low Redis hit rate can accompany a healthy system if L1 absorbs hot traffic. Conversely, when Redis L2 invalidates while L1 retains the old key, a node can keep serving the old key if its preparer has not updated its current revision. Measure **revision resolution lag**, not just hit rates.

### Geographic regions

When two regions have distinct rule snapshots/markets, ensure keys differentiate market/effective revision. Delayed Redis replica replication can affect cache write visibility, yet **cache misses simply recompute** when pure inputs are materialized; never let a cache miss fall back to the wrong rule set.

## 25. When Should Intermediate Results Be Cached?

An expensive calculation can form a DAG:

~~~mermaid
flowchart LR
    A[Input items] --> N[Normalize]
    R[Rules snapshot] --> E[Evaluate rule candidates]
    N --> E
    E --> O[Optimize combinations]
    O --> F[Format quote result]
~~~

Instead of caching only `F`, caching `E` or `O` makes sense when:

- Many requests share candidate set `E` yet differ in output formatting/locale.
- Intermediate outputs are small and that computation stage is very expensive.
- You can construct a **stage-specific key** carrying all versions/dependencies.
- Multiple output formats are needed without re-running the solver.

However, caching too many intermediate nodes increases memory/cardinality, serialization overhead, and invalidation complexity, and risks leaving **one stage stale** under an apparently valid final key.

### Stage keys must retain all dependencies

~~~text
candidateKey = H(normalizedItems, rulesRevision, evaluatorVersion)
optimizerKey = H(candidateDigest, constraints, optimizerVersion, seed)
renderKey    = H(optimizerDigest, locale, resultSchemaVersion)
~~~

If `renderKey` includes only `locale` while optimizer outputs change, cached renders turn wrong. Define each stage’s inputs as an explicit contract.

### Compute cost is not always in the final stage

Profile latency/CPU per stage; never assume “cache only the final result” is always optimal. Reusing an expensive intermediate stage can achieve much higher hit rates when final outputs have high cardinality.

## 26. Cache Stampede: The Same Calculation Run N Times

Suppose key `K` is absent from Redis and 20 JVMs simultaneously request a 300 ms solver task. Each JVM can miss and launch an independent computation:

~~~text
App A: L1 MISS -> Redis MISS -> compute K
App B: L1 MISS -> Redis MISS -> compute K
...
App T: L1 MISS -> Redis MISS -> compute K
~~~

After 300 ms, multiple workers write the same result. If inputs are truly deterministic and versions/keys match, outputs are equivalent, yet CPU was burned 20× over. If each compute pegs one core for 300 ms, a 20-request burst consumes nearly 6 core-seconds instead of 0.3 core-seconds in a simplified model.

### Single-flight within one JVM

`Caffeine Cache.get(K, loader)` or an in-flight `CompletableFuture` map coalesces **concurrent same-key calls inside one process**. With Spring Cache `sync=true`, verify coalescing semantics per provider/implementation; never call it a distributed guarantee.

### Across JVMs

Options:

- **Accept duplicate computation** if load is moderate and correctness holds.
- Use **distributed leases/coordination** in Redis with timeouts, owner tokens, fencing, and fallbacks.
- Use a **work queue** with idempotent job identities for very heavy/long computations; clients receive job IDs and poll.
- Use **bounded concurrency + backpressure** so cold caches cannot saturate CPU.

Never treat Redis `SET NX PX` as a complete distributed lock protocol. Leases can expire while holders are still running, causing duplicate computes or stale publishes. Snapshot/version-based key correctness remains essential.

## 27. Pseudocode: Distributed Coordination Does Not Replace Fencing

A basic sketch (illustrative only, not a production lock library):

~~~text
if cachedResult(K) exists:
    return cachedResult(K)

token = randomUniqueToken()
if SET lease(K) token NX PX 10000 succeeds:
    try:
        result = compute(K)
        verify snapshot/version publication eligibility
        publish result under K if safe
    finally:
        remove lease only if token still owns it (atomic compare-delete)
else:
    wait bounded/backoff for result(K)
    if timeout: fallback/error according to budget
~~~

Limitations:

1. A 10-second lease can expire before a 12-second compute finishes; another holder starts.
2. If the old holder writes after the new holder, **version/fencing** or conditional writes are needed.
3. Token ownership prevents deleting another owner’s lease; it does **not** protect DB/Redis side effects from an expired holder.
4. Redis connection drops/failovers leave lock states ambiguous, requiring resilience contracts.
5. Waiting keys must not accumulate **unbounded waiter lists** or retry storms.
6. If the output is a deterministic immutable value under an exact key, duplicate work may be acceptable; coordination complexity sometimes outweighs its benefit.

### Version-safe publish condition

~~~text
Engine v7 computed from rule snapshot v17 -> put ONLY into K(...v17...).
Engine v8 computed from rule snapshot v18 -> put ONLY into K(...v18...).
~~~

This prevents v17 outputs from overwriting v18 entries **provided keys carry full revisions**. If two computations under the exact same key yield different outputs, log a **determinism violation** instead of letting “whoever SETs last/first” win silently.

## 28. Race Between Rule Commits and In-Flight Heavy Computations

~~~mermaid
sequenceDiagram
    participant A as Calc App A
    participant S as Rules source
    participant W as Admin writer
    participant R as Redis
    A->>S: Load rules v17
    S-->>A: Immutable v17
    A->>A: Compute(v17) running
    W->>S: COMMIT rules v18
    W->>R: Publish new revision event v18
    A->>R: Put result under key containing v17
~~~

**Is A’s result wrong?** It depends on the contract:

- Request **pinned to rules v17**: v17’s result is valid even after v18 appears.
- Request demanding **current rules at completion time**: recheck current revision before returning/committing or restart computation with bounded retries and clear transaction semantics.
- Eventual preview within a published stale window: returning v17 may be fine if the contract allows and metadata reports the exact version used.

Do not blanket-label all in-flight v17 results as “invalid”: for historical reports, v17 is valid input. Conversely, never commit a transaction requiring v18 using a v17 cache hit.

### Dangerous case: keys missing revisions

~~~text
T1 Calc A starts with rules v17 -> key K=cartHash.
T2 Admin COMMITs rules v18, evicts K.
T3 Calc B computes rules v18, SET K=result18.
T4 Calc A finishes late, SET K=result17.
~~~

This is **stale repopulation**, corrupting K with an old result. The best fix is putting revisions in keys plus validating current-revision contracts, rather than lengthening TTLs or relying only on single-flight.

## 29. Timeouts, Cancellation, Retries, and Computation Errors

Outcomes fall into distinct categories:

| Status | Cache under input/snapshot key? |
| --- | --- |
| `SUCCESS(result)` from deterministic engine | Yes, with schema/version and retention policy |
| `NO_SOLUTION` proven by deterministic solver | **Possibly**, with proper version and TTL |
| `INVALID_INPUT` rejected by validation | Usually handled pre-cache; never used to mask auth |
| `TIMEOUT`/deadline exceeded | **Never** treat as `NO_SOLUTION` |
| `CANCELLED` because caller disconnected | Never cache as successful result |
| `OUT_OF_MEMORY`/process crash | Never cache as domain outcome |
| `EXTERNAL_SERVICE_UNAVAILABLE` | Never cache as business value |
| `PARTIAL_RESULT` | Only if contract explicitly defines partial completeness/version |

### A classic failure mode

A solver times out after 2 seconds and returns `Optional.empty()`. Subsequent callers with the same key read the cached empty result and tell users “no valid configuration exists”. That is a **business bug**: timeout does not prove unsatisfiability.

Define distinct result types:

~~~java
sealed interface SolveOutcome {
    record Found(QuoteResult result) implements SolveOutcome {}
    record Unsatisfiable(String ruleRevision) implements SolveOutcome {}
    record TimedOut(Duration spent) implements SolveOutcome {}
}
~~~

If caching `Unsatisfiable`, keys must capture constraints, rules, and solver versions accurately, and “no solution” must be a trustworthy deterministic conclusion. Never cache `TimedOut` as a negative result.

### Retries and shared futures

When 50 callers share one in-flight future, one caller cancelling should not necessarily abort computation for the other 49. If computation fails, fail all waiters cleanly and evict the in-flight entry so retries happen **with backoff/budgets**; never leave failed futures pinned permanently unless enforcing an explicit circuit-breaker policy.

## 30. Cost Math: Is Caching Worth It?

Notation:

- \(p\): cache hit probability in the workload (0 to 1).
- \(C_{\mathrm{hit}}\): cost of a cache hit (lookup + deserialize/return).
- \(C_{\mathrm{missLookup}}\): cost of a miss lookup.
- \(C_{\mathrm{compute}}\): cost of computing from scratch.
- \(C_{\mathrm{write}}\): cost of caching the value on a miss.

Expected per-request cost, ignoring background costs:

\[
E[C_{\mathrm{cache}}] =
pC_{\mathrm{hit}}+
(1-p)(C_{\mathrm{missLookup}}+
C_{\mathrm{compute}}+C_{\mathrm{write}})
\]

Without caching:

\[
E[C_{\mathrm{noCache}}] = C_{\mathrm{compute}}
\]

If `E[C_cache]` is not lower than `C_compute`, the cache may not pay off. This formula applies to **CPU time, wall latency, or monetary cost**, provided you **never mix units** within one calculation.

### Illustrative sequential wall-latency calculation

Assume (not real production measurements):

~~~text
Hit probability p = 0.75
Cache hit = 2 ms
Miss lookup = 2 ms
Compute = 180 ms
Cache write = 3 ms
~~~

\[
E[C_{\mathrm{cache}}] =
0.75(2)+0.25(2+180+3)
=47.75\ \mathrm{ms}
\]

Compared to 180 ms when always recomputing, expected latency drops by roughly **73.5%** in this model. Under stampedes, network tail latency, GC, and queueing, however, **p95/p99** may not track averages and must be benchmarked directly.

### Total operational cost

Also factor in:

- Redis memory/RAM cost, network egress, replication/persistence if enabled.
- Caffeine heap/GC, key metadata, fragmentation, and object overhead.
- CPU for hashing/canonicalization, serialization/deserialization, and encryption/HMAC.
- Event/invalidation, version lookup, and source snapshot preparation costs.
- Post-deploy/restart cache warm-up time and duplicate computation costs.
- Engineering/debugging/security overhead and the risk of wrong results.

**Caching is never free**, even as a single in-JVM map.

## 31. Admission: Not Every Input Deserves Caching

An expensive computation with high input entropy (e.g., every request passes a random component list) can yield nearly **one unique key per request**. Hit rates stay near zero, turning Redis into a cold archive of one-off outputs.

### Admission policies

- Cache only if serialized result size sits below a defined byte threshold.
- Cache only computations whose observed cost exceeds a threshold or match known hot workloads.
- Set `maximumSize`/`maximumWeight` to stop one-off keys from exhausting RAM.
- Consider doorkeepers/frequency-based admission for one-off keys when storage is expensive.
- Skip caching very short-TTL results when serialization/deserialization costs more than recomputation.
- Cache popular **intermediate stages** even when final requests vary widely.

Caffeine provides effective eviction/admission mechanics depending on setup, yet lacks awareness of **business value** per entry; for very large outputs, manage weights and bounds explicitly.

### Result size does not scale linearly with input size

A 100-byte request can generate a 20 MB report. Conversely, a 100 KB input can yield a 1-byte boolean. Base admission on **actual serialized result bytes, recomputation cost, and predicted reuse**, not input field counts.

## 32. Capacity, Eviction, and Output Size Caps

Heavy computation outputs often follow skewed size distributions: many tiny quotes and a few quotes with thousands of lines. `maximumSize(100_000)` bounds **entry counts** without bounding RAM consumption.

### Weight-based Caffeine

With `maximumWeight` and `weigher`, supply estimates reflecting object/serialized sizes. Caffeine does not traverse deep object graphs accurately on its own; if mutable results change after insertion, recorded weights become wrong. Hence **immutable results** protect both correctness and capacity.

### Memory- and eviction-managed Redis

Configure Redis `maxmemory`/`maxmemory-policy` to fit resources and retention contracts. `allkeys-lru`, `allkeys-lfu`, `volatile-ttl`, and `noeviction` behave differently; pick by workload and key classes. Under memory pressure, Redis can evict results **before TTL**; that is a cache miss, not proof the engine turned nondeterministic.

If Redis `SET` fails due to `noeviction`/OOM, an engine that already succeeded **should not fail into “no solution”**. Return the computed result while logging cache write failures—or fail only if system contracts mandate persistence—while keeping error categories distinct.

### Measuring capacity efficiency

\[
\mathrm{reuseDensity} =
\frac{\mathrm{successfulCacheHits}}{\mathrm{residentBytes}\cdot\mathrm{time}}
\]

This is a suggested internal analytical metric, not a standard Redis/Caffeine metric. Two caches sharing the same hit rate yet consuming 10× different RAM have very different resource efficiency. Pair with **CPU-seconds saved per GB-hour** to tune admission and retention.

## 33. Permissions, Tenants, and Sensitive Data

Two users can invoke **the exact same mathematical calculation** without sharing permission to see the same result. For example:

~~~text
Tenant A: quote SKU 42, rules version A-17.
Tenant B: quote SKU 42, rules version B-17.
~~~

Never mix results when pricing contracts and permissions differ. Even when rules happen to match, cross-tenant cache sharing is safe only if:

1. Results contain no PII, contract terms, or proprietary discount/access details.
2. Tenant/permission scopes are verified **before every cache hit**.
3. Key/version identities genuinely represent a shared permitted source.
4. Isolation policies and audits do not forbid co-mingled storage.

### Risks of content-addressed keys

Hashing an email, phone number, identifier, or low-entropy pricing setup does not hide the original input from anyone able to enumerate Redis keys. HMAC reduces digest guessing, while Redis values, logs, response bodies, and pub/sub access still require ACLs, TLS, and encryption/retention policies where warranted.

### Cache poisoning

If clients can submit `rulesDigest` and `cacheKey` directly and the service trusts them, an attacker can request someone else’s key or force outputs from stale rules. Input identities must be **server-validated or server-generated**, bound to the authenticated principal/tenant and authoritative rule snapshot.

### Latency side channels

Cache hits respond faster than misses; if keys/queries reveal whether a private record exists, latency differences can leak information. Authorization and rate limits must run before cache lookups, never skipped for hit-rate gains.

## 34. Approximate Determinism: ML, Heuristics, and Floating Point

Engines sharing identical inputs may still lack bitwise-identical outputs:

- ML inference using non-deterministic GPU kernels under some settings.
- Multi-threaded heuristic solvers picking solutions via race-dependent tie-breaks.
- Batch processing altering aggregation order.
- Math libraries/runtimes or model weights changing across deployments.
- Time-bounded solvers returning different best-so-far solutions for identical inputs.

### Choosing an equivalence level

| Level | Definition | Suitable for |
| --- | --- | --- |
| Bitwise identical | All output bytes match exactly | Strong ETags, reproducible archives, strict audits |
| Exact numeric equality | Numeric values match per domain; formatting may vary | Decimal quotes with explicit serialization |
| Tolerance bound | Deviation within a defined threshold | Certain scientific/ML tasks; avoid blindly for money |
| Semantically equivalent | Solutions differ in details yet satisfy all constraints | Optimizations with multiple optimal solutions |
| Best-effort approximate | Output varies by timeout/seed/state | Requires explicit cache policy; never assume deterministic |

When business rules accept **any valid optimal solution**, a cache hit can reuse an earlier valid plan even if a fresh run might pick an alternative optimal plan. Still, document the **correctness predicate** and check context/version rather than assuming “identical output every time”.

### Seeds are not a silver bullet

Fixed seeds must pair with **model weights, preprocessing code, runtime/solver version, hardware determinism settings**, and canonical inputs. If determinism holds only on specific hardware clusters, keys or scopes may need environment/runtime differentiation—or domain-level equivalence validation.

### Execution time as a hidden variable

A solver configured to “run up to 100 ms and return best-so-far” produces scheduling-dependent outputs. Then **deadline/budget and completeness** become part of the contract. Never cache timed-out solutions as proven optima.

## 35. HTTP Caching Does Not Replace Computation Caching

When computations are exposed over HTTP:

~~~text
POST /quote-preview with large body
GET /calculation-results/{immutable-result-id}
~~~

HTTP caches have different request/response keys and semantics than internal caches. For `POST`, CDNs/browsers normally do not cache merely because the server uses Redis for `quotePreview`. To leverage HTTP caching for public immutable outputs, assign a `resultId` (fingerprint + scope/version) and serve `GET` with appropriate HTTP cache policies.

Never allow guessable `resultId`s to expose private quotes across users. For user-specific outputs, prefer `Cache-Control: private, no-store` or carefully engineered auth/HTTP caching. Browsers/CDNs can retain GET responses even after Redis evicts entries; **HTTP TTLs and backend TTLs are independent** and must obey the freshness contract.

When results are genuinely immutable and public at versioned URLs, long HTTP freshness/ETags work well. If a “current quote” changes on rule revisions at a static URL, revalidate against source versions and never return HTTP `304` confirming a stale Redis entry.

## 36. Metrics Proving Caching Solves the Right Problem

| Metric | Meaning | Pitfall |
| --- | --- | --- |
| `calc_requests_total` | Total computation requests | Does not equal engine executions |
| `calc_cache_hit_total` per L1/L2 | Requests served via reuse | Each tier has its own denominator |
| `calc_engine_executions_total` | Actual engine runs | Includes retries/duplicates |
| `calc_engine_cpu_seconds` | Actual compute CPU spent | Differs from wall latency under queueing/I/O |
| `calc_duration_seconds` | End-to-end request latency | Watch p95/p99 for tail behavior |
| `calc_duplicate_load_total` | Concurrent duplicate computes on same key | Track without raw key labels |
| `calc_inflight_count` | Active/queued tasks per service | Signals queue/memory pressure |
| `calc_timeout_total` | Solver/source timeouts | Never merge with `NO_SOLUTION` |
| `calc_cache_publish_failure_total` | Compute succeeded, cache write failed | Do not convert into domain failure |
| `calc_result_bytes` | Cached result sizes | Drives admission/capacity |
| `calc_key_cardinality_estimate` | Unique keys per window | Low hits due to high input entropy |
| `calc_revision_lag_seconds` | Node lag observing current rule revision | Valid keys built on stale current pointer |
| `calc_version_mismatch_total` | Cached entry mismatches engine/rules | Catches rolling/version bugs |
| `calc_canonicalization_errors_total` | Inputs failing normalization | Never hash broken inputs silently |
| `calc_divergence_detected_total` | Same key yielded non-equivalent results | Signals determinism violation |
| `caffeine_evictions_total`/Redis evictions | Entries dropped before TTL | Never confuse with business invalidation |
| Redis bytes/latency, JVM GC/heap | True infrastructure cost of caching | High hit rates can still cost too much |

### Measuring hit rates properly

L1 hit rate = L1 hits / all L1 lookups. L2 conditional hit rate = L2 hits / L1 misses reaching L2. Measuring only Redis hits excludes hits already served by Caffeine, so **low Redis hit rates are not automatically a problem**.

### Never use raw cache keys as metric labels

Raw input digests, tenants, or algorithm parameters cause unbounded cardinality and leak data. Label only by bounded cache region, algorithm class, result size bucket, failure type, engine version, and environment. Detailed event IDs/versions belong in sampled traces/logs under proper access control.

### Canary recomputation

For critical computations within CPU budgets, sample a **small, controlled percentage** of cache hits, recompute using the exact same immutable snapshot, and compare via the correctness predicate. On divergence, alert and disable the cache region. Never recompute every hot-path hit, as that defeats caching.

## 37. Unit Tests: Same Problem Produces Same Key

Canonicalization must be proven with **domain-equivalent and domain-distinct input pairs**. Illustrative JUnit tests:

~~~java
@Test
void unorderedItemsHaveSameKey() throws Exception {
    QuoteInput a = fixture(
        List.of(item("KEY-01", 2, "149000"),
                item("CASE-05", 1, "390000")),
        "rules-v17", "engine-v7");
    QuoteInput b = fixture(
        List.of(item("CASE-05", 1, "390000"),
                item("KEY-01", 2, "149000")),
        "rules-v17", "engine-v7");

    assertEquals(QuoteCacheKey.from(a), QuoteCacheKey.from(b));
}

@Test
void relevantInputChangesKey() throws Exception {
    QuoteInput original = quoteFixture("rules-v17", "engine-v7");
    assertNotEquals(
        QuoteCacheKey.from(original),
        QuoteCacheKey.from(withQuantity(original, 3)));
    assertNotEquals(
        QuoteCacheKey.from(original),
        QuoteCacheKey.from(withRules(original, "rules-v18")));
    assertNotEquals(
        QuoteCacheKey.from(original),
        QuoteCacheKey.from(withEngine(original, "engine-v8")));
}
~~~

Fixtures/helpers are illustrative, not built-in APIs. Assert A and B share a key only when the **engine genuinely ignores item order**. If line-level policies matter, never merge duplicate items during canonicalization.

| Input A | Input B | Expected per domain |
| --- | --- | --- |
| Semantically same items, reordered | Original items | **Same key** if order-independent |
| `"1.00"` | `"1"` | Same key **only if** scale has no meaning |
| Quantity 2 | Quantity 3 | Different key |
| Currency VND | Currency USD | Different key |
| Tenant acme | Tenant beta | Different key unless sharing is explicitly justified |
| Rules v17 | Rules v18 | Different key |
| Engine v7 | Engine v8 | Different key when semantics change |
| Duplicate lines | Summed quantity | Same key only if domain treats them identically |
| Composed Unicode | Decomposed Unicode | Per normalization policy |
| Null field | Empty string | Never assume equivalence automatically |
| Field containing colons | Another field producing same raw concat | No collision thanks to length-prefix |
| Timezone A | Timezone B | Different key when effective dates differ |

### Property-based tests

1. Permute order-independent multisets → identical key.
2. Mutate any semantically meaningful field → distinct key, except defined equivalences.
3. Canonicalization is idempotent: normalizing twice produces identical bytes.
4. Keys are independent of Map iteration order.
5. Canonical bytes match across JVMs A/B running the same protocol version.
6. Oversized, null, or invalid inputs are rejected cleanly rather than collapsing into a default key.

**Do not claim SHA-256 never collides based on a handful of unit tests.** Verify that the canonicalizer itself never conflates semantically distinct inputs, alongside proper crypto digest usage.

## 38. Golden Tests: Deterministic Engine on Frozen Snapshots

~~~text
Given:
  Items, currency, rounding, rules snapshot v17, and engine v7.
When:
  Compute result repeatedly across varying thread schedules.
Then:
  Results match under the correctness predicate.
  Calculator performs no hidden DB/API calls.
  Inputs/snapshots remain unmutated.
~~~

Key variations to test:

- Change JVM system clock, default timezone, and default locale while keeping explicit business inputs constant.
- Reorder maps/lists where permitted; preserve order where sequence matters.
- Test decimal trailing zeros, midpoint rounding, and overflow/large quantities.
- Flip global feature flags mid-compute; engine must use the **captured config snapshot**.
- Admin commits rules v18 while v17 computes; never produce half-v17/half-v18 output.
- For seeded solvers, verify reproducibility on target runtime/hardware; otherwise enforce bounded semantic correctness predicates.

### Testing for hidden dependencies

After building `PreparedQuote`, shut down fake repositories/HTTP providers and verify `QuoteEngine.calculate(prepared)` attempts no further reads. If the engine still calls external services or `Clock.now()`, inputs were not completely frozen.

### Testing side effects

Count audits/payments/stock mutations separately. Calling `preview` twice with the same key should reduce only **engine executions**; per-request authorization/validation must still run twice per contract. Never leave mandatory per-request operations inside the cached function.

## 39. Integration Tests Across Spring, Caffeine, and Redis

A unit test creating `new CachedQuoteCalculator(...)` does not prove Spring `@Cacheable` works because no Spring proxy wraps it. Use a real Spring context and `CacheManager`:

~~~text
Given:
  Spring context with @EnableCaching and CacheManager.
  CachedQuoteCalculator bean injected into QuoteApplicationService.
  PreparedQuote v17 constructed server-side.
When:
  Call quoteApplicationService.preview(...) twice.
Then:
  Authorization/preparation runs both times.
  Expensive QuoteEngine executes once if cache hit is valid.
  Key carries accurate engine/rules revisions and tenant scope.
~~~

### Self-invocation control case

~~~java
@Service
class BrokenService {
    @Cacheable("quoteResults")
    public QuoteResult calculate(PreparedQuote input) {
        return engine.calculate(input);
    }

    QuoteResult preview(PreparedQuote input) {
        return this.calculate(input); // Bypasses Spring cache proxy.
    }
}
~~~

In proxy mode, `this.calculate` skips `CacheInterceptor`. Switching to remote Redis does not cure internal self-calls. Tests must call **Spring-managed beans** from the context and count actual engine executions. Note: this snippet omits `engine` field/imports/injection needed in real tests.

### Two JVMs sharing Redis L2

Launch **two Spring Boot processes** A and B, each with its own Caffeine L1:

~~~text
GET A with input K -> A L1 MISS, Redis MISS, engine computes K.
GET B with input K -> B L1 MISS, Redis HIT K, zero compute.
GET B with input K -> B L1 HIT K.
Clear only A L1   -> B L1 still retains entry.
~~~

Two processes behave differently from two threads in one JVM because Caffeine memory is unshared. Tests need distinct `processInstanceId`/`cacheInstanceId` and direct HTTP calls to A and B so load balancers do not route both requests to the same JVM.

### Serializers/versions during rolling deployments

App A on engine v7 writes results; App B on engine v8 reads the same Redis. When keys embed engine/schema versions, B ignores v7 entries. If sharing a namespace via backward compatibility, test both old→new and new→old plus tenant isolation—not just same-version happy paths.

## 40. Fault and Race Testing with Deadlined Barriers

### Test 1 — Concurrent misses on the same key

~~~text
Hold 10 callers at a barrier after cache miss.
Release nearly simultaneously across >=2 JVMs.
Count actual engine executions.
Assert all successful results for the same snapshot/version are equivalent.
Measure p95/p99, CPU, timeouts, and waiters.
~~~

Two JVMs computing concurrently is **not automatically a correctness bug** unless distributed single-flight is required. However, **two non-equivalent outputs under the same key** is a severe bug even when one gets cached.

### Test 2 — Rules committed mid-compute

~~~text
1. App A prepares rules v17, starts compute; blocked before finish.
2. Admin COMMITs rules v18.
3. App B prepares request for current v18, computes/caches result v18.
4. Unblock A to finish and publish under v17 key.
5. GET current v18 must never return result v17.
6. GET historic v17 (if authorized) may reuse result v17.
~~~

If A writes v17 into an unversioned shared key and clobbers v18, the test FAILs. Barriers require timeouts and `finally` cleanup so CI never hangs.

### Test 3 — Redis timeout/noeviction

~~~text
Engine computes successfully.
Redis SET hits timeout/OOM/connection error.
~~~

Distinguish **cache write failure** from **engine failure**. If contracts allow, return the computed result while recording metrics/fallback; otherwise return a classified infrastructure error. Never convert it into `NO_SOLUTION` or cache null permanently.

### Test 4 — Cancellation and retry storms

One caller times out while 50 callers share an in-flight computation. Verify cancellation policy does not needlessly fail all remaining waiters. When computation fails, complete the in-flight entry exceptionally and clean it up so retries apply **bounded backoff**—never let 50 requests restart CPU work simultaneously.

### Test 5 — Determinism divergence alert

In canary mode, two independent computations with the exact same canonical key yield non-equivalent outputs. Tests must verify counters/alerts fire and policies **refuse to store conflicting outputs as valid**. Capture key protocol version, engine, rule snapshot, and normalized input digest without dumping sensitive raw inputs into logs.

### Test 6 — Stale rule revision pointer offline

App B loses its Pub/Sub subscriber and holds `currentRevision=v17` even though the DB committed v18. When B is tested:

- Under eventual preview contracts: B may serve v17 within the published window; TTL/reconciliation needed.
- If the caller specifies `minRevision=v18`: B must not return v17.
- If order checkout requires current rules: B must check an authoritative source/version or fail closed.

Even versioned keys fail if the **revision selector** is stale. Tests must separate key correctness from current-pointer freshness.

## 41. Case Study: Fast Quote Caching Gone Wrong After Rule Changes

**Hypothetical scenario:** A service runs 16 Spring Boot JVMs, each quote evaluating a complex rule set. One run costs about **160 ms CPU**. Users frequently retry the same few product configurations, so the team caches results with Caffeine + Redis.

### Initial design

~~~java
@Cacheable(cacheNames = "quotes", key = "#p0.productId()")
public QuoteResult calculate(QuoteRequest request) {
    Rules rules = repository.loadCurrentRules();
    return engine.calculate(request, rules);
}
~~~

~~~text
Caffeine L1 TTL 10 minutes.
Redis L2 TTL 1 hour.
Key contains only productId.
Real inputs include tenant, quantity, currency, rule set,
tax revision, rounding mode, feature flag, engine version.
~~~

### Incident 1 — Same productId, different problems

~~~text
Request A: product 42, quantity 1, tenant acme, VND.
Request B: product 42, quantity 100, tenant beta, USD.
Both keys = "42".
~~~

B can HIT A’s result. This is **wrong domain identity**; dropping TTL to 5 seconds cannot prevent wrong answers during those 5 seconds.

### Incident 2 — Rules change while keys do not

~~~text
10:00 Cache stores quote computed with rules v17.
10:02 Admin commits rules v18.
10:02 Invalidation event dropped at App B.
10:03 B receives request requiring current rules v18.
10:03 B HITs entry computed from v17 under the same key.
~~~

Even if keys are versioned v17/v18, if B resolves `currentRevision=v17` due to a lost event, B still picks the wrong key. You need both **key identity** and **current revision freshness**.

### Incident 3 — Nondeterministic solver

The engine uses unseeded random tie-breaking and global feature flags mutable mid-run. Two JVMs computing the same key from unlocked dependencies produce different outputs. `SET NX` only picks whoever writes first—**it does not make two outputs equivalent**.

### Redesign

1. Extract `QuotePreparer` to always enforce permissions and resolve rule snapshots per contract.
2. Use immutable `RulesSnapshot`s carrying authoritative revisions/fingerprints.
3. Canonicalize items properly by semantics, including tenant, currency, quantity, rounding, FX snapshot, engine, and schema version.
4. Derive keys from length/type-encoded canonical bytes + SHA-256 (or HMAC when needed), never bare `productId`.
5. `CachedQuoteCalculator` executes pure compute only, returning immutable results; never cache order creation.
6. Caffeine L1 for small hot results, shared Redis L2 with weighted capacity and retention bounds.
7. Include rules/engine versions in keys, verifying current revisions post-commit per contract.
8. Local single-flight, adding distributed coordination if duplicate CPU genuinely exceeds budgets.
9. Separate timeouts from no-solution; never cache failures as business outcomes.
10. Test two JVMs, cross-tenant isolation, canonicalization, commit races, Redis outages, and read-your-writes.

### Load estimation

Suppose 400 computes/s at 160 ms CPU each without caching:

\[
400\times0.160=64\ \text{CPU-seconds/second}
\]

Under a simple model that equals roughly **64 logical core-seconds per second** for the solver, excluding scheduling/overheads. With 70% reuse and one compute per miss:

\[
(1-0.70)\times400\times0.160
=19.2\ \text{CPU-seconds/second}
\]

Theoretical savings are around **44.8 CPU-seconds per second**, before subtracting canonicalization, Redis/network/GC, duplicate computes, and snapshot preparation—verify via real profiling/metrics. **CPU savings do not prove quotes are right**.

### Done criteria

- Equivalent inputs/snapshots/engines produce equivalent results; semantically distinct inputs never share keys.
- Tenants never receive one another’s private quotes.
- After v18 commits, requests needing v18 never use v17 even if App B missed Pub/Sub.
- Late v17 solvers publish only to v17 keys, never overwriting v18.
- CPU/QPS and Redis memory stay within budget; p95/p99 measured separately.
- Checkout quotes re-verify current prices/rules/stock prior to transaction rather than relying on cached previews.

## 42. Scenario Exercises and Guided Solutions

### Case A — Is the function truly deterministic?

`calculateQuote(items)` reads `Clock.now()`, fetches the “latest” FX rate, and reads feature flags from global config. May it be cached solely by `items`?

**Hint:** No. Effective timestamp, FX snapshot, and flag config are hidden inputs. Materialize them into explicit snapshots/arguments and put their versions/fingerprints in the key.

### Case B — Same inputs with side effects

`calculateAndReserve(items)` both calculates cost and deducts inventory. May `@Cacheable` wrap the whole method?

**Hint:** No. Hits will skip stock reservation. Separate pure calculation from transactionally controlled reservation.

### Case C — One product, two tenants

Tenants A and B both request product 42, yet have separate price lists. Is cache key `product:42` valid?

**Hint:** No. Tenant/rules/price snapshots alter outputs; differentiate keys and still enforce permissions.

### Case D — Delimiter collision

Keys are built via `a + ":" + b`. What keys do pairs `("x:y","z")` and `("x","y:z")` yield?

**Hint:** Both yield `x:y:z` despite different inputs. Use length/type encoding or an unambiguous canonical serializer before hashing.

### Case E — Multisets and order

Two requests carry identical items in opposite order. Must they share a key?

**Hint:** Only if business rules and the engine are order-independent. If first-item discounts or sequence rules matter, treat them as distinct.

### Case F — BigDecimal scale

The engine compares prices by numeric value; inputs pass `1.0` and `1.00`. Can they normalize to the same key? When not?

**Hint:** Yes if scale carries no semantic meaning. Never merge them if scale/precision alters outputs or rules.

### Case G — Rule revision change

Keys include `rules-v17`; admin commits v18. Must all cached v17 results be deleted immediately?

**Hint:** Not necessarily if v17 is immutable and historical queries exist; current requests must resolve v18. V17 entries can age out via TTL/eviction.

### Case H — Stale current pointer

Keys include full revisions, yet App B missed the `currentRevision` update event and keeps using v17. Do versioned keys protect requests needing v18?

**Hint:** No. You need source watermarks/`minRevision`, reconnect reconciliation, or authoritative current-revision lookup.

### Case I — Late-finishing old loader

App A computes on rules v17, Admin commits v18, B computes v18, and A finishes after B. When is A’s publish safe?

**Hint:** Only when A publishes under a key pinned to v17 and callers allow v17. Never write v17 outputs into unversioned shared keys or serve them to requests needing v18.

### Case J — Single-flight and Redis Cluster

`@Cacheable(sync=true)` coalesces misses inside JVM A. JVM B misses key K concurrently. Is cluster-wide single execution guaranteed?

**Hint:** No. Provider-level sync is not automatically a distributed leader. Measure duplicate computes; add coordination only if warranted.

### Case K — Redis `SET NX`

Two JVMs both start computing K, then both run `SET K value NX EX 300`. Does this avoid redundant CPU work?

**Hint:** No. `NX` at publish time only picks a winner; CPU work already happened. Coordination must precede compute and address leases/fencing.

### Case L — No solution vs. timed out?

A solver times out at 200 ms and returns null; the service caches “NO_SOLUTION” for 1 hour. What is wrong?

**Hint:** Timing out does not prove unsatisfiability. Separate `TimedOut`, `Unsatisfiable`, and `Found`.

### Case M — Cache hits skipping audits

A pricing engine also writes mandatory audit logs per preview. Cache hits skip the audit. How to fix?

**Hint:** Move auditing and authorization into orchestration outside the cache boundary; memoize only pure computation.

### Case N — Immutable records?

`record QuoteResult(List<QuoteLine> lines)` is cached. A caller reads `lines` and calls `clear()`. Does a Java record protect itself automatically?

**Hint:** No. Records are not deeply immutable; copy lists, keep elements immutable, or copy defensively.

### Case O — Cache cost math

A computation takes 180ms wall time, cache hit 2ms, miss lookup 2ms, write 3ms, hit probability 75%. Expected sequential cost?

**Hint:** `0.75×2 + 0.25×(2+180+3) = 47.75ms`; still verify real p99, CPU, RAM, and concurrency.

### Case P — One-off inputs

Each request sends 10,000 random items that almost never repeat, yielding 5MB outputs. Keep everything in Redis for 24 hours?

**Hint:** Likely very wasteful despite expensive compute. Estimate key cardinality, reuse probability, and output bytes; enforce admission/`maximumWeight`/retention caps.

### Case Q — Overwritten reference data

`rulesRevision="v17"` stays unchanged while an admin edits a rule row in place. Are keys carrying v17 still safe?

**Hint:** No. The revision is no longer an immutable identity. Enforce append-only revisions or trustworthy content fingerprints.

### Case R — Nondeterministic ML

Fixed model/weights, yet GPU inference is not bitwise-deterministic. Should you cache by input SHA-256 and treat every byte mismatch on recompute as a bug?

**Hint:** Define acceptable equivalence/tolerances and runtime/preprocessing versions. Never assume bitwise determinism blindly.

### Case S — Hashes hiding sensitive data?

Key is `SHA256(email)`. Are people able to list Redis keys unable to guess common emails?

**Hint:** No. Digests of predictable inputs fall to dictionary attacks. Apply HMAC/ACLs/encryption/tenant policies per threat model; never equate hashing with encryption.

### Case T — Summary report after INSERT

Report cached from rows [1,2,3]; INSERT row 4 changes the total. Is tracking versions of only the three existing rows enough?

**Hint:** No. Query membership changed; use snapshot/group generations, query fingerprints, or dependency tracking covering INSERT/DELETE.

### Case U — HTTP responses for computations

A GET endpoint serves a user-specific quote from Redis with `Cache-Control: public, max-age=600`. Risks?

**Hint:** Browsers/CDNs may share private data across scopes or keep serving stale quotes after rules change. Enforce auth, `private`/`no-store`, or proper HTTP policies; valid Redis caching never implies public HTTP caching is safe.

### Case V — Golden tests and cache correctness

Two JVMs derive identical SHA-256 keys yet produce different results. Is this purely a serializer bug?

**Hint:** No. Look for hidden dependencies, nondeterministic solvers, differing rule snapshots under the same revision, or serializers. Inspect canonical bytes, engine/version, source inputs, and correctness predicates, isolating the cache region if needed.

## 43. Production Design and Implementation Checklist

### Identifying genuinely cacheable computations

- [ ] Defined **pure/deterministic computation boundary**, excluding transactions, audits, payments, and stock reservations.
- [ ] Enumerated **every input affecting outputs**: request fields, tenant, market, rules, prices, FX, time, locale, rounding, feature flags, engine/model version.
- [ ] Ambient state (`Clock.now()`, default timezone, mutable globals, external APIs) passed as explicit inputs/snapshots or excluded from caching.
- [ ] Chosen correctness predicate: byte-identical, exact numeric, tolerance, or semantic equivalence.
- [ ] Approximate or time-bounded solvers define explicit completeness/seed/budget semantics.
- [ ] Mandatory per-request authorization and source/version checks still run **on every request**.
- [ ] Contract-bounded previews separated from transactional decisions requiring fresh source verification.

### Input canonicalization and cache keys

- [ ] Domain clarifies whether inputs are **sets, multisets, ordered sequences, or maps** before sorting/deduping.
- [ ] Canonicalization rules exist for numbers, money, scale, rounding, currency, units, Unicode, and timezones.
- [ ] Raw string concatenation avoids delimiter collisions via type/length prefixes or canonical serializers.
- [ ] Keys include engine semantics version, rules snapshot identity, and result schema/canonical protocol version.
- [ ] Content fingerprints/revisions are generated and verified by the server/authoritative source.
- [ ] Never trust client-supplied `cacheKey`/`rulesRevision` as proof of current source state.
- [ ] Rule snapshot IDs are genuinely immutable; otherwise use content digests or strict update controls.
- [ ] Golden tests prove canonical bytes match across supported JVMs/releases.
- [ ] Tests verify semantically equal inputs produce equal keys and distinct inputs produce distinct keys.
- [ ] Input size/cardinality bounded so giant requests cannot exhaust hashing CPU.
- [ ] Hash/HMAC/namespaces and ACLs align with privacy threat models; digests are never treated as encryption.

### Source data and freshness

- [ ] Preparers materialize **consistent immutable snapshots** before computing.
- [ ] Dependency graphs/query memberships cover INSERTs, DELETEs, and derived aggregates.
- [ ] “Current revision” resolution follows consistency contracts without blind reliance on Pub/Sub.
- [ ] Requests specifying `minRevision`/read-your-writes never receive older commit versions.
- [ ] Versioned immutable keys cannot be overwritten by v17 loaders publishing v18 outputs.
- [ ] Rule set/current pointer updates emit post-commit events with proper reconciliation/fallbacks.
- [ ] Outbox/CDC considered when dropped events break contracts.
- [ ] TTLs sized for retention/cost and bounded freshness for mutable sources—never to patch missing key dependencies.
- [ ] Source snapshot ages/hard deadlines are never reset when promoting L2→L1.
- [ ] Never promise Caffeine/Redis TTLs guarantee entries remain stored until expiry; early eviction can happen.

### Results, errors, and concurrency

- [ ] Cached results are immutable via defensive/deep copying or immutable serialization.
- [ ] `SUCCESS` and `UNSATISFIABLE` kept distinct from `TIMEOUT`/`CANCELLED`/`ERROR`.
- [ ] Redis get/put failures are never turned into wrong business outcomes, especially `NO_SOLUTION`.
- [ ] Timeouts, retry budgets, cancellation, executors, and circuit breakers are bounded.
- [ ] Local in-flight single-flight verified per key without mistaking it for distributed exactly-once.
- [ ] Any distributed leases use owner tokens, expiry, bounded waits, fencing, and failover tests.
- [ ] Same-key divergence treated as an alertable bug rather than hidden behind `SET NX`.
- [ ] Engine outputs and rule snapshots remain compact/serializable with explicit schema versions.
- [ ] Admission, `maximumSize`/`maximumWeight`, TTL, and Redis `maxmemory` align with cost budgets.
- [ ] Key namespace cleanup and rolling-deploy memory multipliers planned.

### Spring, Redis, Caffeine, and security

- [ ] `@EnableCaching`, `CacheManager`, Spring bean proxies, and SpEL keys tested inside real application contexts.
- [ ] `this.cachedMethod()` never bypasses `@Cacheable`, `@CacheEvict`, or transaction advice.
- [ ] Orchestration/authorization separated cleanly from pure `CachedQuoteCalculator`.
- [ ] `CompositeCacheManager` not mistaken for an L1→L2 pipeline.
- [ ] Per-JVM Caffeine L1 and shared Redis L2 align on serializers, tenants, and version identities.
- [ ] User/tenant authorization runs before cache hits, preventing cross-tenant leaks.
- [ ] Sensitive raw inputs/keys never logged, and high-cardinality digests never used as metric labels.
- [ ] Private HTTP results are never opened to public caching just because backend Redis caches them.

### Verification and operations

- [ ] Unit/property tests cover canonicalizers, hidden dependencies, rounding, and input limits.
- [ ] Golden tests verify deterministic engines over frozen snapshots with zero external calls.
- [ ] Integration tests exercise real Spring proxies, local L1, Redis L2, and two independent JVMs.
- [ ] Barrier tests cover mid-compute rule commits, stale repopulation, retries/cancellation, and Redis outages.
- [ ] Metrics track L1/L2 hit rates, engine executions, CPU-seconds saved, serialized bytes, and key cardinality.
- [ ] Metrics track p95/p99, queue depth, GC/heap, Redis memory/network, and source version resolution lag.
- [ ] Metrics/alerts catch non-equivalent outputs computed under the same canonical key.
- [ ] Controlled canary recomputation detects divergence without erasing cache benefits.
- [ ] Runbooks cover engine/rule version rollbacks, namespace isolation, and Redis outages.
- [ ] Never run `FLUSHALL` or mass evictions in production as troubleshooting.

## 44. Summary

**Caching expensive computations with deterministic inputs** is business-level memoization: instead of repeating costly calculations, the system recognizes **the exact same problem** via normalized inputs, snapshots, and versions, then reuses a stored output. Savings can be huge when repetition is high and compute is CPU-heavy, yet a **key missing tenant, rule revision, currency, or engine version** turns caching from an accelerator into a source of wrong data.

Safe design starts by **separating pure computation from authorization, volatile reference reads, and side effects**. Materialize immutable snapshots, canonicalize according to **domain semantics** rather than blindly sorting JSON, build cache keys with protocol/version/dependency fingerprints, and store **immutable results** with explicit schemas. When rules change, newly versioned keys can coexist safely alongside historical results; still, requests requiring **current revisions** must verify source watermarks rather than relying on cache hits alone.

Caffeine L1 cuts network latency; Redis L2 shares outputs across JVMs; Spring Cache offers a clean abstraction when calls **go through proxies**. None of them eliminates **stampedes, late stale publishes, Redis eviction, timeouts mistaken for no-solution, cache poisoning, or dropped invalidations**. Tune coordination, TTLs, admission, and capacity against real costs, and validate with **unit/property/golden tests, multi-JVM race tests, and CPU/latency metrics**.

**Final principle:** cache only when you can clearly explain *“which two calls represent the same problem, why the output may be reused, and when it must stop being reused”*. When those answers are explicit and tested, caching cuts latency and source load while preserving freshness, capacity, and correctness.
