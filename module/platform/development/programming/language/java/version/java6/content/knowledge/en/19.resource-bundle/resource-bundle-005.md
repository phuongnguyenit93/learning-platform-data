# Creating ResourceBundle from Custom Sources

## 1. When Do You Need to Create a Bundle from a Custom Source?

In Java, `java.util.ResourceBundle` is the standard mechanism for retrieving messages, UI labels, display settings, or internationalized content based on `Locale`. Many programs only need pre-packaged bundles, such as `messages.properties` and `messages_vi.properties` on the classpath. However, there are cases where translation data **does not reside in standard application resources**:

- Translation sources sit in **an external directory outside the JAR**, so content teams can update them without rebuilding the application.
- Translations live in a **database, centralized config store, content management system (CMS)**, or remote service.
- Data uses a **custom format** (JSON, XML, key-value, decrypted and validated data) rather than standard `.properties` files.
- The application requires a **deliberate locale fallback or cache/refresh strategy**.
- Bundles live in **named modules** of the Java Platform Module System (JPMS), which cannot reuse classpath-only customization patterns directly.

The `ResourceBundle` API remains a valid choice in modern Java. The key is **choosing the right extension mechanism** for your application's packaging model.

| Context | Supported Mechanism | Notes |
| --- | --- | --- |
| `.properties` files packaged on classpath or in module | Default `ResourceBundle.getBundle(...)` | Do not write a custom loader unless needed |
| Data in fixed Java objects | `ListResourceBundle` or `ResourceBundle` subclass | Declare content in code |
| Custom source/format, app runs on **classpath (unnamed module)** | `ResourceBundle.Control`: `getFormats`, `newBundle`, TTL, fallback | API still works, but **Control overloads are unsupported from named modules** |
| Custom source for **named modules** | `java.util.spi.ResourceBundleProvider` via `uses`/`provides` | Proper approach for modular applications |
| Continuously changing data with network SLAs and transactions | Dedicated loader/repository, combined with bundle/provider if appropriate | Design caching, timeouts, security, and versioning |

**Goal of this lesson:** build a custom `ResourceBundle` backed by **UTF-8 files outside the classpath** using `ResourceBundle.Control` for a classpath app; then build a **named-module** example using `ResourceBundleProvider` — the modern approach under JPMS. Examples run on **Java 17+** without relying on obsolete/legacy APIs.

## 2. How Does ResourceBundle Work?

Suppose code calls:

~~~java
ResourceBundle bundle =
        ResourceBundle.getBundle("demo.messages", Locale.forLanguageTag("vi-VN"));
~~~

This is an **excerpt**, requiring `import java.util.*;` and a resource bundle on the default lookup path. Java can search name variants matching the locale, for example:

~~~text
Base name = demo.messages
Target    = vi-VN

Typical candidate order:
  demo.messages_vi_VN
  demo.messages_vi
  demo.messages             (root)

Key "greeting" may come from demo.messages_vi
Key "shared" may come from root when child locales omit it
~~~

Depending on the case, default behavior also includes fallback to `Locale.getDefault()`. Keep these distinct:

- **Candidate locale chain:** ordered locale variants searched for a target.
- **Parent bundle chain:** the `vi` bundle inherits missing keys from the root bundle.
- **Default-locale fallback:** trying the JVM default language when no bundle is found for the target under conditions defined by the algorithm.
- **Cache:** once loaded, `ResourceBundle.getBundle(...)` can typically return a cached bundle rather than reading the source every time.

With a **custom source**, the application is responsible for mapping base name/locale to actual data, handling absent keys, managing cache updates, and handling source errors.

### 2.1. getString, getObject, getKeys, getLocale

| API | Meaning |
| --- | --- |
| `ResourceBundle.getBundle(baseName, locale, control)` | Runs bundle lookup with a custom `Control` on the classpath |
| `getString("greeting")` | Searches key in bundle and parent chain; returns a string |
| `getObject("key")` | Retrieves object; value does not have to be a String |
| `containsKey("key")` | Checks key in bundle/parent chain |
| `keySet()` | Set of keys from bundle and parent chain |
| `getKeys()` | Enumeration of bundle keys, including parents |
| `getLocale()` | **Actual locale of the selected bundle**, which may differ from target |
| `MissingResourceException` | Thrown when no matching bundle exists or a key is not found |

For example, calling `Locale.forLanguageTag("fr-FR")` may receive the root bundle if no French translation exists and policy allows root. Then `getLocale()` on the result is `Locale.ROOT`, **not necessarily `fr-FR`**.

### 2.2. Custom Data Does Not Have to Be a .properties File

You can subclass `ResourceBundle` wrapping a `Map<String, String>` and populate that Map from a file, database, or API. ResourceBundle does not care how translations are fetched **before** entering the bundle; it provides a uniform lookup interface to consuming code.

Still, if your data is simply `.properties` files inside a JAR, use `PropertyResourceBundle` and the default loader. Customization carries maintenance cost: you must handle locale rules, I/O, caching, thread safety, and errors.

## 3. Designing for a Custom Source Outside the JAR

The main hands-on example uses:

~~~text
Application running on classpath
            |
            v
ResourceBundle.getBundle("demo.messages", requestedLocale, DiskControl)
            |
            v
ResourceBundle.Control
   - getFormats()       -> specifies "app.utf8txt"
   - newBundle()        -> reads file outside classpath
   - getTimeToLive()    -> TTL_DONT_CACHE to test updates
   - getFallbackLocale()-> null: no JVM default fallback
            |
            v
ResourceBundle subclass: DataBundle(Map)
   - handleGetObject()
   - handleKeySet()
   - getKeys()
            |
            v
