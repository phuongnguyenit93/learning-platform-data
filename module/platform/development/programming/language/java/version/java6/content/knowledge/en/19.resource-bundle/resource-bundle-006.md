# ResourceBundle: ClassLoader Lifecycle and Cache Scope in Java

## 1. The Problem and Core Principles

`java.util.ResourceBundle` is the current Java API for accessing `Locale`-specific resources, most commonly multilingual UI strings in `.properties` files or `ListResourceBundle` classes. A typical application calls `ResourceBundle.getBundle(...)` repeatedly and benefits from the **default cache**.

In an application with plugins, multiple tenants, hot reload, or multiple ClassLoaders, questions become trickier:

- Same base name `demo.Messages` with two translations in two different JARs: which one is returned?
- Edit a `.properties` file and call `getBundle` again: why might the old value still come back?
- How does `ResourceBundle.clearCache()` differ from `ResourceBundle.clearCache(pluginLoader)`?
- When switching from plugin v1 to v2, do you need a new ClassLoader, and do you need to clear the cache?
- Does `URLClassLoader.close()` force old resource bundles to vanish or unload classes?
- Can an application running as a **JPMS named module** use `ResourceBundle.Control` to configure TTL like a classpath application?

**Foundational conclusion:** ResourceBundle **looks up bundles by name, locale, and loader/module context**, caching results for performance. Caching, ClassLoader lifecycle, and business version lifecycle are **three separate things**. Clearing the cache does not close a ClassLoader; closing a ClassLoader does not modify an old bundle object; and GC is never guaranteed to run immediately.

This lesson focuses on Java **17+** and behaviors that remain accurate in Java SE 25 API documentation. It does not use legacy designs for named modules.

## 2. Base Name, Locale, ClassLoader: Resource Lookup Scope

An explicit lookup when running on the **classpath/unnamed module**:

~~~java
Locale language = Locale.forLanguageTag("vi-VN");
ClassLoader loader = pluginLoader;
ResourceBundle messages =
        ResourceBundle.getBundle("demo.Messages", language, loader);
String greeting = messages.getString("greeting");
~~~

This is an **illustrative snippet** inside a method with a valid `pluginLoader` variable, importing `java.util.Locale` and `java.util.ResourceBundle`. `demo.Messages` is the **base name**, not an absolute path. Common files on the resource path are:

~~~text
demo/Messages.properties
demo/Messages_vi.properties
demo/Messages_vi_VN.properties
~~~

The JVM picks **candidate locales** per ResourceBundle rules, finds a specific bundle, and constructs a **parent bundle chain** for missing keys. If `Messages_vi_VN` does not exist while `Messages_vi` does, the call can select the `vi` bundle; if a key is missing in the specific bundle, it can come from a parent. `ResourceBundle#getLocale()` reports the actual locale of the outermost selected bundle, **not necessarily** equal to the requested locale and **without automatically indicating** which parent file supplied each key.

The JVM default locale may participate in fallback when candidate bundles are not found. To keep a test independent of `Locale.getDefault()`, use controlled resources and `Locale.ROOT` if the goal is to fetch only the **base bundle**.

### ClassLoader Defines the Resource Namespace

For the `getBundle(baseName, locale, loader)` overload, the ClassLoader determines where resource names are searched and the associated cache scope. With the same name and Locale, **two truly independent loaders** can read different content:

~~~text
loader-v1  --> plugin-v1/demo/Messages.properties  --> text=old
loader-v2  --> plugin-v2/demo/Messages.properties  --> text=other

baseName = demo.Messages
locale   = Locale.ROOT
resource namespace and cache context: distinct per loader
~~~

**Watch parent delegation:** Creating two new `URLClassLoader` instances does not automatically guarantee isolation if a parent loader already holds a bundle with the same name or a custom loader alters resource lookup rules. You must know the parent, classpath, and module graph; test with two resources having **different values** to confirm they do not accidentally load the same file.

Besides passing a loader explicitly, `getBundle(baseName)` and `getBundle(baseName, locale)` in modern Java operate relative to the **caller module**. Do not assume they always search via `Thread.currentThread().getContextClassLoader()`. If a framework relies on TCCL, that is the framework's own contract; plugin applications should pass an explicit loading context.

