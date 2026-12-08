# `includes`, `excludes`, and Selecting Resources to Copy in Maven

## 1. Lesson objectives

A Java project contains more than just `.java` source files. Applications also need configuration files, text templates, message bundles, JSON, images, and other resources. Maven places the appropriate files into the output directory so that Java and frameworks can read them from the **classpath**.

If you blindly copy every file in `src/main/resources`, a release build can end up containing draft files, fixtures, internal configs, or sensitive resources. If you select too narrowly, the program may fail to find required files. Two essential mechanisms for balancing this are:

- **`includes`:** specifies the files or path patterns to copy.
- **`excludes`:** specifies the files or path patterns to remove from the set under consideration.

This lesson belongs to the **Resources and Code Generation** module. After completing it, you will be able to:

1. Distinguish `src/main/resources`, `src/test/resources`, `target/classes`, and `target/test-classes`.
2. Write Ant-style `include`/`exclude` patterns relative to the resource directory.
3. Understand what happens when a file matches both an include and an exclude, and identify when multiple resource entries select the same file.
4. Combine selection with `filtering` to process text files without corrupting binaries.
5. Write a complete POM and run a Java 17 application that reads resources from a JAR.
6. Inspect copied files, excluded files, filtering results, and test resources.
7. Use clean builds and artifact inspection to prevent stale resources from leaking into releases.

The examples use Maven 3.x, JDK 17, and pinned versions of the Maven Resources Plugin. They focus on mechanisms and do not imply that the plugin versions shown are the latest available.

## 2. How resources flow through Maven

Typical layout:

~~~text
project/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/             # Java source
    │   └── resources/        # Main resources
    └── test/
        ├── java/             # Test source
        └── resources/        # Test resources
~~~

With standard `jar` packaging:

| Input directory | Output | Role |
| --- | --- | --- |
| `src/main/java` | `target/classes` | Application `.class` bytecode. |
| `src/main/resources` | `target/classes` | Resources used by the application and typically packaged into the JAR. |
| `src/test/java` | `target/test-classes` | Test classes. |
| `src/test/resources` | `target/test-classes` | Test fixtures/configs; not automatically included in the main application JAR. |

For example, the file:

~~~text
src/main/resources/config/app.properties
~~~

will be placed at:

~~~text
target/classes/config/app.properties
~~~

and inside the main JAR under the entry:

~~~text
config/app.properties
~~~

Unless you change the destination path, Java reads it via the classpath path `/config/app.properties`. Maven **does not preserve the `src/main/resources` prefix** inside the JAR.

### Related phases and goals

| Command | Meaning |
| --- | --- |
| `mvn process-resources` | Runs the lifecycle up to the phase that processes main resources. |
| `mvn resources:resources` | Invokes the main resources copy goal directly. |
| `mvn process-test-resources` | Runs the lifecycle up to the phase that processes test resources; earlier phases also run. |
| `mvn resources:testResources` | Invokes the test resources goal directly. |
| `mvn package` | Runs the necessary phases and packages the artifact according to `packaging`. |

`resources:resources` does not compile Java on its own; `mvn package` does not only copy resources. Other plugins may participate in the lifecycle, so when inspecting a real project you must examine the effective POM and build logs.

## 3. `includes`: the set of allowed files

Example of a resource entry in `<build><resources>`:

~~~xml
<resource>
    <directory>src/main/resources</directory>
    <includes>
        <include>**/*.properties</include>
        <include>**/*.xml</include>
    </includes>
</resource>
~~~

This resource entry selects only `.properties` or `.xml` files under `src/main/resources`, including subdirectories. The file `messages/welcome.txt` is not copied by this entry.

**Important:** include patterns are matched **relative to `<directory>`**, not relative to the repository name or the full path from the project root.

Example:

~~~xml
<directory>src/main/resources</directory>
<includes>
    <include>config/**/*.properties</include>
</includes>
~~~

will match:

~~~text
src/main/resources/config/app.properties
src/main/resources/config/env/prod.properties
~~~

Inside `<include>`, write only `config/**/*.properties`. If you repeat `src/main/resources/config/**/*.properties`, the prefix is duplicated when matching paths and the pattern may match nothing.

