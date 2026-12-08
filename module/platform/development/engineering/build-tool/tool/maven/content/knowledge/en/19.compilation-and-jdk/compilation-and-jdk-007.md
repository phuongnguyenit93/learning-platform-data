# Encoding, javac Arguments, and Compilation Warning Policies in Maven

## 1. Why does a Java project need these three configuration groups?

When Maven runs `compile` or `test-compile`, Maven Compiler Plugin invokes the Java compiler (usually the `javac` of the JDK running Maven, or a JDK selected via a toolchain). The compiler must know **how to read source files**, **the language/API version and compiler options**, and **how to handle warnings**.

Three distinct groups of responsibilities:

1. **Encoding**: how bytes in `.java` files and text resources are decoded into characters; UTF-8 is the standard choice so code containing Vietnamese text, international symbols, and special punctuation does not depend on the developer's machine.
2. **`javac` arguments**: `--release`, `-Xlint`, `-parameters`, `-g`, warning limits, and JDK-specific flags. Maven Compiler Plugin provides dedicated parameters as well as `<compilerArgs>` to pass extra options.
3. **Warning policy**: are warnings merely logged, or should a warning fail the pipeline? Should `-Werror` or `failOnWarning` be enabled? Which warnings actually matter to the project?

This is **not a single on/off switch**. A project might use `UTF-8` properly yet pick the wrong Java API; or set `--release 17` accurately yet forget to enable deprecated API warnings; or report `BUILD SUCCESS` even though the compiler detected unsafe generic conversions.

```text
pom.xml + src/main/java + src/test/java + resources
                    |
                    v
       maven-compiler-plugin
          |          |           |
          v          v           v
       encoding    --release    -Xlint / -Werror
       UTF-8          17        showWarnings, failOnWarning
          |          |           |
          +----------+-----------+
                     |
              javac / JDK
                     |
             .class + diagnostics
                     |
             build success/failure
```

**Lesson goal:** after studying this, you will be able to configure Maven Compiler Plugin 3.14.1 for Java 17, verify UTF-8 with a Vietnamese program and resource, intentionally turn warnings into build errors, distinguish `--release` from `-source/-target`, and design a sound warnings policy for CI.

## 2. What does encoding actually determine?

A text file on disk is a sequence of bytes. **Character encoding** determines how bytes are decoded into characters. The same bytes read with UTF-8 versus another encoding can yield garbled characters, such as accented words like "Tiếng Việt", "Hà Nội", "café", or Japanese characters.

In a Maven project, distinguish at least four layers:

| Layer | Example | Controlled by? |
| --- | --- | --- |
| Java source files | `src/main/java/.../Greeting.java` containing `"Xin chào"` | Editor saving the file; `javac -encoding` when reading |
| Text resources | `src/main/resources/motto.txt` | How the file is saved, Maven Resources Plugin when filtering, how the app reads it |
| Reports/documentation | Javadoc, generated reports | Relevant reporting/Javadoc plugins and the encoding they support |
| Console/runtime I/O | `System.out`, external files, HTTP payloads | JVM, terminal, and the actual read/write APIs |

Thus, setting `<project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>` provides a solid foundation, **but does not determine the encoding of every I/O stream at runtime**. For example:

- Code reading a `.txt` file with `Files.readString(path, StandardCharsets.UTF_8)` uses UTF-8 explicitly, independent of compiler settings.
- Using an API with a default charset or running a console with a different encoding can display garbled output even when the source compiled properly.
- `Properties.load(InputStream)` follows its own encoding rules, unlike plain UTF-8 text reading; for `.properties` containing international characters, choose the appropriate API/format.
- Binary files like images, fonts, or ZIP archives should never undergo "character filtering" simply because the resources plugin is configured for UTF-8.

## 3. Setting UTF-8 in the POM: a single unified configuration source

The common practice is declaring it in `<properties>` of `pom.xml`:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>
```

This is a **POM fragment**, not a standalone POM file.

- `project.build.sourceEncoding`: property commonly used by Maven Compiler Plugin and other plugins to select the encoding for source code or text resources.
- `project.reporting.outputEncoding`: conventional value for reporting plugins that honor that property; **not a `javac` flag**.
- `maven.compiler.release`: sets the Java Platform compilation target, unrelated to how UTF-8 bytes are decoded.

With Maven Compiler Plugin 3.14.1, the `<encoding>` parameter defaults to `${project.build.sourceEncoding}`. For easy inspection when reading the POM, you can write it explicitly:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <encoding>${project.build.sourceEncoding}</encoding>
        <release>${maven.compiler.release}</release>
    </configuration>
</plugin>
```

This is a **plugin snippet placed inside `<build><plugins>`**. When executing the corresponding compiler goal, Maven maps `encoding` to `javac -encoding UTF-8`.

**Must match the editor:** actually save `.java` files in UTF-8, ideally without a UTF-8 BOM if compiler tools reject BOM bytes at the start of a source file. Simply writing the UTF-8 property in the POM does not "convert" files already saved in another encoding. If legacy sources were saved in Windows-1252 or a proprietary encoding, **convert the bytes properly** instead of just changing one line of XML.

### 3.1. Does Java 18+ handle UTF-8 automatically everywhere?

Modern JDKs (from JDK 18 onward, per JEP 400) use UTF-8 as the default charset for many APIs by design. However:

- JDK 17 can still depend on the environment's default charset.
- Not every tool, terminal, or library handles encoding identically.
- Maven still needs explicit configuration for reproducible builds across OSes, JDKs, and runners.
- Passing `-Dfile.encoding=UTF-8` to the JVM is not a universal substitute for defining encodings on sources, resources, and I/O APIs.

