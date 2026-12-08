# Avoiding Accidental Binary Filtering or Secret Packaging in Maven

## 1. Two distinct risks, one commonly misunderstood configuration area

Maven typically processes **resources** — non-Java files such as `.properties`, `.xml`, images, PDFs, or supporting application data — before packaging a JAR/WAR. The Maven Resources Plugin can **copy bytes verbatim** or perform **resource filtering**, which opens files as text and substitutes expressions using Maven variables.

Two severe mistakes easily occur when configuration is overly broad:

1. **Binary files filtered as text:** images, fonts, PDFs, archives, or raw byte data can be altered or decoded improperly, resulting in corrupted files after the build. An error does not necessarily surface during `process-resources`; the program might only fail when opening the file.
2. **Sensitive files copied or packaged:** `.env`, private keys, passwords, credential files, environment configs, or tokens accidentally sit in a directory copied by Maven into `target/classes`, and then enter a JAR/WAR, container image, or release artifact.

**Key takeaway:** **`<filtering>false</filtering>` protects byte integrity, NOT secrets.** A `.p12` file copied byte-for-byte can still leak if it enters the artifact. Conversely, `<excludes>` or an allowlist determines whether a file is selected to be copied/packaged; they are not encryption mechanisms.

**Safety principle:** filter only text files that truly require substitution; copy only approved public resources; supply secrets from the runtime environment or a secret manager rather than embedding them into build output. After packaging, **inspect the actual artifact**, not just the POM or `.gitignore`.

## 2. At which stage does Maven process resources?

With standard `jar` packaging, the general flow is:

~~~text
src/main/resources or custom resources directory
        |
        | maven-resources-plugin:resources
        | phase: process-resources
        v
target/classes/
        |
        | compiler:compile -> Java classes also go to target/classes
        v
maven-jar-plugin:jar (typically at package)
        |
        v
target/<artifactId>-<version>.jar
~~~

For tests:

~~~text
src/test/resources/
        |
        | maven-resources-plugin:testResources
        | phase: process-test-resources
        v
target/test-classes/
        |
        | testCompile + surefire:test
        v
Testing (not automatically packaged in the main JAR by default)
~~~

In Maven, `src/main/resources` is normally **copied without filtering** unless configured otherwise. If a project sets `<filtering>true</filtering>` or adds a custom execution, that rule can change.

**Do not conflate these three places:**

- **Source directory** (`src/main/resources`): where developers place input files.
- **Staging directory** (`target/classes`): where inputs are copied/transformed for compilation, execution, and packaging.
- **Final artifact** (JAR/WAR/ZIP/image): what users or downstream systems receive; its actual contents must be inspected.

Although `src/test/resources` does not automatically enter the main JAR under default bindings, it can appear in test JARs, test reports, Docker build contexts, or CI artifacts if the pipeline copies all of `target/` or configures another plugin. Therefore, **never store real secrets in test resources assuming they are safe**.

## 3. What does filtering do to data?

A text file:

~~~properties
app.name=@project.name@
app.version=@project.version@
~~~

if passed through resource filtering with delimiter `@` and a project name/version, can become:

~~~properties
app.name=Resource Guard Demo
app.version=1.0.0
~~~

The Maven Resources Plugin can substitute tokens like `@name@` or `${name}` based on delimiter configuration, project properties, filters, and user/system properties. **Do not enable filtering across every file just because a few `.properties` files need value substitution.**

When filtering a file, the plugin must decode the content using a **character encoding**, search for expressions, and write the data back out. For binaries, byte sequences invalid under the chosen encoding or bytes that happen to resemble delimiters can cause errors or produce output differing from the original.

For example, a PDF file can contain non-UTF-8 bytes; ZIPs, JARs, PNGs, `.woff2` fonts, `.bin` protobufs, or keystores can contain data resembling token strings. **Reading and writing through a text filter is not a safe binary copy operation.**

### Image formats skipped from filtering by default

The Apache Maven Resources Plugin documents five extensions protected by default from binary filtering:

~~~text
jpg, jpeg, gif, bmp, png
~~~

The plugin also provides `nonFilteredFileExtensions` to add other extensions such as `pdf` or `bin`.

**Do not assume all binaries are protected.** PDFs, ZIPs, fonts, `.p12`, `.jks`, `.docx`, or custom organizational formats may not be in the default list. For binary resources, **setting `<filtering>false</filtering>` on the resource set** remains much clearer than relying on extension lists to catch everything.

**Specifically:** a keystore or private key is also a secret. Marking the `p12` extension as a `nonFilteredFileExtension` only prevents byte corruption if it is copied; it **does not mean it is safe to package** that file.

## 4. Copying the right files vs. filtering the right files

The Maven Resources Plugin has two independent configuration axes:

| Question | Mechanism | Example |
| --- | --- | --- |
| **Which files are selected for copying?** | `resources/resource/includes` or `excludes` | Only `config/app.properties` and public images. |
| **Are variables replaced in selected files?** | `<filtering>true/false</filtering>` | Filter only text metadata. |
| **Which extensions stay unfiltered if a resource set filters?** | `nonFilteredFileExtensions` | Add `pdf`, `bin` as a secondary safeguard. |
| **What encoding applies to filtered text files?** | `encoding`, `propertiesEncoding` | Choose UTF-8 for general text; note ISO-8859-1 for Java `Properties` via `InputStream`. |
| **Which files does JAR Plugin put from `classesDirectory` into the JAR?** | JAR Plugin `includes`/`excludes` | Final check against sensitive paths in staging. |
| **Which files enter CI/Docker artifacts?** | CI publication, Dockerfile, Assembly/Shade, distribution configs | Audit each output artifact separately. |

If a file is a secret, **do not copy it to staging**, even with filtering off. If it is a public binary, **copy it without filtering**. If it is public text metadata needing version substitution, **filter it after restricting the input file set**.

### Why is an allowlist usually safer than a denylist?

A denylist alone:

~~~xml
<excludes>
    <exclude>**/.env</exclude>
    <exclude>**/*.pem</exclude>
</excludes>
~~~

can miss new filenames like `prod.credentials.json`, `vault-export.txt`, or backup files. The snippet above is only an **illustrative configuration inside a `<resource>`** and is unsafe if everything else is copied by default.

An **allowlist** accepts only resources with a known purpose. For example, `config/app.properties` (public metadata) is filtered; images in `assets/public/` are copied verbatim. A file named `config/admin-token.properties` not on the allowlist will not follow the declared copy paths.

However, an allowlist **does not inspect file contents automatically**. If someone puts a secret into `config/app.properties`, that allowed file will still leak it. Thus you also need **content review, secret scanning, and artifact inspection**.

## 5. Source layout: separating public resources and private configuration

An easily auditable layout:

~~~text
resource-guard-demo/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/vn/example/resources/ResourceCheck.java
│   │   ├── resources-filtered/
│   │   │   └── config/app.properties       (public text metadata)
│   │   └── resources/
│   │       └── assets/public/              (public binaries; optional)
│   └── test/
│       └── java/vn/example/resources/ResourceCheckTest.java
└── tools/
    ├── CreateFixture.java                 (tool to generate binary sample)
    └── ArtifactAudit.java                 (inspects output JAR)
~~~

Here:

- **`resources-filtered`** contains only text files permitted to undergo token replacement. Only `config/app.properties` is in the filtering allowlist.
- **`resources/assets/public`** is reserved for binary files approved for distribution; the POM restricts extensions and paths.
- **`tools/`** sits outside `src/main/resources`, so the inspection tools' own source code is not copied as a resource.
- **No directory with real secrets exists in the example.** Do not create real private keys or `.env` files in the source tree for testing.

**Runtime secrets** should live in the deployment environment or a controlled secret store, such as process environment variables or a credential provider. Naming something an environment variable does not automatically make it secure; you still must control logs, permissions, lifecycles, and avoid printing values to stdout.

## 6. Complete Java 17 POM: filter allowed text, copy binaries unfiltered

Below is a **runnable POM** for Maven 3.9+ and JDK 17 with pinned Maven Plugin versions. `config/app.properties` is public metadata; images/PDFs/binary fixtures (if present) are copied unfiltered.

### `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>resource-guard-demo</artifactId>
    <version>1.0.0</version>
    <name>Resource Guard Demo</name>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <!-- Filter only public text metadata -->
            <resource>
                <directory>src/main/resources-filtered</directory>
                <filtering>true</filtering>
                <includes>
                    <include>config/app.properties</include>
                </includes>
            </resource>

            <!-- Public binaries: copy bytes verbatim; do not filter -->
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
                <includes>
                    <include>assets/public/*.png</include>
                    <include>assets/public/*.jpg</include>
                    <include>assets/public/*.pdf</include>
                    <include>assets/public/fixture.bin</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                    <!-- Properties.load(InputStream) uses ISO-8859-1 -->
                    <propertiesEncoding>ISO-8859-1</propertiesEncoding>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                    <nonFilteredFileExtensions>
                        <nonFilteredFileExtension>pdf</nonFilteredFileExtension>
                        <nonFilteredFileExtension>bin</nonFilteredFileExtension>
                    </nonFilteredFileExtensions>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <!-- Additional filename block at the JAR layer, not a replacement for the allowlist -->
                    <excludes>
                        <exclude>**/.env</exclude>
                        <exclude>**/.env.*</exclude>
                        <exclude>**/*.pem</exclude>
                        <exclude>**/*.key</exclude>
                        <exclude>**/*.p12</exclude>
                        <exclude>**/*.jks</exclude>
                    </excludes>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**What does this POM guarantee in the example's default build flow?**

