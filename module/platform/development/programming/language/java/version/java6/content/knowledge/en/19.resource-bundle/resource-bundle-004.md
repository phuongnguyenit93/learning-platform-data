# Time-to-Live, needsReload, and Cache Management of ResourceBundle in Java

`java.util.ResourceBundle` provides a mechanism for loading multilingual (*internationalization/i18n*) content, such as UI text, error messages, and labels by `Locale`. When calling `ResourceBundle.getBundle(...)`, Java **does not necessarily re-read `.properties` files every time**: resolved bundles are typically stored in a **cache** to reduce the cost of searching, loading, and building the locale fallback chain.

If an application updates translation files at runtime, stale translations may continue to appear. Two key control points are:

- `ResourceBundle.Control.getTimeToLive(...)`: how long a bundle can stay cached **before it needs to be rechecked**;
- `ResourceBundle.Control.needsReload(...)`: once a bundle's **TTL has expired**, whether a new bundle actually needs to be loaded.

In addition, `ResourceBundle.clearCache()` and `clearCache(ClassLoader)` allow explicitly removing entries within the appropriate scope.

**Core takeaway:** TTL **is not an auto-reload timer**; TTL expiration **does not mean data immediately changes**; `needsReload() == false` can keep the old instance and reset the verification window; and `clearCache` does not mutate variables already holding references to an old bundle.

These APIs have existed since Java 6 and **still exist in Java 17+ and current JDKs**. However, there is a very important limitation for **JPMS named modules**: calling `getBundle(..., ResourceBundle.Control)` is unsupported when the caller is in a named module. The `Control` customization exercises in this lesson run on the **classpath/unnamed module** and are not presented as a direct solution for all modular setups.

## 1. Learning Objectives

After studying this lesson, you can:

1. Describe the lifecycle of a `ResourceBundle`: lookup, bundle creation, caching, TTL, change checking, and reloading.
2. Accurately explain `TTL_DONT_CACHE`, `TTL_NO_EXPIRATION_CONTROL`, TTL `0`, and positive TTLs.
3. Know when the JVM invokes `needsReload(...)`, its parameters, and the meaning of `true`/`false`.
4. Distinguish `getTimeToLive` from `newBundle`, especially the `reload` parameter.
5. Use `clearCache()` and `clearCache(ClassLoader)` mindfully with respect to scope, stale references, and performance.
6. Test a real `Control` **without waiting on wall-clock timers or modifying file timestamps**, producing deterministic results on Java 17+.
7. Choose an appropriate cache policy for immutable resources in JARs, mutable translation files, and multithreaded services.
8. Avoid misusing `Control` in named modules, leaking classloaders, or overloading I/O with overly aggressive reload policies.

## 2. ResourceBundle: From Locale to Data and Cache

Suppose a classpath project has these resources:

```text
src/main/resources/messages/Labels.properties
src/main/resources/messages/Labels_vi.properties
src/main/resources/messages/Labels_en.properties
```

Illustrative contents:

```properties
# messages/Labels.properties
greeting=Hello
cancel=Cancel
```

```properties
# messages/Labels_vi.properties
greeting=Xin chào
cancel=Hủy
```

Java code reading translations:

```java
import java.util.Locale;
import java.util.ResourceBundle;

// Snippet placed in main/method of an application:
ResourceBundle labels = ResourceBundle.getBundle(
        "messages.Labels", Locale.forLanguageTag("vi"));
String greeting = labels.getString("greeting");
System.out.println(greeting); // Xin chào, if resources are placed on the classpath properly
```

In `getBundle("messages.Labels", locale)`, Java finds the translation matching the requested locale along with necessary candidates and fallbacks. It can construct a **parent chain** so a key missing from a specialized translation falls back to the base bundle.

### What Is Cached?

Bundles created by `getBundle` are **cached by default**, because locating source files, instantiating bundles, and building the parent chain incur overhead. Caching lets subsequent requests reuse data instead of reloading unnecessarily.

In the classpath/unnamed-module workflow of this lesson, cache lookup identity involves **base name, locale, and classloader**. Do not assume two classloaders or two named modules share a single cache entry. Switching how bundles are created using two different `Control` instances for the same base/locale/loader **can still be affected by existing cache entries**; do not mix format/fallback policies haphazardly.

Key characteristics:

- A resolved bundle may hold a `ResourceBundle` instance and its parent chain.
- **Nonexistent** bundle candidates may also be recorded via a *negative cache entry* to avoid futile repeated lookups, subject to the corresponding expiration rules.
- The cache **does not unconditionally pin every bundle forever**: the runtime may evict cache entries under memory pressure.
- `ResourceBundle.getBundle` is where TTL and refresh apply. Calling `bundle.getString(...)` on **an instance you already hold** does not trigger a new `getBundle` lookup.
- Editing a file on disk or changing `Locale.getDefault()` does not automatically update existing `ResourceBundle` variables.

## 3. Four TTL Modes and Their Exact Meanings

`ResourceBundle.Control.getTimeToLive(String baseName, Locale locale)` returns a `long`. Valid values are:

| Value | Meaning | When Appropriate |
| --- | --- | --- |
| `TTL_NO_EXPIRATION_CONTROL` | **No expiration control**: entries are cached and never time-checked by TTL. | Relatively immutable bundles, such as translations packaged in a release. |
| `TTL_DONT_CACHE` | **Do not cache** loaded bundles. | Certain tests or data sources requiring no caching; high loading cost. |
| `0L` | Cache, but **check expiration on every retrieval via `getBundle`**. | Tests, or systems needing prompt detection of new versions while accepting check cost. |
| Positive integer, e.g., `30_000L` | Cache and do not recheck the source within that TTL, in **milliseconds**. | Updatable translations where a ~30-second check delay is acceptable. |

