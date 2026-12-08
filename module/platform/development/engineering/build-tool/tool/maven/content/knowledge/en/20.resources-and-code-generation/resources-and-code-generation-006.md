# Separating Resources by Intended Use and Verifying Output in Maven

## 1. Problem: a file being in the repository does not mean it ends up in the right place at runtime

In Java, a **resource** is non-`.java` data accompanying a program: `.properties`, `.yaml`, `.json`, text files, SQL migrations, templates, images, public certificates, data models, or test fixtures. Some resources are **inputs to code generation**, some are **generated during the build**, and some need to be **packaged inside the JAR** for the program to read at runtime.

If everything is placed in one location and filtering is turned on for all of it, many problems occur:

- Fixtures containing test data accidentally enter the production JAR.
- A binary file is treated as text for placeholder replacement, corrupting its bytes.
- A config file that should replace `@project.version@` remains unchanged because filtering is off.
- Framework `${...}` variables are unexpectedly replaced by Maven.
- Generated files appear too late, after Maven has already copied resources.
- Unit tests pass because the test classpath contains a file that the released JAR does not include at all.
- Filesystem paths like `src/main/resources/...` work in the IDE but fail once packaged into a JAR.
- Configs containing secrets are embedded in the artifact and distributed outside allowed environments.

**Goal:** distinguish **main resources**, **test resources**, **generated resources**, **source code**, and **binary assets**; configure copying and filtering for the intended purpose; trace the path from source to output; and verify via the Maven lifecycle, test classpath, JAR, and actual JVM runtime.

## 2. Resource flow map by category

For a standard Java Maven project using `jar` packaging:

```text
src/main/java/*.java
        │ compiler:compile
        ▼
target/classes/*.class ───────────────────────────────────┐
                                                         │
src/main/resources/**                                    │
        │ resources:resources (process-resources)        │
        ▼                                                │
target/classes/** ───────────────────────────────────────┤
                                                         │ jar:jar (package)
generated resources (if registered in project.resources) │
        │ resources:resources                            │
        ▼                                                │
target/classes/** ───────────────────────────────────────┘
                                                         ▼
                                              target/<artifact>.jar

src/test/java/*.java
        │ compiler:testCompile
        ▼
target/test-classes/*.class ──────┐
                                  │ Surefire test classpath
src/test/resources/**             │
        │ resources:testResources │
        ▼                         │
target/test-classes/** ───────────┘

The test classpath usually also sees target/classes and test dependencies.
However, target/test-classes is NOT packaged into the default main JAR.
```

This is a **logical diagram**, not verbatim Maven logs. The key flows are:

- `src/main/resources` → `target/classes` → main JAR (under default jar configuration).
- `src/test/resources` → `target/test-classes` → test runtime classpath, **not** the main JAR.
- `target/generated-resources/...` → `target/classes` **only if** a generator creates the files and Maven is instructed to copy that directory.
- `src/main/java` and `src/test/java` are compiled by the Compiler Plugin, **not** copied by the Resources Plugin as runtime Java source.

### 2.1. Directory conventions to understand properly

| Data category | Common input location | Expected output | In main JAR? |
| --- | --- | --- | --- |
| Production default configuration | `src/main/resources/config/app.properties` | `target/classes/config/app.properties` | Yes |
| Production message templates / text resources | `src/main/resources/messages/welcome.txt` | `target/classes/messages/welcome.txt` | Yes |
| Images, fonts, or binary assets | `src/main/resources/assets/logo.png` | `target/classes/assets/logo.png` | Yes, if configured to copy |
| Test-only fixtures | `src/test/resources/fixtures/input.txt` | `target/test-classes/fixtures/input.txt` | **No**, by default |
| Test-only configs | `src/test/resources/test-config/...` | `target/test-classes/test-config/...` | **No**, by default |
| Generator-produced resources | `target/generated-resources/demo/generated/build.txt` | `target/classes/generated/build.txt` | Yes, if root is registered/copied |
| Generated Java sources | `target/generated-sources/.../*.java` | Classes in `target/classes` after compile | Compiled classes can enter JAR; `.java` sources are not copied by default |
| Operational files needed outside artifact | Environment/deployment config directory | External files supplied by launcher/container | Not necessarily; typically **should not** be embedded |

**Resource paths are preserved relative to the directory root.** For example, if the root is `src/main/resources`, `config/app.properties` gets the path `config/app.properties` in `target/classes` and the JAR. Mistakenly setting the directory root to `src/main/resources/config` copies the file to `app.properties` at the output root, causing the application's `/config/app.properties` lookup to fail.

## 3. Main resources and test resources serve two different lifecycles

Maven uses two configuration sections in the POM:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
        </resource>
    </resources>
    <testResources>
        <testResource>
            <directory>src/test/resources</directory>
        </testResource>
    </testResources>
