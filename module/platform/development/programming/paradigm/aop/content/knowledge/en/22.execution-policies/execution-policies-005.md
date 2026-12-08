# Designing Cache Keys Matching Context and Data in AOP

## 1. The problem: results match only when the conditions producing them match

Caching returns an already-computed result instead of repeating an expensive calculation or query. Using Aspect-Oriented Programming (AOP), an *around advice* can intercept a method call, look up a stored value, return immediately on a cache hit, or invoke the target method and store the result on a cache miss.

The hard part is not the cache lookup itself, but answering: **which two calls are allowed to share the same result?** With a poorly designed key, a cache can return stale data, the wrong version, another user's data, or even leak data across different access scopes.

Consider a price quote computation:

- Same product code and currency, same price list, same tenant and customer tier: may share the result.
- Same product code but different tenant: may use a different price list or tenant-specific data.
- Same tenant but different price-view permissions or customer tier: results may differ.
- Same inputs but updated policy or price-list version: old and new data must be distinguished.
- Product code strings differing in whitespace or letter case: may be treated as one value only if **business rules** confirm equivalence.

Therefore, a correct cache key must represent **every factor capable of influencing the result**, according to the cached call's contract.

## 2. AOP concepts involved

- **Join point:** an execution point the AOP mechanism can observe or intercept; in this lesson, the boundary of invoking a cacheable method.
- **Pointcut:** a rule selecting join points eligible for the caching policy.
- **Advice:** logic running around the call, checking cache, calling the original method on a miss, and storing the result.
- **Aspect:** a bundle of pointcuts and advices serving a single cross-cutting policy.
- **Weaving/interception:** how the aspect is bound into the program; depending on the mechanism, some internal calls or execution points might bypass advice.

Caching is an **execution policy**: it changes whether a result must be recomputed, but in principle must never change the meaning of the result the caller is authorized to receive.

A basic synchronous *around advice* flow:

~~~text
caller -> matching pointcut -> cache advice
                                 |
                      build key from context
                      and normalized inputs
                                 |
                           cache lookup
                            /        \
                         HIT          MISS
                          |             |
                   return value      proceed()
                                        |
                                  succeeded?
                                   /      \
                                 yes       no
                                  |         |
                             store cache  propagate error
                                  |
                             return result
~~~

This is a conceptual diagram, not a claim that every method or every value should be cached. Caching errors, empty/null results, cancellations, or external-system responses requires explicit policies.

## 3. Key model: what does it depend on?

Suppose the logical method is:

~~~text
quote(context, productCode, currency) -> price
~~~

A result may depend on:

| Component | How can it affect the result? | How to include in key |
| --- | --- | --- |
| Operation identity | Two methods can take identical arguments yet return different data types | Fixed namespace/operation, e.g., `quote:v1` |
| Tenant or data region | Same product ID in different data partitions | Stable Tenant ID read from trusted context |
| Permission or price tier | Regular buyers and VIPs see different prices | Policy-computed tier/role or permission fingerprint |
| Business inputs | SKU, quantity, currency, filters, pagination | Canonical normalized form of **all** relevant arguments |
| Data version | Price list, snapshot, or config changed | Trusted version/revision, or invalidation on change |
| Locale/time zone | Display strings, calendars, and date boundaries may differ | Locale/zone whenever they actually affect the result |
| Feature flag or algorithm | Same data, different code branch/algorithm | Policy version, flag, or new namespace |
| Visibility scope | Dataset filtered by account | Access scope or account, when caching authorized views |

Do not put **every available piece of information** into the key: that lowers cache hit rates without increasing correctness. Conversely, omitting a factor that affects the result is a serious bug.

A correctness check:

> If two calls produce the same key K, is the shared result valid for **both calls** under the business contract and access security?

Written as an invariant:

~~~text
key(a) == key(b)
    => reusableResult(a, b) == true
~~~

The converse is not required: two calls with different keys may still happen to return equal values; they simply are not forced to share a cache entry. Never equate “equal output values” with “permitted to share a cache entry”.

## 4. Separating business context, input data, and runtime execution state

### 4.1. Context that affects the result

Context may lie outside the method's parameter list: current tenant, role/permissions, region, price-list version, locale, time zone, or pricing configuration. Advice can only see what reaches the join point or is supplied through an explicitly designed context mechanism.

For instance, a method accepts only a product code yet internally reads the current request's tenant and price tier. If advice builds the key solely from product code, requests from two tenants collide on the same cache entry even though they should receive different outputs.

