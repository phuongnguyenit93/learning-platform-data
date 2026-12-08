# Resource Filtering and Property Value Substitution in Apache Maven

## 1. Concept and objectives

In a Java project, Maven processes not only `.java` files but also **resources** such as `.properties`, `.xml`, `.yml`, `.txt`, images, or static data. With `jar` packaging, main resources typically reside in `src/main/resources`, are copied into `target/classes`, and can then be included in the JAR. Test resources in `src/test/resources` are typically copied into `target/test-classes`.

**Resource filtering** is the process where Maven **replaces placeholders inside text files with property values available at build time**. For example, a template file:

```properties
app.name=@project.artifactId@
app.version=@project.version@
app.mode=@app.mode@
```

If the POM has `artifactId` `resource-filtering-demo`, `version` `1.0.0`, and property `app.mode=local`, the filtered output file becomes:

```properties
app.name=resource-filtering-demo
app.version=1.0.0
app.mode=local
```

You must distinguish between the **source file** (containing tokens), the **output file** (with substituted values), the **final JAR** (which may contain the output file), and **property sources** (POM, profiles, CLI, filter files, or Java/system properties).

**By default, Maven typically only copies resources; filtering is not automatically enabled for all resources.** To substitute values, you must declare `<filtering>true</filtering>` on the corresponding resource set.

This lesson explains how to enable filtering, substitute values from multiple sources, choose delimiters, protect binaries, handle encoding, inspect output, and apply filtering safely in a Java 17 build.

## 2. What is filtering for — and what should it not be used for?

An application may need a build-info file reflecting the actual POM version, for example:
- `project.version`: version of the artifact being built;
- `project.artifactId`: artifact name;
- `app.mode`: non-sensitive mode of a build;
- `team.label`: organizational label taken from a filter file.

These cases are appropriate because the values are **baked into the output at build time**.

Resource filtering **is not**:
1. A Java code generator. Goals that generate sources (OpenAPI, protobuf, ANTLR, etc.) need dedicated phases and source roots; resource filtering only substitutes text.
2. A runtime configuration system. Changing the JVM's `-Dapp.mode` after the JAR is built **does not modify the build-info file inside the JAR**.
3. A dependency/BOM/plugin version resolver. It does not alter artifact dependencies just because a template contains a library name.
4. A structural parser for YAML, JSON, or XML. It replaces text tokens; you must ensure the output remains syntactically valid for the format.
5. A secret protection mechanism. Passwords or tokens filtered into a packaged resource can be extracted and read.

If a value must change after deployment without rebuilding, prefer **runtime configuration**, environment variables, or a secret manager. If a value represents the identity of a specific build, filtering is a reasonable approach.

## 3. Where Maven processes resources in the lifecycle

With standard `jar` packaging, Maven has these key phases and goals:

```text
validate
   |
process-resources        -> resources:resources     -> target/classes
   |
compile                  -> compiler:compile
   |
process-test-resources   -> resources:testResources -> target/test-classes
   |
test-compile             -> compiler:testCompile
   |
test                     -> surefire:test
   |
package                  -> jar:jar
```

This diagram is simplified and does not list the entire default lifecycle. The `resources:resources` goal is bound to `process-resources`, and `resources:testResources` to `process-test-resources`. Outputs from `target/classes` are packaged into the main JAR when using matching packaging.

| Command | Resource-related work |
| --- | --- |
| `mvn process-resources` | Advances to the phase that copies/filters main resources |
| `mvn process-test-resources` | Runs through the phases that copy/filter main and test resources |
| `mvn compile` | Processes main resources before compiling main Java code |
| `mvn test` | Processes resources, compiles, and runs unit tests |
| `mvn clean package` | Cleans previous output, then produces resources, classes, and the JAR |
| `mvn resources:resources` | Directly invokes the goal to copy/filter main resources without requiring compilation |
| `mvn resources:testResources` | Directly invokes the goal to process test resources |

**`mvn clean` does not refresh resources by itself.** It typically only deletes `target` via the clean lifecycle; you must invoke a resource-processing phase or a later phase to regenerate the files.

## 4. Two ways to write placeholders

The Maven Resources Plugin supports two common delimiters by default:

```text
${property.name}
@property.name@
```

Examples:

| Placeholder | Where the value comes from |
| --- | --- |
| `@project.artifactId@` | Maven `artifactId` |
| `${project.version}` or `@project.version@` | Maven project version |
| `${project.name}` | Project name from the POM |
| `@app.mode@` | Custom property in the POM, profile, or CLI |
| `@team.label@` | Custom property in a filter file |
| `${java.version}` | Java system property of the Maven process |
| `${env.HOME}` | Environment variable if present in the build environment |