### Ant-style patterns, not regex

| Pattern | Effect | Matching examples |
| --- | --- | --- |
| `**/*` | Files at the root or any depth below. | `logo.png`, `config/app.properties`. |
| `**/*.properties` | All `.properties` files under the resource root. | `app.properties`, `config/db.properties`. |
| `config/**/*.properties` | Properties under the `config` tree. | `config/app.properties`, `config/prod/app.properties`. |
| `messages/**/*.txt` | Text files under the `messages` tree. | `messages/welcome.txt`. |
| `assets/**/*.png` | PNG images under the `assets` tree. | `assets/logo.png`. |
| `**/private/**` | Contents inside any `private` directory at any depth. | `config/private/password.properties`. |
| `**/*.draft.txt` | Files ending in `.draft.txt`. | `messages/internal.draft.txt`. |

`*` matches part of a name within one path segment; `?` typically matches a single character; `**` matches multiple directory levels, including zero intermediate levels under Ant-style semantics. These are **globs**, not regular expressions. Do not use regex syntax like `.*\\.properties$`.

Use `/` in the POM so patterns are portable across Windows and Linux. Filenames on case-sensitive filesystems may behave differently than on case-insensitive ones; keep resource spelling consistent.

### What happens without `includes`?

In a standard resource configuration, if no `includes` list is declared, Maven considers files in the directory according to default rules, then removes matches from `excludes` and scanner default excludes. This means **an entry without `includes` can copy more broadly than intended**.

If your goal is to package only specific file types, define an explicit allowlist rather than relying on certain files "not existing yet" in the source directory.

## 4. `excludes`: removing files even if they match `includes`

Example:

~~~xml
<resource>
    <directory>src/main/resources</directory>
    <includes>
        <include>config/**/*.properties</include>
    </includes>
    <excludes>
        <exclude>**/private/**</exclude>
        <exclude>**/*.secret.properties</exclude>
    </excludes>
</resource>
~~~

Result table:

| Path relative to `src/main/resources` | Matches include? | Matches exclude? | Copied? |
| --- | :---: | :---: | :---: |
| `config/app.properties` | Yes | No | **Yes** |
| `config/env/dev.properties` | Yes | No | **Yes** |
| `config/private/credential.properties` | Yes | Yes | **No** |
| `config/password.secret.properties` | Yes | Yes | **No** |
| `docs/app.properties` | No | No | **No** |
| `config/readme.txt` | No | No | **No** |

A file must match **at least one include**, yet matching just **a single exclude** in the same resource entry is enough to reject it. Excludes take precedence over includes within that entry, regardless of the order they are written in XML.

Here is the rule:

~~~text
Is the file under the resource directory?
          │
          ▼
Matches at least one include if includes are declared?
          ├── No → skip
          └── Yes
                 │
                 ▼
         Matches any exclude?
                 ├── Yes → skip
                 └── No → selected for copying
~~~

### Using only `excludes`

You can write:

~~~xml
<resource>
    <directory>src/main/resources</directory>
    <excludes>
        <exclude>**/private/**</exclude>
        <exclude>**/*.tmp</exclude>
    </excludes>
</resource>
~~~

This configuration is permissive: it copies everything not removed by `excludes` and scanner defaults. If `docs/internal.md` exists, it can still be copied. To ensure only approved file types enter the JAR, consider combining **`includes` + `excludes`**.

## 5. Multiple resource entries and overlapping sets

You can declare multiple `<resource>` entries inside `<resources>`. Each entry has its own `<directory>`, `<includes>`, `<excludes>`, `<filtering>`, and `<targetPath>`.

Example:

~~~xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>true</filtering>
        <includes>
            <include>config/**/*.properties</include>
        </includes>
        <excludes>
            <exclude>**/private/**</exclude>
        </excludes>
    </resource>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>false</filtering>
        <includes>
            <include>messages/**/*.txt</include>
            <include>data/**/*.json</include>
        </includes>
        <excludes>
            <exclude>**/*.draft.txt</exclude>
        </excludes>
    </resource>
</resources>
~~~

Meaning:

- Entry 1 selects config properties and **filters their content**.
- Entry 2 selects message text and JSON files and **copies them verbatim**.
- The two include sets do not overlap, avoiding double processing of the same file.

**The biggest pitfall:** an exclude in entry 2 **does not apply to entry 1**. If entry 1 has `<include>**/*</include>`, a file excluded by entry 2 can still be copied by entry 1. An `<excludes>` list is not a "global ban" across the entire build.

Therefore, you should:

1. Check **all** resource entries, including those from parent POMs and profiles.
2. Prefer non-overlapping include sets.
3. If overlap is unavoidable, verify excludes on every relevant entry.
4. Avoid two entries writing to the same output path; that risks overwrites and non-reproducible results.
5. Inspect the final artifact, not just the POM.

### Why shouldn't you rely on overwrite order?

If two resource entries both select `config/app.properties`—one filtered and the other unfiltered—they may both target `target/classes/config/app.properties`. The result depends on how the plugin handles copying/overwriting and the build state. Do not treat "the last entry always wins" as a contract for determining JAR contents; designing disjoint entries is much safer.

## 6. How `filtering` differs from `includes`/`excludes`

Selection determines **which files** are copied; filtering determines **whether their content is transformed**.

File `src/main/resources/config/app.properties`:

~~~properties
app.name=@project.artifactId@
app.environment=@app.environment@
app.version=@project.version@
~~~

If the resource entry has:

~~~xml
<filtering>true</filtering>
~~~

the Maven Resources Plugin supports `@...@` and `${...}` placeholders, pulling values from POM/Maven properties, filter files, and the CLI according to plugin rules. After building, the file can become:

~~~properties
app.name=resource-selection-demo
app.environment=dev
app.version=1.0-SNAPSHOT
~~~

Conversely, if `<filtering>false</filtering>`, placeholder content is generally copied as-is.

### Be careful with binary files

Do not filter PNG/JPEG/PDF/ZIP/font or other binary files: byte substitution can corrupt them. Apache Maven recommends separating resources that require filtering from those that do not; depending on the plugin version, `nonFilteredFileExtensions` is also available, though separate resource entries make the scope much clearer.

Do not use Maven filtering to inject passwords, API tokens, or real secrets into packaged files: anyone who receives the JAR can extract the file. Provide secrets at runtime via your deployment platform and inspect the artifact before release.

## 7. Complete Java 17 project

Create the `resource-selection-demo` project containing both resources to keep and files to exclude. This example uses Maven 3.x, JDK 17, and explicitly versioned plugins.

### 7.1. Directory structure

~~~text
resource-selection-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── com/example/App.java
    │   └── resources/
    │       ├── config/
    │       │   ├── app.properties
    │       │   ├── extra.yml
    │       │   └── private/
    │       │       └── credential.properties
    │       ├── messages/
    │       │   ├── welcome.txt
    │       │   └── internal.draft.txt
    │       ├── data/
    │       │   ├── example.json
    │       │   └── notes.csv
    │       └── docs/
    │           └── internal.md
    └── test/
        └── resources/
            └── fixtures/
                ├── sample.json
                ├── debug-request.json
                └── notes.txt
~~~

The `credential.properties` file in this lesson contains only **dummy** data. In real projects, credentials should be managed outside repositories/sources/resources rather than relying solely on `excludes` for security.

### 7.2. Complete POM

Create `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>resource-selection-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <app.environment>dev</app.environment>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>config/**/*.properties</include>
                </includes>
                <excludes>
                    <exclude>**/private/**</exclude>
                </excludes>
            </resource>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>false</filtering>
                <includes>
                    <include>messages/**/*.txt</include>
                    <include>data/**/*.json</include>
                </includes>
                <excludes>
                    <exclude>**/*.draft.txt</exclude>
                </excludes>
            </resource>
        </resources>

        <testResources>
            <testResource>
                <directory>src/test/resources</directory>
                <filtering>false</filtering>
                <includes>
                    <include>fixtures/**/*.json</include>
                </includes>
                <excludes>
                    <exclude>fixtures/**/debug*.json</exclude>
                </excludes>
            </testResource>
        </testResources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
                <configuration>
                    <encoding>UTF-8</encoding>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>

    <profiles>
        <profile>
            <id>production</id>
            <properties>
                <app.environment>prod</app.environment>
            </properties>
        </profile>
    </profiles>