**Preferred solution:** model result-affecting factors as an explicit named immutable context passed to the computation; if implicit context is used, build an extractor with a clear contract and thorough tests. Data like tenant ID or authorization scopes must originate from a trusted system source, never blindly trusting self-declared client values.

### 4.2. Context that does not affect the result

Request IDs, trace IDs, log timestamps, thread names, or arbitrary IPs aid observability and correlation, yet do not determine the output of a pure calculation. Putting them in the key gives every call a different key, rendering the cache nearly useless.

Exceptions occur when *the business contract itself* uses such a factor. For instance, ticket pricing genuinely depends on booking time, or geolocation policy uses a trusted normalized IP; model that explicitly as a business input or meaningful timestamp rather than arbitrarily calling `System.currentTimeMillis()`.

### 4.3. Data normalization must match domain semantics

Strings `" pen "` and `"PEN"` might identify the same SKU if the domain confirms trimming whitespace and case-insensitivity. However, case-sensitive codes, cryptographic tokens, user IDs, or file paths may forbid that.

Principles:

1. Identify domain-valid transformations before building keys.
2. Normalize **once** at the input boundary, using the exact same canonical form for both key construction and computation.
3. Use `Locale.ROOT` when normalizing language-independent technical codes; handle user-facing text according to contract locale.
4. Distinguish `null`, empty strings, and missing values if they carry distinct meanings.
5. For decimals, dates, time zones, enums, and lists, specify exact representations and equivalence rules.

Never normalize only the key while still forwarding un-normalized arguments with different meanings into the method: that gives two calls the same key yet different actual results.

## 5. Safe key representation

### 5.1. Immutable structured keys

A key is a **typed immutable tuple**, containing namespace/schema version, tenant, scope, data version, and normalized parameters. In Java, a `record` works well for illustration because it synthesizes component-wise `equals()` and `hashCode()`.

~~~text
CacheKey(
  schemaVersion = 1,
  operation = "quote",
  tenantId = "ACME",
  priceTier = "VIP",
  priceListVersion = 7,
  sku = "PEN",
  currency = "VND"
)
~~~

This avoids manual string concatenation where `"AC" + "ME"` and `"A" + "CME"` collide into the same string. When converting tuples into string keys for external stores, use length/type-prefixed encoding or versioned canonical serialization.

### 5.2. Avoid keys based on `toString()` or naive hashes

- **`Object.toString()`:** has no stable representation contract across classes; may include memory addresses/identity or internal state.
- **`Object.hashCode()`:** is not unique; hash collisions occur, and a hash does not partition data meaningfully.
- **Unescaped string concatenation:** creates collisions between distinct tuples, especially when values contain delimiters.
- **Non-canonical serialization:** map property order, number formatting, and time zones can produce multiple keys for one logical input or conflate distinct inputs.
- **Mutable values:** objects/collections mutated after insertion as keys break `equals`/`hashCode` and corrupt lookups.

If keys are canonical bytes or strings, include a schema version. Cryptographic hashes can shorten long keys, yet hashes still have collision probability, cannot fix missing key components, and must not be relied upon to conceal sensitive data.

### 5.3. Lists, sets, and maps

Keys built from collections need to know **whether order matters**. For ordered priority lists, preserve order; for unordered filter tag sets, sort canonically per domain rules before serializing. Distinguish duplicates, `null`s, and data types that share string forms. For maps, define canonical key ordering and encoding for both keys and values; never rely on incidental iteration order of mutable structures.

## 6. Standalone Java 17 example: context- and data-accurate keys

This program uses a decorator to illustrate *around advice* behavior. In real AOP systems, pointcuts and weaving attach the same logic around a method; here, explicit wrapping lets the program run without an AOP library. **Key correctness policy** is the lesson focus, not framework syntax.

Pricing depends on tenant, price tier, price-list version, SKU, and currency. The request normalizes SKU/currency upon construction; the key is an immutable record. A counter on the underlying service separates client call counts from actual computation counts.

Create file **ContextCacheDemo.java**:

~~~java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;

public class ContextCacheDemo {
    record QuoteContext(String tenantId, String priceTier, int catalogVersion) {
        QuoteContext {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(priceTier);
            if (tenantId.isBlank()
                    || !(priceTier.equals("REGULAR") || priceTier.equals("VIP"))
                    || catalogVersion < 0) {
                throw new IllegalArgumentException("invalid context");
            }
        }
    }