`${...}` is also used for interpolation inside `pom.xml`, whereas **resource interpolation** happens when the Resources Plugin processes text. `@...@` is just a delimiter, **not a Java annotation**.

Many Java frameworks use `${...}` to substitute values at **application runtime**. Using `@project.version@` for build metadata therefore reduces the risk of Maven interfering with runtime tokens, especially in `application.properties` or `application.yml`.

## 5. Enabling filtering with the right scope

In the POM, declare:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>true</filtering>
        </resource>
    </resources>
</build>
```

This is an **XML snippet to insert under `<project>`**, not a complete POM. It applies filtering to resources in the selected directory.

However, binary files can be corrupted if filtered as text. A safer approach is separating two directories:

```xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>false</filtering>
    </resource>
    <resource>
        <directory>src/main/resources-filtered</directory>
        <filtering>true</filtering>
        <includes>
            <include>**/*.properties</include>
        </includes>
    </resource>
</resources>
```

This configuration:
- Copies files from `src/main/resources` verbatim;
- Filters only `.properties` files inside `src/main/resources-filtered`;
- Places outputs from both resource sets into `target/classes` when using the default output directory;
- Does not automatically filter files outside the declared resource sets.

`src/main/resources-filtered` is a path **chosen by the author**, not a folder Maven scans automatically. You must create the actual directory and declare it explicitly as shown above.

## 6. Complete Java 17 hands-on lab

We will use a Java 17 POM, a filter file providing values, a filtered resource template, an unfiltered resource, and a Java class reading the results from the classpath.

### 6.1. Directory tree

```text
resource-filtering-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/com/example/resources/App.java
        ├── resources/readme.txt
        ├── resources-filtered/build-info.properties
        └── filters/build.properties
```

Paths under `src/main/java` must match the Java package. The `src/main/filters` directory holds only **values for Maven** and is not automatically copied onto the classpath.

### 6.2. Complete POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>resource-filtering-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
    <name>Resource Filtering Demo</name>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <app.mode>local</app.mode>
    </properties>

    <build>
        <filters>
            <filter>src/main/filters/build.properties</filter>
        </filters>

        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
            </resource>
            <resource>
                <directory>src/main/resources-filtered</directory>
                <filtering>true</filtering>
                <includes>
                    <include>**/*.properties</include>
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
                    <propertiesEncoding>UTF-8</propertiesEncoding>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>ci</id>
            <properties>
                <app.mode>ci-profile</app.mode>
            </properties>
        </profile>
    </profiles>