**These are two distinct constants**, not a single generic "TTL = 0". Always use the constant names `ResourceBundle.Control.TTL_DONT_CACHE` and `TTL_NO_EXPIRATION_CONTROL`; do not hard-code negative numbers in application code. Negative values other than these two constants are invalid per the API contract.

**By default**, `ResourceBundle.Control.getTimeToLive` returns `TTL_NO_EXPIRATION_CONTROL`.

### TTL Is Not "Maximum Lifetime of an Object"

With a 30-second TTL:

1. A `getBundle` call loads the bundle at 10:00:00.
2. Subsequent `getBundle` calls before TTL expires normally reuse the cache **without calling `needsReload`**.
3. After TTL expires, **the next `getBundle` call** gets the chance to invoke `needsReload`.
4. If the source is **unchanged** and `needsReload` returns `false`, the old entry can continue being used with a refreshed TTL.
5. If it returns `true`, the cache evicts the old entry and the system attempts to call `newBundle` to create a fresh one.

No background timer is promised by `ResourceBundle.Control` to fire right at the expiration mark. If no new requests arrive, checking may not happen at all.

A very long TTL **does not lock objects in RAM**; the JVM can still evict cache entries under memory pressure. Conversely, an object held by application variables/fields **is not destroyed** simply because `ResourceBundle`'s cache removed that entry.

## 4. When Is `needsReload` Called?

Current signature:

```java
public boolean needsReload(
        String baseName,
        Locale locale,
        String format,
        ClassLoader loader,
        ResourceBundle bundle,
        long loadTime)
```

Parameter breakdown:

| Parameter | Description |
| --- | --- |
| `baseName` | Base name of the bundle family, such as `"messages.Labels"`. |
| `locale` | Locale of the bundle being checked, possibly `Locale.ROOT`. |
| `format` | Source format used, e.g., `"java.class"` or `"java.properties"`. |
| `loader` | `ClassLoader` used to find/load the bundle on the classpath. |
| `bundle` | **Cached instance whose TTL has expired** that needs validity verification. |
| `loadTime` | Time when the bundle was created/placed in cache, in **milliseconds since epoch**. |

`needsReload` returns:

- `true`: the old bundle is no longer valid; `getBundle` discards the cache entry and proceeds to reload.
- `false`: the bundle is still valid; `getBundle` can keep using the cached bundle and reset the next check deadline per TTL.
- The API may throw errors if parameters are invalid; when overriding, handle source data/exceptions consistently with build/runtime requirements.

**Easily missed detail:** `getBundle` calls `needsReload` on **the `Control` object passed in the current call**, not necessarily the same Control object used when the bundle was first loaded. Therefore, `Control` should be designed with a stable, thread-safe policy; do not mix Controls with incompatible formats/fallbacks on the same cache region.

### 4.1. Default Behavior of `needsReload`

The default implementation for standard sources compares `loadTime` against the **last-modified timestamp** of the bundle source. If it determines the source was modified after the bundle was loaded, it returns `true`; otherwise `false`.

This implies:

- TTL expires while the file is unchanged → `needsReload` may return `false`.
- File changed after the bundle was loaded → if metadata/modification time changed and the implementation sees the right source, it may return `true`.
- Coarse filesystem timestamp granularity, resources inside a JAR, remote/virtual filesystems, or `URLConnection` caching can prevent change detection from behaving as expected.
- Last-modified is not a *distributed invalidation* mechanism or an absolute guarantee that the source is unchanged; it is merely one verification heuristic.

**`needsReload` does not modify files, mutate the contents of an existing instance, or decide when `getBundle` will be called next.**

### 4.2. Do Not Confuse TTL 0 with `TTL_DONT_CACHE`

With `TTL=0`, a bundle **can still be cached**, only requiring verification on each `getBundle` access. If `needsReload(...) == false`, the next call can return **the exact same old instance**.

With `TTL_DONT_CACHE`, the runtime **does not place the loaded bundle into the cache**, so subsequent `getBundle` calls may invoke `newBundle` to create a new object. `needsReload` is not the primary mechanism in this mode, because there is no expired cached entry to verify.

This is the most important performance distinction: `TTL=0` spends effort checking for changes **while avoiding rebuilding the bundle**, whereas no-cache may incur full read/parse/instantiation work repeatedly.

## 5. `newBundle`, `reload=true`, and Actual File Loading

Signature of the bundle creation callback:

```java
public ResourceBundle newBundle(
        String baseName,
        Locale locale,
        String format,
        ClassLoader loader,
        boolean reload)
        throws IllegalAccessException, InstantiationException, IOException
```

- `newBundle` is called when `ResourceBundle.getBundle` needs a bundle not yet in the cache, or when the old bundle is no longer valid.
- `reload == true` indicates a reload after an entry expired; do not ignore this flag if the underlying source has its own caching layer.
- When `format == "java.properties"`, the default implementation uses `URL`/`URLConnection` and **disables caching on the underlying connection** when `reload==true`. This prevents re-reading stale data cached at the URL layer.
- When `format == "java.class"`, the default implementation **does not use the `reload` flag to reload class definitions**. A classloader generally cannot "swap" an already-loaded class for a new one merely because TTL expired.
- For custom formats or bundles from DB/API, the author of `newBundle` is responsible for reading the accurate data version and handling I/O errors.

If the goal is hot-reloading text resources, **properties-based bundles** are usually more suitable than class-based bundles. If translations are baked into the application JAR, the reliable operational strategy is **deploying a new version/restarting or swapping classloaders**, not assuming you can overwrite a JAR in place and have the JVM pick it up.

## 6. Complete Java 17+ Example: TTL 0, needsReload, clearCache, and Both TTL Constants