    record QuoteRequest(String sku, String currency) {
        QuoteRequest {
            Objects.requireNonNull(sku);
            Objects.requireNonNull(currency);
            sku = sku.strip().toUpperCase(Locale.ROOT);
            currency = currency.strip().toUpperCase(Locale.ROOT);
            if (sku.isEmpty()
                    || !(currency.equals("VND") || currency.equals("USD"))) {
                throw new IllegalArgumentException("invalid request");
            }
        }
    }

    record CacheKey(
            int schemaVersion,
            String tenantId,
            String priceTier,
            int catalogVersion,
            String sku,
            String currency) {}

    interface QuoteService {
        int quote(QuoteContext context, QuoteRequest request);
    }

    static final class DomainQuoteService implements QuoteService {
        final AtomicInteger computations = new AtomicInteger();

        @Override
        public int quote(QuoteContext context, QuoteRequest request) {
            computations.incrementAndGet();
            int base = switch (request.sku()) {
                case "PEN" -> 100;
                case "BOOK" -> 200;
                default -> throw new IllegalArgumentException("unknown sku");
            };
            int tenantAdd = context.tenantId().equals("ACME") ? 0 : 500;
            int tierDiscount = context.priceTier().equals("VIP") ? 20 : 0;
            int amount = base + tenantAdd - tierDiscount
                    + context.catalogVersion();
            return request.currency().equals("VND") ? amount : amount / 20;
        }
    }

    // Decorator illustrating an around advice.
    static final class CachingAspect implements QuoteService {
        private final QuoteService target;
        private final ConcurrentHashMap<CacheKey, Integer> cache =
                new ConcurrentHashMap<>();

        CachingAspect(QuoteService target) {
            this.target = target;
        }

        @Override
        public int quote(QuoteContext context, QuoteRequest request) {
            CacheKey key = new CacheKey(
                    1, context.tenantId(), context.priceTier(),
                    context.catalogVersion(),
                    request.sku(), request.currency()
            );
            return cache.computeIfAbsent(
                    key, ignored -> target.quote(context, request));
        }
    }

    public static void main(String[] args) {
        DomainQuoteService origin = new DomainQuoteService();
        QuoteService service = new CachingAspect(origin);

        QuoteContext regular = new QuoteContext("ACME", "REGULAR", 1);
        System.out.println("first="
                + service.quote(regular, new QuoteRequest(" pen ", "vnd")));
        System.out.println("same="
                + service.quote(regular, new QuoteRequest("PEN", "VND")));
        System.out.println("vip="
                + service.quote(new QuoteContext("ACME", "VIP", 1),
                        new QuoteRequest("PEN", "VND")));
        System.out.println("tenant="
                + service.quote(new QuoteContext("BETA", "REGULAR", 1),
                        new QuoteRequest("PEN", "VND")));
        System.out.println("version="
                + service.quote(new QuoteContext("ACME", "REGULAR", 2),
                        new QuoteRequest("PEN", "VND")));
        System.out.println("computations=" + origin.computations.get());
    }
}
~~~

Compile and run with JDK 17 or newer:

~~~bash
javac --release 17 ContextCacheDemo.java
java ContextCacheDemo
~~~

Deterministic stdout output:

~~~text
first=101
same=101
vip=81
tenant=601
version=102
computations=4
~~~

**Call-by-call interpretation:**

1. First call with tenant `ACME`, `REGULAR`, `catalogVersion=1`, and SKU `" pen "` normalized to `"PEN"`: cache miss, computes `100 + 0 + 0 + 1 = 101`.
2. Second call produces the same key after normalization: cache hit, returns `101` without recomputing.
3. Same SKU with `priceTier=VIP`: different key, price `100 − 20 + 1 = 81`.
4. Same SKU and `REGULAR` tier with `tenant=BETA`: different key, price `100 + 500 + 1 = 601`.
5. Same tenant and `REGULAR` tier with `catalogVersion=2`: different key, result `102`.
6. Five calls passed through the wrapper, yet only **four executions** of the underlying pricing method occurred.

This is a hypothetical pricing example illustrating dependencies, not commercial pricing rules. `catalogVersion` must be managed by a trusted data source; `priceTier` must likewise be verified or derived from server-side permissions/pricing groups. Never let users supply arbitrary context and treat it as proof of authorization.

### Why use `ConcurrentHashMap.computeIfAbsent()`?

