# Delimiters, Escaping, and Conflicts with Application Configuration Syntax in Maven

## 1. Problem: a placeholder can belong to Maven or to the application

In a Java Maven project, files under resource directories can be copied onto the classpath during a build. If **resource filtering** is enabled, Maven also searches for and replaces placeholders with values from the POM, properties, or filter files. For example, if a source file contains:

```properties
build.version=@project.version@
```

and the POM has version `1.0.0`, the output file in `target/classes` can become:

```properties
build.version=1.0.0
```

However, Spring Boot, deployment systems, or application templates also use placeholders, such as `${SERVICE_URL:http://localhost:8080}`. These are designed to be resolved **at runtime**, when the deployment environment provides the needed values. If Maven also recognizes `${...}` at build time, those tokens can be replaced prematurely whenever they match a Maven property, CLI flag, or CI environment variable.

Therefore, you must distinguish:

- **Build-time tokens:** use data known at build time such as `project.version`, `project.artifactId`, or `build.label`.
- **Runtime placeholders:** resolved by the framework or application when running; Maven should not substitute them.
- **Standalone text templates:** may contain `@...@` or `${...}` as literal data and should avoid filtering.
- **Binary resources:** must only be copied as raw bytes, never text-filtered.

**Guiding rule:** choose a dedicated delimiter for Maven and restrict filtering strictly to the files that need it. For Spring applications, configuring Maven to **use only `@...@`** generally preserves `${...}` runtime placeholders.

This lesson explains default and custom delimiters, `useDefaultDelimiters`, `escapeString`, format conflicts, scoping filtering, a complete Maven 3.9/Java 17 example, and a pre-packaging QA workflow.

## 2. Which phase does resource filtering happen in?

For a project with `packaging=jar`, the typical lifecycle includes these steps:

```text
validate
   |
generate-resources
   |
process-resources        -> resources:resources
   |
compile                  -> compiler:compile
   |
process-test-resources   -> resources:testResources
   |
test-compile             -> compiler:testCompile
   |
test                    -> surefire:test
   |
package                 -> jar:jar
```

This is a simplified diagram and does not list every phase. `resources:resources` reads `project.build.resources` and copies main resources into `project.build.outputDirectory`, defaulting to `target/classes`. `resources:testResources` uses `project.build.testResources` and typically outputs to `target/test-classes`.

**The Maven Resources Plugin does not compile Java.** The Compiler Plugin compiles main/test sources after the relevant resource phases have run. Invoking `compiler:compile` directly does not mean Maven has run `process-resources`. To test the standard pipeline, use `mvn process-resources`, `mvn compile`, or a later phase.

Filtering applies only when a resource is marked `<filtering>true</filtering>`, or when an effective parent/packaging/plugin configuration enables it. The fact that Maven knows a property does not mean it automatically replaces tokens in every file in the repository.

Example enabling filtering for a directory:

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

This is a **POM snippet**, not a standalone POM. Enabling filtering too broadly can unintentionally process templates, JSON, YAML, XML, or binary files. A better approach is usually separating them:

```text
src/main/resources-filtered/  -> filtering=true
src/main/resources/           -> filtering=false
```

After building, inspect **the copied files in `target/classes`**, not just the source. Maven never modifies source files to perform filtering.

## 3. Delimiters: which syntax does Maven recognize for tokens?

### 3.1. Default delimiters of Maven Resources Plugin 3.3.1

Two common forms are used:

```text
${property.name}
@property.name@
```

POM example:

```xml
<properties>
    <build.label>demo</build.label>
</properties>
```

If a file has filtering enabled and these delimiters are active, `@build.label@` or `${build.label}` can be replaced with `demo`.

Filter value sources can include Maven project properties, user/system properties, filter files, and eligible project values. A token left untouched by Maven locally is not guaranteed to stay untouched in CI; profiles or `-D` flags may introduce a property with the same name later.

### 3.2. Custom delimiter syntax

The Resources Plugin specifies the format:

```text
beginToken*endToken
```

In this configuration string, `*` separates the prefix and suffix; it is not a glob or regex wildcard. For example:

