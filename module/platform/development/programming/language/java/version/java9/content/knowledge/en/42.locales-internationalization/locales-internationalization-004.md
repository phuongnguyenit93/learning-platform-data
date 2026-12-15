# PropertyResourceBundle Reads UTF-8 Data (Java 9 and Later)

## 1. Objective and Context

`PropertyResourceBundle` is a class in `java.util` that extends `ResourceBundle` and uses `.properties` files to store strings by language/region (`Locale`). Applications typically call `ResourceBundle.getBundle(baseName, locale)`; Java locates the appropriate file and automatically creates a `PropertyResourceBundle` when the source is `.properties`. Each key (`key`) maps to a string (`value`); key names are case-sensitive.

**The rule in effect from Java 9 through modern JDKs:** when data is read via `PropertyResourceBundle(InputStream)`, Java prefers **UTF-8** decoding. Therefore, you can write Vietnamese and many other languages directly in `.properties` files saved as UTF-8 without converting every accented character into Unicode escapes. This is a rule specific to *property resource bundles*, not a general rule for every API that reads `.properties` files.

## 2. Reading Approaches and Compatibility Mechanism

| Reading path | Current encoding behavior |
| --- | --- |
| `ResourceBundle.getBundle("messages", locale)` with `messages*.properties` files | Java looks up the bundle by locale; when loading a bundle from a file, it uses `PropertyResourceBundle`, preferring UTF-8. |
| `new PropertyResourceBundle(InputStream)` | Tries UTF-8 by default. If an invalid UTF-8 byte sequence is encountered, it re-reads using ISO-8859-1. |
| `new PropertyResourceBundle(Reader)` | Characters have already been decoded by the `Reader`; charset selection belongs to whoever creates the `Reader`, with no automatic retry step like the `InputStream` constructor. |
| `new Properties().load(InputStream)` | **Still** reads as ISO-8859-1; it must not be conflated with `PropertyResourceBundle`. To read UTF-8 with `Properties`, use `load(Reader)` with the UTF-8 charset. |

In the default mode of the `InputStream` constructor:

1. The file's bytes are decoded as UTF-8.
2. If the decoder encounters `MalformedInputException` or `UnmappableCharacterException`, Java falls back and reads it using ISO-8859-1.
3. If UTF-8 is valid, Java does **not** check whether the text "looks right for the language"; wrong data that still happens to be valid UTF-8 may go undetected.

The ISO-8859-1 fallback still exists for compatibility with legacy data; **for new content, standardize on UTF-8**. Reading files manually with `Files.readString` or `Properties.load(InputStream)` and constructing strings yourself is a different path and does not automatically benefit from this rule.

### Controlling Encoding at JVM Startup

You can set the `java.util.PropertyResourceBundle.encoding` system property before the class is initialized:

```bash
java -Djava.util.PropertyResourceBundle.encoding=UTF-8 -cp . Main
```

- `UTF-8`: decodes strictly as UTF-8; invalid bytes cause a decoding error instead of falling back to ISO-8859-1. In a `ResourceBundle.getBundle` load flow, the error may be surfaced through a bundle loading exception and its underlying cause.
- `ISO-8859-1`: forces reading with that encoding (should only be used when genuinely handling sources in that encoding).
- Values other than these two names are ignored. The property is read when `PropertyResourceBundle` is first initialized, so changing it with `System.setProperty` after the class has initialized has no effect.

**Recommended practice:** store resources in UTF-8; if you want to catch misencoded files early, enable the option to force `UTF-8` at runtime. You should not rely on `-Dfile.encoding=UTF-8` to alter how `PropertyResourceBundle` decodes resources.

## 3. Runnable Example on Java 17+

Create four files in the **same directory**, with all text files saved as UTF-8:

```text
demo/
├── Main.java
├── messages.properties
├── messages_vi.properties
└── messages_vi_VN.properties
```

The `messages.properties` file is the root bundle:

```properties
greeting=Hello
title=Java lesson
thanks=Thank you
```

The `messages_vi.properties` file holds general Vietnamese translations:

```properties
greeting=Xin chào
thanks=Cảm ơn
```

The `messages_vi_VN.properties` file overrides Vietnam-specific entries:

```properties
title=Học Java bằng tiếng Việt
```

The `Main.java` file:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.PropertyResourceBundle;
import java.util.ResourceBundle;

public class Main {
    public static void main(String[] args) throws Exception {
        Locale locale = Locale.forLanguageTag("vi-VN");
        ResourceBundle messages = ResourceBundle.getBundle("messages", locale);

        System.out.println(messages.getString("greeting"));
        System.out.println(messages.getString("title"));
        System.out.println(messages.getString("thanks"));
        System.out.println(messages.getLocale().toLanguageTag());

        try (InputStream input = Files.newInputStream(Path.of("messages_vi.properties"))) {
            PropertyResourceBundle direct = new PropertyResourceBundle(input);
            System.out.println("Direct: " + direct.getString("greeting"));
        }
    }
}
```

Inside the `demo` directory, compile and run:

```bash
javac -encoding UTF-8 Main.java
java -Djava.util.PropertyResourceBundle.encoding=UTF-8 -cp . Main
```

Output when the terminal displays Unicode properly:

```text
Xin chào
Học Java bằng tiếng Việt
Cảm ơn
vi-VN
Direct: Xin chào
```

Explanation:

- `getBundle("messages", vi-VN)` selects `messages_vi_VN.properties`. The `title` key is taken from that file; the `greeting` and `thanks` keys are absent from the `vi_VN` bundle, so lookup continues in the parent bundle `messages_vi.properties`.
- `messages.properties` supplies fallback keys from the root bundle. When translations are missing at matching levels, `ResourceBundle` also has mechanisms to search other bundles based on the default locale and root bundle; do not assume every unmatched request falls straight through to the root file.
- `messages.getLocale()` reports the locale of the **selected bundle** (here `vi-VN`), not encoding information.
- `new PropertyResourceBundle(input)` directly reads a single file using the UTF-8 mechanism; this constructor **does not automatically build a parent bundle chain** like `ResourceBundle.getBundle`.
- `javac`'s `-encoding UTF-8` flag applies to **Java source files**; `-Djava.util.PropertyResourceBundle.encoding=UTF-8` applies to how **property resource bundles** are read. These are two distinct purposes.

For standard Gradle/Maven projects, place `messages*.properties` files under `src/main/resources/` so they are packaged onto the classpath; `baseName` remains `messages` when resources sit at the resources root. If stored under `src/main/resources/i18n/`, use `ResourceBundle.getBundle("i18n.messages", locale)`.

## 4. When to Use Reader vs. Properties

If you receive a file from an external source and need to specify the exact charset at the point of opening the file, use the `Reader` constructor:

```java
// Place inside a method that handles IOException or declares throws.
try (var reader = Files.newBufferedReader(
        Path.of("messages_vi.properties"),
        java.nio.charset.StandardCharsets.UTF_8)) {
    PropertyResourceBundle bundle = new PropertyResourceBundle(reader);
    System.out.println(bundle.getString("greeting")); // Xin chào
}
```

`Files.newBufferedReader` also defaults to UTF-8 in modern JDKs; passing `StandardCharsets.UTF_8` here makes the encoding intent explicit. The `Reader` converts bytes into characters before `PropertyResourceBundle` parses the `key=value` structure.

If you only need key/value configuration and **do not need locale-based selection**, `Properties` is a different API. Avoid assuming `Properties.load(InputStream)` has switched to UTF-8:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties p = new Properties();
try (var reader = Files.newBufferedReader(
        Path.of("messages_vi.properties"), StandardCharsets.UTF_8)) {
    p.load(reader);
}
System.out.println(p.getProperty("greeting")); // Xin chào
```

