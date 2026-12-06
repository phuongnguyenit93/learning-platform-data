# Proxy Limitations, Self-Invocation, and Internal Calls

> **Chapter:** Spring Cache  
> **Module:** DATA_CACHING

A Spring Boot application has a `@Cacheable` method to read products from the database. When the controller calls it through the Spring-managed bean, the first call queries the source and subsequent calls return from the cache. Yet in another flow, a developer writes `this.getProduct(id)` inside the same service. Even though the call looks identical, the database keeps getting queried continuously and cache metrics record zero hits. Next, they add `@CacheEvict` to an internal method to clear the cache after writes, yet that method also fails to run the interceptor: users continue seeing stale data.

This is a key limitation of **proxy-based Spring AOP**. Annotations like `@Cacheable` do not transform a Java method body into a cache command. Spring places caching logic inside **an advice/interceptor at the boundary of calls passing through a proxy**. Internal calls via `this`, method references bound to `this`, or calls bypassing the Spring bean proxy skip that advice.

This lesson belongs to **DATA_CACHING**, the module on designing caches to cut latency and source load while controlling correctness, freshness, and capacity; practicing cache keys, TTL, eviction, invalidation, stampede prevention, and distributed caching with **Caffeine, Redis, and Spring Cache**. Within the **Spring Cache** chapter, the goal is knowing *when annotations actually execute*, recognizing self-invocation bugs, and choosing suitable service structures, tests, and monitoring.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain how Spring Cache operates via **Spring AOP proxies**, rather than the JVM directly executing annotations inside the method.
2. Trace **caller → proxy → `CacheInterceptor` → target method** and contrast it with `this.method()`.
3. Distinguish JDK dynamic proxies and class-based proxies (CGLIB) along with limits on interfaces, `final`/`private` methods, and objects created outside Spring.
4. Identify the impact of self-invocation on `@Cacheable`, `@CachePut`, and `@CacheEvict`, especially stale data after writes.
5. Refactor services using **bean delegation/command-query separation** instead of unnecessary proxy-lookup workarounds.
6. Understand interactions of `@Cacheable` with `@Transactional`, `@Async`, and `@Retryable`, paying attention to advice ordering.
7. Test genuinely through a Spring context to distinguish working caches, bypassed caches, and key/TTL/provider failures.
8. Combine versions, transaction boundaries, tenant keys, Caffeine L1/Redis L2, and metrics to ensure correctness.

## 2. Which components make up Spring Cache?

A minimal configuration:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager("productDetails");
    }
}
~~~

`@EnableCaching` activates caching annotation processing under the active Spring configuration. `CacheManager` supplies named caches; this example uses `ConcurrentMapCacheManager` for illustration, not as a production setup for TTL or capacity. With Caffeine or Redis, `CacheManager` and TTL/serialization properties are configured on the respective provider.

Call flow when everything works:

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant P as Spring AOP proxy
    participant I as CacheInterceptor
    participant K as CacheManager / Cache
    participant T as ProductService target
    participant D as Database
    C->>P: getProduct(tenant,id)
    P->>I: Intercept call
    I->>K: cache get(key)
    alt Cache hit
        K-->>I: cached value
        I-->>C: return value, target skipped
    else Cache miss
        K-->>I: MISS
        I->>T: invoke getProduct
        T->>D: repository.load
        D-->>T: ProductDto
        T-->>I: ProductDto
        I->>K: cache put(key,value)
        I-->>C: ProductDto
    end
~~~

The proxy intercepts calls and applies advice. **The target method itself is unaware of caching**; if the proxy is bypassed, it executes as a plain Java method.

## 3. `CacheInterceptor` does not wrap every Java call

Suppose a Spring-managed service:

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto getProduct(String tenantId, long id) {
        return repository.load(tenantId, id);
    }
}
~~~

When another Spring bean injects `ProductService` and calls `getProduct(...)`, the call **normally passes through the proxy** and the interceptor handles caching. Yet when another method inside `ProductService` calls `getProduct` via `this`, it normally **bypasses the proxy**.

~~~text
Controller
   |
   v
Spring proxy(ProductService)
   |
   +--> CacheInterceptor --> target.getProduct() --> DB    [cached]

ProductService target:
   anotherMethod()
       |
       +--> this.getProduct() --> DB                        [skips cache advice]
~~~

A Spring AOP proxy is a **technical boundary between external callers and the target object**, not a mechanism rewriting every intra-class method call. This is foundational to understanding self-invocation.

## 4. Self-invocation: the most common bug

~~~java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
    public ProductDto getProduct(String tenantId, long productId) {
        return repository.load(tenantId, productId);
    }

    public ProductDto findForDisplay(String tenantId, long productId) {
        // Self-invocation: called on THIS, not the Spring proxy.
        return this.getProduct(tenantId, productId);
    }
}
~~~

In standard **proxy mode** caching:

~~~text
Controller -> productService.getProduct(...)  -> intercepted.
Controller -> productService.findForDisplay(...)
              -> target.findForDisplay()
              -> this.getProduct(...)         -> NOT intercepted.
~~~

Thus two calls to `findForDisplay` generate **two repository loads** even though `getProduct` carries `@Cacheable`. Only when another controller calls `getProduct` directly through the proxy does that external path cache results.

### Two common misconceptions

**Misconception 1:** "The class already has `@Cacheable`, so calling that method from anywhere caches it."

No. In proxy mode, what matters is **whether the call crosses the interceptor**.

**Misconception 2:** "The method is invoked from a public method, so Spring will automatically notice the callee's annotation."

No. The proxy intercepts the call entering the method invoked **on the proxy**. Once inside the target executing internal `this` calls, new calls do not jump back out through the proxy.

## 5. Not just the word `this`: internal calls take many forms

All forms below produce the same bypass:

~~~java
public ProductDto display(String tenant, long id) {
    return getProduct(tenant, id); // implicit this.
}

public List<ProductDto> displayMany(String tenant, List<Long> ids) {
    return ids.stream()
        .map(id -> this.getProduct(tenant, id)) // this inside lambda.
        .toList();
}

public Supplier<ProductDto> lazyRead(String tenant, long id) {
    return () -> this.getProduct(tenant, id); // captures target.
}

public ProductDto readViaMethodReference(String tenant, long id) {
    LongFunction<ProductDto> load = productId -> getProduct(tenant, productId);
    return load.apply(id);
}
~~~

When a method/lambda is constructed inside the target and invokes a method on **the target itself**, no cache advice runs even if execution happens later or on another thread.

Calling through another proxied bean behaves differently:

~~~java
public ProductDto findForDisplay(String tenant, long id) {
    return cachedProductReader.getProduct(tenant, id);
}
~~~

Here `cachedProductReader` must genuinely be an injected **Spring-managed proxied bean**, not a `new`-created instance. Do not simply rename `this` to `delegate` while still pointing to an unproxied target.

## 6. What can bypassing `@Cacheable` cause?

| Situation | Consequence of bypassing advice |
| --- | --- |
| Expensive DB query method | Every internal call hits the source despite expecting hits |
| Slow Redis L2 and many JVMs | Concurrent same-key requests flood Redis/DB |
| `@Cacheable(sync = true)` | Provider load coalescing does not apply on bypassed calls |
| Cache key has tenant/permissions | Lookup/key logic skipped there; query path must still enforce access |
| Cached value has TTL | Cache unread, so TTL does not govern that internal call |
| Cache metrics | Hits/misses fail to reflect all target invocations |
| Mock tests calling methods directly | Can miss differences between proxied and internal calls |

