# Configuring Consistent Source Code, Resources, and Encoding

A Java 21 project must read and write text identically across developer machines, build servers, and runtime environments. If the IDE saves source files in UTF-8 while the compiler reads them using another charset, or if the build processes resources with one encoding while the application reads them with another, accented characters can be corrupted even when the program logic is completely correct.

The convention to follow for new projects is **UTF-8 for source code and text resources**. Declare this convention in the editor, compiler, build tool, and data read/write boundaries. Each configuration layer handles a different part; configuring the compiler charset does not automatically configure how the application reads files at runtime.

## 1. Distinguishing Places That Require Configuration

Encoding is the rule for converting between stored byte sequences and the Unicode characters a program processes. In a Java project, distinguish at least three streams:

| Data Stream | Processing Component | What Must Be Aligned |
|---|---|---|
| Source code (.java) | Editor and Java compiler | Editor saves UTF-8; compiler decodes sources using UTF-8 |
| Text resources such as .properties, .json, .xml, .sql, .txt | Build tool and application | Build filtering and resource-reading code must use the file's actual encoding |
| External data such as user files, HTTP, or messages | I/O and protocol APIs | Choose charset per the data contract; do not guess from the host machine |

Binary files such as images, PDFs, or archives are not text resources. Do not apply string-replacement filtering or text encoding transformations to these files.

## 2. Standardizing on UTF-8

UTF-8 represents all of Unicode and handles source code containing Vietnamese text, names, messages, and multilingual data properly. Save text files as UTF-8 directly in the editor to avoid converting back and forth between character encodings.

Since JDK 18, UTF-8 is the default charset for Java SE APIs across operating systems; therefore, Java 21 also defaults to UTF-8 when calling APIs that rely on the default charset. You can inspect the runtime value with:

~~~java
import java.nio.charset.Charset;

public class CharsetInfo {
    public static void main(String[] args) {
        System.out.println(Charset.defaultCharset());
    }
}
~~~

The default charset makes Java 21 behavior more consistent across machines, but it does not replace declaring encoding at data boundaries. A file produced by an external system may still use its own charset; the protocol or file format determines how to decode it. The **System.out** and **System.err** streams also have their own console encoding rules, so terminal display issues do not necessarily mean the source file is wrong.

Do not rely on modifying the **file.encoding** system property as a per-project encoding fix. Configure the compiler and I/O APIs directly at the point of use so the convention is explicit in the source code and build.

## 3. Configuring the Editor and Source Files

In the IDE, set project and text file encoding to UTF-8. When working in a team, store this convention in **.editorconfig** so editors supporting EditorConfig apply the same settings:

~~~ini
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
~~~

**charset** specifies the encoding; **end_of_line** only defines the line-ending character. These two settings solve different problems. Line-ending rules keep diffs clean across Windows, macOS, and Linux, but they do not convert a file from one character encoding to another.

### Compiling Directly with `javac`

The **-encoding** option specifies the charset the compiler uses to read `.java` files. The **--release** option specifies the target Java language, bytecode, and API version. For a Java 21 project, configure both:

~~~bash
javac --release 21 -encoding UTF-8 -d out src/main/java/com/example/Main.java
~~~

If **-encoding** is omitted, **javac** uses the compiler environment's default charset. Specifying UTF-8 explicitly makes the build command express the repository's convention clearly and avoids relying on machine configuration.

## 4. Configuring Maven

With Maven, set **project.build.sourceEncoding** to UTF-8. The Maven Compiler Plugin uses this property as the default compiler encoding; the Maven Resources Plugin also uses it when processing filtered resources. Also set **maven.compiler.release** so the build targets Java 21 accurately.

~~~xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.16.0</version>
            <configuration>
                <encoding>UTF-8</encoding>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Explicitly declaring **encoding** in the compiler plugin makes the source configuration clear when reading the plugin section on its own. The **project.build.sourceEncoding** property is still required because it is the shared convention used by Maven text-processing plugins.

If the project enables resource filtering to substitute placeholders in configuration files, keep resource encoding aligned with UTF-8. When a specific set of resources genuinely uses a different encoding, configure that group separately and document why; do not change the project-wide encoding to handle an exceptional file.

## 5. Configuring Gradle

Gradle Java Toolchain selects the JDK for compile, test, and Javadoc tasks. **options.release** restricts compilation to Java 21, while **options.encoding** specifies how source files are read. You can configure this in **build.gradle.kts**:

~~~kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release = 21
}

tasks.processResources {
    filteringCharset = "UTF-8"
}
~~~

**filteringCharset** specifies the charset Gradle uses when reading and writing files during filtering. If resources are simply copied verbatim without filtering, the copy operation does not decode and re-encode the content. When using **filter**, **expand**, or another text transformation, set **filteringCharset** explicitly so results do not depend on the default charset of the JVM running Gradle.

For projects using Groovy DSL (**build.gradle**), the corresponding properties are likewise placed in **java**, **tasks.withType(JavaCompile)**, and **tasks.processResources**; the setting names remain **languageVersion**, **options.encoding**, **options.release**, and **filteringCharset**.