directory/
  demo/messages.txt         <- root
  demo/messages_vi.txt      <- Vietnamese
  demo/messages_en.txt      <- English
            |
            v
Application calls getString(key) and receives locale/parent fallback
~~~

Here the `.txt` extension is simply an **example convention**: the files still use `key=value` syntax understood by `java.util.Properties.load(Reader)`. They are not on the classpath; `DiskControl` reads them from an external directory via `java.nio.file.Files`.

**Why choose this approach?** It lets us focus on `ResourceBundle.Control`, `newBundle`, and fallback/TTL without adding a JSON parser or database client. Once you understand the API, swapping the file reader for a repository/API client with explicit caching and timeouts is straightforward.

## 4. Four Important Callbacks of ResourceBundle.Control

### 4.1. getFormats(String baseName)

`getFormats` declares **which formats the lookup mechanism will try**. Standard values include `"java.class"` and `"java.properties"`. Custom formats should use names **not starting with `"java."`**, as that prefix is reserved for future platform formats.

Example:

~~~java
@Override
public List<String> getFormats(String baseName) {
    return List.of("app.utf8txt");
}
~~~

This is a **method snippet inside `DiskControl`**, not a standalone class. `"app.utf8txt"` is just a label so `newBundle` knows how to interpret the source. It does not require actual files to end in `.utf8txt`.

The format list and candidate locales should stay **consistent for the same baseName across calls**. Configuring format A on one call and format B on the next against a warm cache can yield surprising results.

### 4.2. newBundle(baseName, locale, format, loader, reload)

`newBundle` receives the target **candidate locale**, format, and class loader, and returns:

- A `ResourceBundle` when a matching source exists.
- `null` when **no bundle exists for that candidate**, letting the lookup continue to other locales.
- May throw `IOException`, `IllegalAccessException`, or `InstantiationException` per contract when loading fails.

For an external file source, the logic is:

~~~text
baseName = demo.messages
locale   = vi-VN
          |
          v
Control.toBundleName(...) = demo.messages_vi_VN
          |
          v
Control.toResourceName(..., "txt") = demo/messages_vi_VN.txt
          |
          v
Does not exist => newBundle() returns null
          |
          v
Try candidate locale vi
          |
          v
File demo/messages_vi.txt exists => create DataBundle
          |
          v
Root file demo/messages.txt => parent bundle
~~~

**`reload` matters when managing caching and reloading.** With loaders based on `ClassLoader.getResource`/`URLConnection`, watch out for `URLConnection` caching when `reload=true`. In our demo we use `Files.newBufferedReader` directly and `TTL_DONT_CACHE`, so each `getBundle` call opens the file anew; ignoring `reload` in an illustrative loader does not mean the flag is useless in real implementations.

### 4.3. getTimeToLive(baseName, locale)

Caching is essential when data sources involve I/O. Values include:

| Value | Meaning |
| --- | --- |
| `TTL_NO_EXPIRATION_CONTROL` | No automatic expiration based on TTL (default) |
| `TTL_DONT_CACHE` | Do not store the bundle in cache; subsequent bundle fetches reload from source |
| Non-negative milliseconds | Set finite lifetime, after which cache checks whether reload is needed |

`TTL_DONT_CACHE` fits **small demos showing that an edited file appears on the next bundle lookup**. It is not optimal for production services: it can cause repeated disk/database/network reads.

With a positive TTL, understand `needsReload(...)`: once TTL expires, the JVM can check whether the source changed before calling `newBundle` again. TTL expiration **does not mean always reloading**. With DB/HTTP sources, design version/ETag/lastModified checks and layer-appropriate caching to avoid blocking network calls on UI render paths.

### 4.4. getFallbackLocale(baseName, locale)

By default, ResourceBundle may try `Locale.getDefault()` when no bundle is found for the target under certain conditions. The demo overrides:

~~~java
@Override
public Locale getFallbackLocale(String baseName, Locale locale) {
    return null;
}
~~~

This **disables fallback to the JVM default locale**, keeping tests deterministic across machines with different default locales.

It **does not disable the candidate locale chain** nor **parent bundles**. In the example, `vi-VN` still falls back to `vi` and can inherit keys from root. For `fr-FR`, when only the root bundle exists, the result can still be root.

### 4.5. getCandidateLocales and toBundleName

You do not need to override `getCandidateLocales` for standard locales. The default Control already builds candidate lists from language/script/region/variant. Only change it for special requirements, because dropping candidates or reordering arbitrarily can cause unintended fallback.

`toBundleName` and `toResourceName` are official helpers that avoid manual path concatenation with incompatible rules. When sources live in an external directory, pass the returned relative path through `Path.resolve(...)` and verify it stays within the **allowed directory**.

## 5. Map-Backed ResourceBundle Subclass

A direct subclass of `ResourceBundle` must provide key-based object lookup and key enumeration. Example:

~~~java
static final class DataBundle extends ResourceBundle {
    private final Map<String, String> entries;

    DataBundle(Map<String, String> entries) {
        this.entries = Map.copyOf(entries);
    }

    @Override
    protected Object handleGetObject(String key) {
        return entries.get(key);
    }

    @Override
    protected Set<String> handleKeySet() {
        return entries.keySet();
    }

    @Override
    public Enumeration<String> getKeys() {
        return Collections.enumeration(keySet());
    }
}
~~~

**This snippet belongs inside `CustomBundleDemo` in Section 6**, so it uses that file's imports.