1. The Maven Resources Plugin selects only `config/app.properties` to filter from `src/main/resources-filtered`.
2. Selected files in `src/main/resources/assets/public/` are copied **unfiltered**, even with `.bin` or `.pdf` extensions.
3. Arbitrarily placed `.env`, `config/secret.properties`, or `credentials.json` files in `src/main/resources` **do not match the allowlist above**, so **they are not copied by these two resource entries**.
4. The JAR Plugin adds a **filename-based exclusion layer** for certain sensitive file types in case they enter `classesDirectory` from another source. This is only a secondary safeguard, insufficient if a secret is named `app.properties` or sits inside another file.
5. `<filtering>true</filtering>` applies only to the first resource set. The `nonFilteredFileExtensions` list in plugin configuration is a **secondary layer** when a resource set filters; it does not decide which files get copied and does not replace `<filtering>false</filtering>`.
6. **JAR Plugin excludes are evaluated relative to `classesDirectory`**, i.e. relative to paths inside the output, not directly from the Git repository root.
7. If the project has a parent, profile, or other plugins that copy files into `target/classes` or build a different JAR/WAR, the results must be re-verified; this POM cannot guarantee safety for external pipelines.

**Why `propertiesEncoding=ISO-8859-1`?** The example reads the file with `java.util.Properties.load(InputStream)`, which by specification uses ISO-8859-1. All values in the sample file are ASCII, so there are no encoding issues. With `ResourceBundle` in Java 9+ or other UTF-8 text readers, encoding rules may differ; do not copy one encoding configuration across every project without considering how the program reads properties.

**Why use only `@` as the delimiter?** The example only needs `@project.name@` and `@project.version@`. Disabling default delimiters avoids accidentally processing `${...}` intended for an application framework. This reduces substitution risk; it **is not a mechanism to prevent secret leaks if the content already holds secrets**.

## 7. Filterable properties file and exact result

Create **src/main/resources-filtered/config/app.properties**:

~~~properties
app.name=@project.name@
app.version=@project.version@
app.kind=public-metadata
~~~

After Maven runs `process-resources`, the file is created at:

~~~text
target/classes/config/app.properties
~~~

with the expected content:

~~~properties
app.name=Resource Guard Demo
app.version=1.0.0
app.kind=public-metadata
~~~

All values are **non-sensitive**. They should be information you are completely comfortable letting anyone who downloads the JAR inspect. `project.name` and `project.version` come from the POM.

Note that `@project.name@` is replaced only when **the resource entry actually has `filtering=true`** and the `@` delimiter is supported/configured. If the file still contains the raw token after building, check the `resources` entries, profiles, plugin version, and input/output paths.

## 8. Java 17 program reading the filtered resource

Create **src/main/java/vn/example/resources/ResourceCheck.java**:

~~~java
package vn.example.resources;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class ResourceCheck {
    private ResourceCheck() {
    }

    public static Properties readPublicMetadata() throws IOException {
        Properties properties = new Properties();

        try (InputStream in = ResourceCheck.class.getResourceAsStream(
                "/config/app.properties")) {
            if (in == null) {
                throw new IOException("Missing public resource: config/app.properties");
            }
            properties.load(in);
        }

        return properties;
    }

    public static void main(String[] args) throws IOException {
        Properties metadata = readPublicMetadata();
        System.out.println("App: " + metadata.getProperty("app.name"));
        System.out.println("Version: " + metadata.getProperty("app.version"));
        System.out.println("Kind: " + metadata.getProperty("app.kind"));
    }
}
~~~

The program reads **only public metadata** via the classloader; it requires no network connection or secrets. The `.properties` file resides at `/config/app.properties` on the classpath after `process-resources`.

### Automated test for allowed content

Create **src/test/java/vn/example/resources/ResourceCheckTest.java**:

~~~java
package vn.example.resources;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.util.Properties;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ResourceCheckTest {
    @Test
    void resourceContainsOnlyExpectedPublicMetadata() throws IOException {
        Properties properties = ResourceCheck.readPublicMetadata();

        assertEquals("Resource Guard Demo", properties.getProperty("app.name"));
        assertEquals("1.0.0", properties.getProperty("app.version"));
        assertEquals("public-metadata", properties.getProperty("app.kind"));
        assertEquals(3, properties.size());
    }
}
~~~

This test verifies that **the three public keys** are filtered correctly and that no fourth key exists in the sample file. However, it **does not automatically inspect every entry in the JAR**, does not detect secrets embedded in another allowlisted file, and does not replace a CI secret scanner. Artifact inspection is handled separately in section 11.

## 9. Building, running the program, and inspecting the JAR

From `resource-guard-demo/`:

~~~bash
mvn --version
mvn -B clean verify
java -cp target/classes vn.example.resources.ResourceCheck
~~~

When Maven/JDK/repositories are valid and you have created the files from sections 7–8, the **exact stdout of the final Java command alone** is:

~~~text
App: Resource Guard Demo
Version: 1.0.0
Kind: public-metadata
~~~

`mvn clean verify` runs `process-resources`, compile/test, package, and verify according to `jar` packaging; it **does not automatically run `ResourceCheck.main`**. The `java -cp ...` command prints the three lines above.

Use the JDK `jar` tool to inspect entries in the artifact:

~~~bash
jar tf target/resource-guard-demo-1.0.0.jar
~~~

Important entries that **must be present** include:

~~~text
config/app.properties
vn/example/resources/ResourceCheck.class
~~~

