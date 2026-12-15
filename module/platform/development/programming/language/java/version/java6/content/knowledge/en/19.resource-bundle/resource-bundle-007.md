# ResourceBundle: Integrating with Modern Classpath Applications in Java

## 1. Overview and Objectives

`java.util.ResourceBundle` is Java SE's API for selecting and reading **locale-specific resources**, typically UI labels, error messages, and message templates. In a modern Java application running on the **classpath**, the key challenge is not only writing `messages_vi.properties`, but also **placing files on the runtime classpath**, packaging JARs properly, selecting locales explicitly, and controlling fallback.

A program can compile cleanly yet throw `MissingResourceException` at deployment because `.properties` files are missing from the final artifact. Or a user requests Vietnamese while the UI displays English because of fallback to the JVM default locale. Both cases must be distinguished and tested.

After this lesson, you can:

1. Place files properly in `src/main/resources` and map `i18n.messages` to `i18n/messages_vi_VN.properties`.
2. Use `ResourceBundle.getBundle` with an explicit `Locale`, understanding `vi_VN → vi → root`, key fallback, and locale fallback.
3. Read UTF-8 Vietnamese per the current Java SE contract, while understanding the strict UTF-8 option.
4. Format parameters with `MessageFormat`, including apostrophes in patterns.
5. Run applications with a class directory, a single JAR, or multiple JARs on the runtime classpath.
6. Detect omitted resources, wrong base names, wrong class loaders, missing keys, and stale caches.
7. Distinguish classpath/unnamed-module setups from **JPMS named modules** so you do not misuse `ResourceBundle.Control`.
8. Integrate resource bundles into Maven/Gradle and CI workflows.

The main example is a Java 17+ project with **15 automated checks**. The code was compiled with `javac --release 17` and run successfully on OpenJDK 24 across all three packaging modes. APIs are cross-checked against Java SE 26 Javadoc. Only currently applicable practices are used, without repeating obsolete workarounds such as forcing all UTF-8 text into escapes.

## 2. Core Components

| Component | Role | Example |
| --- | --- | --- |
| `ResourceBundle` | Contract for looking up resources by base name + locale | `getBundle("i18n.messages", locale)` |
| `PropertyResourceBundle` | Bundle read from `.properties` files | `messages_vi.properties` |
| `ListResourceBundle` | Bundle implemented as a Java class with a key/value array | When resources require logic or non-string objects |
| `Locale` | User's language/script/region/variant | `Locale.forLanguageTag("vi-VN")` |
| `ResourceBundle.Control` | Customizes formats, fallback, caching, and reload in **unnamed modules** | `getNoFallbackControl(FORMAT_PROPERTIES)` |
| `MessageFormat` | Substitutes parameters and applies locale formatting | `"Xin chào, {0}!"` |
| `ClassLoader` | Sees resources at runtime | `getResource("i18n/messages_vi.properties")` |
| `ResourceBundleProvider` | Provides bundles via services for named modules | JPMS mechanism when needed |
| Maven/Gradle resource processing | Copies source resources into runtime output/JAR | `src/main/resources` → `target/classes` or build output |

`java.util.Properties` is a general key-value container. It does not implement `ResourceBundle`'s locale selection, parent chain, and caching rules. Do not write chains of `if (locale...)` statements to read individual files when your requirement is a standard resource family.

### When Not to Use ResourceBundle?

ResourceBundle fits **localized resources**. Do not use it to store passwords, tokens, secret database URLs, or locale-independent business configuration. `.properties` files packaged in a JAR can be read by anyone possessing the artifact. Such data belongs in proper configuration/secret management, not i18n.

## 3. Base Name, File Names, and Resource Paths

Base name in the example:

```java
private static final String BASE = "i18n.messages";
```

This is a dot-separated logical name, **not** a URL, relative filesystem path, or filename ending in `.properties`. Per classpath resource lookup conventions:

| Locale | Bundle Name | Resource Path |
| --- | --- | --- |
| Root | `i18n.messages` | `i18n/messages.properties` |
| English | `i18n.messages_en` | `i18n/messages_en.properties` |
| Vietnamese | `i18n.messages_vi` | `i18n/messages_vi.properties` |
| Vietnamese in Viet Nam | `i18n.messages_vi_VN` | `i18n/messages_vi_VN.properties` |

Example runtime directory:

```text
build/classes/
├── dev/example/app/BundleDemo.class
└── i18n/
    ├── messages.properties
    ├── messages_en.properties
    ├── messages_vi.properties
    └── messages_vi_VN.properties
```

In a JAR, the corresponding entries sit directly at the archive root:

```text
dev/example/app/BundleDemo.class
i18n/messages.properties
i18n/messages_en.properties
i18n/messages_vi.properties
i18n/messages_vi_VN.properties
```

If a file actually sits at `build/classes/src/main/resources/i18n/messages_vi.properties`, its location is **wrong**. You must copy **the contents inside** `src/main/resources` to the root of a runtime classpath entry.

Wrong:

```java
ResourceBundle.getBundle("src/main/resources/i18n/messages", locale);
ResourceBundle.getBundle("i18n/messages_vi.properties", locale);
```

Right:

```java
ResourceBundle.getBundle("i18n.messages", locale);
```

`Locale.forLanguageTag("vi-VN")` uses a BCP 47 language tag. However, Java constructs bundle filenames using candidate suffixes with underscores, e.g., `_vi_VN`, not `messages_vi-VN.properties`.

## 4. Fallback Across Locale, Region, and Root