## 3. Default Cache: Same Key May Be Reused

ResourceBundle caches by default. For ClassLoader-based bundle lookup, the Javadoc describes cache lookup by `baseName`, `targetLocale`, `loader`, and validity state of the bundle and its parent chain. Consequences:

| Context Component | Why It Matters |
| --- | --- |
| `baseName` | `demo.Messages` and `demo.Errors` are distinct resource families |
| `Locale` | `vi`, `en`, `vi-VN` have distinct candidates/fallbacks and bundle chains |
| `ClassLoader` | Plugin v1/v2 loaders have distinct resource paths and cache entries |
| Caller `Module` / target module | Named modules have separate encapsulation and lookup rules |
| TTL/reload policy | Determines when the cache checks or reloads |
| Runtime state | Cache entries may be evicted when the runtime faces memory pressure |

A repeated lookup while the cache entry is valid **can return the exact same `ResourceBundle` instance**. However, **never rely on instance identity persisting forever**. The API permits cache entries to be reclaimed under memory pressure, on timeout, on `clearCache`, or when loading context changes.

### Negative Cache

Not only found bundles are remembered: the loading process can store a **dummy/negative entry** for a candidate bundle **that was not found**, avoiding repeated file/JAR checks. Such entries are also subject to expiration policies.

~~~text
T0: Lookup demo.NewMessages, file does not exist yet
T1: Create demo/NewMessages.properties where loader can see it
T2: Lookup again, but prior cache miss may still be valid
T3: Clear the right cache / wait for validation per policy / create new scope
T4: Lookup can see the new bundle if loader path is right
~~~

This **explains the mechanism**, not fixed stdout: outcomes also depend on candidate locales, fallback, loader, and TTL. With hot deployment, do not treat "copy new file into JAR/directory" as a signal that all lookups detect changes immediately.

### Do Not Confuse the JVM Cache with Application-Created Caches

For example, if a host singleton holds `Map<Locale, ResourceBundle>`, `ResourceBundle.clearCache(loader)` **does not clear that map**. Requests reading that map still see old objects. Application caches need proper keys and their own lifecycle, such as `(tenant, version, baseName, locale)` or a map stored **inside a version handle**.

## 4. How Do `clearCache()` and `clearCache(ClassLoader)` Differ?

Java SE 25 documentation defines:

~~~java
// Clears cached bundles loaded by the caller's module.
ResourceBundle.clearCache();

// Clears cached bundles loaded by the specified loader.
ResourceBundle.clearCache(pluginLoader);
~~~

This is **illustrative code** inside a method with a valid `pluginLoader`.

| Method | Scope |
| --- | --- |
| `clearCache()` | Clears cached bundles loaded by the **caller's module** |
| `clearCache(ClassLoader loader)` | Clears cached bundles loaded by the **supplied ClassLoader** |

**Do not** interpret `clearCache()` as clearing every cache across the entire JVM, every plugin, and every loader. For plugins with dedicated loaders, use `clearCache(pluginLoader)`. Also, the ClassLoader overload **does not clear only one baseName or one Locale**: it can invalidate multiple bundles sharing that loader, affecting other threads performing lookups.

Clearing has **three important limitations**:

1. **Old objects are not mutated:** if a request holds `ResourceBundle old = getBundle(...)`, `old.getString("text")` can still return old content right after the cache is cleared. Cache eviction only affects subsequent lookups.
2. **The ClassLoader remains alive:** `clearCache(loader)` does not call `URLClassLoader.close()`, does not close JAR handles, does not close plugin files/sockets/threads, and does not make a host-referenced loader unreachable.
3. **Does not force class unloading:** Java provides no GC/class-unloading deadline. Closing a loader, clearing caches, and becoming eligible for GC are separate steps.

In multithreaded services, invalidating mid-request can cause an older request to use bundle v1 while a newer request sees bundle v2. If content must remain consistent within a single request, hand out a **bundle/version handle snapshot** at request start and switch versions in a controlled manner.

