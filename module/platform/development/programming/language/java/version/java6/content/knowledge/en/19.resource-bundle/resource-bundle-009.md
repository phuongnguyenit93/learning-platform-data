# Testing Missing Bundles, Fallback, and Resource Changes in ResourceBundle

## 1. Objectives of This Lesson

A Java application using `java.util.ResourceBundle` often works properly in development because `Messages.properties` files are already present. Yet when deploying to a server, packaging JARs/modules, changing locales, or updating translations at runtime, subtle bugs can surface:

- Failing to find **an entire bundle family** due to a wrong name, wrong classpath, or missing packaged resources.
- Having a bundle yet **missing a key** in that locale and all parent bundles.
- Requesting locale `fr-CA` while actually receiving `fr` or the default locale `en`, yielding content the product did not intend.
- Loaded bundles remain in the **cache**, so editing a file on disk does not make the next `getBundle(...)` call automatically see the new translation.
- Adding a file for a previously missing locale while the program still sees the old root/fallback result due to caching.
- Calling `ResourceBundle.clearCache(...)` and assuming old `ResourceBundle` objects still referenced by the application automatically update their values.

This lesson progresses from **test case design**, **handling `MissingResourceException`**, and **verifying fallback order** to **testing resource changes and caching**. Examples use **Java 17+**, rely solely on current Java SE APIs, create test resources in a **temporary directory**, and clean up afterward.

Four distinct questions must be verified separately:

1. **Does a bundle exist?** Does `ResourceBundle.getBundle(...)` return an object or throw `MissingResourceException`?
2. **Which bundle was selected?** Which actual locale does `bundle.getLocale()` return?
3. **Where does a key come from?** Does `bundle.getString(key)` resolve from the current bundle/parent chain or throw an exception?
4. **When a file changes, when does the new version appear?** Does `getBundle(...)` return a cached instance, a reloaded instance, or an old object still held by code?

These dimensions are independent; a test asserting only "does not throw an exception" is insufficient to prove fallback works correctly.

## 2. Bundle Lookup and Key Lookup Model

A `Messages` family may contain:

~~~text
Messages.properties             root bundle (Locale.ROOT)
Messages_en.properties          general English
Messages_fr.properties          general French
Messages_fr_CA.properties       Canadian French
~~~

Suppose the JVM default is `en-US`. When calling:

~~~java
ResourceBundle bundle = ResourceBundle.getBundle(
        "Messages", Locale.CANADA_FRENCH);
~~~

This is an **in-program snippet** importing `java.util.ResourceBundle` and `java.util.Locale`.

Java searches for bundles using the candidate locales of the requested locale. If `Messages_fr_CA` exists, it is selected and can link parents as follows:

~~~text
Messages_fr_CA
       |
       v
Messages_fr
       |
       v
Messages (root)
~~~

If a key is missing in `fr-CA`, `getString(...)` checks `fr` and then root. **It does not jump to `Messages_en`** just because the JVM default is English.

Conversely, if the requested locale is `de-DE` and no localized German bundle exists at all, default bundle selection may try the **JVM default locale `en-US`** before falling back to root. When `Messages_en.properties` exists, the `en` bundle may be selected.

Diagram separating both fallback mechanisms:

~~~text
A. Bundle selection:
 requested locale: de-DE
       |
       +--> de-DE? no
       +--> de?    no
       +--> root?  yes, hold in reserve
       +--> JVM default en-US?
                    |
                    +--> en-US? no
                    +--> en?    yes --> select en

B. Key lookup AFTER selecting bundle fr-CA:
  getString("title")
       |
       +--> fr-CA has key?  no
       +--> fr has key?     no
       +--> root has key?   no
       +--> MissingResourceException
  (DOES NOT search en)
~~~

**Test both bundle-selection fallback and per-key fallback.** Observing `bundle.getLocale() == fr-CA` only tells you **which bundle was selected**, not that every key came directly from `Messages_fr_CA.properties`.

## 3. Classifying Error and Outcome Types

| Scenario | Call That May Fail | Result / Exception |
| --- | --- | --- |
| Wrong base name or no matching bundle | `ResourceBundle.getBundle("AbsentMessages", ...)` | `MissingResourceException` |
| Family exists, but key missing in all parents | `bundle.getString("unknown.key")` | `MissingResourceException` |
| Regional locale missing, language bundle exists | `getBundle("Messages", Locale.CANADA_FRENCH)` | May select `fr`; **not an error** |
| No localized bundle for target; default-locale bundle exists | `getBundle("Messages", Locale.GERMANY)` | May select `en` when default is `en-US` |
| Target missing, default fallback disabled, root exists | `getBundle(..., getNoFallbackControl(...))` | Selects root bundle |
| Same key exists in child and parent | `bundle.getString("greeting")` | Child value takes precedence |
| Property file changes while bundle is cached | Next `getBundle(...)` call | May still return old value |
| New file added for previously missing locale | Next `getBundle(...)` call | May still return prior cached fallback result |
| Cache cleared, but old bundle reference held | `oldBundle.getString("key")` | Old object **does not auto-update** |

`MissingResourceException` can arise at **two distinct stages**. In tests, separate the `getBundle(...)` block from `getString(...)` so you know whether the family could not be found or a key was missing.

Example handling an optional key:

~~~java
static String getOrMissing(ResourceBundle bundle, String key) {
    try {
        return bundle.getString(key);
    } catch (MissingResourceException e) {
        return "<missing>";
    }
}
~~~

This is a **snippet inside a class** importing `java.util.ResourceBundle` and `MissingResourceException`; it does not alter Java's policy. The string `<missing>` is an **application-chosen placeholder**, not a default value of `ResourceBundle`.

For **required** keys (such as security error messages or essential labels), tests should generally fail when a key is missing rather than swallowing the error and returning an empty string.

## 4. Determining Exact Expected Fallback Results

A good test knows **which resource files are provided** and **which JVM default locale is active**.

Given this data:

~~~properties
# Messages.properties (root)
greeting=Root hello
shared=Root shared
~~~

~~~properties
# Messages_fr.properties
greeting=Bonjour
~~~

~~~properties
# Messages_fr_CA.properties
region=Quebec
~~~

~~~properties
# Messages_en.properties
greeting=Hello
only_en=English only
~~~

Key assertions are:

| Requested Locale | Condition | Expected `getLocale()` | Expected Lookup |
| --- | --- | --- | --- |
| `fr-CA` | `fr-CA` and `fr` exist | `fr-CA` | `region=Quebec` from child |
| `fr-CA` | Key `greeting` absent in child | `fr-CA` | `Bonjour` from parent `fr` |
| `fr-CA` | Key `shared` only in root | `fr-CA` | `Root shared` from root |
| `fr-CA` | `only_en` only in `en` | `fr-CA` | **Missing key**, even with JVM default `en-US` |
| `fr-FR` | No `fr-FR`, `fr` exists | `fr` | `Bonjour` |
| `de-DE` | No `de`, default `en-US` | `en` under default lookup | `Hello` |
| `de-DE` | No `de`, default fallback disabled | `Locale.ROOT` | `Root hello` |
| `es-ES` | No `es` yet, default fallback disabled | `Locale.ROOT` | Root bundle |
| `es-ES` | `Messages_es` added and reloaded | `es` | `Hola` |

Pairs of outcomes should be verified with **`getLocale()` and `getString(key)`**, not merely by the filename a developer guesses will be picked.

### 4.1. `Locale.ROOT` Differs from `Locale.ENGLISH`

`Messages.properties` is the **root bundle**, corresponding to `Locale.ROOT`; `Messages_en.properties` corresponds to `en`. These two bundles can exist independently, hold different values, and be selected at different stages.

If the product baseline is English, you can put full English values in root and let locale-specific bundles override them. However, **root does not inherently mean English** — that is a content decision made by the product team.

### 4.2. Understanding `getNoFallbackControl` Properly

On the **classpath/unnamed module**, you can construct:

~~~java
ResourceBundle.Control noDefault =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle result = ResourceBundle.getBundle(
        "Messages", Locale.GERMANY, loader, noDefault);
~~~

This is a **snippet** with `loader` configured to locate `Messages*.properties`.

This Control **prevents trying the JVM default locale** when the target has no localized bundle. It **does not** disable the `de-DE → de → root` candidates and does not disable parent-chain lookup. In the test suite above, if German is absent and root exists, it selects root.

**Important limitation:** `ResourceBundle.getBundle(...)` overloads taking `ResourceBundle.Control` are unsupported when the caller is in a **named module**; Java throws `UnsupportedOperationException`. Under JPMS, use module-aware `getBundle(...)`, `ResourceBundleProvider`, and application-layer fallback policies. The demo below runs on the **classpath** specifically to test Control.

## 5. Cache: Why Editing a File Does Not Mean Reloading

`ResourceBundle.getBundle(...)` **caches results via Java's mechanism**, keyed on information such as base name, locale, and class loader/module context. The default `ResourceBundle.Control` uses `TTL_NO_EXPIRATION_CONTROL`: if a bundle is already cached for that load path and has not been reclaimed/cleared, calling again typically returns the old instance without checking whether the file changed.

This applies to both:

- **Existing bundles:** changing `LiveMessages.properties` from `message=v1` to `message=v2` can leave subsequent lookups returning `v1`.
- **Nonexistent bundles:** if `Messages_es.properties` is missing, the loader may cache a **negative lookup result** or the root fallback result. Creating `Messages_es.properties` and calling again may still fail to see Spanish.

Verified demo behavior:

~~~text
Before file edit: v1
After edit, cached: v1
After clearCache: v2
Old reference: v1
Before adding es: root
After adding es, cached: root
After adding es, refreshed: es
es greeting: Hola
~~~

Do not interpret this as meaning the cache holds *every* file change forever under all circumstances: class loaders, reference reachability, TTLs, and reload rules can vary. This test **fixes the common case**: same loader, property bundles at file URLs, default cache, no automatic TTL reload.

### 5.1. `ResourceBundle.clearCache(ClassLoader)`

API:

~~~java
ResourceBundle.clearCache(loader);
~~~

removes `ResourceBundle` cache entries associated with the specified class loader. The next `getBundle(...)` call **gets the chance to reload** from current resources.

**Do not mistake this for mutating previously returned objects.**

~~~text
ResourceBundle old = getBundle(...)   -> old.message = v1

Edit LiveMessages.properties          -> file.message = v2

getBundle(...) before clearCache      -> cached.message = v1

clearCache(loader)