For the same key, `computeIfAbsent()` keeps lookup and entry creation consistent within a `ConcurrentHashMap`. The mapping function may execute while internal locks/contention paths are held, so it should be short, avoid mutating the same map, and avoid recursively re-entering the same key. The example performs pure CPU arithmetic; for slow or network-bound work, use dedicated per-key *single-flight* loading, timeouts, and failure policies.

Exceptions thrown from the computation in this example **are not stored** as cached values; `ConcurrentHashMap` also forbids `null` cache values. If the contract needs caching nulls, not-found results, or errors, use an explicit wrapper representation and distinct TTLs per case. The example uses an unbounded in-memory map without TTL or invalidation: those are vital requirements for production operation.

## 7. Selecting AOP application points and cache contracts

AOP lets you apply one policy across many methods, but the pointcut must be narrow enough to select only operations safe for result reuse. Before attaching advice, check:

1. **Repeatability:** is returning the same result for the same key within its validity window permitted?
2. **No mandatory repeated side effects:** does skipping execution on a cache hit lose DB writes, mandatory audits, message publishing, or state updates?
3. **Failure contract:** should exceptions, timeouts, cancellations, and nulls be cached?
4. **Data lifecycle:** when do records change and by what mechanism are they invalidated?
5. **Observation limits:** does the weaving/proxy mechanism apply to every intended call path?
6. **Context trustworthiness:** where do tenant, permissions, and version come from, and are they stable throughout the call?

An *around advice* must preserve return types, exceptions, and synchronous/asynchronous semantics. It must never invoke the target multiple times merely due to cache checking, unless the policy explicitly specifies retries. Never access cache using keys built from `toString()` of all arguments or unvalidated raw argument strings.

For **methods returning `Future`/`CompletionStage`**, caching the `Future` object itself is not automatically equivalent to caching the **completed result**. A `Future` carries state, cancellation, timeouts, and shared semantics; one caller cancelling a shared handle may affect other callers. Caching async operations requires designing how in-flight work is shared, how results, errors, cancellations, and post-completion TTLs are distributed. Never call `get()`/`join()` inside advice solely to turn an async result into a synchronous cache value.

For functions returning `Stream`, `Iterator`, `InputStream`, or mutable entities, consider whether the data can be consumed only once or mutated by a caller after caching. You may need to store an immutable snapshot or copy on cache read/write; never assume an object is safe to share freely.

## 8. Validity, TTL, invalidation, and versioning

Keys describe equivalence between two calls, while **cache lifecycle** determines whether a stored result is still valid when retrieved. The two complement rather than replace each other.

### 8.1. Time-to-live (TTL)

TTL bounds how long an entry may be served or considered valid per policy; it caps staleness rather than guaranteeing immediate freshness when source data changes. For financial data, access rights, or fast-moving inventory, long TTLs may be unacceptable.

Specify whether TTL is measured from load completion, from write time, or extended on read. A high cache hit rate serving wrong data is not success.

### 8.2. Invalidation on data changes

When source data changes, delete dependent keys, clear groups, or increment a revision/version and switch to new keys. For example, putting `catalogVersion` in the key ensures price-list v2 never reuses v1 entries. However, old entries still occupy memory: eviction policies, capacity limits, or version-based cleanup are required.

With local caches across multiple processes, invalidation must propagate appropriately. A process missing an invalidation event may continue serving stale entries; the system must define what level of consistency is acceptable.

### 8.3. Algorithm and key-format versioning

When changing calculation formulas while keeping method names and parameters intact, old cache entries become invalid even if underlying data has not changed. Change **`schemaVersion`/`algorithmVersion`** or namespace to isolate the new algorithm's results. That is why the example includes `schemaVersion=1` in `CacheKey`.

**Never** keep a version frozen forever without a process for bumping it when key semantics change; equally, never use current time as the version on every call, as that defeats caching.

## 9. Security and cache partitioning

The cache key is also a boundary preventing unauthorized callers from seeing each other's data. If results are filtered by permissions, shared keys must reflect the **permission scope of the result**, not merely visible parameters.

Common options:

- **Public data, identical for everyone:** shared cache keyed by parameters and version can work.
- **Tenant-scoped data:** keys or namespaces must partition by tenant; cache access must still go through authorization checks.
- **Role/tier-scoped data:** use a stable scope/role/entitlement version if everyone in that group is authorized to share the same result.
- **Personalized data:** include user/account identity in the key, or skip shared caching if risk is too high.

Crucially: **a cache key is not an authorization mechanism**. Authorization checks must run per policy at required boundaries; a cache hit must never become a bypass around authorization. Never put login tokens, passwords, session cookies, secret keys, or raw sensitive data into keys, especially if keys are sent to a distributed cache and logged. When a permission fingerprint is needed, design it to be stable, non-leaking, and reactive to permission changes.

