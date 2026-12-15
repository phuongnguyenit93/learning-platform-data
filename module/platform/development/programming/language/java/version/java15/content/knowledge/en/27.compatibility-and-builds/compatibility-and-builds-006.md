# Text Resources, Charsets, and Line Endings in Java 15+ Builds

## 1. Problem and goals

A Java program can compile cleanly on a developer's machine yet run into puzzling failures in CI or when packaged into a JAR:

- `messages.properties` contains Vietnamese text, but reading it produces `ChÃ o` or replacement characters.
- A file-comparison test fails on Windows because of `CRLF` instead of `LF`.
- A resource is found in the IDE, yet `getResourceAsStream(...)` returns `null` when running from the JAR file.
- A JSON/template file changes after Maven or Gradle processes resources.
- Two builds from the same source produce different resource bytes, even though the content looks identical to the eye.
- Java 15 and newer JDKs behave differently regarding **default charset** in APIs that do not specify an encoding.

**Direct topic:** how to coordinate **text resources, charsets, and line endings in a build**, ensuring source code, resources, classpath JARs, and runtime share the same data contract.

After this lesson, you will be able to determine:
1. Which encoding applies to **source code**, which applies to **resource files**, and which is chosen **at runtime when reading**.
2. How to control `javac -encoding UTF-8 --release 15`, Maven, and Gradle without conflating compilation with resource filtering.
3. The differences among LF, CRLF, CR, BOM, final newline, and Unicode normalization.
4. How to control line endings with `.gitattributes`, protecting **byte-exact** fixtures.
5. How to read resources inside a JAR via the classpath, distinguishing the path forms.
6. Why `Properties.load(InputStream)` is not the same as `Properties.load(Reader UTF-8)` or `ResourceBundle`.
7. How to verify with a real Java 15 program that actually compiles, packages into a JAR, and runs.

**Applicable Special Note:** Use only principles and APIs still appropriate for modern Java and build tools. Where behavior differs between Java 15 and newer JDKs, this lesson points it out rather than recommending obsolete workarounds.

## 2. Four encoding/EOL layers of a project

```text
src/main/java/demo/App.java       --[javac -encoding]---> App.class
src/main/resources/demo/a.txt     --[copy/filter]--------> demo/a.txt
                    |                |
               Git checkout     Maven/Gradle processing
                    +----------------+
                             |
                         JAR archive
                             |
                    Class.getResourceAsStream
                             |
                     bytes --> UTF-8 decoder
                             |
                       Java String
```

| Layer | What must be specified | Common failure |
| --- | --- | --- |
| Java source | Encoding of `.java` when read by the compiler | Characters in string literals corrupted or compilation fails |
| Resource source | Bytes, charset, EOL, and BOM of `.txt/.properties/.json` | File is already wrong before the build |
| Build processing | Raw copy vs. filter/expand, charset, include/exclude | Placeholders replaced unintentionally; bytes altered |
| Runtime | Classpath path and charset decoder/`Properties` API | Resource not found or mojibake |

**No single flag fixes all four layers.** `javac -encoding UTF-8` only governs how the compiler reads source code; it **does not convert everything in `src/main/resources` to UTF-8**. And knowing a file is UTF-8 does not tell you whether it uses LF or CRLF.

A pipeline can be completely valid using CRLF resources (for protocols requiring CRLF) or binary resources, provided the contract is defined and tested. The goal is not to force all bytes into one form regardless of context.

## 3. Java source charset: Java 15 and modern JDKs

### 3.1. Compile sources explicitly

```bash
javac --release 15 -encoding UTF-8 -d out src/main/java/demo/BuildTextResourcesDemo.java
```

- `--release 15` requires syntax, public APIs, and bytecode target matching Java 15. It is not merely a display version flag.
- `-encoding UTF-8` instructs the compiler to read `.java` files as UTF-8.
- `-d out` writes class files to the output directory.

If an editor saves source code in a different encoding than the compiler uses, accented source code may fail to compile or produce incorrect string literals. Ensure editors/repos use UTF-8; on CI, always compile with an explicit contract.

### 3.2. Default charset changed in JDK 18 (JEP 400)

- **Java 15 / JDK 17 and earlier:** the default charset in many APIs can depend on OS/locale/code page.
- **JDK 18+ (JEP 400):** UTF-8 is the default charset for Java SE APIs that use the default, with separately documented compatibility mechanisms.
- **Future-proof recommendation:** for files/protocols requiring UTF-8, pass `StandardCharsets.UTF_8` explicitly, especially when software supports multiple JDKs/OSes.

Example:

```java
try (InputStream in = ...;
     Reader reader = new InputStreamReader(in, StandardCharsets.UTF_8)) {
    // Reader turns UTF-8 bytes into Java characters.
}
```