</project>
```

This is a **complete standalone POM**. It requires JDK 17+ and a compatible Maven version. Maven may need to download plugins from repositories during the first build.

Explanation:
- `app.mode=local` is the default custom property;
- `<filters>` supplies the `team.label` value via a file external to the POM;
- the first resource set is **not filtered**, while the second resource set **is filtered**;
- `propertiesEncoding=UTF-8` controls encoding for `.properties` files filtered by the Resources Plugin;
- `maven.compiler.release=17` configures Java compilation;
- the `ci` profile overrides `app.mode` during runs with `-Pci`;
- the Resources Plugin does not need an explicit execution because the goal already has a default binding in `process-resources` for `jar` packaging.

### 6.3. File `src/main/filters/build.properties`

```properties
team.label=Platform Team
```

This is a **filter file**: a `key=value` source for build-time substitution. It **is not automatically copied** into `target/classes` just because it is listed in `<filters>`.

### 6.4. File `src/main/resources-filtered/build-info.properties`

```properties
app.name=@project.artifactId@
app.version=@project.version@
app.mode=@app.mode@
team.label=@team.label@
```

This file is a template. When Maven copies the resource set with `filtering=true`, tokens are replaced with values from Maven project properties, `<properties>`/profiles, or filter files.

### 6.5. File `src/main/resources/readme.txt`

```text
This file is copied without filtering: @app.mode@
```

This resource set has `filtering=false`, so the `@app.mode@` token **remains untouched in the output file**. That is not a bug; it illustrates the difference between verbatim copying and filtering.

### 6.6. File `src/main/java/com/example/resources/App.java`

```java
package com.example.resources;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        InputStream input = App.class.getResourceAsStream("/build-info.properties");
        if (input == null) {
            throw new IOException("build-info.properties not found");
        }

        Properties values = new Properties();
        try (Reader reader = new InputStreamReader(input, StandardCharsets.UTF_8)) {
            values.load(reader);
        }

        System.out.println("Name: " + values.getProperty("app.name"));
        System.out.println("Version: " + values.getProperty("app.version"));
        System.out.println("Mode: " + values.getProperty("app.mode"));
        System.out.println("Team: " + values.getProperty("team.label"));
    }
}
```

This is complete Java 17 code. `App.class.getResourceAsStream` locates the copied resource on the **classpath**, rather than reading the template in the source tree. `Properties.load(Reader)` matches the UTF-8 output generated by the plugin.

### 6.7. Build and inspect resulting files

In the directory containing `pom.xml`:

```bash
mvn -version
mvn -B -ntp clean package
```

After a successful build, the expected paths are:

```text
target/classes/build-info.properties
target/classes/readme.txt
target/classes/com/example/resources/App.class
target/resource-filtering-demo-1.0.0.jar
```

Exact contents of `target/classes/build-info.properties`:

```properties
app.name=resource-filtering-demo
app.version=1.0.0
app.mode=local
team.label=Platform Team
```

Contents of `target/classes/readme.txt`:

```text
This file is copied without filtering: @app.mode@
```

Run the program:

```bash
java -cp target/classes com.example.resources.App
```

**Exact stdout of the Java command**, excluding Maven logs:

```text
Name: resource-filtering-demo
Version: 1.0.0
Mode: local
Team: Platform Team
```

To inspect the artifact contents:

```bash
jar tf target/resource-filtering-demo-1.0.0.jar
```

The JAR should contain `build-info.properties`, `readme.txt`, and `com/example/resources/App.class`. It may also contain manifest/metadata entries. Since the sample POM does not declare `Main-Class`, do not assume `java -jar ...` works; you can pass the JAR on the classpath:

```bash
java -cp target/resource-filtering-demo-1.0.0.jar com.example.resources.App
```

When the filtered file is inside the JAR, reading it from the classpath produces the same result as running against `target/classes`.

## 7. Overriding properties with `-D` at build time

Change `app.mode` for **a single Maven run**:

```bash
mvn -B -ntp "-Dapp.mode=staging" clean package
java -cp target/classes com.example.resources.App
```

Then the filtered file contains `app.mode=staging`, and the Java line is:

```text
Mode: staging
```

The `Name`, `Version`, and `Team` lines do not change. The source template file still contains `@app.mode@`. This is a key distinction: filtering **does not modify source files**.

If you only pass `-Dapp.mode=staging` to the **`java` command running the application** after the build, the packaged resource **does not change**. The JVM `-D` flag and Maven's `-D` user property look similar in syntax, but they act at two completely different times.

### Activating the `ci` profile

The sample POM declares:

```xml
<profile>
    <id>ci</id>
    <properties>
        <app.mode>ci-profile</app.mode>
    </properties>
</profile>
```

This profile block is already inside the complete POM. Run:

```bash
mvn -B -ntp -Pci clean package
java -cp target/classes com.example.resources.App
```

Output line now:

```text
Mode: ci-profile
```

To verify which profiles are active, use `mvn -Pci help:active-profiles`. You must pass `-Pci` again because the inspection command is a new Maven invocation. Do not guess the final value if multiple profiles and `-D` overrides target the same property; inspect the effective model and the resource output.

**Reproducibility warning:** building the same source commit and artifact version while filtering different `app.mode` values can produce JARs with **different bytes**. For releases requiring immutability/reproducible builds, clearly decide which properties are baked into the artifact and which belong at runtime.

## 8. Filter files and choosing value sources

The filter file `src/main/filters/build.properties` can contain:

```properties
team.label=Platform Team
release.channel=training
```

In the `<build>` section of the POM:

```xml
<filters>
    <filter>src/main/filters/build.properties</filter>
</filters>
```

And in a resource with filtering enabled:

```properties
team.label=@team.label@
release.channel=@release.channel@
```

Maven reads filter files to obtain keys for token replacement. **A filter file is a data source**, whereas **a filtered resource is the target file containing the template**. Simply listing a file in `<filters>` does not cause that file itself to be included in the JAR.

### Selecting filter files by profile

Suppose the project has `dev.properties` and `ci.properties`. You can put the filter file path in a property and override it with a profile:

```xml
<properties>
    <active.filter>src/main/filters/dev.properties</active.filter>
</properties>

<build>
    <filters>
        <filter>${active.filter}</filter>
    </filters>
</build>