ResourceBundle fresh = getBundle(...) -> fresh.message = v2

old.getString("message")              -> v1 (still the old object)
~~~

A service needing hot reload **must replace the reference in use**, such as updating a snapshot/supplier holding the new bundle through a thread-safe mechanism, rather than merely clearing the cache.

### 5.2. Zero-Argument `clearCache()`

`ResourceBundle.clearCache()` has a cache scope tied to the **caller module** per current Javadoc; it is not a guarantee to "wipe every bundle in every module and class loader across the whole JVM."

In tests using a custom `URLClassLoader`, call **`clearCache(loader)`** to evict only bundles loaded by that loader. Using this method prevents tests from disturbing unrelated resource bundles in other components of the process.

### 5.3. TTL and Automatic Reload Strategies

`ResourceBundle.Control` on the classpath/unnamed module lets you configure cache behavior via:

- `getTimeToLive(baseName, locale)`: TTL duration for cached bundles.
- `needsReload(baseName, locale, format, loader, bundle, loadTime)`: decides whether to reload once a cache entry's TTL expires.
- `TTL_NO_EXPIRATION_CONTROL`: never expires automatically due to TTL under default mode.
- `TTL_DONT_CACHE`: does not retain instances in the standard cache.

Subtle detail: **TTL expiration does not itself assert that a file changed**; `needsReload(...)` is consulted per contract when an entry expires. Do not set an ultra-low TTL or `TTL_DONT_CACHE` in production just to avoid designing an explicit resource update mechanism, as it can introduce significant I/O overhead.

When resources reside inside a JAR/module or immutable package, the reliable approach is typically **redeploying/versioning the artifact**. Modifying an in-use JAR directly and calling `clearCache` is not a reliable hot-reload protocol, especially when class loaders and URL connections maintain their own caches.

## 6. Isolating Tests from the Developer Machine

`ResourceBundle` tests easily turn "false green" or "false red" because they read from the CI runner's classpath/module path instead of the intended fixture files.

Principles:

1. **Create dedicated fixtures** in a readable/writable temporary directory. Never mutate the running application's real bundle files.
2. **Use dedicated base names or class loaders** to minimize cache collisions and name clashes with other resources.
3. Point a `URLClassLoader` at the fixture and pass that loader directly to `getBundle(...)`. In the demo test, the parent loader is `null` so it cannot accidentally pick up `Messages.properties` from the app's classpath.
4. **Set the default locale deliberately** if a test depends on default fallback; save the previous value and restore it in `finally`.
5. **Do not let tests mutating `Locale.setDefault(...)` run in uncoordinated parallel execution**, because the default locale is JVM-global state.
6. Isolate cases with and without `Control`: to prevent an earlier lookup's cache entry from affecting a later case, clear the loader's cache before switching fallback strategies.
7. When editing files, explicitly assert "old before `clearCache`, new after `clearCache`" rather than assuming the OS notifies `ResourceBundle` automatically.
8. Close `URLClassLoader` after tests, delete temp directories, and restore global state. On Windows, files can fail to delete if a JAR/loader remains open, so closing loaders before cleanup is crucial.

Integration tests over the artifact's real classpath are also essential, but **isolated folder tests** pinpoint bugs in fallback rules without interference from third-party library resources.

## 7. Complete Java 17+ Example: Creating Resources, Testing Errors/Fallback/Cache, and Cleanup

The **`BundleTestingDemo.java`** example below includes a complete `main`. It creates `Messages*.properties` and `LiveMessages.properties` inside a temporary directory and uses `URLClassLoader` to read them without requiring learners to prepare extra source files.

Things verified in a single run:

- `fr-CA` resolves keys from three levels: `fr-CA`, `fr`, and root.
- Key `only_en` present in English **does not** appear in the `fr-CA` branch.
- `de-DE` falls back to JVM default `en-US` and picks `en` under default lookup.
- `de-DE` picks root with `getNoFallbackControl(...)`.
- Nonexistent base name is detected via `MissingResourceException`.
- Nonexistent key is detected via `MissingResourceException`.
- Editing `LiveMessages.properties` still returns the old version before `clearCache(loader)`.
- After clearing cache, a newly loaded bundle reads `v2`; the old reference still holds `v1`.
- Adding `Messages_es.properties` after a failed lookup still returns root until cache is cleared, after which it selects `es` and message `Hola`.

### 7.1. Full Source of `BundleTestingDemo.java`

~~~java
import java.io.IOException;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.Locale;
import java.util.MissingResourceException;
import java.util.ResourceBundle;
import java.util.stream.Stream;

public class BundleTestingDemo {
    private static final ResourceBundle.Control NO_DEFAULT =
            ResourceBundle.Control.getNoFallbackControl(
                    ResourceBundle.Control.FORMAT_PROPERTIES);

    private static void write(Path folder, String file, String contents)
            throws IOException {
        Files.writeString(folder.resolve(file), contents, StandardCharsets.UTF_8);
    }

    private static String label(Locale locale) {
        return Locale.ROOT.equals(locale) ? "root" : locale.toLanguageTag();
    }

    private static String getOrMissing(ResourceBundle bundle, String key) {
        try {
            return bundle.getString(key);
        } catch (MissingResourceException e) {
            return "<missing>";
        }
    }