</build>
```

This is a **POM snippet**, not a complete file. With the standard layout, Maven already defines default values for these directories; you only need to declare them explicitly when changing policy, filtering, includes/excludes, or adding paths.

- **`resources:resources`** belongs to the Maven Resources Plugin, invoked by the default lifecycle at `process-resources`, reading **`project.build.resources`** and defaulting to **`${project.build.outputDirectory}`**, usually `target/classes`.
- **`resources:testResources`** is invoked by the default lifecycle at `process-test-resources`, reading **`project.build.testResources`** and defaulting to **`${project.build.testOutputDirectory}`**, usually `target/test-classes`.

**Separating the two in the POM is different from merely naming two folders differently.** A test resource is truly test-only only when Maven is not configured to copy it into the main output, and vice versa.

### 3.1. Reasons not to put fixtures in main resources

A file containing fake accounts, test request/response payloads, error data, or debug dumps should not travel inside a production artifact unless truly required. If a fixture sits in `src/main/resources`, the JAR Plugin packages it with the product by default. A file being "only for testing" in the developer's mind **does not make Maven automatically exclude it**.

Placing fixtures in `src/test/resources` and accessing them on the test classpath is safer. After building, inspect the **actual JAR** rather than looking only at repository source folders.

### 3.2. Test resources can shadow main resources of the same name

In a test JVM, the classpath typically includes both `target/test-classes` and `target/classes`. If the same path—such as `config/app.properties`—exists in **both outputs**, the classloader may return the test version instead of the production one depending on the runner's classpath ordering.

This is sometimes used intentionally to override config during tests, but it risks tests passing against configs that differ from production. Prefer putting test resources under `fixtures/` or `test-config/`, or document the override mechanism clearly and verify the release classpath as well.

## 4. Filtering: substituting placeholders in text while keeping other files untouched

**Filtering** means the Maven Resources Plugin reads a resource as text and substitutes configured expressions with values from the project/filtering context. It is useful for data intentionally baked into the artifact, such as artifact name, version, non-sensitive channel, or a public environment label.

Example `src/main/resources/config/app.properties`:

```properties
app.name=@demo.displayName@
app.version=@project.version@
app.environment=@demo.environment@
```

If filtering is enabled for this file with delimiter `@...@` and the POM defines the matching properties, the processed output can be:

```properties
app.name=Resource Lab
app.version=1.0.0
app.environment=local
```

To avoid accidentally altering framework runtime variables, configure the Resources Plugin to **use only the `@` delimiter**, without enabling the default `${...}` delimiter:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <encoding>UTF-8</encoding>
        <propertiesEncoding>UTF-8</propertiesEncoding>
        <delimiters>
            <delimiter>@</delimiter>
        </delimiters>
        <useDefaultDelimiters>false</useDefaultDelimiters>
    </configuration>
</plugin>
```

**This is plugin configuration**; it does not enable filtering for every resource. Each `<resource>` or `<testResource>` has its own `<filtering>true/false</filtering>` setting.

### 4.1. Filter only the files that actually need substitution

Example main resources split into two groups:

```xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>true</filtering>
        <includes>
            <include>config/app.properties</include>
        </includes>
    </resource>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>false</filtering>
        <excludes>
            <exclude>config/app.properties</exclude>
        </excludes>
    </resource>
</resources>
```

The first group selects only `config/app.properties` for placeholder replacement. The second takes **the remaining files** without filtering. The two sets are deliberately disjoint to avoid copying a file twice under conflicting policies or overwriting output unpredictably.

A `messages/welcome.txt` file containing `@demo.displayName@` in the second group will **keep the placeholder literal**. That is the right outcome if the file is a runtime template or simply a literal message.

### 4.2. Why not filter binaries?

Filtering decodes bytes into characters and re-encodes them after substitution. Applying it indiscriminately to PNGs, ZIPs, PDFs, fonts, binary protobufs, or other non-text files can alter bytes or corrupt the file. Safe practices:

- Isolate text needing filtering into a `<resource filtering=true>` with explicit `includes`.
- Copy everything else with `filtering=false`.
- If you must filter across a broad group, use `nonFilteredFileExtensions` to protect known binary extensions, though extension filters should not replace proper resource categorization.
- When binary integrity matters, compare **checksums before and after copying** rather than checking only that the file exists.

Maven Resources Plugin 3.3.1 skips filtering by default for certain image extensions such as `jpg`, `jpeg`, `gif`, `bmp`, and `png` even inside filtered resources. Additional extensions can be added in plugin configuration, for instance:

```xml
<configuration>
    <nonFilteredFileExtensions>
        <nonFilteredFileExtension>zip</nonFilteredFileExtension>
        <nonFilteredFileExtension>pdf</nonFilteredFileExtension>
        <nonFilteredFileExtension>woff2</nonFilteredFileExtension>
    </nonFilteredFileExtensions>
</configuration>
```

This is an **additive snippet**, not a standalone file. In the demo below, we take the simplest and clearest approach: **separating filtered and unfiltered groups directly inside `<resources>`**.

### 4.3. Encoding: avoid corrupting Vietnamese characters

For UTF-8 text, the POM should declare:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

The Resources Plugin supports the `encoding` parameter for filtered text and `propertiesEncoding` (in supporting plugin versions) for `.properties` files. If an input file is UTF-8 yet the plugin or code decodes it with another encoding, Vietnamese diacritics can break.

Java's `java.util.Properties.load(InputStream)` traditionally reads as ISO-8859-1. If a `.properties` resource is actually saved in UTF-8, read it via `InputStreamReader(..., UTF_8)`; the hands-on example does this.

### 4.4. Preserving tokens for Spring or template engines

A Spring file may contain `${DB_HOST}` or `${application.port}` for framework resolution at runtime. If Maven filtering runs with default delimiters including `${...}`, Maven can touch these tokens or clash with application syntax.

Choose a Maven-only delimiter such as `@project.version@`, and set `useDefaultDelimiters=false` when appropriate. More importantly, **do not filter files that belong entirely to runtime configuration**. Never rely on "the property happens to be undefined right now so the token stays untouched" as a stable contract.

## 5. `includes`, `excludes`, and `targetPath`: controlling exact copy behavior

Components of a resource declaration:

| Element | Role | Example |
| --- | --- | --- |
| `directory` | Filesystem root to read files from | `src/main/resources` |
| `includes` | Paths/files permitted, relative to `directory` | `config/*.properties` |
| `excludes` | Paths/files to omit, relative to `directory` | `secrets/**` |
| `filtering` | Whether interpolation is performed | `true` or `false` |
| `targetPath` | Relative directory inside output where files are placed | `META-INF`, when layout change is truly desired |

Conceptual configuration example:

```xml
<resource>
    <directory>src/main/resources</directory>
    <filtering>false</filtering>
    <includes>
        <include>public/**</include>
    </includes>
    <excludes>
        <exclude>public/private/**</exclude>
    </excludes>
    <targetPath>assets</targetPath>
</resource>
```