- `handleGetObject` searches only the **current bundle**. When it returns `null`, `ResourceBundle` checks the parent.
- `handleKeySet` returns the local key set. `ResourceBundle.keySet()` merges local keys with parent keys.
- `getKeys()` uses `Collections.enumeration(keySet())`, so it enumerates parent keys as well.
- `Map.copyOf(...)` creates an immutable snapshot, helpful for thread safety: a published bundle will not be mutated externally between `getString` calls.
- `getString` is provided by `ResourceBundle`. No override is needed; it retrieves the object and casts to String.
- If a key exists in neither the bundle nor its parents, `getString` throws `MissingResourceException`.

Note: Map-supplied data is a **snapshot at load time**. Modifying the external file or database **does not mutate old bundle instances**; you need an explicit `getBundle` and cache/refresh strategy.

## 6. Complete Java 17+ Example: Bundle from Files Outside the Classpath

Create a single file `CustomBundleDemo.java`; the code below **compiles and runs standalone**. It creates temporary input files automatically so it does not depend on local machine paths.

~~~java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Stream;

public final class CustomBundleDemo {
    static final class DataBundle extends ResourceBundle {
        private final Map<String, String> entries;

        DataBundle(Map<String, String> entries) {
            this.entries = Map.copyOf(entries);
        }

        @Override
        protected Object handleGetObject(String key) {
            return entries.get(key);
        }

        @Override
        protected Set<String> handleKeySet() {
            return entries.keySet();
        }

        @Override
        public Enumeration<String> getKeys() {
            return Collections.enumeration(keySet());
        }
    }

    static final class DiskControl extends ResourceBundle.Control {
        private final Path directory;

        DiskControl(Path directory) {
            this.directory = directory.toAbsolutePath().normalize();
        }

        @Override
        public List<String> getFormats(String baseName) {
            return List.of("app.utf8txt");
        }

        @Override
        public Locale getFallbackLocale(String baseName, Locale locale) {
            return null;
        }

        @Override
        public long getTimeToLive(String baseName, Locale locale) {
            return TTL_DONT_CACHE;
        }

        @Override
        public ResourceBundle newBundle(String baseName, Locale locale,
                String format, ClassLoader loader, boolean reload) throws IOException {
            if (!"app.utf8txt".equals(format) || !"demo.messages".equals(baseName)) {
                return null;
            }
            String relative = toResourceName(toBundleName(baseName, locale), "txt");
            Path file = directory.resolve(relative).normalize();
            if (!file.startsWith(directory)) {
                throw new IOException("Path escaped allowed bundle directory");
            }
            if (!Files.isRegularFile(file)) {
                return null;
            }
            Properties props = new Properties();
            try (Reader reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                props.load(reader);
            }
            Map<String, String> values = new HashMap<>();
            for (String key : props.stringPropertyNames()) {
                values.put(key, props.getProperty(key));
            }
            return new DataBundle(values);
        }
    }