</project>
~~~

In this POM:

- Resource entry 1 selects `config/**/*.properties`, **enables filtering**, and excludes `**/private/**`.
- Resource entry 2 selects `messages/**/*.txt` and `data/**/*.json`, **disables filtering**, and excludes `**/*.draft.txt`.
- `<testResources>` selects only `fixtures/**/*.json`, excluding `fixtures/**/debug*.json`.
- `project.build.sourceEncoding` and the Resources Plugin encoding ensure the example text filtering uses UTF-8.
- The Compiler Plugin targets Java release 17; the JAR Plugin builds a standard JAR artifact.
- The `production` profile changes `app.environment` to `prod`.
- Only the declared resource entries are used for this main resources set; **no automatic "copy everything" entry is added** because the project explicitly defines `<resources>`.

### 7.3. Contents of the main resource files

Create `src/main/resources/config/app.properties`:

~~~properties
app.name=@project.artifactId@
app.environment=@app.environment@
app.version=@project.version@
~~~

Create `src/main/resources/config/extra.yml`:

~~~yaml
feature:
  enabled: true
~~~

Create `src/main/resources/config/private/credential.properties`:

~~~properties
demo.credential=NOT_A_REAL_SECRET
~~~

Create `src/main/resources/messages/welcome.txt`:

~~~text
Welcome to Maven resources!
~~~

Create `src/main/resources/messages/internal.draft.txt`:

~~~text
DRAFT - not for release.
~~~

Create `src/main/resources/data/example.json`:

~~~json
{
  "kind": "example",
  "enabled": true
}
~~~

Create `src/main/resources/data/notes.csv`:

~~~text
name,flag
sample,true
~~~

Create `src/main/resources/docs/internal.md`:

~~~markdown
# Internal notes

Not selected for the JAR.
~~~

**Do not create real credentials** to test `exclude`; use the exact dummy data above.

### 7.4. Contents of the test resources

Create `src/test/resources/fixtures/sample.json`:

~~~json
{
  "case": "success",
  "id": 1
}
~~~

Create `src/test/resources/fixtures/debug-request.json`:

~~~json
{
  "case": "debug"
}
~~~

Create `src/test/resources/fixtures/notes.txt`:

~~~text
Test-only notes.
~~~

Expected outcome:

- `fixtures/sample.json` is copied because it matches `include` and is not excluded.
- `fixtures/debug-request.json` is not copied because it matches exclude `fixtures/**/debug*.json`.
- `fixtures/notes.txt` is not copied because it does not match the `.json` include.
- Test resources are placed in `target/test-classes` and do not automatically enter the main JAR.

### 7.5. Java 17 reading resources from the classpath

Create `src/main/java/com/example/App.java`:

~~~java
package com.example;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class App {
    private App() {
    }

    private static InputStream open(String resource) {
        InputStream stream = App.class.getResourceAsStream(resource);
        if (stream == null) {
            throw new IllegalStateException(
                    "Missing classpath resource: " + resource);
        }
        return stream;
    }

    public static void main(String[] args) throws IOException {
        Properties config = new Properties();
        try (InputStream stream = open("/config/app.properties");
             InputStreamReader reader = new InputStreamReader(
                     stream, StandardCharsets.UTF_8)) {
            config.load(reader);
        }

        String message;
        try (InputStream stream = open("/messages/welcome.txt");
             BufferedReader reader = new BufferedReader(
                     new InputStreamReader(stream, StandardCharsets.UTF_8))) {
            message = reader.readLine();
        }

        if (message == null) {
            throw new IllegalStateException("Empty message");
        }

        System.out.println("Artifact: " + config.getProperty("app.name"));
        System.out.println("Environment: "
                + config.getProperty("app.environment"));
        System.out.println("Version: "
                + config.getProperty("app.version"));
        System.out.println("Message: " + message);
        System.out.println("Private present: "
                + (App.class.getResource(
                        "/config/private/credential.properties") != null));
        System.out.println("Draft present: "
                + (App.class.getResource(
                        "/messages/internal.draft.txt") != null));
    }
}
~~~

