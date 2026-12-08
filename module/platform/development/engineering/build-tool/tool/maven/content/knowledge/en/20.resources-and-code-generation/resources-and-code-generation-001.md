# Maven Resources Plugin and the `resources` and `testResources` Goals

## 1. What are resources and why does Maven need to copy them?

A Java project includes many files that are not source code: `application.properties`, `.yaml`, `.xml`, templates, images, localization files, text files, metadata, fixtures used in tests, or files that need to be accessed via the classpath. These files are called **resources**. The Maven Resources Plugin helps **copy** them from the source tree into the build output and **can filter their content** to substitute tokens using Maven properties.

Two goals to distinguish:

- **`resources:resources`**: processes **main resources**, typically reads `src/main/resources` and copies them into **`target/classes`**; bound by default to the **`process-resources`** phase.
- **`resources:testResources`**: processes **test resources**, typically reads `src/test/resources` and copies them into **`target/test-classes`**; bound by default to the **`process-test-resources`** phase.

These two goals do not compile Java code and do not run unit tests. Compilation is performed by the Maven Compiler Plugin, and unit tests are typically executed by the Maven Surefire Plugin. Running `mvn test` in a standard `jar` project executes the necessary phases to process main and test resources before tests actually run.

**Scenario:** the application needs to read `banner.txt` and `app.properties` from the classpath; unit tests also need `fixtures/sample.txt` and `test.properties`. You want Maven to replace `@project.version@` with the current version during the build, without modifying the `${spring.profiles.active}` placeholder intended for runtime. The Maven Resources Plugin solves this requirement when **sources**, **filtering**, and **delimiters** are configured properly.

After this lesson, readers will be able to:

1. Explain phases, goals, main resources, and test resources.
2. Distinguish `target/classes`, `target/test-classes`, and resource roots in the POM.
3. Configure `<resources>`, `<testResources>`, `filtering`, `includes/excludes`, and `targetPath`.
4. Understand filtering with `@...@` or `${...}`, filter files, and encoding.
5. Protect binary files from filtering, prevent secret leaks, and avoid duplicate output paths.
6. Read files using Java 17's `ClassLoader` and verify resources inside a JAR.
7. Use `resources:resources`, `resources:testResources`, or lifecycle phases appropriately for debugging.
8. Run a complete Java 17 + JUnit 5 example and independently verify stdout, test output, and the artifact.

## 2. Comparing `resources` with `testResources`

| Question | `resources:resources` | `resources:testResources` |
| --- | --- | --- |
| Purpose | Copies resources used by application code | Copies resources exclusively for tests |
| Default source | `src/main/resources` | `src/test/resources` |
| Source declaration in POM | `build/resources` | `build/testResources` |
| Default phase | `process-resources` | `process-test-resources` |
| Default output | `${project.build.outputDirectory}` — typically `target/classes` | `${project.build.testOutputDirectory}` — typically `target/test-classes` |
| Packaged into main JAR by default? | Usually yes, because the JAR takes main output | No, because a standard JAR does not include test output |
| Can use filtering? | Yes | Yes |
| Automatically compiles Java? | No | No |
| Automatically runs JUnit tests? | No | No |

**A very important distinction:** Maven does not copy main resources into the test output just so unit tests can read them. The standard test classpath contains **both `target/test-classes` and `target/classes`**, so unit tests can read `app.properties` in `target/classes` and fixtures in `target/test-classes`. Do not confuse **being on the test classpath** with **being copied by `testResources`**.

### 2.1. Goals are different from lifecycle phases

These commands have different semantics:

~~~bash
mvn process-resources
mvn org.apache.maven.plugins:maven-resources-plugin:3.5.0:resources
mvn process-test-resources
mvn org.apache.maven.plugins:maven-resources-plugin:3.5.0:testResources
~~~

A command starting with a phase name instructs Maven to run **the default lifecycle up to that phase**. A command specifying a plugin/goal invokes only **a single goal directly**, without automatically running the compilation or test lifecycle. You can invoke `resources:resources` to quickly verify copying/filtering without compiling, but if the project needs compiled classes or test results, you still need to invoke the appropriate phase.

In `jar` packaging, the default bindings typically bind the `resources` goal to `process-resources` and the `testResources` goal to `process-test-resources`. Therefore, if you only want to adjust the Resources Plugin configuration, **there is no need to add a new execution for those same two goals**; adding an execution with a different ID to the same phase can cause the copy step to run twice.

## 3. Main sequence of steps in the Maven lifecycle

Simplified diagram:

~~~text
validate
  |
generate-resources
  |
process-resources         -> resources:resources
  |                         -> main output (target/classes)
compile                   -> compiler:compile
  |
generate-test-resources
  |
process-test-resources    -> resources:testResources
  |                         -> test output (target/test-classes)
test-compile              -> compiler:testCompile
  |
test                      -> surefire:test
  |
package                   -> jar:jar
  |
verify
~~~

These are only the relevant phases, **not a complete list** of every phase in the default lifecycle. The Maven execution plan depends on `packaging`, declared plugins/executions, the parent POM, and profiles.

Running `mvn clean verify` executes the clean lifecycle and the default lifecycle up to `verify`. In a typical configuration, resource files are copied before source/test code needs to read them, and `jar:jar` packages the main output after compilation.

### 3.1. Main resources and source code share `target/classes`

The Maven Compiler Plugin typically writes main `.class` files to `target/classes`. The Maven Resources Plugin also places **main resources** into that directory, so the files coexist on the classpath root:

~~~text
target/classes/
├── dev/example/Main.class
├── banner.txt
└── config/app.properties
~~~

Java example:

~~~java
InputStream input = Main.class.getClassLoader()
        .getResourceAsStream("config/app.properties");
~~~

This call does not access `src/main/resources` directly; it searches the configured runtime classpath. That is why resources remain readable inside a JAR when the classpath is set up properly, even though the source tree is not present on the server.

### 3.2. Test resources do not automatically end up in the release JAR

In `jar` packaging, the standard JAR Plugin packages `target/classes`, **not `target/test-classes`**. Test fixtures should be placed in `src/test/resources` to avoid ending up in the application artifact. However, Shade, Assembly, WAR, or Docker packaging may have special configurations; inspect the **actual artifact** rather than assuming from folder names.

## 4. Default directories and POM configuration

Maven Standard Directory Layout:

~~~text
my-project/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   │       ├── config/app.properties
│   │       └── images/logo.png
│   └── test/
│       ├── java/
│       └── resources/
│           └── fixtures/example.txt
└── target/             (created by Maven)
~~~

If there are no special requirements, Maven already knows these two standard resource directories; you **do not need to declare them explicitly** for them to be copied.

Configure the main resource root when needed:

~~~xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
    </resources>
</build>
~~~

Configure the test resource root:

~~~xml
<build>
    <testResources>
        <testResource>
            <directory>src/test/resources</directory>
            <filtering>false</filtering>
        </testResource>
    </testResources>
</build>
~~~

These are **fragments placed under `<project>`**, not a complete POM. Once you declare custom `resources` or `testResources`, you must list every source root you want to keep; do not assume the default directory is still added automatically once you replace the list with a custom one.

### 4.1. Commonly used fields in a resource entry

| Field | Meaning |
| --- | --- |
| `<directory>` | Source directory relative to the project basedir or an appropriate path |
| `<filtering>` | Whether to process tokens in the content; defaults to `false` |
| `<includes>` | File patterns to be copied |
| `<excludes>` | File patterns not to be copied |
| `<targetPath>` | Subdirectory path inside `outputDirectory` |
| `<build><filters>` | Files containing filter properties used during filtering |

Includes/excludes example:

~~~xml
<resource>
    <directory>src/main/resources</directory>
    <filtering>false</filtering>
    <includes>
        <include>**/*.xml</include>
        <include>**/*.properties</include>
        <include>**/*.txt</include>
    </includes>
    <excludes>
        <exclude>**/*-local-only.*</exclude>
        <exclude>**/private/**</exclude>
    </excludes>
</resource>
~~~

Patterns use Ant-style notation and are **relative to the resource directory**. An `include` does not override an `exclude`: an excluded file will not be copied even if it also matches `includes`. Check the actual path (e.g., `secret/private/config.txt`) rather than looking only at the filename.

### 4.2. `targetPath` changes the destination location in the output

~~~xml
<resource>
    <directory>src/main/resources/legal</directory>
    <targetPath>META-INF/legal</targetPath>
    <filtering>false</filtering>
</resource>
~~~

For example, `src/main/resources/legal/NOTICE.txt` will be placed at `target/classes/META-INF/legal/NOTICE.txt` under the default main output configuration. `targetPath` is a **subpath** inside the output, not a path to replace the entire Maven build directory.

### 4.3. Multiple resource roots

A project needs to separate raw main resources from filtered main resources:

~~~xml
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
~~~

Both roots copy into the main output; they do not create two separate classpaths. If both contain `config/app.properties`, they may both write to the same `target/classes/config/app.properties`: a **collision** causes the result to depend on ordering and change detection. The safe solution is to avoid duplicate relative paths or differentiate via `targetPath`.

## 5. Test resources with multiple directories and fixtures

Test resource roots can also consist of two groups:

~~~xml
<testResources>
    <testResource>
        <directory>src/test/resources</directory>
        <filtering>false</filtering>
    </testResource>
    <testResource>
        <directory>src/test/resources-filtered</directory>
        <filtering>true</filtering>
        <includes>
            <include>**/*.properties</include>
        </includes>
    </testResource>
</testResources>
~~~

This helps to:

- Copy `.json`, `.txt`, sample images, and test documents into `target/test-classes` **byte-for-byte**.
- Separately filter a `test.properties` file when build-time parameters are needed.
- Keep test-only data out of the main JAR.

### 5.1. Non-existent resource directories

In some projects without `src/test/resources`, Maven may skip a non-existent directory and still report `BUILD SUCCESS`. That is not necessarily an error. However, if you **expect** a fixture to be there, verify the spelling, working directory, profiles, and effective POM rather than relying solely on the build status.

### 5.2. Skip flags have different effects

`-DskipTests` typically makes Surefire **skip running tests**, without necessarily skipping compilation or copying test resources. `-Dmaven.test.skip=true` can skip the test lifecycle more broadly; in Resources Plugin 3.5.0, the `testResources` goal has a `skip` parameter bound to the user property `maven.test.skip`. When test fixtures are missing, read the log for each goal and the effective skip property rather than guessing from the flag name alone.

## 6. Filtering: replacing tokens in resources at build time

Filtering is **text substitution** at build time. A file declared with `filtering=true` can contain:

~~~properties
app.name=@app.display.name@
app.version=@project.version@
~~~

In the POM:

~~~xml
<properties>
    <app.display.name>resource-lab</app.display.name>
</properties>
~~~

With project version `1.0.0` and delimiter `@`, the output is:

~~~properties
app.name=resource-lab
app.version=1.0.0
~~~

Token value sources can be Maven project properties, model information, filter files, system/user properties, or `-D` values on the CLI. **Do not confuse Maven filtering with runtime placeholder resolution in Spring or another framework.**

### 6.1. Default delimiters

The Resources Plugin supports common token forms:

~~~text
${property.name}
@property.name@
~~~

To prevent Maven from processing `${...}` intended for a runtime framework, you can disable default delimiters and use only `@...@`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.5.0</version>
    <configuration>
        <useDefaultDelimiters>false</useDefaultDelimiters>
        <delimiters>
            <delimiter>@</delimiter>
        </delimiters>
    </configuration>
</plugin>
~~~

After this, `@project.version@` is replaced, while `${spring.profiles.active}` **is not a Maven filtering token** under this configuration. The framework still handles runtime placeholders when the application runs.

### 6.2. When `filtering=false`, tokens are not replaced

Even if the plugin has valid delimiters configured, if the resource root declares `<filtering>false</filtering>`, `@project.version@` **remains literal**. `filtering=true` must be enabled on the resource root being processed. Therefore, debug by inspecting **the copied file** in `target/classes` or `target/test-classes`, not just the source file.

### 6.3. Filter files and `build/filters`

You can place non-sensitive values in `src/main/filters/dev.properties`:

~~~properties
api.label=demo
endpoint.name=localhost
~~~

And declare it in the POM:

~~~xml
<build>
    <filters>
        <filter>src/main/filters/dev.properties</filter>
    </filters>
</build>
~~~

When a resource has `filtering=true` and `useBuildFilters` allows it, Maven can read values from filter files. You can also declare `<filters>` inside a plugin/execution configuration if you need different value sets for main and test.

**Do not put real passwords, tokens, private keys, or credentials into filter files used for packaging.** A token substituted by Maven can enter `target/classes` and then the release JAR; `gitignore` does not prevent a leak once the secret is already part of the artifact's content.

### 6.4. Do not treat filtering as a parser

Maven filtering replaces **text strings**. It does not fully understand JSON/YAML/XML/Java properties grammar. If a substituted value contains quotes, backslashes, newlines, or escape characters, the output may become invalid for the file format. Validate the output with the corresponding parser for complex configurations. For complex dynamic data, use a format-aware generator tool instead of plain text token replacement.

## 7. Encoding, binary files, and placeholders to preserve

### 7.1. Do not filter binary files

Maven officially warns that filtering binaries (images, PDFs, ZIPs, JARs, fonts, keystores, etc.) can **corrupt their content**. The safest approach is:

1. Use `filtering=false` for main/test resource roots containing binaries and text that does not need substitution.
2. Use a separate root with `filtering=true` containing only text that needs filtering.
3. Use specific `<includes>`, such as `**/*.properties`.
4. Add `nonFilteredFileExtensions` to protect other extensions.

~~~xml
<configuration>
    <nonFilteredFileExtensions>
        <nonFilteredFileExtension>pdf</nonFilteredFileExtension>
        <nonFilteredFileExtension>zip</nonFilteredFileExtension>
        <nonFilteredFileExtension>woff2</nonFilteredFileExtension>
    </nonFilteredFileExtensions>
</configuration>
~~~

By default, the plugin protects certain image extensions such as `jpg`, `jpeg`, `gif`, `bmp`, and `png`, but it **does not** maintain an exhaustive default blacklist for every binary format. Binary files without an extension are even more likely to be filtered erroneously if you enable `filtering=true` across an entire folder.

### 7.2. `encoding` and `propertiesEncoding`

`encoding` determines the charset when filtering text, defaulting typically based on `project.build.sourceEncoding`. `propertiesEncoding` (Resources Plugin since 3.2.0) specifies the charset for filtered `.properties`; if omitted, it typically falls back to `encoding`.

~~~xml
<properties>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-resources-plugin</artifactId>
            <version>3.5.0</version>
            <configuration>
                <encoding>UTF-8</encoding>
                <propertiesEncoding>UTF-8</propertiesEncoding>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

This is a **fragment**. You must also ensure that source files are actually saved as UTF-8 and that Java or the framework reads the output with a matching charset.

**Java pitfall:** `Properties.load(InputStream)` uses traditional ISO-8859-1/Unicode-escape handling, whereas `Properties.load(Reader)` uses the Reader's charset. If `.properties` files contain direct UTF-8 Vietnamese characters, consider `load(new InputStreamReader(input, StandardCharsets.UTF_8))` instead of `load(input)`, or use the framework's own loader. The lab below uses ASCII `.properties` values so the output is independent of Windows/Linux console settings.

### 7.3. `escapeString`

The `escapeString` parameter allows preventing filtering of an individual token, such as a leading backslash before an expression when the corresponding delimiter is enabled. However, a more manageable approach when all `${...}` must be preserved for runtime is configuring **only the `@` delimiter** and enabling filtering solely on files that require build-time substitution.

### 7.4. `fileNameFiltering`

By default, the plugin filters **content**, not filenames. `fileNameFiltering` can be enabled to substitute tokens in file or directory names, but it increases the risk of collisions and invalid cross-platform paths. Enable it only when explicitly needed and well tested.

## 8. Complete Java 17 lab: main resources, testResources, and filtering

We will create a single Maven project:

- `src/main/resources/banner.txt`: copied verbatim.
- `src/main/resources-filtered/app.properties`: filtered by Maven for `@...@`.
- `src/test/resources/fixtures/sample.txt`: test-only fixture.
- `src/test/resources-filtered/test.properties`: test-only properties, with filtering.
- `Main.java`: Java 17 reading main resources via `ClassLoader`.
- `MainTest.java`: JUnit 5 reading both main and test resources and asserting the results.
- `mvn clean verify`: copy, compile, test, package.
- `jar tf`: verify the JAR contents do not include test fixtures.

### 8.1. Environment requirements

JDK 17+, Maven 3.9.x, and Internet/mirror access to download Maven plugins and JUnit on the first run. Resources Plugin 3.5.0 requires Maven 3.6.3+ and JDK 8+ according to the official compatibility table, so Maven 3.9.x/JDK 17 meets the requirements. Neither Docker nor Spring Boot is required.

Structure:

~~~text
resources-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/dev/example/resources/Main.java
│   │   ├── resources/banner.txt
│   │   └── resources-filtered/app.properties
│   └── test/
│       ├── java/dev/example/resources/MainTest.java
│       ├── resources/fixtures/sample.txt
│       └── resources-filtered/test.properties
└── target/                  (auto-created by Maven)
~~~

**Note:** `resources-filtered` is a **custom source root** chosen by this lesson to separate files. Maven will not scan that directory automatically unless you declare it in the POM.

### 8.2. Complete POM