<profiles>
    <profile>
        <id>ci</id>
        <properties>
            <active.filter>src/main/filters/ci.properties</active.filter>
        </properties>
    </profile>
</profiles>
```

This is **only a structural pattern**, not a standalone POM and not a block to insert verbatim into the POM in section 6. When applying it, update the existing `<properties>`, `<build><filters>`, and `<profiles>` blocks, and **create the two actual filter files**. Do not add two parallel `<build>` blocks in one POM.

### Do not store secrets in filter files for JAR packaging

If a filter contains passwords or API tokens and a template references those tokens, the artifact/JAR can **expose the values**. Do not use filtering to package secrets. Use runtime injection, a secret manager, or an appropriate configuration mechanism, and avoid printing sensitive values into Maven debug logs.

## 9. Filter only text files; protect binaries with `includes`/`excludes`

The Maven Resources Plugin performs text transformations. Images, PDFs, ZIPs, fonts, or other binaries can be corrupted if processed as text.

A resource set restricting file types:

```xml
<resource>
    <directory>src/main/resources-filtered</directory>
    <filtering>true</filtering>
    <includes>
        <include>**/*.properties</include>
        <include>**/*.xml</include>
    </includes>
</resource>
```

This is a **replacement snippet for a `<resource>`**, not a complete POM. Ant-style patterns such as `**/*.properties` and `**/*.xml` select files across directory depths. You can add `<excludes>` to exclude specific files that must remain untouched.

By default, the Resources Plugin protects several common extensions such as `jpg`, `jpeg`, `gif`, `bmp`, and `png`. You can add `pdf` and `zip`:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <nonFilteredFileExtensions>
            <nonFilteredFileExtension>pdf</nonFilteredFileExtension>
            <nonFilteredFileExtension>zip</nonFilteredFileExtension>
        </nonFilteredFileExtensions>
    </configuration>
</plugin>
```

This is a **snippet to merge into the existing Resources plugin declaration**; do not add a duplicate plugin entry in `<plugins>`. Separating filtered and unfiltered directories remains easier to maintain when a project has many file formats.

**Avoid two sources writing to the same output:** if both `src/main/resources/config.properties` and `src/main/resources-filtered/config.properties` are copied to `target/classes/config.properties`, they can collide; the result depends on copy/overwrite order. Rename one, separate paths via `targetPath`, or use `include`/`exclude` so each destination has a single source.

## 10. Choosing delimiters to avoid colliding with runtime placeholders

When a framework needs `${...}` preserved until runtime, you can instruct Maven to **only replace `@...@`**:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <delimiters>
            <delimiter>@</delimiter>
        </delimiters>
        <useDefaultDelimiters>false</useDefaultDelimiters>
    </configuration>
</plugin>
```

In this configuration, `<delimiter>@</delimiter>` recognizes `@key@` tokens, while `useDefaultDelimiters=false` prevents Maven from automatically adding `${...}` back.

Source resource example:

```properties
build.version=@project.version@
runtime.region=${RUNTIME_REGION:local}
```

After Maven filtering:

```properties
build.version=1.0.0
runtime.region=${RUNTIME_REGION:local}
```

The `${RUNTIME_REGION:local}` token is preserved. **The framework** decides whether `:local` syntax is supported; the Resources Plugin is not a framework parser. If the file belongs to Spring or another configuration system, check the framework documentation and the output file to prevent premature substitution.

## 11. Escaping tokens that need to be preserved

The Resources Plugin supports `escapeString` when a file has filtering enabled yet contains specific tokens that must stay literal. Example configuration:

```xml
<configuration>
    <escapeString>\</escapeString>
</configuration>
```

If `app.mode=local` and the source text has:

```text
Literal token: \${app.mode}
```

Maven can produce:

```text
Literal token: ${app.mode}
```

The escape character is stripped and the token is not interpolated. However, `\` also has special meaning in `.properties` and many other DSLs; check the output file and how the runtime parser reads it. If you already configured Maven to filter only `@...@`, `${app.mode}` does not need escaping because it does not match the delimiter.

## 12. Encoding and Java `.properties`

Resource filtering reads and writes **text**, so source and output charsets must align. Resources Plugin 3.3.1 supports:
- `encoding`: used to read/write filtered text, typically defaulting to `${project.build.sourceEncoding}`;
- `propertiesEncoding`: dedicated charset for filtered `.properties`, supported since plugin 3.2.0 and typically defaulting to `encoding`.

The hands-on POM configures:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

and:

```xml
<configuration>
    <encoding>UTF-8</encoding>
    <propertiesEncoding>UTF-8</propertiesEncoding>