The Java code uses no dependencies outside the JDK. `getResourceAsStream` reads classpath resources and throws a clear error if a required resource is missing. `Properties.load(Reader)` uses a UTF-8 reader, avoiding encoding confusion from the `InputStream` overload of `Properties.load`.

`getResource(...) != null` checks whether a file is visible on the classpath; in this demo running only this JAR, it verifies that the two excluded files are absent. In an application with multiple JARs, another dependency could provide a resource at the same path, so do not use this result alone to prove which JAR owns a file.

## 8. Building and verifying results

From the directory containing `pom.xml`:

~~~bash
mvn --version
java -version
mvn clean package
~~~

**`clean` is critical:** if a resource was copied earlier and you later update `excludes`, the stale file can remain in `target/classes` after a non-clean run. A clean build evaluates the current selection policy rather than leftover data.

After a successful build, the simplified output tree is:

~~~text
target/
├── classes/
│   ├── com/example/App.class
│   ├── config/app.properties
│   ├── messages/welcome.txt
│   └── data/example.json
├── test-classes/
│   └── fixtures/sample.json
└── resource-selection-demo-1.0-SNAPSHOT.jar
~~~

`config/private/credential.properties`, `messages/internal.draft.txt`, `config/extra.yml`, `data/notes.csv`, and `docs/internal.md` are not selected for the main output.

### 8.1. Running the program from the JAR

~~~bash
java -cp target/resource-selection-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact stdout with default build and no property overrides:**

~~~text
Artifact: resource-selection-demo
Environment: dev
Version: 1.0-SNAPSHOT
Message: Welcome to Maven resources!
Private present: false
Draft present: false
~~~

The POM does not declare `Main-Class` in the JAR manifest; therefore, the example runs with `-cp` plus the class name rather than assuming `java -jar` will work.

### 8.2. Inspecting the JAR entries

~~~bash
jar tf target/resource-selection-demo-1.0-SNAPSHOT.jar
~~~

Key entries that **must be present**:

~~~text
com/example/App.class
config/app.properties
messages/welcome.txt
data/example.json
~~~

Paths that **must not be present**:

~~~text
config/private/credential.properties
messages/internal.draft.txt
config/extra.yml
data/notes.csv
docs/internal.md
fixtures/sample.json
~~~

`jar tf` only lists filenames. To confirm filtering, inspect the contents of `target/classes/config/app.properties`; it is expected to be:

~~~properties
app.name=resource-selection-demo
app.environment=dev
app.version=1.0-SNAPSHOT
~~~

The test fixture `fixtures/sample.json` is under `target/test-classes`, whereas the main JAR packages `target/classes` and does not automatically include test resources.

### 8.3. Switching to the `production` profile

Run:

~~~bash
mvn -Pproduction clean package
java -cp target/resource-selection-demo-1.0-SNAPSHOT.jar com.example.App
~~~

**Exact stdout:**

~~~text
Artifact: resource-selection-demo
Environment: prod
Version: 1.0-SNAPSHOT
Message: Welcome to Maven resources!
Private present: false
Draft present: false
~~~

The `production` profile only substitutes the filtered property **at Maven build time**. It does not cause the Java runtime to read a `prod` environment variable later. The file contents inside the JAR are determined during the build.

### 8.4. Maven user property via `-D`

Run:

~~~bash
mvn -Dapp.environment=qa clean package
java -cp target/resource-selection-demo-1.0-SNAPSHOT.jar com.example.App
~~~

With the sample POM, the CLI user property is used by the Resources Plugin to replace `@app.environment@` with `qa`. Expected stdout:

~~~text
Artifact: resource-selection-demo
Environment: qa
Version: 1.0-SNAPSHOT
Message: Welcome to Maven resources!
Private present: false
Draft present: false
~~~

Do not confuse `mvn -Dapp.environment=qa` with `java -Dapp.environment=qa`. The Maven command changes **build-time input data**, whereas the Java launcher sets a JVM system property for the runtime process. The `App` class in this example does not read system properties to override the filtered resource.

## 9. `testResources`: same patterns, different output

`<resources>` and `<testResources>` serve two different groups:

~~~xml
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
~~~

This is an **illustrative XML snippet**, not something to paste into the runnable POM. The POM in section 7 already declares `testResources` with specific `includes`/`excludes`.