## 6. Reading and Writing Text with Explicit Charsets in Java 21

When the application works with files or byte streams, specify the charset in the I/O API. The example below reads and writes a UTF-8 file:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class TextFileExample {
    public static void main(String[] args) throws IOException {
        Path path = Path.of("message.txt");

        Files.writeString(
                path,
                "Xin chào, Java 21!",
                StandardCharsets.UTF_8
        );

        String content = Files.readString(path, StandardCharsets.UTF_8);
        System.out.println(content);
    }
}
~~~

**StandardCharsets.UTF_8** is a constant built into the JDK, avoiding charset name typos and string lookups. With **InputStream**, use **InputStreamReader** with an explicit charset; with **OutputStream**, use **OutputStreamWriter** with an explicit charset. Avoid letting byte-to-character conversion rely implicitly on the default charset when reading data from external systems.

### Special Note for `java.util.Properties`

The two overloads of **Properties.load** have different encoding contracts:

- **load(InputStream)** interprets bytes as ISO-8859-1.
- **load(Reader)** accepts decoded characters; the application controls the charset when creating the **Reader**.

If a `.properties` file is saved in UTF-8 and read directly via **Properties**, use **Reader**:

~~~java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

public class PropertiesExample {
    public static void main(String[] args) throws IOException {
        Path path = Path.of("config", "app.properties");
        Properties properties = new Properties();

        try (Reader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            properties.load(reader);
        }

        System.out.println(properties.getProperty("welcome"));
    }
}
~~~

Do not assume every API reading `.properties` files follows the same rule. Check which overload is used and what the input format is; calling **load(InputStream)** on UTF-8 content containing characters outside ISO-8859-1 can produce corrupted values.

## 7. Checking Consistency Across the Team and CI

A configuration is only truly effective when applied in both development environments and the pipeline:

1. Save `.java` files and text resources as UTF-8 in the editor.
2. Commit **.editorconfig** to the repository and verify project encoding in the IDE.
3. Configure encoding for both the compiler and resource filtering in the build file.
4. Use a JDK 21 toolchain or matching JDK 21 setup in CI; do not let different machines pick different compilers.
5. Add a test string containing Vietnamese characters, such as **Xin chào, thế giới!**, to resource read/write tests to catch decoding errors.
6. Verify resource contents after filtering or packaging when the project transforms resources.

You can inspect JVM properties at runtime with:

~~~bash
java -XshowSettings:properties -version
~~~

Look for the **file.encoding** property in the output to check the default charset. This is runtime diagnostic information; the build configuration must still state UTF-8 explicitly so the compiler and resource-processing steps have their own clear contract.

## 8. Identifying Common Encoding Errors

| Symptom | Cause to Check | How to Fix |
|---|---|---|
| Compiler reports illegal or unmappable characters | Source file was saved with a different charset than the compiler expects | Save sources as UTF-8 and set **-encoding UTF-8** or **options.encoding = "UTF-8"** |
| Vietnamese characters in resources turn into garbled text after build | Resource filtering uses a different charset than the original file encoding | Configure **project.build.sourceEncoding** or **filteringCharset** to UTF-8 |
| Files read by Java show corrupted diacritics | Charset in the reading API does not match the file's actual encoding | Select the charset matching the file contract and pass it explicitly to the API |
| **Properties** reads Vietnamese values incorrectly | Using **load(InputStream)** on a UTF-8 file | Use **load(Reader)** with a UTF-8 Reader, or ensure the input follows the ISO-8859-1 contract |
| Terminal displays garbled text, though file content is intact | Console charset does not match the data's encoding | Check terminal and console configuration; do not hastily re-encode source files |

Do not try to fix errors by repeatedly converting the encoding of the same file. First determine which encoding produced the file's bytes, which component decodes those bytes, and what that component's current configuration is.

## 9. Configuration Checklist

- [ ] `.java` source files are saved as UTF-8.
- [ ] Editor and IDE use UTF-8 for the project.
- [ ] Compiler is configured with **-encoding UTF-8** or the equivalent option.
- [ ] Build targets Java 21 via a toolchain and/or **--release 21**.
- [ ] Resource filtering uses UTF-8.
- [ ] APIs reading/writing external data specify charsets according to the format or protocol.
- [ ] `.properties` files are read using the overload matching their actual encoding.
- [ ] CI tests the build on JDK 21 and includes tests with Vietnamese text.

## References

- [Java SE 21: Charset](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/Charset.html)
- [Java SE 21: javac command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html)
- [Java SE 21: Properties](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Properties.html)
- [Oracle: Preparing for Migration to JDK 21 — Default Charset](https://docs.oracle.com/en/java/javase/21/migrate/preparing-migration.html)
- [Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Maven Resources Plugin: Encoding](https://maven.apache.org/plugins/maven-resources-plugin/examples/encoding.html)
- [Gradle: Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html)
- [Gradle: Working with Files](https://docs.gradle.org/current/userguide/working_with_files.html)
