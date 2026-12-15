# ResourceBundle and PropertyResourceBundle: Comparing the API's Own Properties-File Reading Rules

## 1. Two Classes Working Together to Load Resources by Locale

`ResourceBundle` and `PropertyResourceBundle` are commonly used together when an application needs to display messages, UI labels, or content tailored by language and geographic region.

- `ResourceBundle` is the API for looking up a family of resources by `baseName` and `Locale`. It locates the matching bundle, constructs the parent bundle chain, provides value lookup by key, and caches results.
- `PropertyResourceBundle` is a concrete implementation of `ResourceBundle`. It reads key/value pairs from content following `.properties` syntax.
- When a `.properties` file is found, `ResourceBundle`'s default loading mechanism creates a `PropertyResourceBundle` from the resource's byte stream.
- The charset rule of `PropertyResourceBundle(InputStream)` is specific to this API: UTF-8 first, with a possible fallback to ISO-8859-1 if malformed or unmappable UTF-8 bytes are encountered.

A key point to remember in Java 18+ is that UTF-8 behavior for property resource bundles has existed since **Java 9** under **JEP 226 — UTF-8 Properties Files**. This is a change specific to ResourceBundle/PropertyResourceBundle, not a consequence of JEP 400 (UTF-8 by Default) in Java 18.

````text
ResourceBundle.getBundle(baseName, locale)
             |
             | locate bundle names by Locale
             v
      Messages_vi_VN
             |
             | prefer class bundle first, then properties
             v
      Messages_vi_VN.properties
             |
             | new PropertyResourceBundle(InputStream)
             v
      UTF-8 decode
             |
             | if malformed/unmappable: try ISO-8859-1
             v
      ResourceBundle (key -> value)
             |
             | if key absent, check parent bundle
             v
      Value returned to application
````

This lesson focuses on how ResourceBundle locates and chains bundles, PropertyResourceBundle's byte-reading rules, the difference between `InputStream` and `Reader`, and how to choose an appropriate encoding for `.properties` files today.

## 2. Organizing a Resource Bundle Family

A bundle family shares a common `baseName`, while suffixes denote the Locale. For example:

````text
src/main/resources/
└── com/
    └── example/
        └── i18n/
            ├── Messages.properties
            ├── Messages_vi.properties
            ├── Messages_vi_VN.properties
            ├── Messages_en.properties
            └── Messages_fr.properties
````

The base bundle name is `com.example.i18n.Messages`.

| File | Role |
| --- | --- |
| `Messages.properties` | Root bundle, used when no specific localization matches |
| `Messages_vi.properties` | Content for the Vietnamese language |
| `Messages_vi_VN.properties` | Content specific to Vietnamese in Vietnam |
| `Messages_en.properties` | English content |
| `Messages_fr.properties` | French content |

Example content:

````properties
# Messages.properties
app.title=Application
button.save=Save
message.welcome=Welcome
````

````properties
# Messages_vi.properties
app.title=Ứng dụng
button.save=Lưu
message.welcome=Chào mừng
````

````properties
# Messages_vi_VN.properties
message.welcome=Chào mừng bạn đến với ứng dụng
````

Key names are case-sensitive. Files in the same family should use the same keys for equivalent content; a specific locale can define only the keys it needs to override, while missing keys are looked up in the parent bundle.

## 3. Loading a Bundle with ResourceBundle.getBundle

Applications usually do not need to open `.properties` files manually. Call `ResourceBundle.getBundle` so the API locates and loads the bundle:

````java
import java.util.Locale;
import java.util.ResourceBundle;

Locale locale = Locale.forLanguageTag("vi-VN");

ResourceBundle messages = ResourceBundle.getBundle(
        "com.example.i18n.Messages",
        locale);

String title = messages.getString("app.title");
String save = messages.getString("button.save");
String welcome = messages.getString("message.welcome");

System.out.println(title);
System.out.println(save);
System.out.println(welcome);
System.out.println(messages.getLocale());
````