Therefore, **still declare encoding in the POM and pass UTF-8 explicitly whenever the program reads or writes text files expecting that encoding**.

## 4. Source encoding and Resources Plugin: one value, two distinct roles

Maven Compiler Plugin reads `.java`. Maven Resources Plugin processes resources in `src/main/resources` or `src/test/resources`.

With Resources Plugin 3.3.1, the `encoding` parameter typically defaults to `${project.build.sourceEncoding}`, which is useful when **filtering** text content (replacing placeholders in resources).

Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <encoding>${project.build.sourceEncoding}</encoding>
    </configuration>
</plugin>
```

When a resource is **copied without filtering**, the plugin normally preserves raw bytes; that differs from reading and re-encoding text. When filtering is enabled, `encoding` affects how the plugin reads and writes text content.

Do not enable filtering indiscriminately on all file types. For instance, PNG and ZIP files are not text to substitute placeholders into. If using `.properties` with Vietnamese characters and filtering, verify `propertiesEncoding` and how the application loads `.properties`: `Properties.load(InputStream)` assumes ISO-8859-1, whereas `Properties.load(Reader)` uses the charset of the `Reader` you supply.

**Rule:** Java sources, filtered resources, and runtime file I/O are separate surfaces; consistent UTF-8 at every surface is what prevents encoding bugs.

## 5. Selecting the Java release: why use --release 17?

In Maven Compiler Plugin 3.14.1, the common setting for a Java 17 project is:

```xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
```

The corresponding `javac` option is **`--release 17`**.

Compared with the two older options:

| Setting | Meaning |
| --- | --- |
| `--release 17` | Compiles for Java 17, covering language rules, class-file target, and Java Platform APIs allowed in release 17 |
| `-source 17` | Selects Java 17 syntax rules |
| `-target 17` | Selects class file format for Java 17 |
| `-source 17 -target 17` | Does not automatically prevent referencing Java Platform APIs added in newer JDKs |
| `-encoding UTF-8` | Tells `javac` how to decode source file bytes; does not pick a Java release |

For Java 17 code running on Java 17, `--release 17` is usually the clearer choice. **Do not set conflicting `--release` and `-source/-target` values**; `javac` can reject those combinations.

An important reminder: `--release 17` **does not change the JDK running Maven**. If Maven runs on a JDK too old to support release 17, the compiler reports that the release is unsupported. If the runtime only has Java 11, Java 17 class files will not run there either.

Check in the terminal:

```bash
mvn -version
java -version
javac -version
```

Maven normally uses the compiler of the JDK running Maven, though when a project uses Maven Toolchains or another compiler configuration, the compiler JDK may differ from `mvn -version`'s runtime. In that case, verify the actual selected toolchain rather than relying solely on `JAVA_HOME`.

## 6. Passing javac arguments through Maven Compiler Plugin

Maven Compiler Plugin provides **dedicated parameters** such as `encoding`, `release`, `parameters`, `showWarnings`, `showDeprecation`, and `failOnWarning`. For other compiler flags, use `<compilerArgs>`.

Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <release>17</release>
        <encoding>UTF-8</encoding>
        <parameters>true</parameters>
        <showWarnings>true</showWarnings>
        <showDeprecation>true</showDeprecation>
        <compilerArgs>
            <arg>-Xlint:deprecation,unchecked,rawtypes</arg>
            <arg>-Xmaxwarns</arg>
            <arg>100</arg>
        </compilerArgs>
    </configuration>
</plugin>
```

The `<compilerArgs>` element holds a **list of arguments** passed to the compiler. In the example:

- `-Xlint:deprecation,unchecked,rawtypes` is **one argument**, enabling `javac`'s deprecation, unchecked, and raw types checks.
- `-Xmaxwarns` and `100` are **two separate arguments**, capping how many warning diagnostics the compiler prints.
- `<parameters>true</parameters>` is the plugin parameter instructing the compiler to retain real parameter names in bytecode; it corresponds to `javac`'s `-parameters` flag.
- `<showWarnings>true</showWarnings>` allows warnings to be displayed instead of suppressing them.
- `<showDeprecation>true</showDeprecation>` reports locations where deprecated APIs are used.

Do not declare both `<parameters>true</parameters>` **and** `<arg>-parameters</arg>`: both serve the same purpose. Prefer named plugin parameters whenever the plugin supports them; reserve `compilerArgs` for flags without dedicated parameters or needing special options.

### 6.1. compilerArgs vs. compilerArgument

`<compilerArgs>` is an argument list, convenient for options requiring multiple tokens. `<compilerArgument>` is a single string parameter that is error-prone with spaces; use the list form for clarity.

Example with two tokens:

```xml
<compilerArgs>
    <arg>-Xmaxwarns</arg>
    <arg>100</arg>
</compilerArgs>
```

Do not write `<arg>-Xmaxwarns 100</arg>` assuming every compiler/JDK splits that string into two arguments. When a compiler flag takes a separate value, declaring two `<arg>` entries is much safer.

### 6.2. Caution with JDK-specific options

`-Xlint` and `javac` flags depend on the actual compiler. Some options change across JDKs or differ in non-`javac` compilers.

For example:

- `--add-exports` relates to the Java module system and has restrictions when combined with `--release`; do not add it casually.
- `-J-Xmx...` configures the compiler JVM **when the compiler is forked**; in Maven Compiler Plugin, `-J` flags are forwarded appropriately only when `<fork>true</fork>`.
- `-Akey=value` targets annotation processors, unlike `-Dkey=value` properties passed to Maven.
- `-Xlint:all` can enable extra warnings previously unseen in the codebase; test on the real JDK/CI before turning on `-Werror`.