This is **illustrative code inside a method**, requiring a valid stream and `java.io.*`, `java.nio.charset.StandardCharsets` imports.

**Important exception:** `Files.readString(path)` and `Files.writeString(path, text)` have defaulted to **UTF-8 by API specification since Java 11**, not the OS-dependent default charset. Thus you cannot say "every method without a `Charset` parameter depends on the default." It is still good practice to write `Files.readString(path, StandardCharsets.UTF_8)` explicitly when readability demands it.

### 3.3. Character count does not equal byte count

```java
String message = "Cà phê ☕";
byte[] encoded = message.getBytes(StandardCharsets.UTF_8);
int utf16Units = message.length();
int utf8Bytes = encoded.length;
```

This snippet runs inside a method; `String.length()` returns the number of UTF-16 code units, whereas `encoded.length` returns the number of UTF-8 bytes. When enforcing payload/file/protocol limits, use the **actual byte count**, never `String.length()` as a stand-in.

## 4. Line boundaries: LF, CRLF, and CR

| Line ending | Java escape | UTF-8 hex bytes | Example |
| --- | --- | --- | --- |
| LF | `\n` | `0A` | Common in repositories and Unix |
| CRLF | `\r\n` | `0D 0A` | Common in many Windows files and specific protocols |
| CR | `\r` | `0D` | Certain data/fixtures or legacy formats |

A UTF-8 file can even contain all three forms. Two files:

```text
A\nB\n
A\r\nB\r\n
```

may look identical in an editor, yet have different raw bytes, different SHA-256 hashes, and different byte lengths. Especially when data is **digitally signed/hashed**, changing newlines breaks signatures/hashes.

### 4.1. Java recognizes line endings but does not necessarily preserve them

`String.lines()` (since Java 11) splits lines by **LF, CRLF, and CR** and returns line contents **without terminators**. Example:

```java
String mixed = "A\r\nB\nC\r";
System.out.println(mixed.lines().count()); // 3
```

`BufferedReader.readLine()` also reads line content without preserving the terminator. Consequently, two files with different EOLs can yield the exact same list of lines. If you need to verify specific EOLs, inspect the raw bytes or the String before splitting lines.

### 4.2. Normalize in the right order and only when permitted

```java
String canonical = original
        .replace("\r\n", "\n")
        .replace("\r", "\n");
byte[] canonicalBytes = canonical.getBytes(StandardCharsets.UTF_8);
```

This snippet uses a `String original`. **Replace CRLF before CR** to avoid accidentally turning `\r\n` into two `\n` characters. You can choose LF as the canonical EOL for a project's README/config/JSON if the format allows it.

**Do not auto-normalize**:
- Test fixtures meant to prove CRLF is handled correctly.
- Wire protocols that genuinely require CRLF.
- Files being compared by raw hash/signature.
- Data requiring verbatim preservation or byte-for-byte legal/contractual constraints.

If generating files matching OS conventions, `System.lineSeparator()` makes sense; for reproducible artifacts or formats mandating LF, write LF explicitly. You must also decide **whether a file ends with a final newline**: `"A"` and `"A\n"` are two different byte sequences.

## 5. Git `.gitattributes`: EOL policy, not charset policy

Example cross-OS repository configuration:

```gitattributes
* text=auto

*.java       text eol=lf
*.kt         text eol=lf
*.kts        text eol=lf
*.properties text eol=lf
*.xml        text eol=lf
*.md         text eol=lf
*.sh         text eol=lf
*.bat        text eol=crlf
*.cmd        text eol=crlf

*.png        -text
*.jar        -text
test-fixtures/required-crlf.dat -text
```

- `text eol=lf` controls **end-of-line conversion** of tracked text between the Git index and working tree.
- `-text` tells Git **not to convert** EOLs in the file; use it for binaries and fixtures requiring exact bytes.
- `text=auto` lets Git auto-detect text/binary, which is insufficient to guarantee special files remain untouched.
- A user's `core.autocrlf`/`core.eol` still has an effect when no specific rule matches.
- **`.gitattributes` does not transcode files to UTF-8.** Charset is a separate contract.

Inspection commands:

```bash
git check-attr text eol -- src/main/resources/demo/message.txt
git ls-files --eol
git diff --check
```

**Common pitfall:** If a test needs a CRLF file while you set `*.txt text eol=lf`, Git can normalize that file to LF on checkout. Add a specific `-text` exception for the fixture, or construct the test bytes programmatically.

Modifying `.gitattributes` in a repository with existing history needs separate review; `git add --renormalize .` can be used after checking policies, but never run it blindly because it can alter many files or fixtures that must not change.

