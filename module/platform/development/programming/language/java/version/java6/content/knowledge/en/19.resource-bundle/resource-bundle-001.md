# ResourceBundle.Control and Customizing Resource Loading in Java 17+

## 1. Why Is ResourceBundle.Control Needed?

`java.util.ResourceBundle` is Java's standard API for retrieving messages, UI labels, and configuration by `Locale`. For example, a multilingual application can use resources `Messages.properties`, `Messages_vi.properties`, or `Messages_vi_VN.properties` and then query:

```java
ResourceBundle b = ResourceBundle.getBundle(
        "i18n.Messages", Locale.forLanguageTag("vi-VN"));
String greeting = b.getString("greeting");
```

This is a **snippet** inside a method that imports `java.util.ResourceBundle` and `java.util.Locale`. Under standard classpath file conventions, the base name `i18n.Messages` corresponds to the `i18n/` directory and the matching set of files.

**`ResourceBundle.Control`** allows customizing how `ResourceBundle.getBundle` selects formats, constructs resource names, tries locales, handles fallback, loads bundles, and determines cache duration. Practical use cases include:
- Allowing only `.properties` resources and ignoring class-based bundles.
- Disabling automatic fallback to the server's default `Locale`.
- Using a different locale lookup rule for the application.
- Loading resources from XML, an internal data source, or a custom format.
- Controlling TTL and reload behavior when resources change at runtime.

**Very important limitation in modern Java:** `ResourceBundle.Control` remains a supported API **for applications running in the unnamed module/classpath**. However, **the `ResourceBundle.getBundle(..., Control)` overloads are not supported when called from a named module**, and will throw `UnsupportedOperationException`. For JPMS named-module architectures, use **`ResourceBundleProvider`**, `AbstractResourceBundleProvider`, or module-aware lookups instead of treating `Control` as a universal approach across all packaging models.

This lesson focuses on Java 17+ behaviors that still apply today. You will learn:
1. The bundle lookup flow and `Control` callbacks.
2. The differences between candidate locales, fallback locale, and parent key fallback.
3. Ways to select formats and load custom data sources.
4. TTL, `needsReload`, cache clearing, and multithreading considerations.
5. A **runnable Java program** that builds bundles from an in-memory `Map`.
6. Limitations in named modules and how to use `ResourceBundleProvider`.
7. Common pitfalls, testing, and how to organize production resources.

## 2. How Does ResourceBundle.getBundle Coordinate with Control?

Visualizing the classpath/unnamed-module flow:

```text
getBundle(baseName, requestedLocale, loader, control)
                             |
                       check cache
                             |
                  control.getFormats(...)
                             |
           control.getCandidateLocales(...)
                             |
       try each (candidate locale, resource format)
                             |
              control.newBundle(..., reload)
                             |
                select found bundles
                             |
            build parent chain for key fallback
                             |
             if needed, getFallbackLocale(...)
                             |
                  return ResourceBundle
                             |
                  bundle.getString(key)
                             |
            current key or parent bundle
```

This is a **conceptual diagram**, not the absolute callback invocation order in every situation. The cache, available bundles, root bundle, default locale fallback, and Control choices determine which callbacks are executed. A call that hits the cache may not need to reload resources.

Key components:

| Component | Role |
| --- | --- |
| `baseName` | Logical name of the bundle family, e.g., `i18n.Messages`. |
| `Locale` | Requested language/script/country/variant; e.g., `vi-VN`. |
| `ClassLoader` | Context for locating classes/resources on the classpath. |
| `Control` | Policy for formats, candidate locales, fallback, loading, and caching. |
| `ResourceBundle` | Key lookup object, which can use parent bundles for missing keys. |

**Two different types of fallback:**
- `getFallbackLocale(...)`: selects **another locale to search** if no suitable bundle is found for the requested locale, typically involving `Locale.getDefault()`.
- **Parent key fallback**: in a Vietnamese bundle, if the key `color` is missing, it can be retrieved from the root parent `Messages.properties`.

Therefore, "no fallback to the default locale" **does not mean** "forbid the root bundle" or "forbid inheriting keys from the parent".

## 3. Important Callbacks of ResourceBundle.Control