## 5. Complete Java 17+ Example: Two Loaders, Isolated Caches, Refreshing One Side

The following program creates all data in a **temporary directory**, so you do not need to prepare `.properties` files manually. It uses two `URLClassLoader` instances, each pointing to a directory containing `demo/Messages.properties` with the same name but different contents.

Steps:

1. Load v1 and v2 using `Locale.ROOT` and separate loaders.
2. Call twice on v1 to observe a cache hit under test conditions.
3. Edit v1's file to `updated`; a lookup before clearing still sees `old`.
4. Call `ResourceBundle.clearCache(loader1)` and look up again: v1 sees `updated`.
5. Variable `first` still points to the old bundle and returns `old`.
6. v2 remains untouched; clean up by clearing caches, closing loaders, and deleting temp files.

Create **`BundleLoaderLifecycleDemo.java`** with the full source:

~~~java
import java.io.IOException;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.Locale;
import java.util.ResourceBundle;
import java.util.stream.Stream;

public final class BundleLoaderLifecycleDemo {
    private static final String BASE_NAME = "demo.Messages";

    private static void write(Path versionDir, String message) throws IOException {
        Path file = versionDir.resolve("demo/Messages.properties");
        Files.createDirectories(file.getParent());
        Files.writeString(file, "text=" + message + "\n", StandardCharsets.UTF_8);
    }

    private static ResourceBundle load(ClassLoader loader) {
        return ResourceBundle.getBundle(BASE_NAME, Locale.ROOT, loader);
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("bundle-loader-");
        try {
            Path v1 = root.resolve("v1");
            Path v2 = root.resolve("v2");
            write(v1, "old");
            write(v2, "other");
            try (URLClassLoader loader1 = new URLClassLoader(
                         new URL[] {v1.toUri().toURL()},
                         ClassLoader.getPlatformClassLoader());
                 URLClassLoader loader2 = new URLClassLoader(
                         new URL[] {v2.toUri().toURL()},
                         ClassLoader.getPlatformClassLoader())) {

                ResourceBundle first = load(loader1);
                ResourceBundle again = load(loader1);
                ResourceBundle second = load(loader2);

                System.out.println("v1: " + first.getString("text"));
                System.out.println("v2: " + second.getString("text"));
                System.out.println("same-loader cache hit: " + (first == again));
                System.out.println("different-loader bundles: " + (first != second));

                write(v1, "updated");
                System.out.println("v1 before clear: " + load(loader1).getString("text"));

                ResourceBundle.clearCache(loader1);
                ResourceBundle refreshed = load(loader1);
                System.out.println("v1 after clear: " + refreshed.getString("text"));
                System.out.println("old reference still old: " + first.getString("text"));
                System.out.println("v2 untouched: " + load(loader2).getString("text"));

                ResourceBundle.clearCache(loader1);
                ResourceBundle.clearCache(loader2);
            }
            System.out.println("loaders closed: true");
        } finally {
            try (Stream<Path> stream = Files.walk(root)) {
                for (Path file : stream.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(file);
                }
            }
        }
    }
}
~~~

Compile and run with JDK 17+ in the directory containing the file:

~~~bash
javac --release 17 BundleLoaderLifecycleDemo.java
java BundleLoaderLifecycleDemo
~~~

**Exact stdout**, verified on OpenJDK 24.0.2 with `--release 17`:

~~~text
v1: old
v2: other
same-loader cache hit: true
different-loader bundles: true
v1 before clear: old
v1 after clear: updated
old reference still old: old
v2 untouched: other
loaders closed: true
~~~

### Why Does Each Line Appear?

- `v1: old` and `v2: other`: two distinct resource directories with no `demo.Messages` in the parent, so each loader sees its own resource.
- `same-loader cache hit: true`: under test conditions, v1 remains cached and both calls return the same object. **Do not** generalize that every lookup keeps identical object identity across the entire JVM lifetime.
- `different-loader bundles: true`: v1 and v2 do not share a `ResourceBundle` instance in the example.
- `v1 before clear: old`: the file was rewritten to `updated`, yet the cached bundle still holds `old`.
- `v1 after clear: updated`: a fresh lookup after `clearCache(loader1)` reads the updated file.
- `old reference still old: old`: a `ResourceBundle` object already handed to a caller is not mutated by cache eviction.
- `v2 untouched: other`: refreshing v1's cache does not alter loader v2's resource source in the test.
- `loaders closed: true`: `try-with-resources` closed the `URLClassLoader` instances before printing; no assertion is made about GC or class unloading.