The following example uses an **in-memory simulated bundle** with data versioned by an `AtomicInteger`. It intentionally **avoids `Thread.sleep`, file mtime, or wall-clock timers** so results stay deterministic across IDEs, CI, and JDKs. Data still flows through the real `ResourceBundle.getBundle` and `ResourceBundle.Control` APIs.

A `VersionControl` has these components:

- `revision`: simulated source version (1 → 2).
- `loads`: counts how many times `newBundle` created a bundle.
- `checks`: counts how many times `needsReload` was called.
- `ttl`: the cache mode being tested.

`SnapshotBundle` captures the version value at creation time. If the simulated source changes revision, the old object **does not change on its own**.

### 6.1. Create `ResourceBundleCacheDemo.java`

```java
import java.io.IOException;
import java.util.List;
import java.util.ListResourceBundle;
import java.util.Locale;
import java.util.ResourceBundle;
import java.util.concurrent.atomic.AtomicInteger;

public final class ResourceBundleCacheDemo {
    private static final String BASE = "demo.Messages";

    private static final class SnapshotBundle extends ListResourceBundle {
        private final int revision;

        SnapshotBundle(int revision) {
            this.revision = revision;
        }

        @Override
        protected Object[][] getContents() {
            return new Object[][] {{"label", "version-" + revision}};
        }
    }

    private static final class VersionControl extends ResourceBundle.Control {
        final AtomicInteger revision = new AtomicInteger(1);
        final AtomicInteger loads = new AtomicInteger();
        final AtomicInteger checks = new AtomicInteger();
        final long ttl;

        VersionControl(long ttl) {
            this.ttl = ttl;
        }

        @Override
        public List<String> getFormats(String baseName) {
            return FORMAT_CLASS;
        }

        @Override
        public List<Locale> getCandidateLocales(String baseName, Locale locale) {
            return List.of(Locale.ROOT);
        }

        @Override
        public Locale getFallbackLocale(String baseName, Locale locale) {
            return null;
        }

        @Override
        public long getTimeToLive(String baseName, Locale locale) {
            return ttl;
        }

        @Override
        public boolean needsReload(String baseName, Locale locale, String format,
                ClassLoader loader, ResourceBundle bundle, long loadTime) {
            checks.incrementAndGet();
            return ((SnapshotBundle) bundle).revision != revision.get();
        }

        @Override
        public ResourceBundle newBundle(String baseName, Locale locale,
                String format, ClassLoader loader, boolean reload)
                throws IllegalAccessException, InstantiationException, IOException {
            loads.incrementAndGet();
            return new SnapshotBundle(revision.get());
        }
    }

    private static ResourceBundle get(VersionControl control, ClassLoader loader) {
        return ResourceBundle.getBundle(BASE, Locale.ROOT, loader, control);
    }

    public static void main(String[] args) {
        ClassLoader loader = ResourceBundleCacheDemo.class.getClassLoader();
        ResourceBundle.clearCache(loader);

        VersionControl ttlZero = new VersionControl(0);
        ResourceBundle first = get(ttlZero, loader);
        ResourceBundle same = get(ttlZero, loader);
        System.out.println("first=" + first.getString("label"));
        System.out.println("sameInstance=" + (first == same));
        System.out.println("initialChecks=" + ttlZero.checks.get());

        ttlZero.revision.set(2);
        ResourceBundle updated = get(ttlZero, loader);
        System.out.println("afterChange=" + updated.getString("label"));
        System.out.println("reloaded=" + (first != updated));
        System.out.println("checksAfterChange=" + ttlZero.checks.get());
        System.out.println("loadsAfterChange=" + ttlZero.loads.get());

        ResourceBundle.clearCache(loader);
        ResourceBundle afterClear = get(ttlZero, loader);
        System.out.println("afterClearNew=" + (updated != afterClear));
        System.out.println("loadsAfterClear=" + ttlZero.loads.get());

        ResourceBundle.clearCache(loader);
        VersionControl neverExpire =
                new VersionControl(ResourceBundle.Control.TTL_NO_EXPIRATION_CONTROL);
        ResourceBundle stable = get(neverExpire, loader);
        neverExpire.revision.set(2);
        ResourceBundle stableAgain = get(neverExpire, loader);
        System.out.println("noExpirationSame=" + (stable == stableAgain));
        System.out.println("noExpirationValue=" + stableAgain.getString("label"));
        System.out.println("noExpirationChecks=" + neverExpire.checks.get());

        ResourceBundle.clearCache(loader);
        VersionControl dontCache =
                new VersionControl(ResourceBundle.Control.TTL_DONT_CACHE);
        ResourceBundle uncachedOne = get(dontCache, loader);
        ResourceBundle uncachedTwo = get(dontCache, loader);
        System.out.println("dontCacheDifferent=" + (uncachedOne != uncachedTwo));
        System.out.println("dontCacheLoads=" + dontCache.loads.get());
        System.out.println("dontCacheChecks=" + dontCache.checks.get());

        ResourceBundle.clearCache(loader);
    }
}
```

### 6.2. Compile and Run

In a directory containing only this file:

```bash
javac --release 17 -encoding UTF-8 ResourceBundleCacheDemo.java
java ResourceBundleCacheDemo
```

**Full stdout — verified empirically with `javac/java` on JDK 24:**

```text
first=version-1
sameInstance=true
initialChecks=1
afterChange=version-2
reloaded=true
checksAfterChange=2
loadsAfterChange=2
afterClearNew=true
loadsAfterClear=3
noExpirationSame=true
noExpirationValue=version-1
noExpirationChecks=0
dontCacheDifferent=true
dontCacheLoads=2
dontCacheChecks=0
```

The example **does not require `Messages.properties` on disk**. `VersionControl.newBundle` returns `SnapshotBundle` directly, while `BASE` serves as the identity for cache testing. It runs on the **classpath/unnamed module** because `getBundle(..., Control)` is not supported when the caller is a named module.

