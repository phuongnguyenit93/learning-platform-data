# Holding Strong References and Data Lifetime Boundaries

`LazyConstant<T>` defers creating a value until the first `get()` call, and then holds that content immutably. An important consequence when designing lifecycles is that **a lazy constant holds a strong reference to its content**. As long as the holder remains reachable, the content object and any objects reachable from it can also continue to exist. A lazy constant has no operations to remove, replace, reset, or expire its content.

Accordingly, `LazyConstant` is suited for values that are expensive to construct yet have a stable lifetime, such as metadata, parsers, or rule structures shared across the lifetime of a component. It is not an evicting cache, not a configuration refresh mechanism, and does not automatically manage resource closing. These differences are especially important when holding large data, tenant/session-scoped data, or objects owning threads, sockets, files, and native resources.

## 1. What Does a Strong Reference Mean?

After successful initialization, the holder retains its content via a strong reference. The garbage collector cannot reclaim the content merely because the application stops calling `get()` or no longer holds a local variable pointing directly to that content. As long as the content is reachable through the holder, it remains reachable.

If the content is an object referencing other objects, the entire object graph can be retained through strong references from the content:

```mermaid
flowchart TD
    R["GC root"] --> L["Live class loader / class"]
    L --> S["static final LazyConstant"]
    S --> C["Content object"]
    C --> M["Map / cache"]
    C --> A["Large byte[]"]
    M --> V["Related values and objects"]
```

For example, a `LazyConstant<RuleCatalog>` may hold a `RuleCatalog`, the catalog holds a `Map`, the map holds thousands of rules, and each rule holds additional metadata. Even if the application frequently uses only a few rules, all data reachable from the catalog can remain retained in memory.

This is not automatically a memory leak. If the catalog is intentionally used for the entire duration the application runs, retaining it is by design. The problem arises when the holder's lifetime exceeds the intended lifetime of the data.

## 2. Lifetime Depends on Where the Holder Is Placed

With a `static final` field, the lifetime of the content typically matches the lifetime of the class and the class loader containing that field:

```java
public final class GlobalCatalog {
    private static final LazyConstant<RuleCatalog> CATALOG =
            LazyConstant.of(RuleCatalog::loadFromDisk);

    private GlobalCatalog() {
    }

    public static RuleCatalog get() {
        return CATALOG.get();
    }
}
```

After the first call to `GlobalCatalog.get()`, `CATALOG` retains the catalog. If the class was loaded by the application class loader and that class loader remains alive, the content remains reachable too. In server applications with multiple redeployments, a static holder in a class loader that outlives a module or web application can retain data from an older deployment. For the old class loader to be collected, you must ensure no external references still hold that class loader, class, or objects of that class.

If the holder is an instance field, its lifetime can be tied to the owning object:

```java
public final class TenantContext {
    private final String tenantId;
    private final LazyConstant<TenantRules> rules;

    public TenantContext(String tenantId) {
        this.tenantId = tenantId;
        this.rules = LazyConstant.of(() -> TenantRules.load(tenantId));
    }

    public TenantRules rules() {
        return rules.get();
    }
}
```

When `TenantContext` and all other references to the holder become unreachable, both the holder and `TenantRules` become eligible for garbage collection. The garbage collector does not guarantee immediate collection. If a registry, callback, thread, or another shared object still retains `TenantContext`, the tenant-scoped data remains retained as well.

Therefore, match the holder scope to the data scope: static for truly application-wide shared data; instance for component- or tenant-scoped data; avoid placing short-lived request/session data into static holders.

## 3. The Supplier Can Also Retain an Object Graph

`LazyConstant.of(Supplier)` retains the computing function before the content is successfully initialized. A lambda can capture variables or `this`; captured objects can therefore be retained through the supplier while the holder remains uninitialized.

The following example creates a lambda capturing `this`:

```java
public final class ReportService {
    private final LargeConfiguration configuration;

    private final LazyConstant<ReportRules> rules =
            LazyConstant.of(() -> ReportRules.from(configuration));

    public ReportService(LargeConfiguration configuration) {
        this.configuration = configuration;
    }

    public ReportRules rules() {
        return rules.get();
    }
}
```

The lambda accessing `configuration` is an instance-bound lambda and can retain `ReportService` along with the object graph referenced by the service. In JDK 26, the API specifies that the holder retains the computing function at least until initialization completes successfully; an implementation note states that after success, the computing function is no longer strongly held and may become eligible for collection. If computation fails, the holder remains uninitialized and a subsequent `get()` may retry, so you should not assume the supplier and captured objects have been released.

Where appropriate, prefer suppliers that do not capture a large object or a context whose lifetime exceeds the value to be created:

```java
private static final LazyConstant<RuleCatalog> CATALOG =
        LazyConstant.of(RuleCatalog::loadDefault);
```