The JAR also contains `META-INF` and other metadata; **do not compare the entire `jar tf` output against just those two sample lines**. If you have created the binary fixture or public images, entries under `assets/public` will appear as well.

You can inspect metadata inside the JAR using an archive tool capable of opening text entries; do not look only at the source file that still contains `@project.name@`, because the artifact holds the **filtered copy**.

### Why run `clean` before auditing?

If an earlier build copied `config/secret.properties` into `target/classes`, and you then edit the POM to exclude that file and run `mvn package` **without `clean`**, the stale file can remain in staging and the new JAR will still include it. Running **`mvn clean verify` before inspecting** eliminates most stale outputs under `target`.

**Do not conclude it is safe simply because you added an `exclude` to the POM without running a clean build and inspecting the actual artifact.**

## 10. Binary file experiment: generating bytes and proving they are unchanged

Binaries can be images, fonts, archives, PDFs, or system-generated blobs. To verify byte-for-byte integrity without downloading images or copying secrets, we create a **completely public dummy `.bin` fixture**.

Create **tools/CreateFixture.java** (standalone, outside `src/main/java`):

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

public final class CreateFixture {
    public static void main(String[] args) throws Exception {
        Path output = Path.of("src/main/resources/assets/public/fixture.bin");
        Files.createDirectories(output.getParent());

        byte[] bytes = {0, 64, (byte) 0xFF, 10, 0, 35, 0, 13};
        Files.write(output, bytes);

        System.out.println("Binary fixture ready: " + bytes.length + " bytes");
    }
}
~~~

With JDK 17, you can run Java in **single-file source** mode:

~~~bash
java tools/CreateFixture.java
mvn -B clean verify
~~~

**Exact stdout of the first Java command:**

~~~text
Binary fixture ready: 8 bytes
~~~

Because the POM has `<include>assets/public/fixture.bin</include>` in an **unfiltered resource**, Maven copies it byte-for-byte to:

~~~text
target/classes/assets/public/fixture.bin
~~~

and places it into the JAR. You can compare the SHA-256 hashes between the source file and the staging file:

**Linux/macOS:**

~~~bash
shasum -a 256 src/main/resources/assets/public/fixture.bin
shasum -a 256 target/classes/assets/public/fixture.bin
~~~

**Windows PowerShell:**

~~~powershell
Get-FileHash src\main\resources\assets\public\fixture.bin -Algorithm SHA256
Get-FileHash target\classes\assets\public\fixture.bin -Algorithm SHA256
~~~

**The two hashes must match** if copying did not alter bytes. The specific hash values are computed from the actual files; never fabricate a checksum and ask readers to match it.

A real application `.bin` file **must only be packaged once confirmed to be public**. Keystores, private keys, or database backups must not be placed into `assets/public` just because they are binaries.

## 11. Auditing the JAR after packaging with a small Java program

You must inspect the **final artifact**, because files can enter `target/classes` from other plugin executions, generated resources, parent profiles, or CI steps. The tool below **checks only for suspicious entry names and the presence of metadata**; it does not pretend to be a complete secret scanner.

Create **tools/ArtifactAudit.java** (single-file source, not packaged by Maven into the main JAR):

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Locale;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;

public final class ArtifactAudit {
    private static boolean suspicious(String path) {
        String n = path.toLowerCase(Locale.ROOT);
        String base = n.substring(n.lastIndexOf('/') + 1);

        return base.equals(".env")
                || base.startsWith(".env.")
                || base.endsWith(".pem")
                || base.endsWith(".key")
                || base.endsWith(".p12")
                || base.endsWith(".jks")
                || base.contains("credential")
                || n.contains("/private/")
                || n.contains("/secrets/");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Provide a JAR path");
        }

        try (JarFile archive = new JarFile(args[0])) {
            if (archive.getEntry("config/app.properties") == null) {
                throw new IllegalStateException("Public metadata missing");
            }

            for (JarEntry entry : java.util.Collections.list(archive.entries())) {
                if (suspicious(entry.getName())) {
                    throw new IllegalStateException(
                            "Suspicious archive entry: " + entry.getName());
                }
            }

            Path original = Path.of(
                    "src/main/resources/assets/public/fixture.bin");
            JarEntry binary = archive.getJarEntry("assets/public/fixture.bin");

            if (Files.exists(original)) {
                if (binary == null) {
                    throw new IllegalStateException("Binary fixture missing");
                }
                try (var in = archive.getInputStream(binary)) {
                    if (!Arrays.equals(Files.readAllBytes(original),
                            in.readAllBytes())) {
                        throw new IllegalStateException("Binary bytes changed");
                    }
                }
            }
        }

        System.out.println("Artifact audit OK");
    }
}
~~~

After `mvn -B clean package`, run:

~~~bash
java tools/ArtifactAudit.java target/resource-guard-demo-1.0.0.jar
~~~

If `config/app.properties` is present, no entries match the listed sensitive name patterns, and the fixture was copied byte-for-byte (if present), **exact stdout**:

~~~text
Artifact audit OK
~~~

If a suspicious entry name appears or the fixture is missing/modified, the program throws an exception and the Java process exits with a non-zero code, allowing CI to fail the audit step.