This intends to copy files under `src/main/resources/public/...`, excluding `public/private/...`, into paths under `target/classes/assets/...`. Relative paths from the root and how `targetPath` joins paths must be verified on the actual artifact: never guess classpath resource paths after changing `targetPath`.

**Rule:** modifying `includes`/`excludes`/`targetPath` alters **output paths** and can break code calling `getResourceAsStream("/...")`. After any change, inspect paths under `target/classes` and inside the JAR with actual tools.

### 5.1. Do not rely on resource filters to "strip secrets"

If a repository accidentally contains `src/main/resources/secrets/passwords.properties`, merely adding an `exclude` in the POM cannot replace source data security policies; the file has already been committed and exposed. Prevent secrets at the source using a secret manager, access controls, and proper runtime config injection.

If a build has already produced an artifact containing secrets, follow incident response procedures and rotate credentials rather than only omitting the file from a newer artifact version.

## 6. Lifecycle: in which phase are resources copied?

The Maven default lifecycle includes these relevant phases:

```text
validate
initialize
generate-sources
process-sources
generate-resources
process-resources           → resources:resources for main
compile                     → compiler:compile
generate-test-sources
process-test-sources
generate-test-resources
process-test-resources      → resources:testResources for test
test-compile                → compiler:testCompile
test                        → surefire:test
package                     → jar:jar
verify
```

This sequence is simplified to focus on resources; Maven has additional phases, and actual goals depend on packaging, plugin executions, and configuration.

Consequences:

- `mvn process-resources` runs preceding phases, including generated resources bound to `initialize` or `generate-resources`.
- `mvn test` runs resource copying, compilation, test resource copying, test compilation, and the test goal if matching bindings exist.
- `mvn package` places main resources and compiled classes into the standard JAR when plugin/lifecycle align.
- `mvn compiler:compile` is a **direct goal invocation** and does not automatically run preceding phases; resources generated earlier in the lifecycle are easily missed.
- `mvn resources:resources` runs the resource copy goal in the current state; it does not mean a generator in `generate-resources` ran first.
- `mvn -B clean verify` is a more reliable reproducible check when clearing stale outputs matters.

**Do not confuse** `generate-resources` with `process-resources`: a resource-generating goal runs in the earlier phase; the copy goal only sees files and roots that already exist and were registered before it executes.

## 7. Generated resources: generate files then register the root before copying

Build-generated resources can include data manifests, build metadata, transformed schemas, descriptors, or resources from an internal generator. Because they **do not already sit in `src/main/resources`**, Maven needs to know where to copy them from.

An ordering-safe pipeline:

```text
initialize
  └─ generator creates target/generated-resources/demo/generated/build.txt
generate-resources
  └─ build-helper:add-resource registers target/generated-resources/demo
process-resources
  └─ resources:resources copies into target/classes/generated/build.txt
package
  └─ jar:jar packages generated/build.txt into the product JAR
```

This example deliberately puts **the generator and `add-resource` in different phases**, avoiding reliance on ordering between multiple executions in the same phase. In real projects, a generator may run at `generate-resources` and **register the root itself** without Build Helper, depending on the plugin's documentation.

### 7.1. Why use Build Helper?

The `org.codehaus.mojo:build-helper-maven-plugin:add-resource` goal appends resource directories to the Maven project. Once registered, the Maven Resources Plugin copies them according to the effective configuration.

Example **POM snippet**:

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>build-helper-maven-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <id>register-generated-assets</id>
            <phase>generate-resources</phase>
            <goals>
                <goal>add-resource</goal>
            </goals>
            <configuration>
                <resources>
                    <resource>
                        <directory>${project.build.directory}/generated-resources/demo</directory>
                        <filtering>false</filtering>
                    </resource>
                </resources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

**This is plugin configuration** and does not generate files by itself. Build Helper documentation lists the default phase of `add-resource` as `generate-resources`. In the runnable example in section 9, the generator creates the file in `initialize` so the directory already exists when registration runs.

**Do not confuse `add-resource` with `add-source`.** The Resources Plugin copies files supplied at runtime; the Compiler Plugin compiles Java sources. If a generator produces `.java` files, use a generated Java source root mechanism rather than `add-resource`.

### 7.2. When is Build Helper unnecessary?

A plugin such as a Protobuf or OpenAPI generator may add required resource or source roots via its own mechanism. If it already does so, do not add duplicate registration "just to be safe." Check the plugin documentation and output: what matters is proving `target/classes` has the file or the compiler sees the source, not how many plugins are in the POM.

### 7.3. Generating Java code vs. generating text resources

| Generator output | Maven target | Verification |
| --- | --- | --- |
| `*.java` | Source root for Compiler Plugin to compile | `target/classes/.../*.class` |
| `*.properties`, `*.json`, `*.txt` | Resource root for Resources Plugin to copy/filter | `target/classes/...` contains the files |
| Dynamically generated test fixtures | Test resource root before `process-test-resources` | `target/test-classes/...`, absent from main JAR |
| Post-compile resources | Appropriate phase/plugin before packaging, or separate workflow | Actual JAR and classpath after packaging |
| Transformed binaries | Copy **bytes intact** to the right target path | Checksums or inspection with specialized parser/tool |

## 8. Common ordering mistake when registering generated resources

Do not put a generator in `generate-resources` and Build Helper in `process-resources` and blindly assume registration always runs before the default `resources:resources` inside **the same `process-resources` phase**. Default lifecycle bindings and POM executions follow Maven's execution order, and in some setups the default copy goal can execute **before** the root registration goal.

Two clearer approaches:

- Have the generator create files in an earlier phase; register sources/resources in `generate-resources`; let default copying run in `process-resources` (the approach used in the demo).
- Use a generator that registers its own root; or deliberately design executions/phases per documentation and verify goal ordering in the logs.

Below we use **`initialize → generate-resources → process-resources`**, eliminating any ambiguous dependency between two executions in the same phase.

## 9. Runnable Java 17 project: filtered main, unfiltered main, test fixture, generated resource