## 6. Resources and classpath: working in the IDE does not guarantee the JAR works

### 6.1. Common project layout

```text
project/
  src/main/java/demo/BuildTextResourcesDemo.java
  src/main/resources/demo/message.txt
  src/main/resources/demo/labels.properties
```

After building, the JAR must contain the entries:

```text
demo/BuildTextResourcesDemo.class
demo/message.txt
demo/labels.properties
```

Do not use `Path.of("src/main/resources/demo/message.txt")` in production to read a resource. That path only happens to exist when the current working directory is the project root. After deploying a JAR, source files are not necessarily present on the machine.

### 6.2. `Class.getResourceAsStream` and `ClassLoader.getResourceAsStream`

```java
try (InputStream in = BuildTextResourcesDemo.class
        .getResourceAsStream("message.txt")) {
    if (in == null) {
        throw new IOException("Missing classpath resource");
    }
    byte[] raw = in.readAllBytes();
}
```

This snippet sits in a method of a class in package `demo` and requires `java.io.*` imports. Rules:

| API | Path | Resolves to |
| --- | --- | --- |
| `Demo.class.getResourceAsStream("message.txt")` | No leading slash | `demo/message.txt` (relative to package) |
| `Demo.class.getResourceAsStream("/demo/message.txt")` | Leading slash | `demo/message.txt` from classpath root |
| `Demo.class.getClassLoader().getResourceAsStream("demo/message.txt")` | No leading slash | `demo/message.txt` from classloader root |

**Always check for `null`** in case a resource is missing. Never let a resource dropped from the build turn into a confusing `NullPointerException` inside business logic.

Inside a JAR, a resource has a URL such as `jar:file:...!/demo/message.txt` or equivalent. Do not assume `Paths.get(resourceUrl.toURI())` works like an ordinary file; `getResourceAsStream` is suited for reading content regardless of whether the resource lives in a directory or an archive.

### 6.3. Inspecting the real JAR

```bash
jar --list --file demo.jar
java -cp demo.jar demo.BuildTextResourcesDemo
```

The first step checks entry names; the second verifies the classloader actually reads the file. When using Maven/Gradle, test the final JAR rather than only running code from the IDE.

## 7. UTF-8 BOM, strict decoding, and Unicode normalization

### 7.1. UTF-8 BOM is optional

The leading three bytes `EF BB BF` represent a UTF-8 BOM. Many UTF-8 formats **do not require** a BOM, yet some editors/tools add it. Upon decoding, `U+FEFF` can appear at the start of the String and break config key matching.

```java
boolean bom = data.length >= 3
        && (data[0] & 0xFF) == 0xEF
        && (data[1] & 0xFF) == 0xBB
        && (data[2] & 0xFF) == 0xBF;
```

This is a snippet using `byte[] data`. If a format forbids BOM, check the **raw bytes**, fail fast, or strip the exact prefix per contract; do not use `trim()` or `strip()` to silently "fix" data.

### 7.2. Strict decoding instead of replacing errors with ``

```java
String text = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(raw))
        .toString();
```

This code sits in a method with `java.nio.*` and `java.nio.charset.*` imports, a valid `raw` array, and handling for `CharacterCodingException`. It is a good choice for text configs, fixtures, and protocol data requiring correctness. `new String(bytes, UTF_8)` can replace invalid bytes with the replacement character and is therefore not always suitable for validation.

### 7.3. Unicode NFC/NFD differs from EOL

Two Vietnamese strings can look identical while using different precomposed vs. combining Unicode code points, resulting in different UTF-8 bytes. If a business contract requires canonical Unicode, pick a policy and apply:

```java
String canonical = java.text.Normalizer.normalize(
        value, java.text.Normalizer.Form.NFC);
```

This transformation is **distinct from** LF/CRLF normalization. For content requiring signatures/hashes, both parties must apply normalization rules **before** signing; do not alter one side afterward.

## 8. `.properties`: same file extension, three different reading behaviors

This is a classic source of post-build Vietnamese text bugs.

### 8.1. `Properties.load(InputStream)`: ISO-8859-1

`java.util.Properties.load(InputStream)` decodes bytes using **ISO-8859-1 per its Javadoc contract**, even when the JVM default charset is UTF-8. Unicode characters outside Latin-1 require escapes per properties syntax when choosing this overload.

With raw UTF-8:

```properties
message=Chào Việt Nam
```

reading via `load(InputStream)` can produce mojibake. This is neither a Java bug nor an LF issue.

### 8.2. `Properties.load(Reader)`: uses the Reader's charset

