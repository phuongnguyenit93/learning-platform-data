# Distinguishing `PropertyResourceBundle` from `Properties.load` (Java 9+)

## 1. Two APIs Reading the Same File Format but Solving Two Different Needs

A `.properties` file typically contains `key=value` pairs, such as `welcome=Xin chào`. However, the fact that both APIs understand this syntax does **not** mean they handle languages (`Locale`) the same way.

- `PropertyResourceBundle` is an implementation of `ResourceBundle` intended for data read from properties files. When loaded via `ResourceBundle.getBundle(baseName, locale)`, it participates in `Locale`-based translation lookup, links to parent bundles to resolve missing keys, and uses `ResourceBundle` caching.
- `Properties` is a mutable property map structure. The `load(InputStream)` and `load(Reader)` methods **only read data from the passed stream** to add/update keys in the object; they do not automatically select files based on `Locale`, do not search for `messages_vi.properties`, and do not chain translations by region/language.

**Bottom line:** The difference in translation selection and fallback comes from `ResourceBundle.getBundle` and its parent bundle chain. Directly constructing `new PropertyResourceBundle(stream)` reads only **one** file and does not automatically look up files by `Locale`.

## 2. Practical Comparison Table

| Criterion | `PropertyResourceBundle` / `ResourceBundle.getBundle` | `Properties.load` |
|---|---|---|
| Primary purpose | UI text, messages, and resources by language/region | Configuration or key–value pairs managed directly by the application |
| Object used for reading | `ResourceBundle` or `PropertyResourceBundle` | `Properties` |
| File selection by `Locale` | **Yes**, when using `ResourceBundle.getBundle` with a base name and locale | **No**; caller opens the path/stream directly |
| Fallback for missing keys | Can look up parent bundles when loaded via `getBundle` | Returns `null`/default value when using `getProperty`; can chain default `Properties` manually, not tied to locale |
| String retrieval API | `getString("key")` | `getProperty("key")` |
| Missing key behavior | `getString` throws `MissingResourceException` if absent from the entire bundle chain | `getProperty` returns `null` (or the supplied default parameter) |
| In-memory mutation | No `setProperty` API on a loaded bundle | Has `setProperty`, `remove`, `clear`; `load` can overwrite existing keys |
| Caching on resource lookup | `ResourceBundle.getBundle` has a caching mechanism | `Properties.load` does not cache by base name/locale |
| Data source | `.properties` files on the resource path, or a stream/reader when constructed directly | Any stream/reader opened by the caller, provided the data follows properties syntax |

Both use the basic `.properties` file rules: key/value, `=` or `:` separator, `#`/`!` comment lines, and escapes such as `\n` and `\uXXXX`. Sharing the same syntax parser **does not determine** how bytes are decoded.

## 3. The Most Error-Prone Difference Since Java 9: Encoding

For a file **actually saved as UTF-8**, loading behavior differs by overload:

| Reading approach | Current decoding behavior |
|---|---|
| `new PropertyResourceBundle(InputStream)` | Tries **UTF-8** by default; if invalid UTF-8 byte sequences are encountered, retries reading as **ISO-8859-1** |
| `ResourceBundle.getBundle(...)` finding a `.properties` file | Normally uses `PropertyResourceBundle` and its same default UTF-8 rule |
| `new PropertyResourceBundle(Reader)` | Uses characters already decoded by `Reader`; the caller chooses the reader's charset |
| `properties.load(InputStream)` | **Always** interprets bytes as **ISO-8859-1**; does not automatically switch to UTF-8 just because the program runs on Java 9+ |
| `properties.load(Reader)` | Uses characters already decoded by `Reader`; the caller can choose UTF-8 |

Since Java 9, properties resource bundle files can directly contain `message=Tiếng Việt` in UTF-8. This change did **not** switch `Properties.load(InputStream)` to UTF-8. If UTF-8 bytes are fed to the `load(InputStream)` overload, Vietnamese diacritics can turn into garbled text (*mojibake*).

Explicit way to read UTF-8 configuration:

```java
Properties props = new Properties();
try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    props.load(reader);
}
```

The snippet above is an **illustrative code fragment**; `path` is an already-created `Path` variable, and `Files`, `Reader`, `StandardCharsets`, and `Properties` must be imported. A complete program is in section 4.

### When should you force the bundle encoding?

You can set the JVM property `java.util.PropertyResourceBundle.encoding` to exactly `UTF-8` or `ISO-8859-1`. Then `PropertyResourceBundle(InputStream)` uses only the selected encoding without trying the other. For example, to detect invalid UTF-8 resource files immediately upon loading:

```bash
java -Djava.util.PropertyResourceBundle.encoding=UTF-8 -cp . BundleVsProperties
```

This property is evaluated when the `PropertyResourceBundle` class is initialized, so set it **before JVM startup** rather than waiting until after a bundle has been used. It does not alter the behavior of `Properties.load(InputStream)`. If you pass a `Reader` yourself, the charset is already determined by the reader and you do not need to rely on this property.

**Note:** The ISO-8859-1 retry mechanism only triggers when UTF-8 bytes are invalid. It cannot automatically detect every case where a file was saved in an unintended encoding whose bytes still happen to be valid UTF-8; therefore, projects should standardize on UTF-8 for translations and verify translation quality.

## 4. Runnable Example: Three Ways to Read the Same Translation

This example runs on **Java 9+** with no external libraries. Place all three files in the **same directory**, and run the commands from that directory:

```text
demo/
├── BundleVsProperties.java
├── messages.properties
└── messages_vi.properties
```

**File `messages.properties`** — root values:

```properties
welcome=Hello
bye=Goodbye
```

**File `messages_vi.properties`** — Vietnamese translation; `bye` is intentionally omitted to observe the fallback mechanism:

```properties
welcome=Xin chào
```

Save both files as UTF-8. **File `BundleVsProperties.java`**:

```java
import java.io.InputStream;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Locale;
import java.util.Properties;
import java.util.PropertyResourceBundle;
import java.util.ResourceBundle;

public class BundleVsProperties {
    public static void main(String[] args) throws Exception {
        Locale vietnamese = Locale.forLanguageTag("vi");

        // Approach 1: Look up by base name + Locale and resolve keys in parent bundle.
        ResourceBundle bundle =
                ResourceBundle.getBundle("messages", vietnamese);

        System.out.println("bundle.welcome=" + bundle.getString("welcome"));
        System.out.println("bundle.bye=" + bundle.getString("bye"));
        System.out.println("bundle.locale=" + bundle.getLocale().toLanguageTag());

        Path file = Paths.get("messages_vi.properties");

        // Approach 2: Construct a bundle directly from ONE file.
        try (InputStream in = Files.newInputStream(file)) {
            PropertyResourceBundle direct = new PropertyResourceBundle(in);
            System.out.println("direct.welcome=" + direct.getString("welcome"));
            System.out.println("direct.hasBye=" + direct.containsKey("bye"));
        }

        // Approach 3: Properties.load with an explicit UTF-8 Reader.
        Properties props = new Properties();
        try (Reader reader = Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
            props.load(reader);
        }

        System.out.println("props.welcome=" + props.getProperty("welcome"));
        System.out.println("props.bye=" + props.getProperty("bye"));

        // Compare InputStream overload: still decodes as ISO-8859-1.
        Properties byteMode = new Properties();
        try (InputStream in = Files.newInputStream(file)) {
            byteMode.load(in);
        }
        System.out.println("props.byteModeUtf8Correct="
                + "Xin chào".equals(byteMode.getProperty("welcome")));
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 BundleVsProperties.java
java -cp . BundleVsProperties
```

Expected output with the three files exactly as above:

```text
bundle.welcome=Xin chào
bundle.bye=Goodbye
bundle.locale=vi
direct.welcome=Xin chào
direct.hasBye=false
props.welcome=Xin chào
props.bye=null
props.byteModeUtf8Correct=false
```

**Point-by-point explanation:**

1. `ResourceBundle.getBundle("messages", vi)` finds `messages_vi.properties` and chains it with `messages.properties` as the parent bundle. The `welcome` key comes from the Vietnamese file; the `bye` key is missing in Vietnamese, so it is resolved from the root bundle.
2. `new PropertyResourceBundle(in)` knows only the contents of `messages_vi.properties`. It reads UTF-8 correctly, but **does not automatically link** to `messages.properties`; hence `containsKey("bye")` is `false`.
3. `Properties.load(Reader)` reads accented characters properly thanks to the UTF-8 reader, but also sees only a single file. `getProperty("bye")` returns `null`.
4. `Properties.load(InputStream)` receives the same UTF-8 bytes but interprets them as ISO-8859-1; the accented value does not match `"Xin chào"`, so the comparison returns `false`.

Because `messages*.properties` sit on the classpath of `java -cp .`, `ResourceBundle.getBundle` can locate them. In Maven/Gradle projects, similar files typically live in `src/main/resources` and are placed onto the runtime classpath by the build system; `Properties.load` still requires you to supply the stream/reader yourself.

## 5. Bundle Selection and Fallback: Understanding the Limits