Useful commands:

~~~bash
mvn clean process-resources
mvn process-test-resources
~~~

The first command processes main resources. The second runs the default lifecycle up to `process-test-resources` and processes test resources. If you only want to invoke the goal directly, Maven provides `resources:testResources`, though calling a goal directly is not equivalent to running the full lifecycle.

**Do not put fixtures into main resources** just because test code needs to read them. When running unit tests, Maven normally places `target/test-classes` on the test classpath. When releasing the main JAR, this content is not packaged unless you configure a test-jar or a special plugin.

## 10. `targetPath`: deciding where files are placed

If a source file:

~~~text
src/main/resources/config/app.properties
~~~

is selected with standard configuration, it goes to:

~~~text
target/classes/config/app.properties
~~~

You can change its relative location in the output using `<targetPath>`:

~~~xml
<resource>
    <directory>src/main/resources</directory>
    <targetPath>defaults</targetPath>
    <includes>
        <include>config/**/*.properties</include>
    </includes>
</resource>
~~~

Then the output can be:

~~~text
target/classes/defaults/config/app.properties
~~~

The Java path must change to `/defaults/config/app.properties` to read the relocated file. This is a standalone example, **not a change to make in the runnable POM**.

Distinguishing the properties:

| Property | Question answered |
| --- | --- |
| `directory` | Which directory are the resources taken from? |
| `includes` | Which files are considered? |
| `excludes` | Which files are excluded from this entry? |
| `filtering` | Are placeholders in the content replaced? |
| `targetPath` | Which subdirectory of the output are copies placed into? |
| Goal's `outputDirectory` | Root of the output, typically `target/classes` or `target/test-classes`. |

## 11. Generated resources and additional directories

In projects with a file generation step, resources may be created in `generate-resources` or another phase. You can declare a separate directory:

~~~xml
<resources>
    <resource>
        <directory>src/main/resources</directory>
        <filtering>false</filtering>
        <includes>
            <include>**/*.txt</include>
        </includes>
    </resource>
    <resource>
        <directory>src/generated-resources</directory>
        <filtering>false</filtering>
        <includes>
            <include>**/*.json</include>
        </includes>
    </resource>
</resources>
~~~

This is an illustrative configuration snippet; if `src/generated-resources` does not exist or is created **after** `process-resources`, the expected files will not be copied. For code-generation plugins, verify the phase, output directory, and registered resource roots.

### `resources:copy-resources` is not the default copy mechanism