```java
Properties props = new Properties();
try (InputStream in = MyClass.class
        .getResourceAsStream("/demo/labels.properties")) {
    if (in == null) {
        throw new IOException("Missing labels.properties");
    }
    try (Reader r = new InputStreamReader(in, StandardCharsets.UTF_8)) {
        props.load(r);
    }
}
```

This is a snippet inside an appropriate method (requiring `java.io.*`, `java.util.*`, `java.nio.charset.StandardCharsets`). The `Reader` decodes UTF-8 so `Properties` receives accurate Unicode text. Of course, you must still respect properties grammar (backslashes, separators, comments, line continuations).

### 8.3. `ResourceBundle` / `PropertyResourceBundle` since Java 9+

With `ResourceBundle.getBundle("demo.labels", Locale.ROOT)`, `demo/labels.properties` is read as **UTF-8 by default** since Java 9, with an **ISO-8859-1 fallback** upon encountering malformed/unmappable UTF-8 per Javadoc.

If strict UTF-8 without fallback is required, `java.util.PropertyResourceBundle.encoding=UTF-8` is a supported system property that must be set **before the class is initialized**; do not expect changing the property at runtime to alter already-initialized behavior.

| API | `.properties` read charset | Accented UTF-8 |
| --- | --- | --- |
| `Properties.load(InputStream)` | ISO-8859-1 | Not directly suitable |
| `Properties.load(Reader UTF-8)` | UTF-8 | Suitable |
| `ResourceBundle`/`PropertyResourceBundle` | UTF-8 default since Java 9+, with fallback | Suitable for valid UTF-8 |

**Do not say** "all Java `.properties` must be Latin-1" or "all Java `.properties` are now automatically UTF-8." Distinguish the API and overload.

## 9. Maven: `sourceEncoding`, `release`, and resource filtering

### 9.1. POM snippet for Java 15

Section inside `<project>` of `pom.xml`:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <maven.compiler.release>15</maven.compiler.release>
</properties>

<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
    </resources>
</build>
```

- `project.build.sourceEncoding` is the standard property for compiler/resources plugins.
- `maven.compiler.release=15` restricts syntax, APIs, and bytecode to Java 15 (when supported by the plugin/JDK).
- `filtering=false` instructs Maven **not to perform text token expansion** on this resource directory.
- **Copying without filtering does not automatically normalize CRLF to LF:** which bytes the source resource has still depends on Git checkout/editor. You need an EOL policy and tests.

### 9.2. Filter only intentional template files

If an interpolated `build-info` file is needed:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
        <resource>
            <directory>src/main/filtered-resources</directory>
            <filtering>true</filtering>
            <includes><include>**/*.properties</include></includes>
        </resource>
    </resources>
</build>
```

This is a **replacement for the `<build>` block above**, not a second `<build>` block in the same POM. Files with placeholders should live in a separate folder; fixtures, images, JSON/templates using similar syntax, and files requiring byte-exact hashes must not be filtered indiscriminately.

The Maven Resources Plugin supports `encoding` for filtered text and, on versions offering it, `propertiesEncoding` (since 3.2.0) for filtered `.properties`. Choose plugin versions compatible with your JDK/Maven, set UTF-8 explicitly, and do not assume `javac`'s `-encoding` controls the resources plugin.

If using templates like `${project.version}` or `@project.version@`, filtering can substitute them; if that syntax is an **application literal** rather than a build variable, escape it or isolate it outside filtered directories.

### 9.3. Verifying Maven output

```bash
mvn process-resources
# Read target/classes/demo/message.txt and compare bytes with expected.
mvn package
jar --list --file target/your-artifact.jar
```

`your-artifact.jar` here is an **example path to replace with your real artifact name**, not a pre-existing demo file. Never pass binaries through filtering. If a resource must stay byte-unchanged per contract, compare SHA-256 across **the source file, copied file, and JAR entry**.

## 10. Gradle: `JavaCompile` and `ProcessResources`

In a Gradle Kotlin DSL `build.gradle.kts` using the Java plugin, configure explicitly:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(15)
}

val versionLabel = version.toString()