The following project is a hands-on example compatible with JDK 17, Maven 3, and repositories providing Maven plugins and JUnit 5. It requires no external server or internal generator. Maven AntRun Plugin creates a simple resource file, and Build Helper Plugin registers the root.

Four categories are verified:

1. **Filtered main resource**: `config/app.properties`.
2. **Verbatim main resource**: `messages/welcome.txt`.
3. **Test fixture not shipped**: `fixtures/input.txt`.
4. **Generated main resource**: `generated/build.txt`, created under `target/generated-resources` and packaged into the JAR.

### 9.1. File structure created by the learner

```text
resource-scope-lab/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/demo/resources/ResourceApp.java
    │   └── resources/
    │       ├── config/app.properties
    │       └── messages/welcome.txt
    └── test/
        ├── java/demo/resources/ResourceAppTest.java
        └── resources/fixtures/input.txt
```

**Do not pre-create** `target/generated-resources/demo/generated/build.txt`: Maven must generate it, proving the codegen/resource-copy pipeline works from a clean checkout. Save Vietnamese files under `src/main/resources` as UTF-8.

### 9.2. Complete, buildable POM

File `resource-scope-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>resource-scope-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <demo.displayName>Resource Lab</demo.displayName>
        <demo.environment>local</demo.environment>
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
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>config/app.properties</include>
                </includes>
            </resource>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
                <excludes>
                    <exclude>config/app.properties</exclude>
                </excludes>
            </resource>
        </resources>

        <testResources>
            <testResource>
                <directory>src/test/resources</directory>
                <filtering>false</filtering>
            </testResource>
        </testResources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>generate-main-build-resource</id>
                        <phase>initialize</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}/generated-resources/demo/generated"/>
                                <echo
                                    file="${project.build.directory}/generated-resources/demo/generated/build.txt"
                                    encoding="UTF-8">generated=yes</echo>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>build-helper-maven-plugin</artifactId>
                <version>3.6.0</version>
                <executions>
                    <execution>
                        <id>register-generated-main-resources</id>
                        <phase>generate-resources</phase>
                        <goals>
                            <goal>add-resource</goal>
                        </goals>
                        <configuration>
                            <resources>
                                <resource>
                                    <directory>${project.build.directory}/generated-resources/demo</directory>
                                    <filtering>false</filtering>
                                </resource>
                            </resources>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                    <propertiesEncoding>UTF-8</propertiesEncoding>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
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
            </plugin>
        </plugins>
    </build>
</project>
```

**Intentional choices:**

- Two `<resource>` entries share `src/main/resources` with **disjoint** file sets, preventing `config/app.properties` from being copied filtered and then overwritten unfiltered.
- `testResources` is completely separated from `resources`. Fixtures are placed by the Resources Plugin into `target/test-classes` only, not automatically included in the main JAR.
- AntRun generates `generated/build.txt` in `initialize`, before Build Helper `add-resource` runs in `generate-resources`.
- The Resources Plugin runs its default `resources` goal in `process-resources`, after the generated root has been registered.
- Filtering uses only the `@` delimiter. `useDefaultDelimiters=false` prevents automatically recognizing `${...}` syntax in filtered files.
- Versions of Maven Compiler Plugin, Surefire, and JAR Plugin are pinned; `maven.compiler.release=17` sets the target Java release and does not download JDK 17 itself.
- JUnit Jupiter is a `test`-scoped dependency, not a production runtime dependency.

**Note on the POM:** `<echo>` in AntRun generates the text `generated=yes`. This is an **example of a generated resource**, not a complete production build-metadata setup. If embedding versions or commits, use a deterministic input process and avoid random timestamps that hurt build reproducibility.

### 9.3. Filtered main resource file

File `src/main/resources/config/app.properties`:

```properties
app.name=@demo.displayName@
app.version=@project.version@
app.environment=@demo.environment@
```

The POM puts this file in the `filtering=true` group. With the POM properties above, after `process-resources`, the expected contents of `target/classes/config/app.properties` are:

```properties
app.name=Resource Lab
app.version=1.0.0
app.environment=local
```

Put only **public, non-sensitive values** into filtered resources. A `@secret.key@` token carrying a credential creates risk because the artifact embeds the secret; use runtime secret injection when needed.

### 9.4. Intentionally unfiltered main resource file

File `src/main/resources/messages/welcome.txt` (UTF-8):

```text
Xin chào! @demo.displayName@ được giữ nguyên.
```

This file belongs to the `filtering=false` group, so the output in `target/classes/messages/welcome.txt` **still contains the literal** `@demo.displayName@`. This demonstrates that having a placeholder resembling a Maven token **does not cause the Resources Plugin to replace it** when filtering is disabled for that resource.

Real-world equivalents are template files holding tokens for another template engine, or JSON/YAML processed by a framework after the application starts.

### 9.5. Test fixture absent from the main JAR

File `src/test/resources/fixtures/input.txt`:

```text
fixture-only
```

Maven copies this file to `target/test-classes/fixtures/input.txt` during `process-test-resources`, making it readable by unit tests on the classpath. It is **not** copied to `target/classes` by `resources:resources` under the POM above.

**Do not use this fixture file as a production default config.** If code in `src/main/java` tries to access `/fixtures/input.txt` when running from the released JAR, that file will be missing unless runtime supplies another resource with that name from elsewhere.

### 9.6. Java 17: reading resources from the classpath, not source paths

File `src/main/java/demo/resources/ResourceApp.java`:

```java
package demo.resources;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class ResourceApp {
    private ResourceApp() {
    }

    public static Properties config() throws IOException {
        try (InputStream in = ResourceApp.class.getResourceAsStream(
                "/config/app.properties")) {
            if (in == null) {
                throw new IOException("Missing resource: /config/app.properties");
            }
            Properties properties = new Properties();
            properties.load(new InputStreamReader(in, StandardCharsets.UTF_8));
            return properties;
        }
    }

    public static String readUtf8(String absoluteClasspathPath)
            throws IOException {
        try (InputStream in =
                     ResourceApp.class.getResourceAsStream(absoluteClasspathPath)) {
            if (in == null) {
                throw new IOException(
                        "Missing resource: " + absoluteClasspathPath);
            }
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    public static String summary() throws IOException {
        Properties p = config();
        return p.getProperty("app.name") + " v"
                + p.getProperty("app.version")
                + " [" + p.getProperty("app.environment") + "]";
    }

    public static void main(String[] args) throws IOException {
        System.out.println(summary());
        System.out.println(readUtf8("/messages/welcome.txt").strip());
        System.out.println(readUtf8("/generated/build.txt").strip());
    }
}
```

Explanation:

- `getResourceAsStream("/config/app.properties")` reads a **classpath resource**. This code continues to work when the file is packaged inside a JAR and does not require `src/main/resources` to exist on the deployment machine.
- `config()` uses `Properties.load(Reader)` with UTF-8, avoiding the ISO-8859-1 default of `load(InputStream)` when the file actually uses UTF-8.
- `readAllBytes()` is available since Java 9+ and valid in Java 17.
- `strip()` trims leading/trailing whitespace and newlines for printing, keeping stdout consistent across LF/CRLF. It **does not modify the file** in the artifact.
- `/generated/build.txt` is generated by Maven and copied into the main output. If the resource root was not registered properly, the read method throws an `IOException` with a clear message.

### 9.7. JUnit 5 verifying four distinct scenarios

File `src/test/java/demo/resources/ResourceAppTest.java`:

```java
package demo.resources;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.util.Properties;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ResourceAppTest {

    @Test
    void mainConfigWasFiltered() throws IOException {
        Properties p = ResourceApp.config();
        assertEquals("Resource Lab", p.getProperty("app.name"));
        assertEquals("1.0.0", p.getProperty("app.version"));
        assertEquals("local", p.getProperty("app.environment"));
    }

    @Test
    void unfilteredMainMessageKeepsPlaceholders() throws IOException {
        assertEquals(
                "Xin chào! @demo.displayName@ được giữ nguyên.",
                ResourceApp.readUtf8("/messages/welcome.txt").strip());
    }

    @Test
    void generatedResourceWasCopiedIntoMainClasspath()
            throws IOException {
        assertEquals("generated=yes",
                     ResourceApp.readUtf8("/generated/build.txt").strip());
    }

    @Test
    void testOnlyFixtureIsVisibleToTests() throws IOException {
        assertEquals("fixture-only",
                     ResourceApp.readUtf8("/fixtures/input.txt").strip());
    }
}
```

There are **4 tests**, each verifying a different purpose. The last test passing proves the fixture is on the **test classpath**, not that the fixture is absent from the released JAR. Absence must be verified separately with `jar tf` in section 9.10.

`mainConfigWasFiltered` intentionally expects the default `local` environment, so overriding `-Ddemo.environment=ci` and re-running **all tests** will cause that test to fail: that is an intentional limitation of the example. When testing the environment override in section 10, run only the resource copy phase and inspect the file, then rebuild with defaults to confirm QA.

### 9.8. Checking phase by phase without relying on stale files

From `resource-scope-lab/`, with JDK 17+ and a compatible Maven version:

```bash
mvn -version
mvn -B clean process-resources
```

The second command cleans `target`, runs AntRun in `initialize`, Build Helper in `generate-resources`, and the Resources Plugin in `process-resources`. Afterward, the key expected files are:

```text
target/
├── generated-resources/
│   └── demo/
│       └── generated/
│           └── build.txt
└── classes/
    ├── config/app.properties
    ├── messages/welcome.txt
    └── generated/build.txt
```

At this stage **Java sources have not been compiled** because we stopped at `process-resources`, before `compile`. If the generated file appears under `target/generated-resources` yet **not** under `target/classes`, check the `build-helper:add-resource` execution, phase order, and `resources:resources` logs.

### 9.9. Full build and running the application

Run:

```bash
mvn -B clean verify
```

With the POM and code above, in a valid environment:

1. `clean` removes old output.
2. AntRun creates `generated/build.txt` in the generated resources directory.
3. Build Helper registers the generated resources directory with the project.
4. Resources Plugin copies main resources, substitutes placeholders in `config/app.properties`, and preserves `messages/welcome.txt`.
5. Compiler Plugin compiles `ResourceApp.java`.
6. Resources Plugin copies the test fixture to `target/test-classes`.
7. Compiler Plugin compiles `ResourceAppTest.java`.
8. Surefire runs **4 tests**, expecting **0 failures, 0 errors**.
9. JAR Plugin creates `target/resource-scope-lab-1.0.0.jar`.

Check `target/surefire-reports` to verify tests actually ran rather than being skipped. `BUILD SUCCESS` alone does not replace test reports.

Then run the program on Linux/macOS:

```bash
java -cp target/classes demo.resources.ResourceApp
```

On Windows PowerShell:

```powershell
java -cp target\classes demo.resources.ResourceApp
```

**Stdout from this Java command alone**:

```text
Resource Lab v1.0.0 [local]
Xin chào! @demo.displayName@ được giữ nguyên.
generated=yes
```

The program needs no external runtime dependencies: JUnit is a test-only dependency, and production resources and classes live under `target/classes`. Vietnamese characters are read as UTF-8, avoiding reliance on the default encoding of `Properties.load(InputStream)`.

### 9.10. Inspecting the final JAR to confirm the main/test boundary

From the project root, after `mvn -B clean verify`:

```bash
jar tf target/resource-scope-lab-1.0.0.jar
```

The entry list **must contain** these logical paths (alongside other entries such as the manifest and Maven metadata):

```text
demo/resources/ResourceApp.class
config/app.properties
messages/welcome.txt
generated/build.txt
```

The list **must not contain**:

```text
fixtures/input.txt
demo/resources/ResourceAppTest.class
```