| Callback | Responsibility | When to Override |
| --- | --- | --- |
| `getFormats(String baseName)` | Returns the list of formats to try in order. | Choosing properties-only, class-only, or a custom format. |
| `getCandidateLocales(String baseName, Locale locale)` | Returns the sequence of candidate locales to search for bundles. | Having a locale hierarchy policy different from the default. |
| `getFallbackLocale(String baseName, Locale locale)` | Suggests the next locale after lookup fails. | Disabling fallback to the JVM default locale. |
| `newBundle(String, Locale, String, ClassLoader, boolean)` | Creates/loads a ResourceBundle for a locale and format. | Loading XML, in-memory data, or custom resources. |
| `getTimeToLive(String, Locale)` | Selects the cache TTL. | Controlling resource freshness. |
| `needsReload(...)` | After TTL expires, decides whether to reload. | Checking version, last-modified, ETag, etc. |
| `toBundleName(String, Locale)` | Builds the bundle name from base name and locale. | Non-standard naming conventions. |
| `toResourceName(String, String)` | Builds the resource path from bundle name and suffix. | **Final method**; call only, do not override. |

**Default formats**:
- `ResourceBundle.Control.FORMAT_DEFAULT`: `"java.class"` before `"java.properties"`.
- `FORMAT_CLASS`: `"java.class"` only.
- `FORMAT_PROPERTIES`: `"java.properties"` only.

Do not use the `"java."` prefix for custom formats because it is reserved by Java. The returned formats list should contain valid elements and remain stable across lookups for the same bundle family.

## 4. Choosing Properties-Only Without Subclassing Control

If you only need to force `ResourceBundle` to look up `.properties` files:

```java
ResourceBundle.Control onlyProperties =
        ResourceBundle.Control.getControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle b = ResourceBundle.getBundle(
        "i18n.Messages",
        Locale.forLanguageTag("vi-VN"),
        onlyProperties);
```

This is a snippet running in an **unnamed module** and assumes matching resources exist on the classpath. `getControl(FORMAT_PROPERTIES)` is a built-in factory method returning an appropriate shared Control. It still applies normal fallback rules.

If you want to **prevent automatically falling back to the JVM default Locale** when the requested language bundle is missing:

```java
ResourceBundle.Control noDefaultLocaleFallback =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle b = ResourceBundle.getBundle(
        "i18n.Messages",
        Locale.forLanguageTag("vi-VN"),
        noDefaultLocaleFallback);
```

**Do not misunderstand the name:** `getNoFallbackControl` makes `getFallbackLocale` return `null`, meaning it does not search the JVM's default locale. It **does not automatically remove `Locale.ROOT` from the candidate locales list**, nor does it forbid key inheritance from the root bundle once a parent chain exists.

### 4.1. Example Resources Directory

```text
src/main/resources/
  i18n/
    Messages.properties
    Messages_vi.properties
    Messages_vi_VN.properties
    Messages_en_US.properties
```

Example `Messages.properties`:

```properties
greeting=Hello
color=Color
```

Example `Messages_vi.properties`:

```properties
greeting=Xin chào
```

In a typical classpath build, these files are packaged into the classpath output or JAR. When looking up `vi-VN` where the `vi` bundle has `greeting` but lacks `color`, the code can retrieve `color=Color` from the root `Messages.properties`.

**Java 17+ supports UTF-8 properties** through `PropertyResourceBundle` by default. If `PropertyResourceBundle(InputStream)` encounters an invalid UTF-8 byte sequence, the API also has a fallback mechanism to retry ISO-8859-1 under its default policy. Do not teach that all Vietnamese diacritics must be converted to `\\uXXXX` or that you must write a custom loader just to read UTF-8 as a workaround from very old Java versions. When strict encoding is required, control the file encoding and optionally use the `java.util.PropertyResourceBundle.encoding` system property as documented by the API.

## 5. Candidate Locales and Lookup Order

For `Locale.forLanguageTag("vi-VN")`, a typical candidate locale list is:

```text
vi_VN
vi
Locale.ROOT
```

For base name `i18n.Messages`, these correspond to `Messages_vi_VN`, `Messages_vi`, and `Messages`. If the application only has `Messages_vi.properties` and `Messages.properties`, ResourceBundle can still find Vietnamese and construct the parent chain.

You can inspect the list via:

```java
ResourceBundle.Control c =
        ResourceBundle.Control.getControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);
List<Locale> candidates = c.getCandidateLocales(
        "i18n.Messages", Locale.forLanguageTag("vi-VN"));
```