**Why use `Locale.ROOT`?** It tests only the base bundle, avoiding dependence on the machine's default locale. File contents are ASCII so stdout stays consistent across terminals. Real applications need tests for Vietnamese/UTF-8 resources and fallback locales. The program uses `ClassLoader.getPlatformClassLoader()` as parent to keep the host application loader from supplying a same-named bundle in the demo; that is not a mandatory configuration for all plugin systems.

## 6. TTL and `ResourceBundle.Control` on the Classpath

`ResourceBundle.Control` remains a valid API for applications running on the **classpath/unnamed module**. It can adjust candidate locale lists, formats, fallback, TTL, and reload decisions.

`ResourceBundle.Control.getTimeToLive(baseName, locale)` has key values:

| Value | Meaning |
| --- | --- |
| `TTL_NO_EXPIRATION_CONTROL` | Bundles are cached **without expiration control**; this is the default |
| `TTL_DONT_CACHE` | Newly loaded bundles are not placed in the cache |
| `0` | Cached entries must be **revalidated** on every query; does not mean always forced to reload |
| Positive milliseconds | After TTL expires, the entry must be checked for whether to reload |

Once TTL expires, `ResourceBundle.getBundle` calls `Control.needsReload(...)` per contract to decide whether reloading is needed. If it returns `false`, the cached object may continue to be reused with a refreshed TTL. **TTL expiration does not guarantee automatic reload.** Cache entries can also be evicted under memory pressure; a long TTL is not a guarantee to keep objects alive forever.

Example non-caching Control on the classpath:

~~~java
ResourceBundle.Control noCache = new ResourceBundle.Control() {
    @Override
    public long getTimeToLive(String baseName, Locale locale) {
        return TTL_DONT_CACHE;
    }
};

ResourceBundle bundle = ResourceBundle.getBundle(
        "demo.Messages", Locale.ROOT, pluginLoader, noCache);
~~~

This is **illustrative code inside a method**, requiring `pluginLoader` and importing `Locale`/`ResourceBundle`. Do not mix multiple `Control` instances with different policies for the same cache context and assume each call is completely isolated from earlier entries. Establish a consistent policy per bundle family/loading scope.

### Named Modules: Do Not Use Control Overloads

In a **JPMS named module**, `ResourceBundle.getBundle(..., ResourceBundle.Control)` overloads **are unsupported** and throw `UnsupportedOperationException` per current documentation. Do not port TTL/custom-format Control setups into `module-info.java` expecting them to work as-is.

With named modules, look into `ResourceBundleProvider`, service providers, and module-based lookup. APIs such as `ResourceBundle.getBundle(baseName, locale, module)` and caller-module overloads may be appropriate; ensure proper module resource visibility/encapsulation and module descriptors. Do not confuse the two overloads:

~~~java
// Classpath / unnamed module:
ResourceBundle a = ResourceBundle.getBundle(
        baseName, locale, explicitLoader);

// Module-aware lookup:
ResourceBundle b = ResourceBundle.getBundle(
        baseName, locale, module);
~~~

This is an **illustrative snippet** with caller-supplied variables. In named modules, `ClassLoader` overloads also have special rules equivalent to caller-module lookup when the loader is the caller module's own loader; do not mechanically assume classpath behavior across a module graph.

## 7. Plugin Lifecycle: Invalidate, Close, and Unload Are Three Separate Steps

A safe version-replacement workflow:

~~~text
v1 active with loader-v1 / bundles-v1
      │
      ▼
