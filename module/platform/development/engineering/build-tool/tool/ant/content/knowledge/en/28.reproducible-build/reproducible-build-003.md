# Pinning Encoding, Locale, Timezone, and Line Endings in Apache Ant

## 1. Why Do These Four Factors Determine Reproducibility?

A build is called **reproducible** when the same inputs, the same toolchain, and the same configuration produce identical outputs, regardless of who runs it or which machine it runs on. With Apache Ant, the result does not depend solely on the contents of `build.xml`. Defaults inherited from the operating system and JVM can also directly affect the bytes of compiled, copied, or generated files.

For example, two developers may have the exact same source code, yet:

- One machine reads files as UTF-8 while the other uses a different default encoding: Vietnamese characters may become corrupted or compilation may fail.
- One JVM uses locale `vi-VN` while the other uses `en-US`: the number `12345.67` may be formatted as `12.345,67` or `12,345.67`.
- One machine uses timezone `Asia/Ho_Chi_Minh` while the other uses `UTC`: the same instant is written as different display times.
- One environment writes LF (`\n`) line endings while the other writes CRLF (`\r\n`): the content looks identical in an editor, yet file hashes differ.

| Factor | Defaults Likely to Cause Drift | Recommended Convention to Declare |
|---|---|---|
| Encoding | Charset of the compiler, file I/O APIs, or text tools | UTF-8 with charset passed explicitly at every processing point |
| Locale | Language, country, or formatting rules per host machine | Specific locale, e.g., `vi-VN`; use `Locale.ROOT` for machine-readable data |
| Timezone | Default timezone of the JVM/OS | UTC for timestamps and builds; business timezones must be declared explicitly |
| Line endings | LF on many Unix environments, CRLF on Windows | LF for distributed text files, except files with platform-specific requirements |

**Pinning these four factors is essential, but it is not enough to guarantee byte-for-byte identical JAR/ZIP archives.** JDK version, Ant version, dependencies, archive entry order, entry timestamps, and time-varying data must also be controlled. This article focuses on discrepancies originating from text, formatting, and time.

## 2. Distinguishing Three Execution Environments in Ant

Before configuring, determine where an operation actually executes:

1. **The JVM running Ant** executes tasks such as `loadfile`, `copy`, `tstamp`, and many utility tasks. Defaults for this JVM come from Ant's launch environment.
2. **The Java compiler** invoked by `<javac>`. Depending on configuration, the compiler can run inside Ant's JVM or be forked into a separate process. `<javac>`'s `encoding` attribute applies directly to reading source code.
3. **Applications or tests run by Ant** via `<java>`, `<junit>`, or `<exec>`. When `fork="true"`, the child process has its own environment; pass the appropriate JVM options or arguments directly to that process.

Two types of syntax are easily confused:

- `ant -Dbuild.timezone=UTC` sets an **Ant property** named `build.timezone`; this command by itself does not change the default timezone of any JVM.
- `-Duser.timezone=UTC` is a **JVM system property**. It takes effect only for a JVM that actually receives that option, such as when passed via `<jvmarg>` in a `<java fork="true">` task.

Ant `<property>` definitions are normally set once and not overwritten by subsequent `<property>` declarations. However, values passed on the command line via `-D...` can take precedence over defaults in `build.xml`. To compare two builds, the exact same set of input properties must be used.

## 3. Pinning Encoding: UTF-8 on Both Input and Output

### 3.1. Declaring Encoding for Java Source Code

In Ant, the direct approach is to set `encoding` on the `<javac>` task:

```xml
<property name="text.encoding" value="UTF-8"/>

<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="${text.encoding}"
       release="17"
       includeantruntime="false"/>
```

Here:

- `encoding="UTF-8"` tells the compiler to read `.java` files as UTF-8, even when the host machine has a different default.
- `release="17"` illustrates pinning the target API/bytecode to Java 17 on a JDK that supports that option.
- `includeantruntime="false"` prevents Ant's runtime libraries from automatically entering the compile classpath—another source of differences across machines.

Declaring `<?xml version="1.0" encoding="UTF-8"?>` at the top of `build.xml` is also good practice, but **the XML file's encoding does not replace `<javac>`'s `encoding`**. The two settings govern two separate data-reading steps.

### 3.2. Reading and Writing Text Files Must Pass a Charset

In Java, prefer APIs that take an explicit charset:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("input.txt");
String content = Files.readString(source, StandardCharsets.UTF_8);