`getBundle` returns the abstract `ResourceBundle` type, without requiring the application to know whether the actual bundle is a `PropertyResourceBundle` or another resource bundle class.

If `Messages_vi_VN.properties` is found, it can be loaded as a `PropertyResourceBundle`. If that locale file does not exist, ResourceBundle continues searching less specific candidates according to Locale rules.

Omitting `Locale` causes the `getBundle(baseName)` overload to use the JVM's default Locale. For results that must be deterministic across machines, services, or tests, pass the Locale explicitly.

## 4. Bundle Lookup Rules by Locale

For a request with `Locale.forLanguageTag("vi-VN")`, the typical candidate list is:

1. `Messages_vi_VN`
2. `Messages_vi`
3. `Messages` (root bundle)

ResourceBundle tries candidates in order. For each candidate name, the default format order checks class bundles (`java.class`) first, and only then properties files (`java.properties`).

For example, if both `Messages_vi_VN.class` and `Messages_vi_VN.properties` exist, the class bundle is chosen for that candidate name. Thus, a class bundle can shadow a properties file of the same name.

If no bundle is found for the requested Locale, the default mechanism may retry using the JVM's default Locale before falling back to the root bundle. This means the final result can depend on the process's Locale configuration if the application omits the Locale or does not control fallback.

### 4.1. Parent Bundles and Key-Level Fallback

Suppose only these exist:

````text
Messages.properties
Messages_vi.properties
````

There is no `Messages_vi_VN.properties`. When requesting `vi-VN`, the `Messages_vi` bundle can be selected, with the root bundle becoming its parent.

If `Messages_vi.properties` defines `button.save` but omits `app.title`, calling `getString("app.title")` continues searching in the parent `Messages.properties`.

````java
ResourceBundle messages = ResourceBundle.getBundle(
        "com.example.i18n.Messages",
        Locale.forLanguageTag("vi-VN"));

String save = messages.getString("button.save"); // May come from Messages_vi
String title = messages.getString("app.title");  // May come from Messages.properties
````

Two levels of fallback must be distinguished:

- **Locale fallback:** selecting a matching language/region bundle, e.g., `vi_VN`, then `vi`, then root.
- **Key fallback:** when a key is absent from the selected bundle, ResourceBundle looks up that key in its parent bundle.

`getLocale()` returns the Locale of the bundle actually selected, helping verify whether the application received the expected localization or fell back.

### 4.2. MissingResourceException

If no matching bundle is found, `getBundle` throws `MissingResourceException`. If the bundle exists but the key is missing from that bundle and its parent chain, `getString`/`getObject` also throws `MissingResourceException`.

````java
try {
    String text = messages.getString("message.not.defined");
} catch (java.util.MissingResourceException e) {
    // Key does not exist in the bundle or its parent bundles.
    System.err.println("Missing resource: " + e.getKey());
}
````

Do not use exceptions as normal control flow for optional keys. If a key can be absent by design, check `containsKey(key)` or provide a default value at the application layer.

## 5. PropertyResourceBundle Is the Implementation for Properties Files

`PropertyResourceBundle` is a concrete subclass of `ResourceBundle` that reads key/value pairs according to properties syntax. Applications normally let `ResourceBundle.getBundle` load this class automatically when a `.properties` resource is found.

It can be instantiated directly when reading a standalone source:

````java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.PropertyResourceBundle;
import java.util.ResourceBundle;

Path path = Path.of("Messages_vi.properties");

try (InputStream input = Files.newInputStream(path)) {
    ResourceBundle bundle = new PropertyResourceBundle(input);
    System.out.println(bundle.getString("message.welcome"));
}
````

The constructor taking `InputStream` has its own encoding contract. On modern JDKs, it reads as UTF-8 first; if the decoder detects malformed or unmappable bytes, by default it re-reads from the beginning as ISO-8859-1.

When using the constructor directly, the application is responsible for managing the stream. When using `ResourceBundle.getBundle`, opening and loading the resource are managed internally by the API.