**A very important limitation:** a secret could sit inside `config/app.properties`, a `public.json` file, or image metadata **without a suspicious entry name**. This tool is only an example checking filenames and binary bytes; **it does not replace content scanning, access controls, and input data review**.

Do not print the full content of an entry containing a secret to CI logs when an audit fails; even filenames can sometimes be sensitive, so real policies should govern what gets reported.

## 12. Misconfiguration: filtering the entire `resources` directory

A common anti-pattern:

~~~xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
        </resource>
    </resources>
</build>
~~~

This is an **illustrative POM snippet; do not use it in place of the safe POM in section 6**. It can put every source file in the directory into `target/classes` and attempt to filter files not on the automatically skipped binary extensions list. If the directory contains `backup.zip`, `report.pdf`, `credentials.json`, and `.env`, there are two problems:

- Binary files outside the exception list can be altered or mis-filtered.
- Secret files can be copied/packaged even if not filtered.

Adding `nonFilteredFileExtensions` partially addresses the **binary risk**, but **does not solve the secret inclusion risk**.

### The fallacy: "turning off filtering makes it safe"

~~~xml
<resource>
    <directory>src/main/resources</directory>
    <filtering>false</filtering>
</resource>
~~~

A broad copy configuration like this preserves bytes, so if the source contains a secret, the secret is copied verbatim. **This is a data distribution mistake**, not an encoding bug.

### The fallacy: "blocking in the JAR Plugin is enough"

If a secret resource has already entered `target/classes`, the JAR Plugin might omit certain files from the JAR, yet the secret can still leak via:

- `target/classes` uploaded as a CI artifact.
- Dockerfile `COPY target/ ...` or broad Assembly/ZIP packaging.
- Another plugin building a WAR or shaded JAR from the output.
- Build logs, reports, caches, or backup files.

It is best to **keep secrets out of inputs that Maven can copy**. JAR exclusion is a last line of defense, not the sole protective layer.

## 13. `nonFilteredFileExtensions`: useful but narrow in scope

When technical reasons require keeping both text and binaries in one filtered resource set, the Maven Resources Plugin lets you specify **additional** extensions to skip filtering:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <nonFilteredFileExtensions>
            <nonFilteredFileExtension>pdf</nonFilteredFileExtension>
            <nonFilteredFileExtension>bin</nonFilteredFileExtension>
        </nonFilteredFileExtensions>
    </configuration>
</plugin>
~~~

This is a **plugin snippet** to place in `build/plugins` of a real POM. The Maven Resources Plugin already skips binary filtering by default for `jpg`, `jpeg`, `gif`, `bmp`, and `png` in documented versions; this snippet **adds** `pdf` and `bin`.

Understand three limitations:

1. **The list is extension-based.** If a binary file has a non-standard extension or a text file uses `.bin`, behavior may not match intent.
2. **It only skips filtering.** A `.pdf` selected for copying still enters the artifact; if the PDF holds sensitive data, it remains dangerous.
3. **It does not replace resource separation.** In projects with manageable structure, using a dedicated filtered resource directory and a separate unfiltered resource set makes reviews much easier.

For security-sensitive binary formats like `.p12`/`.jks`, **do not use `nonFilteredFileExtensions` to "legitimize" packaging them**. Keep such files out of artifacts if they contain keys/secrets.

## 14. `.properties` encoding and delimiters can cause subtle errors

### Encoding

The Maven Resources Plugin uses `encoding` to read/write filtered resources, usually defaulting from `project.build.sourceEncoding`. For Java Properties, loading behavior varies:

- `Properties.load(InputStream)` uses **ISO-8859-1** by specification, with out-of-range characters typically escaped as `\uXXXX`.
- `Properties.load(Reader)` uses the encoding of the `Reader` chosen by the application.
- `ResourceBundle` in Java 9+ behaves differently regarding encoding than in Java 8; consult the JDK documentation for your target runtime.

Section 6's example sets `propertiesEncoding=ISO-8859-1` with ASCII-only files, avoiding decoding errors. If the system needs Vietnamese text in properties, **design the encoding and reader intentionally**, rather than switching everything to UTF-8 while code still uses `Properties.load(InputStream)` on UTF-8 bytes.

### Delimiters

The Resources Plugin can use `${...}` and `@...@` delimiters. If a file contains placeholders for Spring or another framework, overly broad filtering can accidentally replace them.

For example, an application config containing a runtime placeholder:

~~~properties
service.url=${SERVICE_URL}
~~~

If Maven filtering also matches `${...}`, the placeholder could be replaced with a build-time property or left alone depending on configuration/values. **Do not rely on chance.** When you only want to replace Maven metadata, use a dedicated delimiter (such as `@project.version@`) and `useDefaultDelimiters=false` as in the sample POM.

**Do not use delimiters to inject real tokens into a JAR.** Anyone can open a JAR and read resource files. Even if a secret is supplied via `-Dsecret=...`, filtering embeds it into the artifact and exposes it via command lines, logs, and caches. Supply credentials at **runtime** or through proper secret infrastructure.