```xml
<delimiters>
    <delimiter>${*}</delimiter>
    <delimiter>@</delimiter>
</delimiters>
```

`${*}` specifies starting with `${` and ending with `}`. When both sides are identical, writing `@` suffices instead of `@*@`. You can create custom pairs like `<delimiter>[[*]]</delimiter>`, but you must ensure they do not clash with another template engine's syntax.

### 3.3. `useDefaultDelimiters` — the decisive parameter

In Resources Plugin 3.3.1:

- `<useDefaultDelimiters>true</useDefaultDelimiters>` is the default: **adds** the default delimiters alongside any custom delimiters.
- `<useDefaultDelimiters>false</useDefaultDelimiters>`: uses only the delimiters you declare.

To make Maven **replace only `@name@` tokens** and ignore `${name}`, you must configure **both**:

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

This is a plugin fragment inside `<build><plugins>`. **Simply adding `@` without setting `false` is not enough**, because Maven will still apply the default `${*}`. This is one of the most common reasons Spring placeholders get replaced accidentally.

Even with `@`-only enabled, a template file containing `@customer.name@` can still be processed if that file is filtered and Maven has a property of the same name. No delimiter choice replaces choosing the **right file scope**.

## 4. Why do Spring placeholders conflict with Maven?

### 4.1. Build time and runtime have different data

Maven typically knows `project.version`, `project.name`, POM properties, CLI user properties, and filter values. Spring or a runtime application reads environment variables, system properties, configuration sources, and defaults according to its own rules.

Spring configuration example:

```properties
service.url=${SERVICE_URL:http://localhost:8080}
message.template=${user.name}
```

If Maven recognizes the `${*}` delimiter, it may evaluate these tokens as Maven properties. `user.name` likely exists on the build machine and turns into the CI runner's username; thus a placeholder meant for runtime is prematurely frozen into a literal.

With Maven configured for `@`-only and filtering enabled on the file, Spring placeholders `${...}` **do not match Maven's delimiter**, so they stay intact in the output. When the real application starts, Spring gets to resolve them.

### 4.2. The YAML case

YAML source:

```yaml
app:
  build-version: "@project.version@"
service:
  url: "${SERVICE_URL:http://localhost:8080}"
```

When the Maven project version is `1.0.0` and `@`-only is active, expected output:

```yaml
app:
  build-version: "1.0.0"
service:
  url: "${SERVICE_URL:http://localhost:8080}"
```

Place quotes around `@project.version@` because a YAML plain scalar starting with `@` can be invalid. For placeholders containing `:`, quotes also help avoid parser ambiguity.

### 4.3. Spring Boot parent and running the application

According to Spring Boot documentation, `spring-boot-starter-parent` can provide a filtering setup using `@...@` to avoid conflicting with Spring's `${...}` syntax. However, do not assume every project uses that parent or has not overridden its configuration. Check the **effective POM**.

Additionally, some ways of running `spring-boot:run` may put `src/main/resources` directly onto the classpath via the `addResources` option, **bypassing filtered output** to support hot reload. If Maven packaging works properly yet running inside an IDE shows literal `@project.version@`, inspect the classpath/run configuration before blaming the Resources Plugin.

### 4.4. Do not let build time and runtime share "ownership" of a token

An application config file may intentionally use both:

```properties
application.build-version=@project.version@
server.port=${PORT:8080}
```

If the namespaces are separated, Maven changes only `build-version`, while runtime still receives `${PORT:8080}`. If the default `${*}` is left active, a new profile or build property could unexpectedly bake a port at build time. **It is best to eliminate the conflict by design**, rather than hoping all build environments lack matching property names.

## 5. Escaping: keeping an expression intact inside a filtered file

### 5.1. `escapeString` is the Maven Resources Plugin escape

If you must preserve a token that Maven would otherwise recognize, the plugin supports an escape prefix:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <escapeString>\</escapeString>
    </configuration>
</plugin>
```

With the `${*}` delimiter active and version `1.0.0`:

```text
Resource input:
literal=\${project.version}
normal=${project.version}