This is a snippet importing `java.util.List`, `Locale`, and `ResourceBundle`. With scripts/variants/special `Locale` characteristics, the list can be longer and more complex; do not hard-code a three-element rule for all locales.

If you need to override `getCandidateLocales`:
- Follow the API contract and return a stable list for the same base/locale.
- Review both root fallback and `getFallbackLocale`.
- Do not create fallback cycles or invalid lists.
- Check caching when changing policy.
- Prefer a clear policy tested against `vi-VN`, `en-US`, `Locale.ROOT`, and locales missing resources.

To verify **translation completeness**, a test coverage check over all keys is usually easier to maintain than disabling parent bundles without a plan.

## 6. Runnable Java 17+ Program: Control Creating Bundles in RAM

A **standalone single-file** example requiring no external resource files and no libraries outside the JDK. It uses:
- `getFormats` returning a custom `"memory"` format.
- `newBundle` creating a bundle from a map when data exists for root, `vi`, or `en-US`.
- `getFallbackLocale` returning `null`, with no fallback to the JVM default Locale.
- `getTimeToLive` returning `TTL_DONT_CACHE` so tests do not depend on stale cached entries.
- `ResourceBundle.getBundle` using candidate locales and parent key lookup.

When `vi-VN` is requested, `newBundle` has no specific entry for `vi-VN`, so `vi` is selected. For the key `color` missing in `vi`, the root parent supplies `Color`.

### 6.1. File BundleControlDemo.java

```java
import java.util.Collections;
import java.util.Enumeration;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.ResourceBundle;
import java.util.Set;

public final class BundleControlDemo {

    private static final String BASE = "demo.Messages";

    private static final class MapBundle extends ResourceBundle {
        private final Map<String, Object> values;

        MapBundle(Map<String, Object> values) {
            this.values = Map.copyOf(values);
        }

        @Override
        protected Object handleGetObject(String key) {
            return values.get(key);
        }

        @Override
        public Enumeration<String> getKeys() {
            Set<String> keys = new LinkedHashSet<>(values.keySet());
            if (parent != null) {
                keys.addAll(parent.keySet());
            }
            return Collections.enumeration(keys);
        }
    }

    // Only for classpath/unnamed module lookups.
    private static final class MemoryControl
            extends ResourceBundle.Control {

        @Override
        public List<String> getFormats(String baseName) {
            return List.of("memory");
        }

        @Override
        public Locale getFallbackLocale(
                String baseName, Locale locale) {
            return null;
        }

        @Override
        public long getTimeToLive(
                String baseName, Locale locale) {
            return TTL_DONT_CACHE;
        }

        @Override
        public ResourceBundle newBundle(
                String baseName,
                Locale locale,
                String format,
                ClassLoader loader,
                boolean reload) {

            if (!BASE.equals(baseName) || !"memory".equals(format)) {
                return null;
            }

            if (Locale.ROOT.equals(locale)) {
                return new MapBundle(Map.of(
                        "greeting", "Hello",
                        "color", "Color"));
            }

            if (Locale.forLanguageTag("vi").equals(locale)) {
                return new MapBundle(Map.of(
                        "greeting", "Xin ch\u00e0o"));
            }

            if (Locale.US.equals(locale)) {
                return new MapBundle(Map.of(
                        "greeting", "Howdy"));
            }

            return null;
        }
    }

    public static void main(String[] args) {
        MemoryControl control = new MemoryControl();
        ClassLoader loader = BundleControlDemo.class.getClassLoader();

        ResourceBundle vi = ResourceBundle.getBundle(
                BASE, Locale.forLanguageTag("vi-VN"),
                loader, control);

        ResourceBundle us = ResourceBundle.getBundle(
                BASE, Locale.US,
                loader, control);

        System.out.println("viLocale="
                + vi.getLocale().toLanguageTag());
        System.out.println("viGreeting="
                + vi.getString("greeting"));
        System.out.println("viColor="
                + vi.getString("color"));
        System.out.println("usLocale="
                + us.getLocale().toLanguageTag());
        System.out.println("usGreeting="
                + us.getString("greeting"));
        System.out.println("usColor="
                + us.getString("color"));
        System.out.println("formats="
                + control.getFormats(BASE));
        System.out.println("candidates="
                + control.getCandidateLocales(
                        BASE, Locale.forLanguageTag("vi-VN"))
                        .size());
    }
}
```