If accessible data changes when permissions are revoked, keeping stale entries after revocation must not leak data via cache hits. Independent TTL/invalidation and authorization checks are needed per security requirements.

## 10. Concurrency and traffic spikes

When multiple threads miss on the same key concurrently, if every thread runs the computation, the system suffers a **cache stampede**. In AOP, broadly applied advice can amplify this when many join points simultaneously cache an operation.

Techniques as required:

- **Per-key single-flight:** multiple callers await one shared load; requires timeouts, cancellation handling, and bounded lock holding.
- **TTL with jitter:** reduces simultaneous expiration of many entries.
- **Memory/eviction limits:** prevents unbounded key growth from high-cardinality inputs.
- **Stale-while-revalidate:** serves acceptably stale data while refreshing in the background, **only when the domain tolerates stale reads**.
- **Negative caching:** caches not-found results briefly when appropriate, taking care not to turn transient infrastructure failures into prolonged “no data” responses.

With distributed caches, atomicity inside a single JVM's `ConcurrentHashMap` **does not** equal cross-machine single-flight. Choose synchronization/reload mechanisms at actual deployment scale. A distributed lock also does not make a bad key valid; the key must still accurately capture input conditions.

## 11. Measuring and verifying AOP caching policies

Observability aspects can track cache hits, misses, lookup latency, origin computation latency, cache load failure rates, and evictions. Metric names should distinguish clearly:

~~~text
cache.lookup{operation="quote",result="hit"}
cache.lookup{operation="quote",result="miss"}
cache.load.duration{operation="quote"}
cache.load.failure{operation="quote"}
~~~

These are illustrative metric labels. Avoid putting SKU, tenant ID, request ID, or full cache keys into metric series labels when cardinality is high; keep those in access-controlled diagnostic logs when genuinely needed. High cache hit rates can coexist with wrong results if keys miss context, so test correctness alongside performance.

### Essential test cases

| Case | Expected outcome |
| --- | --- |
| Same tenant, scope, version, and normalized inputs | Shared entry; accurate value |
| Different tenant | Results not shared when tenant affects data |
| Different permission/price tier | Different keys generated when tier affects result |
| Different meaningful currency/locale/timezone | Different keys generated or data matches contract |
| Different data/algorithm version | Old version's entry not reused |
| Two visually similar inputs distinct in domain | Not mistakenly merged by normalization |
| Null, empty, or delimiter-containing inputs | No key collisions, or cleanly rejected |
| Exception during compute | Error propagated accurately; error cached only if policy specifies |
| Multiple threads, same key | No data race; computation count follows policy |
| Revoked permissions | Cache hit does not bypass authorization checks |
| Source data updated | Invalidation or versioning takes effect |
| Result holds mutable state | One caller cannot mutate another caller's result |

A strong test suite should include at least one case proving **an omitted key component produces wrong data**, then verifying the fix. For instance, removing tenant from `CacheKey` could let `BETA` receive `101` from `ACME` instead of `601` if other fields match and `ACME` calls first.

## 12. Checklist for designing a correct cache aspect

Before enabling caching for a pointcut:

1. Clearly identify the cached operation, inputs, outputs, and potential side effects.
2. List every dependency affecting output: parameters, tenant, permissions, locale, version, configuration state, and source data.
3. Separate dependencies belonging in the key from those handled by invalidation or TTL.
4. Normalize data according to **domain semantics**, ensuring computation uses the exact same canonical form.
5. Design an immutable typed key or canonical serialization with a schema version; avoid ambiguous string concatenation.
6. Specify caching behavior for `null`, exceptions, timeouts, negative results, `Future`s, and mutable values.
7. Ensure cache hits do not bypass authorization and do not drop mandatory side effects.
8. Configure eviction, capacity bounds, TTL, and invalidation policies matching consistency requirements.
9. Test tenant/permission partitioning, version bumps, concurrency, and equivalent/distinct inputs.
10. Measure hits/misses and latency with low-cardinality labels while verifying correctness via business tests.

**Concluding principle:** AOP is a convenient place to implement a **cross-cutting caching mechanism**, yet cache keys must derive from the **data contract and business context** of the computation. Two calls should share an entry only when callers are authorized to view the same result and that data remains valid. Proper keys, proper expiration policies, and proper authorization boundaries are three conditions that must go together.