Filtered output:
literal=${project.version}
normal=1.0.0
```

The escape prefix `\` is removed and the escaped token is kept literal; the unescaped token is interpolated. This is **Maven filtering**, not automatic Spring logic or a Java parser.

### 5.2. A double backslash is not a "stronger escape"

The plugin documentation gives an example illustrating the semantics when the escape prefix is a single backslash:

```text
\${foo}    -> ${foo}
\\${foo}   -> \\value-of-foo
```

The second line shows the case where Maven knows the value of `foo`; adding a second backslash can allow interpolation to happen and produce an unexpected number of backslashes. Do not apply Java string literal intuition to raw resource text.

**Three distinct escaping layers** may be involved simultaneously:
1. Maven's `escapeString` when filtering the source resource.
2. The syntax of the post-filtered file (`.properties`, YAML, JSON, XML).
3. The framework/parser/application reading the file at runtime.

Therefore, compare **input → target output → runtime value**, rather than reading only the source.

### 5.3. When should you avoid `escapeString`?

If there are hundreds of `${...}` runtime placeholders in Spring configurations, requiring a leading `\` before all of them is hard to maintain. Any newly added unescaped placeholder could be processed by Maven; other parsers also have their own escape syntax. In this situation, **switching the Maven delimiter to `@`-only** is simpler and clearer.

Use `escapeString` for occasional exceptions inside files that must filter both forms; do not treat it as the default protection for all YAML/JSON/properties files.

## 6. Related parameters to understand

### 6.1. Windows path escaping

`escapeWindowsPaths` defaults to `true` in Resources Plugin 3.3.1, helping escape `\` and `:` characters in Windows-style paths during filtering. It is **different** from `escapeString` used for preserving tokens. If a value like `C:\work\data` is substituted into a properties file and Java misreads it, inspect the bytes/text in `target/classes` and `Properties.load` syntax; do not tweak `escapeString` blindly.

Whenever possible, avoid baking absolute build-machine paths into a JAR; use relative paths or proper runtime configuration.

### 6.2. Charset of filtered resources

Set the encoding explicitly:

```xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

The plugin's `encoding` controls filtered text; `propertiesEncoding` (since plugin 3.2.0) controls filtered `.properties` files. To configure them explicitly:

```xml
<configuration>
    <encoding>UTF-8</encoding>
    <propertiesEncoding>UTF-8</propertiesEncoding>
</configuration>
```

However, **Maven writing UTF-8 does not guarantee the application reads UTF-8 automatically**. Java's `Properties.load(InputStream)` traditionally handles ISO-8859-1 and Unicode escapes; use `Properties.load(Reader)` with `InputStreamReader(..., UTF_8)` if the file is actually UTF-8. The Java example below deliberately uses a `Reader` to avoid conflating these two layers.

### 6.3. Do not filter binary assets

Maven filtering is text substitution and is unsuitable for running across PDFs, ZIPs, JARs, fonts, images, or other binary data. By default, the plugin skips filtering for certain image extensions such as `jpg`, `jpeg`, `gif`, `bmp`, and `png`, and you can add more:

```xml
<nonFilteredFileExtensions>
    <nonFilteredFileExtension>pdf</nonFilteredFileExtension>
    <nonFilteredFileExtension>zip</nonFilteredFileExtension>
    <nonFilteredFileExtension>woff2</nonFilteredFileExtension>
</nonFilteredFileExtensions>
```

A stronger approach is separating binary files, email templates, and files with runtime tokens into an **unfiltered resource directory**. Even valid SVG/JSON/XML text can contain meaningful `@...@` strings, so do not filter a file merely because it is text.

### 6.4. Filenames and multiline tokens

`fileNameFiltering` (default `false`) controls whether tokens are processed in **file or folder names**; do not assume enabling content filtering will rename `@version@.txt`. `supportMultiLineFiltering` (default `false`) affects matching end tokens across newlines. For simple configurations, use single-line tokens and static filenames to avoid unpredictable behavior.

## 7. Complete Java 17 example: `@...@` replaced, `${...}` preserved

### 7.1. Goal

We will create a project with:
- two properties files **with filtering**;
- one text template **without filtering**;
- a Java class reading the output files from the classpath;
- Maven `@`-only with `useDefaultDelimiters=false`.