Suppose we have these resources:

```properties
# messages.properties
shared=Shared root
status=Default status
```

```properties
# messages_vi.properties
greeting=Xin chào, {0}!
status=Sẵn sàng
```

```properties
# messages_vi_VN.properties
region=Khu vực Việt Nam
status=Đã sẵn sàng
```

With `Locale.forLanguageTag("vi-VN")`:

- `status` comes from `messages_vi_VN.properties`, because the regional variant declares that specific key.
- `greeting` is absent from `vi_VN` and comes from parent `vi`.
- `shared` is absent from both `vi_VN` and `vi` and comes from the root bundle.

This is **key fallback in the parent chain**. It differs from **falling back to the default locale** when no bundle is found for the requested locale.

### Default-Locale Fallback Can Make Tests Flaky

The standard overload:

```java
ResourceBundle.getBundle("i18n.messages", Locale.FRANCE);
```

may consult **`Locale.getDefault()` of the JVM** during candidate lookup if resources are missing for the requested locale. Consequently, the exact same code can produce different languages on a dev laptop vs CI.

In a classpath/unnamed-module app, you can use:

```java
ResourceBundle.Control noDefaultFallback =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle french = ResourceBundle.getBundle(
        "i18n.messages", Locale.FRANCE, noDefaultFallback);
```

`getNoFallbackControl` prevents checking the **JVM's default locale**, yet **still permits parent/root fallback**. If no `messages_fr*.properties` files exist while `messages.properties` does, the bundle resolves to root: `french.getLocale().equals(Locale.ROOT)` is `true`.

Do not interpret "no fallback" as removing the parent chain. It only adjusts **locale fallback outside the primary candidate chain**.

### Requested Locale Differs from the Actual Bundle Locale

`ResourceBundle#getLocale()` returns **the locale of the bundle finally selected**. Because of fallback, it does not have to match the requested locale.

For example:

```java
ResourceBundle rb = ResourceBundle.getBundle(
        "i18n.messages", Locale.FRANCE, noDefaultFallback);
System.out.println(rb.getLocale().equals(Locale.ROOT)); // true
```

This snippet assumes `noDefaultFallback` and an appropriate root bundle already exist. If the application needs to report the actual locale or test fallback, inspect `getLocale()`, not just the locale argument.

### Avoid `Locale.setDefault(...)` per Request

In a backend serving hundreds of users, each request can have a different language preference. `Locale.setDefault` mutates JVM-wide state; never call it per HTTP request because it affects other threads. Pass the user's explicit locale:

```java
Locale userLocale = Locale.forLanguageTag("vi-VN");
ResourceBundle rb = ResourceBundle.getBundle(
        "i18n.messages", userLocale);
```

Parsing `Accept-Language` and selecting from supported locales is the responsibility of the application framework/policy. `ResourceBundle` does not perform full HTTP language negotiation on its own.

## 5. UTF-8 Properties in Modern Java

Java 9 and later support **UTF-8 by default for `PropertyResourceBundle` reading from an `InputStream`**. This lets you write Vietnamese directly:

```properties
greeting=Xin chào, {0}!
status=Đã sẵn sàng
```

Running `native2ascii` is no longer mandatory for every translation on modern JDKs.

The Javadoc notes an important detail: when reading a file and encountering invalid UTF-8 byte sequences, `PropertyResourceBundle` may **retry with ISO-8859-1** for compatibility. If your contract requires **strict UTF-8**, set the system property at JVM startup:

```bash
java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' \
  -cp build/classes dev.example.app.BundleDemo
```

In Windows PowerShell 5.1, quote the entire JVM option as well:

```powershell
java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' -cp build/classes dev.example.app.BundleDemo
```

The exact property name is `java.util.PropertyResourceBundle.encoding`, accepting `UTF-8` or `ISO-8859-1` per the documentation. It is read when `PropertyResourceBundle` initializes; modifying it later is not guaranteed to affect how cached bundles are decoded.

### Two Encodings at Two Stages

- `javac -encoding UTF-8` controls how the compiler reads `.java` source files.
- `-Djava.util.PropertyResourceBundle.encoding=UTF-8` controls how `PropertyResourceBundle` decodes `.properties` resource files under the current contract.

Do not equate it with `Properties.load(InputStream)`, since `Properties` has different input encoding rules. Never rely on the shell/OS default encoding as an invariant for build files.

### File Format

Properties syntax also includes:

- `#` and `!` at the start of a logical line as comments.
- `=` or `:` separating keys and values.
- `\` characters for escaping.
- `\uXXXX` for Unicode escapes when needed.
- Line continuation via trailing backslash per specification.

A UTF-8 file with valid code points can still yield unexpected values if escapes are malformed. Test **values after loading from the built artifact**, not just by inspecting files in an editor.

## 6. Using MessageFormat to Avoid Hard-Coding Word Order

Given the resource:

```properties
greeting=Xin chào, {0}!
```

Format with an explicit locale:

```java
ResourceBundle vi = ResourceBundle.getBundle(
        "i18n.messages", Locale.forLanguageTag("vi-VN"));

MessageFormat formatter = new MessageFormat(
        vi.getString("greeting"),
        Locale.forLanguageTag("vi-VN"));

String text = formatter.format(new Object[] {"Lan"});
// Xin chào, Lan!
```

This is an illustrative snippet inside a method importing `ResourceBundle`, `Locale`, and `MessageFormat`. Message templates let translations reorder arguments when sentence structures vary across languages.

### Apostrophe Note

`MessageFormat` has its own quoting rules. To display a literal `'` in a pattern, you must write `''`:

```properties
quote=It''s ready for {0}.
```

With `{0}` as `Lan`, the exact output is:

```text
It's ready for Lan.
```

Do not write a translation with a single apostrophe without knowing `MessageFormat` rules; the parser may treat it as starting a quoted literal region, preventing placeholders from substituting properly.

### Numbers/Dates and Concurrency

`MessageFormat` also understands typed placeholders such as `{0,number,integer}` or `{1,date,short}`. Number/date formatting depends on the locale and the JDK's locale data; when testing golden outputs, pick a specific locale/version or assert meaningful structure rather than guessing separators across all systems.

`MessageFormat` is mutable and **not synchronized**. Do not share a potentially modified instance across request threads without synchronization or copying. You can instantiate short-lived formatters per request; `ResourceBundle` is cached separately and can typically be reused for reads.

Localized output rendered into HTML, JSON, or SQL still requires escaping/encoding for the **target context**; `MessageFormat` is not a general-purpose injection defense.

## 7. Complete Project Following Maven/Gradle Layout

```text
bundle-demo/
├── src/
│   └── main/
│       ├── java/
│       │   └── dev/example/app/
│       │       └── BundleDemo.java
│       └── resources/
│           └── i18n/
│               ├── messages.properties
│               ├── messages_en.properties
│               ├── messages_vi.properties
│               └── messages_vi_VN.properties
└── build/
    ├── classes/
    ├── app-all.jar
    ├── app-code.jar
    └── translations.jar
```

Java sources live in `src/main/java`, and resources live in `src/main/resources`. With Maven/Gradle, resource processing copies them into the runtime output. With plain `javac`, **you must copy them manually**. Never include `src/main/resources` in the base name.

### 7.1. `src/main/resources/i18n/messages.properties`

```properties
greeting=Hello from root, {0}!
status=Default status
shared=Shared root
quote=It''s ready for {0}.
```

### 7.2. `src/main/resources/i18n/messages_en.properties`

```properties
greeting=Hello, {0}!
status=Ready
```

### 7.3. `src/main/resources/i18n/messages_vi.properties`

```properties
greeting=Xin chào, {0}!
status=Sẵn sàng
```

### 7.4. `src/main/resources/i18n/messages_vi_VN.properties`

```properties
region=Khu vực Việt Nam
status=Đã sẵn sàng
```

The `vi`/`vi_VN` files intentionally omit some keys to test parent fallback. This illustrates **key relationships**, not a requirement that locale files in production projects leave translations incomplete.

### 7.5. `src/main/java/dev/example/app/BundleDemo.java`

```java
package dev.example.app;

import java.text.MessageFormat;
import java.util.Locale;
import java.util.MissingResourceException;
import java.util.ResourceBundle;
import java.util.ResourceBundle.Control;

public final class BundleDemo {
    private static final String BASE = "i18n.messages";
    private static final Control NO_DEFAULT_FALLBACK =
            Control.getNoFallbackControl(Control.FORMAT_PROPERTIES);
    private static int passed;

    private static ResourceBundle load(Locale locale) {
        return ResourceBundle.getBundle(
                BASE, locale, NO_DEFAULT_FALLBACK);
    }

    private static void check(String name, boolean good) {
        if (!good) {
            throw new AssertionError(name);
        }
        System.out.println("PASS " + name);
        passed++;
    }

    public static void main(String[] args) {
        Locale vietnam = Locale.forLanguageTag("vi-VN");
        ResourceBundle vi = load(vietnam);
        ResourceBundle en = load(Locale.ENGLISH);
        ResourceBundle fr = load(Locale.FRANCE);

        check("exact-locale",
                vi.getLocale().equals(vietnam));
        check("vi-parent-key",
                vi.getString("greeting")
                        .equals("Xin chào, {0}!"));
        check("vi-region-override",
                vi.getString("status")
                        .equals("Đã sẵn sàng"));
        check("root-parent-key",
                vi.getString("shared")
                        .equals("Shared root"));
        check("vi-region-only",
                vi.getString("region")
                        .equals("Khu vực Việt Nam"));
        check("en-key",
                en.getString("status").equals("Ready"));
        check("root-fallback-no-default-locale",
                fr.getLocale().equals(Locale.ROOT)
                && fr.getString("greeting")
                        .equals("Hello from root, {0}!"));

        MessageFormat message = new MessageFormat(
                vi.getString("greeting"), vietnam);
        check("message-format",
                message.format(new Object[] {"Lan"})
                        .equals("Xin chào, Lan!"));

        MessageFormat quoted = new MessageFormat(
                vi.getString("quote"), vietnam);
        check("message-format-apostrophe",
                quoted.format(new Object[] {"Lan"})
                        .equals("It's ready for Lan."));

        check("keyset-parent",
                vi.containsKey("shared")
                && vi.keySet().contains("shared"));

        check("cache-same-bundle",
                vi == load(vietnam));

        check("resource-visible-on-classpath",
                BundleDemo.class.getClassLoader()
                        .getResource(
                                "i18n/messages_vi.properties") != null);

        check("explicit-classloader",
                ResourceBundle.getBundle(
                        BASE,
                        vietnam,
                        BundleDemo.class.getClassLoader(),
                        NO_DEFAULT_FALLBACK)
                        .getString("region")
                        .equals("Khu vực Việt Nam"));

        boolean missingKey = false;
        try {
            vi.getString("missing.key");
        } catch (MissingResourceException expected) {
            missingKey = true;
        }
        check("missing-key-throws", missingKey);

        boolean missingBase = false;
        try {
            ResourceBundle.getBundle(
                    "i18n.no_such_bundle",
                    Locale.ROOT,
                    NO_DEFAULT_FALLBACK);
        } catch (MissingResourceException expected) {
            missingBase = true;
        }
        check("missing-base-throws", missingBase);

        System.out.println("passed=" + passed);
    }
}
```