Check `javac --help` and `javac -X`, and consult documentation for the exact JDK selected by your project.

## 7. What are compiler warnings?

Warnings are not always syntax errors. For instance, the compiler may warn about:

- **deprecation**: code calling an API marked as deprecated.
- **unchecked**: generic operations the compiler cannot prove type-safe at compile time.
- **rawtypes**: using a generic type without type arguments, such as `List` instead of `List<String>`.
- **serial**: certain serializable classes missing `serialVersionUID` or having serialization issues.
- **fallthrough**: a switch branch potentially falling through to the next case.
- **removal**: an API marked for future removal.
- **processing**: annotation processing issues, depending on JDK and configuration.

A warning might simply call for review, yet it can also signal runtime error risks or library upgrade friction.

Example of an **intentionally poor** raw type declaration:

```java
// Warning illustration snippet, DO NOT place in the clean project in Section 9:
java.util.List names = new java.util.ArrayList();
names.add("Hà Nội");
java.util.List<String> checked = names;
```

This illustrative snippet lacks method/class context and is not a standalone Java file. With `-Xlint:rawtypes,unchecked`, `javac` reports raw types and unchecked conversions. The usual fix is declaring generic types from the start:

```java
java.util.List<String> names = new java.util.ArrayList<>();
names.add("Hà Nội");
java.util.List<String> checked = names;
```

Warnings are signals to fix design issues; **do not scatter `@SuppressWarnings("unchecked")` widely** just to keep logs clean. Only suppress when type safety is proven and limit the scope as narrowly as possible.

## 8. Three levels of warning policy

Maven Compiler Plugin 3.14.1 supports these options:

| Policy | Setting / flag | Effect |
| --- | --- | --- |
| Allow compiler to print warnings | `<showWarnings>true</showWarnings>` | Does not hide warnings in compile output |
| Report details on deprecated APIs | `<showDeprecation>true</showDeprecation>` or `-Xlint:deprecation` | Shows where deprecated APIs are used |
| Select lint categories to monitor | `-Xlint:deprecation,unchecked,rawtypes` | Focuses warnings on selected categories |
| Enable broad lint coverage | `-Xlint:all` | Checks more categories; may surface many warnings to resolve |
| Fail the build on warnings | `<failOnWarning>true</failOnWarning>` or user property `maven.compiler.failOnWarning=true` | Enforces strict policy |
| Equivalent `javac` mechanism | `-Werror` | Causes `javac` to fail compilation if any warning occurs |
| Hide warnings (not recommended for fixing issues) | `<showWarnings>false</showWarnings>` or equivalent flag | Reduces output; **does not fix the underlying cause** |

**Distinguish two important switches:**

- **`showWarnings`** decides whether warnings are intentionally suppressed from display.
- **`failOnWarning`** decides whether warnings cause the build to fail.

Enabling `showWarnings=true` alone **does not turn warnings into errors**. Conversely, enabling `failOnWarning=true` while warnings go undetected or silenced does not produce a comprehensive policy either.

In plugin 3.14.1, `failOnWarning` exposes user property `maven.compiler.failOnWarning`, defaulting to `false`. For a POM **not hardcoding** `<failOnWarning>`, you can test strict mode with:

```bash
mvn -Dmaven.compiler.failOnWarning=true clean verify
```

If the POM hardcodes `<failOnWarning>false</failOnWarning>`, **do not assume a CLI user property overrides that XML element**. For deliberate CLI control, reference a POM property or define a Maven profile for strict builds.

### 8.1. -Werror vs. failOnWarning

Adding `<arg>-Werror</arg>` to `<compilerArgs>` tells `javac` to treat warnings as errors. `<failOnWarning>true</failOnWarning>` is a Maven Compiler Plugin-level setting and is often clearer when an organization wants a uniform project rule.

You do not need both mechanisms enabled simultaneously if your goal is simply "fail compilation on warnings"; choose one reviewed approach and verify it on the active compiler.

### 8.2. Which warnings should start in strict mode?

In an established codebase, you can proceed step by step:

1. Enable warning display and relevant `-Xlint` categories.
2. Triage warnings by risk: unchecked casts, APIs deprecated for removal, raw types, annotation processing errors.
3. Fix warnings in new code or in files currently being modified.
4. Once confirmed clean of unresolved warnings, enable `failOnWarning=true` in CI for appropriate modules/goals.
5. When upgrading the JDK or plugin, review new warning categories instead of silently disabling all of them.

A strict policy requires ownership and a remediation workflow; a lower warning count should not automatically be equated with better code.

## 9. Runnable Java 17 project: verifying UTF-8, -parameters, and warnings

We will create a small Maven project containing **Java code with Vietnamese text**, a **UTF-8 resource**, and **JUnit Jupiter tests**. The initial configuration **intentionally produces zero warnings**, so it builds cleanly even in strict mode.

### 9.1. Directory structure

```text
encoding-javac-lab/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/dev/learn/
    │   │   ├── Greeting.java
    │   │   └── App.java
    │   └── resources/
    │       └── motto.txt
    └── test/
        └── java/dev/learn/
            └── GreetingTest.java
```

Create the exact directories and filenames above. When saving `.java`, `pom.xml`, and `motto.txt` in your editor, select **UTF-8**. On Windows, avoid pasting text through tools that silently re-encode characters.