    static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("app-bundles-");
        try {
            Path demo = directory.resolve("demo");
            Files.createDirectories(demo);
            Files.writeString(demo.resolve("messages.txt"),
                    "greeting=Hello\nshared=from-root\n", StandardCharsets.UTF_8);
            Files.writeString(demo.resolve("messages_vi.txt"),
                    "greeting=Xin chào\n", StandardCharsets.UTF_8);
            Files.writeString(demo.resolve("messages_en.txt"),
                    "greeting=Hi\n", StandardCharsets.UTF_8);

            ResourceBundle.Control control = new DiskControl(directory);
            ResourceBundle vi = ResourceBundle.getBundle("demo.messages",
                    Locale.forLanguageTag("vi-VN"), control);
            require("Xin chào".equals(vi.getString("greeting")), "vi greeting");
            require("from-root".equals(vi.getString("shared")), "parent fallback");
            require(vi.getLocale().equals(Locale.forLanguageTag("vi")), "vi candidate");
            System.out.println("vi=" + vi.getString("greeting"));
            System.out.println("vi-parent=" + vi.getString("shared"));
            System.out.println("resolved-locale=" + vi.getLocale().toLanguageTag());

            ResourceBundle en = ResourceBundle.getBundle("demo.messages",
                    Locale.forLanguageTag("en-US"), control);
            require("Hi".equals(en.getString("greeting")), "en greeting");
            System.out.println("en=" + en.getString("greeting"));

            ResourceBundle fr = ResourceBundle.getBundle("demo.messages",
                    Locale.forLanguageTag("fr-FR"), control);
            require("Hello".equals(fr.getString("greeting")), "root fallback");
            System.out.println("fr-root=" + fr.getString("greeting"));

            Files.writeString(demo.resolve("messages_vi.txt"),
                    "greeting=Chào mới\n", StandardCharsets.UTF_8);
            ResourceBundle updated = ResourceBundle.getBundle("demo.messages",
                    Locale.forLanguageTag("vi-VN"), control);
            require("Chào mới".equals(updated.getString("greeting")), "reload");
            System.out.println("updated=" + updated.getString("greeting"));

            try {
                updated.getString("not-found");
                throw new AssertionError("expected MissingResourceException");
            } catch (MissingResourceException expected) {
                System.out.println("unknown-key=MissingResourceException");
            }
            System.out.println("tests=PASS");
        } finally {
            try (Stream<Path> paths = Files.walk(directory)) {
                for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

### 6.1. Running the Example

In the directory containing `CustomBundleDemo.java`, with JDK 17 or later:

~~~bash
javac -encoding UTF-8 --release 17 CustomBundleDemo.java
java CustomBundleDemo
~~~

**Exact stdout** compiled/run on OpenJDK 24 with `--release 17`:

~~~text
vi=Xin chào
vi-parent=from-root
resolved-locale=vi
en=Hi
fr-root=Hello
updated=Chào mới
unknown-key=MissingResourceException
tests=PASS
~~~

The program automatically creates a temporary directory via `Files.createTempDirectory`, reads three UTF-8 files, and cleans them up in `finally`, modifying nothing in the source repository. The `require(...)` calls serve as assertions: if locale, parent, reload, or exception results are wrong, the program throws `AssertionError` rather than silently reporting PASS.

### 6.2. Why Does `getLocale()` Return `vi` Instead of `vi-VN`?

The target is `vi-VN`, but `messages_vi_VN.txt` does not exist. `DiskControl.newBundle` returns `null` for that candidate, allowing the algorithm to continue to `messages_vi.txt`. Hence the selected bundle has locale `vi`, and:

~~~text
resolved-locale=vi
~~~

**`Requested locale` differs from `found locale`.** An application logging or displaying locale status must understand this distinction.

### 6.3. Why Can `shared` Be Read from `vi`?

File `messages_vi.txt` contains only `greeting`. Root file `messages.txt` contains `shared`. `ResourceBundle.getBundle` builds the parent chain, so:

~~~text
vi-parent=from-root
~~~

That is **key fallback to the parent**, not `DiskControl.getFallbackLocale` switching to the JVM default locale. Those are two different mechanisms.

### 6.4. Why Does `fr-FR` Receive `Hello`?

Because root `messages.txt` exists, even when neither `messages_fr_FR.txt` nor `messages_fr.txt` exists, the loader can use root. The demo disabled default-locale fallback via `getFallbackLocale(...)=null`; **it did not disable the root candidate**.

### 6.5. Why Does Editing the `vi` File and Calling `getBundle` Show the New Value?

`DiskControl.getTimeToLive` returns `TTL_DONT_CACHE`. The new `ResourceBundle.getBundle` call reloads sources from disk instead of returning an old cached bundle:

~~~text
updated=Chào mới
~~~

**Do not get confused**: variable `vi`, fetched before the file edit, still holds the `Xin chào` snapshot. To observe the new content, the example binds `updated` from a subsequent `getBundle` call.

In a real application accessing translations thousands of times per second, choose an appropriate cache/TTL instead of disabling caching unconditionally.

### 6.6. Why Does a Missing Key Throw an Exception?

`updated.getString("not-found")` has no key in the `vi` bundle or root. The API throws `MissingResourceException`. The demo catches the **exact expected exception** and prints:

~~~text
unknown-key=MissingResourceException
~~~

Do not use `catch (Exception)` to turn every error into an empty string, as that can hide I/O errors, parser errors, or missing keys in deployment. In production UIs, you can use an explicit placeholder display policy alongside appropriate logging/metrics.

## 7. Safely Reading Data Outside the Classpath

In the example, files follow the standard naming convention:

~~~text
tmp-directory/
└── demo/
    ├── messages.txt
    ├── messages_vi.txt
    └── messages_en.txt
~~~

`toBundleName(baseName, locale)` constructs the bundle name from baseName and the candidate locale. `toResourceName(..., "txt")` turns package dots into separators and appends `.txt`. `Files.newBufferedReader(path, StandardCharsets.UTF_8)` opens the file **with an explicit charset**, and `Properties.load(Reader)` parses `key=value` syntax before transferring entries into `DataBundle`.

### 7.1. UTF-8 and Properties

`Properties.load(Reader)` processes **already-decoded characters** from `Reader`. Because the demo uses `Files.newBufferedReader(..., UTF_8)`, the value `Xin chào` is read accurately on JDK 17+ regardless of default charset.

Do not confuse this with `Properties.load(InputStream)`, which has a different encoding contract (ISO-8859-1 per spec). If you have UTF-8 bytes and want to use `Properties` as a parser, open a `Reader` with `StandardCharsets.UTF_8` so behavior is intentional.

Even though the example uses `.txt`, the contents still follow `Properties` grammar; do not call this a JSON parser. If the source is JSON, use a safe JSON parser with schema validation, then put the resulting `Map` into the same `DataBundle`. Do not roll your own JSON parser with `String.split(...)` for data containing escapes or complex Unicode.

### 7.2. Allowlisting and Path Traversal

The demo permits only exact base name `"demo.messages"` and format `"app.utf8txt"`. It also resolves and normalizes the path and checks `file.startsWith(directory)` to prevent `..` segments from escaping the configured directory.

**Limitation of this illustrative check:** `Path.normalize()/startsWith()` is a syntactic check and **does not by itself prevent symbolic-link escapes, race conditions, or filesystem changes between checking and opening**. In production, accept directory/filenames only from trusted config, manage file permissions, prevent attackers from placing symlinks, and consider `toRealPath`/secure-directory operations if your threat model requires it.

Never let users pass an arbitrary baseName or file path from an HTTP request directly into a loader to access the filesystem as-is. Although ResourceBundle is meant for localization, custom loaders are **code with real I/O privileges** in the process.

### 7.3. Handling Missing Files Differently from Malformed Files

- **No bundle for candidate:** `newBundle` returns `null` so the algorithm tries other candidates.
- **File exists but read fails or format is invalid:** by design, report errors explicitly (e.g., `IOException` from `newBundle`), collect diagnostics/metrics, and avoid silently treating corrupt data as a valid translation.
- **No bundles exist including root:** `ResourceBundle.getBundle(...)` may throw `MissingResourceException`.
- **Bundle exists but key missing in parents too:** `getString(...)` throws `MissingResourceException`.

When integrating I/O from databases/networks, decide whether an outage should fail fast, serve an older snapshot (*stale-on-error*), or fall back cleanly. The ResourceBundle API does not decide SLAs, retries, or circuit breakers for your application.

## 8. Caching, Refreshing, and the Cost of Custom Sources

### 8.1. Default Caching

`ResourceBundle.getBundle` normally caches bundle instances by baseName, locale, class loader/module context, and related rules. When an external source changes, **calling `getBundle` again does not necessarily read the new file** while the default cache remains valid.

Ways to control this:

- `getTimeToLive`: sets TTL. `TTL_NO_EXPIRATION_CONTROL` sets no finite limit; `TTL_DONT_CACHE` disables caching.
- `needsReload`: indicates whether the bundle should reload once TTL expires, e.g., based on file last-modified or resource version.
- `ResourceBundle.clearCache()` / `ClassLoader` overload: clears caches within API-documented scope; avoid treating it as a single-key update operation.
- **Dedicated repository/service cache**: useful for DB/HTTP with batch fetching, asynchronous refresh, circuit breakers, and metrics.

In production, `TTL_DONT_CACHE` can turn **every bundle fetch** into multiple disk/DB/network accesses across candidate locales. If the application calls `getBundle` per UI label, the cost becomes significant. Fetching/caching the bundle once per request/UI view helps, provided an appropriate invalidation mechanism exists.

### 8.2. Positive `getTimeToLive` Does Not Mean Reloading on Every Expiration

When a cached bundle's TTL expires, the system can call `needsReload(...)` to check whether the source changed. If reload is unnecessary, the cache can keep using the old bundle per contract. Thus for HTTP/DB data, `needsReload` must use a **genuinely reliable** change criterion (version, ETag, appropriate lastModified) instead of assuming "TTL expired = new data".

Test states including **missing file**, **newly added file**, **deleted file**, **concurrent updates**, and **negative caching**. ResourceBundle can also cache "bundle does not exist" markers under TTL rules; for instance, newly added translations may not appear immediately until cache expiry.

### 8.3. Thread Safety and Snapshot Atomicity

`ResourceBundle` can be accessed concurrently. `DataBundle` in the demo uses `Map.copyOf` to keep data immutable once constructed. `DiskControl` holds an immutable `Path` and keeps no mutable state between callbacks, making it suitable for concurrent access at the example's scope.

**Important contract:** if your `Control` has mutable fields such as HTTP client state, cache Maps, or counters, the implementation must be thread-safe. `ResourceBundle.getBundle` **does not synchronize all custom Control callback invocations** for you.

With databases/HTTP, build consistent snapshots: never let a bundle load half of version A and half of version B. Use versioned snapshots, proper transactions, or atomic replacement. If a reload fails, do not replace a previous good translation with an empty Map unless explicitly intended by policy.

## 9. Major Boundary Since Java 9+: Named Modules Do Not Use Control Like Classpath

**Crucial point when learning this API in modern Java:**

`ResourceBundle.Control` remains supported **for callers running in the unnamed module/classpath**, as in `CustomBundleDemo` above. However, when the **caller belongs to a named module**, the `ResourceBundle.getBundle(..., ResourceBundle.Control)` overloads **are unsupported** and throw `UnsupportedOperationException`. Do not drop the Control example into `module-info.java` and assume it will work.

For named modules, Java provides **`java.util.spi.ResourceBundleProvider`**. This is not an obsolete replacement for ResourceBundle; it is the proper extension mechanism under JPMS.

| Aspect | Unnamed Module / Classpath | Named Module |
| --- | --- | --- |
| Custom source | `ResourceBundle.Control.newBundle` | `ResourceBundleProvider.getBundle` |
| Search location | `getFormats`/`toBundleName`/`newBundle` | Provider code or `AbstractResourceBundleProvider` |
| Exposing loader | Pass `control` to `getBundle` | `module-info.java` uses `uses` and `provides` |
| Can read custom files/DB/API? | Yes, implemented by Control | Yes, implemented by provider |
| Caching/fallback | Control TTL/callbacks | Designed per provider and ResourceBundle contract |
| Avoid confusion | Do not use Control overloads in named callers | Do not use `ResourceBundleControlProvider` instead of `ResourceBundleProvider` |

`ResourceBundleControlProvider` is a separate SPI used to supply a Control for no-Control `getBundle` overloads in classpath apps; **it is ignored in named modules**. Do not confuse the two interfaces.

## 10. Complete Named-Module Example with ResourceBundleProvider

This example uses an **in-memory provider** to focus on service registration and lookup inside a named module. Afterward, you can replace the `ListResourceBundle` construction with file/DB reading code; see Section 11.

Project layout:

~~~text
module-demo/
└── src/
    └── app.i18n/
        ├── module-info.java
        └── demo/
            ├── Main.java
            ├── spi/
            │   └── MessagesProvider.java
            └── internal/
                └── EnvMessagesProvider.java
~~~

### 10.1. module-info.java

File `src/app.i18n/module-info.java`:

~~~java
module app.i18n {
    uses demo.spi.MessagesProvider;
    provides demo.spi.MessagesProvider with demo.internal.EnvMessagesProvider;
}
~~~

`uses` declares that the caller module consumes the service; `provides` registers the implementation. Here both consumer and provider sit in **the same named module** for simplicity. Larger apps can separate the SPI module, provider modules, and consumer modules with appropriate `requires`/visibility.

### 10.2. Creating the SPI Named per Convention

File `src/app.i18n/demo/spi/MessagesProvider.java`:

~~~java
package demo.spi;

public interface MessagesProvider extends java.util.spi.ResourceBundleProvider {}
~~~

Per the `ResourceBundleProvider` contract, when base name is `demo.Messages`, the expected SPI type name is `demo.spi.MessagesProvider` — **base name's package + ".spi." + simple name + "Provider"**. Follow this exact naming convention rather than picking an arbitrary service interface name and expecting `ResourceBundle.getBundle` to find it.

### 10.3. Providing the ResourceBundle via Provider

File `src/app.i18n/demo/internal/EnvMessagesProvider.java`:

~~~java
package demo.internal;

import demo.spi.MessagesProvider;
import java.util.*;

public final class EnvMessagesProvider implements MessagesProvider {
    public ResourceBundle getBundle(String baseName, Locale locale) {
        if (!"demo.Messages".equals(baseName)) return null;

        if (Locale.forLanguageTag("vi").equals(locale)) {
            return new ListResourceBundle() {
                protected Object[][] getContents() {
                    return new Object[][]{{"greeting", "Xin chào"}};
                }
            };
        }

        if (Locale.ROOT.equals(locale)) {
            return new ListResourceBundle() {
                protected Object[][] getContents() {
                    return new Object[][]{{"greeting", "Hello"}};
                }
            };
        }
        return null;
    }
}
~~~

The provider returns `null` for candidate locales it does not supply; ResourceBundle lookup can continue with other candidates. The class is registered in `module-info.java`, so callers never instantiate it directly.

The example provider returns a small `ListResourceBundle`; **this is not an external-file loader**. The second example aims to demonstrate JPMS configuration rather than misusing `Control` in the wrong environment. To supply data from a real custom source, back `getContents` with a controlled repository snapshot, or return an appropriate `DataBundle` from the provider.

### 10.4. Caller Using getBundle Without Passing Control

File `src/app.i18n/demo/Main.java`:

~~~java
package demo;

import java.util.*;

public final class Main {
    public static void main(String[] args) {
        ResourceBundle vi = ResourceBundle.getBundle("demo.Messages",
                Locale.forLanguageTag("vi-VN"));
        System.out.println("named-vi=" + vi.getString("greeting"));

        ResourceBundle fr = ResourceBundle.getBundle("demo.Messages",
                Locale.forLanguageTag("fr-FR"));
        System.out.println("named-fr-root=" + fr.getString("greeting"));
    }
}
~~~

These classes are **runnable** on Java 17+ with no external dependencies. Unlike `CustomBundleDemo`, this caller **does not pass `ResourceBundle.Control`**.

### 10.5. Compiling and Running the Named Module

From the `module-demo` directory.

Linux/macOS Bash:

~~~bash
mkdir -p out
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
~~~

Then run `javac` with module source path specifying all four files:

~~~bash
javac -encoding UTF-8 --release 17 -d out --module-source-path src src/app.i18n/module-info.java src/app.i18n/demo/spi/MessagesProvider.java src/app.i18n/demo/internal/EnvMessagesProvider.java src/app.i18n/demo/Main.java
java --module-path out -m app.i18n/demo.Main
~~~

**Exact stdout**, compiled/run on OpenJDK 24 with `--release 17`:

~~~text
named-vi=Xin chào
named-fr-root=Hello
~~~

The caller requested `vi-VN` while the provider only supplies `vi` and `ROOT`, so it receives `Xin chào`. The caller requested `fr-FR` with no French available, so it falls back to root `Hello`.

**Important:** this example uses a provider to show proper service naming, `uses`/`provides`, and JPMS lookup. If your project currently runs on the classpath, you do not have to migrate to named modules just to read external translations; choose based on your actual deployment architecture.

## 11. Integrating Databases, JSON, or APIs into Bundles

When replacing disk files with another source, the `ResourceBundle` interface stays the same. Visualize the pipeline:

~~~text
Locale + baseName
      |
      v
Custom Control (classpath) or ResourceBundleProvider (module)
      |
      v
Repository.load(locale)
      |
      +--> JSON/XML file
      +--> database query
      +--> configuration service/HTTP API
      +--> in-memory snapshot
      |
      v
Validate schema + normalize data + immutable Map
      |
      v
DataBundle -> getString(key)
~~~

### 11.1. Database

A repository might query a table:

| bundle_name | locale_tag | key | value | version |
| --- | --- | --- | --- | --- |
| demo.messages | vi | greeting | Xin chào | 7 |
| demo.messages | en | greeting | Hi | 4 |
| demo.messages | root | shared | from-root | 2 |

This is an **illustrative schema table**; no database is needed to run the demo.

Use **parameterized queries**, connection pooling, timeouts, batch fetching of full locale snapshots, and transaction consistency; do not query the database **on every** `handleGetObject` call. If `handleGetObject` has side effects or performs I/O, fetching keys can trigger many round trips and unpredictable latency.

Best practice: have the provider/control fetch data once per `baseName` + candidate locale, build a **Map snapshot**, and wrap it in `DataBundle`. Under concurrent requests, ensure caches and snapshots are thread-safe.

### 11.2. JSON/XML

When reading JSON or XML, use a proper parser and guard against untrusted input by bounding file size, nesting depth, and key count. XML parsers must be configured to **prevent external entities/XXE** per the chosen parser API. `Properties.loadFromXML` is also an option with its own format when the source uses supported XML properties formatting.

However, **do not force arbitrary JSON into `Properties.load(Reader)`** as in the demo: that code only understands properties grammar. After parsing, convert keys/values into a Map and verify all keys are strings, values have the expected type, and required fields are non-empty per business rules.

### 11.3. HTTP/CMS

Remote services need:

- Connection/read timeouts; never let a UI prompt block indefinitely on network I/O.
- Version/ETag caching; explicit TTL and stale-on-error policies.
- Bounded retries with backoff; never amplify failures infinitely.
- TLS/certificate validation, authentication, secrets handling, and authorization.
- Output escaping/encoding of translated text during **rendering** (HTML, SQL, log formatting), as translated strings may come from external sources.
- Versioned snapshots to prevent half of a locale coming from version A and half from version B.

If you do not need the `ResourceBundle` interface, a dedicated typed localization service may fit better. Do not force every dynamic data source through `ResourceBundle` at all costs.

## 12. Subtle Details When Designing Fallback

### 12.1. Fallback Locale Differs from Parent Fallback

In the main demo, `getFallbackLocale(...) == null` means **do not try the JVM default locale** if the target is missing. Yet root `messages.txt` can still participate in the candidate chain, and key `shared` still comes from the parent bundle.

If you want a policy like "missing Vietnamese falls back to English" rather than root, you can design a custom fallback, but you must decide whether it applies **at the bundle level** or **at the key level**. Avoid having different screens/locales implicitly follow different rules that users cannot predict.

### 12.2. Missing Locale and Missing Key Are Two Distinct Conditions

- **Missing locale variant:** `newBundle` returns `null` for that candidate; Java tries the next candidate.
- **Missing key:** a bundle is found, but the key is absent; Java checks parent keys and throws `MissingResourceException` if still not found.
- **Missing all bundles:** `ResourceBundle.getBundle` throws `MissingResourceException` at the factory step.

Do not check `getLocale() == requestedLocale` as an absolute success condition, because valid fallback can return a parent locale. For content requiring an exact language with no fallback, write a policy checking whether `getLocale()` is within the permitted locale set.

### 12.3. Keys May Come from Multiple Sources in the Parent Chain

A `vi` bundle might only override `greeting`, while `shared` comes from root. This common design avoids duplicating strings, but can produce **mixed-language UIs** if keys are missing. In production, add per-locale completeness tests or warn when fallback is used for critical user-facing keys.

### 12.4. Key Enumeration Includes Parents

If a custom `ResourceBundle` subclass enumerates only the local Map in `getKeys()`, callers using `getKeys` or `keySet` will miss inherited keys. The pattern `getKeys() = Collections.enumeration(keySet())` paired with overriding `handleKeySet()` as in `DataBundle` includes parent keys per contract.

## 13. Common Errors and How to Handle Them

| Symptom | Cause | Check / Fix |
| --- | --- | --- |
| `MissingResourceException` even though file exists | Wrong `baseName`/locale/path or loader config | Print/trace resource names from `toBundleName/toResourceName`; inspect actual directory |
| Bundle cannot see files outside JAR | Default loader searches only classpath/module resources | Use `Control.newBundle` (classpath) or provider (module) |
| `Control` throws `UnsupportedOperationException` | Calling Control overload from a **named module** | Switch to `ResourceBundleProvider` and `uses/provides` |
| Vietnamese file has corrupted encoding | Wrong parser overload or unspecified charset | `Files.newBufferedReader(..., UTF_8)` + `Properties.load(Reader)` |
| Still reading old text after editing file | ResourceBundle cache still valid or old instance retained | Check TTL/`needsReload`/`clearCache`; fetch a new instance |
| Editing file works, but every request is slow | `TTL_DONT_CACHE` in production causing excessive I/O | Design reasonable TTLs and cached snapshots |
| French lookup receives English/root | Allowed by fallback/candidate policy | Check `getLocale()`; restrict fallback per business rules |
| Key missing despite valid locale | Key absent in both local and parent bundles | Throw `MissingResourceException` properly; write completeness tests |
| `getKeys()` omits parent keys | Subclass iterates only local Map | Use `keySet()` combined with `handleKeySet()` as shown |
| JSON loader fails to parse file | Using `Properties.load` for non-properties JSON grammar | Use a proper JSON parser |
| Inconsistent language across requests | Source modified mid-flight or inconsistent snapshot cache | Versioning, atomic snapshots, synchronized cache updates |
| Two processors/services write duplicate translation keys | Conflict in source data | Validate unique keys and precedence rules |
| `newBundle` hangs the UI | Blocking remote I/O inside bundle lookup | Timeouts, caching, prefetching, and asynchronous refresh |
| Path escapes allowed directory | `baseName`/locale/path built from untrusted input | Allowlisting, resolve/normalize, filesystem permissions, symlink rules |
| Tests pass on dev machine but fail in CI | Different default locale or file paths | Temp directories, explicit Locales, disable default fallback in fixtures |
| Named module cannot find provider | Wrong SPI naming convention or missing `uses`/`provides` | Check `module-info.java`, service type name, and module path |

## 14. Testing Checklist for Custom-Source ResourceBundles

A good test checks more than a single successful `getString`:

1. **Closest locale:** target `vi-VN` selects `vi` when `vi_VN` is absent.
2. **Parent fallback:** key missing in `vi` resolves from root.
3. **No specific locale:** `fr-FR` falls back to root if permitted.
4. **No default-locale fallback:** `getFallbackLocale(...)=null` keeps tests independent of CI machines.
5. **Hot update:** modify data and assert a fresh `getBundle` sees the update per TTL.
6. **Old snapshot:** bundle instances acquired before update do not automatically change.
7. **Missing key:** verify `MissingResourceException`; do not silently return `""`.
8. **Missing all resources:** verify the factory throws `MissingResourceException` when no root/locale matches.
9. **UTF-8 Unicode:** Vietnamese characters and diacritics display accurately.
10. **Thread safety:** concurrent lookups on the same snapshot cause no data races or hidden Map mutations.
11. **Source outage:** file/DB/HTTP unavailability, timeouts, retries, and explicit stale/fail policies.
12. **JPMS smoke test:** compile/run named module and service provider rather than assuming Control always works.
13. **Security:** path handling, key-count/size limits, schema validation, and file permissions.
14. **Performance:** measure actual I/O when caches expire.

In the main demo, automated assertions verify items (1)–(5), (7), and related outcomes; the named-module exercise verifies mechanism (12). The remaining items are extended tests for production systems and are not implicitly claimed as covered by the demo.

## 15. Self-Assessment Questions

**Question 1.** Why can't you simply call default `ResourceBundle.getBundle(...)` to read files from a config directory outside the JAR?

**Answer:** The default loader searches class/properties resource bundles via classpath/module strategies; it does not automatically know about your external directory, filenames, or custom formats. You need an appropriate loader or repository/provider integration.

**Question 2.** Does `ResourceBundle.Control.newBundle` returning `null` always mean an application error?

**Answer:** No. It normally means a bundle **does not exist for a candidate locale/format**, allowing Java to try other locales. Errors on an existing but malformed source should be distinguished explicitly.

**Question 3.** Does `getFallbackLocale(...) == null` prevent `vi-VN` from using `vi` and root?

**Answer:** No. It disables trying the **JVM default locale**, not the candidate/parent chain.

**Question 4.** Why does `vi.getString("shared")` return `from-root`?

**Answer:** `vi` only has key `greeting`, while root has `shared`. When a key is missing in the locale bundle, ResourceBundle searches the parent.

**Question 5.** `getBundle` returned a bundle; why can `getLocale()` be `vi` when `vi-VN` was requested?

**Answer:** Because no specific `vi-VN` bundle existed, candidate `vi` was selected; `getLocale()` reports the **actually selected** locale.

**Question 6.** Why did the demo have to call `getBundle` again after updating the file?

**Answer:** The old bundle is an immutable snapshot; `TTL_DONT_CACHE` makes the new lookup read the updated file rather than mutating existing instances.

**Question 7.** Why shouldn't `TTL_DONT_CACHE` be used in every database-backed translation app?

**Answer:** Every bundle fetch can trigger multiple database queries or remote calls, adding latency and load. Production systems need appropriate caching and refresh strategies.

**Question 8.** Can an application migrated to a JPMS named module keep calling `getBundle(baseName, locale, control)`?

**Answer:** No. Overloads accepting `ResourceBundle.Control` do not support named-module callers; use `ResourceBundleProvider` with service registration.

**Question 9.** Does `ResourceBundleProvider` replace using `ResourceBundle` altogether?

**Answer:** No. It is the **mechanism that supplies ResourceBundles** for modular lookups; consumers still call `ResourceBundle.getBundle(...)` and `getString(...)`.

**Question 10.** Why isn't `Properties.load(InputStream)` equivalent to `Properties.load(Reader)` for UTF-8 files?

**Answer:** The two overloads have different byte-decoding rules. To enforce UTF-8, the demo creates a `Reader` via `Files.newBufferedReader(..., StandardCharsets.UTF_8)` and calls `load(Reader)`.

### Hands-On Exercises

1. Add `messages_vi_VN.txt` with `greeting=Chào Việt Nam`; verify `getLocale()==vi-VN` for target `vi-VN`.
2. Remove the root file; request `fr-FR` and verify `MissingResourceException` (keeping `getFallbackLocale==null`).
3. Add key `onlyEn` in `messages_en.txt`; confirm `vi` **cannot** read this key unless fallback to default locale occurs.
4. Change `TTL_DONT_CACHE` to a positive TTL and implement `needsReload` using file modification/version, writing an update test that avoids failing on filesystem timestamp granularity.
5. Write a `JsonControl` or named-module provider backed by a repository parsing schema-validated JSON into an immutable `DataBundle`.
6. Add tests for UTF-8 files with Vietnamese diacritics, `\u` escapes, and continuation lines per Properties syntax.
7. Test a named-module caller invoking a `Control` overload in a separate test; confirm `UnsupportedOperationException`, then migrate to the valid SPI.
8. Design a translation DB table with base name, locale tag, key, text, and version; build tests for atomic snapshots and cache invalidation.

## 16. Current Official Documentation

- [Java SE 26 — ResourceBundle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): lookup, locale fallback, parent chain, caching, and named-module boundaries.
- [Java SE 26 — ResourceBundle.Control](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html): `newBundle`, `getFormats`, `getCandidateLocales`, `getTimeToLive`, `needsReload`, and customization.
- [Java SE 26 — ResourceBundleProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): SPI for named modules, naming conventions, and `uses`/`provides`.
- [Java SE 26 — AbstractResourceBundleProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/AbstractResourceBundleProvider.html): base helper class for module resource providers.
- [Java SE 26 — ListResourceBundle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ListResourceBundle.html): storing key/value pairs in Java classes.
- [Java SE 26 — PropertyResourceBundle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html): properties-backed bundles.
- [Java SE 26 — Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Properties.html): `load(Reader)` and key/value syntax.
- [Java SE 26 — Locale](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): locale tags, language/region, and default locale.
- [Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): UTF-8 file I/O, temp directories, and streams.
- [Java SE 26 — ServiceLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): provider mechanism for modules.

**Takeaway:** `ResourceBundle` is the **interface for retrieving messages by locale**, while custom bundle sources can be plugged in via `Control` on the **classpath/unnamed module** or `ResourceBundleProvider` in **named modules**. Keep parent/fallback behavior clear, understand caching and snapshots, read UTF-8 text with explicit charsets, enforce source permissions, and test missing keys, refreshes, and locale fallbacks. Both approaches in this lesson use **APIs still supported in modern Java**.