No Spring Boot runtime is needed: the goal of the demo is to verify **what the Maven Resources Plugin writes**, not to pretend Java resolves Spring placeholders automatically.

### 7.2. Directory structure

```text
resource-token-lab/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/filtering/App.java
        ├── resources-filtered/
        │   ├── build-info.properties
        │   └── application.properties
        └── resources/
            └── templates/prompt.txt
```

`src/main/resources-filtered` is not a default Maven directory: it works because it is declared in the POM. No two input files share the same relative path, avoiding ambiguous overwrites.

### 7.3. Complete POM

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>resource-token-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <build.label>demo</build.label>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources-filtered</directory>
                <filtering>true</filtering>
            </resource>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

In this POM, `build.label=demo` is a Maven property; `project.version` is `1.0.0`. Only `resources-filtered` undergoes text filtering, while `src/main/resources` is copied verbatim. Standard `jar` packaging already binds the Resources Plugin to `process-resources`; do not add a duplicate plugin execution.

### 7.4. File `build-info.properties`

Create `src/main/resources-filtered/build-info.properties`:

```properties
build.version=@project.version@
build.label=@build.label@
```

Both tokens belong to Maven and are replaced during filtering.

### 7.5. File `application.properties`

Create `src/main/resources-filtered/application.properties`:

```properties
service.url=${SERVICE_URL:http://localhost:8080}
message.template=${user.name}
```

This file **still has `filtering=true`**, but Maven only recognizes `@...@`, so the two `${...}` placeholders are preserved. A real Spring application can resolve them at runtime; this Java demo simply prints the raw values.

### 7.6. Unfiltered template file

Create `src/main/resources/templates/prompt.txt`:

```text
Template @should.stay@ and ${runtime.name}
```

Because this directory has `filtering=false`, the content is copied verbatim even if Maven has a property named `should.stay`.

### 7.7. Runnable Java 17 class

Create `src/main/java/com/example/filtering/App.java`:

```java
package com.example.filtering;

import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    private static Properties loadProperties(String path)
            throws IOException {
        try (InputStream in = App.class.getClassLoader()
                .getResourceAsStream(path)) {
            if (in == null) {
                throw new FileNotFoundException(path);
            }
            Properties props = new Properties();
            props.load(new InputStreamReader(
                    in, StandardCharsets.UTF_8));
            return props;
        }
    }

    private static String loadText(String path)
            throws IOException {
        try (InputStream in = App.class.getClassLoader()
                .getResourceAsStream(path)) {
            if (in == null) {
                throw new FileNotFoundException(path);
            }
            return new String(in.readAllBytes(),
                    StandardCharsets.UTF_8).strip();
        }
    }

    public static void main(String[] args) throws IOException {
        Properties build = loadProperties("build-info.properties");
        Properties app = loadProperties("application.properties");

        System.out.println("build.version="
                + build.getProperty("build.version"));
        System.out.println("build.label="
                + build.getProperty("build.label"));
        System.out.println("service.url="
                + app.getProperty("service.url"));
        System.out.println("message.template="
                + app.getProperty("message.template"));
        System.out.println("template="
                + loadText("templates/prompt.txt"));
    }
}
```

This class uses only the Java Standard Library, reads files from the classpath, and requires no external dependencies. `Properties.load(Reader)` reads UTF-8 via `Reader`. `readAllBytes` and `strip` are available in Java 17. The printed lines are deterministic and do not depend on the username, time, network, or environment variables of the build machine.

### 7.8. Process resources and inspect the output

Inside `resource-token-lab`:

```bash
mvn -version
mvn clean process-resources
```

After completion, you should have:

```text
target/classes/build-info.properties
target/classes/application.properties
target/classes/templates/prompt.txt
```

File `target/classes/build-info.properties`:

```properties
build.version=1.0.0
build.label=demo
```

File `target/classes/application.properties`:

```properties
service.url=${SERVICE_URL:http://localhost:8080}
message.template=${user.name}
```

File `target/classes/templates/prompt.txt`:

```text
Template @should.stay@ and ${runtime.name}
```

Sources under `src/main` are not modified. That is the key distinction between an **input resource** and a **filtered copy**.