    public static void main(String[] args) throws Exception {
        Locale previous = Locale.getDefault();
        Path folder = Files.createTempDirectory("resource-bundle-demo-");
        try {
            write(folder, "Messages.properties",
                    "greeting=Root hello\nshared=Root shared\n");
            write(folder, "Messages_fr.properties", "greeting=Bonjour\n");
            write(folder, "Messages_fr_CA.properties", "region=Quebec\n");
            write(folder, "Messages_en.properties",
                    "greeting=Hello\nonly_en=English only\n");
            write(folder, "LiveMessages.properties", "message=v1\n");

            try (URLClassLoader loader = new URLClassLoader(
                    new URL[] {folder.toUri().toURL()}, null)) {
                Locale.setDefault(Locale.US);

                ResourceBundle french = ResourceBundle.getBundle(
                        "Messages", Locale.CANADA_FRENCH, loader, NO_DEFAULT);
                System.out.println("fr-CA selected: "
                        + label(french.getLocale()));
                System.out.println("fr-CA region: "
                        + french.getString("region"));
                System.out.println("fr-CA greeting: "
                        + french.getString("greeting"));
                System.out.println("fr-CA shared: "
                        + french.getString("shared"));
                System.out.println("fr-CA only_en: "
                        + getOrMissing(french, "only_en"));

                ResourceBundle germanDefault = ResourceBundle.getBundle(
                        "Messages", Locale.GERMANY, loader);
                System.out.println("de-DE default fallback: "
                        + label(germanDefault.getLocale()));

                ResourceBundle.clearCache(loader);
                ResourceBundle germanStrict = ResourceBundle.getBundle(
                        "Messages", Locale.GERMANY, loader, NO_DEFAULT);
                System.out.println("de-DE no default fallback: "
                        + label(germanStrict.getLocale()));

                try {
                    ResourceBundle.getBundle(
                            "AbsentMessages", Locale.ROOT, loader, NO_DEFAULT);
                    throw new AssertionError("Missing base unexpectedly loaded");
                } catch (MissingResourceException e) {
                    System.out.println("Missing bundle: detected");
                }
                System.out.println("Missing key: "
                        + getOrMissing(french, "does_not_exist"));

                ResourceBundle old = ResourceBundle.getBundle(
                        "LiveMessages", Locale.ROOT, loader, NO_DEFAULT);
                System.out.println("Before file edit: "
                        + old.getString("message"));

                write(folder, "LiveMessages.properties", "message=v2\n");
                ResourceBundle cached = ResourceBundle.getBundle(
                        "LiveMessages", Locale.ROOT, loader, NO_DEFAULT);
                System.out.println("After edit, cached: "
                        + cached.getString("message"));

                ResourceBundle.clearCache(loader);
                ResourceBundle refreshed = ResourceBundle.getBundle(
                        "LiveMessages", Locale.ROOT, loader, NO_DEFAULT);
                System.out.println("After clearCache: "
                        + refreshed.getString("message"));
                System.out.println("Old reference: "
                        + old.getString("message"));

                Locale spanish = Locale.forLanguageTag("es-ES");
                ResourceBundle missingSpanish = ResourceBundle.getBundle(
                        "Messages", spanish, loader, NO_DEFAULT);
                System.out.println("Before adding es: "
                        + label(missingSpanish.getLocale()));

                write(folder, "Messages_es.properties", "greeting=Hola\n");
                ResourceBundle stillCached = ResourceBundle.getBundle(
                        "Messages", spanish, loader, NO_DEFAULT);
                System.out.println("After adding es, cached: "
                        + label(stillCached.getLocale()));

                ResourceBundle.clearCache(loader);
                ResourceBundle nowSpanish = ResourceBundle.getBundle(
                        "Messages", spanish, loader, NO_DEFAULT);
                System.out.println("After adding es, refreshed: "
                        + label(nowSpanish.getLocale()));
                System.out.println("es greeting: "
                        + nowSpanish.getString("greeting"));
            }
        } finally {
            Locale.setDefault(previous);
            try (Stream<Path> paths = Files.walk(folder)) {
                for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }
}
~~~

**Program design notes:**

- `write(...)` uses `Files.writeString` with `UTF-8`. Each time a filename is rewritten, its contents are replaced with the new version per default API behavior.
- `URLClassLoader` uses the dedicated fixture folder URL. Its parent is `null` to prevent accidentally picking up `Messages*.properties` from the host classpath.
- `Locale.setDefault(Locale.US)` only makes the `de-DE` fallback test deterministic; `finally` restores the old locale. **Do not mutate the JVM-wide default per request in a multi-user server.**
- `ResourceBundle.clearCache(loader)` between the two `de-DE` checks prevents the default-control test and no-default-control test from influencing each other via cache.
- `getOrMissing(...)` lets the demo keep running after testing a missing key; for required keys, a real test should assert that an exception is thrown.
- The temporary directory is deleted via `Files.walk(...)` after `URLClassLoader` closes; the stream is also closed by `try-with-resources`.
- `Comparator.reverseOrder()` ensures child files are deleted before parent directories.
- Does not overwrite any real project resources and does not alter the running JVM's classpath beyond the custom loader created.
- Uses `Stream.toList()`, `Files.writeString`, and `Locale.forLanguageTag`, all compatible with `--release 17`.

### 7.2. Compile and Run

Save the exact code above as `BundleTestingDemo.java` and run from its directory:

~~~sh
javac --release 17 BundleTestingDemo.java
java BundleTestingDemo
~~~

**Exact stdout** (compiled on JDK 24 with `--release 17` and run successfully):

~~~text
fr-CA selected: fr-CA
fr-CA region: Quebec
fr-CA greeting: Bonjour
fr-CA shared: Root shared
fr-CA only_en: <missing>
de-DE default fallback: en
de-DE no default fallback: root
Missing bundle: detected
Missing key: <missing>
Before file edit: v1
After edit, cached: v1
After clearCache: v2
Old reference: v1
Before adding es: root
After adding es, cached: root
After adding es, refreshed: es
es greeting: Hola
~~~

**What the results prove:**

- The `fr-CA` lines show per-key parent-chain fallback working properly; `only_en` remains missing because English is not in the parent chain.
- `de-DE default fallback: en` is **bundle-selection fallback** to the JVM default locale.
- `de-DE no default fallback: root` shows Control changes default fallback policy without removing root.
- The two `Missing...` lines distinguish a **missing bundle family** from a **missing key**.
- `After edit, cached: v1` shows editing a file does not automatically invalidate the cache in the fixture.
- `After clearCache: v2` proves a new lookup reads updated file content.
- `Old reference: v1` proves clearing the cache **does not mutate old objects**.
- The `es` lines show a locale previously lacking a file can stay "stuck" on a cached fallback result until the cache is refreshed.

**Verification scope:** the example uses property files on file URLs in a temp directory, classpath/unnamed module, and `ResourceBundle.Control`. Do not assume every JAR/module packaging or every custom provider shares the exact same update behavior when files on disk are edited directly.

## 8. Designing Dedicated Automated Tests

In real test suites, group tests so failures pinpoint the root cause.

### 8.1. Missing Bundle Test

**Given:** a base name that has never existed in the fixture, e.g., `AbsentMessages`, with no root or candidate bundles.

**When:** calling `ResourceBundle.getBundle("AbsentMessages", Locale.ROOT, loader, NO_DEFAULT)`.

**Then:** expect **`MissingResourceException`**.

Do not write a test checking only that the return value is `null`: `getBundle(...)` does not return `null` to signal "not found" here.

With JUnit 5, the corresponding assertion is `assertThrows(MissingResourceException.class, () -> ResourceBundle.getBundle(...))`, though running that snippet requires the JUnit dependency. The main example avoids external test libraries and checks via `try/catch`.

### 8.2. Missing Key Test

**Given:** the `Messages` family loads successfully, yet key `does_not_exist` is absent in the current bundle and all parents.

**When:** `french.getString("does_not_exist")`.

**Then:** throws `MissingResourceException`.

A separate check should verify **the bundle itself is not missing** so you can conclude the failure came from key lookup. Do not catch the same exception and mislabel the cause.

### 8.3. Fallback Locale Test

**Given:** default locale `en-US`, only `Messages_en.properties` and root exist for the relevant languages, and no German bundle exists.

**When:** `getBundle("Messages", Locale.GERMANY, loader)`.

**Then:** for this fixture, `getLocale()` is `en`.

Add a second case with the no-default Control: `getLocale()` is `Locale.ROOT`. If a test checks only `getString("greeting")` when root and `en` happen to share the same message, it **misses wrong-bundle selection bugs**; always assert the actual locale as well.

### 8.4. Parent Key Test

**Given:** `fr-CA` contains `region`, `fr` contains `greeting`, and root contains `shared`.

**Then:** retrieve `Quebec`, `Bonjour`, and `Root shared` respectively. Also confirm `only_en` remains missing even when the default locale is English.

This group is especially vital to catch custom "missing key → use default locale" bugs introduced by application code outside `ResourceBundle`.

### 8.5. Cached File-Change Test

**Given:** load `LiveMessages.properties` version `v1`, then edit the file to `v2`.

**When:** call `getBundle(...)` again with **the same base name, loader, and Control** before clearing cache.

**Then:** the demo fixture returns `v1`.

After `ResourceBundle.clearCache(loader)` and reloading, **expect `v2`**. Also keep a reference to the old bundle and verify that reference still returns `v1`.

For real hot-reload apps, add a test for swapping the active reference: if the app only clears cache while a service holds a stale `static final ResourceBundle`, messages still never change.

### 8.6. Added-Resource Test

**Given:** `es-ES` initially has no localized bundle, so under no-default Control root is selected.

**When:** create `Messages_es.properties` after the initial lookup.

**Then:** before `clearCache`, the fixture yields the old root; after `clearCache`, a new lookup picks `es` with value `Hola`.

Some i18n bugs appear only when **adding a new locale in deployment**. This test highlights the difference between "file created" and "cache/loader actually sees the new file".

## 9. Test Independence and Execution Order

### 9.1. Avoid Tests Sharing Global State

`Locale.setDefault(...)` mutates **JVM-wide** state, not just the current thread. An integration test changing the default locale while another test runs concurrently can alter the other test's fallback behavior.

Therefore:

- If a test must change the default locale, capture `Locale previous = Locale.getDefault()` and restore it in `finally`.
- Do not allow tests depending on the default locale to run in parallel without process/suite-level synchronization.
- Whenever possible, pass the requested locale directly to `getBundle(...)` and use a product-appropriate no-default policy to minimize environmental coupling.
- On multi-worker CI, give each test process isolated resources. Never share a single fixture directory and overwrite each other's files.

### 9.2. Isolate Tests by Base Name or Class Loader

Because `ResourceBundle` caches entries, two tests using the same base name and loader can interfere with each other. Effective strategies:

- Create a **fresh `URLClassLoader` per test group** and close it afterward.
- Use distinct base names per fixture (`Messages`, `LiveMessages`, etc.).
- Call `ResourceBundle.clearCache(loader)` at the right point in tests that modify contents.
- Never rely on framework test execution order. If a test needs prior state, **create that state inside its own setup** instead of piggybacking on another test's side effects.

Note that previously created `ResourceBundle` instances can still be held by callers; creating a new loader does not wipe old objects out of variables in code. Both loaders and bundle references must have explicit ownership/lifecycles.

### 9.3. Assert Data Instead of Relying on Console Inspection

In exercises, demo stdout aids direct observation. In automated tests, write explicit assertions:

~~~java
if (!"Bonjour".equals(french.getString("greeting"))) {
    throw new AssertionError("Wrong parent fallback");
}
~~~

This is a **snippet inside the demo's `main`** after `french` has been initialized, not a standalone program. Tests should fail fast with messages tied to the verified behavior.

For large translation sets, add a **coverage audit** step: list root baseline keys, verify each packaged locale has a file, detect typos or orphan keys, and distinguish "directly translated values" from "inherited values".

`bundle.containsKey(key)` and `bundle.keySet()` can include **inherited keys**, so they are **insufficient** to confirm every locale directly translated 100% of keys.

## 10. Testing Resource Changes in Real Deployments

### 10.1. File-Based Local Development

When resource bundles sit in a classpath directory and the application supports hot reload, you can build a management service that:

1. Detects resource changes via build/redeploy signals or an app-owned watch mechanism.
2. Validates that the new file is well-formed, properly encoded, and contains required keys.
3. Invalidates the cache for **the right class loader** or creates a new loader/version per design.
4. Fetches the new bundle via `getBundle(...)`.
5. Swaps the service's **reference/snapshot** to the new bundle thread-safely.
6. Retains the old version for in-flight requests if consistency is needed, releasing references once they finish.

Do not just call `clearCache(loader)` and stop at step 3. If a handler stored a `ResourceBundle` in a field, it will keep returning old text until that field is updated.

### 10.2. JARs or Immutable Artifacts

In many production deployments, `.properties` files live **inside JARs/WARs or module images**. Editing an archive currently opened by a running JVM in place is rarely a reliable update strategy, and results are also subject to loader/JAR URL connection caching.

A simpler, more testable strategy:

- Package bundles in a versioned artifact.
- In CI, run fallback tests and verify resource packaging.
- Deploy the new artifact and restart/redeploy, or spin up a fresh class loader/module layer as appropriate.
- Verify new instances observe new keys and locales.
- Do not assume `clearCache` lets the JVM "see through" into a JAR replaced on disk.

### 10.3. Named Modules (JPMS)

Overloads taking `ResourceBundle.Control`, such as `getBundle(baseName, locale, loader, control)`, throw `UnsupportedOperationException` when called from a **named module**. The demo uses the classpath/unnamed module so it is valid.

In named modules:

- Use module-supporting `getBundle(...)` overloads, notably `getBundle(baseName, locale, module)` when targeting a specific module.
- Understand `ResourceBundleProvider` or service providers and resource encapsulation rules inside modules.
- Test resource visibility explicitly across module boundaries, not just through custom `URLClassLoader`s.
- If business logic needs a custom fallback policy, implement it at the service/application layer rather than copying classpath `Control` patterns directly.

Module-aware loading has distinct caching, visibility, and provider rules; a passing classpath test **does not prove** modular packaging works.

## 11. Verifying Resource Packaging, Encoding, and Filenames

A file existing in the repository does not guarantee it is packaged into the deployable artifact. Common issues:

- `src/main/resources/Messages_fr.properties` exists in the project yet is missing from the built JAR.
- Code calls `getBundle("com.example.Messages")` while the file sits in another package/path.
- `Messages_fr_CA.properties` has a casing typo or uses a hyphen `fr-CA` instead of the bundle suffix convention.
- Build resource filtering unintentionally alters charsets or `\\uXXXX` contents.
- Only `Messages_en.properties` exists, while the team assumes the root bundle already holds all keys for all languages.
- A named module fails to grant access/visibility to the package containing resources.

Minimum packaging tests should:

1. Verify the built artifact/JAR contains expected files at the exact paths.
2. Read resources from the **built artifact**, not only `src/main/resources` in an IDE.
3. Assert required keys, Vietnamese diacritics, and special characters show no mojibake.
4. Assert fallback with at least two locales: one fully supported and one untranslated.
5. Assert both `bundle.getLocale()` and key contents, not just that `getBundle(...)` did not throw.

On Java 17+, `PropertyResourceBundle` reads `.properties` as UTF-8 by default (with compatibility decoding fallback per Javadoc). Do not confuse this with every `java.util.Properties.load(...)` overload sharing the same encoding; each API has its own rules.

## 12. Missing Keys When Fallback Is Unwanted: Fail-Fast Design

An application does not always want silent fallback. For instance, a translation management system may require every "published" locale to be complete.

### 12.1. Rejecting Unsupported Locales

Before calling `ResourceBundle.getBundle(...)`, the product can maintain a list:

~~~text
supportedLocales = [en, fr, fr-CA, vi]
requested = de-DE
selectedByProduct = en
~~~

This is **illustrative data**, not automatic `ResourceBundle` behavior. The product decides `de-DE` is unsupported and picks `en`; instead of depending on each server's JVM default, it passes an explicit locale to lookup.

However, if `fr-CA` exists while missing a key, `getBundle` does not automatically report "incomplete locale". You need a coverage audit or strict lookup policy.

### 12.2. Failing on Missing Keys

A simple approach at the application layer:

~~~java
static String required(ResourceBundle bundle, String key) {
    return bundle.getString(key); // throws MissingResourceException if absent
}
~~~

This is an **in-class snippet**; do not catch the error if policy demands fail-fast. For optional keys, you can return a placeholder after catching `MissingResourceException` as in the demo. For localization QA, distinguish optional vs. required keys in product metadata/schemas.

If you need to know whether a key is translated **directly** in a given locale, `containsKey(...)` and `keySet()` on the final bundle can be masked by the parent chain. Audit the corresponding translation source files directly instead of relying on them to measure coverage.

### 12.3. Default Fallback Is Not a Security Policy

Never use a request's locale as a basis for authorization or authentication. `ResourceBundle` selects display content; even if an error message appears in another locale, user permissions must never change.

For externally supplied input, select **from an allowlist of supported locales** instead of concatenating an unchecked file path from input. Base name/resource loading has specific semantics; restricting the input domain reduces packaging bugs and unintended behavior.

## 13. Managing State During Multithreaded Reloads

A server may simultaneously have:

- Thread A using `ResourceBundle old` with `message=v1`.
- Thread B detecting new resources, calling `clearCache(loader)`, and obtaining `ResourceBundle fresh` with `message=v2`.
- Thread C still holding an older reference from a prior request.

**Clearing cache does not make every thread switch to the same message version.** If the product requires consistency, use a `MessageCatalog` layer or versioned immutable snapshot:

~~~text
MessageCatalog current -> snapshot v1

Load and validate snapshot v2
          |
          v
AtomicReference.set(snapshot v2)

New requests -> v2
In-flight requests -> retain v1 until completion
~~~

This is a **design diagram**, not an auto-generated `ResourceBundle` feature. Not every application needs hot reload; for translations inside immutable JARs, deploying/restarting is usually simpler.

When maintaining an in-memory cache of `ResourceBundle`s across locales, remember:

- The JVM's resource cache **and** the application's cache are two separate layers.
- Calling `clearCache(loader)` does not automatically remove entries in an application-held `Map<Locale, ResourceBundle>`.
- JSP/UI framework caches, template compilers, search indexes, or CDNs may have independent lifecycles.
- When adding a locale, negative lookup caches may also need invalidation/reindexing.
- Reload workflows should verify completeness before publishing a new snapshot so users never see half-updated bundles.

## 14. Minimum CI Test Case Matrix

| Test | Fixture / Condition | Assertion |
| --- | --- | --- |
| Bundle family absent | `AbsentMessages` has no files | `getBundle` throws `MissingResourceException` |
| Key absent | `does_not_exist` missing in child/parent | `getString` throws `MissingResourceException` |
| Specific locale | `fr-CA` has dedicated file | `getLocale() == fr-CA` |
| Fallback to language | `fr-FR` absent, `fr` present | `getLocale() == fr` |
| Child key override | `fr-CA` has `region` | `region=Quebec` |
| Parent key fallback | `fr-CA` lacks `greeting`, `fr` has it | `greeting=Bonjour` |
| Root key fallback | `shared` only in root | `shared=Root shared` |
| No cross-branch key | `only_en` only in `en` | `fr-CA` **does not** pull key from `en` |
| Default-locale fallback | `de-DE` absent, default `en-US` | Default lookup picks `en` |
| No-default fallback | Same data, `NO_DEFAULT` | Picks root |
| Modify file | `LiveMessages` v1 then write v2 | Before `clearCache`, still reads v1 |
| Refresh cache | `clearCache(loader)` then reload | New bundle reads v2 |
| Old reference | Hold v1 object from earlier | Old object still returns v1 |
| Add locale file | Add `Messages_es` after negative lookup | Before `clearCache` still root; after `clearCache` picks `es` |
| Unicode content | UTF-8 resource with Vietnamese diacritics | No encoding corruption |
| Packaged artifact | Run on real JAR/module | Files/paths/visibility correct |
| Concurrent tests | Change global locale in isolated test | No race or interference with other tests |

You do not need to cram everything into one giant unit test. Split into unit tests for contract rules, integration tests for files/classloaders, and packaging tests on the deployed artifact to isolate failures.

## 15. Common Mistakes When Testing `ResourceBundle`

1. **Confusing missing bundle with missing key.** Both paths can throw `MissingResourceException`, but on different calls; separate tests to identify the cause.
2. **Asserting only text without asserting the selected locale.** If root and a translation happen to match, tests pass green even when the wrong bundle was picked.
3. **Assuming JVM default locale resolves every missing key.** Default fallback happens during **bundle selection**, not by jumping to another language during per-key lookup on an already selected bundle.
4. **Thinking `getNoFallbackControl(...)` disables parent lookup.** It prevents fallback to the JVM default, while candidate/root and the parent chain remain active.
5. **Sharing cache across tests and relying on execution order.** Use dedicated loaders, distinct base names, or `clearCache` at the right moments.
6. **Editing a file and expecting `getBundle(...)` to always re-read it.** Default caching can return the old instance; tests must account for cache/TTL policies.
7. **Calling `clearCache(loader)` while still using an old reference.** Only a new lookup can read updated data; old objects do not mutate in place.
8. **Creating a new locale file without refreshing negative caches.** The new locale's bundle may remain undetected.
9. **Changing `Locale.setDefault(...)` across parallel tests.** That is JVM-global state, causing flaky tests.
10. **Forgetting to close `URLClassLoader` when testing files/JARs.** Can leak file handles or resources, especially on Windows.
11. **Testing only files in the source tree instead of the real JAR.** Resources may be omitted after build or placed at the wrong path.
12. **Copying `Control` examples into named modules.** `Control` overloads do not support named-module callers and throw `UnsupportedOperationException`.
13. **Using `containsKey` to conclude a locale directly translated a key.** It includes inherited keys from the parent chain.
14. **Swallowing exceptions and returning empty strings for required keys.** Masks translation errors; define an explicit optional/required policy.
15. **Editing a running JAR in place and expecting `clearCache` to reload it.** That is not a reliable hot-reload protocol for application servers.

## 16. Exercises and Self-Check Questions

**Question 1.** `Messages_fr_CA.properties` exists without key `submit.label`; `Messages_fr.properties` has that key. What happens?

**Answer:** `getString("submit.label")` traverses the parent chain and returns the value from `fr`. `getLocale()` on the primary bundle remains `fr-CA`.

**Question 2.** JVM default is `en-US`; `Messages_fr_CA` was selected, and key `only_en` exists only in `Messages_en`. Does it automatically switch to English?

**Answer:** No. Default-locale fallback applies when **selecting a bundle for the target** if no localized bundle is found; a missing key in an already-selected bundle searches only that bundle's **parent chain**.

**Question 3.** Does `ResourceBundle.getBundle("AbsentMessages", Locale.ROOT, loader, NO_DEFAULT)` return `null`?

**Answer:** No. When no matching family is found, it throws `MissingResourceException`. Tests should assert that exception rather than comparing with `null`.

**Question 4.** Why does code still read `v1` after editing `LiveMessages.properties` to `v2`?

**Answer:** `ResourceBundle` caches entries; `getBundle(...)` can return the instance loaded before the file edit. A policy-driven reload is needed: invalidate the cache, fetch a fresh bundle, and update application references.

**Question 5.** After `ResourceBundle.clearCache(loader)`, will a variable `old` pointing to bundle `v1` start returning `v2`?

**Answer:** No. `clearCache` affects **cache lookups**, without mutating already-referenced objects. Fetch a new bundle and replace the reference to use `v2`.

**Question 6.** Created a new `Messages_es.properties` yet `getBundle(...)` still picks root; what is the next test step?

**Answer:** Verify the resource path truly belongs to the class loader, invalidate the cache for that loader, and try a fresh lookup. If still root, check filename, classpath/JAR/module visibility, encoding, and Control policy.

**Question 7.** Does `getNoFallbackControl(...)` stop `fr-CA` from using keys from `fr` or root?

**Answer:** No. It does not disable **parent-key lookup**; it only prevents falling back to the JVM default when selecting a bundle.

**Question 8.** Why must a test changing `Locale.setDefault(Locale.US)` use `finally` and avoid arbitrary parallel execution?

**Answer:** Because default locale is JVM-global state; other tests can be affected and become flaky. `finally` restores the old value even if the test throws an exception.

**Question 9.** Can you verify 100% translation completeness for a locale using `bundle.keySet()`?

**Answer:** No. `keySet()` and `containsKey()` include inherited keys. Checking completeness requires comparing **individual source bundles** against the baseline key set, not inspecting the final fallback-resolved bundle.

**Question 10.** Does a passing classpath test prove a named-module deployment will work with the same `ResourceBundle.Control`?

**Answer:** No. `Control` overloads do not support named-module callers. Test the appropriate module/resource provider path and implement fallback policy at the application layer.

**Takeaway:** Test `ResourceBundle` across **four clear layers**: (1) does the bundle family exist, (2) which locale is selected, (3) does the key come from child/parent or is it missing, and (4) how do resources and cached instances behave when new files are deployed. Use isolated fixtures and class loaders to prevent flaky tests, and keep cache invalidation separate from managing references held by the application. These are the current Java SE techniques for i18n and localization testing.

### Official Documentation

- [Oracle Java SE 26 — ResourceBundle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): lookup strategy, fallback, caching, `clearCache`, and named modules.
- [Oracle Java SE 26 — ResourceBundle.Control](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html): candidates, `getNoFallbackControl`, TTL, and `needsReload`.
- [Oracle Java SE 26 — Locale](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): `Locale.ROOT`, default locale, and BCP 47 language tags.
- [Oracle Java SE 26 — PropertyResourceBundle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html): reading resources from `.properties` files.
- [Oracle Java SE 26 — ResourceBundleProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): provider when using resource bundles with named modules.