## 15. `.gitignore`, Maven excludes, and secret scanners solve different layers

| Measure | What does it protect? | What does it NOT protect? |
| --- | --- | --- |
| **`.gitignore`** | Prevents Git from tracking untracked files matching patterns. | Does not stop Maven from reading files, does not untrack already-tracked files, and does not remove files from JARs. |
| **Maven resource allowlist** | Limits which files are copied to `target/classes` by configured resource entries. | Does not scan allowed files' contents; does not govern other plugins or Docker. |
| **`<filtering>false>`** | Prevents altering bytes of selected files. | Does not prevent files from being packaged. |
| **`nonFilteredFileExtensions`** | Skips filtering for specified extensions when filtering runs. | Does not exclude files from the artifact, does not prevent secret leaks. |
| **JAR Plugin `<excludes>`** | Removes matching paths from `classesDirectory` when that goal builds the JAR. | Does not delete files from source or `target/classes`, does not automatically protect WAR/Docker/ZIP. |
| **Secret scanner** | Can detect many token/private key patterns in content/code/artifacts. | Cannot guarantee catching every secret, encrypted binary data, or unfamiliar patterns. |
| **Artifact inspection** | Confirms final packaged files, paths, and bytes. | Does not prove absence of secrets if checking only filenames/types. |
| **Secret manager/runtime injection** | Reduces the need to embed secrets in source or build output. | Still requires protecting logs, access policies, lifecycle, and runtime memory. |

**Note on `.gitignore`:** files already tracked by Git do not disappear from history or the index just because you add an ignore pattern. If a secret was ever committed or published in an artifact, treat it as an incident: **revoke/rotate credentials**, restrict access, and address published releases and history per security procedures; merely deleting the file in a new commit is insufficient.

**Avoid testing with a real secret:** use dummy fixtures or clearly fake tokens, because even tests "to see if it leaks into the JAR" can leave logs, caches, or artifacts containing the secret.

## 16. Maven test resources, generated resources, profiles, and multi-module builds

### Test resources also need rules

By default, Maven uses `src/test/resources` and `target/test-classes` for tests. They do not automatically go into the main artifact, but profiles, custom packaging, or CI uploads can change that. Test fixtures should contain **non-sensitive dummy data**. If tests need real keys or connection credentials, use a test secret store and isolated environment rather than committing or packaging real keys.

### Generated resources can bypass an incorrect allowlist

Plugins such as code generators, templating plugins, AntRun, or custom executions can generate resources into a directory that Maven then copies and packages. If a file containing secrets is generated into `target/generated-resources` and the build adds that directory under `<resources>`, the file can end up in the output.

**Security thinking cannot stop at `src/main/resources`.** Inventory every resource directory in the **effective POM**, every plugin execution that creates/copies files, and every pipeline stage responsible for publishing.

### Profiles can change configuration

A `dev` profile might add filtered resources or config files; a `prod` profile might differ. If CI runs `-Pprod`, inspect the effective POM and artifact of **that profile**; auditing the default build does not prove other profiles are safe.

Avoid an attractive profile named `release` that silently adds a `<resource>` pointing to a directory of secrets. If environment-specific configuration is needed, package identical public resources and inject secrets at runtime.

### Multi-module builds

Each module can have different resource sets and packaging (`jar`, `war`, `pom`). A parent can manage plugin versions and config, while children override or merge resources. When auditing, inspect the **artifact of every module** your organization releases, not just a parent or root JAR.

A module holding public binaries and another holding generated resources should not share entire resource directories via broad relative paths; that complicates auditing and can pull in unexpected data.

## 17. JAR, WAR, Shade, Assembly, Docker, and CI artifacts

A Java application can produce several output formats:

- **Standard JAR:** The JAR Plugin usually pulls compiled classes and resources from `target/classes`.
- **WAR:** Web resources can come from `src/main/webapp`, `WEB-INF/classes`, and dependency JARs; also check web resources and WAR Plugin config.
- **Shade/Assembly:** Can merge dependency resources, license files, service descriptors, or copy directories outside main sources. Resources Plugin excludes **do not automatically govern all Shade/Assembly inputs**.
- **Docker/OCI images:** A Dockerfile using `COPY .` or `COPY target/` can include files excluded from the JAR; `.dockerignore`, multi-stage builds, and image inspection each play a role.
- **CI artifacts/caches:** Pipelines may upload `target/`, test reports, or workspace snapshots. Secrets in these outputs remain dangerous even if the main JAR is clean.
- **Source JARs:** Some Source Plugin configurations package sources and accompanying files; inspect source artifacts separately.

**Conclusion:** artifact auditing must cover **every actual distribution format**: JAR/WAR/ZIP/image, test artifacts, and CI uploads. No single `<exclude>` ensures every packaging tool across the entire pipeline honors the same filter.

## 18. Verifying that secrets are not filtered into public configs

Maven property interpolation can pull values from the POM, user properties, filter files, and other sources. Passing `-Ddb.password=...` and filtering it into `.properties` is dangerous because it can expose:

- Values inside `target/classes/config/...`.
- Contents of JAR/WAR/images.
- Build logs or debug logs.
- Local/shared caches and artifact repositories after deployment.
- Process command lines or build metadata.

**A good POM never sets secrets as properties to bake into a release.** Public config files may reference **runtime variable names**, without filling in real values:

~~~properties
storage.mode=runtime-configured
storage.endpoint=configure-at-deployment
~~~

This is illustrative text **without credentials**, not a complete production application configuration. Specific environment variable names and secret injection mechanisms belong to the runtime application/infrastructure; avoid printing values when reading them.

If an application truly requires per-environment configuration, consider config files mounted externally by orchestration, a secret manager API, or environment variables with access policies. Secrets can still leak through logs and overly broad permissions; runtime injection mitigates one class of risk and does not replace security practices.

## 19. Common errors and how to handle them

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| PDF or `.bin` file corrupted after build | Included in a `filtering=true` resource set without excluding the extension. | Move to `<filtering>false>`; compare source and output hashes. |
| Image still corrupted even though PNG is skipped by default | File is not actually a PNG, another custom plugin modified it, or a packaging/runtime bug occurred. | Compare bytes in source, `target/classes`, and inside the JAR; inspect all plugin executions. |
| `.env` appears in `target/classes` | Broad resource copy or another plugin copied it. | Inspect effective resources/executions, switch to an allowlist, clean build. |
| `.env` not in Git, yet present in JAR | `.gitignore` does not control Maven resource copying. | Remove/move out of resource inputs; block via allowlist and audit artifact. |
| Secret absent from JAR, yet present in CI artifact | Pipeline uploads `target/` or broad workspace. | Fix CI uploads and inspect all related artifacts/caches. |
| Token appears inside `config/app.properties` | Filter pulled secret value from POM, filters, or `-D`. | Stop embedding, rotate token if exposed, inject at runtime, scan artifacts. |
| Framework `${VAR}` replaced wrongly | Maven filtered using the same delimiter as the app. | Use dedicated `@` delimiter and `useDefaultDelimiters=false`; check output. |
| `@project.version@` stays literal after build | Wrong resource directory, file unfiltered, or different delimiter config. | Check effective POM, Resources Plugin logs, and `target/classes` files. |
| Vietnamese text in `.properties` renders incorrectly | Filter encoding mismatches how `Properties.load`/`ResourceBundle` reads it. | Distinguish `propertiesEncoding`, `InputStream` vs. `Reader`, and Java version. |
| File removed from resource allowlist still appears in JAR | Stale output from an earlier build or another plugin left it in staging. | Run `mvn clean verify`, check what produced the file, run `jar tf`. |
| Tests pass, yet production lacks resource | Resource exists only in `testResources` or another profile. | Check `target/classes`, actual JAR, and runtime classpath. |
| `java -jar` fails to run | Missing `Main-Class` in manifest; unrelated to resource safety. | Use `java -cp ... Main` as in the example or configure an executable JAR properly. |
| JAR is clean, yet WAR/Shade/Docker contains secret | Each packaging plugin has its own inputs/rules. | Inspect WAR/Shade/Assembly/image/CI artifacts separately. |
| Filename-only audit passes, yet a secret leaks | Secret sits in a public file with an unsuspicious name or binary metadata. | Add content-based secret scanning and data review; do not rely on a single check. |

**If a real credential is found inside an already-released artifact**, do not merely "delete it from source and rebuild." Assess the incident, **revoke/rotate the secret**, retract the affected artifact if supported by policy/systems, audit who downloaded it, and prevent recurrence. Never paste credentials into issues or chats for troubleshooting.

## 20. CI workflow for controlling resources and artifacts

A pipeline for this example can be structured as:

1. Build the project from reviewed source.
2. Use pinned JDK/Maven/Plugin versions and trusted repositories.
3. Run `mvn clean verify` to eliminate stale output risks.
4. Run **ArtifactAudit.java** on each JAR/variant to be released.
5. Run an appropriate secret scanner **on both source and output artifacts**; do not print secret values to logs.
6. Compare hashes of critical binary fixtures/assets if byte-for-byte fidelity is required.
7. Publish artifacts only after all required checks pass.
8. Inspect CI artifacts, container images, and BOMs/distributions if the pipeline produces them.

Example commands for **Linux/macOS or Windows with JDK 17/Maven on PATH**:

~~~bash
mvn -B -ntp clean verify
java tools/ArtifactAudit.java target/resource-guard-demo-1.0.0.jar
~~~

On Windows PowerShell, both commands are also valid; just ensure you run from the project root containing `pom.xml` and `tools/`.

**You do not need to create a real secret file to prove CI blocks it.** Unit tests can use a dummy filename `.env.example` or a fixture with non-sensitive text to verify rules. Note that the JAR audit here intentionally fails when `.env.example` appears because it treats `.env.*` as suspicious; adjust audit rules to match organizational policy after review.

A high-quality pipeline should emit **actionable warnings** (which artifact violated, at which stage) without exposing credential contents. Scanners can have false positives/negatives, so establish a review and time-bound exception process rather than disabling checks wholesale.

### CI checks per module