### 6.2. Run Commands and Exact Stdout

Save the file in UTF-8. Use JDK 17 or later and **do not add `module-info.java`**:

```bash
javac -encoding UTF-8 BundleControlDemo.java
java -cp . BundleControlDemo
```

Program stdout, verified on a modern JDK:

```text
viLocale=vi
viGreeting=Xin chào
viColor=Color
usLocale=en-US
usGreeting=Howdy
usColor=Color
formats=[memory]
candidates=3
```

Explanation:
1. Requested `vi-VN` has no direct bundle, so `ResourceBundle` searches `vi` next, resulting in `viLocale=vi`.
2. `vi` has the key `greeting` and returns `Xin chào`; `color` is missing so it queries the root parent and returns `Color`.
3. `en-US` has its own greeting `Howdy`, while `color` also comes from root.
4. `getFormats` returns `"memory"`; the JDK does not know how to load it, but `newBundle` is overridden to construct the `ResourceBundle`.
5. The default `getCandidateLocales` for `vi-VN` has three candidates: `vi-VN`, `vi`, and root.
6. `TTL_DONT_CACHE` fits the demo, but production should normally cache to reduce cost.

**Note:** the code above demonstrates callbacks and lookup, not a recommendation to hard-code real translations in source code. `newBundle` ignores `loader`/`reload` because it only reads immutable maps; in real implementations reading files/URLs/databases, you must handle I/O, caching, errors, and trusted resource sources per the API contract.

## 7. Customizing Formats via getFormats and newBundle

`getFormats` defines the bundle types `ResourceBundle` will try. For a custom format such as XML:

```java
@Override
public List<String> getFormats(String baseName) {
    return List.of("xml");
}
```

This is a snippet **inside a `ResourceBundle.Control` subclass**. Specifying `"xml"` designates a format label; **it does not mean Java automatically knows how to read XML into a ResourceBundle**. You must override `newBundle` to locate the file, parse the data, and return a ResourceBundle.

To build the resource path inside `newBundle`:

```java
String bundleName = toBundleName(baseName, locale);
String resourcePath = toResourceName(bundleName, "xml");
```

This is a snippet with valid `baseName` and `locale` inside a subclass. For example, `demo.Messages` + `vi-VN` yields `demo/Messages_vi_VN.xml` under the default naming convention.

- `toBundleName` can be overridden to change the naming convention.
- `toResourceName` is **final** and cannot be overridden.
- Formats starting with `"java."` are reserved; do not use them for custom formats.

Example of **reading XML** inside `newBundle`:

```java
String path = toResourceName(
        toBundleName(baseName, locale), "xml");

try (InputStream in = loader.getResourceAsStream(path)) {
    if (in == null) {
        return null;
    }

    Properties properties = new Properties();
    properties.loadFromXML(in);

    // Use properties to construct a ResourceBundle subclass,
    // such as a valid Map-backed ResourceBundle.
}
```

This **is not a complete standalone compilable method**: it requires importing `java.io.InputStream` and `java.util.Properties`, handling `IOException`, and adding the step to convert the data into a ResourceBundle. The snippet shows how to use classloader resources and `try-with-resources` to close the stream.

**When a resource genuinely does not exist**, `newBundle` returns `null`. However, if an unexpected read/parse error occurs, do not silently return `null` as if the locale merely lacked a translation; report the failure with an appropriate exception.

If `reload == true` and the loader fetches via URL, consider `URLConnection.setUseCaches(false)` to bypass implicit connection caching when fresh content must be loaded. Never construct file paths or URLs directly from untrusted user input without validation and authorization.

### 7.1. UTF-8 Properties in Modern Java

`PropertyResourceBundle` on Java 17 **decodes input streams as UTF-8 by default**; if invalid, the API falls back to ISO-8859-1 unless the runtime is configured with a fixed encoding. Additionally, the `PropertyResourceBundle(Reader)` constructor lets the caller explicitly supply a reader with a chosen charset. Therefore, **a custom Control is not needed just to support UTF-8 Vietnamese in properties**.

## 8. Caching, TTL, needsReload, and clearCache