### 7.9. Compile and run the app

```bash
mvn clean compile
java -cp target/classes com.example.filtering.App
```

**Exact Java stdout:**

```text
build.version=1.0.0
build.label=demo
service.url=${SERVICE_URL:http://localhost:8080}
message.template=${user.name}
template=Template @should.stay@ and ${runtime.name}
```

These are the five lines from `App.main()`, not the entire log of `mvn clean compile`. The Maven log also prints goal/plugin info and build status.

### 7.10. Package the JAR

```bash
mvn clean package
jar tf target/resource-token-lab-1.0.0.jar
```

Main expected entries in the JAR:

```text
build-info.properties
application.properties
templates/prompt.txt
com/example/filtering/App.class
```

`META-INF` entries may also be present. The POM does not configure a manifest `Main-Class`, so `java -jar` is not how this demo runs; use `java -cp target/classes com.example.filtering.App` as shown above.

## 8. Before-and-after experiment: enabling default delimiters

### 8.1. Observing a runtime token get replaced

Temporarily change:

```xml
<useDefaultDelimiters>true</useDefaultDelimiters>
```

and change one line in `application.properties`:

```properties
message.template=${build.label}
```

After:

```bash
mvn clean process-resources
```

Maven now recognizes `${*}` and knows `build.label=demo`, so the line can become:

```properties
message.template=demo
```

This illustrates the conflict: the same syntax is being processed by Maven before the runtime framework. Other tokens might stay intact if Maven lacks a matching property, but that **does not make the configuration safe** on another machine.

Restore `useDefaultDelimiters=false` and `message.template=${user.name}`.

### 8.2. Experimenting with `escapeString`

Temporarily enable default `${*}` and add to the plugin configuration:

```xml
<escapeString>\</escapeString>
```

In a **filtered** test resource:

```text
literal=\${project.version}
expanded=${project.version}
```

After `process-resources` with project version `1.0.0`:

```text
literal=${project.version}
expanded=1.0.0
```

This is only a side experiment, **not the original runnable POM**. Afterward, restore the `@`-only delimiter to avoid risking hundreds of runtime tokens.

### 8.3. Changing the `build.label` property

In the original POM, replace `<build.label>demo</build.label>` with `<build.label>qa</build.label>`, keeping `useDefaultDelimiters=false`. Run `mvn clean compile` and then Java. `build.label` on stdout will become `qa`, while `${SERVICE_URL:...}`, `${user.name}`, and the unfiltered template remain unchanged. Restore `demo` after testing.

## 9. Scoping filtering with `includes` and `excludes`

Another option is using **two resource entries on the same directory** with non-overlapping file sets:

```xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>true</filtering>
        <includes>
            <include>build-info.properties</include>
        </includes>
    </resource>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>false</filtering>
        <excludes>
            <exclude>build-info.properties</exclude>
        </excludes>
    </resource>
</resources>
```

This is a **replacement for the `<resources>` configuration**, not something to paste alongside the demo POM's entries. It filters only `build-info.properties`, while YAML, XML, JSON, email templates, and binaries are simply copied. Avoid having two entries copy the same file path and causing unclear overwrites.

`filtering=false` **does not mean a file is excluded from packaging**; it only disables token processing. To omit a file from the artifact, use appropriate `excludes` or packaging rules.

## 10. Value sources and the risk of inconsistent builds

### 10.1. POM and CLI

Example:

```xml
<properties>
    <build.label>demo</build.label>
</properties>
```

A resource with `label=@build.label@` is substituted by Maven using the resolved value. The CLI can pass:

```bash
mvn -Dbuild.label=release-candidate clean process-resources
```

The result depends on property sources and precedence in that build's model; for reproducibility, control the POM, parents/profiles, filters, and `-D` flags. Do not define the same key across multiple sources and guess; it is better to have one clearly managed source and test the output.

### 10.2. Filter files

Maven can read additional properties files via:

```xml
<build>
    <filters>
        <filter>src/main/filters/build.properties</filter>
    </filters>
</build>
```

With the file:

```properties
build.banner=Demo Application
```