Path target = Path.of("output.txt");
Files.writeString(target, content, StandardCharsets.UTF_8);
```

Avoid APIs that depend on the default charset when the resulting bytes become part of an artifact, such as instantiating `InputStreamReader` or `OutputStreamWriter` without passing a `Charset`. Since Java 18, UTF-8 has been the default charset in most scenarios under JEP 400; even so, explicitly passing `StandardCharsets.UTF_8` keeps the program's contract clear and less dependent on the environment.

For data loaded by Ant, set encoding on `<loadfile>`:

```xml
<loadfile property="readme.text"
          srcFile="src/main/resources/intro.txt"
          encoding="UTF-8"/>
```

When performing **filtered copying or text transformation** with `<copy>`, specify both input and output encodings:

```xml
<copy todir="build/resources"
      filtering="true"
      encoding="UTF-8"
      outputencoding="UTF-8">
    <fileset dir="src/main/resources" includes="**/*.txt"/>
</copy>
```

Apply text processing only to genuine text resources. Images, fonts, JARs, and binary files must be copied byte-for-byte without going through filters or encoding conversions.

### 3.3. Special Note on `.properties` Files

Do not assume every API reading `.properties` understands UTF-8 merely because the project chose UTF-8. For instance, `java.util.Properties.load(InputStream)` uses traditional ISO-8859-1 rules, whereas the `load(Reader)` overload uses the charset provided by the `Reader`:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties settings = new Properties();
try (var reader = Files.newBufferedReader(
        Path.of("src/main/resources/app.properties"),
        StandardCharsets.UTF_8)) {
    settings.load(reader);
}
```

`ResourceBundle` in modern JDKs has its own rules for properties; do not blindly apply assumptions from `Properties.load(InputStream)` to every library. Similarly, when Ant loads a properties file via `<property file="...">`, check the encoding rules of that task/format. If it contains non-ASCII characters, you can use traditional properties Unicode escapes or choose an explicit UTF-8 reading mechanism.

Using UTF-8 **without BOM** is an easy-to-manage convention for source code and ordinary text resources, especially when combining multiple parsers and tools.

## 4. Pinning Locale: Never Let Data Depend on the Host Language

Locale affects how a program formats numbers, dates/times, month names, case matching/conversion, and certain library messages.

Example in Java:

```java
import java.text.NumberFormat;
import java.util.Locale;

double value = 12345.67;

System.out.println(
    NumberFormat.getNumberInstance(Locale.US).format(value)
);
System.out.println(
    NumberFormat.getNumberInstance(Locale.forLanguageTag("vi-VN")).format(value)
);
```

The numeric value does not change; its string representation can change. This is especially dangerous when a program writes numbers into CSV, hand-crafted JSON, report files, or hashed data.

### 4.1. Pinning Locale for Java Processes Launched by Ant

```xml
<java classname="org.example.ReportApp"
      fork="true"
      failonerror="true">
    <classpath>
        <pathelement location="build/classes"/>
    </classpath>

    <jvmarg value="-Duser.language=vi"/>
    <jvmarg value="-Duser.country=VN"/>
</java>
```

Set `fork="true"` so JVM arguments are passed to a fresh JVM. The parameters `user.language` and `user.country` govern the default locale initialized by the JVM; if the application itself calls `Locale.setDefault(...)`, it can alter that default during execution.

For tests, apply the same configuration to the **actual test process**. When using a forked `<junit>` task, configure the corresponding `<jvmarg>`s; if tests run directly inside Ant's JVM, Ant's launch environment and the test runner setup must be controlled.

### 4.2. When Should `Locale.ROOT` Be Used?

For **machine-processed** outputs such as IDs, key names, invariant number formatting, or structured logs, passing a locale directly is far safer than relying on system defaults:

```java
import java.util.Locale;

String machineValue = String.format(Locale.ROOT, "%.2f", 12345.67);
// machineValue: "12345.67"

String stableKey = "TITLE".toLowerCase(Locale.ROOT);
```

For content intended for readers in Vietnam, `Locale.forLanguageTag("vi-VN")` can be used. Choose the locale according to the **semantics of the data**, then pin that choice in code or in controlled input parameters.

Note: The same locale can still exhibit minor formatting data differences across JDK/CLDR versions. If exact byte comparison is required, pin both the runtime version and the formatting data used.

## 5. Pinning Timezone: Distinguishing an Instant from Display Time