## 6. UTF-8 Properties Files Since Java 9: JEP 226

Prior to Java 9, property resource bundles were read as ISO-8859-1 when loaded from a byte stream. Java 9 introduced **JEP 226 — UTF-8 Properties Files** into the platform, making it more convenient for localization files to store Vietnamese and many other languages directly.

Current rule for `PropertyResourceBundle(InputStream)`:

1. Attempt to decode the byte stream as UTF-8.
2. If UTF-8 decoding succeeds, use the UTF-8 result.
3. If `MalformedInputException` or `UnmappableCharacterException` occurs, by default reset to the beginning and re-read the entire stream as ISO-8859-1.
4. If re-reading or parsing encounters another error, that exception is thrown.

| Byte Source | Default Result |
| --- | --- |
| Valid UTF-8 | Read as UTF-8 |
| ISO-8859-1 bytes containing standalone `E9` | UTF-8 fails, retried as ISO-8859-1 |
| Pure ASCII | Valid UTF-8; result matches ISO-8859-1 for ASCII range |
| Bytes malformed in UTF-8 but valid in Latin-1 | Fallback can read them as ISO-8859-1 |

This explains why most legacy ASCII properties files continue to work, while ISO-8859-1 files containing non-ASCII bytes are usually re-read as Latin-1 if those byte sequences are invalid in UTF-8.

## 7. ISO-8859-1 Fallback Is Not Charset Auto-Detection

Fallback only occurs when the UTF-8 decoder detects a malformed or unmappable byte sequence. It does not reliably identify the true encoding of a file.

For example, a standalone byte `E9` is invalid in UTF-8 and therefore triggers fallback. However, the byte sequence `C3 A9` is valid UTF-8. If an ISO-8859-1 file happens to contain those exact two bytes, `PropertyResourceBundle` accepts UTF-8 and produces the character `é`, even though the original Latin-1 meaning may have been the two characters `Ã©`.

In other words, a Latin-1 file can coincidentally be a valid UTF-8 byte sequence. In that case, no malformed error occurs to trigger fallback, and the result can differ from the file author's intent.

**Do not use fallback as an encoding-guessing tool.** For systems under your control, standardize resource files on UTF-8 and verify output bytes. For legacy files with a known encoding, lock the encoding explicitly or use an appropriate Reader.

## 8. Controlling Encoding via System Property

`PropertyResourceBundle` supports the system property:

````text
java.util.PropertyResourceBundle.encoding
````

When this property is set to one of the two supported values, the `PropertyResourceBundle(InputStream)` constructor uses only that encoding and does not fall back to the other encoding.

| Property Value | Behavior of InputStream Constructor |
| --- | --- |
| Unset | Try UTF-8; if malformed/unmappable, re-read as ISO-8859-1 |
| `UTF-8` | Read only UTF-8; invalid bytes throw an exception |
| `ISO-8859-1` | Read only ISO-8859-1; characters outside Latin-1 must use Unicode escapes |
| Other values | Ignored; default behavior is used |

Example locking UTF-8 at JVM startup:

````bash
java -Djava.util.PropertyResourceBundle.encoding=UTF-8 -cp app.jar com.example.Main
````

When locked to UTF-8, malformed data raises an error instead of silently falling back. This is a useful option if all resource bundles in the process must strictly conform to UTF-8.

### 8.1. The Property Is Only Read When the Class Initializes

The value of `java.util.PropertyResourceBundle.encoding` is read and evaluated when the `PropertyResourceBundle` class is initialized for the first time. Changing or clearing the property after that point does not alter the behavior of subsequent bundle creations in the same process.

Therefore, if the property must be set, configure it via `-D` flags before the application starts. Do not expect calling `System.setProperty(...)` right before a `getBundle` call to change the encoding if the class has already been initialized.

This property is a process-wide setting for the InputStream constructor, not a per-file charset selector. If different files have different encodings, create a Reader with the corresponding charset and use the Reader constructor.