Suppose you have `messages.properties`, `messages_vi.properties`, and `messages_vi_VN.properties`. When looking up `vi-VN`, `ResourceBundle.getBundle` prefers the more specific variant before trying less specific candidates; missing keys can be resolved from the corresponding parent bundle. When no matching bundle is found, the default algorithm may also try the **JVM's default locale**, and then the root bundle. Do not assume that requesting `vi-VN` guarantees Vietnamese data will be returned: use `bundle.getLocale()` when you need to know the locale actually selected.

Conversely, with `Properties`, the caller must decide which files are read, the load order, and the fallback rules. You can construct `new Properties(defaults)` to provide default property values; that is a **per-key default value** mechanism, not a `Locale`-based translation lookup algorithm.

Two commonly confused situations:

- `new PropertyResourceBundle(reader)` does **not** search for additional files like `messages_vi_VN.properties` or `messages.properties`. To benefit from automatic locale selection, use `ResourceBundle.getBundle`.
- `ResourceBundle.getBundle` can select a specialized `ResourceBundle` class instead of a `.properties` file if a matching class exists. Therefore, not every `ResourceBundle` is necessarily a `PropertyResourceBundle`, even though this example uses properties files.

In a **named module** (Java Platform Module System), resource packaging and accessibility must follow module rules. Java provides `ResourceBundle.getBundle(..., Module)` overloads and a provider mechanism when needed; avoid mechanically applying classpath examples to a module with encapsulated resources. Overloads taking `ResourceBundle.Control` are not supported when called from a named module.

## 6. Which API Should You Choose in Source Code?

**Choose `ResourceBundle.getBundle(baseName, locale)`** when text needs to vary by language/region: user interfaces, translated messages, labels, or localized content. Name files consistently (`messages.properties`, `messages_vi.properties`, ...), keep a root bundle with all required keys, and maintain the same keys across languages.

**Choose `Properties.load(Reader)`** when the data is general configuration: hostnames, timeouts, feature flags, or settings. You control the file source, charset, error handling, and can mutate keys after loading. For UTF-8 data, pass a `Reader` using `StandardCharsets.UTF_8` rather than using the `InputStream` overload directly.

**Choose `new PropertyResourceBundle(InputStream/Reader)` directly** when you already have a specific properties file and want the `ResourceBundle` reading interface, but **do not need** `getBundle`'s automatic locale/parent selection mechanism.

### Common Mistakes to Avoid

1. **Mistakenly thinking Java 9 switched `Properties.load(InputStream)` to UTF-8.** In reality, this overload still interprets ISO-8859-1.
2. **Creating `PropertyResourceBundle` directly and expecting automatic fallback.** Direct construction does not build a parent bundle chain; you must use `ResourceBundle.getBundle` for standard locale selection.
3. **Assuming a missing key always returns `null`.** `ResourceBundle.getString` throws `MissingResourceException` if the key is absent across the entire chain; `Properties.getProperty` can return `null`.
4. **Assuming `ResourceBundle.getBundle` searches the working directory.** It looks up resources via the classpath/module mechanism; the example only worked from the working directory because `-cp .` placed that directory on the classpath.
5. **Using different key names across translations.** Bundle lookup may select the right language yet still fail to find a misspelled key; verify complete key sets when adding translations.
6. **Editing a translation file at runtime and expecting immediate visibility.** `ResourceBundle.getBundle` caches bundles; release workflows should repackage resources or deliberately manage cache invalidation.

## 7. Self-Check Questions

- A UTF-8-encoded `messages_vi.properties` file contains `welcome=Xin chào`. Does reading it with `Properties.load(new FileInputStream(...))` guarantee correct accents? **No**: the byte-stream overload uses ISO-8859-1. Use a UTF-8 reader.
- Why does `ResourceBundle.getBundle("messages", vi)` retrieve `bye=Goodbye` even though the Vietnamese file lacks it? **Because** the parent bundle chain allows looking up missing keys in the root bundle.
- Why can `new PropertyResourceBundle(stream)` not find `bye` in the same example? **Because** it reads only the stream passed directly to it and does not automatically chain the parent bundle.
- If the goal is simply to load a UTF-8 configuration file from a chosen path, is `ResourceBundle` needed? **No**: `Properties.load(Reader)` is the right choice.

## API Documentation

- [`PropertyResourceBundle` — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html)
- [`Properties` — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Properties.html)
- [`ResourceBundle` — Java SE API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ResourceBundle.html)
- [JEP 226 — UTF-8 Property Resource Bundles](https://openjdk.org/jeps/226)