ResourceBundle maintains a cache according to the `getBundle`/Control policy. Key options:

| TTL | Meaning | Consequence |
| --- | --- | --- |
| `TTL_NO_EXPIRATION_CONTROL` | Do not apply Control-based TTL expiration checks. | Suitable for static resources; does not guarantee permanent retention in cache because the JVM may still reclaim entries. |
| `TTL_DONT_CACHE` | Do not cache loaded bundles in ResourceBundle. | Good for testing; can incur high I/O/CPU cost in production. |
| `0` | The bundle is considered expired and must be checked on each lookup. | May invoke `needsReload` frequently. |
| Positive number such as `5_000L` | TTL in milliseconds. | Once expired, checks whether reload is needed. |

Simply override:

```java
@Override
public long getTimeToLive(String baseName, Locale locale) {
    return 5_000L;
}
```

This is a `Control` subclass snippet. **A 5-second TTL does not mean the bundle will definitely reload exactly 5 seconds later**. When the cache entry expires and a subsequent lookup occurs, `needsReload` decides whether reloading from the source is required. If it returns false, the entry may continue being used with a renewed TTL; if true, the cache entry is evicted and `newBundle` is called to load a fresh one.

The default `needsReload` checks source change metadata under the appropriate contract, such as last-modified for file resources. For custom sources like a database or remote config, you may need to override it using a source version, ETag, or timestamp to detect stale data.

**Manual cache clearing**:

```java
ResourceBundle.clearCache();
ResourceBundle.clearCache(loader);
```

This is a snippet with a `loader` variable of type `ClassLoader` provided by the application context. Clearing the cache does not automatically update `ResourceBundle` objects to which other components **already hold references**; those components must perform a new lookup to obtain fresh data.

Do not call `clearCache` unconditionally on every request, nor use `TTL_DONT_CACHE` for all static translations without a specific requirement.

## 9. Control and Caching: Three Common Misconceptions

### 9.1. Caching May Prevent newBundle from Running

When `getBundle` finds an unexpired bundle in the cache, it can return it immediately. If you add logging inside `newBundle` and do not see it on subsequent calls, that **does not prove your code is being skipped**; the cache may simply be working as intended.

### 9.2. Do Not Change Format Policy Between Lookups

Per the API contract, the sets returned by `getFormats` and `getCandidateLocales` for the same base bundle should remain **stable** across corresponding calls. A first lookup using class-based bundles followed by switching to properties-only while still sharing the same base/loader/cache can yield unexpected cached results.

To test two policies:
- Keep base/loader and caches isolated between tests.
- Or explicitly call `clearCache` for the appropriate scope.
- Do not change callbacks per request in a production system while ignoring cache behavior.
- If you genuinely have two separate sources, use distinct base names/loaders or a consistent policy contract.

### 9.3. Thread Safety

`ResourceBundle.getBundle` does not automatically synchronize `Control` callbacks. If the same `Control` instance is used concurrently by multiple threads, the implementation must be **thread-safe**. Prefer stateless/immutable controls and data sources with clear concurrency policies; avoid returning a live mutable `List` or sharing an unsynchronized `HashMap`.

## 10. JPMS Limitation: Control Is Not Supported in Named Modules

In Java 9+ and modern JDKs, named modules have their own resource loading and service provider system. **Calling `ResourceBundle.getBundle(..., ResourceBundle.Control)` overloads from code in a named module throws `UnsupportedOperationException`.** This is an API contract rule, not a classpath misconfiguration that can be fixed with an extra flag.

When writing named-module applications:
- Use `ResourceBundle.getBundle(...)` with module-aware lookup for standard resources.
- If you need to customize bundle sources/lookup via a service provider, use **`java.util.spi.ResourceBundleProvider`**.
- The `ResourceBundleControlProvider` SPI customizes default loading on the classpath, but **these providers are ignored in named modules**.
- Consider package/module visibility and module resource encapsulation; do not assume resources on the module path behave identically to the classpath.

### 10.1. ResourceBundleProvider and Service Type Naming Convention

For base name `com.example.app.Messages`, the standard service interface naming convention is:

```java
// File: com/example/app/spi/MessagesProvider.java
package com.example.app.spi;

import java.util.spi.ResourceBundleProvider;

public interface MessagesProvider extends ResourceBundleProvider {
}
```