Sometimes bypassing caching merely makes the system **slower** without wrong results. By contrast, bypassing `@CacheEvict` or `@CachePut` causes **stale data**, which is far worse.

## 7. `@CacheEvict` under self-invocation: freshness failure

~~~java
@Service
public class ProductService {
    @CacheEvict(cacheNames = "productDetails",
                key = "#p0 + ':' + #p1")
    public void invalidateProduct(String tenant, long id) {
        // Used strictly to illustrate an annotated method.
    }

    public void changePrice(String tenant, long id, long price) {
        repository.updatePrice(tenant, id, price);
        this.invalidateProduct(tenant, id); // DOES NOT cross cache advice.
    }
}
~~~

`this.invalidateProduct(...)` runs an empty body and **never triggers cache eviction**. If Redis/Caffeine already stored the old price, subsequent requests keep seeing stale data.

~~~text
T0  @Cacheable(proxy call) fills product v7.
T1  changePrice() updates DB -> v8.
T2  this.invalidateProduct() -> no CacheInterceptor.
T3  @Cacheable(proxy call) HITs product v7.
~~~

**This is not a Redis TTL or Caffeine eviction bug.** The cache never knew the DB changed because the deletion advice was bypassed.

### `beforeInvocation` and `afterInvocation`

`@CacheEvict` defaults to evicting **after the method succeeds**, while `beforeInvocation=true` clears before the method runs. Yet if **the proxy is bypassed**, neither happens:

~~~java
@CacheEvict(cacheNames = "productDetails",
            key = "#p0 + ':' + #p1",
            beforeInvocation = true)
public void evictBefore(String tenant, long id) { }
~~~

Never treat `beforeInvocation=true` as a "fix" for self-invocation. It only shifts **advice timing** when advice actually runs, and risks races before DB transactions commit.

## 8. `@CachePut` under self-invocation: fresh values are not written

`@CachePut` invokes the target method and updates the cache with its result per policy:

~~~java
@CachePut(cacheNames = "productDetails",
          key = "#result.tenantId() + ':' + #result.id()")
public ProductDto saveProduct(ProductInput input) {
    return repository.saveAndLoad(input);
}
~~~

If another method on the same bean calls `this.saveProduct(input)`, the target saves to the DB yet **cache put advice may not run**. Subsequent reads can receive stale data unless reliable invalidation happens elsewhere.

### Key consistency matters even more than annotations

If `@Cacheable` uses `tenant:id` while `@CachePut` uses `id`, the entries do not overlap. Even when both pass through proxies, the cache stays stale. Hence check **both conditions simultaneously**:

1. Do calls cross **the Spring proxy** with advice active?
2. Do `cacheNames`, key expression, tenant, serializer, and version match the target entry?

Do not blame every stale hit on self-invocation when mismatched keys, uncommitted transactions, or multi-JVM L1s can also be the culprit.

## 9. Which calls are likely to pass through a Spring proxy?

| Call path | Passes through proxy? | Notes |
| --- | --- | --- |
| Controller with injected bean calling public annotated method | Typically **yes** | Bean must be Spring-managed and caching enabled |
| Bean A injects bean B and calls B's method | Typically **yes** | Provided B is a properly proxied bean |
| Target method A calls `this.cachedB()` | **No** in proxy mode | Self-invocation |
| Target method A calls `cachedB()` without `this` | **No** | Implicit `this` |
| Target creates lambda calling `this.cachedB()` | **No** | Lambda captures target, not proxy |
| Object instantiated via `new ProductService(...)` | **No** | Not created/wrapped by Spring |
| Constructor calls an annotated method | **Cannot rely on advice** | Bean/proxy initialization incomplete |
| Static/private method in class | Do not expect proxy cache advice | Not interceptable in standard proxy mode |
| Bean retrieved via `ApplicationContext.getBean(...)` | Possibly **yes** | Only if fetching the proxied bean; container coupling discouraged |
| Creating `new` and invoking a method on it | **No** | Annotations unprocessed outside Spring context |

Separate **interceptability** from **cache hits**. A method crossing a proxy can still miss due to TTL, eviction, mismatched keys, false `condition`, provider failures, or unstored values.

## 10. JDK dynamic proxies and class-based proxies (CGLIB)

Spring AOP can proxy via **interfaces** or **classes**. Both follow the same core rule: calls must cross the proxy.

| Characteristic | JDK dynamic proxy | Class-based proxy (CGLIB) |
| --- | --- | --- |
| Model | Proxy implements interface(s) | Proxy subclasses/wraps the concrete class |
| Methods callable by consumers | Methods exposed on the proxy's interfaces | Class methods eligible for subclassing/overriding |
| Injecting by implementation type | Not always valid when bean is a JDK proxy | Generally compatible |
| `final` method on class | Interface proxies can intercept calls through interface per config | `final` cannot be overridden/intercepted by subclass |
| `private` method | Not on proxy interface | Cannot be overridden by subclass |
| Self-invocation | **Still bypasses** | **Still bypasses** |
| Debug indicator | Proxy class like `jdk.proxy...` | Usually contains `$$SpringCGLIB$$` or similar |

Interface example:

~~~java
public interface ProductReader {
    ProductDto getProduct(String tenantId, long productId);
}

@Service
public class ProductReaderImpl implements ProductReader {
    @Override
    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto getProduct(String tenantId, long productId) {
        return repository.load(tenantId, productId);
    }
}
~~~

With JDK proxies, consumers should inject `ProductReader` (the exposed proxy interface) rather than assuming `ProductReaderImpl` can be injected. With class-based proxies, Spring can expose the implementation type, yet **internal `this.getProduct` calls still are not intercepted**.

### Does `proxyTargetClass = true` fix self-invocation?

No.

~~~java
@EnableCaching(proxyTargetClass = true)
public class CachingConfiguration { }
~~~

Selecting subclass proxies only changes **the proxy mechanism**, without turning internal method calls into external proxy calls. Changing this setting often wastes effort without fixing the root cause.

## 11. `final`, `private`, `static`, constructors, and non-public methods

### `final` methods

~~~java
public class ProductService {
    @Cacheable("productDetails")
    public final ProductDto load(long id) {
        return repository.load(id);
    }
}
~~~

With **class-based proxies**, `final` methods cannot be overridden, so subclass interception cannot apply advice. With JDK interface proxies exposing that method, interception behavior may differ; verify **the active proxy type** rather than claiming "no `final` method ever caches in any mode".

### `final` classes

A `final class` cannot be subclassed by CGLIB. If class-based proxying is required, proxy creation may fail or miss constraints. Interface-based proxies can work in matching scenarios; verify via integration tests.

### `private`/`static`/constructors

Never place critical caching logic on private/static methods or calls inside constructors expecting Spring AOP proxy interception. Private methods cannot be subclass-overridden; static methods do not dispatch through instance proxies; constructors execute while building the target before proxies serve callers.

### `protected` and package-private

Advice support on non-public methods **depends on Spring version, proxy mode, and annotation type**; never infer from CGLIB's ability to subclass that all non-public `@Cacheable` methods work automatically. In proxy-mode Spring Cache, **public methods invoked from another Spring bean** remain the most predictable and testable design.

### Kotlin and languages defaulting to `final`

Kotlin classes/methods default to `final` unless marked `open` or processed by tools like the Kotlin Spring/all-open compiler plugin. When CGLIB cannot override them, cache advice fails silently. Do not open every API indiscriminately; open only services needing proxies and verify runtime proxies/bytecode.