## 9. Reader Constructor: Charset Decided by the Application

`PropertyResourceBundle(Reader)` accepts already-decoded characters. This constructor does not restrict the source file's encoding because the Reader has already decided how bytes are converted to characters.

Example reading a UTF-8 file directly:

````java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.PropertyResourceBundle;

Path path = Path.of("Messages_vi.properties");

try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    PropertyResourceBundle bundle = new PropertyResourceBundle(reader);
    System.out.println(bundle.getString("message.welcome"));
}
````

If the source file is ISO-8859-1, pass that charset to the Reader:

````java
try (Reader reader = Files.newBufferedReader(
        path, StandardCharsets.ISO_8859_1)) {
    PropertyResourceBundle bundle = new PropertyResourceBundle(reader);
}
````

With the Reader constructor:

- There is no try-UTF-8-then-fallback-to-ISO-8859-1 step.
- There is no ISO-8859-1 restriction from the InputStream constructor.
- The charset, malformed-input policy, and data source belong to the Reader.
- Unicode can be supplied directly from the Reader; representing non-Latin-1 characters as `\uXXXX` is not mandatory.

### 9.1. Requiring Strict UTF-8 Decoding

`Files.newBufferedReader(path, StandardCharsets.UTF_8)` uses the specified charset and raises an I/O error if it encounters malformed or unmappable byte sequences. It can be used directly when you want to reject files that are not valid UTF-8:

````java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.PropertyResourceBundle;

try (Reader reader = Files.newBufferedReader(
        Path.of("Messages_vi.properties"), StandardCharsets.UTF_8)) {
    PropertyResourceBundle bundle = new PropertyResourceBundle(reader);
}
````

If explicit control over `CodingErrorAction` is needed, create a `CharsetDecoder` with `REPORT` and pass it to `InputStreamReader`:

````java
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.PropertyResourceBundle;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (var reader = new InputStreamReader(
        Files.newInputStream(Path.of("Messages_vi.properties")), decoder)) {
    PropertyResourceBundle bundle = new PropertyResourceBundle(reader);
}
````

This provides per-source control. It does not depend on `java.util.PropertyResourceBundle.encoding`.

## 10. Comparison with Properties.load(InputStream)

Do not infer that all APIs reading `.properties` files share the same charset. `Properties` and `PropertyResourceBundle` are two different APIs with different byte contracts:

| API | When Given InputStream | When Given Reader |
| --- | --- | --- |
| `Properties.load(...)` | ISO-8859-1 per API contract | Reader decides charset |
| `PropertyResourceBundle` | UTF-8 first, fallback to ISO-8859-1 on malformed/unmappable (unless locked by system property) | Reader decides charset, no fallback |

For example, `Properties.load(InputStream)` still uses ISO-8859-1 on Java 18+. `PropertyResourceBundle(InputStream)` has had the UTF-8 rule since Java 9. JEP 400 did not change either of these two contracts.

If one file is read using `Properties.load(InputStream)` and another application uses `ResourceBundle`, results can differ when the file contains non-ASCII bytes. Identify which API the application actually uses before diagnosing Vietnamese text issues.

## 11. Properties Syntax Still Applies After Decoding

Charset only determines bytes to characters. After that step, `PropertyResourceBundle` parses properties syntax:

- Blank lines are ignored.
- Comments start with `#` or `!` at the first non-whitespace character.
- Keys and values are separated by `=`, `:`, or unescaped whitespace.
- Backslashes escape special characters and support line continuation.
- Unicode escapes `\uXXXX` are interpreted as UTF-16 code units.
- Keys are case-sensitive.

Example:

````properties
# Vietnamese resource bundle
button.save=Lưu
message.welcome=Chào mừng
currency=\u20AC
````

When using UTF-8, Vietnamese characters can be written directly. Unicode escapes remain useful when data must be represented in ASCII format or maintain compatibility with older files.