**Core code explanations:**

- `BASE` is decoupled from filenames and stays stable for the entire family.
- `Locale.forLanguageTag("vi-VN")` is more explicit than relying on the host's default locale.
- `Control.getNoFallbackControl(FORMAT_PROPERTIES)` intentionally avoids falling back to the JVM default locale, while still performing key lookup through parent `vi`/root.
- `getLocale()` checks the actually resolved bundle.
- `MessageFormat` takes the pattern from the bundle and the matching locale.
- `containsKey/keySet` can see keys in the parent chain.
- `getResource(...)` verifies a specific file's presence on the classpath (not a full test of every `getBundle` step).
- The cache check reflects only the current fixture; it is not a promise that all scopes/cache policies return the same instance.
- Distinguishes missing-key errors (`getString`) from missing-family errors (`getBundle`).

Each `check` throws `AssertionError` on failure; on success it prints `PASS <name>` and increments the counter. At the end it prints `passed=15`.

### 7.6. Verified Exact Stdout

```text
PASS exact-locale
PASS vi-parent-key
PASS vi-region-override
PASS root-parent-key
PASS vi-region-only
PASS en-key
PASS root-fallback-no-default-locale
PASS message-format
PASS message-format-apostrophe
PASS keyset-parent
PASS cache-same-bundle
PASS resource-visible-on-classpath
PASS explicit-classloader
PASS missing-key-throws
PASS missing-base-throws
passed=15
```

The fixture was compiled with `javac --release 17` and run on OpenJDK 24, verifying **all 15 PASS** across all three packaging setups: class directory, single JAR, and two separate JARs.

## 8. Running from a Class Directory with Plain javac

### 8.1. Linux/macOS

From the project root directory:

```bash
mkdir -p build/classes

javac --release 17 -encoding UTF-8 \
  -d build/classes \
  src/main/java/dev/example/app/BundleDemo.java

cp -R src/main/resources/. build/classes/

java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' \
  -cp build/classes \
  dev.example.app.BundleDemo
```

Important point: `cp -R src/main/resources/. build/classes/` copies **the contents inside the resources folder**, yielding `build/classes/i18n/messages.properties`. The `javac` compiler does not automatically copy `.properties` following Maven/Gradle conventions.

### 8.2. Windows PowerShell

```powershell
New-Item -ItemType Directory -Path build/classes -Force |
    Out-Null

javac --release 17 -encoding UTF-8 -d build/classes src/main/java/dev/example/app/BundleDemo.java

Copy-Item -Path src/main/resources/i18n -Destination build/classes -Recurse -Force

java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' -cp build/classes dev.example.app.BundleDemo
```

Single quotes around `-D...` are helpful in Windows PowerShell 5.1 so the option is passed as **a single complete argument**. You can quote similarly in Bash/Linux as well.

### 8.3. Results

Once resource files are on the classpath, the program prints **15 PASS and `passed=15`** as shown in Section 7.6.

If you compile the Java source yet **forget to copy resources**, `BundleDemo.class` still exists, but the runtime lacks the `i18n.messages` family to read. The program fails before printing 15 PASS. This demonstrates that **compile success does not prove packaging success**.

## 9. Packaging in a Single JAR on the Classpath

Once `build/classes` contains both classes and resource files:

```bash
jar --create --file build/app-all.jar \
  -C build/classes .

java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' \
  -cp build/app-all.jar \
  dev.example.app.BundleDemo
```

PowerShell can put each command on one line:

```powershell
jar --create --file build/app-all.jar -C build/classes .
java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' -cp build/app-all.jar dev.example.app.BundleDemo
```

`-C build/classes .` takes entries **from the root of `build/classes`**, without including the `build/classes` prefix in JAR entry paths.

Verify:

```bash
jar --list --file build/app-all.jar
```

The output should show these entries:

```text
dev/example/app/BundleDemo.class
i18n/messages.properties
i18n/messages_en.properties
i18n/messages_vi.properties
i18n/messages_vi_VN.properties
```

Do not assert the exact order of `jar --list` because the archive may also contain manifest and directory entries. Check for the specific paths.

### `java -cp` Differs from `java -jar`

`java -cp app-all.jar dev.example.app.BundleDemo` uses the **classpath** and explicitly names the main class.

To run `java -jar app-all.jar`, the JAR needs `Main-Class` in its manifest (or equivalent executable JAR configuration). Do not assume any JAR containing a main class is automatically recognized by `java -jar`. When using `-jar`, the Java launcher's classpath resolution differs from standard `-cp`; do not mix the two syntaxes carelessly and expect a translations JAR to always be loaded. This lesson uses `-cp` to keep classpath behavior explicit.

## 10. Separating the Class JAR and the Translations JAR

This is a common scenario when localization or packaging teams want to ship resource bundles independently.

Create a code-only JAR and a translations-only JAR. On Linux/macOS:

```bash
mkdir -p build/classes-only
cp -R build/classes/dev build/classes-only/

jar --create --file build/app-code.jar \
  -C build/classes-only .

jar --create --file build/translations.jar \
  -C src/main/resources .

java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' \
  -cp "build/app-code.jar:build/translations.jar" \
  dev.example.app.BundleDemo
```

On Windows PowerShell:

```powershell
New-Item -ItemType Directory -Path build/classes-only -Force |
    Out-Null

Copy-Item -Path build/classes/dev -Destination build/classes-only -Recurse -Force

jar --create --file build/app-code.jar -C build/classes-only .
jar --create --file build/translations.jar -C src/main/resources .

java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' -cp "build/app-code.jar;build/translations.jar" dev.example.app.BundleDemo
```

Both JARs must be on the application's **runtime classpath**. `app-code.jar` holds `BundleDemo.class`, while `translations.jar` holds `i18n/...properties`. The application class loader can find resources in the separate JAR, and the program still prints **15/15 PASS**.

**Classpath separator:** Linux/macOS use a colon `:`; Windows uses a semicolon `;`. Quote the entire classpath string in PowerShell when it contains `;`.

### Negative Test: Omitting `translations.jar`

Run with only the code JAR:

```bash
java '-Djava.util.PropertyResourceBundle.encoding=UTF-8' \
  -cp build/app-code.jar \
  dev.example.app.BundleDemo
```

The expected result is that the runtime throws:

```text
java.util.MissingResourceException:
Can't find bundle for base name i18n.messages, locale vi_VN
```

In the test on OpenJDK 24, omitting the resource-only JAR exits with **exit code 1**. Full stack traces, filenames, and line numbers vary by JDK, so do not put full stack traces in golden outputs.

This error cleanly distinguishes **bundle absent from the classpath** from **bundle present but missing a key**.

### Avoid Duplicate Resource Paths

If two JARs both contain `i18n/messages_vi.properties`, there is no rule that "automatically merges properties from both files". Resource lookup can depend on class loader and classpath ordering. Assign **a single owner per bundle name/locale**, or design an explicit resource aggregation step. Check for duplicate paths when building fat/uber JARs.

## 11. Maven and Gradle Resources Pipeline

### 11.1. Gradle Java/Application Plugin

A Groovy DSL `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'dev.example.app.BundleDemo'
}
```

This is an **illustrative configuration following Java/Gradle conventions**, not a build file tested in the CLI fixture. `src/main/resources` is the default source resources directory when applying the Java plugin; Gradle copies entries into `processResources` output and adds them to the runtime classpath.

Common commands:

```bash
./gradlew classes
./gradlew run
./gradlew jar
```

On Windows, use `gradlew.bat` if the project provides a wrapper. Pin the Gradle version/toolchain per project standards. `options.encoding = 'UTF-8'` applies to Java sources; it does not replace JVM resource encoding rules. If you need `-Djava.util.PropertyResourceBundle.encoding=UTF-8` for the app during `run`, configure `JavaExec`/`applicationDefaultJvmArgs` explicitly rather than assuming the Gradle daemon's JVM properties propagate to the application.

### 11.2. Maven by Convention

A minimal `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>dev.example</groupId>
  <artifactId>bundle-demo</artifactId>
  <version>1.0-SNAPSHOT</version>
  <properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
  </properties>
</project>
```

This file is a basic project example. For production, pin Maven Compiler/Resources plugin versions to match your toolchain; do not treat writing out a minimal POM as proof that it has been built across every Maven version.

`mvn package` normally places resources from `src/main/resources` into `target/classes` alongside compiled classes, then packages them into a JAR. To run via classpath:

```bash
mvn package
java -cp target/classes dev.example.app.BundleDemo
```

If the artifact is named `target/bundle-demo-1.0-SNAPSHOT.jar`, you can run:

```bash
jar --list --file target/bundle-demo-1.0-SNAPSHOT.jar
```

Actual paths depend on your POM/build configuration. Do not hard-code a nonexistent JAR filename and conclude ResourceBundle is broken.

### 11.3. Resource Filtering and Encoding

Some build setups enable **resource filtering** to substitute tokens in files. For translations, unintended filtering can alter placeholders, escape sequences, or Unicode contents. Disable filtering when unneeded, or pin the charset and replacement delimiters, and **verify resource bytes after building**.

A file existing in `src/main/resources` does not guarantee it exists in the **final fat JAR**. Inspect JAR entries and run integration tests against the published artifact whenever possible.

## 12. ClassLoader and Resource Visibility

In a classpath app, you can probe a resource path:

```java
ClassLoader loader = BundleDemo.class.getClassLoader();

java.net.URL url = loader.getResource(
        "i18n/messages_vi.properties");

System.out.println(url != null);
```

This is an illustrative snippet, not a full test of every lookup step. It only answers **whether that class loader can see that specific file at that path**.

`ResourceBundle.getBundle` has an overload accepting an explicit class loader:

```java
ResourceBundle rb = ResourceBundle.getBundle(
        "i18n.messages",
        Locale.forLanguageTag("vi-VN"),
        BundleDemo.class.getClassLoader());
```

Or with `Control` in an unnamed module:

```java
ResourceBundle rb = ResourceBundle.getBundle(
        "i18n.messages",
        Locale.forLanguageTag("vi-VN"),
        BundleDemo.class.getClassLoader(),
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES));
```

This matters in plugin systems, application servers, tests, custom classloaders, and executable launchers. `getBundle(String, Locale)` uses its own caller/module context; do not assume it always searches through every thread's **Thread Context ClassLoader** as desired.