## 12. Interface annotations, implementation annotations, and metadata

Annotations can be placed on interfaces:

~~~java
public interface ProductReader {
    @Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
    ProductDto getProduct(String tenant, long id);
}
~~~

Under interface-based proxies, Spring can resolve that metadata per active resolution rules. Yet when switching to **class proxies or AspectJ weaving**, interface annotations should not be assumed universally recognized identically. Reason: Java annotation inheritance on interfaces/methods differs from class overrides, and each advice infrastructure applies its own lookup rules.

**Predictable practice:** place cache annotations on **concrete method implementations** if your app may switch proxy/weaving modes, or standardize one annotation strategy backed by integration tests proving behavior. Never verify only with reflection; test actual caching in a Spring context.

## 13. Recommended approach: separate beans so calls genuinely cross the proxy

Place cached read logic in a dedicated bean, and orchestration in another:

~~~java
@Service
public class CachedProductReader {
    private final ProductRepository repository;

    public CachedProductReader(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto getProduct(String tenant, long id) {
        return repository.load(tenant, id);
    }
}

@Service
public class ProductDisplayService {
    private final CachedProductReader reader;

    public ProductDisplayService(CachedProductReader reader) {
        this.reader = reader;
    }

    public ProductDto display(String tenant, long id) {
        // External bean call -> crosses CachedProductReader's proxy.
        return reader.getProduct(tenant, id);
    }
}
~~~

Call path now:

~~~mermaid
flowchart LR
    C[Controller] --> D[ProductDisplayService bean]
    D --> P[CachedProductReader proxy]
    P --> I[CacheInterceptor]
    I --> K[(Caffeine or Redis Cache)]
    I --> T[Target reader]
    T --> DB[(Database)]
~~~

**Benefits:**

1. No reliance on `AopContext` or self-injecting beans.
2. Clean separation of responsibilities: orchestration service vs. cached reader.
3. Cache abstraction forms an independently testable and observable boundary.
4. Swapping `CacheManager`/Caffeine/Redis later minimally impacts orchestration.
5. Easy placement of authorization, tenant keys, transaction policies, and fallbacks.

**Caution:** avoid creating extra beans purely as proxy workarounds if it creates tangled circular dependencies. Split by genuine capabilities (cached reader, writer, coordinator) for maintainable design.

## 14. Separating command and query to avoid stale caches on writes

For mutating workflows:

~~~text
ProductQueryService
  -> @Cacheable getProduct(tenant, id)

ProductCommandService
  -> @Transactional updatePrice(...)
  -> post-commit invalidation/cache update per designed mechanism
~~~

Separated example:

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "productDetails",
               key = "#p0 + ':' + #p1")
    public ProductDto get(String tenant, long id) {
        return repository.load(tenant, id);
    }
}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    public ProductCommandService(ProductRepository repository,
                                 ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public void changePrice(String tenant, long id, long newPrice) {
        long committedNextVersion =
            repository.updatePrice(tenant, id, newPrice);
        events.publishEvent(new ProductChanged(tenant, id, committedNextVersion));
    }
}
~~~

In this example, `ProductChanged` is a hypothetical event **published inside the transaction** so an after-commit listener runs once commit completes. Event versions must match the true source; on rollback, after-commit listeners emit no invalidations. Still, in-memory Spring events **lack durable delivery** if the JVM crashes right after commit.

### Handling post-commit invalidation

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onChanged(ProductChanged event) {
        Cache cache = cacheManager.getCache("productDetails");
        if (cache != null) {
            cache.evict(event.tenant() + ":" + event.id());
        }
    }
}
~~~

The listener method **does not need to call an annotated eviction method on the same object**. It uses `CacheManager` directly for explicit post-commit manipulation. In return, the app must enforce identical key logic between `@Cacheable` and the invalidator. With multi-instance L1s, clearing cache in one JVM **is insufficient**; broadcast cluster events or use version invalidation.

### Bugs that persist even after separating beans

Post-commit cache deletion still faces **stale repopulation races**: a loader reading an old version before commit and putting after eviction. Solutions need source versions/generations/fencing or fresh read paths, not just class restructuring.

## 15. Using `CacheManager`/`Cache` directly when internal ops are needed

Sometimes extracting a bean adds ceremony when logic only needs an internal `evict`. Use the **cache API directly**:

~~~java
@Service
public class ProductCoordinator {
    private final CacheManager manager;

    public ProductCoordinator(CacheManager manager) {
        this.manager = manager;
    }

    public void localInvalidate(String tenant, long id) {
        Cache cache = manager.getCache("productDetails");
        if (cache == null) {
            throw new IllegalStateException("Unknown cache: productDetails");
        }
        cache.evict(tenant + ":" + id);
    }
}
~~~

There is no `@CacheEvict` here; calling `Cache.evict` directly **does not depend on proxy advice for that call**. Still, validating keys/tenants, transaction timing, picking the right manager, and handling provider errors remain the code's responsibility.

**Avoid two independent key definitions**:

~~~text
@Cacheable key = tenant + ':' + id
Cache.evict key = tenant + '-' + id
~~~

They touch **two different entries**. In larger systems, consider a shared `CacheKeyFactory` or an adapter with unit/integration tests. If `@Cacheable` uses default `SimpleKey`, manual `evict("tenant:id")` will also miss; verify actual runtime key types.

## 16. Self-injection: can work, yet carries trade-offs

A commonly suggested workaround:

~~~java
@Service
class ProductService {
    private final ObjectProvider<ProductService> selfProvider;

    ProductService(ObjectProvider<ProductService> selfProvider) {
        this.selfProvider = selfProvider;
    }

    @Cacheable(cacheNames = "productDetails", key = "#p0")
    public ProductDto load(long id) {
        return repository.load(id);
    }

    public ProductDto display(long id) {
        return selfProvider.getObject().load(id);
    }
}
~~~

This illustrates retrieving **the bean's own Spring-managed proxy**. Working reliably requires watching bean creation, injection, interface/class proxies, circular dependencies, nullability, and lifecycles. Do not assume `ObjectProvider<ProductService>` resolves that concrete type if Spring chooses a JDK interface proxy.

### Why avoid self-injection as a default?

- Tightly couples services to the Spring container, complicating pure unit tests.
- Risks circular dependency definitions or initialization issues.
- Switching proxy types/interfaces can break concrete self-injection.
- Readers must understand `selfProvider.getObject()` exists purely to trigger advice.
- Encourages awkward boilerplate where every internal call must remember to "detour".

In legacy systems, self-proxying can serve as a tested transitional step. Yet **splitting beans by responsibility** is usually cleaner and less risky.

## 17. `AopContext.currentProxy()`: an infrastructure-coupled workaround

Spring AOP provides `AopContext.currentProxy()` when **proxy exposure is enabled** and the current call actually executes within a proxy context:

~~~java
public ProductDto display(long id) {
    ProductService proxy =
        (ProductService) AopContext.currentProxy();
    return proxy.load(id);
}
~~~

Conditions and limits:

1. Requires enabling **exposeProxy** on AOP infrastructure; disabled by default.
2. Not every call path has an active current proxy: calls outside interceptor context throw `IllegalStateException`.
3. Casting to concrete types fails under JDK interface proxies.
4. Leaks Spring AOP internals into business code, hurting readability and testability.
5. Fixes neither transaction ordering, key mismatches, nor stale loaders.