`Instant` represents an absolute point in time; `LocalDateTime` carries no timezone information; `ZonedDateTime` carries timezone rules. Discrepancies typically arise when an `Instant` is formatted as a string using `ZoneId.systemDefault()`.

For example, the same instant `2024-01-02T03:04:05Z` displays differently when formatted in UTC versus `Asia/Ho_Chi_Minh`.

### 5.1. Pinning Timezone for Programs Forked by Ant

```xml
<java classname="org.example.ReportApp"
      fork="true"
      failonerror="true">
    <classpath>
        <pathelement location="build/classes"/>
    </classpath>

    <jvmarg value="-Duser.timezone=UTC"/>
</java>
```

The `-Duser.timezone=UTC` flag controls the new JVM's default timezone. For `<exec>` tasks running external commands, the `TZ` environment variable can help on platforms and programs that support it; do not assume every tool or Windows interprets `TZ` identically.

### 5.2. Prefer Specifying the Timezone Directly in Java

```java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

Instant snapshot = Instant.parse("2024-01-02T03:04:05Z");

String iso = DateTimeFormatter.ISO_INSTANT.format(snapshot);
// "2024-01-02T03:04:05Z"

String display = DateTimeFormatter
        .ofPattern("yyyy-MM-dd HH:mm:ss", Locale.ROOT)
        .withZone(ZoneOffset.UTC)
        .format(snapshot);
// "2024-01-02 03:04:05"
```

Do not put `Instant.now()`, `new Date()`, or actual build wall-clock time into an artifact if byte-identical output across runs is the goal. Pinning the timezone makes *interpreting* time consistent; it does not turn **the current moment** into a fixed input. For builds that require a timestamp, pass the timestamp as a predetermined input (such as a release/commit timestamp supplied and recorded by the system), then format it using the chosen timezone.

## 6. Pinning Line Endings: LF, CRLF, and Binary Files

A line of text can end with:

| Style | Common Bytes | Notes |
|---|---|---|
| LF | `0A` | Standard convention in Unix environments and many repositories |
| CRLF | `0D 0A` | Common convention for text files on Windows |
| CR | `0D` | Legacy style, rare |

For UTF-8 content, these line endings encode as shown in the table above. Two files with identical text but differing LF/CRLF have different SHA-256 hashes.

**Choose a policy by file type.** For example: Java, XML, YAML, Markdown, TXT, and distributed text resources use LF; `.bat` scripts may keep CRLF if needed for Windows tool compatibility.

### 6.1. Normalizing Text Resources with `<fixcrlf>`

Ant provides the `<fixcrlf>` task to handle line endings and several text details. Running it on a staging directory preserves the original source files:

```xml
<mkdir dir="build/normalized-resources"/>

<fixcrlf srcdir="src/main/resources"
         destdir="build/normalized-resources"
         includes="**/*.txt,**/*.xml,**/*.properties"
         eol="lf"
         tab="asis"
         eof="remove"
         fixlast="true"
         encoding="UTF-8"
         outputencoding="UTF-8"/>
```

Meaning of the options:

- `eol="lf"`: normalizes line endings to LF.
- `tab="asis"`: does not convert tabs to spaces or vice versa.
- `eof="remove"`: removes DOS-style EOF markers if present.
- `fixlast="true"`: ensures the last line has the proper line terminator if missing.
- `encoding` and `outputencoding`: read and write in UTF-8, preventing line-ending conversion from corrupting characters.

Select only file patterns confirmed to be text. Never run `<fixcrlf>` on `.png`, `.jpg`, `.zip`, `.jar`, or other binary data.

### 6.2. Pinning Newlines in File-Generating Code

In Java:

```java
String report = "first\nsecond\n"; // Fixed LF

// OS-dependent if used for reproducible artifacts:
String platformDependent = "first" + System.lineSeparator() + "second";
```

Use `\n` when the output format requires LF. For formats with their own specifications (such as network protocols requiring CRLF), follow the **format's specification** instead of forcing LF everywhere.

You can also pair this with `.gitattributes` so Git standardizes checked-out text files:

```gitattributes
*.java       text eol=lf
*.xml        text eol=lf
*.properties text eol=lf
*.md         text eol=lf
*.txt        text eol=lf
*.bat        text eol=crlf
*.png        binary
*.jar        binary
```

Git rules help prevent accidental line-ending changes when users check out on Windows or Linux. Ant tasks remain responsible for normalizing distributed text resources from the inputs they process.