Because `fixtures/input.txt` is in `src/test/resources` and `ResourceAppTest.class` is in `target/test-classes`, they do not belong to the default main JAR. If the fixture appears in the JAR, investigate `<resources>` or whether a packaging plugin is copying test output into main output.

**Important:** `jar tf` shows entry paths, not the filtered content of `app.properties`. To verify both, run Maven tests, extract the JAR into a controlled temporary directory, or read the entry programmatically.

### 9.11. Testing the JAR's own classpath, not just `target/classes`

In this example you can run the packaged class directly:

```bash
java -cp target/resource-scope-lab-1.0.0.jar demo.resources.ResourceApp
```

When the code and resources are genuinely packaged in the JAR, stdout is also:

```text
Resource Lab v1.0.0 [local]
Xin chào! @demo.displayName@ được giữ nguyên.
generated=yes
```

**Do not use `java -jar target/resource-scope-lab-1.0.0.jar`**: the sample POM does not declare `Main-Class` in the manifest; this is a standard/library JAR, though it still runs via `-cp` with the class name.

This command proves `ResourceApp` and main resources work from the **packaged JAR**, catching a subtle mistake: unit tests passing because `target/classes` is on the classpath while the released artifact lacks a resource due to special packaging rules.

## 10. Proving filtering changes with Maven properties

The POM has:

```xml
<demo.environment>local</demo.environment>
```

Try changing **a single build** without editing the POM:

```bash
mvn -B -Ddemo.environment=ci clean process-resources
```

After this command, `target/classes/config/app.properties` is expected to contain:

```properties
app.name=Resource Lab
app.version=1.0.0
app.environment=ci
```

Maven receives the user property `demo.environment` from the CLI for that session; the Resources Plugin filtering uses the effective value to replace `@demo.environment@`. **Use only non-sensitive demo values**; never pass secrets with `-D...`.

This is a **resource output verification command**, not a full unit test command. Because `mainConfigWasFiltered` expects the default `local`, do not immediately run tests against the `ci` config and mistake the failure for a Resources Plugin bug. To return to the normal state, run:

```bash
mvn -B clean verify
```

The new command passes no override, so the POM selects `local` again and all 4 tests should pass. **Do not edit environment values in the POM when you only need a one-off check.**

### 10.1. Build-time configuration and runtime configuration are two different decisions

Changing `demo.environment` during filtering creates **a different artifact in terms of resource content**. Releasing the same version while altering config per environment causes build A and build B to yield JARs with different bytes from the same source.

In systems requiring **build once, deploy many**, you should generally **avoid baking environment-specific secrets/endpoints into the artifact**. Instead, use external runtime configuration (environment variables, secret managers, config services, mounted files). Maven filtering suits only intentional, documented, non-sensitive build-time metadata.

## 11. Environment configuration with profiles: when should and shouldn't you use them?

Maven profiles can modify properties, resources, plugin configs, or build behavior. For instance, a project with two public values:

```xml
<profiles>
    <profile>
        <id>dev</id>
        <properties>
            <demo.environment>dev</demo.environment>
        </properties>
    </profile>
    <profile>
        <id>ci</id>
        <properties>
            <demo.environment>ci</demo.environment>
        </properties>
    </profile>
</profiles>
```

This is an **optional POM snippet** to try profiles; it is not already in the runnable POM above. You can run:

```bash
mvn -Pci clean process-resources
```

With the profile declared and active, the Resources Plugin substitutes `app.environment=ci`. However, if the POM does not declare that profile, `-Pci` will not conjure configuration out of thin air.

To inspect which profiles are active:

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.4.0:active-profiles
```

**Warning:** profiles can affect dependencies, plugins, and repositories beyond resource filtering. For reproducibility and security, keep profiles simple, documented, and verified via output; never feed tokens/credentials into resources to package them.

## 12. Verifying byte-for-byte integrity on binary files

If a project has a real `src/main/resources/assets/logo.png` or `src/main/resources/assets/template.zip`, verify **checksums of the input and the copy** rather than running only `jar tf`.

On Linux/macOS, tools are available:

```bash
sha256sum src/main/resources/assets/logo.png
sha256sum target/classes/assets/logo.png
```

If the two files are genuinely unfiltered copies, their SHA-256 hashes must match. On Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 src\main\resources\assets\logo.png
Get-FileHash -Algorithm SHA256 target\classes\assets\logo.png
```

These are **optional verification commands when the project has real image files**; the runnable project in section 9 does not provide an image upfront, so do not run these two commands literally before creating a source file. Omitting dummy binary assets from the example is intentional: never copy a text file with a `.png` extension and claim it is a valid image.

Once packaged into a JAR, you should also confirm the entry inside the JAR has matching bytes. You can extract the entry with `jar` into a test directory and compare checksums with the source, or use Java APIs to read resource bytes from the JAR. Do this on the final artifact in CI for business-critical assets.

## 13. Generated test resources: still keep them out of the product artifact

Sometimes test fixtures are also generated automatically—for example, a generator creating JSON payloads for API tests. A proper pipeline is typically:

```text
generate-test-resources
    └─ generator creates target/generated-test-resources/demo/fixtures/case.json
register test resource root (before process-test-resources)
    └─ build-helper:add-test-resource if the generator does not self-register
process-test-resources
    └─ resources:testResources copies into target/test-classes
test
    └─ Surefire reads fixtures via the test classpath
```

Ensure registration occurs **before** default `resources:testResources` copies files. The actual goal name is `build-helper:add-test-resource`, distinct from `add-resource` for main and `add-test-source` for Java test sources.

Example **plugin snippet** for a project that already has a generator creating this directory in an earlier phase:

```xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>build-helper-maven-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <id>register-generated-test-fixtures</id>
            <phase>generate-test-resources</phase>
            <goals>
                <goal>add-test-resource</goal>
            </goals>
            <configuration>
                <resources>
                    <resource>
                        <directory>${project.build.directory}/generated-test-resources/demo</directory>
                        <filtering>false</filtering>
                    </resource>
                </resources>
            </configuration>
        </execution>
    </executions>
</plugin>
```