**Do not make `AopContext.currentProxy()` your first choice.** Needing intra-class proxy calls usually signals a service/adapter split or direct `Cache` API usage is cleaner.

## 18. AspectJ weaving: when can self-invocation be intercepted?

Spring supports caching under **AspectJ mode** (given proper dependencies and compile-time or load-time weaving), unlike Spring proxy mode:

~~~java
@Configuration
@EnableCaching(mode = AdviceMode.ASPECTJ)
class CachingWithAspectJConfiguration { }
~~~

With weaving, advice is woven directly into matching bytecode join points, enabling interception of **internal/self-invocation calls** per aspect semantics. Yet this **is not just flipping an enum**:

- Requires `spring-aspects` and matching AspectJ weaving in build/runtime.
- Affects class loading/builds, Java agents for load-time weaving, packaging, and debugging.
- Must verify what mode `@Transactional` and `@Async` run under alongside it.
- Never assume private/final/constructor calls automatically gain cache advice solely from switching to AspectJ; inspect join points, annotation metadata, and weaving rules.
- Raises operational complexity without fixing key correctness or source freshness.

**Consider AspectJ only when internal interception is deliberate and refactoring cost is high**, backed by integration tests and operators familiar with weaving. For most Spring Boot services, separating beans is simpler to maintain.

## 19. `@Transactional` and `@Cacheable`: two distinct advice layers

One method may combine:

~~~java
@Transactional(readOnly = true)
@Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public ProductDto get(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

**Distinguish clearly:**

- `@Transactional` may open a transaction/connection when its advice executes.
- `@Cacheable` checks the cache and can **skip the target method** on a hit.
- Whether the transaction opens before or after cache lookup **depends on advice/interceptor ordering** and configuration.
- When self-invocation bypasses the proxy, both cache advice and transaction advice on the callee are skipped.

### Example where an internal call bypasses both

~~~java
public ProductDto getForOrder(String tenant, long id) {
    return this.loadUnderTransaction(tenant, id);
}

@Transactional(readOnly = true)
@Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public ProductDto loadUnderTransaction(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

In proxy mode, `this.loadUnderTransaction` is not intercepted as an external call. If `getForOrder` lacked a transaction, the callee's annotation will not start one. If the caller already runs in a transaction, the callee runs inside **the existing transaction**, ignoring callee-specific attributes (e.g., `REQUIRES_NEW`).

### Never equate "cache hit" with "successful transaction"

Cached values can return **without running target DB code**. When transactional semantics are needed **beyond** reading cache, never place vital transaction logic solely inside a `@Cacheable` method that hits skip. Separate business transactions from cache lookups.

## 20. Transaction–cache ordering: commit is the true boundary

A write scenario:

~~~java
@Transactional
@CacheEvict(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public void update(String tenant, long id, long price) {
    repository.updatePrice(tenant, id, price);
}
~~~

Never assume because `@CacheEvict` runs "after method", it necessarily runs **after database commit**. With both transaction and cache advice, **advice ordering** can execute cache eviction before transaction advice commits depending on config.

A race:

~~~text
T1  Writer transaction updates DB but has not committed.
T2  Cache is evicted.
T3  Reader misses -> reads old committed DB version -> caches old version.
T4  Writer COMMITs new version.
T5  Reader HITs stale cached version.
~~~

Appropriate solutions include:

1. **After-commit events** via `@TransactionalEventListener(AFTER_COMMIT)`, when crash gaps are tolerable.
2. **Transaction-aware cache managers/decorators** when supporting deferred cache ops, verified against provider and operation semantics.
3. **Transactional outbox/CDC** so invalidation events are durable with the source transaction.
4. **Version-aware reads/publishes** and generation fencing against stale loaders.

Simply setting `@CacheEvict(beforeInvocation=true)` or moving the method to another bean is insufficient. Commit timing, event-loss risk, and stale-repopulation races must be designed explicitly.

### `AFTER_COMMIT` is also not exactly-once

If DB commit succeeds and the JVM crashes before the listener sends the Redis event, remote caches stay stale. `@TransactionalEventListener` coordinates timing **in-process**, not durable delivery. Outbox/CDC and idempotent consumer retries/reconciliation fit contracts intolerant of dropped notices.

## 21. `@Async` and internal calls

Spring `@Async` also normally relies on proxies:

~~~java
@Service
public class ProductRefreshService {
    @Async("refreshExecutor")
    public CompletableFuture<Void> refreshOne(String tenant, long id) {
        doRefresh(tenant, id);
        return CompletableFuture.completedFuture(null);
    }

    public void refreshBatch(String tenant, List<Long> ids) {
        for (long id : ids) {
            this.refreshOne(tenant, id); // Bypasses @Async proxy.
        }
    }
}
~~~

Expecting "background refresh", self-invocation executes `refreshOne` **directly on the caller thread**, unless the body offloads work itself. Large batches can block HTTP threads or active transactions, causing unexpected source load and GC pressure.

### `@Async` combined with `@Cacheable` has even more traps

- Determine which interceptor runs first: whether cache sees a `CompletableFuture` or its completed value depends on Spring version/`CacheManager`.
- Which thread executes callbacks? Do `@Transactional` and security contexts propagate?
- Do errors throw synchronously at invocation, or complete the `CompletableFuture` exceptionally?
- Does one caller canceling a future accidentally cancel shared loads in `AsyncLoadingCache`?
- Are source timeouts, bounded executors, and retry budgets in place to prevent refresh stampedes?

**Never infer from annotation names that cache, transaction, and async "cooperate automatically".** Separate orchestration services, cached readers, and async workers explicitly when needed, and integration-test the real call path.

## 22. `@Retryable`, `@Validated`, and other AOP advice

Other annotations may likewise rely on proxies or method interception. `@Retryable`, `@Validated`, custom aspects, security, or metrics advice each have distinct **boundaries** and **ordering**.

Example method with `@Retryable` for transient source errors:

~~~java
@Retryable(retryFor = TransientDataAccessException.class)
@Cacheable(cacheNames = "productDetails", key = "#p0")
public ProductDto read(long id) {
    return repository.load(id);
}
~~~

With `this.read(id)`, all advice on that method can be bypassed in proxy mode: neither retry nor cache applies as expected. When called through the proxy, whether **retry → cache** or **cache → retry** runs changes cache lookup counts and whether retries wrap only source loads or the entire advice chain.

Never deduce ordering from annotation order in source code. Advisor ordering depends on `@Order`, proxy config, libraries, and versions; observe runtime behavior and test source call / cache lookup counts.

### Authorization must not reside only in a hit-skippable method when scope is wrong

Suppose `@Cacheable` returns user data on a cache hit **before the target method checks permissions inside its body**. If the cache key lacks authorization scope and permissions are not checked at a layer before the cache hit, cache hits bypass method-body checks. That is not just self-invocation: **caches skip method bodies by design**.

Ensure permissions are enforced per request at the proper boundary, keys include tenant/permission/market/locale when they affect results, and policies support permission revocation. Never use cache hit rate to justify returning data to the wrong actor.

## 23. `@Cacheable` `condition` and `unless`: method may skip caching despite crossing proxy

Distinguish **not crossing proxy** from **crossing proxy yet skipping cache operation**:

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "#p0 + ':' + #p1",
    condition = "#p1 > 0",
    unless = "#result == null"
)
public ProductDto read(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

- `condition` is evaluated before cache operations and can disable caching based on arguments.
- `unless` is evaluated on the result after the target method runs and can prevent storing it.
- Cache misses from TTL/eviction or provider unavailability also call the source even with an active proxy.
- Null semantics vary across providers/Spring wrappers; never assume Redis and Caffeine treat `null` identically.

If a test observes the source called twice, check **proxy, key, cache name, `condition`/`unless`, expiration, and store errors** before jumping straight to self-invocation.

### `sync = true` changes loading semantics

~~~java
@Cacheable(cacheNames = "productDetails",
           key = "#p0 + ':' + #p1",
           sync = true)
public ProductDto load(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

`sync=true` asks the caching provider to coordinate same-key loads on miss; with compatible Caffeine setups, it reduces parallel loaders inside one JVM. Still, source timeouts/concurrency limits remain required, it does not coordinate across Redis clusters, and it does not fix self-invocation.

In Spring Cache, `sync=true` forbids pairing with `unless`, normally limits operations to one cache, and cannot be combined arbitrarily with other cache operations. Check your actual Spring/provider version instead of treating it as a universally stackable flag.

## 24. Right proxy, wrong key: separating two classes of bugs

Spring Cache performs **key generation**. For a single-parameter method with no declared key, default behavior normally uses that parameter as the key; for multiple parameters, it wraps them in a `SimpleKey`:

~~~java
@Cacheable("productDetails")
public ProductDto read(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

If another method uses:

~~~java
@CacheEvict(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public void evict(String tenant, long id) { }
~~~

then `SimpleKey(tenant, id)` **differs from** the string `tenant + ":" + id`. Both calls cross proxies cleanly, yet eviction never touches the stored entry.

### A unified strategy

~~~java
@Cacheable(cacheNames = "productDetails",
           key = "#p0 + ':' + #p1")
public ProductDto read(String tenant, long id) {
    return repository.load(tenant, id);
}

@CacheEvict(cacheNames = "productDetails",
            key = "#p0 + ':' + #p1")
public void evict(String tenant, long id) { }
~~~

Or use a shared custom `KeyGenerator` unit-tested for tenant/locale/schema. Never put raw tokens/secrets in keys; when permissions affect responses, define proper authorization boundaries.

### SpEL and parameter names

`#p0`, `#p1` or `#a0`, `#a1` avoid relying on compile-time parameter-name metadata. `#tenantId` requires parameter-name metadata exposed via matching Spring/Java settings. Bad key expressions cause runtime cache errors or unexpected entries.

**Separate concerns:** bypassing proxies skips key expressions altogether; crossing proxies with bad expressions runs advice against wrong keys or throws errors.

## 25. Cache names, `CacheManager`, and actual cache tiers

An application might configure:

~~~text
caffeineCacheManager -> productDetails in JVM RAM.
redisCacheManager    -> productDetails in shared Redis.
~~~

If one bean uses `@Cacheable(cacheNames="productDetails", cacheManager="caffeineCacheManager")` while an invalidator calls `cacheManager.getCache("productDetails")` on the Redis manager, the app **deletes from the wrong tier** even with matching keys and active proxies.

Pick managers explicitly:

~~~java
@Cacheable(
    cacheNames = "productDetails",
    cacheManager = "redisCacheManager",
    key = "#p0 + ':' + #p1"
)
public ProductDto read(String tenant, long id) {
    return repository.load(tenant, id);
}
~~~

### `CompositeCacheManager` does not create a two-tier cache

Spring's `CompositeCacheManager` primarily searches caches by **name across `CacheManager`s in order**, without creating a **Caffeine L1 miss → Redis L2 → database → populate both tiers** pipeline. Multi-tier caching requires a dedicated coordinating adapter/service with explicit TTL, invalidation, and versioning semantics.

When implementing L1+L2:

- A Spring proxy can intercept a method and call a custom `Cache` abstraction.
- That `Cache` abstraction must actively coordinate both tiers.
- If self-invocation bypasses the proxy **upfront**, `CacheInterceptor` never runs for either tier.
- Shared Redis L2 does not automatically invalidate Caffeine across all JVMs.

## 26. Runtime diagnostics: is the bean actually a proxy?

In debug/test environments:

~~~java
import org.springframework.aop.support.AopUtils;

@Component
class ProxyInspector {
    ProxyInspector(ProductQueryService reader) {
        System.out.println("Bean type: " + reader.getClass());
        System.out.println("isAopProxy: " + AopUtils.isAopProxy(reader));
        System.out.println("isJdkProxy: " +
            AopUtils.isJdkDynamicProxy(reader));
        System.out.println("isCglibProxy: " +
            AopUtils.isCglibProxy(reader));
    }
}
~~~

Use for diagnostics only; avoid verbose internal logging on production hot paths. `isAopProxy=true` proves only that the bean is an **AOP proxy**, not that cache advice matches the method: the proxy might come from transaction, security, or custom advice.

### Three verification layers

1. **Infrastructure:** Is `@EnableCaching` active? Are `CacheManager`/`cacheResolver` and cache names right?
2. **Invocation:** Did callers receive the Spring proxied bean? Any `this`, `new`, `final`/`private`/non-public, or JDK/CGLIB shifts?
3. **Cache operation:** Do keys, `condition`/`unless`, provider reads/writes, nulls, TTL, and eviction allow hits?

For deeper debugging, enable selective Spring caching/AOP logs and instrument repository/cache adapters per your version. Never conclude from one "bean is proxy" log that every method caches properly.

## 27. Testing through Spring context, not just instantiating with `new`

Unit test:

~~~java
var service = new ProductService(fakeRepository);
service.getProduct("acme", 42L);
service.getProduct("acme", 42L);
~~~

Objects instantiated via `new` **are not Spring-wrapped with proxies**. This tests only the method body/source; **it proves nothing about annotation caching**.

### Minimal test configuration

~~~java
@Configuration
@EnableCaching(proxyTargetClass = true)
class ProxyCacheTestConfig {
    @Bean
    CacheManager cacheManager() {
        return new ConcurrentMapCacheManager("products");
    }

    @Bean
    CountingSource countingSource() {
        return new CountingSource();
    }

    @Bean
    DemoCacheService demoCacheService(CountingSource source) {
        return new DemoCacheService(source);
    }
}

final class CountingSource {
    private final AtomicInteger count = new AtomicInteger();
    String load() {
        return "value-" + count.incrementAndGet();
    }
    int calls() {
        return count.get();
    }
    void reset() {
        count.set(0);
    }
}

class DemoCacheService {
    private final CountingSource source;

    DemoCacheService(CountingSource source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public String cached(long id) {
        return source.load();
    }

    public String viaThis(long id) {
        return this.cached(id);
    }
}
~~~

This assumes Spring/JUnit and `AtomicInteger` imports are added in the real test file. `DemoCacheService` is non-final and `cached` is public and non-final so class proxying can intercept it.

### Control test comparing external calls vs. self-invocation

~~~java
@SpringJUnitConfig(ProxyCacheTestConfig.class)
class ProxyCacheBehaviorTest {
    @Autowired DemoCacheService service;
    @Autowired CountingSource source;
    @Autowired CacheManager cacheManager;

    @BeforeEach
    void clearState() {
        source.reset();
        cacheManager.getCache("products").clear();
    }

    @Test
    void externalCallsAreCached() {
        assertEquals("value-1", service.cached(42L));
        assertEquals("value-1", service.cached(42L));
        assertEquals(1, source.calls());
    }

    @Test
    void internalCallsBypassCacheAdvice() {
        assertEquals("value-1", service.viaThis(42L));
        assertEquals("value-2", service.viaThis(42L));
        assertEquals(2, source.calls());
    }
}
~~~

**Expectation:** external `service.cached` through the proxy triggers one load; two `service.viaThis` calls enter the target and `this.cached` triggers two loads. This proves the proxy boundary, not just annotation presence.

**Scope and limits:** requires `spring-test`/JUnit and imports. With other cache providers, isolate keyspaces and cache state; never clear production. For shared contexts or pre-seeded data across tests, ensure thorough setup/cleanup to avoid interference. This test does not yet verify TTL/Redis serialization, commits, or multi-JVM setups.

## 28. Testing bypassed `@CacheEvict`: demonstrating stale data

Extended service:

~~~java
class EvictionDemoService {
    private final MutableSource source;

    EvictionDemoService(MutableSource source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public String read(long id) {
        return source.read(id);
    }

    @CacheEvict(cacheNames = "products", key = "#p0")
    public void invalidate(long id) { }

    public void updateAndSelfEvict(long id, String updated) {
        source.update(id, updated);
        this.invalidate(id); // Bypasses CacheInterceptor.
    }
}
~~~

`MutableSource` is a hypothetical source. In an integration test:

~~~text
1. read(42) via proxy -> caches "old".
2. updateAndSelfEvict(42,"new") via proxy.
3. target source updates; this.invalidate(42) -> no eviction.
4. read(42) via proxy -> HITs "old", stale data.
5. invalidate(42) via external proxy.
6. read(42) via proxy -> MISS, loader reads "new".
~~~

After writing a test reproducing the bug, write tests **for the refactored version**: the writer calls a separate advice-wrapped bean or uses `CacheManager`/outbox at the right post-commit point. The goal is **post-write requests never seeing stale versions**, not just "an annotation sits on the method".

## 29. Testing `@Transactional` and `@Async` at self-invocation boundaries

### Transaction boundaries

With `@Transactional(propagation = REQUIRES_NEW)` on a callee:

~~~text
External bean -> callee proxy -> REQUIRES_NEW via interceptor.
Same bean -> this.callee()   -> callee runs directly;
                                callee's propagation ignored.
~~~

Asserting only `TransactionSynchronizationManager.isActualTransactionActive()` **is insufficient** if the caller already has a transaction: self-invocation still sees the caller's transaction. Verify transaction identity, independent rollback, connections/boundaries, or savepoint behavior matching your DB/provider.

### Async boundaries

~~~text
External bean -> @Async proxy method -> runs on configured executor.
Same bean -> this.asyncMethod()       -> runs on caller thread,
                                        unless method offloads itself.
~~~

Inspect thread names/executor task counts or use latches/futures to coordinate progress rather than `Thread.sleep(50)` which makes CI flaky. Remember `@Async` can likewise be skipped if methods are non-proxyable or Spring async is disabled/misconfigured.

### Multiple advice

With `@Cacheable` + `@Transactional`, test at least:

- Does the second read skip the real repository?
- Does a transaction start even on a cache hit? That depends on advice ordering.
- Are source exceptions wrongly converted into `ABSENT` or cached nulls?
- After commit, are keys/tiers properly invalidated and slow loaders blocked from regressing?
- Do internal calls bypass both cache and transaction advice?

**Never collapse these questions into one test asserting only a single repository call.**

## 30. Logging, metrics, and traces for detecting proxy bypasses

| Signal / source | Question answered |
| --- | --- |
| Cache hit/miss by cache group | Are any lookups actually passing through `CacheInterceptor`? |
| `repository.load.count` | Actual source load counts |
| `cache.load.duration` | Execution duration of cache loaders |
| Per-endpoint HTTP p95/p99 | Is an internal endpoint unexpectedly slow? |
| Redis GET/SET QPS | Is the remote cache actually being used? |
| Caffeine `recordStats()` | How are L1 lookups/hits/evictions behaving? |
| JVM CPU, allocations, GC, and DB pool | Are bypasses raising source/GC/connection pressure? |
| Cache invalidation applied | Are evict/put advice and events actually firing? |
| Stale version rejects/RYW incidents | Are requests serving stale copies after writes? |

### A suspicious symptom

~~~text
Endpoint A: 5,000 req/s.
Repository.load: 5,000 calls/s.
Caffeine productDetails hits: nearly 0.
Repeated requests continuously ask for identical product keys.
~~~

This could be self-invocation, yet it could also be disabled caching, per-request unique keys, `condition=false`, tiny TTLs, provider write failures, or null values. **Trace one request from controller into bean**, inspecting actual proxies, cache names/keys, and `this` call paths.

### Measurement rules

- Never equate repository loads with cache misses; bypassed calls emit no cache miss events.
- Separate Caffeine L1 hits from Redis L2 hits **conditioned on L1 misses**.
- Never use raw cache keys/user IDs/tokens as high-cardinality metric labels.
- Break down metrics by endpoint and cache group; aggregate hit rates can hide one bypassed endpoint.
- Across multiple JVMs/regions, inspect individual instances and invalidation lag instead of extrapolating from one JVM.

## 31. Decision-tree diagnostics

~~~mermaid
flowchart TD
    A[Method has @Cacheable yet always runs repository?] --> B{Caching infrastructure enabled?}
    B -->|No| B1[Enable @EnableCaching / check CacheManager]
    B -->|Yes| C{Bean Spring-managed and proper proxy?}
    C -->|No| C1[Avoid new; check bean registration/proxy type]
    C -->|Yes| D{Caller crosses proxy?}
    D -->|No - this/constructor/lambda| D1[Separate bean or use Cache API directly]
    D -->|Yes| E{Is method interceptable?}
    E -->|No| E1[Check final/private/visibility/interface]
    E -->|Yes| F{Cache advice matches and key right?}
    F -->|No| F1[Check annotation, condition, SpEL, cache name]
    F -->|Yes| G{Value stored and alive on re-read?}
    G -->|No| G1[Check TTL, eviction, unless, null, provider errors]
    G -->|Yes| H[Re-measure hits/misses and request path]
~~~

### Step-by-step troubleshooting

1. Build a **minimal Spring context test** with a source counter before tuning Redis.
2. Verify the controller holds a proxied bean, not a `new`-created object.
3. Add breakpoints/logs in callers to separate `this.cached()` from `cachedReader.cached()` via injected proxy.
4. Confirm methods are public, non-final under class proxies, and on interfaces under JDK proxies.
5. Check `@EnableCaching`, managers/cache names, keys/SpEL/`condition`/`unless`.
6. Check cache provider reads/writes, TTL/eviction, serialization, and failure handling.
7. Check transaction commit/invalidation if the symptom is **stale data**, not just misses.
8. Only after the call path is sound should you tune hit rates, TTLs, eviction, or async loaders.

## 32. Case study: cutting DB QPS while keeping stale caches after updates

**Hypothetical context:**

~~~text
Spring Boot has:
  ProductService.getProduct -> @Cacheable Redis productDetails.
  ProductService.evictProduct -> @CacheEvict Redis productDetails.
  ProductService.changePrice -> @Transactional, calls this.evictProduct.
Traffic: 4,000 GET/s, 20 updates/s.
Redis L2 TTL: 10 minutes; Caffeine L1 across multiple JVMs.
~~~

### Symptoms

GET paths calling `getProduct` from the controller through the proxy achieve high hit rates, lowering DB QPS. Yet after price changes, GETs still return old prices for up to 10 minutes on some JVMs. The team assumes Redis eviction is ineffective and plans to slash TTL to 5 seconds.

### Analysis

1. Controllers call `getProduct` through the proxy, so **the read path genuinely caches**.
2. `changePrice` calls `this.evictProduct`, bypassing the proxy; Redis entries **are never deleted**.
3. Even if Redis entries were deleted, Caffeine L1 **on other JVMs** can still retain stale values.
4. Invalidating before commit can cause loaders to repopulate old DB versions.
5. Derived queries (e.g., pricing summaries) may use distinct keys needing additional invalidation.

### Step-by-step remediation

1. Separate `ProductCommandService` and `ProductCacheInvalidator`; emit events after commit or use an outbox.
2. Test `@CacheEvict` through a proxy or call `CacheManager` directly with aligned keys/managers.
3. Propagate L1 invalidations to other JVMs via events/reconciliation or version checks.
4. For users who just updated prices, apply version barriers so they never see versions below their commit.
5. Measure Redis GET/hit, L1 hit, origin QPS, commit-to-invalidation lag, and stale incidents.
6. Only then tune TTL/capacity against actual cost and freshness.

**Lesson:** a system with high hit rates can still **serve wrong data** when deletion advice never runs or runs on only one tier. Tuning TTL does not fix proxy boundaries.

## 33. Extra traps when combining multiple beans, transactions, and async

### Beans created inside `@Bean` methods

When an object is registered as a Spring bean and post-processed/proxied by the container, calls through injected references receive advice. Yet if code retains a **private reference to the raw object** you constructed and calls it directly, that reference never becomes a proxy. When debugging, check actual runtime types/identities at the call site rather than assuming anything returned by `@Bean` is automatically proxied everywhere.

### `@PostConstruct` and early initialization

Never use `@PostConstruct` to self-call a `@Cacheable` method expecting caching to work. Proxies may not be ready during target initialization, and self-invocation still bypasses them. For warmup, use a separate lifecycle component running after bean initialization completes, with concurrency limits and proper cache versions.

### `@Scheduled`

Scheduled methods are invoked by scheduling infrastructure. Yet inside a scheduled method body, `this.cachedMethod()` remains an **internal call** bypassing cache proxies. Design a separate scheduled coordinator invoking a cached reader bean or calling the cache API explicitly.

### `@EventListener` and listener transactions

Do not assume calling another annotated method inside **the same event listener class** triggers `@CacheEvict` or `@Transactional`. Once a listener receives a post-commit event, execute cache operations through a separate proxied bean or `CacheManager` directly. Handle duplicate events, consumer failures, and source versions.

### `@Async` thread-locals

Even when crossing proxies and executing asynchronously, request transaction/security/trace contexts do not automatically follow tasks unless explicitly propagated. Cache keys must carry explicit tenant/context arguments rather than relying on `ThreadLocal`s that may be empty or leaked from prior tasks.

## 34. Comparing ways to handle self-invocation

| Approach | Pros | Trade-offs | When to consider |
| --- | --- | --- | --- |
| **Extract cached reader into separate bean** | Clear, testable, proxy-idiomatic | Adds a bean/interface | **Preferred default** |
| **Direct `CacheManager` / `Cache` API** | No advice dependence for explicit ops | Must manage keys, TTL, failures, transaction timing yourself | Specialized invalidations/coordinators |
| **Self-injection / `ObjectProvider`** | Minimal refactor in legacy code | Cycle/type/lifecycle subtleties | Transitional step with integration tests |
| **`AopContext.currentProxy()`** | Invokes current proxy if configured properly | Coupled to AOP internals and call context | Rarely truly needed |
| **AspectJ weaving** | Can intercept self-invocation at join points | Complex build/runtime weaving and debugging | Widespread internal interception needs |
| **Custom cache service/adapter** | Full control over freshness, versions, multi-tier | Must test custom protocol thoroughly | L1/L2 caches, RYW, complex transactions |

There is no reason to convert an entire app to AspectJ merely because two methods in one class call each other. Nor should **self-injection** become standard convention across all services: it couples business code to proxy mechanics.

### Selection rules

1. If the issue is purely **call structure**, split beans.
2. If you need **reliable DB commit and invalidation**, use after-commit events/outboxes with cache adapters.
3. If you need **read-your-writes/source versions**, check versions on read paths instead of relying solely on annotations.
4. If the issue is **keys/`CacheManager`/TTL**, fix those directly; changing proxies won't help.
5. If advice on widespread internal calls is needed, evaluate AspectJ as a standalone architectural decision.

## 35. Real-world Spring Cache failure matrix

| Scenario | Expectation |
| --- | --- |
| Controller calls `@Cacheable` via proxied bean | Advice runs if infrastructure/method valid |
| Same bean calls `this.cached()` | Callee cache advice bypassed |
| Lambda inside bean calls `this.cached()` | Still self-invocation |
| `@CacheEvict` called via `this` | Eviction advice skipped; staleness risk |
| `@CachePut` called via `this` | Cache not updated with result |
| Changing `proxyTargetClass=true` | Does not fix self-invocation |
| CGLIB needs to override `final` method | Cannot intercept via subclass override |
| JDK proxy injected as concrete class | May fail injection/type resolution |
| Caching `private`/`static` methods | Cannot rely on proxy advice |
| Calls from constructor/`@PostConstruct` | Do not rely on cache advice for internal calls |
| Instantiating objects via `new` | Not Spring-proxied |
| `condition=false` or `unless=true` | May miss/skip storing despite crossing proxy |
| `@Cacheable` and `@CacheEvict` use differing keys | Evict misses entry |
| Caching in Caffeine manager A, evicting Redis manager B | L1 remains stale |
| `@Transactional(REQUIRES_NEW)` via `this` | Callee propagation bypassed |
| `@Async` via `this` | Runs on caller thread unless offloaded manually |
| Cache hit skips method-body permission check | Data leak risk if authorization sits at wrong layer |
| Post-commit invalidation yet event dropped | Remote cache stays stale; needs reconciliation |
| Loader v8 finishes after commit/evict v9 | Needs fencing/version-aware publishing |
| L1 TTL expires while Redis L2 holds stale copy | Can reload stale unless `minVersion` checked |
| `@Cacheable(sync=true)` bypassed | Provider load coalescing skipped |
| Unit test with `new` service | Does not test proxy behavior |
| Integration test comparing external vs. self | Verifies AOP boundary accurately |

## 36. Practice exercises with reference answers

### Exercise A — Internal call

`summary()` in `ProductService` calls `this.getProduct(id)`, where `getProduct` has `@Cacheable`. The controller calls `summary()` twice. Why is the DB still queried twice?

**Hint:** proxies only intercept calls entering the bean through the proxy; `this.getProduct` on the target skips advice. Extract the cached reader into a separate bean.

### Exercise B — Switching `proxyTargetClass`

A team switches to `@EnableCaching(proxyTargetClass=true)` expecting internal calls to cache too. What actually changes?

**Hint:** proxy type switches to class-based, yet **self-invocation still bypasses**. Fix the call path.

### Exercise C — `@CacheEvict` does not delete

`updatePrice` writes to the DB and calls `this.evictProduct()`, annotated with `@CacheEvict`. Users keep seeing old prices. Should TTL be increased?

**Hint:** no; longer TTL widens the stale window. Perform real eviction via proxy/`CacheManager`, with aligned keys/tiers and after commit.

### Exercise D — Testing with `new`

A unit test instantiates `new CachedProductService(fakeRepository)` and calls the method twice, observing two source loads. Does this prove Spring Cache is broken?

**Hint:** no. There is no Spring-managed proxy. Write an integration test with `@EnableCaching` and a `CacheManager`.

### Exercise E — `final` method

A bean uses class-based proxying; `load()` is `final` and annotated with `@Cacheable`. Can subclassing override it to intercept?

**Hint:** no. CGLIB cannot override `final` methods. Make the method/service proxyable or consider interface proxies where appropriate.

### Exercise F — JDK proxy and injection type

A service implements `ProductReader`, and a controller injects `ProductReaderImpl`. After switching to JDK proxies, injection fails. How to fix?

**Hint:** inject the `ProductReader` interface or intentionally use class-based proxies; changing proxy mode alone does not fix self-invocation.

### Exercise G — Transaction propagation

A method already inside a transaction calls `this.saveRequiresNew()`; the callee has `@Transactional(REQUIRES_NEW)`. Is a new independent transaction guaranteed?

**Hint:** no. Callee interception is bypassed so its propagation rules do not apply. Call through a separate proxied bean or explicit transaction APIs.

### Exercise H — Internal `@Async`

`refreshBatch` calls `this.refreshOne` annotated with `@Async`. Why does the request thread still block for the whole batch?

**Hint:** self-invocation skips the async proxy, running on the caller thread unless manually offloaded. Extract an async worker bean.

### Exercise I — Mismatched cache keys

`@Cacheable` uses the default key for `(tenant,id)` while `@CacheEvict` uses string `tenant + ':' + id`. Both cross proxies. Does eviction remove the entry?

**Hint:** usually no; `SimpleKey(tenant,id)` differs from a `String`. Share a `KeyGenerator`/SpEL and test.

### Exercise J — Transaction race

A writer places `@Transactional` and `@CacheEvict` on the same method. A reader misses after eviction yet before commit, loading an old version. Is this self-invocation?

**Hint:** not necessarily. It is likely a transaction–eviction race. Use after-commit invalidation/outbox plus version fencing.

### Exercise K — Does Redis fix proxies?

After migrating `CacheManager` from Caffeine to Redis, a developer expects `this.cached()` to start caching because Redis is shared. Is that right?

**Hint:** no. Redis does not change Spring proxy boundaries.

### Exercise L — `condition` and `unless`

A method is called through a proxy with `condition="#p0 > 0"` and `unless="#result == null"`. Some requests keep hitting the source repeatedly. Is it definitely self-invocation?

**Hint:** no; caching may be skipped due to expressions/results. Check inputs, return values, and keys.

### Exercise M — `sync=true` does not save the DB

16 requests invoke `this.getProduct(id)`; the callee carries `@Cacheable(sync=true)`. Is only one source load guaranteed?

**Hint:** no. Bypassing advice means never entering provider coalescing. Even after fixing the call path, you still need source load budgets across keys/JVMs.

### Exercise N — Permissions on cache hit

`getProfile` checks permissions **only inside the method body**, `@Cacheable` returns directly on hit, and the key contains only profile ID. What is the risk?

**Hint:** cache hits skip method-body permission checks, risking data exposure. Enforce authorization per request at the proper boundary; reflect tenant/permissions in keys.

### Exercise O — Multi-JVM Caffeine

Redis L2 deleted product v8 after committing v9, yet JVM B still holds Caffeine v8. Is adding `@CacheEvict` on writer A enough?

**Hint:** no. Per-JVM L1s require invalidation events/reconciliation/TTLs and version barriers when consistency demands it.

### Exercise P — Finding the cause of cache bypasses

Repository QPS jumps after a refactor; Caffeine hits drop while Redis reports zero errors. Which metrics separate self-invocation from key churn?

**Hint:** proxy identity and call graphs, `CacheInterceptor` traces, `this` paths, actual cache gets/misses, key cardinality, `condition`/`unless`, write errors, and external-vs.-self tests.

## 37. Production deployment checklist

- [ ] `@EnableCaching`/caching infrastructure and `CacheManager` verified in Spring context.
- [ ] Critical cached methods invoked via **Spring-managed proxies**, never `this`.
- [ ] Services never instantiated via `new` expecting cache advice.
- [ ] Aware of JDK/CGLIB proxy mode, exposed interfaces, and injected bean types.
- [ ] Avoid `private`/`final`/`static`/constructors on methods expecting class-proxy advice.
- [ ] For Kotlin/non-public methods, verify proxy compatibility on active Spring version and bytecode.
- [ ] Never toggle `proxyTargetClass=true` expecting it to cure self-invocation.
- [ ] Prefer splitting cached readers/commands/coordinators into beans with clear responsibilities.
- [ ] If using self-injection/`AopContext`/AspectJ, document rationale, config, and integration tests.
- [ ] `@Cacheable`, `@CachePut`, and `@CacheEvict` share identical `CacheManager`, cache name, key, and tenant scope.
- [ ] Verify default `SimpleKey` and custom `String` keys never mix.
- [ ] Test SpEL `#p0`/`#p1`, `condition`/`unless` with realistic inputs/outputs.
- [ ] Null, `ABSENT`, `EMPTY`, and exceptions have distinct semantics; never cache timeouts as absent.
- [ ] Caffeine L1 and Redis L2 have explicit TTLs, capacity, versions, and metrics; never assume `CompositeCacheManager` makes a two-level cache.
- [ ] `@CacheEvict`/`@CachePut` methods never bypassed when writers mutate DB.
- [ ] Callee `@Transactional` propagation never lost to self-invocation.
- [ ] `@Async`/`@Retryable` have bounded executors/retry budgets and proxy tests.
- [ ] Never deduce advisor ordering from source annotation order.
- [ ] Post-commit invalidation/updates adhere to contract; outbox used when durable events are required.
- [ ] Stale loaders cannot regress newer versions post-invalidation; generation/fencing enforced when needed.
- [ ] Multi-JVM/region L1s receive invalidations or enforce reconciliation/version checks.
- [ ] Read-your-writes requests reject cached copies older than the committed version.
- [ ] Permissions verified at a boundary executing on **every request**, not solely inside a hit-skippable method body.
- [ ] Integration tests cover external proxies, self-invocation, eviction, transactions, async, key mismatches, and provider failures.
- [ ] Measure cache hit/miss, origin QPS, Redis/Caffeine activity, GC/CPU, p95/p99, and stale data.
- [ ] Never use raw keys, tokens, PII, or high-cardinality IDs as metric labels.

## Summary

**Spring Cache annotations operate via advice**, most commonly **Spring AOP proxies**. A controller or another bean calling `@Cacheable` through a Spring-managed proxy can receive cache hits and load from the source only when needed; however, **self-invocation** such as `this.getProduct()` skips the proxy, bypassing callee cache advice. The consequences extend beyond performance: internal `@CacheEvict` and `@CachePut` calls can fail to update caches, leaving users with stale data. The same proxy principle applies equally to `@Transactional`, `@Async`, and other advice.

Prefer **separating cached readers and coordinating services into Spring beans with explicit boundaries**, or use `CacheManager` directly for explicit operations. When diagnosing issues, distinguish **calls bypassing proxies**, **calls crossing proxies with wrong keys/conditions/providers**, and **stale caches despite running eviction**. For mutable data, verify **transaction commits, invalidation events, Caffeine L1/Redis L2, source versions, and read-your-writes**, not just hit rates. **Integration tests running through a Spring context** paired with per-endpoint metrics provide concrete proof that both latency improves and data correctness holds.