### 6.3. Analyzing the 15 Output Lines

**TTL = 0, source unchanged:**

- `first=version-1`: the first `newBundle` creates the snapshot.
- `sameInstance=true`: the second `getBundle` calls `needsReload`, sees revision is still 1, and continues reusing the **same instance**.
- `initialChecks=1`: one verification occurred; TTL 0 does not force a reload.

**TTL = 0, source changes version:**

- `ttlZero.revision.set(2)` simulates a source modification.
- The next `getBundle` calls `needsReload`; comparing the old bundle's revision against the new source differs, returning `true`.
- `afterChange=version-2` and `reloaded=true`: a new instance was created.
- `checksAfterChange=2`, `loadsAfterChange=2`: a total of two checks and two bundle creations occurred.

**Explicit `clearCache(loader)`:**

- `afterClearNew=true`: the `getBundle` after clearing returns a new object even though the source did not change.
- `loadsAfterClear=3`: no waiting on TTL; a third load occurred.
- **Variable `updated` still points to the old object** if code retains it. Cache invalidation does not force already-distributed variables to update.

**No expiration control:**

- With `TTL_NO_EXPIRATION_CONTROL`, even when the simulated source changes from 1 to 2, `noExpirationSame=true` and `noExpirationValue=version-1`.
- `noExpirationChecks=0`: no TTL validation occurred on the second lookup.

**No caching:**

- `TTL_DONT_CACHE` prevents two retrievals from sharing an instance: `dontCacheDifferent=true`.
- `dontCacheLoads=2`, `dontCacheChecks=0`: loaded twice, with no expired cached entry to check.

### 6.4. Why Does the Example Use `AtomicInteger`?

`AtomicInteger` guarantees counters update safely with atomic operations if `Control` is accessed concurrently. This is not a complete multithreaded caching system: the simulated source and other state must be managed consistently. `ResourceBundle.Control` **may be invoked concurrently by different threads without synchronization by `getBundle` around callbacks**, so custom `Control` classes need to be thread-safe.

The demo uses a single thread, but employs `AtomicInteger` to demonstrate storing revision/counters without relying on global static variables. Cache cleanup at the end does not alter old objects still held by code.

## 7. Practical TTL Configuration for `.properties` Files

With a `messages/Labels.properties` resource set as in Section 2, if an application runs on the **classpath** and wants to recheck the source roughly every 30 seconds, you can override `getTimeToLive` while **keeping the default `needsReload`**:

```java
import java.util.List;
import java.util.Locale;
import java.util.ResourceBundle;

public final class PropertiesTtlControl extends ResourceBundle.Control {
    @Override
    public List<String> getFormats(String baseName) {
        return FORMAT_PROPERTIES;
    }

    @Override
    public long getTimeToLive(String baseName, Locale locale) {
        return 30_000L; // 30 seconds: verify afterward on the next getBundle call
    }
}
```

This is a **standalone class compilable on Java 17+**, without `main`; used in a classpath application:

```java
// Integration snippet inside an application method/class:
ClassLoader loader = Thread.currentThread().getContextClassLoader();
ResourceBundle labels = ResourceBundle.getBundle(
        "messages.Labels",
        Locale.forLanguageTag("vi"),
        loader,
        new PropertiesTtlControl());
String text = labels.getString("greeting");
```

**Important notes:**

1. `FORMAT_PROPERTIES` looks only for `.properties` files, avoiding conflicts with same-named class-based bundles.
2. Only after ~30 seconds **and when code calls `getBundle` again** does the cache verify source data. There is no background timer refreshing automatically when the service makes no calls.
3. The default `needsReload` compares last-modified timestamp against load time. If the source lacks a reliable timestamp or sits inside an unchanged JAR, reload may not detect changes as intended.
4. If `needsReload` returns `true`, the default `newBundle` for property-based formats honors the `reload` flag and disables `URLConnection` caching appropriately.
5. If code caches `labels` in a singleton and only calls `labels.getString`, it **never calls `getBundle` again**, so TTL never takes effect.
6. The context classloader in the example must be **non-null and point to the right source**. In servers/plugins/containers, use the classloader designed by the system for bundles rather than grabbing an arbitrary loader that does not own the resources.
7. Do not instantiate a new `PropertiesTtlControl` with different format/TTL policies and expect old cache entries to stay isolated. Existing cache entries can still affect subsequent `getBundle` calls.

For resources packaged inside an immutable JAR, customizing TTL to support live file edits rarely offers practical value. For resources meant to be edited while the application runs, consider placing them in an **application-controlled filesystem location** and designing an explicit loader/versioning scheme rather than writing directly into a deployed JAR.

## 8. When Should You Override `needsReload` Yourself?

The default last-modified check does not always suit the data source:

- Bundles come from a database/API with no file mtime.
- The source has a **version number**, `ETag`, or dedicated checksum.
- The source resides in object storage or a mounted filesystem with unreliable timestamp metadata.
- Version distribution rules across multiple hosts must avoid depending on individual host clocks.

A custom `needsReload` can compare the bundle's version with the source version, similar to the demo. When using metadata in a real system, code typically needs to:

1. Fetch relatively lightweight metadata (version, ETag) instead of downloading the entire payload.
2. Compare against the version held by the current bundle.
3. Return `true` only when they genuinely differ.
4. `newBundle` must actually load the snapshot matching the new version, rather than returning stale content retained by an HTTP/cache layer.
5. Handle I/O failures, timeouts, retry/backoff, and inconsistent data with an explicit policy.
6. Bound check frequency with an appropriate TTL; avoid calling metadata endpoints on every request unnecessarily.

### 8.1. Do Not Treat `loadTime` as "Source Update Time"