1. Deploy v2 resources/package as a separate artifact/version
2. Create a new loader or module-layer scope for v2
3. Load/validate v2 bundles; check missing keys and locale fallback
4. Atomically swap active version handle: new requests use v2
5. Drain/complete in-flight requests holding v1
6. Stop callbacks/schedulers/threads; unregister listeners and v1 services
7. Clear host caches; evict ResourceBundle cache in the right scope
8. Close URLClassLoader v1 if applicable and no loads are in flight
9. Drop strong refs to v1 bundles, plugin objects, Classes, and loader
10. JVM may reclaim loader/class metadata later, with no deadline
~~~

**Why not just `activeLoader = newLoader`?** A host registry, cache, in-flight request, or thread may still reference loader v1; even a `Map<Locale, ResourceBundle>` in a host singleton still holds **old bundle objects**. When that happens:
- Stale values continue to be read by requests after `clearCache`.
- With **class-based bundles** or plugin instances from the old loader, the strong-reference graph can keep the defining loader alive.
- Memory can grow across deployments if the host fails to clear unneeded references.

Not every bundle object holds a direct reference to its loader; notably, `PropertyResourceBundle` is a standard library class that may only hold data without a direct strong reference to a custom loader in every implementation. Therefore, **do not diagnose memory leaks solely by the presence of caching**: inspect heap dumps, GC roots, thread TCCLs, `Class<?>`/instances, and references retained by the host.

### What Does Closing a `URLClassLoader` Do?

`URLClassLoader.close()` closes open JAR/URL resources and prevents the loader from loading additional classes or resources from its URLs. It **does not**:
- update values of already-loaded `ResourceBundle` objects;
- clear static maps or separate host caches;
- interrupt threads/sockets or close plugin business resources;
- force already-loaded classes to unload;
- guarantee the loader can be reused to locate a newer JAR version.

A v1 bundle can still be used if callers keep a reference. Never close a loader while other threads are actively loading resources or classes through it. For class-based `ListResourceBundle`s, using the same binary class name with new bytecode normally requires a **new loader**, because standard refresh cannot redefine the same class name inside an existing loader.

### TCCL and `ThreadLocal`

Thread pools can outlive a plugin version. If a framework sets `Thread.currentThread().setContextClassLoader(loaderV1)` without restoring it, the thread can retain the old loader via TCCL. If a plugin stores v1 providers/bundles/implementations in a `ThreadLocal`, it must call `remove()` on the relevant thread. Both are **separate lifecycle concerns**, not solved automatically by `ResourceBundle.clearCache`.

Illustrative code pattern:

~~~java
ClassLoader before = Thread.currentThread().getContextClassLoader();
try {
    Thread.currentThread().setContextClassLoader(pluginLoader);
    performPluginAction();
} finally {
    Thread.currentThread().setContextClassLoader(before);
}
~~~

This snippet sits inside a method with `pluginLoader` and `performPluginAction()` provided by the application. Remember that setting TCCL alone does not mean `ResourceBundle.getBundle(baseName, locale)` will default to searching TCCL: overloads without a loader parameter operate using the caller module.

## 8. Commonly Misunderstood Fallback Locales and Cache Scopes

A bundle selected for a locale **can use parents** for missing keys. For example:

~~~text
demo/Messages.properties          title=Default
demo/Messages_vi.properties       title=Tieu-de
demo/Messages_vi_VN.properties    country=Viet-Nam
~~~

Requesting `Locale.forLanguageTag("vi-VN")` can yield an outermost bundle for `vi_VN`; `getString("title")` retrieves the value from parent `vi`. This is valid fallback behavior, **not cross-locale cache pollution**.

- If no bundle exists for the target locale, default rules may inspect the machine's default locale before the base locale.
- Multiple bundles can share a parent; caching and TTL also involve the parent chain.
- `getLocale()` reports the selected bundle's locale, but does not trace the exact source file for each key under parent fallback.
- Tests must control input files, requested locale, default locale, and loader/module; avoid asserting results based on a developer laptop's locale.
- With multi-tenant resources, a host cache keyed solely by `Locale` easily collides because it lacks tenant, version, base name, and loader/module scope.
- When consistent content is needed within a request, avoid calling `getBundle` repeatedly mid-request during concurrent refreshes; hand out a bundle/version snapshot at the request boundary.