In a multi-module reactor, `mvn clean verify` can produce multiple artifacts. Run filename/byte checks on **every released JAR/WAR**; if different modules produce different artifact formats, the audit tool must understand those formats. **Do not inspect only a demo module's JAR and assume the entire repository is clean.**

## 21. Pre-release POM review checklist

1. **List every resource directory** in the effective POM, including inherited profiles and generated resources.
2. **Enable filtering only for text that genuinely needs substitution**; do not enable it across all of `src/main/resources` if binaries are present.
3. **Use an input allowlist** for files permitted into `target/classes`/artifacts, preferring a separate `resources-filtered` root.
4. **Place public binaries in a `filtering=false` resource set**; add `nonFilteredFileExtensions` if a filtered resource set must be used.
5. **Never keep real secrets in source/resources/test fixtures**; supply them from a runtime secret manager or protected environment.
6. **Verify encoding** for `.properties`, XML/JSON/YAML, and the Java APIs that read them.
7. **Restrict delimiters** to avoid replacing runtime framework placeholders.
8. **Use verified Maven Resource/JAR/Compiler/Surefire Plugin versions**; do not rely arbitrarily on old defaults.
9. **Run a clean build**, inspect `target/classes`, and open the real JAR with `jar tf`.
10. **Compare binary bytes** across source, staging, and JAR when immutability is required.
11. **Scan contents for secrets**, not just filenames; scan both release artifacts and CI outputs.
12. **Inspect WAR/Assembly/Shade/Docker/source JARs** according to actual packaging methods.
13. **Review `.gitignore`**, without treating it as a packaging blocker.
14. **Do not log secrets/filter properties** when running Maven with `-X`; restrict access to logs and artifacts.
15. **If a secret is accidentally released**, rotate/revoke it per incident response, rather than merely deleting the file in a new commit.

## 22. Hands-on exercises

**Exercise 1 — filtered resources.** Create `pom.xml`, `ResourceCheck.java`, `ResourceCheckTest.java`, and `config/app.properties` following sections 6–8. Run `mvn clean verify`, then `java -cp target/classes vn.example.resources.ResourceCheck`; match the three exact stdout lines.

**Exercise 2 — public binaries.** Add `tools/CreateFixture.java`, run Java to generate the 8-byte file, then rebuild. Compare the SHA-256 hashes of the source and `target/classes` before inspecting the JAR. Explain why the `.bin` fixture needs an unfiltered resource set.

**Exercise 3 — JAR inspection.** Run `jar tf target/resource-guard-demo-1.0.0.jar`; locate `config/app.properties` and the `ResourceCheck` class, plus `assets/public/fixture.bin` if created. Run `ArtifactAudit.java` and confirm `Artifact audit OK`.

**Exercise 4 — comparing the anti-pattern.** On an experimental branch with no sensitive data, replace `resources` with a single broad copy entry and `filtering=true`; use the public binary fixture to observe the risk of byte alteration, without claiming every file corrupts (some extensions are protected by the plugin).

**Exercise 5 — dummy secret audit.** Create a file named `.env` with *completely fake, non-sensitive* content in a test environment and verify why the allowlist does not copy it. Do not do this in a repo or production cache containing real credentials.

**Exercise 6 — profiles/packaging.** Inspect the effective POM of a project with a release profile, identify every copied source directory, and compare the real artifact against the default build. Find every point that could copy extra resources into `target/classes` or an image.

**Exercise 7 — design decision.** Given four files: `config/app.properties` containing a public app name; public `assets/logo.png`; `keystore.p12` containing a private key; and confidential `report.pdf`. Decide which should be filtered, which copied byte-for-byte, and which **must not be packaged**, then explain why "do not filter binaries" is not a complete security policy.

### Summary

**There are two independent decisions:** *(1) which files enter the artifact, and (2) which files go through text filtering*. With Maven, **filter only public metadata**, **copy public binaries byte-for-byte**, and **keep secrets off packaging paths**. Use allowlists in `build/resources`, separate resource paths, and verify using clean builds, `jar tf`, binary hashes, and real secret scanning.

`nonFilteredFileExtensions` addresses **binary corruption**, not **secret leakage**. `.gitignore` manages Git, not Maven packaging. And **a clean JAR does not guarantee a clean WAR, Docker image, or CI artifact**. Always inspect the exact outputs being released.

### Official documentation

- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Apache Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [Apache Maven Resources Plugin — Binaries Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/binaries-filtering.html)
- [Apache Maven Resources Plugin — Including and Excluding Files and Directories](https://maven.apache.org/plugins/maven-resources-plugin/examples/include-exclude.html)
- [Apache Maven Resources Plugin — resources:resources](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html)
- [Apache Maven Resources Plugin — Filtering Properties Files](https://maven.apache.org/plugins/maven-resources-plugin/examples/filtering-properties-files.html)
- [Apache Maven Resources Plugin — FAQ](https://maven.apache.org/plugins/maven-resources-plugin/faq.html)
- [Apache Maven JAR Plugin — Including/Excluding Files](https://maven.apache.org/plugins/maven-jar-plugin/examples/include-exclude.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