tasks.processResources {
    filteringCharset = "UTF-8"
    filesMatching("**/build-info.properties") {
        expand(mapOf("buildVersion" to versionLabel))
    }
}
```

This is an **illustrative configuration**, requiring a supporting Gradle version and installed toolchain. It shows:
- `options.encoding` applies to Java sources.
- `options.release.set(15)` targets Java SE 15, even though the toolchain uses JDK 21.
- `filteringCharset` applies to **text filtering** in `CopySpec/ProcessResources`.
- `filesMatching` restricts expansion solely to `build-info.properties` rather than treating all resources as templates.
- `expand` evaluates Groovy-style placeholders such as `${buildVersion}`, so never run it on untrusted resources or files requiring verbatim literal syntax.

According to current Gradle documentation, when `filteringCharset` is omitted, filtering uses the build environment's JVM default charset. Consequently, Java 15/JDK 17 can differ from JDK 18+; setting it explicitly ensures consistency.

**Do not confuse:** `processResources` copying resources does not mean it is supposed to alter line endings when you only want a byte copy. If EOL transformation is needed, add an **intentional** step rather than misusing filtering across an entire directory.

## 11. Complete Java 15 program: EOL, UTF-8, and Properties

### 11.1. Input files

```text
src/main/java/demo/BuildTextResourcesDemo.java
src/main/resources/demo/message.txt
src/main/resources/demo/labels.properties
```

The `message.txt` fixture is **intentionally** created as UTF-8 without BOM with contents:

```text
"Cà phê ☕" + CRLF + "Dòng 2" + LF + "Dòng 3" + CR
```

That is, three different EOL forms at three positions. `labels.properties` is UTF-8 without BOM containing `message=Chào Việt Nam` and a trailing LF.

To avoid editor differences, on PowerShell 5.1+ you can create the fixtures as follows (run at project root):

```powershell
New-Item -ItemType Directory -Force "src/main/resources/demo" | Out-Null
$utf8 = New-Object System.Text.UTF8Encoding($false)
$text = "Cà phê ☕" + [char]13 + [char]10 + "Dòng 2" + [char]10 + "Dòng 3" + [char]13
[System.IO.File]::WriteAllText("src/main/resources/demo/message.txt", $text, $utf8)
[System.IO.File]::WriteAllText("src/main/resources/demo/labels.properties", "message=Chào Việt Nam" + [char]10, $utf8)
```

If these fixtures are committed to Git, add a dedicated `-text` rule to preserve bytes; if `*.txt text eol=lf` overrides it, the test will no longer verify CRLF.

### 11.2. Standalone source

Save strictly as `src/main/java/demo/BuildTextResourcesDemo.java`:

```java
package demo;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.Locale;
import java.util.Properties;
import java.util.ResourceBundle;

public final class BuildTextResourcesDemo {
    private static byte[] resource(String relativeName) throws IOException {
        try (InputStream in = BuildTextResourcesDemo.class.getResourceAsStream(
                relativeName)) {
            if (in == null) {
                throw new IOException("Missing classpath resource: " + relativeName);
            }
            return in.readAllBytes();
        }
    }

    private static String strictUtf8(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(bytes)).toString();
    }

    public static void main(String[] args) throws Exception {
        byte[] raw = resource("message.txt");
        String text = strictUtf8(raw);
        String expected = "Cà phê ☕\r\nDòng 2\nDòng 3\r";
        System.out.println("resource decoded exactly: " + text.equals(expected));

        boolean hasUtf8Bom = raw.length >= 3 &&
                (raw[0] & 255) == 0xEF &&
                (raw[1] & 255) == 0xBB &&
                (raw[2] & 255) == 0xBF;
        System.out.println("UTF-8 BOM present: " + hasUtf8Bom);

        int crlf = 0, lf = 0, cr = 0;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c == '\r') {
                if (i + 1 < text.length() && text.charAt(i + 1) == '\n') {
                    crlf++;
                    i++;
                } else {
                    cr++;
                }
            } else if (c == '\n') {
                lf++;
            }
        }
        System.out.println("line endings CRLF/LF/CR: "
                + crlf + "/" + lf + "/" + cr);
        System.out.println("String.lines count: " + text.lines().count());

        String normalized = text.replace("\r\n", "\n").replace("\r", "\n");
        System.out.println("normalized LF only: " +
                (!normalized.contains("\r")));
        System.out.println("normalized final LF: " +
                normalized.endsWith("\n"));
        System.out.println("raw vs normalized SHA-256 differ: " +
                !Arrays.equals(MessageDigest.getInstance("SHA-256")
                        .digest(raw), MessageDigest.getInstance("SHA-256")
                        .digest(normalized.getBytes(StandardCharsets.UTF_8))));

        Properties propsUtf8 = new Properties();
        try (InputStream in = BuildTextResourcesDemo.class.getResourceAsStream(
                "/demo/labels.properties");
             Reader reader = new InputStreamReader(in, StandardCharsets.UTF_8)) {
            propsUtf8.load(reader);
        }
        Properties propsByte = new Properties();
        try (InputStream in = BuildTextResourcesDemo.class.getResourceAsStream(
                "/demo/labels.properties")) {
            propsByte.load(in);
        }
        String expectedLabel = "Chào Việt Nam";
        System.out.println("Properties Reader UTF-8 correct: " +
                expectedLabel.equals(propsUtf8.getProperty("message")));
        System.out.println("Properties InputStream UTF-8 correct: " +
                expectedLabel.equals(propsByte.getProperty("message")));
        ResourceBundle bundle = ResourceBundle.getBundle("demo.labels", Locale.ROOT);
        System.out.println("ResourceBundle value correct: " +
                expectedLabel.equals(bundle.getString("message")));
    }
}
```

In this program, the `resource("message.txt")` helper checks for `null`. The two streams reading `labels` assume the file was packaged per the exercise. **In production, check `null` for `labels` as well**, rather than letting `InputStreamReader`/`Properties.load` throw an NPE when a resource is missing.

### 11.3. Compile, copy, and run from JAR

On Linux/macOS shell:

```bash
mkdir -p out
javac --release 15 -encoding UTF-8 \
  -d out src/main/java/demo/BuildTextResourcesDemo.java