Do not confuse properties escapes with Java string literal escapes. Properties parser rules are applied by `PropertyResourceBundle` regardless of whether input bytes were decoded as UTF-8 or ISO-8859-1.

## 12. ResourceBundle Cache and Updating Resource Files

`ResourceBundle.getBundle` caches loaded bundles. Therefore, modifying a `.properties` file while an application is running does not guarantee the next `getBundle` call immediately re-reads the file.

In applications that need to actively refresh bundles, you can clear the appropriate cache:

````java
ResourceBundle.clearCache();
````

Or for a specific class loader:

````java
ResourceBundle.clearCache(MyApplication.class.getClassLoader());
````

`clearCache` removes cached bundles for the corresponding scope; it does not edit resource files and does not generate new content. Afterward, the next `getBundle` call runs the lookup/loading process again according to current cache and loader mechanisms.

In production applications, resource bundles are usually packaged with the application and do not change at runtime. Do not rely on editing files on disk as a hot-reload configuration mechanism without clearly designing caching, class loaders, and reload strategies.

## 13. Resource Bundles in Named Modules

On modern JDKs, resource bundles can reside inside named modules. In that case, resource encapsulation rules and module access permissions must be considered.

- A bundle inside the same module can be loaded using `ResourceBundle.getBundle` overloads appropriate for the caller module.
- A resource bundle in a named module can be encapsulated; the resource package must be opened appropriately so the lookup mechanism can access it.
- `ResourceBundle.Control` is not supported when calling `getBundle` overloads taking a Control from a named module; such a call throws `UnsupportedOperationException`.
- If custom-format bundles must be provided in a modular architecture, use the `ResourceBundleProvider` mechanism instead of relying on `ResourceBundle.Control`.

For classpath/unnamed-module applications, overloads using `ClassLoader` and `ResourceBundle.Control` can still be used per their contracts. Do not put custom Control examples into code running inside a named module without accounting for this limitation.

## 14. Complete Example: Loading a Vietnamese Bundle by Locale

Suppose resources are located at:

````text
src/main/resources/com/example/i18n/
    Messages.properties
    Messages_vi.properties
    Messages_vi_VN.properties
````

Code:

````java
import java.util.Locale;
import java.util.ResourceBundle;

public class MessageDemo {
    public static void main(String[] args) {
        Locale locale = Locale.forLanguageTag("vi-VN");

        ResourceBundle messages = ResourceBundle.getBundle(
                "com.example.i18n.Messages", locale);

        System.out.println("Bundle locale: " + messages.getLocale());
        System.out.println(messages.getString("app.title"));
        System.out.println(messages.getString("button.save"));
        System.out.println(messages.getString("message.welcome"));
    }
}
````

If the `.properties` files are saved in UTF-8, the default mechanism on JDK 18+ reads them as UTF-8 per `PropertyResourceBundle`'s rules. If `Messages_vi_VN.properties` lacks a key, its value can be retrieved from `Messages_vi.properties` or the root bundle.

If only the root bundle exists, `getBundle` may return that bundle after search and fallback. Check `messages.getLocale()` when you need to confirm exactly which translation was selected.

## 15. Example Verifying InputStream Fallback and Reader Encoding

You can create a bundle directly from in-memory bytes to verify constructor behavior. The following example uses Latin-1 bytes containing `E9`, a byte invalid on its own in UTF-8:

````java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.PropertyResourceBundle;

byte[] latin1 = {
        'g', 'r', 'e', 'e', 't', 'i', 'n', 'g', '=',
        'c', 'a', 'f', (byte) 0xE9
};

try (var input = new ByteArrayInputStream(latin1)) {
    PropertyResourceBundle bundle = new PropertyResourceBundle(input);
    System.out.println(bundle.getString("greeting")); // café
}
````

By default (without locking `java.util.PropertyResourceBundle.encoding` to `UTF-8` or `ISO-8859-1`), the UTF-8 decoder detects malformed byte `E9` and `PropertyResourceBundle` re-reads using ISO-8859-1. This example only illustrates fallback per contract; for new resources, save files as UTF-8 rather than relying on fallback.