a resource containing `banner=@build.banner@` can be substituted during filtering. This is an **additional example** outside the runnable file set. If you add the POM snippet, create the filter file first; avoid placing secrets inside it.

### 10.3. Do not filter credentials into artifacts

Do not write a resource with `password=@db.password@` and let the Maven build insert the production password. The value will reside in `target/classes` and the JAR/WAR, making it easy to extract. Rather than packaging secrets into artifacts, use environment variables or a secret manager **at runtime**. When debug logs print properties, redact or strip sensitive values before sharing.

## 11. Configuration formats prone to subtle errors

**Spring `application.properties`:** use `@project.version@` for build metadata and keep `${PORT:8080}` for runtime. If you customize the Maven parent, check the effective POM and output instead of assuming the setup is right.

**YAML:** quote tokens `"@project.version@"`; quote placeholders containing colons; Maven does not validate YAML automatically. Substituted values containing quotes or newlines can break syntax.

**JSON:** an input like:

```json
{
  "buildVersion": "@project.version@",
  "endpoint": "${API_URL}"
}
```

can be handled properly with `@`-only. However, Maven does not JSON-escape values containing `"` or newlines; for complex values, use a dedicated JSON serializer or template engine.

**XML:** an XML resource with an attribute `version="@project.version@"` can become invalid XML if the value contains unescaped `&` or `<`. Filtering is text substitution, not an XML writer.

**Shell, Compose, environment, and template files:** syntax like `${VAR}`, `@NAME@`, or similar markers may belong to the runtime tool itself. Keep them in an unfiltered directory unless you intentionally want Maven to replace them.

**Test resources:** `resources:testResources` reads the separate `<build><testResources>` configuration. Do not assume changes to `<build><resources>` for main apply identically to golden files or test snapshots.

## 12. Common errors and diagnostic workflow

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `@project.version@` does not change | File not filtered, missing delimiter, wrong directory | Check resources config and `target/classes` |
| `${user.name}` replaced with CI username | Default delimiter `${*}` is still active | Use `@` and `useDefaultDelimiters=false` |
| Added `@`, yet Spring placeholder is still processed | Forgot `useDefaultDelimiters=false` | Fix config, run clean build |
| Token untouched locally, replaced on CI | Matching property exists in the other environment | Separate namespaces, control inputs |
| `\${foo}` keeps backslash unexpectedly | `escapeString` not configured or misconfigured | Check plugin config and target output |
| Double slash causes token interpolation | Multiple escaping layers | Test input, Maven output, and runtime parser |
| Template `@name@` replaced | Template sits in a filtered directory | Move to unfiltered resources |
| Vietnamese text corrupted | Maven/reader encodings mismatch | Set UTF-8, load with a `Reader` |
| Windows paths corrupted | `escapeWindowsPaths` and properties parser interaction | Inspect target file and runtime value |
| Binary/JAR/font corrupted | Filtering applied to non-text bytes | Separate directory and exclude extensions |
| JSON/YAML/XML fails to parse | Substituted value not format-escaped | Quote, encode, validate format |
| Source keeps token, target changed | Expected: Maven only filters the copy | Do not edit source to verify |
| IDE run sees different tokens than package | IDE uses raw resources or different classpath | Check run config and build output |
| Secrets leaked in JAR | Used filtering for credentials | Switch to runtime secrets; handle leak |
| Resource missing from artifact | Wrong `includes`/`excludes`/path | Check `target/classes` and JAR entries |

### Sequential verification steps

1. Identify the exact source file and corresponding output file; do not inspect the wrong one.
2. Run `mvn clean process-resources` to clear stale output.
3. Check `<resource>` for the right directory, `<filtering>`, and `includes`/`excludes`.
4. Check `maven-resources-plugin` version and `<delimiters>`.
5. Check `useDefaultDelimiters`, `escapeString`, and `escapeWindowsPaths`.
6. Check `encoding`, `propertiesEncoding`, and the runtime reader.
7. Inspect `target/classes` and the released artifact contents.
8. Compare the POM, parent, profiles, and CLI/filter files between CI and local.
9. Add automated tests ensuring runtime placeholders remain intact.

Commands to inspect metadata and configuration:

```bash
mvn -version
mvn clean process-resources
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:describe "-Dplugin=org.apache.maven.plugins:maven-resources-plugin:3.3.1" -Dgoal=resources -Ddetail=true
mvn clean package
jar tf target/resource-token-lab-1.0.0.jar
```

`help:effective-pom` reflects the POM after inheritance/profiles, while `help:describe` reflects plugin goal metadata. Neither **replaces reading the post-filtered file**. `-X` debug output can reveal infrastructure/secrets; use and share it only after redacting sensitive data.

## 13. Self-assessment exercises

**Exercise 1.** Only `<delimiter>@</delimiter>` is added without declaring `useDefaultDelimiters`; is `${user.name}` safe from Maven? **Not reliably**, because the default remains `true`.

**Exercise 2.** POM version `1.0.0`, `@`-only filtering. The file has `version=@project.version@` and `url=${API_URL}`. What is the output? **`version=1.0.0`, `url=${API_URL}`**.

**Exercise 3.** With `escapeString=\` and delimiter `${*}`, what does `\${project.version}` become? **`${project.version}`**, without the escape backslash.

**Exercise 4.** An email template file contains `@customer.name@`. The Maven POM also has a `customer.name` property. How do you avoid unintended replacement? **Place the template in unfiltered resources**.

**Exercise 5.** Why quote `"@project.version@"` in YAML? Because a plain scalar starting with `@` may be invalid to a YAML parser.

**Exercise 6.** A `.woff2` resource in a filtered directory is corrupted. How do you fix it? **Do not text-filter binaries; separate the directory or use `nonFilteredFileExtensions`**.

**Exercise 7.** Maven filters as UTF-8, yet Java `Properties.load(InputStream)` misreads Unicode. Why? Because that API follows a different encoding contract; use `Properties.load(Reader)` with UTF-8.

**Exercise 8.** Maven leaves `@project.version@` in the source, but target has `1.0.0`. Is that right? **Yes**, filtering operates on the copied file.

**Exercise 9.** Should you populate a production password via `@db.password@` into the JAR? **No**, use runtime secret injection.

**Exercise 10.** Why doesn't `filtering=false` prevent a secret file from entering the JAR? Because it **only disables text substitution**, without excluding the file from being copied.

## 14. Pre-merge checklist

- [ ] Identify which files genuinely need build-time values.
- [ ] Choose a Maven delimiter distinct from runtime placeholders.
- [ ] Set `useDefaultDelimiters` explicitly.
- [ ] Scope `<resources>` and `includes`/`excludes` instead of filtering everything unnecessarily.
- [ ] Verify escaping and the target file's parser after Maven runs.
- [ ] Do not filter binary assets, email templates, or runtime fixtures.
- [ ] Align filtering charset with the runtime reader's charset.
- [ ] Never package secrets via Maven token substitution.
- [ ] Pin plugin versions and inspect the effective POM.
- [ ] Inspect `target/classes` and the files inside the JAR.
- [ ] Have a test confirming that runtime placeholders remain intact.

**Remember:** The Maven Resources Plugin performs **text substitution at build time**. If the application uses `${...}` at runtime, enabling `${*}` filtering easily causes conflicts. Configuring `<delimiter>@</delimiter>` with `<useDefaultDelimiters>false</useDefaultDelimiters>` and **intentionally scoping filtered resources** is a clear, verifiable design. `escapeString` handles edge cases; checking actual output is always necessary.

### Official documentation

- [Apache Maven — Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html)
- [Apache Maven Resources Plugin 3.3.1 — resources:resources](https://maven.apache.org/plugins-archives/maven-resources-plugin-3.3.1/resources-mojo.html)
- [Apache Maven Resources Plugin 3.3.1 — Escape Filtering](https://maven.apache.org/plugins-archives/maven-resources-plugin-3.3.1/examples/escape-filtering.html)
- [Apache Maven Resources Plugin — Filtering Properties Files](https://maven.apache.org/plugins/maven-resources-plugin/examples/filtering-properties-files.html)
- [Spring Boot — Automatic Property Expansion Using Maven](https://docs.spring.io/spring-boot/how-to/properties-and-configuration.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