### 9.2. Complete pom.xml

Create `encoding-javac-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learn</groupId>
    <artifactId>encoding-javac-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
            </resource>
        </resources>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <encoding>${project.build.sourceEncoding}</encoding>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
                <configuration>
                    <release>${maven.compiler.release}</release>
                    <encoding>${project.build.sourceEncoding}</encoding>
                    <parameters>true</parameters>
                    <showWarnings>true</showWarnings>
                    <showDeprecation>true</showDeprecation>
                    <compilerArgs>
                        <arg>-Xlint:deprecation,unchecked,rawtypes</arg>
                        <arg>-Xmaxwarns</arg>
                        <arg>100</arg>
                    </compilerArgs>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The POM **intentionally omits `<failOnWarning>`**: we will toggle strict policy via the plugin's user property when needed. Passing `-Dmaven.compiler.failOnWarning=true` configures plugin 3.14.1 through its documented property, provided no explicit XML element in the POM or profile overrides it.

Note that the POM declares `resources/filtering=false`: text resources are copied byte-for-byte from `src/main/resources` to `target/classes`; configuring encoding on Resources Plugin becomes active if you later enable filtering for text resources.

### 9.3. Java source with Unicode

Create `src/main/java/dev/learn/Greeting.java`:

```java
package dev.learn;

public final class Greeting {
    private Greeting() {
    }

    public static String greet(String place) {
        if (place == null || place.isBlank()) {
            throw new IllegalArgumentException("Địa điểm không được trống");
        }
        return "Xin chào, " + place.strip() + "!";
    }
}
```

The code contains `"Địa điểm"` and `"Xin chào"`. The file must be saved in UTF-8; the compiler reads it properly thanks to the POM configuration. `greet(String place)` is compiled with its actual parameter name retained because `<parameters>true</parameters>` is enabled.

Create `src/main/java/dev/learn/App.java`:

```java
package dev.learn;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public final class App {
    private App() {
    }

    public static String loadMotto() throws IOException {
        try (InputStream stream =
                     App.class.getResourceAsStream("/motto.txt")) {
            if (stream == null) {
                throw new IOException("Không tìm thấy /motto.txt");
            }
            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(stream, StandardCharsets.UTF_8))) {
                return reader.readLine();
            }
        }
    }

    public static void main(String[] args) throws IOException {
        System.out.println(Greeting.greet(" Hà Nội "));
        System.out.println(loadMotto());
    }
}
```

Key point: `InputStreamReader(stream, StandardCharsets.UTF_8)` sets the encoding **at runtime** for the resource file. Simply declaring encoding in the POM while reading text in code with another charset can still produce garbled characters.

### 9.4. UTF-8 resource file

Create `src/main/resources/motto.txt` containing **exactly one line**:

```text
Café ở Hà Nội — 東京.
```

Save the file in UTF-8. When Maven processes resources, it appears at `target/classes/motto.txt`. This lab disables filtering, so no placeholders are substituted.

This line includes Vietnamese, the `é` character, an em dash, and Japanese characters, making encoding errors easy to spot. If an editor saves the file in another charset, `App.loadMotto()` or the test in the next section will fail to return the expected string.

### 9.5. Unit tests verifying both content and compiler flags

Create `src/test/java/dev/learn/GreetingTest.java`:

```java
package dev.learn;

import java.lang.reflect.Method;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GreetingTest {
    @Test
    void greetsUnicodeName() {
        assertEquals("Xin chào, Hà Nội!",
                Greeting.greet(" Hà Nội "));
    }

    @Test
    void readsUtf8Resource() throws Exception {
        assertEquals("Café ở Hà Nội — 東京.",
                App.loadMotto());
    }

    @Test
    void retainsParameterNameForReflection() throws Exception {
        Method method = Greeting.class.getMethod(
                "greet", String.class);
        assertTrue(method.getParameters()[0].isNamePresent());
        assertEquals("place",
                method.getParameters()[0].getName());
    }

    @Test
    void rejectsBlankPlace() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeting.greet("  "));
    }
}
```

**There are 4 tests** in this class:

1. Verifies UTF-8 source handling with `"Hà Nội"`.
2. Verifies UTF-8 resource reading at runtime.
3. Verifies parameter name `place` is retained in bytecode via `-parameters`.
4. Verifies Java input validation.

The third test proves that the compiler flag **actually took effect**, rather than merely sitting as XML in the POM.

### 9.6. Run the build and program

In the `encoding-javac-lab` directory:

```bash
mvn -version
mvn clean verify
java -cp target/classes dev.learn.App
```

Prerequisites: compatible JDK 17+, and Maven able to resolve the pinned plugins and JUnit. `mvn clean verify` compiles main sources, processes resources, compiles tests, runs **4 JUnit tests**, and packages the main JAR.

Upon success, notable files include:

```text
target/classes/dev/learn/Greeting.class
target/classes/dev/learn/App.class
target/classes/motto.txt
target/test-classes/dev/learn/GreetingTest.class
target/surefire-reports/
target/encoding-javac-lab-1.0.0-SNAPSHOT.jar
```

On a terminal configured for UTF-8 display, stdout **produced by the Java program** is:

```text
Xin chào, Hà Nội!
Café ở Hà Nội — 東京.
```

Unlike apps needing external runtime JARs, this app only uses the JDK and resources in `target/classes`, so `java -cp target/classes` suffices to launch `App`. Do not run `java -jar target/encoding-javac-lab-1.0.0-SNAPSHOT.jar` in this lesson expecting it to execute automatically: the POM does not declare `Main-Class` in the manifest.

**Observation caveat:** if all tests pass while an older Windows console displays garbled glyphs, check the terminal/console encoding. That does not indicate wrong source encoding, since the tests already verified Unicode strings inside the JVM.

## 10. Testing a deprecated warning and enabling strict mode

This section is **a separate experiment performed after the baseline example builds cleanly**. We intentionally introduce a deprecated API and a caller to observe the warning. Do not leave these two files in the clean project outside the experiment.

### 10.1. Add a legacy API

Create `src/main/java/dev/learn/LegacyMethods.java`:

```java
package dev.learn;