Create `resources-lab/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>resources-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <app.display.name>resource-lab</app.display.name>
        <test.mode>unit</test.mode>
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
            <resource>
                <directory>src/main/resources-filtered</directory>
                <filtering>true</filtering>
                <includes>
                    <include>**/*.properties</include>
                </includes>
            </resource>
        </resources>

        <testResources>
            <testResource>
                <directory>src/test/resources</directory>
                <filtering>false</filtering>
            </testResource>
            <testResource>
                <directory>src/test/resources-filtered</directory>
                <filtering>true</filtering>
                <includes>
                    <include>**/*.properties</include>
                </includes>
            </testResource>
        </testResources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                    <propertiesEncoding>UTF-8</propertiesEncoding>
                    <useDefaultDelimiters>false</useDefaultDelimiters>
                    <delimiters>
                        <delimiter>@</delimiter>
                    </delimiters>
                    <nonFilteredFileExtensions>
                        <nonFilteredFileExtension>pdf</nonFilteredFileExtension>
                        <nonFilteredFileExtension>zip</nonFilteredFileExtension>
                    </nonFilteredFileExtensions>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.0</version>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation:

- `build/resources` and `build/testResources` **each have one raw root and one filtered root**.
- The filtered resource roots pass only `.properties` files through filtering.
- `useDefaultDelimiters=false` and `@` preserve `${...}` for runtime processing.
- `propertiesEncoding` and `encoding` are pinned to UTF-8.
- `jar` packaging already binds the default `resources`/`testResources` goals; no custom execution needs to be declared.
- Surefire 3.5.2 can run JUnit Jupiter 5.11.4; test resources are not included in the main JAR.
- Plugin versions are pinned, reducing differences between developer machines and CI.

### 8.3. Create the source resources

`src/main/resources/banner.txt`:

~~~text
HELLO_MAIN
~~~

`src/main/resources-filtered/app.properties`:

~~~properties
app.name=@app.display.name@
app.version=@project.version@
runtime.placeholder=${spring.profiles.active}
~~~

After `process-resources`, the expected `target/classes/app.properties`:

~~~properties
app.name=resource-lab
app.version=1.0.0
runtime.placeholder=${spring.profiles.active}
~~~

`src/test/resources/fixtures/sample.txt`:

~~~text
fixture-42
~~~

`src/test/resources-filtered/test.properties`:

~~~properties
test.mode=@test.mode@
~~~

After `process-test-resources`, `target/test-classes/test.properties`:

~~~properties
test.mode=unit
~~~

In this example, **`@app.display.name@`, `@project.version@`, and `@test.mode@` are replaced** because Maven knows those properties. `${spring.profiles.active}` is preserved because the `${...}` delimiter is disabled in the Maven Resources Plugin.

### 8.4. Java `Main.java` reading resources via classpath

Create `src/main/java/dev/example/resources/Main.java`:

~~~java
package dev.example.resources;

import java.io.BufferedReader;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) throws IOException {
        Properties app = new Properties();
        try (InputStream stream = open("app.properties")) {
            app.load(stream);
        }

        String banner;
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(open("banner.txt"),
                        StandardCharsets.UTF_8))) {
            banner = reader.readLine();
        }

        System.out.println(app.getProperty("app.name")
                + "|" + app.getProperty("app.version")
                + "|" + banner);
    }

    private static InputStream open(String path) throws IOException {
        InputStream in = Main.class.getClassLoader()
                .getResourceAsStream(path);
        if (in == null) {
            throw new FileNotFoundException(
                    "Classpath resource missing: " + path);
        }
        return in;
    }
}
~~~

Explanation:

- `getResourceAsStream("app.properties")` searches in the **classpath root**, not the current working directory.
- `Properties.load(InputStream)` in this lab reads only ASCII values.
- `banner.txt` is read as UTF-8.
- `try-with-resources` closes streams, preventing resource leaks.
- The `src/main/resources` source tree does not need to exist when running the packaged class, as long as the runtime classpath contains the corresponding resources.

### 8.5. JUnit 5 `MainTest.java`

Create `src/test/java/dev/example/resources/MainTest.java`:

~~~java
package dev.example.resources;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Properties;
import org.junit.jupiter.api.Test;

class MainTest {

    @Test
    void mainResourcesAreCopiedAndFiltered() throws IOException {
        Properties app = new Properties();
        try (InputStream in = requireResource("app.properties")) {
            app.load(in);
        }

        assertEquals("resource-lab", app.getProperty("app.name"));
        assertEquals("1.0.0", app.getProperty("app.version"));
        assertEquals("${spring.profiles.active}",
                app.getProperty("runtime.placeholder"));

        try (InputStream in = requireResource("banner.txt")) {
            String content = new String(in.readAllBytes(),
                    StandardCharsets.UTF_8).trim();
            assertEquals("HELLO_MAIN", content);
        }
    }

    @Test
    void testResourcesAreCopiedAndFiltered() throws IOException {
        Properties test = new Properties();
        try (InputStream in = requireResource("test.properties")) {
            test.load(in);
        }
        assertEquals("unit", test.getProperty("test.mode"));

        try (InputStream in = requireResource("fixtures/sample.txt")) {
            String fixture = new String(in.readAllBytes(),
                    StandardCharsets.UTF_8).trim();
            assertEquals("fixture-42", fixture);
        }
    }

    private static InputStream requireResource(String path)
            throws IOException {
        InputStream in = MainTest.class.getClassLoader()
                .getResourceAsStream(path);
        if (in == null) {
            throw new IOException("Test classpath resource missing: " + path);
        }
        return in;
    }
}
~~~

The first test verifies **main resources** on the test classpath; the second verifies **test resources**. Both use the test classloader, which does not mean both sets of files reside in `target/test-classes`. Main resources are copied to `target/classes`, and test resources to `target/test-classes`.

### 8.6. Build and verify stdout

From inside the `resources-lab` directory:

~~~bash
java -version
mvn -version
mvn -B -ntp clean verify
~~~

The relevant phases/goals include:

~~~text
clean                  -> deletes previous output
process-resources      -> resources:resources
compile                -> compiler:compile
process-test-resources -> resources:testResources
test-compile           -> compiler:testCompile
test                   -> surefire:test (2 unit tests)
package                -> jar:jar
verify
~~~

This is a functional diagram, not an exact copy of the full Maven log. Maven may print additional phase, plugin, repository, and timing details.

After a successful build, look for equivalent values:

~~~text
Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

These are **values to check**, not a guarantee that the log contains only two lines.

Run the main class:

~~~bash
java -cp target/classes dev.example.resources.Main
~~~

**Exact stdout of the application:**

~~~text
resource-lab|1.0.0|HELLO_MAIN
~~~

`resource-lab` comes from `app.display.name`; `1.0.0` comes from Maven `project.version`; `HELLO_MAIN` is read verbatim from `banner.txt`.

### 8.7. Inspect the output directory

Expected:

~~~text
target/
├── classes/
│   ├── app.properties
│   ├── banner.txt
│   └── dev/example/resources/Main.class
├── test-classes/
│   ├── test.properties
│   ├── fixtures/sample.txt
│   └── dev/example/resources/MainTest.class
├── surefire-reports/
│   └── TEST-dev.example.resources.MainTest.xml
└── resources-lab-1.0.0.jar
~~~

Maven will generate additional files/directories depending on plugins; do not treat this diagram as an exhaustive list.

On Linux/macOS:

~~~bash
cat target/classes/app.properties
cat target/test-classes/test.properties
cat target/classes/banner.txt
cat target/test-classes/fixtures/sample.txt
~~~

On Windows PowerShell:

~~~powershell
Get-Content .\target\classes\app.properties
Get-Content .\target\test-classes\test.properties
Get-Content .\target\classes\banner.txt
Get-Content .\target\test-classes\fixtures\sample.txt
~~~

Filtered source and output files will differ at the tokens; raw files will keep their original content. Inspect **the copied files**, not just the POM configuration.

### 8.8. Verify the JAR does not contain test resources

After `mvn clean verify`:

~~~bash
jar tf target/resources-lab-1.0.0.jar
~~~

In a standard application JAR, look for entries:

~~~text
app.properties
banner.txt
dev/example/resources/Main.class
~~~

Do not expect:

~~~text
test.properties
fixtures/sample.txt
dev/example/resources/MainTest.class
~~~

Because the JAR Plugin packages main output by default, not test output. If you use Shade/Assembly or custom packaging, re-verify according to the actual configuration.

### 8.9. Direct goals vs. phases

To copy only main resources:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-resources-plugin:3.5.0:resources
~~~

To copy only test resources:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-resources-plugin:3.5.0:testResources
~~~

To run via lifecycle phases:

~~~bash
mvn -B -ntp process-resources
mvn -B -ntp process-test-resources
~~~

A direct goal does not automatically compile or run tests, so it can generate resource output without class files. This is normal behavior, not a compile failure.

## 9. Important Resources Plugin parameters

| Name | Purpose |
| --- | --- |
| `encoding` | Charset used when filtering text |
| `propertiesEncoding` | Charset for filtered `.properties` files |
| `delimiters` | Token syntax, e.g. `@` or `${*}` |
| `useDefaultDelimiters` | Controls whether default delimiters are used in addition to custom ones |
| `filters` / `useBuildFilters` | Properties files supplying filtering values |
| `nonFilteredFileExtensions` | Protects additional binary extensions |
| `escapeString` | Prevents a token from being replaced when preceded by the escape prefix |
| `fileNameFiltering` | Allows filtering file/directory names; defaults to `false` |
| `addDefaultExcludes` | Excludes auxiliary SCM/editor files; defaults to `true` |
| `includeEmptyDirs` | Copies empty folders; defaults to `false` |
| `skip` | Skips the goal when there is a valid reason |
| `changeDetection` | Selects the strategy determining whether to overwrite destination files in Plugin 3.5.0 |

### 9.1. Default excludes

By default, the plugin skips certain SCM files, auxiliary hidden directories, and temporary files, such as `.git`, `.svn`, `.DS_Store`, or editor backups. You can change `addDefaultExcludes`, but usually **you should not copy those files into the artifact**. `<excludes>` on a resource root is your own selection layer and does not completely replace default excludes.

### 9.2. `changeDetection` in Resources Plugin 3.5.0

Plugin 3.5.0 supports these values:

- `content`: overwrites only if content differs; default since 3.4.0.
- `timestamp`: checks modification timestamps, previously the default before 3.4.0.
- `timestamp+content`: combines timestamp and content.
- `always`: always overwrites output.
- `never`: does not overwrite existing files.

The older `overwrite` parameter is deprecated in 3.5.0; the documentation recommends `changeDetection`. **Do not assume that behavior applies to 3.3.x** without checking. If building a reproducible pipeline, pin plugin versions and prefer verifying with clean builds.

### 9.3. `fileNameFiltering`

Defaults to `false`. When enabled, the plugin can filter file and directory names by tokens as well. It is useful if generating files with dynamic names, but it can cause two sources to resolve to the same name or produce invalid names on some OSes. Enable it only with tests covering output filenames.

## 10. When to use `resources:copy-resources`?

The plugin also has the **`resources:copy-resources`** goal, used when you want to copy a separate list of resources to a custom output directory, such as example files for a distribution:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.5.0</version>
    <executions>
        <execution>
            <id>copy-distribution-files</id>
            <phase>prepare-package</phase>
            <goals>
                <goal>copy-resources</goal>
            </goals>
            <configuration>
                <outputDirectory>${project.build.directory}/distribution</outputDirectory>
                <resources>
                    <resource>
                        <directory>src/distribution/files</directory>
                        <filtering>false</filtering>
                    </resource>
                </resources>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

This is a fragment inside `build/plugins`. The `copy-resources` goal uses its own declared sources and destination rather than reading `build/resources` or `build/testResources` the way the two main goals do. It is not automatically bound by `jar` packaging to `process-resources` or `process-test-resources`. To put main resources onto the classpath, you should normally **configure `build/resources`**, rather than using `copy-resources` arbitrarily.

## 11. Automatically generated resources and phase ordering

A code generator may generate resources during `generate-resources`:

~~~text
generate-resources
  └── target/generated-resources/config/generated.properties
        |
process-resources
  └── resources:resources
        |
target/classes/config/generated.properties
~~~

This works only if the generated directory is **registered as a resource root** or included in `build/resources`, and the files are created **before** the Resources Plugin runs. Maven does not automatically scan every directory named `generated-resources` if the model does not know about it.

If the generator runs after `process-resources`, the files may be missing from the JAR. Manually re-running `resources:resources` might "fix" it on a laptop because files remain from the previous run, but it will fail on a clean CI runner. Fix the phase/binding and verify with `mvn clean verify`.

Generators should not write arbitrarily into `src/main/resources`, which pollutes the source tree with untracked generated files. Prefer paths under `target/` and managed resource roots.

## 12. Multi-module builds, parent POMs, and profiles

In a reactor:

~~~text
workspace/
├── pom.xml
├── api/pom.xml
└── service/pom.xml
~~~

Each module has its own **basedir**, `target/classes`, `target/test-classes`, and resource roots, unless configuration intentionally alters them. A parent can define shared plugin versions/filters, but if the parent configures a resource root with a **path only valid at the root**, child modules may inherit an incorrect path.

An active profile can also change resource roots, filter files, or properties. Therefore, projects that build differently on CI vs. locally should compare:

~~~bash
mvn -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Dverbose=true -Doutput=effective-pom.xml
~~~

Important:

- `<modules>` is reactor aggregation; `<parent>` is inheritance.
- The resource list after inheritance and profile evaluation is the effective configuration.
- Do not enable `filtering=true` across an entire reactor without controlling binary files.
- For modules with `packaging=pom` and no source files, having no resources can be normal.
- When profiles produce different build-time values, the same Git commit can produce **different artifact bytes**, affecting reproducibility.

## 13. Safety and reproducibility

Commonly overlooked scenarios:

1. **Secret leaks**: filtering passwords/tokens into `target/classes/app.properties`, then packaging and releasing the JAR. Do not put secrets into build-time resources.
2. **Binary corruption**: filtering ZIP/PDF/image/binary files alters bytes.
3. **Premature runtime placeholder replacement**: Maven replaces `${spring.profiles.active}` that the framework expects to resolve at runtime.
4. **Incorrect encoding**: source files are UTF-8, but the plugin or application reads them with a different charset.
5. **Resource collision**: two roots both produce `config/app.properties`, making the result dependent on processing order.
6. **Test data leak**: fixtures placed in `src/main/resources` end up packaged.
7. **Missing source directory**: the plugin may skip a resource directory while the build still passes.
8. **Non-reproducible builds**: filter values taken from the developer's environment or unrecorded `-D` flags.
9. **Stale files left in `target`**: running goals directly without `clean` can cause tests to read output from a previous build.
10. **Duplicating default goal execution**: adding a copy execution to the same phase wastes I/O or causes overwrites.
11. **SCM backup files entering the artifact**: accidentally disabling `addDefaultExcludes`.
12. **OS-specific resource paths**: hardcoding Windows separators/paths in filtered properties when the application runs on Linux.

An effective control strategy is keeping **non-sensitive build-time metadata** in filtered resources, using **runtime configuration / secret managers** for sensitive values, and having tests verify the final output artifact.

## 14. Troubleshooting

### 14.1. Main resource missing from `target/classes`

**Check:** whether the source path exists, whether `build/resources` is declared completely, whether the file is excluded by `includes`/`excludes`, which profiles are active, and whether `resources:resources` ran. If you declare a custom resource list, do not assume `src/main/resources` is still added automatically.

Run:

~~~bash
mvn -B -ntp clean process-resources
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-pom.xml
~~~

### 14.2. Tests can read `app.properties`, but it is not in `target/test-classes`

This **can be completely normal**: `app.properties` is in `target/classes`, and both main and test outputs are on the test classpath. `resources:testResources` does not copy main resources into the test output.

### 14.3. `@project.version@` remains unreplaced

The file may be in a `filtering=false` root, the `@` delimiter may be disabled, the plugin may not have run, the filter token may be undefined, you may be inspecting the source file instead of the output, or two roots may write to the same destination. Inspect `target/classes/app.properties` after a clean build and verify `filtering=true` on the root containing that file.

### 14.4. Runtime placeholders replaced by Maven

If `${...}` is an active delimiter and the resource filters text, Maven may substitute values early. Use a custom delimiter `@`, `useDefaultDelimiters=false`, or escape tokens intentionally. Avoid a "remove all placeholders" fix without identifying who should resolve them last.

### 14.5. Images/PDFs/ZIPs are corrupted

Usually binaries were filtered as text. Move them to a `filtering=false` root and add the appropriate extensions to `nonFilteredFileExtensions`. Use checksums or byte comparisons to prove integrity; do not expect changing encoding to recover corrupted bytes.

### 14.6. Vietnamese characters are garbled

Check the source charset, `project.build.sourceEncoding`, `encoding`, `propertiesEncoding`, and how Java/the framework reads the output. If using `Properties.load(InputStream)` with UTF-8 Unicode, consider reading via a UTF-8 `Reader`.

### 14.7. `testResources` goal does not run when skipping tests

Check `maven.test.skip`, `skipTests`, plugin executions, and executed phases. Do not assume `skipTests` always skips `process-test-resources`; do not assume `maven.test.skip` affects only Surefire.

### 14.8. Main test fails because a fixture is missing

Test files must reside in `src/test/resources` or an appropriate test resource root, and `process-test-resources` must run. Invoking `resources:resources` processes only main resources, not test resources. Test sources may compile but still fail at runtime when fixtures are missing.

### 14.9. JAR accidentally contains test fixtures or misses main properties

Run `jar tf` and check packaging plugins. In standard configurations, `src/test/resources` is not included in the main JAR. If it is, there may be a custom build configuration or a test fixture misplaced in the main root. If main properties are missing, check whether the file exists in `target/classes` before `package`.

### 14.10. `BUILD SUCCESS` appears, but output files are wrong

Resource copying can succeed with zero files selected. `BUILD SUCCESS` proves the goal finished without error under the current conditions, not that your expected files were produced. Always inspect output paths, filtered contents, and the artifact.

### 14.11. Stale output or behavior change when upgrading the plugin

Resources Plugin 3.5.0 has different `changeDetection` defaults than some older versions. When suspecting cache/copy issues, pin the plugin version and use `mvn clean verify` to eliminate leftover output. Do not modify the local repository cache or delete source files as a first step.

### 14.12. Filtering an XML/JSON file makes it invalid

Filtering only replaces text. If a token contains unescaped quotes, newlines, or backslashes, the runtime parser may throw an error. Use a validator on the post-filtered file or format-aware code generation, and avoid treating Maven filtering as a serializer.

## 15. Repeatable verification workflow

When encountering missing or incorrect resources:

1. Confirm `mvn -version`, JDK, project/module, and working directory.
2. Check actual source roots (`src/main/resources`, `src/test/resources`, custom roots).
3. Inspect `build/resources` and `build/testResources` in the effective POM.
4. Confirm the actual `filtering` and delimiter settings for the suspect file.
5. Check active profiles and filter files / CLI properties.
6. Use `mvn clean process-resources` to inspect fresh main output.
7. Use `mvn process-test-resources` to inspect fresh test output.
8. Open files in `target/classes` and `target/test-classes` and compare bytes/text.
9. Run `mvn clean verify` to verify compilation, test execution, and packaging.
10. Use `jar tf` to confirm the final artifact; for binaries, compare hashes if needed.
11. If local differs from CI, compare Maven Wrapper, plugin versions, profiles, file encodings, and build properties; do not blame the "Maven cache" without evidence.
12. After fixing, capture the required configuration and output in tests/CI to catch regressions.

## 16. Exercises and answers

**Exercise A — Phases.** Where do `resources:resources` and `resources:testResources` bind by default?

**Answer:** `process-resources` and `process-test-resources` in the default lifecycle, under standard packaging/bindings.

**Exercise B — Output directories.** Where do `src/main/resources/banner.txt` and `src/test/resources/fixtures/sample.txt` go?

**Answer:** `target/classes/banner.txt` and `target/test-classes/fixtures/sample.txt`.

**Exercise C — Test classpath.** A unit test can read `app.properties`, but it is not in `target/test-classes`. Is that an error?

**Answer:** Not necessarily. Main resources reside in `target/classes`, and the test classpath can include main output as well.

**Exercise D — Tokens.** What does `app.version=@project.version@` produce with project version `1.0.0`, `filtering=true`, and delimiter `@`?

**Answer:** `app.version=1.0.0`.

**Exercise E — `filtering=false`.** Delimiter `@` is configured, but the file is in a resource root with `filtering=false`. Are tokens replaced?

**Answer:** No.

**Exercise F — Runtime placeholders.** Why does `${spring.profiles.active}` stay intact in the lab?

**Answer:** The plugin uses only delimiter `@`, with `useDefaultDelimiters=false`.

**Exercise G — Binaries.** Why should `.pdf`/`.zip` files not be filtered?

**Answer:** Text-based reading/writing during filtering can alter or corrupt binary bytes. Use an unfiltered root and/or `nonFilteredFileExtensions`.

**Exercise H — Test fixtures.** Where should a JSON fixture used only in tests be placed?

**Answer:** `src/test/resources` or an appropriate test root; avoid putting test fixtures into the main artifact.

**Exercise I — `copy-resources`.** Is `resources:copy-resources` needed to copy standard main resources?

**Answer:** Usually not; `resources:resources` with `build/resources` already handles that.

**Exercise J — Direct goals.** Does `mvn resources:testResources` automatically run JUnit tests?

**Answer:** No, that goal only copies test resources. Use `mvn test` to advance to the `test` phase and run Surefire as configured.

**Exercise K — XML/encoding.** Why might a UTF-8 source filtered properly still be misread by Java `Properties.load(InputStream)`?

**Answer:** That Java API uses ISO-8859-1 semantics for traditional properties; use a UTF-8 `Reader` or the corresponding framework parser.

**Exercise L — Reproducibility.** Can the same Git commit built with different filter files produce JARs with different bytes?

**Answer:** Yes, because content is substituted at build time. Record build properties/profiles and avoid embedding secrets in JARs.

**Exercise M — Generated resources.** A generator produces files in `target/generated-resources` before `process-resources`, but they do not end up in the JAR. What is missing?

**Answer:** You need to register/add a resource root for the generator's output directory or copy it with an appropriate goal, and verify phase ordering.

## 17. Pre-production checklist

- [ ] Distinguish main vs. test resource roots and output directories.
- [ ] Understand that `resources:resources`/`resources:testResources` are goals and `process-...` are phases.
- [ ] Do not add duplicate executions to default lifecycle bindings when only changing configuration.
- [ ] If declaring custom resource roots, list all directories that need to be copied.
- [ ] Enable `filtering=true` only on text files that actually need it.
- [ ] Use explicit delimiters; preserve runtime placeholders if required.
- [ ] Separate binaries from filtered text, with appropriate `includes`/`nonFilteredFileExtensions`.
- [ ] Verify `project.build.sourceEncoding`, `encoding`, and `propertiesEncoding`.
- [ ] Never turn real secrets into JAR contents via filtering.
- [ ] Place test fixtures in test resources, not in main resources.
- [ ] Ensure no two resource roots write to the same relative path unintentionally.
- [ ] Inspect `target/classes` and `target/test-classes` after building.
- [ ] Run the Java main class or tests to verify reading resources from the classpath.
- [ ] Use `jar tf` to inspect the contents of the released artifact.
- [ ] Pin the Maven Resources Plugin version and review change detection behavior.
- [ ] Compare Maven/JDK/profiles/filter files between local and CI.
- [ ] Ensure generated resource roots are registered before the copy phase.
- [ ] Ensure clean builds are reproducible and free of binary corruption.

## 18. Official documentation

1. [Apache Maven Resources Plugin — Introduction](https://maven.apache.org/plugins/maven-resources-plugin/) — role, three goals, and main/test resources.
2. [resources:resources](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html) — `process-resources`, `project.build.resources`, and options.
3. [resources:testResources](https://maven.apache.org/plugins/maven-resources-plugin/testResources-mojo.html) — `process-test-resources`, `project.build.testResources`, and options.
4. [Resources Plugin — Usage](https://maven.apache.org/plugins/maven-resources-plugin/usage.html) — how to invoke goals.
5. [Guide to Filtering Resources](https://maven.apache.org/guides/mini/guide-filtering-resources.html) — tokens, filter files, and binary caution.
6. [Resources Plugin — Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html) — filtering configuration.
7. [Resources Plugin — Binary Filtering](https://maven.apache.org/plugins/maven-resources-plugin/examples/binaries-filtering.html) — extensions skipped from filtering.
8. [Resources Plugin — Includes/Excludes](https://maven.apache.org/plugins/maven-resources-plugin/examples/include-exclude.html) — patterns.
9. [Resources Plugin — Copy Resources](https://maven.apache.org/plugins/maven-resources-plugin/examples/copy-resources.html) — `copy-resources` goal.
10. [Resources Plugin — FAQ](https://maven.apache.org/plugins/maven-resources-plugin/faq.html) — main/test separation.
11. [Resources Plugin 3.5.0 — testResources parameters](https://maven.apache.org/plugins-archives/maven-resources-plugin-3.5.0/testResources-mojo.html) — `skip`, `propertiesEncoding`, `changeDetection`.
12. [Apache Maven POM Reference](https://maven.apache.org/pom.html) — `resources`, `testResources`, `targetPath`.
13. [Maven Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html) — source/resource directories.
14. [Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — lifecycle phases and default goal bindings.