The `Properties` snippet above is **illustrative code for use inside a method**, not a standalone `.java` file. When an application needs multiple languages, parent bundle chains, and locale selection, prefer `ResourceBundle`.

## 5. .properties File Rules to Remember

- Use `key=value` syntax (or `:` as the delimiter); lines starting with `#` or `!` are comments. Keys are case-sensitive, so `hello` and `Hello` are two different keys.
- Escapes such as `\n`, `\t`, `\\`, and `\u00E9` still carry their meaning per Java properties syntax; **UTF-8 does not disable escaping**. A `\` character in a Windows path must be escaped appropriately if you want to preserve it literally.
- UTF-8 files can directly contain `Xin chào`, `Tiếng Việt`, `日本語`, etc.; there is no need to convert accented letters into `\u....` sequences for compatibility with current JDKs.
- Do not mix encodings across files within the same bundle. Configure editors and build pipelines to save `.properties` as UTF-8, and ensure resources appear properly on the runtime classpath.
- `ResourceBundle` caches loaded bundles. When modifying an external file while the application is running, calling `getBundle` again may return the cached version; resource deployment should have a clear reload strategy rather than expecting immediate automatic updates.

## 6. Common Errors and Diagnostics

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Vietnamese becomes `Xin chÃ o` or garbled characters | File is not valid UTF-8 or was misdecoded at another step; ISO-8859-1 fallback can mask byte errors | Check actual file encoding; re-save as UTF-8; run with `-Djava.util.PropertyResourceBundle.encoding=UTF-8` to catch invalid bytes. |
| `MissingResourceException` when fetching a bundle | Wrong `baseName`, filename, classpath folder, or no matching bundle | Check `messages_vi_VN.properties` and resources location; maintain a root `messages.properties` bundle when appropriate. |
| `MissingResourceException` when fetching a key | Misspelled key name or missing in the current bundle and parent bundles | Verify exact key string and missing translations; `containsKey` can be used to check. |
| Edited file but output has not changed | `ResourceBundle` is using a cached instance or pre-packaged resource | Verify which resource is actually on the classpath; if reloading is an application requirement, design explicit cache clearing. |
| `Properties.load(InputStream)` produces different results from `PropertyResourceBundle` | The two APIs have different encoding rules | For `Properties`, use `load(Reader)` with the UTF-8 charset. |
| Vietnamese text looks broken only on the console | Terminal may display incorrectly even though the Java string was read properly | Verify the terminal's charset and inspect the string contents in a debugger/test before modifying files. |

## 7. Self-Check Questions

1. Why can `PropertyResourceBundle(InputStream)` directly read the words "Cảm ơn" in a UTF-8 file on Java 17+?
2. If UTF-8 contains invalid bytes, how does the default behavior differ when launching the JVM with `-Djava.util.PropertyResourceBundle.encoding=UTF-8`?
3. How does `ResourceBundle.getBundle` differ from `new PropertyResourceBundle(input)` regarding locale selection and parent bundles?
4. Why should you not use `Properties.load(InputStream)` to conclude that all `.properties` files in Java default to UTF-8?
5. When `messages_vi_VN.properties` only contains `title`, why can `greeting` still be retrieved from `messages_vi.properties`?

**Key takeaway:** starting in Java 9, `PropertyResourceBundle` prefers UTF-8; use `ResourceBundle.getBundle` for locale-based i18n, standardize on UTF-8 for new data, and specify the encoding explicitly when you need to detect errors. The rule for `Properties.load(InputStream)` remains ISO-8859-1.

## Official Documentation

- [JDK 21 — PropertyResourceBundle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/PropertyResourceBundle.html): `InputStream`/`Reader` constructors and encoding rules.
- [JDK 21 — ResourceBundle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/ResourceBundle.html): locale selection, parent bundle chain, caching, and missing resource errors.
- [JDK 21 — Properties](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Properties.html): differences between `load(InputStream)` and `load(Reader)`.