public final class LegacyMethods {
    private LegacyMethods() {
    }

    @Deprecated(since = "1.0", forRemoval = false)
    public static String oldGreeting() {
        return "Lời chào cũ";
    }
}
```

### 10.2. Another class calling the deprecated API

Create `src/main/java/dev/learn/WarningDemo.java`:

```java
package dev.learn;

public final class WarningDemo {
    private WarningDemo() {
    }

    public static String message() {
        return LegacyMethods.oldGreeting();
    }
}
```

This code is **syntactically valid**, yet calls an API annotated with `@Deprecated` from another class. With `showDeprecation=true` and `-Xlint:deprecation` in the POM, the compiler emits a warning on the `oldGreeting()` call. Exact warning wording and line numbers depend on the JDK version.

### 10.3. Level 1: warnings are only displayed

Run again:

```bash
mvn clean verify
```

In this example, the deprecation warning is printed, yet because `failOnWarning` is off, the build still finishes with **`BUILD SUCCESS`** provided there are no compilation errors or test failures. This is the **"warn for developer review"** policy.

Do not interpret this success as "zero problems": the warning signals that code calls an API flagged for replacement.

### 10.4. Level 2: warnings fail the build

Run:

```bash
mvn -Dmaven.compiler.failOnWarning=true clean verify
```

In Maven Compiler Plugin 3.14.1, user property `maven.compiler.failOnWarning` fails compilation when warnings occur. With `WarningDemo` calling a deprecated API and `javac` emitting a warning, compilation **fails by policy**; do not misread this as a Java syntax error.

Explicitly in the POM, if a team wants strict mode permanently active:

```xml
<configuration>
    <showWarnings>true</showWarnings>
    <failOnWarning>true</failOnWarning>
    <compilerArgs>
        <arg>-Xlint:deprecation,unchecked,rawtypes</arg>
    </compilerArgs>
</configuration>
```

This is a **Maven Compiler Plugin configuration snippet**, not a standalone POM. If applied, place it in `build/plugins/plugin/configuration` or an appropriate execution/profile and review its impact on both `compile` and `testCompile`.

At the `javac` level, another option is adding `<arg>-Werror</arg>` to `compilerArgs`. However, **there is no need to enable both strict mechanisms at once**; pick one official policy, read the logs, and verify on supported JDKs.

### 10.5. Fix the root cause and re-verify

In `WarningDemo`, replace the deprecated call with the current API:

```java
package dev.learn;

public final class WarningDemo {
    private WarningDemo() {
    }

    public static String message() {
        return Greeting.greet("Hà Nội");
    }
}
```

After fixing:

```bash
mvn -Dmaven.compiler.failOnWarning=true clean verify
```

With no remaining warnings in the project or environment, the build passes under strict mode. Retain logs or CI results for verification.

**Do not use `@SuppressWarnings("deprecation")` solely to pass the build while the legacy API still poses risk.** If calling a legacy API is genuinely unavoidable, document the reason and narrow the suppression to the exact statement after review.

## 11. Using direct javac commands to understand what Maven configures

Maven Compiler Plugin maps many parameters to `javac`. You do not run `javac` manually in normal Maven workflows, but knowing equivalent commands helps with diagnostics.

For example, in Bash/zsh, after creating a separate output folder, you can compile **a single dependency-free Java class**:

```bash
mkdir -p target/manual-classes
javac -encoding UTF-8 --release 17 -parameters \
  -Xlint:deprecation,unchecked,rawtypes \
  -d target/manual-classes src/main/java/dev/learn/Greeting.java
```

This command only compiles `Greeting.java`, without running JUnit or copying resources. It applies `-encoding`, `--release`, `-parameters`, and `-Xlint` directly at the `javac` layer. Do not mix manual compile outputs with Maven outputs when reporting CI status.

In Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force target/manual-classes | Out-Null
javac -encoding UTF-8 --release 17 -parameters "-Xlint:deprecation,unchecked,rawtypes" -d target/manual-classes src/main/java/dev/learn/Greeting.java
```

Outputs from the manual command go to `target/manual-classes`, separate from Maven's main output. Running `mvn clean` deletes `target/`, clearing build artifacts as intended.

### 11.1. Why do javac and Maven sometimes report different warnings?

Common reasons:

- Manual `javac` compiles one file, whereas Maven compiles the whole project and test sources.
- Maven supplies a dependency classpath and annotation processors differing from manual commands.
- Maven may use a different JDK/compiler via toolchains or plugin settings.
- The POM may have profiles or parent POMs adding compiler arguments and encoding.
- Incremental builds skip recompiling unchanged files; `mvn clean compile` provides a complete picture.
- Another plugin may emit warnings that are not `javac` warnings.

Therefore, when comparing, align **source files, JDK version, classpath, compiler arguments, and executed phase**, rather than just looking at `mvn compile`.

## 12. Configuration for both compile and testCompile

Maven Compiler Plugin has two main goals:

- **`compiler:compile`**: compiles `src/main/java`.
- **`compiler:testCompile`**: compiles `src/test/java`.

When `<configuration>` is placed at the plugin level as in the lab POM, matching parameters generally apply to both goals. Thus, test code also compiles with Java 17, UTF-8, and the configured warnings policy.

This is desirable in most projects: test code should not silently use newer Java syntax unsupported by the CI JDK simply because `testCompile` was overlooked.

However, complex builds may need separate settings:

- Main code uses `--release 17`, while test code uses another compatible release per company policy.
- Main compilation enables annotation processing, while test compilation does not.
- A large module is still cleaning up warnings in tests while main compilation already enforces strict mode.

In those cases, inspect `compiler:testCompile`-specific parameters (such as `testRelease` when supported by the plugin version) or configure **specific executions** using the default lifecycle execution IDs `default-compile`/`default-testCompile`. Verify how Maven merges plugin-level and execution-level configurations so you do not accidentally duplicate compiler args.

**Do not assume every compiler parameter shares the same name in `compile` and `testCompile`.** Check the goal documentation or run:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=testCompile -Ddetail
```

## 13. How should you choose a CI warnings policy?

A sound policy consists of **well-defined, verified tiers**, not just a `-Werror` flag copied from another repository.

### 13.1. Learning/development tier

- Always define UTF-8 and Java release explicitly.
- Enable `showWarnings=true`.
- Pick high-value lint categories: `deprecation`, `unchecked`, `rawtypes`.
- Surface warnings for developers without failing builds while technical debt is being cleared.

With the sample POM, this is the behavior of `mvn clean verify` without `failOnWarning=true`.

### 13.2. Strict CI tier

- Use pinned JDK and plugin versions.
- Enable `maven.compiler.failOnWarning=true` or controlled `-Werror`.
- Never skip tests just to keep builds warning-free.
- When JDK/plugin updates introduce new lint checks, review their cause and update policy intentionally.
- During a transition, enforce strict mode on clean modules first while planning coverage for the rest.

Illustrative CI command:

```bash
mvn -B -ntp -Dmaven.compiler.failOnWarning=true clean verify
```

This is a CLI policy for Compiler Plugin. It **does not turn warnings from other plugins** (test runners, resources, Checkstyle, dependency analyzer, linters) into compilation errors. If CI must enforce those layers too, configure dedicated tools/goals and quality thresholds.

### 13.3. Defining strict mode as a Maven profile

If an organization wants a repeatable named option, add the following **optional** profile to `pom.xml` at the same level as `build` (not included in the runnable POM in Section 9):

```xml
<profiles>
    <profile>
        <id>strict-compiler</id>
        <build>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <configuration>
                        <showWarnings>true</showWarnings>
                        <failOnWarning>true</failOnWarning>
                    </configuration>
                </plugin>
            </plugins>
        </build>
    </profile>
</profiles>
```

This snippet is **not a standalone POM**. When added to the sample POM and activated, Maven merges plugin configuration per model rules. Run:

```bash
mvn -Pstrict-compiler clean verify
```

This keeps policy explicit in source control rather than relying on remembering CLI flags on every machine. In a parent POM, you can centralize plugin versions and policy and let consuming modules activate it appropriately.

## 14. Annotation processors, compiler options, and advanced caveats

Many projects use annotation processing (e.g., generating code or metadata). These tools introduce extra inputs and warnings into compilation.

Distinctions to keep clear:

- Having an annotation library in `dependencies` does not automatically mean the annotation processor is properly configured.
- `-Akey=value` passes options to supporting processors; it is not a Maven property and has no effect if the processor ignores it.
- Processors may generate sources under `target/generated-sources/annotations`; if generated files use a different encoding or JDK API, verify the toolchain and processor.
- Different JDK and Maven Compiler Plugin versions can alter default processor discovery or how processing is triggered.
- Even when using `--release 17`, annotation processors normally execute on the actual compiler JDK; do not confuse the processor runtime with the target output version.

For such issues, consult documentation for the **exact Maven Compiler Plugin and JDK versions in use**. Do not copy annotation-processing flags from JDK 23+ onto JDK 17 assuming compatibility.

### 14.1. When is forking the compiler needed?

Maven Compiler Plugin usually uses the JDK's in-process compiler API. `<fork>true</fork>` spawns the compiler in a separate process, enabling `<executable>` paths or `-J` JVM flags.

**Illustrative-only** example (no need to add to the lab POM):

```xml
<configuration>
    <fork>true</fork>
    <executable>/opt/jdks/jdk-17/bin/javac</executable>
    <compilerArgs>
        <arg>-Xlint:deprecation</arg>
    </compilerArgs>