If configuration must be passed in, capture only small, immutable data needed for the computation. Do not capture an entire request context, session, class loader, or service container merely to extract a few values from them.

## 4. Immutable Content Binding Does Not Mean Deeply Immutable Object

A lazy constant does not allow replacing the content reference after initialization. However, the held object itself can be mutable. Example:

```java
private static final LazyConstant<List<String>> ALLOWED =
        LazyConstant.of(() -> new ArrayList<>(List.of("read", "write")));

static void addPermission(String permission) {
    ALLOWED.get().add(permission);
}
```

The holder still contains the same `List`, yet the elements inside can change. `LazyConstant` does not make `ArrayList` immutable and does not automatically synchronize mutations after initialization. Initial safe publication does not replace the synchronization rules needed for subsequent reads/writes of mutable state.

If the data must be a fixed snapshot, create an immutable copy before returning from the supplier, such as `List.copyOf(...)`, `Map.copyOf(...)`, or an immutable domain type. If the data must change over time, use a mechanism with explicit update and synchronization policies instead of trying to turn `LazyConstant` into a mutable cache cell.

An array can also be stored as content, yet the lazy constant only holds the reference to the array; this does not cause individual array elements to be constant-folded. If the goal is lazily computed element access with per-index optimization potential, evaluate suitable JDK lazy collection structures rather than placing a large array inside a `LazyConstant`.

## 5. Do Not Use LazyConstant as a Refreshable or Evicting Cache

Once content is set, there is no API to clear, reset, replace, or expire it. Accordingly, the following cases are usually unsuitable:

| Data | Why Unsuitable | Mechanism to Consider |
|---|---|---|
| Configuration needing reload when files change | Holder cannot accept a new snapshot | `AtomicReference`, `volatile`, or versioned reload mechanism |
| Tokens, credentials, or keys needing rotation | Old content cannot be replaced in the holder | Secret provider or update mechanism with explicit lifecycle |
| Caches with TTL, size limits, or eviction | Holder has no expiry/eviction | Cache with TTL and capacity policies |
| Request/session-scoped data | Static holder may retain data longer than request/session | Local variables, request scope, or session scope |
| Objects that should exist only while consumers hold references | Holder's strong reference prevents collection while holder lives | Weak-reference cache if vanishing values are acceptable |

Do not wrap `WeakReference<T>` in `LazyConstant<WeakReference<T>>` and treat it as a self-recomputing cache. The holder only retains the fixed `WeakReference` object; once the referent is collected, `get()` on the weak reference returns `null`, and `LazyConstant` will not rerun the supplier to create a new referent. If a self-repopulating cache is needed, use a cache structure designed for that purpose.

## 6. Resource-Owning Objects Require an Explicit Closing Process

A lazy constant can hold an `ExecutorService`, `HttpClient`, connection pool, file handle, or an object managing native resources. The holder does not automatically call `close()`, `shutdown()`, or release resources when the content is no longer used. Nor does it have an operation to clear the reference after the resource is closed.

If the resource lifetime matches the lifetime of a component, that component must explicitly own the shutdown and closing process:

```java
public final class ExportComponent implements AutoCloseable {
    private final LazyConstant<ExportEngine> engine =
            LazyConstant.of(ExportEngine::open);

    public void export() {
        engine.get().export();
    }

    @Override
    public void close() {
        if (engine.isInitialized()) {
            engine.get().close();
        }
    }
}
```

The example above illustrates the idea using the JDK 26 preview API: only close the engine if it has already been initialized, avoiding calling `get()` inside `close()` and accidentally creating a new engine when the component was never used. The `isInitialized()` method existed in the JDK 26 preview API; the Lazy Constants API changed in the JDK 27 preview and no longer includes this method. Thus, this illustrative code snippet is only for JDK 26 preview, not a cross-version compatible pattern.

When `close()` runs, the closed engine remains retained by the holder if `ExportComponent` is still reachable. If the component needs to be reused after closing, `LazyConstant` is unsuitable because it cannot create a new engine. If the component is no longer used, drop all references to the component so the holder and engine can become eligible for collection.

In practice, it may be simpler to construct resources in a lifecycle management layer (dependency injection container, application lifecycle, or owning component) and reserve lazy constants for data that does not need closing. Do not choose lazy initialization solely because a resource's constructor is expensive; also consider closing, retry, replacement, and shutdown.

## 7. Dependency Graphs and Lifetime of Lazy Constants

One lazy constant can depend on another lazy constant. When holder A builds an object needing a value from holder B, calling `A.get()` can trigger `B.get()` first. This dependency graph can retain all created objects from long-lived holders.

```java
private static final LazyConstant<Schema> SCHEMA =
        LazyConstant.of(Schema::load);

private static final LazyConstant<Validator> VALIDATOR =
        LazyConstant.of(() -> new Validator(SCHEMA.get()));
```