## 9. Operations: When to Refresh and When Not To

### Versioned Immutable Resources

If translations are released as **immutable JARs/versions**, the lowest-risk pattern is usually a **new loader or module layer per version**: validate upfront, swap the active handle, and retire the old version cleanly. Avoid polling files inside an active JAR to replace resources in place.

### Resource Files Mutable at Runtime

If using a mutable resource directory while a loader stays active, you can:
- update files atomically as supported by the platform;
- invalidate `ResourceBundle.clearCache(loader)` **after** the new version is complete;
- ensure separate host caches are also updated/evicted;
- consider `Control.getTimeToLive` and `needsReload` on the classpath if required;
- test concurrency, negative caching, and cross-request consistency.

Do not clear the entire cache on **every request**: it increases lookup/I/O overhead and can force unrelated components sharing the loader to reload resources unnecessarily.

### Named Modules and Service Providers

`ResourceBundleProvider` is the modular approach for resource bundle services. Resources in named modules are subject to **encapsulation**, so they may be invisible to other modules even when present. Design `uses`/`provides` and the module path properly around the bundle family's service interface. Never build an arbitrary loader assuming it can bypass module encapsulation.

### Do Not Treat Untrusted Bundle Sources as Plain Data

Classpath ResourceBundle can load **class-based bundles** such as `ListResourceBundle` (executable Java code), not just `.properties` files. Allowing an untrusted plugin JAR merely to "read language strings" lets class-based bundles inside that JAR execute code upon loading/initialization. Vet artifacts, dependencies, resource namespaces, and execution policies. A separate ClassLoader **is not an OS sandbox**.

## 10. What Cases Should Lifecycle/Cache Tests Cover?

| Case | Expectation / Purpose |
| --- | --- |
| Same base name, locale, loader | Cache may reuse instance; verify values and avoid asserting permanent identity |
| Same name, loader A vs loader B | Test distinct data to verify isolation and parent paths |
| Cache after file edit | Old value may persist until reload/clear policy triggers |
| `clearCache(loaderA)` | A's lookup refreshes; B is not invalidated in the demo |
| Old bundle object still referenced | `oldBundle.getString` can still return the old value |
| Negative cache: file absent then created | Verify behavior per TTL/clear/loader; do not assume instant detection |
| Target locale and fallback | Check `getLocale`, parent keys, and default locale |
| No-cache `Control` and TTL | Test accurately on classpath; TTL expiry may only revalidate |
| Named-module resource | Test module encapsulation and provider lookup without `Control` overloads |
| Concurrent refreshes across threads | No crashes; clear version/snapshot transition timing |
| Closing `URLClassLoader` | Close after draining; do not force class unloading |
| Host cache / registry | Unlink v1 and verify no strong references from GC roots |
| Repeated deployments | Track active version counts, heap/metaspace, and old loaders across cycles |
| Unicode properties | Vietnamese text, UTF-8, and locale files properly encoded |
| Exceptions/missing keys | Handle `MissingResourceException` at clear boundaries; do not swallow silently |

### WeakReference and GC Evidence

A `WeakReference<ClassLoader>` can be used to **observe** a loader after retirement and strong-reference cleanup:

~~~java
WeakReference<ClassLoader> weak = new WeakReference<>(pluginLoader);
ClassLoader observed = weak.get(); // May still be alive or already GC'd.
boolean cleared = observed == null;
observed = null;                   // Avoid retaining a new strong reference.
~~~

This is an illustrative snippet inside a method with `pluginLoader`, requiring `import java.lang.ref.WeakReference`. Do not write a test calling `System.gc()` and demanding `weak.get() == null` within 100 ms: GC has no deadline. A loader remaining alive **is not automatically a leak** (in-flight requests might not have drained). Always trace **reference paths from GC roots** after a version has been retired.

## 11. Misconceptions That Lead to Bugs