</configuration>
```

`/opt/jdks/jdk-17/bin/javac` **does not exist on every machine**. Avoid hardcoding it in a shared POM unless environments are standardized. Maven Toolchains is usually better for consistent JDK selection across developers and CI.

JVM flags like `-J-Xmx...` only apply when compiler forking is enabled and supported; do not use them as a replacement for `MAVEN_OPTS` or runtime application memory settings.

## 15. `javac` warnings vs. debug information

Several flags are frequently grouped together despite having different functions:

| Option | Meaning | Do not confuse with |
| --- | --- | --- |
| `-Xlint:deprecation` | Detailed warnings for deprecated API usage | Turning all warnings into errors |
| `-Xlint:unchecked` | Checks unchecked generic operations | Comprehensive static analysis |
| `-Xlint:rawtypes` | Detects raw generic types | Mandatory syntax errors |
| `-Werror` | Fails compilation if warnings occur | Automatically fixing warning-causing code |
| `-parameters` | Stores method/constructor parameter names for reflection | `-g` debug symbols |
| `-g` | Emits debug info (per sub-options) | Retaining all parameter names for reflection |
| `-encoding UTF-8` | How source files are read | How `System.out` prints in every terminal |
| `--release 17` | Java language/API/class-file target | Changing JVM runtime or downloading a JDK |
| `-Xmaxwarns 100` | Caps number of printed warnings | Resolving hidden warnings |
| `-Xlint:all` | Enables a broad set of lint checks on the active compiler | Catching every code quality issue |

Compiler warnings can fail a build, yet **not every code smell produces a compiler warning**. Teams may also need Checkstyle, SpotBugs, Error Prone, or similar tools with project-specific policies. Avoid claiming `-Werror` catches all logic bugs or security vulnerabilities.

## 16. Debugging encoding: from source bytes to console

When encountering garbled Vietnamese characters, first pinpoint **where the corruption happens**:

### 16.1. Java source fails to compile

For example, the compiler reports illegal or unmappable characters while reading `.java`. Check:

1. Which encoding did the editor actually save the file in?
2. Does the POM set `project.build.sourceEncoding=UTF-8`?
3. Does Maven Compiler Plugin receive `encoding=UTF-8`?
4. Does the file contain a BOM or invalid bytes for the compiler/encoding?
5. Have you tried `mvn clean compile` to force full recompilation?

If the source was saved in a different encoding, convert it reliably and re-save as UTF-8 instead of hastily changing the whole project's POM back to a legacy encoding.

### 16.2. Source compiles, yet resource reads wrongly

If `Greeting.greet("Hà Nội")` passes while `App.loadMotto()` fails:

- Inspect the raw bytes of `src/main/resources/motto.txt`.
- Check whether `target/classes/motto.txt` exists.
- Check whether resources are copied verbatim or filtered.
- Check whether the app reads using UTF-8 or a default/ISO-8859-1 charset.
- For `.properties`, check the exact loading API rather than assuming `.txt` rules apply.

Do not tweak `javac -encoding` when the real bug lies in how the application loads resources.

### 16.3. Tests pass, yet console displays garbled text

If all Unicode assertions PASS while the terminal prints broken glyphs:

- Check whether the terminal supports Unicode and has the required fonts.
- On Windows, check console/terminal encoding settings and active code pages.
- If output is redirected to files/logs, verify the encoding used by the logging system or file viewer.
- Do not change valid source/encoding settings just because one specific console cannot render Japanese characters.

Base conclusions on **Unicode string assertions/tests** and **actual output bytes** when needed, rather than solely on a terminal screenshot.

## 17. Debugging javac arguments and warnings

Useful diagnostic commands:

```bash
mvn -version
mvn help:effective-pom
mvn help:active-profiles
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin -Dgoal=compile -Ddetail
mvn -X clean compile
```

How to read them:

- `mvn -version`: active JDK and Maven version.
- `help:effective-pom`: merged config across parent, profiles, `pluginManagement`, and current POM.
- `help:active-profiles`: which profiles are actually active in the build.
- `help:describe`: goal parameters, types, and user properties.
- `mvn -X clean compile`: detailed debug log confirming configuration and compiler mode; do not share publicly if it contains internal paths, environment variables, or sensitive data.

**Why run `clean` when debugging warnings?** Incremental builds can skip recompiling unchanged files, hiding existing warnings on subsequent runs. `clean compile` checks deliberately, whereas wiping Maven's `~/.m2/repository` cache should never be used to "force warnings to reappear."

### Quick error reference table

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| `error: unmappable character for encoding ...` | Source file saved in an encoding different from compiler setting | Convert file to UTF-8, align POM and editor |
| `release version 17 not supported` | Compiler JDK is too old | Select a JDK supporting release 17, check toolchains |
| `invalid flag: -Xlint:...` | Flag incompatible with compiler/JDK or wrong tokenization | Check `javac` docs, fix `compilerArgs` |
| `invalid target release` | Compiler does not support requested target | Check JDK and `--release` |
| Garbled Vietnamese text in resources | Resource encoding or runtime `Reader` mismatch | Check resources plugin, file bytes, `StandardCharsets.UTF_8` |
| Tests PASS, yet console garbles text | Terminal/console encoding or font issue | Fix terminal settings; do not break source encoding |
| `@Deprecated` emits no warning | Lint flag not enabled, file not recompiled, or warning suppressed | Enable `-Xlint:deprecation`, run `mvn clean compile` |
| Warnings printed, yet `BUILD SUCCESS` | No strict policy active | Consider `failOnWarning=true` |
| Enabling `-Werror` breaks build on newer JDK | New lint checks or dependency/JDK changes | Triage and fix warnings, pin toolchain |
| `-Dmaven.compiler.failOnWarning=true` behaves unexpectedly | POM/profile sets explicit XML or different goal | Check effective POM, user property, and plugin goal |
| `-parameters` missing in reflection | Config did not apply to actual execution or stale classes | `mvn clean verify`, inspect class and compiler options |
| Warnings differ between main and test | Separate executions/configurations or different sources | Compare `compile` vs. `testCompile`, check effective POM |
| Test warnings "vanish" when skipping | Skip flags may bypass compiling or running tests | Never use skip flags as QA; verify which goals run |
| Legacy project has hundreds of raw/unchecked warnings | Technical debt, legacy APIs, or missing generics | Plan remediation; suppress narrowly only when proven safe |
| `BUILD SUCCESS` despite logic bugs | Compiler is not a full static analyzer | Add tests and appropriate quality tools |

## 18. Checklist before adding compiler configuration to CI

Clear review criteria:

1. `.java` files, POMs, and text resources are saved in the chosen encoding, normally UTF-8.
2. POM declares `project.build.sourceEncoding=UTF-8` and text-handling plugins are configured consistently.
3. Java release is pinned via `--release` or `maven.compiler.release`.
4. The actual compiler JDK supports the release; toolchains and runners are managed explicitly.
5. Maven Compiler Plugin version is pinned, and `compilerArgs` only contains flags supported by the target JDK.
6. Dedicated plugin parameters are not duplicated unnecessarily in `compilerArgs`.
7. `showWarnings`, `showDeprecation`, `-Xlint`, and `failOnWarning` policies are understood and consistent.
8. Clean build `mvn clean verify` runs all tests without silent skipping.
9. When strict mode is enabled, warnings are genuinely fixed or explicitly reviewed—not merely hidden in logs.
10. UTF-8 verification covers both Java sources and resource bytes via runtime `Reader`s.
11. Outputs are verified in real environments, distinguishing console display issues from compiler errors.
12. After upgrading JDK or Compiler Plugin, CI reruns QA and reviews any newly introduced diagnostics.

For multi-module projects, shared policy can reside in the parent POM's `pluginManagement`, ensuring required modules pick up the configuration. Still verify the **module's effective POM**, because declaring a plugin inside `pluginManagement` alone does not create arbitrary executions for all projects.

## 19. Self-check exercises

1. Why doesn't `project.build.sourceEncoding=UTF-8` fix a Java file previously saved by an editor in the wrong encoding? How would you inspect its bytes and re-encode it?
2. Compare `project.build.sourceEncoding` and `project.reporting.outputEncoding`. Which one is actually passed to `javac`?
3. Run `mvn clean verify` in the lab project, confirm **4 tests** pass, and run `java -cp target/classes dev.learn.App`; record the exact two lines of stdout.
4. Why does `GreetingTest.retainsParameterNameForReflection` require the compiler flag corresponding to `-parameters`?
5. Remove `<parameters>true</parameters>` from the POM, run `mvn clean test`, and explain why the reflection test fails. Restore the setting afterward.
6. Distinguish `--release 17` from `-source 17 -target 17` when compiling on a newer JDK for a Java 17 runtime.
7. In `compilerArgs`, why should `-Xmaxwarns` and `100` be two separate `<arg>` elements? Which option enables deprecation warnings?
8. Add `LegacyMethods` and `WarningDemo` per Section 10. Compare `mvn clean verify` with `mvn -Dmaven.compiler.failOnWarning=true clean verify`. Why does the strict build fail even though the Java code is syntactically valid?
9. If a codebase emits 300 warnings, does `-Xmaxwarns 100` "fix" the remaining 200 warnings? Outline how to manage that technical debt.
10. A developer puts `@SuppressWarnings("unchecked")` on an entire package to pass a strict build. What evidence would you require before approving?
11. If `mvn compile` passes on a laptop but fails with `release version 17 not supported` in CI, list the commands and settings you would compare.
12. Why can't `-Dfile.encoding=UTF-8` replace all `encoding` configurations across sources, resources, and runtime I/O?
13. A build uses `-Werror` while the Checkstyle Plugin emits a warning. Does Maven Compiler Plugin turn other plugins' warnings into errors? What additional configuration is needed?
14. When Compiler Plugin is configured in a parent POM, how do you verify the final options applied to a child module for both `compile` and `testCompile`?
15. When a terminal fails to render Japanese characters yet `GreetingTest.readsUtf8Resource` passes, which layer would you inspect first?

## 20. Summary

**Encoding, `javac` arguments, and warning policies are three related concerns that must be managed separately.**

- **UTF-8** in the POM lets Maven Compiler Plugin read Java sources consistently; resources and runtime I/O still require proper charsets at their own layers.
- **`--release 17`** specifies the target Java Platform version; it does not install or switch the machine's JDK.
- **`compilerArgs`** passes specialized options to `javac`; avoid duplicating parameters already supported natively by the plugin.
- **`-Xlint`** enables targeted warning categories; **`showWarnings`** controls visibility; **`failOnWarning` or `-Werror`** can fail the build on warnings.
- **Strict CI** only pays off with pinned JDK/plugin foundations and a real process for resolving warnings.
- **Verify** via `mvn clean verify`, Unicode unit tests, parameter-name reflection, UTF-8 resource reads, and a controlled deprecated-warning experiment.

## 21. Official references

- [Apache Maven Compiler Plugin 3.14.1 — compiler:compile and parameter reference](https://maven.apache.org/plugins-archives/maven-compiler-plugin-3.14.1/compile-mojo.html)
- [Apache Maven Compiler Plugin — Pass Compiler Arguments](https://maven.apache.org/plugins/maven-compiler-plugin/examples/pass-compiler-arguments.html)
- [Apache Maven Compiler Plugin — Setting the --release Option](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven Compiler Plugin — compiler:testCompile](https://maven.apache.org/plugins/maven-compiler-plugin/testCompile-mojo.html)
- [Apache Maven Resources Plugin 3.3.1 — Character Encoding](https://maven.apache.org/plugins-archives/maven-resources-plugin-3.3.1/examples/encoding.html)
- [Apache Maven Resources Plugin — Filtering Properties Files](https://maven.apache.org/plugins/maven-resources-plugin/examples/filtering-properties-files.html)
- [Oracle Java 17 — javac Command](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html)
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