## 7. Complete Example: An Ant Build Generating a Consistent Text Report

Suppose we want to generate `build/reports/report.txt` containing Vietnamese text, numbers, timestamps, and deterministic line endings. Project structure:

```text
ant-reproducible-demo/
├── build.xml
└── src/
    └── main/
        ├── java/
        │   └── org/example/ReportApp.java
        └── resources/
            └── labels.txt
```

Contents of `src/main/resources/labels.txt` saved as UTF-8:

```text
Xin chào
```

### 7.1. File `build.xml`

This example uses Ant 1.10.x and JDK 17 or later. All properties related to text and the runtime process are declared in one place:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-reproducible-demo" default="run" basedir=".">

    <!-- Configuration inputs managed alongside the build -->
    <property name="src.dir" location="src/main/java"/>
    <property name="resources.dir" location="src/main/resources"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="normalized.dir" location="${build.dir}/normalized-resources"/>
    <property name="report.dir" location="${build.dir}/reports"/>

    <property name="text.encoding" value="UTF-8"/>
    <property name="java.release" value="17"/>
    <property name="run.language" value="vi"/>
    <property name="run.country" value="VN"/>
    <property name="run.timezone" value="UTC"/>
    <property name="report.instant" value="2024-01-02T03:04:05Z"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="init">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${normalized.dir}"/>
        <mkdir dir="${report.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               encoding="${text.encoding}"
               release="${java.release}"
               includeantruntime="false"/>
    </target>

    <!-- Text is processed in staging without modifying original resources. -->
    <target name="normalize-resources" depends="init">
        <fixcrlf srcdir="${resources.dir}"
                 destdir="${normalized.dir}"
                 includes="**/*.txt,**/*.properties,**/*.xml"
                 eol="lf"
                 tab="asis"
                 eof="remove"
                 fixlast="true"
                 encoding="${text.encoding}"
                 outputencoding="${text.encoding}"/>

        <copy todir="${classes.dir}">
            <fileset dir="${normalized.dir}"/>
        </copy>
    </target>

    <!-- Forked JVM gives the application's locale/timezone a well-defined scope. -->
    <target name="run" depends="compile,normalize-resources">
        <java classname="org.example.ReportApp"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>

            <jvmarg value="-Duser.language=${run.language}"/>
            <jvmarg value="-Duser.country=${run.country}"/>
            <jvmarg value="-Duser.timezone=${run.timezone}"/>

            <sysproperty key="report.instant"
                         value="${report.instant}"/>
            <arg file="${report.dir}/report.txt"/>
        </java>
    </target>

</project>
```

There are three independent flows in the example:

1. `compile` forces the compiler to read Java source files in UTF-8.
2. `normalize-resources` stages text resources with LF and copies them onto the classpath.
3. `run` launches a new JVM with locale `vi-VN`, timezone `UTC`, and the report instant passed as an input.

The `<copy>` task here copies **already normalized files**; it needs no filter and performs no second charset conversion.

### 7.2. File `src/main/java/org/example/ReportApp.java`

```java
package org.example;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.text.NumberFormat;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
import java.util.Objects;

public final class ReportApp {

    private ReportApp() {
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected output file path");
        }

        String label;
        try (InputStream stream = Objects.requireNonNull(
                ReportApp.class.getResourceAsStream("/labels.txt"),
                "Missing /labels.txt")) {
            label = new String(
                    stream.readAllBytes(),
                    StandardCharsets.UTF_8
            ).strip();
        }

        Locale locale = Locale.getDefault();
        ZoneId zone = ZoneId.systemDefault();
        Instant snapshot = Instant.parse(
                System.getProperty("report.instant")
        );

        String number = NumberFormat
                .getNumberInstance(locale)
                .format(12345.67);

        String timestamp = DateTimeFormatter
                .ofPattern("dd/MM/yyyy HH:mm:ss", locale)
                .withZone(zone)
                .format(snapshot);

        // LF line endings and UTF-8 charset independent of OS.
        String report = "Nhãn: " + label + "\n"
                + "Ngôn ngữ: " + locale.toLanguageTag() + "\n"
                + "Múi giờ: " + zone.getId() + "\n"
                + "Số: " + number + "\n"
                + "Thời điểm: " + timestamp + "\n";