cp -R src/main/resources/. out/
java -cp out demo.BuildTextResourcesDemo

jar --create --file demo.jar -C out .
jar --list --file demo.jar
java -cp demo.jar demo.BuildTextResourcesDemo
```

On PowerShell, after preparing the fixtures:

```powershell
New-Item -ItemType Directory -Force "out" | Out-Null
javac --release 15 -encoding UTF-8 -d out "src/main/java/demo/BuildTextResourcesDemo.java"
Copy-Item "src/main/resources/*" -Destination "out" -Recurse -Force
jar --create --file demo.jar -C out .
jar --list --file demo.jar
java -cp demo.jar demo.BuildTextResourcesDemo
```

**Actually tested** with `javac --release 15 -encoding UTF-8`, packaged into a JAR, and run on **OpenJDK 24.0.2**. Both running from the classes directory and from the JAR produced the exact same **10 lines of stdout**:

```text
resource decoded exactly: true
UTF-8 BOM present: false
line endings CRLF/LF/CR: 1/1/1
String.lines count: 3
normalized LF only: true
normalized final LF: true
raw vs normalized SHA-256 differ: true
Properties Reader UTF-8 correct: true
Properties InputStream UTF-8 correct: false
ResourceBundle value correct: true
```

These lines prove:
- The UTF-8 resource decoded cleanly without a BOM.
- CRLF, LF, and CR were counted individually; `String.lines()` still saw 3 lines.
- EOL normalization changed the hash of the raw bytes.
- `Properties.load(Reader UTF-8)` read Vietnamese text properly; `Properties.load(InputStream)` did not decode raw UTF-8 the same way.
- Java 9+ `ResourceBundle` read the valid UTF-8 bundle.
- Classpath resources exist and work when executed from the JAR.

**Testing limitation:** The Java code and JAR were executed; the Maven/Gradle snippets are **sample configurations to verify against your project's real build tool/version**, not claimed to have been tested across every plugin/OS. Console Unicode display also depends on terminal encoding, which differs from the bytes inside the resource.

## 12. Java 15 text blocks do not replace resource files

Text blocks (triple double quotes) are a standard Java feature since **Java 15**:

```java
String query = """
        SELECT id, name
        FROM products
        WHERE active = true
        """;