The Maven Resources Plugin has a `copy-resources` goal for copying files to an arbitrary location. Example execution snippet:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>copy-extra</id>
            <phase>generate-resources</phase>
            <goals>
                <goal>copy-resources</goal>
            </goals>
            <configuration>
                <outputDirectory>${project.build.directory}/extra</outputDirectory>
                <resources>
                    <resource>
                        <directory>src/extra-resources</directory>
                        <filtering>false</filtering>
                        <includes>
                            <include>**/*.txt</include>
                        </includes>
                    </resource>
                </resources>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Place this fragment inside `<build><plugins>` and ensure `src/extra-resources` actually exists if you want to try it. It copies to `target/extra`, **without automatically making the files appear in the JAR or on the Java runtime classpath**. To package additional output, configure packaging or resource paths accordingly.

## 12. Scanner default excludes and hidden files

Beyond the excludes you declare, the Maven Resources Plugin can apply scanner **default excludes**, typically to avoid copying VCS metadata, backups, or temporary files. For instance, `.git`, `.svn`, and certain editor backup files usually should not end up in artifacts.

In plugin 3.x, the `addDefaultExcludes` parameter controls whether this list is applied. Do not disable it casually just to copy a single dotfile, as that can pull metadata or unwanted files into the product.

Important: **do not assume every dotfile is excluded or that every file not matching default excludes is safe**. Files containing secrets can still be copied if patterns/entries allow them. Use allowlists and artifact inspection to enforce release policies.

## 13. Common mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `getResourceAsStream("/config/app.properties")` returns `null`. | Not selected, wrong path/case, wrong `targetPath`, or JAR missing from classpath. | Check `target/classes`, `jar tf`, POM, and Java command. |
| Draft file still present after adding `exclude`. | Stale file in `target/classes` or another entry still copies it. | Run `mvn clean package` and inspect all resource entries. |
| `config/extra.yml` is missed. | `includes` only selects `config/**/*.properties`. | Add include `config/**/*.yml` if the app needs it. |
| Files in `private` directory are still copied. | `exclude` is in a different entry or a broad entry re-selects it. | Exclude from every entry that could select it; inspect the JAR. |
| `messages/welcome.txt` does not appear. | Missing include for `messages` or wrong directory. | Add an unfiltered entry with the right directory/pattern. |
| Placeholders remain literal in output. | `filtering` is `false`, property missing, or processed by an unfiltered entry. | Check `filtering`, placeholder, active profile, and output. |
| Images, PDFs, or ZIPs corrupted after build. | Binary content was filtered. | Separate into an unfiltered resource entry. |
| Test fixture appears in the main JAR. | Configured to copy fixture into main resources or special packaging plugin. | Separate `testResources` and review packaging. |
| File exists in `target/extra` but Java cannot read it. | Extra folder is not on the classpath. | Configure resource output/packaging properly. |
| Pattern works on Windows but misses on Linux. | Case mismatch or path representation error. | Normalize filenames and use `/`. |
| Unexpected new resource appears. | Missing `includes` or overly broad wildcard. | Use allowlists and verify the JAR in CI. |
| `resources:resources` runs but test fixtures do not update. | That goal only processes main resources. | Use `process-test-resources` or `resources:testResources`. |
| Output file has unexpected content. | Multiple entries collide on the same destination or another plugin overwrites it. | Check all sources and executions and avoid overlap. |

### Special mistake: non-clean builds

For example, after updating the POM to exclude `messages/internal.draft.txt`, you only run:

~~~bash
mvn resources:resources
~~~

The old file **may** still sit in `target/classes` from the previous build. This does not necessarily mean `include`/`exclude` is wrong; the copy goal is not a cleanup tool for stale output. Run:

~~~bash
mvn clean package
~~~

to re-verify after changing resource policies. If production already received a JAR containing secrets, you must also revoke/handle that artifact, not just fix the new build.

## 14. Pre-release Maven checks

### 14.1. View the effective POM

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

Look for `<resources>`, `<testResources>`, `<includes>`, `<excludes>`, `<filtering>`, and the Resources Plugin version. Parent POMs or active profiles can alter configuration; the current POM file is not necessarily the entire effective Maven model.

### 14.2. Narrow down to the resources phase

~~~bash
mvn clean process-resources
~~~

Then inspect `target/classes`. For test resources, run `mvn process-test-resources` and check `target/test-classes`.

### 14.3. Inspect Resources Plugin parameters

~~~bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-resources-plugin:3.3.1 -Dgoal=resources -Ddetail=true
~~~

This Help Plugin goal **describes** the Resources Plugin without copying files directly. It shows parameters such as `resources`, `outputDirectory`, `encoding`, and `addDefaultExcludes` for that version.

### 14.4. Check debug logs when needed

~~~bash
mvn -X process-resources
~~~

Debug logs can include details about resource scanning and plugin configuration. Exact log formatting depends on version and has no stable schema for strict parsing. Mask paths, internal network info, and sensitive properties before sharing.

### 14.5. Inspect the final artifact

~~~bash
mvn clean package
jar tf target/resource-selection-demo-1.0-SNAPSHOT.jar
~~~

This verifies **the released deliverable**. Combine this with reading `target/classes/config/app.properties` or running the sample program to confirm filtered content is accurate.

Three verification layers:

~~~text
Effective POM       → which resource entries and patterns are configured?
target/classes      → which files were actually copied?
JAR/runtime         → which files are inside the artifact and readable by Java?
~~~

## 15. Safe resource selection checklist

- [ ] `<directory>` points to an existing directory in the right module/POM.
- [ ] Patterns are relative to the resource directory, without repeating `src/main/resources`.
- [ ] `includes` is broad enough to cover all runtime-required files without over-selecting.
- [ ] `excludes` is applied across **every resource entry** that could select sensitive files.
- [ ] No overlapping entries unintentionally overwrite the same destination path.
- [ ] Text with placeholders is filtered with the proper encoding.
- [ ] Images and binary files are copied unfiltered.
- [ ] Drafts, internal files, secrets, backups, and debug fixtures do not enter the JAR.
- [ ] Test resources are copied to test output, not included in the main JAR.
- [ ] If using `targetPath`, runtime classpath paths are updated accordingly.
- [ ] After config changes, `mvn clean package` was run and the actual JAR was inspected.
- [ ] CI verifies required resources, especially configs, templates, i18n bundles, and service descriptors.

**Note:** `excludes` is part of packaging policy, not an absolute security boundary. Another plugin, another resource entry, or an upload step can still leak files if the pipeline is uncontrolled.

## 16. Self-check exercises

### Exercise A — Predict the outcome

Given:

~~~xml
<resource>
    <directory>src/main/resources</directory>
    <includes>
        <include>config/**/*.properties</include>
        <include>messages/**/*.txt</include>
    </includes>
    <excludes>
        <exclude>**/private/**</exclude>
        <exclude>**/*.draft.txt</exclude>
    </excludes>
</resource>
~~~

Which files are copied?

1. `config/app.properties`
2. `config/private/credential.properties`
3. `messages/welcome.txt`
4. `messages/internal.draft.txt`
5. `docs/readme.md`
6. `config/env/staging.properties`
7. `assets/logo.png`

**Answer:** (1), (3), and (6) are copied. Files (2) and (4) are excluded; files (5) and (7) do not match `includes`. If other resource entries exist, they must also be evaluated.

### Exercise B — Java 17 hands-on

1. Create the POM, Java class, and files from section 7.
2. Run `mvn clean package`, then inspect `target/classes` and `target/test-classes`.
3. Run Java from the JAR and confirm the six stdout lines.
4. Run `jar tf` and identify the four entries that must be in the JAR.
5. Inspect `target/classes/config/app.properties`, distinguishing the filtered copy from the source file.
6. Rebuild with `-Pproduction`; explain why `Environment` changes to `prod`.
7. Build with `-Dapp.environment=qa`; compare with the `production` profile.
8. Add `docs/new.md`; predict whether it will be copied.
9. Explain why `fixtures/sample.json` is in the test output but not in the main JAR.
10. Add a `<filtering>false</filtering>` resource entry for `assets/**/*.png` if the project has images.

### Exercise C — Production incident investigation

After excluding a draft config file, a team ran `mvn package` and the file still appeared in the JAR. Check in order: stale files in `target/classes`, overlapping resource entries, parent POM/profiles, another plugin copying files, and whether the inspected JAR is actually the freshly built artifact. Finally, run a clean build, check `jar tf`, and verify the release process.

## 17. Conclusion

**`includes` decides which files are eligible to be copied; `excludes` removes files from a resource entry; `filtering` transforms content; `targetPath` decides the relative output location.** Patterns match from each entry's `<directory>`, so one entry's excludes do not automatically protect another entry.

Typical flow:

~~~text
src/main/resources
      │ selection + filtering
      ▼
target/classes
      │ package
      ▼
Main JAR
      │ classpath
      ▼
App.class.getResourceAsStream("/config/app.properties")
~~~

Test resources take their own path through `target/test-classes`. To ensure a release contains all necessary resources without unwanted files, combine allowlists, exclusions, unfiltered binary resources, clean builds, and inspection of the **actual artifact**.

## Official documentation

- Maven Resources Plugin — Including and excluding files and directories: https://maven.apache.org/plugins/maven-resources-plugin/examples/include-exclude.html
- Maven Resources Plugin — Filtering: https://maven.apache.org/plugins/maven-resources-plugin/examples/filter.html
- Maven Resources Plugin — Resource directories: https://maven.apache.org/plugins/maven-resources-plugin/examples/resource-directory.html
- Maven Resources Plugin — Copy resources: https://maven.apache.org/plugins/maven-resources-plugin/examples/copy-resources.html
- Maven Resources Plugin — resources:resources: https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html
- Maven Resources Plugin — resources:testResources: https://maven.apache.org/plugins/maven-resources-plugin/testResources-mojo.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Apache Maven — Introduction to the Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