        Path output = Path.of(args[0]);
        Files.createDirectories(output.toAbsolutePath().getParent());
        Files.writeString(output, report, StandardCharsets.UTF_8);
    }
}
```

The code reads resources as UTF-8, formats using the JVM's Ant-controlled locale/timezone, uses a fixed `Instant`, and writes UTF-8 with LF. If you want the application completely independent of JVM defaults, you can replace `Locale.getDefault()` and `ZoneId.systemDefault()` with `Locale.forLanguageTag("vi-VN")` and `ZoneOffset.UTC`. The former choice in this example lets you observe the effect of Ant's fork arguments.

### 7.3. Running on a Developer Machine or CI

In the directory containing `build.xml`:

```bash
ant -version
java -version
ant clean run
```

The file `build/reports/report.txt` will have a structure like:

```text
Nhãn: Xin chào
Ngôn ngữ: vi-VN
Múi giờ: UTC
Số: 12.345,67
Thời điểm: 02/01/2024 03:04:05
```

The number separators illustrate `vi-VN` locale formatting; locale data details can depend on the JDK version, so builds must pin the same JDK version for exact byte comparison.

If you record the SHA-256 of `build/reports/report.txt` and re-run with the same inputs, tool versions, and configuration, the hashes must match. Common ways to inspect the hash:

```bash
# Linux/macOS when sha256sum is available
sha256sum build/reports/report.txt
```

```powershell
# Windows PowerShell
Get-FileHash -Algorithm SHA256 -Path .\build\reports\report.txt
```

Do not use the hash of console log files as proof of equivalence: logs can contain absolute paths, execution timestamps, or Ant/JVM details distinct from the controlled report content.

## 8. Controlling the JVM Running Ant Itself

Configuration inside `<java fork="true">` handles the application process, but **it does not automatically change the locale or timezone of Ant's JVM**. If other Ant tasks rely on default locale or timezone, Ant can be launched with `ANT_OPTS`:

```bash
# Bash / POSIX-compatible shell
ANT_OPTS="-Duser.language=vi -Duser.country=VN -Duser.timezone=UTC" ant clean run
```

```powershell
# PowerShell
$env:ANT_OPTS = "-Duser.language=vi -Duser.country=VN -Duser.timezone=UTC"
ant clean run
```

How `ANT_OPTS` works depends on Ant's launcher script; verify the actual launcher in your CI environment. This environment variable configures the JVM **running Ant**, whereas `<jvmarg>` configures the JVM **forked by Ant**. In some cases, both are needed.

Do not rely solely on `-Dfile.encoding=UTF-8` as a normalization strategy. Its handling has varied historically across JDKs and does not replace passing encoding directly to `<javac>`, `<loadfile>`, or file I/O APIs. Modern JDKs default to UTF-8, yet an explicit contract at the point of reading and writing remains far easier to verify.

If Ant invokes an external program via `<exec>`, control that program separately: its charset/locale flags, terminal code page when actually relevant, supported environment variables, and output newline convention. Setting the locale on Ant's JVM does not guarantee an external utility writes the same bytes across operating systems.

## 9. When Outputs Still Differ: Pinpointing the Scope of Divergence

| Symptom | Source to Inspect | Remediation |
|---|---|---|
| Corrupted Vietnamese characters in `.class`, reports, or resources | Charset used to read sources, resources, properties, and charset used when writing | Declare UTF-8 on every task/API; check `.properties` reading mechanics separately |
| Differing numbers or month names | Formatting process's locale, JDK/CLDR version | Pass `Locale` explicitly, pin runtime |
| Time offset in reports | JVM/process uses a different default zone or different instant | Use UTC/explicit zone and a fixed input timestamp |
| Visually identical text but different SHA-256 | LF/CRLF, BOM, whitespace, trailing newline | Compare bytes; normalize text in staging using `<fixcrlf>` |
| `report.txt` matches but JAR differs | ZIP entry timestamps, manifest, entry order, other generated content | Also apply reproducible packaging rules, align tools/dependencies |
| CI differs only from local machine | Different JDK/Ant versions, different launch environment, property overrides | Pin versions, record launch commands and configuration |

**Practical rule:** Every text read must know its charset; every data format operation must know its locale; every time conversion must know its zone and timestamp source; every distributed text file must have a line-ending policy. In Ant, those decisions must be applied right where the work happens: the Ant task, compiler, forked JVM, or external tool.

Once these inputs are pinned, any remaining discrepancy can be traced back to other factors such as toolchain versions, metadata, or artifact generation logic. This forms a practical foundation for building Ant pipelines with consistent outputs across developer machines and CI.