This is a service interface snippet; the `spi` package is the conventional subpackage derived from the base name.

In the consumer module:

```java
module com.example.app {
    uses com.example.app.spi.MessagesProvider;
}
```

In the provider module:

```java
module com.example.messages.vi {
    requires com.example.app;
    provides com.example.app.spi.MessagesProvider
            with com.example.messages.vi.VietnameseProvider;
}
```

These module descriptors are **illustrative snippets**, **not yet a runnable project**. You must create `VietnameseProvider` implementing the service interface and returning a ResourceBundle via `getBundle(String baseName, Locale locale)`, ensure the service interface is properly exported by its module, and ensure the provider module is resolved. Do not create split packages across named modules.

You can extend `AbstractResourceBundleProvider` to leverage support for loading class/properties bundles and customizing bundle names or served locales. This is the modern approach for providers in JPMS, **not `Control` on the module path**.

## 11. ClassLoader, baseName, and Resource Packaging

For classpath applications, the typical layout is:

```text
src/main/resources/i18n/Messages.properties
src/main/resources/i18n/Messages_vi.properties
src/main/resources/i18n/Messages_en_US.properties
```

The Maven/Gradle Java plugin normally copies resources from `src/main/resources` into the classpath output/JAR according to build configuration. Real projects must still verify that the JAR contains the exact paths rather than relying on the IDE seeing files that are missing in the production artifact.

Example using an explicitly selected classloader:

```java
Locale locale = Locale.forLanguageTag("vi-VN");
ClassLoader loader = MyApplication.class.getClassLoader();

ResourceBundle.Control ctrl =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle b = ResourceBundle.getBundle(
        "i18n.Messages", locale, loader, ctrl);
```

This is a snippet; `MyApplication` is an **application class you define yourself**, and the corresponding resource files must exist. It is not a standalone example. When using a plugin classloader or thread context classloader, explicitly define loader ownership and configuration rather than guessing.

In plugin/hot-reload systems, the `ResourceBundle` cache associated with a loader can retain stale state/resources. Manage loader and cache lifecycles properly; clear the appropriate loader when a module/plugin is replaced to avoid resource leaks or stale bundles.

## 12. Common Errors and Troubleshooting

| Symptom | Cause | Solution |
| --- | --- | --- |
| `MissingResourceException` from `getBundle` | Wrong base name, unpackaged resources, invisible to loader/module, or no matching bundle. | Check name, candidate locales, JAR entries, and classloader/module path. |
| `MissingResourceException` from `getString(key)` | Bundle exists, but key is missing in current and parent bundles. | Add key; add translation coverage tests. |
| `UnsupportedOperationException` when passing `Control` | Caller is in a **named module**. | Use module-aware lookup and `ResourceBundleProvider`. |
| `getNoFallbackControl` still returns keys from root | It disables default-locale fallback, not the root parent. | Understand candidates and parent chain. |
| `IllegalArgumentException` from custom Control | Formats/candidate locales violate contract. | Return valid, stable lists and test locales. |
| `newBundle` does not run on subsequent calls | Cache hit. | Check TTL/`clearCache` and lookup scope. |
| Resource changed but result did not change | TTL not expired, `needsReload` false, or another cache layer. | Review TTL, reload logic, and source caches. |
| `FORMAT_PROPERTIES` still yields a class bundle | Class bundle already cached from another policy. | Keep format policy fixed; isolate tests/caches. |
| Corrupted Vietnamese diacritics | Wrong encoding in file, build, or custom loader. | Use UTF-8 and understand Java 17+ `PropertyResourceBundle` behavior. |
| Custom `"xml"` does not load file | Declared `getFormats` without overriding `newBundle`. | Write loader/parser for the new format. |
| Multithreading errors under concurrent locale access | Mutable non-thread-safe Control/cache. | Use immutable state and concurrency control. |
| Bundle hot-reloaded but old object unchanged | Component still holds old reference. | Re-lookup the bundle to receive the new version. |
| File searched in wrong location | Base name mismatches resource directory or different classloader. | Inspect `ClassLoader.getResource(...)`, JAR entries, and loader scope. |

## 13. Security and Performance Notes