`loadTime` is when the bundle was loaded/inserted into the cache, **not** the timestamp currently held by the data source. With DB/API sources, use an **actual source** version/timestamp if available. Checking `System.currentTimeMillis() - loadTime > X` inside `needsReload` only tests snapshot age, not whether data changed. If you want to reload after every TTL interval regardless of source changes, state explicitly that this is a *forced refresh* policy, which can increase load significantly.

### 8.2. Error-Handling Principles When Checking Sources

- A metadata endpoint timeout does not mean the version changed; if choosing to reuse the old bundle (*stale-if-error*), the application must accept the risk of showing older translations and log with monitoring.
- For security/access-control data, never apply stale-if-error by default; ResourceBundle is meant for display text, not access policies.
- `needsReload` does not declare checked `throws IOException`, so if a check fails, you must decide between throwing an unchecked exception or retaining the old bundle with logging rather than silently swallowing every failure.
- `newBundle` can throw `IOException` and its declared checked exceptions. Let callers detect refresh failures or apply a defined fallback; do not turn data errors into empty strings.
- If new data has format errors, choose between failing fast, keeping the last verified snapshot, or rolling back at the source; raw ResourceBundle TTL is not a complete versioned-config deployment system.

## 9. `clearCache`: Explicitly Evicting Entries Without Waiting for TTL

Two methods:

```java
ResourceBundle.clearCache();
ResourceBundle.clearCache(loader);
```

- `clearCache()`: removes bundles from the cache within **the caller's module scope** per the current API contract. Do not describe it as clearing all caches across every application/JVM.
- `clearCache(ClassLoader loader)`: removes bundles associated with **the specified classloader**. Passing `null` is invalid.
- Both methods are static and return `void`; they do not modify file contents, force consumers to drop held `ResourceBundle` references, or guarantee synchronized refreshes across related components.
- Calling `getBundle` again after clearing requires the runtime to reload/re-resolve needed entries, which can cause an I/O/CPU spike.
- `clearCache` is also valuable in **tests** when each test needs a clean cache state, though caution is needed if tests run in parallel sharing the same classloader.

### When Should You Clear?

| Situation | Should You Call `clearCache`? |
| --- | --- |
| Operator triggers reload after updating translations | Possibly, if classloader/bundle scope is controlled; replace old references with new `getBundle` results. |
| Replacing files inside an immutable JAR without replacing classloader | Clearing cache does not guarantee loading new content; a proper deployment plan is needed. |
| Batch import of multiple resource versions | Possibly after publishing the new snapshot, while accounting for thread synchronization and source consistency. |
| Every HTTP request | Usually **no**; causes costly reloads and negates caching benefits. |
| Test isolation | Can use `clearCache(loader)` with a test-dedicated loader; avoid affecting other suites. |
| Hot-reload with named modules | Do not use `Control` directly from named modules; design a JPMS provider/cache strategy. |

### Stale References and Memory Leaks

`ResourceBundle.clearCache(loader)` only removes **cache entries**. If the application still holds a variable:

```java
ResourceBundle oldLabels = ResourceBundle.getBundle("messages.Labels", locale);
// ... clearCache(loader) ...
String stillOld = oldLabels.getString("greeting");
```

then `oldLabels` is the **old object** and can keep reading old values. This snippet illustrates the concept and is not a standalone program: `locale` and `loader` must be supplied by the application.

If a server holds a `ResourceBundle`, `ClassLoader`, metadata, or references in a static singleton longer than a plugin/webapp's lifecycle, the old classloader may not be garbage-collected. Do not assume ResourceBundle's cache is the only leak source. Inspect **the entire application and libraries**, classloader contexts, thread-locals, and other caches. Simply calling `clearCache` is insufficient if external references remain.

## 10. Locale Fallback, Parent Chain, and Negative Caching

A call:

```java
ResourceBundle rb = ResourceBundle.getBundle(
        "messages.Labels", Locale.forLanguageTag("vi-VN"));
```

can involve multiple candidate bundles:

```text
messages.Labels_vi_VN
       |
       v
messages.Labels_vi
       |
       v
messages.Labels
```

This **illustrates the candidate/parent chain when those corresponding bundles exist**. In practice, `ResourceBundle.Control.getCandidateLocales` and `getFallbackLocale` determine candidates/fallbacks; default JVM locale fallback may also apply. Do not assume every lookup always loads exactly those three files.

Implications for caching:

- Parent bundles can have their own entries/TTLs. Even when a child is valid, the parent chain must be accounted for when determining the returned bundle.
- A key absent from a child may be read from a parent; updating a parent does not mean an already-held child instance automatically reflects the change if its parent chain still points to the old object.
- When a candidate previously **had no file**, the JVM may record a "not found" entry to reduce repeated load attempts; this also follows expiration rules.
- Adding a new translation file at runtime is not necessarily recognized immediately if a negative cache entry still exists or no `getBundle` call has triggered a check.
- Changing `Locale.getDefault()` can affect the fallback strategy of subsequent lookups; it does not modify `ResourceBundle` instances already held by the application.

When diagnosing "just added `Labels_vi_VN.properties` and the app isn't using it yet," do not look only at the `vi_VN` TTL: inspect the classloader, resource path, negative cache, parent/fallback, and whether the app calls `getBundle` again.

## 11. Named Modules: Important Limitation of `ResourceBundle.Control`

**`ResourceBundle.Control` has not been removed from Java**, but **is not supported for `ResourceBundle.getBundle` calls accepting `Control` when the caller is a named module**. Java throws `UnsupportedOperationException` in this case per the current API.

This matters because:

- The demo in Section 6 and `PropertiesTtlControl` in Section 7 run in the **unnamed module** via the classpath.
- If you move the example into a `module-info.java` application and call `getBundle(..., control)` from a named module, you cannot assume the code will keep working.
- In JPMS, look into `ResourceBundleProvider`, `ResourceBundle.getBundle(baseName, locale, module)`, and module package/resource encapsulation rules.
- `ResourceBundleControlProvider`, which customizes default handling, is also ignored in named modules.
- `ResourceBundleProvider` is the supported path for providing bundle sources in modules, though **it is not a one-to-one mirror of every callback/TTL hook on `Control`**. If hot reload is needed with providers, applications typically design their own data/cache/provider lifecycle.
- Open/closed module packages affect resource lookup; a translation being "in the JAR" does not mean APIs from every module are allowed to read it.

Practical approach: **know your deployment model**. In classpath-based Java applications or modernized tools that are not modularized, Control remains appropriate. With JPMS named modules, do not try to work around `UnsupportedOperationException` via casts or wrappers; design around providers and module resources from the start.

## 12. Performance: How to Choose a TTL

| Source Characteristic | Usually Suitable TTL/Policy | Trade-off |
| --- | --- | --- |
| Immutable translations packaged with app | `TTL_NO_EXPIRATION_CONTROL`/default | Fast, but requires deploying a new build to refresh content. |
| External resource files updated occasionally | Positive TTL such as `30_000L` or `60_000L` | Reduces I/O checks; update delay up to first request after expiry. |
| Tests needing immediate translation updates | `0L` + version/metadata-based `needsReload` | Checks every lookup; better for tests than high-throughput hot paths. |
| Caching must be bypassed completely | `TTL_DONT_CACHE` | Avoids stale cached objects but increases load/parse and I/O cost. |
| Translation data fetched from API | Positive TTL + version/ETag check + `newBundle` with explicit cache policy | Requires timeouts/backoff/monitoring; not just overriding a single method. |

There is no single default TTL optimal for every system. Estimate:

- Frequency of translation access on the request path;
- Cost of metadata checks versus loading the full bundle;
- Acceptable update latency;
- Language variety and number of bundles/parents;
- Classloader and service cache scope;
- Number of application replicas (per-process TTLs are **not synchronized** with each other);
- I/O error rates and tolerance for stale content.

**TTL does not provide consistency across multiple JVMs.** In multi-replica deployments, use version publishing, invalidation events, or rolling deployments so instances reload under a shared contract rather than treating millisecond values as a strict SLA.

## 13. Thread Safety and Consistency

`ResourceBundle.Control` can be called by multiple threads. The API does not promise synchronization around every callback you implement. Therefore:

1. Keep configurations like TTL or formats **immutable** whenever possible.
2. For mutable version state, use synchronization, atomic values, or tightly managed snapshots.
3. Do not write to a non-thread-safe `HashMap` from callbacks if the same Control object is shared concurrently without protection.
4. When loading bundles from multiple sources, ensure snapshots are built consistently between version metadata and resource content; avoid cases where `needsReload` sees version B while `newBundle` reads version C mid-update.
5. Do not store mutable data structures inside `ListResourceBundle.getContents()` and mutate them directly while multiple threads read.
6. Define a policy when reload fails: errors should be surfaced properly, or the last known-good version retained per an explicit strategy. Avoid uncontrolled refresh loops.
7. Minimize races between source updates and cache invalidation in multithreaded environments. `clearCache` is not equivalent to a system-wide transaction.
8. For UI/localization, if one request needs consistent text throughout its execution, acquire **a single bundle snapshot** for that request rather than re-fetching bundles before every key and potentially mixing two translation versions.

A useful pattern is passing the selected `ResourceBundle` into the message-rendering layer for **a single request**. On the next request, the controller can call `getBundle` again to check TTL; if the old object is returned, it is a consistent snapshot; if reloaded, the new version is used. Never store an entire bundle instance permanently in a static field if the system genuinely needs hot reload.

## 14. Testing Properly

### 14.1. Separate Behavioral Tests from Wall-Clock Tests

**Time-independent unit tests** like Section 6 should verify:

- The first `getBundle` calls `newBundle` to load.
- With TTL = 0 and unchanged version, `needsReload` runs yet the same instance is reused.
- When revision changes, `needsReload` returns `true` and a new instance is created.
- `clearCache(loader)` causes the next load to produce a different object.
- `TTL_NO_EXPIRATION_CONTROL` does not call `needsReload` merely because the source changed.
- `TTL_DONT_CACHE` produces two separate loads.

**Integration tests with `.properties` files** should verify:

- Files are placed on the right classpath and bundle names/locales match.
- Last-modified timestamps change distinctly enough for the filesystem in use.
- `getBundle` verifies the source after TTL expires, not before expiry.
- New data is read when reload actually occurs.
- No stale references are retained in components expected to see new data.
- If sources are in a JAR, update expectations are managed via deployment/classloaders rather than "editing files inside a JAR".

Do not write a fast test relying on `Thread.sleep(30)` to assert that a 30 ms TTL has expired across every OS/CI. Schedulers, filesystem mtime granularity, GC, and VM pauses cause flaky tests. Prefer deterministic testing or controlled clock/file fixtures.

### 14.2. Essential QA Scenarios

| Scenario | Result to Verify |
| --- | --- |
| Positive TTL still valid | `needsReload` is not called prematurely. |
| Positive TTL expired, source unchanged | `needsReload=false` → keeps cached instance and resets deadline. |
| Positive TTL expired, source changed | `needsReload=true` → `newBundle` supplies new snapshot. |
| TTL 0, source unchanged | Validation runs, **no** new instance needed. |
| TTL 0, source changed | After new lookup, receives new instance/value. |
| `TTL_DONT_CACHE` | Loaded bundle instances are not reused from cache. |
| `TTL_NO_EXPIRATION_CONTROL` | Does not auto-refresh on elapsed time; test `clearCache` separately. |
| `clearCache(ClassLoader)` | Only the target loader is invalidated; old references remain intact. |
| Bundle previously absent, later added | Negative cache does not block resource permanently once an appropriate refresh policy applies. |
| Child/parent fallback | After parent changes, fallback keys update when the new chain forms. |
| Two threads calling `getBundle` concurrently | Control state does not race, lose counters, or produce corrupt data. |
| Named-module caller | `getBundle(..., Control)` cannot be used; use JPMS-appropriate mechanism. |
| Source error/unreadable | Clear error signal/monitoring, not fabricated empty strings. |