**This is additional conceptual configuration, not part of the runnable POM in section 9.** It only registers a test resource root; it does not create fixtures. To build properly, a generator must run before registration and have an appropriate test classpath. Do not paste this snippet into the demo POM and expect a JSON file to appear magically.

## 14. Packaged resources belong inside the JAR; external files belong outside the JAR

When code executes:

```java
ResourceApp.class.getResourceAsStream("/config/app.properties");
```

Java searches the **classpath**, whether the resource is in `target/classes`, inside a JAR, or provided by a classloader/container. This differs from:

```java
java.nio.file.Files.readString(
        java.nio.file.Path.of("src/main/resources/config/app.properties"));
```

The second snippet **depends on filesystem paths and the working directory**; it may work from a checkout yet fail when deploying only the JAR. It is not the standard way to read packaged resources.

If a file genuinely needs to **change after deployment**, **be mounted from a container**, or **hold runtime secrets**, intentionally design an external configuration path. In that case, `Files.readString(Path)` can be appropriate, provided the path is supplied by the launcher/container/environment with proper permissions. Do not pretend something is a classpath resource and expect replacing a file outside the JAR to be picked up automatically by the classloader.

### 14.1. Notes on `getResourceAsStream`

- `Class.getResourceAsStream("/config/app.properties")` has a leading slash and therefore resolves from the classpath root.
- `ClassLoader.getResourceAsStream("config/app.properties")` typically takes a path without a leading slash; do not mix the two APIs without adjusting the path.
- If `getResourceAsStream(...)` returns `null`, the resource was not found on the classpath at that location.
- With custom classloaders or modular applications, resource visibility rules can differ; test on the actual runtime.
- Duplicate resource names across multiple JARs can make lookup depend on classpath order. For critical data, use a clear namespaced path such as `com/company/product/config/...`.

## 15. How do the test classpath and JAR classpath differ?

Surefire uses the test runtime classpath, which normally contains `target/test-classes`, `target/classes`, and required test/runtime dependencies. Therefore, unit tests can read `/fixtures/input.txt` from `target/test-classes`.

When the application runs from the production JAR:

```bash
java -cp target/resource-scope-lab-1.0.0.jar demo.resources.ResourceApp
```

the classpath contains only the specified JAR. It does not automatically include test fixtures. A test successfully reading `/fixtures/input.txt` **is not** evidence that the application can read it in production—and by proper separation, we **want it absent from production**.

To verify the boundary:

1. Tests must read the fixture from `target/test-classes`.
2. The fixture file must be absent from `target/classes` after a clean build.
3. The final JAR must not contain the `fixtures/input.txt` entry.
4. The runtime program must work using packaged main/generated resources.
5. No other CI/release task copies test resources into the main artifact.

A test **cannot prove absence from the JAR** merely by calling `getResourceAsStream("/fixtures/input.txt")` inside Surefire: the test classpath intentionally includes that fixture. To prove a negative, inspect the JAR **after the `package` phase** or run an artifact verification step in CI.

## 16. Multi-module Maven builds and separating resource ownership

In a multi-module project, each module has its own **resource roots** and artifacts:

```text
root/
├── shared-config/
│   └── src/main/resources/config/common.properties
├── service/
│   └── src/main/resources/config/service.properties
└── app/
    └── src/main/resources/messages/welcome.txt
```

Listing the three modules under `<modules>` in the root POM only tells the Maven Reactor to build them. It **does not** automatically copy `shared-config/src/main/resources` into the outputs of `service` or `app`.

If `service` needs resources from `shared-config`, design a formal artifact dependency or packaging mechanism:

- `service` declares a dependency on `shared-config`'s JAR so the resource is present on the runtime classpath when that dependency is supplied.
- To **embed** files from multiple artifacts into one distribution/fat JAR, configure plugins and explicit merge/collision rules; regular dependencies do not unpack child JARs into the main JAR automatically.
- Do not point `service` directly at `../shared-config/target/classes`, as that couples builds to physical outputs and build order outside the artifact contract.

If two modules both contain `config/app.properties`, the runtime classpath may return whichever module/JAR appears first. Use distinct namespaces or filenames instead of relying on accidental classpath ordering.

## 17. Configuring the Resources Plugin for environment safety and security

### 17.1. Pinning the plugin version