```

The compiler enforces specific rules for incidental indentation and line terminators in text blocks. **Those rules do not automatically apply to resource files** copied from `src/main/resources`: resources remain bytes handled by Git and build tools.

Choose text blocks for small, fixed literals tied to code. Choose classpath resources for config files, localized messages, fixtures, or when raw bytes must be controlled independently. Do not treat text blocks as an "auto-fix encoding" trick for an entire project.

## 13. Reproducible builds: verify resource entries, not just the JAR hash

Identical sources can yield different JARs due to **timestamps, entry ordering, zip metadata, generated version/time, plugin/JDK versions**, or resource transformations. Moreover, a Windows Git checkout with CRLF and a Linux checkout with LF make the same text file look similar while having different bytes.

Two levels of verification:
1. **Per-resource bytes**: if a file is unfiltered, compare SHA-256 across source → build output → JAR entry; if intentionally filtered, compare against **expected generated bytes**.
2. **Whole-artifact reproducibility**: requires configuring archive metadata/timestamps and a stable toolchain. A whole-JAR hash alone cannot explain which individual resource changed.

You can read an entry in Java:

```java
try (java.util.jar.JarFile jar =
        new java.util.jar.JarFile("demo.jar")) {
    java.util.jar.JarEntry entry =
            jar.getJarEntry("demo/message.txt");
    if (entry == null) {
        throw new IOException("Missing JAR entry");
    }
    try (InputStream in = jar.getInputStream(entry)) {
        byte[] packagedBytes = in.readAllBytes();
        // Hash packagedBytes and compare with expected bytes.
    }
}
```

This is a **method-level snippet** requiring `java.io.*` imports; it is not part of the section 11 program. Do not treat a **whole-JAR** hash as proof that a text entry kept its bytes unchanged. If the build intentionally expands a version, byte changes are valid **if and only if expected output is defined**.

## 14. Troubleshooting matrix and finding the right layer

| Symptom | Suspect | How to verify |
| --- | --- | --- |
| Source compilation fails on Vietnamese text | Editor/`javac -encoding` mismatch | Inspect source bytes, compile explicitly as UTF-8 |
| Vietnamese text becomes `ChÃ o` | UTF-8 bytes decoded as Latin-1; wrong filter charset | Check `Properties` API or Maven/Gradle filtering |
| Works in IDE, JAR resource missing | Wrong resource path/copy/packaging | `jar --list`, absolute vs. package-relative classpath |
| Windows fails, Linux passes | CRLF/LF, BOM, default charset, paths | `git ls-files --eol`, hashes, strict decoder, JDK version |
| Resource SHA changes after packaging | Maven/Gradle filter, Git checkout, generated file | Compare raw bytes across source/output/JAR entry |
| Shell script fails on Linux | Shebang line has CRLF | `*.sh text eol=lf`, inspect bytes |
| JSON/template mutated unexpectedly | Filter/expand ran on wrong scope | Restrict `filesMatching`/includes, escape templates |
| Test using `String.lines()` passes yet hash fails | API strips terminators, hiding different EOLs | Check raw bytes/SHA-256 |
| `U+FEFF` appears at start of config | UTF-8 BOM | Check for `EF BB BF` and fail per policy |
| Visually identical Unicode fails comparison | NFC/NFD or EOL | Inspect code points, normalize per contract |
| Upgrading Java 15 to JDK 24 changes decoding | JEP 400 changed default charset | Use overloads with explicit `Charset` |
| CRLF test fixture converted to LF | Git attributes rule matched fixture | Specific `-text` rule, byte-level test |

**Effective debugging order:** start from **source bytes**, check the Git working tree, inspect **copied/filtered resources**, then the **JAR entry**, and finally **runtime decoding**. Never patch a mojibake string in the UI layer when the bytes were already misread earlier.

## 15. Security and limits on automatic normalization

- **Do not filter binaries**: PNGs, ZIPs, JARs, fonts, or signed bytes.
- **Do not bake secrets into filtered JARs**: build artifacts can be downloaded/extracted; manage secrets through proper runtime mechanisms.
- **Do not auto-normalize signed/hashed text** or protocol data requiring CRLF.
- **Do not use `String.length()` as UTF-8 byte length**.
- **Do not ignore malformed UTF-8** with replacement characters when the protocol requires strictness.
- **Do not read classpath resources as relative filesystem paths**.
- **Do not assume all `.properties` are Latin-1 or all are UTF-8**; distinguish the APIs.
- **Do not tweak `file.encoding` casually** instead of specifying the charset per file/protocol.
- **Do not bulk-normalize a Git repo** without auditing byte-exact fixtures first.
- **Do not use current directory/IDE behavior as proof of packaging**; run the real JAR and compare output bytes.
- **Do not run build-time expansion on untrusted templates**: Gradle `expand` can evaluate template expressions; allow only project-controlled templates/code.

## 16. Recommended QA/CI checklist

- [ ] Java sources saved as UTF-8, compiled with `-encoding UTF-8 --release 15` or Maven/Gradle equivalent.
- [ ] Resources have explicit charset/EOL/BOM/final-newline policies.
- [ ] `.gitattributes` defines LF/CRLF and `-text` exceptions.
- [ ] UTF-8 text configs verified with a strict decoder; BOM handled per contract.
- [ ] `.properties` files read using the same API/charset as production.
- [ ] Maven/Gradle filtering applies only to intentional files; filtered encoding is UTF-8.
- [ ] Build output has exact resource paths; nothing dropped by include/exclude or duplicates.
- [ ] Smoke tests run from the **final JAR** (not only the IDE).
- [ ] Byte hashes checked for fixtures and JAR entries that must remain unchanged.
- [ ] Tested CRLF, LF, CR, mixed EOL, final newline, and empty files.
- [ ] Tested Unicode NFC/NFD, emoji, and malformed UTF-8 where domain requires.
- [ ] CI runs on Windows/Linux and Java 15/17/18+ runtimes matching the support matrix.
- [ ] No secrets logged, no tokens packaged into generated resources.
- [ ] Every build tooling/version change re-runs artifact-level tests.

## 17. Practice questions and answers

**Question 1.** Does `javac -encoding UTF-8 --release 15` automatically make `message.txt` UTF-8/LF?

**Answer:** **No.** Those flags govern the compiler and target API/bytecode; they do not convert resources.

**Question 2.** Can an LF file and a CRLF file have identical lines under `String.lines()` yet different SHA-256 hashes?

**Answer:** **Yes.** `lines()` strips separators; hashing raw bytes sees `0A` vs. `0D 0A`.

**Question 3.** Why can `Properties.load(InputStream)` fail on raw UTF-8 Vietnamese text even on JDK 24?

**Answer:** That overload uses **ISO-8859-1**. Use `Properties.load(Reader UTF-8)` or an appropriate `ResourceBundle`.

**Question 4.** Which encoding does `ResourceBundle` use to read `.properties` since Java 9?

**Answer:** UTF-8 by default, with a Latin-1 fallback on invalid UTF-8 per Javadoc; a strict policy requires corresponding configuration.

**Question 5.** Why is reading `src/main/resources/foo.txt` with the File API unreliable in production?

**Answer:** The machine running the JAR does not necessarily have the source directory. Use classpath resources.

**Question 6.** How do you preserve a fixture requiring CRLF when the repo uses `*.txt text eol=lf`?

**Answer:** Add a `-text` exception for the fixture or construct the bytes in tests, verifying via hash/raw bytes.

**Question 7.** Can Maven/Gradle filtering change line endings or tokens in a file?

**Answer:** Yes, when the file is processed as text. Filter only selected template files, set UTF-8 for filtering, and test generated bytes.

**Question 8.** The string "Cà phê" looks identical visually yet fails equals/hash comparisons. What could cause this?

**Answer:** Different Unicode normalization (NFC/NFD), EOLs, or hidden characters like BOM; inspect code points and bytes first.

**Question 9.** Does `Files.readString(path)` on Java 15 use the OS default charset or UTF-8?

**Answer:** Per the API, that overload uses **UTF-8** since Java 11.

**Question 10.** Should `System.lineSeparator()` be used to generate reproducible golden fixtures?

**Answer:** Usually no, unless the fixture needs native EOLs. If the contract is LF, use `"\n"`.

**Question 11.** Is checking the hash of the whole JAR enough to know a `.properties` entry stayed unchanged?

**Answer:** No. The archive also contains metadata and other entries; hash **the entry's bytes individually** against expected content.

**Question 12.** Do Java 15 text blocks cause resources in a JAR to automatically normalize newlines?

**Answer:** **No.** The compiler processes text block literals, whereas resources are copied/filtered by Git and build tools in a separate pipeline.

**Completion criterion:** You can trace the path of bytes from repository to JAR, configure charsets accurately at each layer, read/test classpath resources, and decide clearly when to normalize to LF versus preserve raw bytes.

## 18. Applicable standard references

- [Java SE 15 – InputStreamReader](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/io/InputStreamReader.html): specifying charset for a reader.
- [Java SE 15 – Files](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/file/Files.html): `readString`/`writeString` UTF-8 default.
- [Java SE 15 – String.lines](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/lang/String.html#lines()): LF/CR/CRLF.
- [Java SE 25 – Properties](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Properties.html): ISO-8859-1 InputStream and Reader overloads.
- [Java SE 25 – PropertyResourceBundle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/PropertyResourceBundle.html): UTF-8 default/fallback.
- [Java SE 25 – Class.getResourceAsStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#getResourceAsStream(java.lang.String)): classpath relative/absolute paths.
- [OpenJDK JEP 400](https://openjdk.org/jeps/400): UTF-8 by Default since JDK 18.
- [OpenJDK JEP 378](https://openjdk.org/jeps/378): Text Blocks finalized in Java 15.
- [Maven Compiler Plugin – Set --release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html): API target.
- [Maven Resources Plugin – Encoding](https://maven.apache.org/plugins/maven-resources-plugin/examples/encoding.html): charset when filtering.
- [Maven – Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html): placeholders and `propertiesEncoding`.
- [Gradle – Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html): `CopySpec`, `expand`, `filteringCharset`.
- [Gradle – CopySpec API](https://docs.gradle.org/current/javadoc/org/gradle/api/file/CopySpec.html): filtering charset.
- [Git – gitattributes](https://git-scm.com/docs/gitattributes): `text`/`eol`/`-text` and normalization.

**Key takeaway:** A reliable build simultaneously specifies **Java source encoding, resource bytes, Git EOLs, Maven/Gradle filtering, JAR classpath layout, and runtime charsets**. If bytes must stay intact, verify exact bytes; if text must be normalized, normalize **intentionally and per contract** before signing/hashing or packaging.