## 15. Common Pitfalls

| Misconception / Error | Why It Is Wrong | Fix |
| --- | --- | --- |
| "With a 30s TTL, Java auto-loads at second 30." | TTL is only checked when `getBundle` is called again. | Design on-demand refresh or an external scheduler if proactive loading is needed. |
| "TTL=0 means no caching." | TTL=0 still retains the instance if `needsReload=false`. | Use `TTL_DONT_CACHE` when intending to disable caching. |
| "TTL expiration means the bundle must reload." | `needsReload` is a separate validation step. | Distinguish expiry/validation from reload. |
| "`needsReload` returning true mutates the in-use object." | Objects already handed to callers are separate references and do not auto-update. | Re-fetch via `getBundle` and swap references in the owning layer. |
| "Calling `clearCache` updates all clients." | It only removes cache entries in scope, not old references. | Coordinate client lifecycle/refresh. |
| Using `TTL_NO_EXPIRATION_CONTROL` while expecting hot reload | Default never revalidates on TTL. | Choose a positive TTL + appropriate `needsReload` or explicit invalidation. |
| Overriding `needsReload` while leaving `getTimeToLive` at default | Default never expires → callback may never run. | Override TTL alongside the validation policy. |
| Unconditional `needsReload = true` | Every TTL expiration triggers a full reload, causing high I/O. | Compare actual source revision/ETag/timestamp. |
| Switching `Control`/formats without considering old cache | Cache does not treat every Control instance as a separate namespace. | Use a consistent policy; clear within scope if switching intentionally. |
| Expecting class-based bundles to "reload the class" via TTL | Classloaders do not replace an already-loaded class definition just because `getBundle` ran. | Store resource data externally or reload classloader/redeploy. |
| Editing `.properties` inside a JAR and expecting the JVM to read new data | JAR and URL caching/metadata can mask changes. | Replace the artifact via a proper deployment strategy. |
| Ignoring negative caching | Missing bundles can also be cached as markers. | Test adding/removing locale resources alongside TTL/cache refresh. |
| Checking TTL only for the requested locale | Parents/fallbacks also have caches/expirations. | Verify both candidate bundles and the parent chain. |
| Clearing cache on the wrong loader | Bundles on another loader retain their entries. | Identify the exact classloader and module boundary. |
| Calling `clearCache` on every request | Defeats caching and increases allocations/I/O. | Invalidate only on intentional publishes/updates. |
| Calling `getBundle(..., Control)` in a named module | Unsupported by API; may throw `UnsupportedOperationException`. | Use providers/module-aware loading + an appropriate cache strategy. |
| Writing a Control with unsynchronized mutable state | `ResourceBundle` does not lock callbacks for you. | Use immutable config, atomics/synchronization, and integration tests. |
| Logging raw translation data containing secrets | Bundles are not secret stores. | Never store tokens/passwords in ResourceBundle; control logging and access. |

## 16. Architectural Strategy: What Should Your Application Choose?

### 16.1. Web/Desktop Applications with Translations Released Alongside Code

If `.properties` files are built into the JAR and only change per release, **leaving default caching enabled** is usually best. Rather than building complex hot reload, updating content by deploying a new version is simpler and more reliable.

### 16.2. Tools Editing Translations at Runtime

If operators genuinely edit `.properties` files outside the running artifact, you need:

- A reliable source location visible to the classloader/file manager;
- A TTL matching required update latency;
- A reliable `needsReload` check, either default timestamps or custom version checking;
- A `newBundle` mechanism that reads the new version;
- Consumers calling `getBundle` again and swapping references to see new data;
- Documented behavior when files are missing or malformed.

### 16.3. i18n Services Backed by a Database or API

In this model, `Control` can act as **a classpath adapter** but should not be forced into acting as a distributed cache. Many systems fit better with a dedicated cache/provider featuring versioning, async refresh, metrics, timeouts, and fallbacks. When running JPMS named modules, use `ResourceBundleProvider` and module-aware resource access rather than `Control` directly.

### 16.4. Do Not Use ResourceBundle for Secret Configuration or Security Policies

Multilingual translations are display data. ResourceBundle TTLs do not guarantee timely **permission revocation**, **secret rotation**, or security policy updates. Never apply translation stale-if-error behavior to credentials or authorization rules.

## 17. Implementation Checklist

- [ ] Know whether the bundle runs in **classpath/unnamed module or JPMS named module**?
- [ ] Identified the exact base name, locale, classloader/module, and parent fallback?
- [ ] Determined whether `.properties` files are immutable in the artifact or edited at runtime?
- [ ] Understand the default `TTL_NO_EXPIRATION_CONTROL` and chose a TTL matching real goals?
- [ ] Clearly distinguish TTL=0, positive TTL, `TTL_DONT_CACHE`, and `TTL_NO_EXPIRATION_CONTROL`?
- [ ] If revalidation is needed, overrode `getTimeToLive` alongside `needsReload` or the proper default mechanism?
- [ ] Know that `needsReload` is only called **after expiry** during `getBundle`?
- [ ] If using a custom `newBundle`, handled the `reload` flag and source-layer caches?
- [ ] If relying on file mtime, verified timestamp granularity and filesystem/JAR behavior?
- [ ] Do consumers re-fetch via `getBundle` to observe new snapshots rather than holding old bundles forever?
- [ ] Is `clearCache(loader)` scoped properly without affecting unrelated tests/clients?
- [ ] Do you need publish-time invalidation or only eventual TTL-based validation?
- [ ] Are load count, validation count, reload count, and error count metrics/logs appropriately tracked?
- [ ] Is the custom Control thread-safe with a fallback policy when sources are unreadable?
- [ ] Tested candidate/parent chains, nonexistent locales, and negative caching?
- [ ] When upgrading app/JDK versions, do tests cover actual cache/locale behavior?
- [ ] Does deployment documentation note that **named modules cannot use `getBundle(..., Control)`**?
- [ ] Avoided storing secrets/security settings as translations while trusting TTL for freshness?