### Which Loader Owns the Translations?

If a shared library calls `getBundle` using the library's own context, resources packaged in another plugin/app may not be visible. In that situation, decide clearly:

- The library owns the bundle family and packages resources with itself; or
- The application passes a `ClassLoader` / resource accessor through an interface; or
- The library receives already-localized messages from the application instead of looking up client bundles directly.

Do not use a "search everywhere" loader if the system has isolation/security constraints, especially across module layers.

### Why Can a Probe See a File While `getBundle` Still Fails?

`ClassLoader.getResource(...) != null` does not guarantee the entire ResourceBundle family works:

- Wrong base name passed.
- Requested locale and fallback policy fail to find a needed candidate.
- File has syntax or encoding errors.
- A same-named class-based bundle exists, changing lookup precedence.
- Different module/caller context.
- Caching and classloader scoping produce results different from a naive check.

Therefore, test **`getBundle` + `getString` directly**, not just file existence.

## 13. MissingResourceException and Errors to Handle Separately

| Symptom | Common Cause | Action |
| --- | --- | --- |
| `getBundle` throws `MissingResourceException` | Bundle family absent in the right loader/path | Check base name, JAR, runtime classpath, module visibility |
| `getString(key)` throws `MissingResourceException` | Bundle exists, but key missing in parent chain | Check key spelling/coverage/fallback |
| Returns English string when Vietnamese was requested | Falling back to root/default | Inspect `bundle.getLocale()`, verify `vi`/`vi_VN` files |
| Vietnamese turns into garbled characters | Inconsistent source/resource encoding | Save UTF-8, check property encoding/bytes, rebuild |
| Works in IDE but fails from JAR | IDE includes resources dir; final JAR omits it | Check `jar --list` and packaging task |
| `containsKey` is true even though `vi_VN` lacks key | Key comes from parent | Run separate translation coverage tests |
| Edited file but output stays stale | `ResourceBundle` cache | Redeploy/`clearCache`/reload policy |
| Plugin app cannot see bundle | ClassLoader boundaries | Pass proper loader or clarify resource ownership |
| Classpath on Windows fails to load second JAR | Used `:` instead of `;` | Fix path separator per OS |
| Named module calling `Control` throws error | Overload unsupported | Use module-aware API/provider |

Do not catch every `MissingResourceException` and return `""`: the UI can go blank silently, hiding packaging bugs. For user-facing apps, a reasonable policy might display a temporary key/code and log diagnostics, but keep it consistent across the product rather than swallowing errors silently.

## 14. Caching and Updating Translations

`ResourceBundle.getBundle` caches by default. The same base name/locale/classloader and caching conditions can return the same `ResourceBundle` instance instead of re-reading the file repeatedly.

APIs to know:

- `ResourceBundle.clearCache()`: clears cache scoped to the caller module.
- `ResourceBundle.clearCache(ClassLoader loader)`: clears cache associated with the loader.
- `ResourceBundle.Control.getTimeToLive(...)` and `needsReload(...)`: control TTL/reload in contexts supporting Control.
- `ResourceBundle.Control.TTL_DONT_CACHE` and `TTL_NO_EXPIRATION_CONTROL`: express caching policies.

**Do not** expect editing `messages_vi.properties` on disk while the JVM runs to immediately update the UI. If translations are an immutable part of a build artifact, the simplest and most rollback-friendly approach is **rebuild + redeploy**.

If hot reload is required:

1. Define the external translations source, appropriate loader, and cache ownership.
2. Configure appropriate TTL/invalidation.
3. When editing files, confirm the loader sees **the new content** (not just clearing Java's cache).
4. Test multiple threads and requests holding different bundle versions.
5. Do not assume changing the JVM encoding system property after `PropertyResourceBundle` has initialized will make it re-decode under a different charset.

`clearCache` does not add a JAR not yet on the classpath to a ClassLoader. **Cache invalidation is distinct from resource visibility**.

## 15. Boundary Between Classpath and JPMS Named Modules

**This is an important warning in modern Java.**

In classpath applications, classes reside in the **unnamed module**, and `ResourceBundle.Control` remains a valid API:

```java
ResourceBundle.Control control =
        ResourceBundle.Control.getNoFallbackControl(
                ResourceBundle.Control.FORMAT_PROPERTIES);

ResourceBundle bundle = ResourceBundle.getBundle(
        "i18n.messages", Locale.forLanguageTag("vi-VN"), control);
```

However, current Javadoc states **`ResourceBundle.Control` is not supported in named modules**. Calling `getBundle(..., Control)` from a named module can throw **`UnsupportedOperationException`**.

If a project migrates to JPMS:

- Read resource bundles in the same module via `getBundle(baseName, locale)` under caller-module rules.
- Consider `getBundle(baseName, locale, Module)` when targeting a specific module.
- For resources supplied by another service module, use `java.util.spi.ResourceBundleProvider` and `uses/provides` in `module-info.java` per Java SE guidance.
- Mind **encapsulation** of resource files in named modules; a file present inside a JAR/module is not necessarily readable by every other module.
- Do not apply `Control.getNoFallbackControl` as a universal solution if callers live in named modules.

There is no requirement to convert every classpath application to JPMS just to use "modern" ResourceBundle. Maven/Gradle apps **without `module-info.java`** can still package localized properties cleanly and conform to the API.

## 16. Integrating i18n into Application Design

A common design:

```text
HTTP/desktop/CLI request
           |
       select Locale
           |
           v
 LocalizationService
    ├── ResourceBundle.getBundle(baseName, locale)
    ├── getString(key)
    └── MessageFormat(pattern, locale)
           |
           v
   Localized UI/API message
```

Illustrative wrapper:

```java
static String translate(
        String key, Locale locale, Object... args) {
    ResourceBundle rb = ResourceBundle.getBundle(
            "i18n.messages", locale);
    MessageFormat format =
            new MessageFormat(rb.getString(key), locale);
    return format.format(args);
}
```

This is a **non-standalone illustrative method**. In practice, you can inject a bundle loader/fallback policy into the localization service, especially if a classpath app requires no-default-fallback like the demo or later migrates to JPMS.

### Business Logic Should Not Translate Every Message Directly

The domain layer can emit stable error codes (`ORDER_NOT_FOUND`), while the application/presentation layer translates them into localized text. That keeps logs and machine-readable API fields language-independent, while UI messages use `ResourceBundle` per request.

### Testing Translation Compatibility

Keys in a bundle act like an API. Renaming `status` to `state` without updating Java code causes `getString("status")` to fail at runtime. Maintain tests checking required keys and placeholder parity.

Distinguish:

- **Functional fallback:** the app keeps running by fetching keys from a parent.
- **Translation completeness:** localized files have all required sentences translated per product standards.

`bundle.containsKey(key)` can return `true` merely because root has the key; it **does not prove every localized file is completely translated**.

## 17. Integration Testing on Real Artifacts

| Test | Setup | Expected Result |
| --- | --- | --- |
| Directory classpath | Classes + `i18n` together in `build/classes` | 15/15 PASS |
| Single JAR | `app-all.jar` containing classes and resources | 15/15 PASS |
| Separate translations JAR | `app-code.jar` + `translations.jar` | 15/15 PASS |
| Missing translations JAR | Only `app-code.jar` | `MissingResourceException`, non-zero exit |
| Exact locale | `vi-VN` has `vi_VN` file | `getLocale()` is `vi-VN` |
| Parent language | Key `greeting` absent in `vi_VN` | Retrieved from `vi` |
| Root fallback key | Key `shared` absent in `vi_VN` and `vi` | Retrieved from root |
| Unsupported locale | `Locale.FRANCE`, no-default-fallback | Returns root bundle |
| English | `messages_en.properties` | `status=Ready` |
| UTF-8 | Accented Vietnamese | Accurate characters, no mojibake |
| MessageFormat | `{0}`, `It''s` | Proper name and apostrophe |
| Missing key | `vi.getString("missing.key")` | Throws `MissingResourceException` |
| Missing base | `getBundle("i18n.no_such_bundle")` | Throws `MissingResourceException` |
| Cache | Two identical lookups in fixture | Verified cache hit |
| ClassLoader path | `getResource("i18n/messages_vi.properties")` | Non-null |
| Duplicate resource entries | Two JARs sharing file path | Detect collision; do not rely on merging |
| Maven/Gradle final artifact | CI-built JAR | Entries exist; run tests using that exact JAR |
| Named-module migration | Named-module caller | Do not invoke `Control` overloads |
| Translation completeness | Required keys per language | Report missing translations per policy |

### CI Should Test from the JAR, Not Just Source Directories

Build the JAR and run `java -cp ...` with explicit JVM startup flags. Tests should verify:

- Process exit status.
- Exact stdout on the positive fixture.
- `MissingResourceException` and failure exit on the negative fixture.
- File entries inside the JAR.
- Resource encoding and loaded characters.
- Behavior in a clean environment, avoiding cache/test contamination from a long-lived JVM.

With the Java test fixture in Section 7, exact stdout is 15 `PASS` lines and `passed=15`, independent of default locale because the demo uses the no-default-locale-fallback Control.

## 18. Common Mistakes and How to Avoid Them

**Mistake 1: passing a filename instead of the base name.**  
Wrong: `"i18n/messages_vi.properties"`; right: `"i18n.messages"` plus `Locale`.

**Mistake 2: files exist on disk but not on the runtime classpath.**  
`javac` does not copy resources automatically; Maven/Gradle must package them into artifacts; when using CLI, copy manually.

**Mistake 3: putting only `app-code.jar` on `-cp`.**  
The resource family lives in `translations.jar`, so that JAR must also be on the runtime classpath.

**Mistake 4: using the wrong classpath separator.**  
Windows `;`, Linux/macOS `:`. Quote strings in PowerShell.

**Mistake 5: wrong locale suffix naming.**  
`messages_vi_VN.properties`, not `messages_vi-vn.properties`. Filenames can be case-sensitive.

**Mistake 6: assuming the requested locale is always the actual bundle locale.**  
`getLocale()` may reflect parent/root/default fallback; test it.

**Mistake 7: interpreting `getNoFallbackControl` as blocking parent lookup.**  
It blocks fallback to the **JVM default locale**, not `vi_VN → vi → root`.

**Mistake 8: calling `Locale.setDefault` per request.**  
Default locale is JVM-wide and affects other threads. Pass explicit locales.

**Mistake 9: calling `Properties.load(InputStream)` assuming it shares `PropertyResourceBundle`'s charset contract.**  
Read each API's Javadoc carefully. When strict UTF-8 is needed for bundles, configure the system property before loading.

**Mistake 10: formatting `MessageFormat` patterns with wrong apostrophes.**  
`It''s` in the pattern produces `It's`. Test every translated pattern containing `'` and `{0}`.

**Mistake 11: testing only `containsKey` to claim complete translation.**  
Keys can come from the root parent; coverage tests must check the translation sources directly per policy.

**Mistake 12: assuming `ResourceBundle` auto-reloads when editing files.**  
Default caching applies; use cache invalidation/reload policies or redeploy.

**Mistake 13: a plugin class loader cannot see another plugin's resources.**  
Pass the right loader or clarify ownership. `ResourceBundle.getBundle` does not search every arbitrary JAR by default.

**Mistake 14: two JARs sharing a resource path and expecting keys to merge.**  
There is no automatic merge. Detect collisions in the build pipeline.

**Mistake 15: moving `Control` verbatim into a named module.**  
`Control` overloads are unsupported in named modules; use module-aware APIs/providers.

**Mistake 16: hard-coding Vietnamese inside business logic.**  
Keep messages in resource families; keep logic and error codes language-independent.

**Mistake 17: using `String.format` on `{0}` `MessageFormat` templates.**  
The two APIs use different placeholder syntaxes. Fetch templates from `ResourceBundle` and format with the matching tool.

**Mistake 18: treating bundle resources as a place to hide secrets.**  
JAR contents can be read. Secret/config management must use a separate mechanism.

**Mistake 19: sharing a mutable `MessageFormat` across all threads.**  
Not thread-safe by default; create formatters per call or synchronize access.

**Mistake 20: skipping verification of the final packaged artifact.**  
IDE builds/tests may pass because the IDE adds resource directories, while the release JAR may omit `i18n`; run integration tests on the artifact.

## 19. Self-Check Questions

**1. For base name `i18n.messages` and locale `vi-VN`, what is the right regional filename?**  
`i18n/messages_vi_VN.properties` at the root of a classpath entry.

**2. Why shouldn't you pass `src/main/resources/i18n/messages` as the base name?**  
`src/main/resources` is a source path, not a runtime resource path.

**3. When `vi_VN` lacks key `greeting` while `vi` has it, where does the app get it from?**  
From parent bundle `vi`.

**4. Does `Control.getNoFallbackControl` block root key fallback?**  
No. It blocks checking the **JVM's default locale** during lookup, while still using the parent chain.

**5. Can `getBundle` succeed yet `getString("unknown")` fail?**  
Yes, if the key is absent from the bundle and its parents; it throws `MissingResourceException`.

**6. Does modern Java require `native2ascii` for all Vietnamese in `.properties`?**  
No. Since Java 9, `PropertyResourceBundle` reads UTF-8 by default, with a fallback policy if bytes are invalid.

**7. Why use `MessageFormat` instead of `+` string concatenation for all translations?**  
Languages have different word orders, and templates support placeholders and locale-aware formatting.

**8. What output does pattern `It''s ready for {0}.` produce with input `Lan`?**  
`It's ready for Lan.`

**9. When separating the class JAR and translations JAR, what does the CLI require?**  
Both on the runtime classpath, separated by `:` or `;` depending on OS.

**10. Does running `java -cp app-all.jar Main` require a `Main-Class` JAR manifest entry?**  
No. `-cp` with an explicit main class suffices; `java -jar` is what requires an executable JAR manifest.

**11. Why isn't `getResource(...) != null` enough to conclude all ResourceBundle lookups work?**  
It only checks a single specific path in one class loader; base name, locale, fallback, format, cache, and module context still apply.

**12. When migrating from classpath to named modules, can you keep all `getBundle(..., Control)` overloads?**  
No. Use module-aware APIs and `ResourceBundleProvider` as appropriate.

**13. Why shouldn't an HTTP application call `Locale.setDefault()` per request?**  
Because it mutates global JVM state and affects other concurrent requests.

**14. To catch omitted files during deployment, what should you check?**  
JAR entries and integration tests executed against the packaged artifact, not just the source tree.

**15. Does `ResourceBundle.clearCache` make a file in a JAR not yet on the classpath appear?**  
No. Caching is separate from a loader's resource visibility.

## Official Documentation Being Maintained

- [Oracle Java SE 26 — `ResourceBundle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.html): candidate locale lookup, parent key fallback, caching, ClassLoader, named modules, and Control.
- [Oracle Java SE 26 — `ResourceBundle.Control`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ResourceBundle.Control.html): `FORMAT_PROPERTIES`, `getNoFallbackControl`, TTL, and reload policy for unnamed modules.
- [Oracle Java SE 26 — `PropertyResourceBundle`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/PropertyResourceBundle.html): UTF-8/ISO-8859-1 reading behavior and strict charset property.
- [Oracle Java SE 26 — `MessageFormat`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/MessageFormat.html): patterns, apostrophe quoting, locales, and thread safety.
- [Oracle Java SE 26 — `Locale`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): `forLanguageTag` and default locale.
- [Oracle Java SE 26 — `ResourceBundleProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ResourceBundleProvider.html): provider mechanism for JPMS.
- [Oracle Java SE 26 — Internationalization Guide](https://docs.oracle.com/en/java/javase/26/intl/internationalization-guide.pdf): i18n APIs, property resource encoding, classpath, and modules.

**Conclusion:** In a modern Java classpath application, `ResourceBundle` works reliably when **base names, locales, file paths, encoding, and the runtime classpath are managed explicitly**. Write tests for locale/key fallback, package resources inside real JARs, and use `MessageFormat` when parameters are present. When moving to named modules, review module-specific APIs rather than bringing classpath `Control` code over unchanged.