</configuration>
```

These two snippets explain **the existing configuration**; do not add duplicate POM blocks.

**Important for Java:** `Properties.load(InputStream)` traditionally reads using ISO-8859-1/Unicode escapes and does not automatically read UTF-8 just because Maven's output is UTF-8. Therefore, the example `App.java` uses `Properties.load(Reader)` with `InputStreamReader(StandardCharsets.UTF_8)`. That is the right choice for project-controlled UTF-8 `.properties` files.

`ResourceBundle` in Java 9+ defaults to UTF-8 for properties bundles, unlike `Properties.load(InputStream)`. When Vietnamese characters render incorrectly, check:
1. the encoding of the source file;
2. `encoding`/`propertiesEncoding` of the Resources Plugin;
3. the encoding of the output file;
4. the Java/framework API reading the file;
5. the terminal encoding when printing to the console.

Do not blame Maven if the actual output file is valid UTF-8 while the application reads it with a different API/charset.

## 13. Filtering specifically for test resources

`src/test/resources` serves tests, and its usual output is `target/test-classes`, not `target/classes`. To filter test resources separately:

```xml
<build>
    <testResources>
        <testResource>
            <directory>src/test/resources</directory>
            <filtering>true</filtering>
        </testResource>
    </testResources>
</build>
```

This is an illustrative XML snippet: **add `<testResources>` to the existing `<build>`**, do not insert a second `<build>` into the sample POM. The `resources:testResources` goal usually runs during `process-test-resources`.

The standard main JAR **does not automatically contain test resources**. Filtering test resources also does not mean JUnit tests have run: you need `mvn test` or a later phase and must check Surefire reports.

## 14. Using the Maven Help Plugin to inspect configuration

If a token is not replaced, first inspect the **effective model**:

```bash
mvn help:effective-pom -Doutput=effective-pom.xml
```

In the effective POM, look for:
- `<app.mode>` and related profiles;
- `<build><filters>`;
- `<resources>`, directories, and `filtering`;
- the Maven Resources Plugin version and configuration.

When activating a profile, you must pass **the same `-P`** to the inspection command:

```bash
mvn -Pci help:effective-pom -Doutput=effective-ci.xml
```

To inspect the current property value:

```bash
mvn -q help:evaluate -Dexpression=app.mode -DforceStdout
mvn -q -Pci help:evaluate -Dexpression=app.mode -DforceStdout
mvn -q "-Dapp.mode=staging" help:evaluate -Dexpression=app.mode -DforceStdout
```

With the sample POM, the expected outputs are `local`, `ci-profile`, and `staging`, respectively.

However, **the effective POM and `help:evaluate` do not prove the resource output has been written**. To verify behavior, run:

```bash
mvn -B -ntp clean process-resources
```

Then open `target/classes/build-info.properties` and `target/classes/readme.txt` and compare them line by line with the templates. From a clean build, this command has not compiled Java yet, so to run `App`, continue to `compile` or `package`.

If errors persist, inspect the logs further:

```bash
mvn -X -B -ntp process-resources
```

Debug logs may contain paths and sensitive properties; do not post raw logs publicly. A "Copying resources" log line **does not guarantee** every placeholder was replaced properly.

## 15. Common errors and troubleshooting

| Symptom | Common cause | Fix |
| --- | --- | --- |
| `@app.mode@` remains literal in output | Filtering not enabled, wrong delimiter, or missing property | Check `filtering=true`, property source, delimiter |
| File missing from `target/classes` | Wrong directory/include or `process-resources` did not run | Check resource set, run `clean process-resources` |
| `@team.label@` not replaced | Filter file not loaded, wrong key, or file missing | Check `<filters>` and `build.properties` |
| `src/main/resources/readme.txt` keeps token | Resource set has `filtering=false` | Expected behavior according to the sample POM |
| `application.properties` has runtime tokens replaced by Maven | Both Maven and framework use `${...}` | Switch to `@...@` or restrict delimiters |
| Binary resource corrupted | Binary was filtered as text | Separate folders or use `nonFilteredFileExtensions` |
| JAR still has old config file | Only ran `process-resources`, did not repackage | Run `mvn clean package` and inspect JAR |
| POM changed, yet running Java reads old mode | Running classpath/JAR from an older build | Rebuild and confirm correct artifact/path |
| Passed `-Dapp.mode` to `java` instead of Maven | Runtime property does not alter baked resource | Pass `-D` to the Maven build, or switch to runtime config |
| `ci` profile has no effect | Forgot `-Pci` on the build command | Check `help:active-profiles` and output |
| Vietnamese characters turn into garbage | Source/output/reader charsets mismatch | Configure encoding and use a matching `Reader` |
| Two resources overwrite `config.properties` | Resource sets share the same output path | Rename/change path, add `includes`/`excludes` |
| Secret accidentally ends up in JAR | Filtered a secret into a packaged file | Remove from artifact, use a secret manager |
| Test cannot find resource | File placed in wrong main/test directory | Check `target/classes` and `target/test-classes` |
| Maven fails downloading plugin | Repository/mirror/proxy/permission issue | Fix dependency/plugin resolution, not a filtering bug |
| Output file retains placeholder without value | No matching source property | Verify exact key in template/POM/filter file |
| Multi-module build yields different version/name | `project.*` is evaluated per module | Often expected; inspect the right module |

### Debugging workflow

1. Confirm the template path and actual POM.
2. Check `mvn -version` and profile/CLI flags.
3. Inspect `help:effective-pom` and `help:evaluate`.
4. Run `mvn -B -ntp clean process-resources`.
5. Compare source templates with output in `target/classes`.
6. Check binary safety, delimiters, and encoding.
7. Build with `mvn clean package`, then inspect JAR contents.
8. Run the Java class and check stdout from the right artifact.
9. Review for secrets or sensitive values before publishing.

## 16. Multi-module builds, code generation, and reproducible builds

**Multi-module:** `@project.artifactId@` and `@project.version@` pull values from the Maven project currently building, so modules can generate different build-info files. A parent POM can manage the Resources Plugin version via `pluginManagement`, but each module still needs the proper resource directories and filtering configuration. Inspect the effective POM of the **specific module** before drawing conclusions.

**Code generation:** Goals generating Java sources typically run at `generate-sources` and add a separate source root. Resource filtering does not run generators automatically and does not create source roots. If a generator produces `target/generated-resources/config.properties`, filtering that file succeeds only if the generator **runs before the copy phase/goal** and a resource set points to that directory.

**Reproducible builds:** Filtering unstable values such as timestamps, home directory paths, or environment-specific secrets can cause the same source/version to produce JARs with different bytes. If your organization requires reproducible releases, restrict filtering to controlled metadata and move deployment configuration to runtime. Do not treat a "green build" as proof that two artifacts with the same version have identical contents.

## 17. Self-check exercises

1. How does `filtering=true` differ from `filtering=false`?
2. Why does the source file `build-info.properties` still contain `@app.mode@` after building?
3. After `mvn process-resources`, in which directory do main resources appear?
4. Is `src/main/filters/build.properties` automatically packaged into the JAR?
5. Why doesn't `Properties.load(InputStream)` automatically interpret a file filtered as UTF-8?
6. If you run `mvn -Dapp.mode=staging clean package`, what is the Java `Mode` output line?
7. How do you preserve `${RUNTIME_REGION}` for the runtime framework while still replacing `@project.version@`?
8. Why should you avoid filtering images/ZIPs/PDFs?
9. How does `process-test-resources` differ from `process-resources` in terms of source and output files?
10. Can `help:effective-pom` replace inspecting the output files?
11. Why doesn't changing an environment variable after building modify a resource already inside the JAR?
12. If two resource sets produce the same `target/classes/config.properties`, how should you redesign them?

**Summary:** Resource filtering is **substituting values in text files during a Maven build** via `${...}` or `@...@`. Enable `<filtering>true</filtering>` on the right resource set, supply values from the POM/profiles/CLI/filter files, run `process-resources` or a later phase, and **open the actual output to verify**. Avoid corrupting binaries, leaking secrets, prematurely replacing runtime placeholders, and encoding mismatches.

## Official Apache Maven references

- [Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html)
- [Resources Plugin 3.3.1 — resources:resources](https://maven.apache.org/plugins-archives/maven-resources-plugin-3.3.1/resources-mojo.html)
- [Resources Plugin — Filtering Properties Files](https://maven.apache.org/plugins/maven-resources-plugin/examples/filtering-properties-files.html)
- [Resources Plugin — Escape Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/escape-filtering.html)
- [Resources Plugin — Binaries Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/binaries-filtering.html)
- [Resources Plugin — Include/Exclude](https://maven.apache.org/plugins/maven-resources-plugin/examples/include-exclude.html)
- [Maven — POM Reference](https://maven.apache.org/pom.html)
- [Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