Once both are initialized, `VALIDATOR` retains `Validator`, and `Validator` may retain `Schema`; `SCHEMA` also retains `Schema` itself. Even if `VALIDATOR` is never called again, strong references remain along the graph. If there is no longer a need to retain the validator or schema, there is no operation on `LazyConstant` to detach reference edges.

Avoid direct or indirect dependency cycles. If the computing function calls back into the same holder currently initializing, JDK 26 throws `IllegalStateException` and the holder remains uninitialized. When using static initializers, examine class initialization order and inter-class dependencies to avoid circular initialization failures.

## 8. Inspecting State and Memory Retention

When investigating why memory does not drop after a component stops being used, trace reference paths from GC roots:

1. Determine whether the holder is a static field or an instance field; check whether the class loader or owner is still alive.
2. Determine whether the holder has been initialized. In JDK 26 preview, `isInitialized()` allows checking without triggering computation.
3. If uninitialized, inspect whether the computing function captures `this`, a service container, a request/session context, or large data.
4. If initialized, inspect the object graph from the content: collections, arrays, maps, callbacks, listeners, threads, class loaders, and resource wrappers.
5. Check whether any cache, registry, thread, or other static field still retains the owner/holder.
6. Verify resources are closed according to lifecycle; remember that closing a resource does not remove the content from the holder.

Heap dumps and dominator tree analysis tools help identify which holder retains the bulk of retained heap. Look for strong reference chains from GC roots to the holder and then to the content, rather than relying solely on a local variable going out of scope.

## 9. Preview Differences Between JDK 26 and JDK 27

`LazyConstant` remains a preview API in both JDK 26 and JDK 27: JDK 26 uses JEP 526 (second preview), and JDK 27 uses JEP 531 (third preview). Do not treat this as a stable API for long-term library contracts.

The computing function's lifetime has also changed:

- **JDK 26:** the holder strongly retains the computing function at least until initialization succeeds. If the supplier throws an exception, the holder stays uninitialized and a subsequent `get()` may retry; the supplier may continue retaining captured objects.
- **JDK 27:** the computing function is retained until computation finishes, even upon failure; afterward, implementation notes indicate the supplier is no longer strongly held. Unchecked failures transition the holder to an error state; subsequent `get()` calls throw `NoSuchElementException` instead of rerunning the supplier.
- **The API also changed:** `isInitialized()` and `orElse()` existed in the JDK 26 preview but were removed from the JDK 27 preview. Do not use them in code intended to compile on both versions.

To experiment with JDK 26, enable preview at both compile time and runtime using JDK 26 itself:

```bash
javac --release 26 --enable-preview -d out src/LifecycleExample.java
java --enable-preview -cp out LifecycleExample
```

With JDK 27, use JDK 27 for both steps and release level 27:

```bash
javac --release 27 --enable-preview -d out src/LifecycleExample.java
java --enable-preview -cp out LifecycleExample
```

Classes compiled with preview of one JDK release are not compatible preview artifacts for another JDK release. When upgrading, recompile, read the version-specific API, and verify supplier behavior on errors. If production systems need stable APIs, favor the holder idiom or a stable cache/lifecycle mechanism until Lazy Constants are standardized.

## 10. Key Takeaways

- A lazy constant holds a strong reference to its content; content stays reachable as long as the holder stays reachable.
- Static holders typically retain data for the class/class loader lifetime; instance holders can tie to their owner, provided no other references retain the owner.
- Content can drag along an entire large object graph. No longer calling `get()` does not cause the content to be released.
- The supplier can also retain captured objects before initialization; avoid unnecessarily capturing large contexts or owners.
- Content is immutable only at the reference level. An inner `ArrayList` or mutable object can still change and requires separate synchronization.
- There is no reset, eviction, TTL, or automatic resource closing. Use a cache or another lifecycle management mechanism for data needing refresh or release.
- `LazyConstant` is preview in JDK 26 and JDK 27; APIs and failure/supplier-retention behaviors differ across previews.

## References

- [Java SE 26 API: `LazyConstant` — strong references, content lifetime, supplier](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [Java SE 26 Core Libraries: Lazy Constants](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
- [JEP 526: Lazy Constants (Second Preview), JDK 26](https://openjdk.org/jeps/526)
- [Java SE 27 API: `LazyConstant` — third preview and supplier behavior](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [JEP 531: Lazy Constants (Third Preview), JDK 27](https://openjdk.org/jeps/531)
- [JDK 27 Release Notes: Lazy Constants (Third Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Java Language Specification: Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html)
- [Java Language Specification: Happens-before Order](https://docs.oracle.com/javase/specs/jls/se26/html/jls-17.html)