## 18. Hands-On Exercises

**Exercise A — Distinguish validation from reload.** Run the Section 6 example and record `initialChecks`, `checksAfterChange`, and `loadsAfterChange`. Explain why the second `getBundle` checks without creating a new bundle.

**Exercise B — Adjust revision.** Remove `ttlZero.revision.set(2)` and re-run. Predict `reloaded`, `checksAfterChange`, and `loadsAfterChange`; explain how `needsReload=false` keeps the cache entry in use.

**Exercise C — Choose TTL policy.** Replace `0` with `TTL_NO_EXPIRATION_CONTROL` in the first part of the demo. Why is `needsReload` never called even though revision changes? Does adding `clearCache(loader)` change the result?

**Exercise D — No caching.** Replace `TTL_DONT_CACHE` with `0L` in the no-cache test section. Predict how many times `newBundle` is called when revision does not change, and observe the `needsReload` count.

**Exercise E — Real properties.** Create `messages/Labels.properties` on the classpath and use `PropertiesTtlControl` with a positive TTL. Edit the file between two `getBundle` calls, making sure to update its timestamp and wait past TTL; log the `ResourceBundle` instance and `getString`. Explain the limitations when running from a JAR.

**Exercise F — Nonexistent resource.** Request a locale that does not exist yet, then add the corresponding file. Analyze the impact of the "not found" cache marker and how to ensure a reload occurs per policy.

**Exercise G — Request-level consistency.** Design a service taking a `Locale` and rendering 10 keys. How can each request use **one consistent bundle snapshot** while the next request can still pick up updated translations?

## 19. Self-Check Questions

**Question 1.** Does `getTimeToLive(...) = 0` guarantee two `getBundle` calls return two different instances?

**Answer:** No. It forces a TTL check upon retrieval. If `needsReload` returns `false`, the runtime can reuse the same instance.

**Question 2.** How does `TTL_DONT_CACHE` differ from `TTL_NO_EXPIRATION_CONTROL`?

**Answer:** `TTL_DONT_CACHE` does not retain loaded bundles in the cache; `TTL_NO_EXPIRATION_CONTROL` caches them with no TTL-based validation. Neither means "both cache forever".

**Question 3.** A source file changes at 10:00:10 and a 30-second TTL started at 10:00:00; when is the app guaranteed to see the new file?

**Answer:** No absolute moment can be guaranteed. Only after TTL expires and a **new `getBundle` call** arrives is `needsReload` consulted; if it detects the source change and `newBundle` actually reads the new version, the caller receives the new bundle.

**Question 4.** Does `needsReload(...) == true` automatically update a `ResourceBundle` held by a controller in a field?

**Answer:** No. `getBundle` will use the newly created bundle for appropriate lookups; the object already held by the controller remains until unreferenced or garbage-collected.

**Question 5.** Why did you override `getTimeToLive` yet your `needsReload` never ran?

**Answer:** Possible causes include TTL being `TTL_NO_EXPIRATION_CONTROL` or not expired yet, no subsequent `getBundle` call occurring, using the wrong loader/cache policy, or Control not being active in the expected scope. Check execution paths and deployment before concluding an API bug.

**Question 6.** Does `clearCache(ClassLoader)` clear all translations across every classloader and module?

**Answer:** No. Its scope is the specified classloader per the API; `clearCache()` is scoped to the caller module in modern Java. Previously held references remain unchanged.

**Question 7.** Can you call `getBundle(baseName, locale, control)` directly from a named module?

**Answer:** No. The `ResourceBundle.Control` API explicitly states that `Control` calls from a named module may throw `UnsupportedOperationException`; use a JPMS-appropriate provider/resource access model.

**Question 8.** Why is a class-based `ListResourceBundle` packaged in a JAR unsuitable for "reloading a new class version" via TTL alone?

**Answer:** Default `newBundle` for `java.class` does not use the `reload` flag to redefine classes already loaded by a classloader. A new deploy/classloader or moving text resources to a refreshable source is needed.

## 20. Official Documentation and Applicable Knowledge

- [ResourceBundle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): cache management, `getBundle`, `clearCache`, parent chain, and module restrictions.
- [ResourceBundle.Control — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html): `getTimeToLive`, `needsReload`, `newBundle`, and TTL constants.
- [ResourceBundleProvider — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): customizing bundle sources in JPMS modules.
- [PropertyResourceBundle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html): property-based data sources.
- [ListResourceBundle — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ListResourceBundle.html): implementing bundles from key/value lists.
- [ClassLoader — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html): classloader as an important boundary for resource lookup and caching.

**Takeaway:** `ResourceBundle` caches per the runtime's mechanism; `getTimeToLive` determines **when to verify**, `needsReload` determines **whether to reload**, `newBundle` actually constructs new data, and `clearCache` only **evicts entries within scope** without mutating existing references. Use current APIs appropriately for classpath or named modules, and choose a cache policy based on update latency, source reliability, and loading cost.