- Never build resource URLs/paths directly from untrusted data; apply validation/allowlisting for base name, locale, and format.
- When `newBundle` reads files/network, use `try-with-resources`, timeouts, and clear error handling; do not confuse "resource not found" with "I/O error".
- Do not log secrets/API tokens or full resource source contents.
- Text retrieved from ResourceBundle must still be **HTML-escaped or output-encoded for its context** when rendered in browsers; it does not prevent XSS/SQL injection on its own.
- Watch the cost of `TTL_DONT_CACHE` with slow sources; use an appropriate cache policy instead of making network requests every time.
- With custom resources across multiple threads, ensure proper synchronization and avoid uncontrolled mutable state.
- Load resources/providers only from trusted sources: class-based ResourceBundles or custom loaders can execute Java code with process privileges.
- If the product requires dynamic translation updates, design versioning and invalidation rather than relying on editing files on disk without checking the cache.

## 14. Self-Check Questions

**Question 1.** When should you choose `ResourceBundle.Control.getControl(FORMAT_PROPERTIES)`?

**Answer:** When an unnamed-module/classpath application only wants to load bundles from `.properties` instead of searching for class bundles first. No subclassing is needed.

**Question 2.** Does `getNoFallbackControl` forbid the root bundle?

**Answer:** No. It blocks fallback to the JVM's default `Locale`; the root candidate and parent chain can still operate.

**Question 3.** Why does the `vi-VN` example yield `viLocale=vi` but `viColor=Color`?

**Answer:** There is no `vi-VN` bundle, so the `vi` bundle is chosen; the missing key `color` is inherited from the root parent.

**Question 4.** Why is returning `List.of("xml")` in `getFormats` not enough to read XML?

**Answer:** Because `newBundle` must provide the logic to load, parse, and construct a ResourceBundle for the `"xml"` format.

**Question 5.** Does a 5,000 ms TTL guarantee a fresh bundle is loaded right after 5 seconds?

**Answer:** No. TTL expiration causes `getBundle` to check the cache on a lookup; `needsReload` decides whether to reload.

**Question 6.** What happens when using `getBundle(..., Control)` in a named module?

**Answer:** It throws `UnsupportedOperationException` under current API rules. Use `ResourceBundleProvider` or module-aware lookups.

**Question 7.** On Java 17, is it mandatory to encode Vietnamese diacritics as `\\uXXXX` in property files?

**Answer:** No. `PropertyResourceBundle` supports UTF-8 by default; ensure files and the build pipeline use the proper charset.

**Question 8.** Why shouldn't you arbitrarily change `getFormats` across requests for the same baseName?

**Answer:** Because the ResourceBundle cache may return a bundle loaded under an earlier policy; the API requires consistent callback policies for the same bundle family.

## 15. Implementation Checklist

1. Identify **classpath/unnamed module** vs **JPMS named module** before choosing an API.
2. Prefer default `ResourceBundle.getBundle(...)` for standard needs; add Control only when actually required.
3. Use `getControl(FORMAT_PROPERTIES)`/`getNoFallbackControl(...)` for simple needs rather than subclassing unnecessarily.
4. For custom formats, return valid format names in `getFormats` and construct bundles in `newBundle`.
5. Distinguish candidate locales, default locale fallback, and parent key inheritance.
6. Set explicit TTL/reload policies; do not assume cache expiry guarantees automatic content refresh.
7. Do not vary formats/candidates per request while ignoring caching; custom Controls must be thread-safe.
8. Load resources with the right classloader/module and verify packaging in the actual artifact.
9. For named modules, use `ResourceBundleProvider` and proper module service declarations.
10. Test missing locales, missing keys, caching, reloading, encoding, concurrency, and security.

## 16. Currently Applicable Official Documentation

- [Java SE 17 — ResourceBundle.Control](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ResourceBundle.Control.html): API callbacks, caching, and named-module limitations.
- [Java SE 17 — ResourceBundle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ResourceBundle.html): lookup, candidates, parent chain, and `clearCache`.
- [Java SE 17 — PropertyResourceBundle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/PropertyResourceBundle.html): UTF-8 properties and encoding policy.
- [Java SE 17 — ResourceBundleProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): service-provider API for named modules.
- [Java SE 17 — AbstractResourceBundleProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/spi/AbstractResourceBundleProvider.html): helper implementation for providers.
- [Java SE 25 — ResourceBundle.Control](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ResourceBundle.Control.html): confirms current limitations and API status in modern JDKs.