With the same data, if a UTF-8 Reader is passed, the Reader decides decoding and can report malformed errors:

````java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.PropertyResourceBundle;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (var reader = new InputStreamReader(
        new ByteArrayInputStream(latin1), decoder)) {
    PropertyResourceBundle bundle = new PropertyResourceBundle(reader);
}
````

In the second example, there is no ISO-8859-1 fallback because `PropertyResourceBundle(Reader)` does not select a charset and does not try another encoding. The decode error comes from the Reader configured with `REPORT`.

## 16. Checklist When Auditing ResourceBundle Issues

1. Confirm `baseName`, resource location, and filenames per Locale.
2. Check whether a class bundle of the same name is shadowing the `.properties` file.
3. Determine whether the `.properties` file is actually UTF-8 or ISO-8859-1; do not guess from displayed output.
4. Identify whether the application uses `ResourceBundle.getBundle`, `PropertyResourceBundle(InputStream)`, `PropertyResourceBundle(Reader)`, or `Properties.load`.
5. If using the InputStream constructor, understand UTF-8-first and ISO-8859-1 fallback.
6. If encoding must be locked process-wide, configure `java.util.PropertyResourceBundle.encoding` before the class is initialized.
7. If per-file encoding is needed, create a Reader with the known charset and call the Reader constructor.
8. Check the actual Locale via `getLocale()` and remember keys may come from parent bundles.
9. Check caching if resources are modified in development environments or systems with reloading.
10. With named modules, verify encapsulation and use `ResourceBundleProvider` when custom providers are required.

## 17. Common Misconceptions

- **"Java 18 is what made ResourceBundle properties use UTF-8."** False. UTF-8 for `PropertyResourceBundle(InputStream)` was introduced in Java 9 under JEP 226.
- **"ResourceBundle properties use the same encoding as Properties.load(InputStream)."** False. `PropertyResourceBundle(InputStream)` tries UTF-8 first and falls back to ISO-8859-1; `Properties.load(InputStream)` uses ISO-8859-1 per contract.
- **"ISO-8859-1 fallback is encoding auto-detection."** False. Fallback only triggers on malformed/unmappable UTF-8; a Latin-1 byte sequence that happens to be valid UTF-8 is still read as UTF-8.
- **"Setting the encoding system property after the application starts changes how files are read."** False. The property is read when `PropertyResourceBundle` initializes.
- **"The Reader constructor also falls back automatically like InputStream."** False. The Reader already decided the charset; there is no fallback in this constructor.
- **"ResourceBundle.getBundle always returns the exact requested locale file."** Not guaranteed. It can pick a less specific locale or fall back via the default Locale and root bundle.
- **"A missing key in the locale file immediately causes MissingResourceException."** Not necessarily. ResourceBundle searches the parent bundle first.
- **"Editing a properties file causes getBundle to re-read it immediately."** False. Bundles are cached; an appropriate cache/reload strategy is required.
- **"ResourceBundle.Control can be used in any modular application."** False. Overloads accepting Control are not supported in named modules; use `ResourceBundleProvider` for provider mechanisms.

## 18. Official References

- [PropertyResourceBundle — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html): InputStream/Reader constructors, UTF-8-first, ISO-8859-1 fallback, and encoding system property.
- [ResourceBundle — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): `getBundle`, candidate Locales, parent chain, fallback, and caching.
- [ResourceBundle.Control — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html): format order, candidate locales, named-module limitations, and `ResourceBundleProvider`.
- [JEP 226 — UTF-8 Properties Files](https://openjdk.org/jeps/226): encoding change for property resource bundles from Java 9.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): scope of the default charset change from Java 18; distinct from ResourceBundle's own contract.
- [Internationalization Enhancements in JDK 9 — UTF-8 Properties Files](https://docs.oracle.com/javase/9/intl/internationalization-enhancements-jdk-9.htm): compatibility and fallback description for localized properties files.