| Misconception | Accurate Understanding |
| --- | --- |
| "ResourceBundle caches only by base name." | Locale, loader/module, and cache policy all apply |
| "Editing a file makes `getBundle` automatically see new content." | Default caching can return stale data |
| "`clearCache()` clears every plugin in the JVM." | Scoped to the caller's module, not JVM-wide |
| "`clearCache(loader)` clears just one key." | Applies to cached bundles by loader, not a single baseName |
| "Clearing cache mutates all already-issued objects." | Old bundle references continue returning old values |
| "Closing `URLClassLoader` unloads classes." | Closing resources is distinct from GC/class unloading |
| "If v1 isn't GC'd yet, it's a leak." | JVM may not have run GC or in-flight work remains |
| "TTL 0 guarantees reload." | Only forces recheck; `needsReload` decides |
| "`TTL_DONT_CACHE` equals `TTL_NO_EXPIRATION_CONTROL`." | One skips caching; the other caches without expiration checks |
| "`ResourceBundle.Control` works identically in named modules." | `Control` overloads are unsupported |
| "Changing TCCL makes every `getBundle` search TCCL." | False for overloads using the caller module |
| "Host caches are cleared by `ResourceBundle.clearCache`." | Separate caches must be invalidated explicitly |
| "Two loaders always isolate bundles." | A shared parent may supply the same resource |
| "Untrusted JARs are safe when only reading text bundles." | Bundles can contain class-based code; enforce trust boundaries |

## 12. Self-Check Questions

1. **When can two plugins with the same `demo.Messages` and `Locale.ROOT` return different bundles?** When they genuinely resolve via distinct loader/module scopes and no parent shadows the bundle name.
2. **What scope does `ResourceBundle.clearCache()` apply to?** The caller module per Java SE 25.
3. **Does `clearCache(loaderA)` change `oldBundleA`'s `text`?** No. Old objects can still be retained.
4. **Does editing a file in loader A always take effect immediately?** No; caching/TTL/invalidation must be considered.
5. **What does `Locale.ROOT` accomplish in the demo?** Forces lookup to use only the base bundle, avoiding dependence on the machine's default locale.
6. **Does TTL 0 guarantee a new `ResourceBundle` instance is created every time?** No; `needsReload` can keep the existing entry.
7. **How do the two special TTL constants differ?** Not caching vs caching without expiration control.
8. **Does `URLClassLoader.close()` unload old classes immediately?** No.
9. **In a JPMS named module, which APIs should customize resource bundles?** Design `ResourceBundleProvider` and module-aware lookups; avoid `Control` overloads.
10. **Why can a singleton `Map<Locale, ResourceBundle>` be dangerous?** It lacks tenant/version/loader scope and can retain stale bundles after `clearCache`.
11. **Can `System.gc()` verify proper lifecycle cleanup?** No; inspect references, host caches, active jobs, and heap/GC roots.
12. **If a Vietnamese translation lacks a key, must it throw immediately?** No; it can fall back through parent bundles.

## 13. Currently Applicable Official Documentation

- [Java SE 25 — ResourceBundle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ResourceBundle.html): `getBundle`, `clearCache` scope, caching, fallback, and the module system.
- [Java SE 25 — ResourceBundle.Control](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ResourceBundle.Control.html): `TTL_NO_EXPIRATION_CONTROL`, `TTL_DONT_CACHE`, `getTimeToLive`, and `needsReload`.
- [Java SE 25 — ResourceBundleProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): modular service-provider approach.
- [Java SE 25 — PropertyResourceBundle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PropertyResourceBundle.html): properties-backed bundles and encoding.
- [Java SE 25 — URLClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/URLClassLoader.html): closing URL/JAR resources and limitations of `close()`.
- [Java SE 25 — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): parent delegation, class/resource namespaces.
- [Java SE 25 — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): `Locale.ROOT`, fallback, and locale tags.
- [Java SE 25 — WeakReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ref/WeakReference.html): observing referents without keeping them alive.

**Summary:** `ResourceBundle` caches by loading context; the ClassLoader/module determines visible resource sources; the application governs when a version is active and when it is retired. `clearCache(loader)` **does not** mutate old bundles, close loaders, or force GC. For hot reload, prefer a fresh scope/version, validate it, swap the active handle, drain old versions, clear host caches and resources, and then let the JVM decide when to reclaim the loader.