Pin the Resources Plugin version in the POM or parent `pluginManagement`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
</plugin>
```

This is an illustrative snippet. In multi-module projects using parent `pluginManagement`, centralizing versions prevents individual modules from picking different plugin versions.

### 17.2. Filtering is not a general-purpose template engine

The Resources Plugin substitutes placeholders per filtering context, but it has no built-in way to validate arbitrary YAML/JSON schemas or execute complex template logic. If inputs require schema handling or canonicalization, use a dedicated plugin or code generator and add tests validating the output.

In particular, filtering a JSON/YAML file without parsing it afterward can produce invalid syntax if values include double quotes, newlines, or escape sequences. For critical configs, tests should **read and parse the output in its real format** rather than merely grepping for replaced tokens.

### 17.3. Never embed secrets in artifacts

Values like DB passwords, tokens, private keys, and repository credentials should not go into `src/main/resources` or filtered properties that Maven packages into the JAR. If secrets are needed at runtime, use a secret manager or external configuration with proper permissions and rotation.

If you must prove a JAR contains no sensitive data patterns, integrate an artifact policy check, without printing secrets into CI logs to prove their absence.

### 17.4. Reproducible builds

Filtering `project.version` yields predictable output. However, filtering system timestamps, hostnames, usernames, or volatile data causes two builds from the same source to produce different outputs.

For byte-level **reproducible builds**, you must also control plugin versions, JDKs, ZIP/JAR entry timestamps, resource ordering, encoding, file permissions, and other environmental inputs. To stabilize JAR artifacts, look into `project.build.outputTimestamp` with supporting JAR Plugin versions; that is an additional concern beyond separating resource roots.

## 18. Common errors and how to investigate them

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `Missing resource: /config/app.properties` | File not copied, wrong directory root, wrongly excluded, or missing JAR entry | `target/classes`, `jar tf`, `getResourceAsStream` |
| Text still shows `@project.version@` | `filtering=false`, file outside filtered group, or delimiter mismatch | POM `<resources>`, plugin configuration, target contents |
| Template file had `${...}` replaced unexpectedly | Default delimiters active on a file that shouldn't be filtered | Split resource groups, use `@` and `useDefaultDelimiters=false` |
| Images/PDFs/ZIPs corrupted after copying | Binary file altered by filtering/encoding | Compare SHA-256 hashes, set `filtering=false` |
| Test fixture appears in main JAR | Fixture misplaced in main resources or overly broad packaging config | `jar tf` and resources configuration |
| Unit tests pass, runtime reports missing file | Test classpath is broader than runtime; code reads a test fixture | Run from the JAR as shown in section 9.11 |
| `target/generated-resources` has file, `target/classes` does not | Root not registered or registration ran too late | Generator/Build Helper/Resources logs, verify phases |
| Direct `mvn resources:resources` misses generated data | Skipped generator bound to an earlier phase | Use `mvn process-resources` or the full lifecycle |
| Local build passes, clean CI fails | Relies on generated files/caches from earlier builds | `mvn clean verify` on a clean checkout |
| Config displays garbled Vietnamese characters | Input/Resources Plugin/Java Properties encodings mismatch | UTF-8, `propertiesEncoding`, and `load(Reader)` |
| Same-path resources give different results in tests | Duplicate files in `test-classes` and `classes`, or two JARs | Change namespace, inspect classpath and outputs |
| File copied twice with inconsistent contents | Filtered and unfiltered resource sets overlap | Split `includes`/`excludes` into disjoint groups |
| Build succeeds, yet file is missing from artifact | Checked only intermediate output or custom packaging plugin | Inspect final JAR and run using the runtime artifact |
| Generated resource contains random timestamps | Generator uses unpinned state | Check generator inputs, test reproducibility |
| Activating another profile breaks tests | Build-time resource changes per profile while tests expect default | Inspect effective POM, profiles, and matching variant output |
| JAR contains sensitive resources | Build packaged non-releasable data | Audit source/config policies and handle secrets per security workflow |

## 19. QA workflow for resources during Pull Request reviews

Reviewing changes to resources or generators should preserve evidence answering these questions:

1. **Purpose classification**: is the file main, test-only, generated, or external runtime config?
2. **Source root verification**: does the POM path point to the right directory level with proper `includes`/`excludes`?
3. **Filtering check**: are only text files intended for placeholder replacement filtered?
4. **Encoding check**: do inputs, plugins, and Java code align on UTF-8 when Vietnamese text is present?
5. **Binary check**: are binaries unfiltered and do before/after checksums match?
6. **Lifecycle check**: does the generator run before registration/copying, and does `process-resources` run completely?
7. **Staging output check**: do `target/classes` and `target/test-classes` have the right files and contents?
8. **Final JAR check**: are main/generated resources present and test fixtures absent?
9. **Runtime check**: are resources read via classpath from the running JAR rather than `src/...` paths?
10. **Security check**: are tokens/credentials and sensitive test data excluded from the artifact?
11. **Reproducibility check**: does a clean CI build pass with pinned plugin/JDK/input versions?
12. **Test report check**: did the relevant unit/integration tests actually execute rather than get skipped?

Key commands from the example:

```bash
# Observe copying main resources before compilation
mvn -B clean process-resources

# Compile, run tests, and package
mvn -B clean verify

# Inspect artifact entries
jar tf target/resource-scope-lab-1.0.0.jar

# Run from the artifact's classpath
java -cp target/resource-scope-lab-1.0.0.jar demo.resources.ResourceApp
```

These commands serve different purposes. If the first resource-copy command passes, **you cannot conclude** Java compiles. If the JAR lists the right entries, **you cannot conclude** filtered contents are right; verify contents with tests or inspect the artifact. If unit tests pass, **you cannot conclude** test fixtures are absent from the JAR; inspect the actual JAR.

## 20. Conclusion: boundaries are the artifact's contract

**Main resources** are data the program needs at runtime; **test resources** are data solely for testing; **generated resources** are created during the lifecycle and must be registered/copied at the right moment; **external configs** stay deliberately outside the artifact for deployment flexibility and security.

In Maven, separating these groups properly requires both sides:

- **Declaration:** `<resources>`, `<testResources>`, text/binary filtering, source/resource roots, and generator phases.
- **Verification:** files in `target/classes` or `target/test-classes`, filtered contents, binary checksums, Surefire reports, JAR entries, and running directly from the **artifact itself**.

Only when data sources, intended uses, paths, and final outputs are all verified does a project have a sound basis for releasing a clean, properly configured, and reproducible JAR.

### Official references

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference, Build Resources](https://maven.apache.org/pom.html)
- [Maven Resources Plugin 3.3.1 — resources:resources](https://maven.apache.org/plugins-archives/maven-resources-plugin-3.3.1/resources-mojo.html)
- [Maven Resources Plugin 3.3.1 — resources:testResources](https://maven.apache.org/plugins-archives/maven-resources-plugin-3.3.1/testResources-mojo.html)
- [Maven Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [MojoHaus Build Helper Maven Plugin — add-resource](https://www.mojohaus.org/build-helper-maven-plugin/add-resource-mojo.html)
- [MojoHaus Build Helper Maven Plugin — add-test-resource](https://www.mojohaus.org/build-helper-maven-plugin/add-test-resource-mojo.html)
- [Maven AntRun Plugin 3.1.0 — antrun:run](https://maven.apache.org/plugins-archives/maven-antrun-plugin-3.1.0/run-mojo.html)
- [Apache Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
