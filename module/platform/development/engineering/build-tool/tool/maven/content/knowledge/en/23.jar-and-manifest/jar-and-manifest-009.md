# Attaching API Documentation with the Maven Javadoc Plugin

## 1. Why Does a Java Library Need a Javadoc JAR?

When releasing a Java library, the regular JAR contains compiled classes (`.class`), resources, and a manifest. Library users need to know **which classes form the public API, what parameters each method accepts, what it returns, what exceptions it can throw, and how to use it**. Shipping only a binary JAR lets them compile against public types, yet makes reading the library's design contract difficult.

Javadoc is Java's API documentation system. From `/** ... */` comments, the JDK's `javadoc` tool generates HTML featuring overview, package, class, constructor, and method pages with cross-reference links. The **Maven Javadoc Plugin** invokes this tool and can package all generated HTML into a separate JAR artifact accompanying the binary JAR.

For example, a release can output:

~~~text
api-javadoc-demo-1.0.0.jar
api-javadoc-demo-1.0.0-javadoc.jar
~~~

The two files serve two distinct roles:

- `api-javadoc-demo-1.0.0.jar`: the library/application binary JAR containing `.class` files.
- `api-javadoc-demo-1.0.0-javadoc.jar`: archive of **HTML API documentation**, typically containing `index.html` and per-type pages such as `vn/example/api/Greeter.html`.

In Maven, the second file is an **attached artifact** sharing the main project's `groupId`, `artifactId`, and `version`, with `classifier=javadoc`. It neither replaces nor resides **inside** the binary JAR by default.

### Learning Objectives

After studying and practicing, you will be able to:

1. Explain the differences between a binary JAR, a Javadoc JAR, and a sources JAR.
2. Write syntactically valid Javadoc comments using `@param`, `@return`, `@throws`, `@since`, and inline `{@code ...}`, `{@link ...}`.
3. Declare the Maven Javadoc Plugin in `build/plugins`, pin its version, and bind the `jar` goal to the `package` phase.
4. Understand how `javadoc:javadoc`, `javadoc:jar`, `javadoc:aggregate-jar`, and `javadoc:test-jar` differ.
5. Build a **Maven 3.9.x + Java 17 + JUnit 5** project with Javadoc Plugin **3.12.0**, generating both the main JAR and Javadoc JAR.
6. Use `jar tf`, `mvn install`, `help:effective-pom`, and the local Maven repository to confirm the documentation artifact is actually attached.
7. Distinguish generating temporary HTML from **attaching** an artifact to the project, and understand consequences for `install`/`deploy`.
8. Avoid doclint errors, missing JDK tools, encoding bugs, broken links, missing public APIs, missing package docs, or invoking the wrong goal.
9. Plan parent/multi-module configurations, aggregate Javadoc, and documentation publishing policies for CI/repositories.

This lesson uses **plugin version 3.12.0**, a version clearly documented by Apache Maven Javadoc Plugin. Example versions are **pinned for reproducing the lesson**, not claimed to stay latest forever. When upgrading the Javadoc Plugin, check release notes, Maven/JDK requirements, and compatibility with your build pipeline.

---

## 2. What Is Javadoc and Which Step Does the Maven Plugin Handle?

Suppose Java source contains:

~~~java
/**
 * Builds a greeting from a non-blank name.
 *
 * @param name recipient name
 * @return normalized greeting sentence
 * @throws IllegalArgumentException if the name is blank
 */
public static String hello(String name) { /* ... */ }
~~~

A `/** ... */` block is a **documentation comment** parsed by the `javadoc` tool. Ordinary `//` or `/* ... */` comments do not become API documentation this way.

Mechanism:

~~~text
pom.xml + src/main/java
           |
           v
Maven default lifecycle
  validate -> compile -> test -> package
                                |
                                +-- maven-jar-plugin:jar
                                |     -> binary .jar
                                |
                                +-- maven-javadoc-plugin:jar
                                      |
                                      +-- invokes JDK javadoc tool
                                      +-- generates HTML for public API
                                      +-- packages HTML into -javadoc.jar
                                      +-- attaches artifact classifier=javadoc
~~~

The Maven Javadoc Plugin **does not replace the compiler**. Its goal parses and analyzes source code using the JDK `javadoc` tool and appropriate classpath. When source or comments contain invalid references, it can fail **even when `javac` compiles cleanly**.

### 2.1. Maven Javadoc Plugin vs. Maven JAR Plugin

| Component | Common Goal | Output |
| --- | --- | --- |
| Maven Compiler Plugin | `compiler:compile` | `target/classes/*.class` |
| Maven JAR Plugin | `jar:jar` | Binary JAR, e.g., `api-javadoc-demo-1.0.0.jar` |
| Maven Javadoc Plugin | `javadoc:javadoc` | HTML API directory |
| Maven Javadoc Plugin | `javadoc:jar` | Javadoc JAR, normally classifier `javadoc` |
| Maven Source Plugin | `source:jar-no-fork` | Sources JAR, classifier `sources` |

Do not confuse `maven-jar-plugin:jar` with `maven-javadoc-plugin:jar`: both goals are named `jar`, yet they belong to **two different plugins** and package **different kinds of content**.

### 2.2. Remember Three Artifact Forms

~~~text
vn.example:api-javadoc-demo:1.0.0:jar
vn.example:api-javadoc-demo:1.0.0:jar:javadoc
vn.example:api-javadoc-demo:1.0.0:jar:sources
~~~

Among these three:

- Line 1 is the primary artifact.
- Line 2 is Javadoc documentation **if the project generated and attached it**.
- Line 3 is the sources JAR **only if a plugin/config generates and attaches sources**; the Javadoc Plugin does not produce sources JARs.

Classifiers are part of Maven artifact coordinates. A different classifier designates a **different secondary artifact**, not a newer library version.

---

## 3. Most Important Step: Declaring the attach-javadocs Execution

Place the following inside `project/build/plugins` of the POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-javadoc-plugin</artifactId>
    <version>3.12.0</version>
    <executions>
        <execution>
            <id>attach-javadocs</id>
            <phase>package</phase>
            <goals>
                <goal>jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This is a **plugin snippet**, not a standalone POM. The complete POM is in Section 7.

### 3.1. Exact Breakdown of Each Element

- `groupId=org.apache.maven.plugins`: official plugin group.
- `artifactId=maven-javadoc-plugin`: plugin generating API documentation.
- `version=3.12.0`: pins plugin implementation for reproducible builds.
- `executions/execution/id=attach-javadocs`: execution identifier; not a Maven goal named `attach-javadocs`.
- `phase=package`: when the build reaches `package`, Maven executes the bound goal.
- `goals/goal=jar`: the **`javadoc:jar`** goal of this plugin.
- `attach` is a Javadoc JAR goal parameter, **defaulting to `true`** in 3.12.0.

Because `javadoc:jar` defaults to the `package` phase, you do not strictly need `<phase>package</phase>` when the goal is configured in a valid execution. However, declaring it **explicitly** in this lesson makes lifecycle behavior transparent and prevents assuming a plugin runs just because it is listed in the POM.

### 3.2. What If You Add the Plugin Without an Execution?

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.12.0</version>
        </plugin>
    </plugins>
</build>
~~~

This snippet **does not automatically produce** a Javadoc JAR during `mvn package`. It only declares the plugin; to attach a Javadoc JAR automatically on release, you need a **lifecycle execution** as above or an explicit CLI goal invocation.

Key distinction:

- `javadoc:jar` **defaults to phase `package` when bound inside an execution**.
- **A plugin does not create an execution automatically** simply by appearing under `build/plugins`.

### 3.3. Should classifier and attach Be Declared Explicitly?

You can write:

~~~xml
<configuration>
    <classifier>javadoc</classifier>
    <attach>true</attach>
</configuration>
~~~

In Maven Javadoc Plugin 3.12.0, these are **the defaults** for `javadoc:jar`. Writing them explicitly makes intent easier to review, though optional.

Setting `<attach>false</attach>` lets the plugin build the Javadoc JAR file yet **omits attaching it to the project** for `install`/`deploy` as a secondary artifact. Therefore, **seeing `-javadoc.jar` in `target` does not prove the artifact was published**. Check `install`/`deploy` or repository metadata/artifacts.

Customizing `<classifier>api-docs</classifier>` gives the artifact classifier `api-docs` instead of the `javadoc` convention. Tools like IDEs and repository viewers expect standard classifier `javadoc`, so **do not arbitrarily change the classifier** on publicly released libraries.

---

## 4. Javadoc Goals and When to Use Them

The Maven Javadoc Plugin offers several goals, yet for attaching API docs to a normal Java library, **`javadoc:jar`** is central.

| Goal | Effect | When to Use |
| --- | --- | --- |
| `javadoc:javadoc` | Generates HTML Javadoc pages from main sources | Local documentation viewing or site reports |
| `javadoc:jar` | Generates and packages main docs into a Javadoc JAR | Attaching Javadoc during `package`/`install`/`deploy` |
| `javadoc:test-javadoc` | Generates HTML from test sources | Need documentation for test APIs |
| `javadoc:test-jar` | Packages test docs into a secondary artifact | Explicit need to publish test documentation |
| `javadoc:aggregate` | Aggregates multi-module docs into HTML | Single API docs portal for a reactor |
| `javadoc:aggregate-jar` | Packages aggregated docs into a JAR | Combined Javadoc artifact at aggregator level |
| `javadoc:javadoc-no-fork` | Generates HTML without forking `generate-sources` | Complex report/site setups |
| `javadoc:aggregate-no-fork` | Aggregates HTML without re-running compile lifecycle | Advanced multi-module configs |

### 4.1. Invoking Goals Directly

~~~bash
mvn javadoc:javadoc
mvn javadoc:jar
~~~

These commands invoke a **goal**, not the `package` phase. `javadoc:jar` generates/attaches the Javadoc artifact within **the running Maven session**, yet alone **does not mean Maven ran full compile/test/package/install**.

When the goal is a **consistent release artifact set**, run:

~~~bash
mvn clean package
mvn clean install
~~~

with an execution in the POM. Standard compile/test/package steps then run via the lifecycle, and `javadoc:jar` triggers at `package`.

### 4.2. Do Not Run javadoc:javadoc and Assume It Attached

`javadoc:javadoc` generates browsable HTML docs, which **is not equivalent** to `javadoc:jar` creating an attached classifier archive. Finding `index.html` on disk does not mean `-javadoc.jar` exists or is attached to the project.

### 4.3. Do Not Confuse with report/site

You can declare the Maven Javadoc Plugin under:

~~~xml
<reporting>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-javadoc-plugin</artifactId>
            <version>3.12.0</version>
        </plugin>
    </plugins>
</reporting>
~~~

This generates a Javadoc report during the `site`/reporting lifecycle. It **does not replace** `<build><plugins><plugin>` with a `javadoc:jar` execution if you want a documentation artifact attached to the release.

`reporting/plugins` and `build/plugins` apply configurations differently. When a POM uses both, understand which goal runs and where it reads config; never assume “same plugin name” means identical output and artifacts.

---

## 5. Writing Javadoc Comments That Make the API Useful

Creating a Javadoc JAR is merely the packaging step. If source code has almost no documentation comments, generated docs show only class names, signatures, and sparse descriptions. For published libraries, Javadoc quality is part of the **API contract**.

### 5.1. Key Elements

~~~java
/**
 * Converts a valid name into a greeting sentence.
 *
 * <p>Leading and trailing whitespace is trimmed.</p>
 *
 * @param name recipient name, must not be null or blank
 * @return normalized greeting sentence
 * @throws IllegalArgumentException if name is invalid
 * @since 1.0
 */
public static String hello(String name) {
    // ...
}
~~~

Points:

- **The first sentence** should be a crisp, readable summary, because Javadoc extracts it for summary tables.
- `@param` describes the parameter, not merely repeating its name/type.
- `@return` describes the return value for non-void methods.
- `@throws` documents exceptions and conditions triggering them.
- `@since` records when the API was introduced per project versioning conventions.
- Inline `{@code value}` formats escaped monospace text suited for code snippets.
- Inline `{@link Type#method(...)}` creates links to resolvable documented elements.
- `<p>...</p>` uses valid HTML inside Javadoc comments when separating paragraphs.

A Javadoc comment with bad tags, missing parameters, or links to non-existent types can cause **doclint** warnings/errors. Successful Java compilation does not guarantee documentation builds cleanly.

### 5.2. Javadoc Is Not Just for Classes

Write documentation for:

- Packages (via `package-info.java`).
- Public classes/interfaces/records/enums.
- Public constructors and methods.
- Input constraints, nullability, ordering, and thread-safety when affecting callers.
- Expected exceptions.
- Short, clear, verifiable usage examples.

Avoid documenting a method with “This method returns result” when it fails to explain the result's semantics.

### 5.3. Avoid Exposing Too Many Private Details

The Javadoc goal has a `show` parameter, such as `public`, `protected`, `package`, `private`. Plugin 3.12.0 defaults to `protected`. For a public API library, you can explicitly choose:

~~~xml
<show>public</show>
~~~

This reduces the members exported into docs. Understand, however, that **restricting visibility in Javadoc does not alter the binary API**, does not strip methods from `.class` files, and does not enforce runtime access control.

---

## 6. Environment Requirement: A Real JDK, Not Just a JRE

The Maven Javadoc Plugin invokes the **JDK `javadoc` tool**. On the build environment, check:

~~~bash
mvn -version
java -version
javac -version
javadoc --version
~~~

Example:

~~~text
mvn -version       -> Maven 3.9.x, Java 17
javac -version     -> javac 17.x
javadoc --version  -> javadoc 17.x
~~~

These lines are **illustrative values**, not required verbatim output. A minimal JRE, a Docker runtime image, or an IDE run-only JRE may lack the tools needed for the Javadoc Plugin to operate.

### 6.1. Maven JVM, javac, and javadoc Tool Can Differ

In real projects, Maven Toolchains, `javadocExecutable`, or forked-tool settings can select JDK tools different from the JVM running Maven. Therefore:

- `mvn -version` shows which Java launches Maven.
- `javac -version` in the terminal shows only the compiler on `PATH`.
- `javadoc --version` in the terminal shows the tool on `PATH`.
- **Effective POM and plugin logs** reveal the actual executable used by the plugin when overridden.

In this lab, we use no toolchains or executable overrides. Use a single suitable Java 17 JDK across the pipeline for predictable results.

### 6.2. Java Release for Javadoc

With Java 17:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Maven Javadoc Plugin 3.12.0 provides a `release` parameter (defaulting from `maven.compiler.release` when set) to pass the source/API level to the `javadoc` tool. In the runnable POM below, we also set `<release>17</release>` explicitly in Javadoc Plugin configuration to minimize ambiguity.

Declaring `release=17` neither installs a JDK nor lets JDK 11 process Java 17 language features. If the `javadoc` tool is too old, it may fail with an unsupported source/release error.

---

## 7. Complete Hands-On Project: API, Javadoc, Binary JAR, and Unit Tests

The example can be laid out as:

~~~text
api-javadoc-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/vn/example/api/
    │       ├── package-info.java
    │       ├── Greeter.java
    │       └── Main.java
    └── test/
        └── java/vn/example/api/
            └── GreeterTest.java
~~~

The application prints deterministic stdout; the library exposes a public API documented with Javadoc `@param`, `@return`, `@throws`, `@since`, `{@code}`, and `{@link}`. JUnit 5 tests verify two core behaviors. The Javadoc Plugin builds the documentation archive from these same sources.

### 7.1. Complete pom.xml

Create `api-javadoc-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>api-javadoc-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>API Javadoc Demo</name>
    <description>Example of packaging a Javadoc JAR alongside a binary JAR.</description>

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
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.api.Main</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <configuration>
                    <release>17</release>
                    <encoding>UTF-8</encoding>
                    <docencoding>UTF-8</docencoding>
                    <charset>UTF-8</charset>
                    <show>public</show>
                    <classifier>javadoc</classifier>
                    <attach>true</attach>
                    <failOnError>true</failOnError>
                </configuration>
                <executions>
                    <execution>
                        <id>attach-javadocs</id>
                        <phase>package</phase>
                        <goals>
                            <goal>jar</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is **a complete POM**, not an excerpt. Plugin versions are pinned so builds do not depend on whatever version Maven resolves from metadata at build time.

### 7.2. Why Is This Configuration Sound?

| Setting | Meaning |
| --- | --- |
| `packaging=jar` | Primary binary artifact is a JAR |
| `maven.compiler.release=17` | Compiles code targeting Java 17 |
| `project.build.sourceEncoding=UTF-8` | Reads Java sources with Vietnamese text consistently |
| `project.reporting.outputEncoding=UTF-8` | Consistent default charset/encoding for report output |
| `maven-javadoc-plugin 3.12.0` | Generates HTML and packages the Javadoc JAR |
| `javadoc:jar`, `phase=package` | Creates and attaches Javadoc during `mvn package` |
| `classifier=javadoc` | Uses the conventional classifier for API docs |
| `attach=true` | Attaches secondary artifact to ride along on `install`/`deploy` |
| `show=public` | Focuses generated documentation on public members |
| `failOnError=true` | Fails rather than silently succeeding when `javadoc` errors |
| `junit-jupiter`, `surefire` | Runs unit tests prior to packaging |
| `maven-jar-plugin` | Produces binary JAR with `Main-Class` |

`<show>public</show>` does not strip protected or package-private members from `Greeter.class`; it only filters what the `javadoc` tool renders. In the sample code, all APIs users need to read are `public`.

### 7.3. package-info.java: Documenting the Package

Create `src/main/java/vn/example/api/package-info.java`:

~~~java
/**
 * Provides a simple API to construct greeting messages for Java applications.
 *
 * <p>Clients can use {@link vn.example.api.Greeter} without instantiating
 * any objects.</p>
 *
 * @since 1.0
 */
package vn.example.api;
~~~

`package-info.java` is the standard way to document a package. It contains no `main` method and does not replace executable Java classes. The Javadoc tool uses this content for the package summary page.

### 7.4. Greeter.java: Public API with Clear Contract

Create `src/main/java/vn/example/api/Greeter.java`:

~~~java
package vn.example.api;

/**
 * API for building greetings from a recipient name.
 *
 * <p>This class holds no state and provides only static methods.
 * Example: {@code Greeter.hello("Maven")} returns
 * {@code "Xin chào, Maven!"}.</p>
 *
 * <p>See also {@link Greeter#hello(String)}.</p>
 *
 * @since 1.0
 */
public final class Greeter {
    private Greeter() {
        // Do not instantiate this utility class.
    }

    /**
     * Creates a greeting after trimming whitespace from both ends of the name.
     *
     * @param name recipient name, must not be null or whitespace-only
     * @return greeting formatted as {@code "Xin chào, <name>!"}
     * @throws IllegalArgumentException if {@code name} is invalid
     * @since 1.0
     */
    public static String hello(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Xin chào, " + name.trim() + "!";
    }
}
~~~

**API notes:**

- `Greeter` is a `public final class`, so it cannot be subclassed.
- The `private` constructor prevents instantiating the utility class.
- `hello(String)` takes a name, trims whitespace at both ends, and returns the greeting.
- `name==null` or `name.isBlank()` triggers `IllegalArgumentException`.
- `{@code ...}` renders characters as code properly, **instead of raw `<code>` tags written inside Java strings**.
- `{@link Greeter#hello(String)}` links to the API method whose page Javadoc generates.
- `@since 1.0` is API version documentation per project convention; it does not make the compiler reject older versions.

### 7.5. Main.java: Code to Verify the Library

Create `src/main/java/vn/example/api/Main.java`:

~~~java
package vn.example.api;

/**
 * Program demonstrating how to call {@link Greeter}.
 *
 * @since 1.0
 */
public final class Main {
    private Main() {
    }

    /**
     * Prints a fixed greeting to standard output.
     *
     * @param args command-line arguments, currently unused
     */
    public static void main(String[] args) {
        System.out.println(Greeter.hello(" Maven "));
    }
}
~~~

**Exact** stdout when running `Main.main`:

~~~text
Xin chào, Maven!
~~~

This is the application's stdout, not output from the Javadoc Plugin. Generating HTML docs does not execute `Main.main`.

### 7.6. GreeterTest.java: Two Unit Tests

Create `src/test/java/vn/example/api/GreeterTest.java`:

~~~java
package vn.example.api;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class GreeterTest {
    @Test
    void greetsAfterTrimming() {
        assertEquals("Xin chào, Maven!", Greeter.hello(" Maven "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeter.hello("   "));
    }
}
~~~

JUnit 5 permits package-private `@Test` methods. The class name ends with `Test`, picked up by Maven Surefire Plugin's default naming rules. With accurate sources and POM, **2 tests PASS** is expected.

**Do not mix up test documentation:** the regular Javadoc `jar` goal documents **main sources** in `src/main/java`; it does not put `GreeterTest` into the main code's API documentation JAR. To generate Javadoc for test sources, use dedicated goals like `javadoc:test-javadoc` or `javadoc:test-jar` when genuinely needed.

---

## 8. Building and Inspecting Both JAR Files

### 8.1. Checking the Environment

In `api-javadoc-demo`:

~~~bash
mvn -version
javac -version
javadoc --version
~~~

Maven must run in an environment with a JDK supporting source/release 17. In an IDE, check the **Maven runner JDK**, not only the Project SDK.

### 8.2. Running a Clean Build

~~~bash
mvn clean package
~~~

Per the sample POM, Maven runs compile, test, and package. Expected: **2 unit tests PASS**. At `package`, Maven JAR Plugin and the Maven Javadoc Plugin `attach-javadocs` execution create two JARs:

~~~text
target/
├── api-javadoc-demo-1.0.0.jar
├── api-javadoc-demo-1.0.0-javadoc.jar
├── classes/
│   └── vn/example/api/
│       ├── Greeter.class
│       └── Main.class
├── test-classes/
│   └── vn/example/api/GreeterTest.class
└── surefire-reports/
    └── TEST-vn.example.api.GreeterTest.xml
~~~

Maven may create additional Javadoc/report folders and metadata. This tree lists only key files; do not assume `target` contains solely these items.

Expected log pattern (exact formatting may vary):

~~~text
maven-compiler-plugin:3.14.1:compile
maven-surefire-plugin:3.5.4:test
maven-jar-plugin:3.4.2:jar
maven-javadoc-plugin:3.12.0:jar (attach-javadocs)
BUILD SUCCESS
~~~

**Key indicator:** goal `maven-javadoc-plugin:jar` ran in the `package` phase. If you only see compiler, Surefire, and JAR Plugin, verify that the `attach-javadocs` execution is actually in `build/plugins` and the effective POM.

### 8.3. Inspecting Binary JAR Contents

~~~bash
jar tf target/api-javadoc-demo-1.0.0.jar
~~~

Output should include paths like:

~~~text
META-INF/MANIFEST.MF
vn/example/api/Greeter.class
vn/example/api/Main.class
~~~

`.class` files can be loaded and run by the JVM. The Javadoc Plugin does not turn Java bytecode in the main JAR into HTML.

### 8.4. Inspecting Javadoc JAR Contents

~~~bash
jar tf target/api-javadoc-demo-1.0.0-javadoc.jar
~~~

Key entries to find:

~~~text
index.html
vn/example/api/Greeter.html
vn/example/api/Main.html
vn/example/api/package-summary.html
~~~

The JDK Javadoc tool also creates `stylesheet.css`, `search.js`, `element-list`, index files, and numerous assets. No fixed entry ordering is required inside the archive. The key evidence is **HTML API pages**, especially `Greeter.html`, inside the Javadoc JAR rather than `Greeter.class`.

Quick check on Linux/macOS:

~~~bash
jar tf target/api-javadoc-demo-1.0.0-javadoc.jar | grep 'vn/example/api/Greeter.html'
~~~

On Windows PowerShell:

~~~powershell
jar tf target/api-javadoc-demo-1.0.0-javadoc.jar |
    Select-String 'vn/example/api/Greeter.html'
~~~

`jar tf` is a **JDK `jar` tool** command, not a Maven goal. It reads the JAR file without altering the POM or sources.

### 8.5. Running the Program and Distinguishing Output

~~~bash
java -jar target/api-javadoc-demo-1.0.0.jar
~~~

Exact stdout:

~~~text
Xin chào, Maven!
~~~

**Do not run:**

~~~bash
java -jar target/api-javadoc-demo-1.0.0-javadoc.jar
~~~

expecting the program to run. The Javadoc JAR contains HTML, not an executable binary application. It lacks `Main-Class` and `Main.class` for the launcher.

### 8.6. Viewing HTML Inside the Javadoc JAR

A Javadoc JAR is a ZIP-compatible archive. You can extract it into a separate directory and open `index.html` in a browser. For example, from the project directory:

~~~bash
mkdir -p target/extracted-javadoc
cd target/extracted-javadoc
jar xf ../api-javadoc-demo-1.0.0-javadoc.jar
~~~

The snippet above uses **Unix-like** shell commands. In PowerShell, create the directory with `New-Item -ItemType Directory -Force`, navigate into it, and run `jar xf` with the proper path. This is a **post-build** inspection step requiring no changes to Maven Javadoc Plugin.

Avoid running `jar xf` directly at the project root so you do not mix extracted HTML folders into the source tree.

---

## 9. From “Creating a File” to “Attaching an Artifact”: mvn install

**Creating the Javadoc JAR in `target` is not enough to prove it is attached to Maven's artifact system.**

When `javadoc:jar` runs with `attach=true`, it registers the secondary artifact `classifier=javadoc` with the current project. Thereafter, the Maven Install Plugin or Maven Deploy Plugin processes attached artifacts alongside the main artifact.

### 9.1. Installing into the Local Repository

From the project root:

~~~bash
mvn clean install
~~~

This runs phases through `install`, including `package`, so the Javadoc execution runs as well. After `install` succeeds, in the default local repository you normally see:

~~~text
~/.m2/repository/vn/example/api-javadoc-demo/1.0.0/
├── api-javadoc-demo-1.0.0.pom
├── api-javadoc-demo-1.0.0.jar
└── api-javadoc-demo-1.0.0-javadoc.jar
~~~

The local repository path may differ if settings customize it. The folder may also contain metadata/checksums, not limited to the three files above.

**Evidence:** for the same version, both the binary JAR and `-javadoc.jar` are installed into the repository under the project's coordinates. In Maven, the Javadoc artifact is not a runtime dependency needed by applications; IDEs or documentation tools fetch it separately.

### 9.2. Verifying the Artifact with Maven Dependency Plugin

After installing, if the Dependency Plugin is available, you can explicitly request the secondary artifact:

~~~bash
mvn dependency:get \
    -Dartifact=vn.example:api-javadoc-demo:1.0.0:jar:javadoc
~~~

This uses **Bash/Unix shell** multiline syntax. On Windows PowerShell or CMD, run it on **a single line**:

~~~bash
mvn dependency:get "-Dartifact=vn.example:api-javadoc-demo:1.0.0:jar:javadoc"
~~~

The order in `-Dartifact` for the Dependency Plugin is:

~~~text
groupId:artifactId:version:packaging:classifier
~~~

If the Javadoc artifact is installed, Maven can resolve it from the local repository. Note that Dependency Plugin versions and behavior can vary; `dependency:get` does not replace confirming that `install` actually attached it in the right session.

### 9.3. Deploying to a Remote Repository

When a project has a configured deployment repository, valid credentials, and permitting policies, running:

~~~bash
mvn clean deploy
~~~

runs the lifecycle through `deploy`, including creating the Javadoc JAR. The Maven Deploy Plugin publishes both the main artifact and attached artifacts such as `javadoc`. **Do not run `deploy` against a real repository just for learning**; this exercise provides no server or credentials and does not ask you to publish artifacts publicly.

A sound release verifies from the repository that **the exact version** contains:

- Binary JAR.
- Javadoc JAR.
- POM metadata.
- Sources JAR if release policy requires it and it is separately configured.

### 9.4. -DskipTests Does Not Mean Skip Javadoc

If you run:

~~~bash
mvn -DskipTests package
~~~

Surefire may skip running tests, yet Javadoc execution still runs because it is a **different plugin**. Conversely, if you run:

~~~bash
mvn -Dmaven.javadoc.skip=true package
~~~

the Maven Javadoc Plugin has a skip parameter, so Javadoc generation is skipped while other plugins' compile/test steps proceed unaffected.

**Use skip flags only when permitted.** In release pipelines where a Javadoc JAR is mandatory, skipping can produce an artifact bundle missing documentation; enforce checks on outputs/repositories.

---

## 10. Why Does classifier=javadoc Matter?

Maven identifies an artifact via fields such as:

~~~text
groupId       = vn.example
artifactId    = api-javadoc-demo
version       = 1.0.0
type/extension= jar
classifier    = javadoc
~~~

For the binary JAR, the classifier is normally **empty**. For the Javadoc JAR, the default classifier is `javadoc`. Hence the standard filename adds the suffix:

~~~text
api-javadoc-demo-1.0.0-javadoc.jar
~~~

Not:

~~~text
api-javadoc-demo-javadoc-2.0.0.jar
~~~

unless `artifactId`/`version` were changed differently. `javadoc` is a classifier, not a separate release version.

### 10.1. How Do Consumers Declare the Dependency?

Library users normally declare only:

~~~xml
<dependency>
    <groupId>vn.example</groupId>
    <artifactId>api-javadoc-demo</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

Maven puts the **binary JAR** on the compile/runtime classpath per scope. IDEs or tools locate documentation via the `javadoc` artifact under related coordinates.

**Do not** declare:

~~~xml
<classifier>javadoc</classifier>
~~~

inside an application's normal dependency just to “enable Javadoc”. Doing so tells Maven to put the **HTML JAR** instead of the binary JAR onto the classpath, omitting `Greeter.class` needed by the compiler.

### 10.2. When Do You Download the Javadoc Artifact Directly?

When building offline documentation, auditing a release, mirroring repositories, or using a tool expecting a `javadoc`-classifier artifact. Fetch it via Dependency Plugin or repository browsers as an artifact; **never treat it as an application dependency**.

### 10.3. Why Not Put HTML Inside the Binary JAR?

Technically, a JAR can hold arbitrary resources. Yet Maven convention separates binary, sources, and javadoc artifacts so that:

- Runtime dependencies do not download unnecessary HTML pages.
- IDEs and repository tools locate each kind via standard classifiers.
- Publishers can update doc validation workflows independently.
- Build outputs and release provenance are easier to audit.

For public libraries, following convention lets consumers use standard tooling with minimal setup.

---

## 11. Distinguishing Javadoc JAR and Sources JAR

Two different supplemental artifacts:

| Aspect | Javadoc JAR | Sources JAR |
| --- | --- | --- |
| Standard classifier | `javadoc` | `sources` |
| Contents | HTML API docs, stylesheets, indexes | `.java`, matching source resources |
| Plugin | Maven Javadoc Plugin | Maven Source Plugin |
| Common goal | `javadoc:jar` | `source:jar-no-fork` |
| Purpose | Reading APIs and browsing documentation | IDE source navigation, debugging, implementation inspection |
| Runnable via `java -jar`? | No | No |
| Auto-generated by JAR Plugin `jar`? | No | No |

If a project configures only the Javadoc Plugin, **do not assume `-sources.jar` exists**. To publish both, configure the Maven Source Plugin separately in an appropriate execution/profile and inspect both artifacts.

**Supplemental snippet** for sources, placed under `build/plugins` if release policy requires it:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-source-plugin</artifactId>
    <version>3.3.1</version>
    <executions>
        <execution>
            <id>attach-sources</id>
            <phase>package</phase>
            <goals>
                <goal>jar-no-fork</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

The runnable sample project **does not require** this snippet; it merely shows how to publish sources if needed. `source:jar-no-fork` avoids unnecessary lifecycle forking compared to the other goal when attaching during `package`.

---

## 12. Verifying That Documentation Is Actually Useful

Having a Javadoc JAR file does not guarantee good content. During code review, verify:

1. `index.html` and the right package/class pages exist.
2. `Greeter.html` displays Vietnamese characters cleanly without encoding corruption.
3. Method `hello(String)` documents input, return value, and exceptions.
4. Links from the package page to `Greeter` work.
5. The `Greeter#hello(String)` link resolves.
6. Unintended internal APIs did not leak into the docs.
7. Generated HTML does not have excessive broken links or warnings.
8. The Javadoc JAR was packaged from the **same revision and version** as the binary JAR.

### 12.1. Encoding Issues

In the sample POM:

~~~xml
<project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
<project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
~~~

Along with Javadoc Plugin:

~~~xml
<encoding>UTF-8</encoding>
<docencoding>UTF-8</docencoding>
<charset>UTF-8</charset>
~~~

`encoding` governs reading sources; `docencoding` sets HTML output encoding; `charset` sets the HTML charset declaration. Maven Javadoc Plugin 3.12.0 supports these parameters. Keeping them consistent prevents Vietnamese text from rendering as garbled characters when building on Windows/CI with differing locales.

Do not “fix” encoding issues by stripping Vietnamese diacritics into plain ASCII; fix the configuration and ensure source files are saved as UTF-8.

### 12.2. @link Errors

Valid example inside class `Greeter`:

~~~java
/**
 * See {@link Greeter#hello(String)}.
 */
~~~

If you reference a non-existent class/method or wrong signature, the `javadoc` tool may report:

~~~text
reference not found
~~~

There are differences when linking to types in other packages, nested types, generics, and overloads. On errors, verify the **fully qualified type name** or method signature per Javadoc tool rules; do not disable doclint entirely just to hide broken links.

### 12.3. Avoid Exposing Secrets or Internal Paths

Javadoc may be published publicly to Maven Central or shared repositories. Never put credentials, API keys, secret hostnames, customer data, or internal production endpoints into comments or HTML output. A deployed Javadoc JAR can be cached and mirrored long-term.

### 12.4. A Public API Is a Design Commitment

If multiple teams use a library, Javadoc should document rules such as nullability, thread safety, exception conditions, behavior on empty inputs, backward compatibility, and version semantics. Valid docs omitting these contracts can cause integration bugs even when method signatures look valid.

---

## 13. Common Javadoc Failures: Compile Passes Yet Package Fails

The Maven Javadoc Plugin invokes a different tool than ordinary `javac` compilation. Therefore:

~~~text
mvn test             -> BUILD SUCCESS
mvn package          -> Javadoc generation FAILED
~~~

can occur in the sample POM because `mvn test` has not reached `package` where `javadoc:jar` executes.

Possible causes include:

- Javadoc comment contains an unresolvable `{@link ...}`.
- Missing `@param` or `@return` flagged by enabled doclint checks.
- Comment contains invalid HTML or unclosed tags.
- JDK `javadoc` tool version differs from requested source/release level.
- Missing type/classpath when Javadoc analyzes sources.
- An annotation processor or generated source did not run in an earlier phase.
- Incorrect charset or source encoding.
- Invalid plugin goal/execution configuration.
- Remote Javadoc links unreachable in an offline environment.

### 13.1. Read the Error Instead of Disabling failOnError

Maven Javadoc Plugin offers:

~~~xml
<failOnError>true</failOnError>
<failOnWarnings>false</failOnWarnings>
~~~

`failOnError` defaults to `true`; `failOnWarnings` defaults to `false` in 3.12.0. Fatal doc generation errors fail the build by default. Enabling `failOnWarnings=true` in CI turns warnings into build failures to raise doc quality, though you should review valid warnings and avoid flaky remote links.

Do not leave `failOnError=false` permanently just to keep pipelines green. That can mask Javadoc failing to generate valid docs or missing artifacts.

### 13.2. What Does doclint Do?

The JDK Javadoc tool includes documentation checks (doclint) covering syntax, HTML, missing tags, references, and accessibility depending on the JDK. Maven Javadoc Plugin exposes the `doclint` parameter, e.g.:

~~~xml
<doclint>all</doclint>
~~~

When strict checks are enabled, Javadoc missing tags can trigger warnings/errors. For a real library API, fix the comments; disable a check group only with a clear rationale and documented policy. Do not recommend `-Xdoclint:none` as a default workaround.

In the runnable POM, we **do not configure a custom `doclint`**; JDK 17/Javadoc Plugin applies the tool's defaults. Public methods are already documented to avoid missing-documentation errors.

### 13.3. Javadoc with No Public Classes

If a module contains only package-private classes, Javadoc Plugin with `show=public` may produce none of the expected public API pages. Determine whether the module actually has a **public API worth documenting**. Do not pad the archive with a dummy public class just to emit a Javadoc file.

### 13.4. Missing JDK Tool

A Docker runtime image may include only `java` without `javadoc`. Release builds typically require a **JDK image**, whereas runtime deployments can use a JRE/runtime image. If Maven runs inside a runtime image, the Javadoc goal may fail before creating the archive.

To investigate:

~~~bash
mvn -version
javadoc --version
~~~

If the tool sits in a different JDK than Maven's runtime, check `JAVA_HOME`, `PATH`, and plugin toolchain/executable settings. Never copy a `javadoc` binary haphazardly from another JDK without its supporting JDK libraries.

---

## 14. Error: Javadoc Is Generated Yet Missing from the Repository

Situation:

~~~text
target/api-javadoc-demo-1.0.0-javadoc.jar    PRESENT
~/.m2/repository/.../-javadoc.jar           MISSING
~~~

Possible causes:

1. You ran only `mvn package`, not `install`. Having the artifact only in `target` is normal.
2. `<attach>false</attach>` prevented registering the Javadoc archive in attached artifacts.
3. The Javadoc execution ran via a separate goal invocation, and `install` ran in **another Maven invocation** that did not trigger the goal; attachments from an earlier invocation **do not persist across Maven sessions**.
4. The plugin was skipped during `install`/`deploy`.
5. You checked the wrong local repository or wrong `artifactId`/`version`.
6. POM/effective executions differ across commands, profiles, or modules.
7. `install`/`deploy` failed before processing attachments.

### 14.1. Reliable Command for the Demo

~~~bash
mvn clean install
~~~

Because the `attach-javadocs` execution runs at `package`, it executes **within the same Maven lifecycle invocation** as `install`. This is the simplest way to ensure the attachment reaches the Install Plugin.

### 14.2. Checking Version and Classifier at the Exact Path

For the sample project:

~~~text
groupId     vn.example
artifactId  api-javadoc-demo
version     1.0.0
classifier  javadoc
~~~

The local repository path converts dots in `groupId` into directories:

~~~text
vn/example/api-javadoc-demo/1.0.0/
~~~

Finding a Javadoc JAR in another version's directory **does not prove** version `1.0.0` was just attached. When investigating a release, inspect build logs, the local repository, and the remote repository under the **exact same coordinates**.

### 14.3. Do Not Add a Classifier Dependency to Inspect Java APIs

Adding `classifier=javadoc` to an application's `dependencies` does not make IDEs “show Javadoc tooltips” in the normal Maven way. It forces resolving the HTML archive as a dependency, breaking the classpath. Let IDEs and the Dependency Plugin fetch Javadoc as an **auxiliary artifact**.

---

## 15. Using Javadoc Plugin in a Parent POM and Multi-Module Builds

A system might look like:

~~~text
company-parent/
├── pom.xml                  packaging=pom
├── api-core/
│   └── pom.xml              packaging=jar
├── api-client/
│   └── pom.xml              packaging=jar
└── app/
    └── pom.xml              packaging=jar
~~~

If the parent manages only **version/configuration**:

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-javadoc-plugin</artifactId>
                <version>3.12.0</version>
                <configuration>
                    <encoding>UTF-8</encoding>
                    <docencoding>UTF-8</docencoding>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

that configuration is **managed**, not automatically generating a Javadoc JAR for every module. For any module that should attach docs, declare the plugin/execution in that module or apply a carefully reviewed parent-inheritance policy.

### 15.1. Version Management Differs from Goal Execution

Parent `pluginManagement` ensures children inherit a standardized version when they use the plugin. Yet when the goal is **automatically producing a Javadoc JAR at `package`**, you still need a `jar` execution bound in the build of modules that expose APIs.

A clean approach:

- Parent manages the Javadoc Plugin version.
- Modules with library APIs declare `build/plugins` + the attach execution.
- App-only modules decide whether to publish Javadoc.
- The `packaging=pom` parent aggregator does not pointlessly build an empty Javadoc JAR for itself.

### 15.2. Blocking Execution Inheritance When Needed

If a parent defines a Javadoc execution intended only for the parent, use:

~~~xml
<execution>
    <id>attach-javadocs</id>
    <inherited>false</inherited>
    <phase>package</phase>
    <goals>
        <goal>jar</goal>
    </goals>
</execution>
~~~

Snippet note: `inherited=false` on the execution stops it from propagating to children without disabling it on the parent if triggered. Inspect the effective POM of each module to verify which ones actually publish Javadoc.

### 15.3. Reactor Builds and -pl

Example (when the module's `artifactId` is `api-core`):

~~~bash
mvn -pl :api-core clean package
~~~

This builds only the selected module. If the module depends on another reactor artifact not yet installed, add `-am` to build upstream dependencies. Remember that modules pulled in by `-am` run their own lifecycles too; if they declare Javadoc executions, they will also build Javadoc JARs. Account for build time and per-module attachment policies.

### 15.4. Aggregate Javadoc Differs from Per-Module Javadoc JARs

Giving each module its own `-javadoc.jar` lets users fetch docs per specific artifact. Yet organizations may also want **a unified documentation portal** via `javadoc:aggregate` or `javadoc:aggregate-jar`.

- `javadoc:jar`: main Javadoc of a **non-aggregated project**, normally.
- `javadoc:aggregate-jar`: packages **cross-module aggregated** Javadoc into an archive at the aggregator level.
- `javadoc:aggregate`: generates aggregated HTML pages, distinct from individual child attached Javadoc JARs.

Never copy `aggregate-jar` into every child POM without understanding aggregator scope. An aggregate execution normally runs on a POM/phase designed for the aggregator, with proper reactor and source dependency wiring. In many projects, **per-module Javadoc JARs plus an aggregate site** is easier to manage.

---

## 16. Documentation Quality and API Compatibility

### 16.1. @param/@return/@throws Are Part of API Review

A solid API comment answers what a method signature alone cannot express:

- Is `null` input allowed or rejected?
- Are strings trimmed/canonicalized?
- Does the method perform side effects or I/O?
- Can the return value be `null`?
- Under what exact conditions are exceptions thrown?
- Is it thread-safe?
- Which API version introduced the method?
- Is there a deprecated API needing a migration path?

The `Greeter` example answers input, output, and exception contracts. That is the real value of a Javadoc JAR; **packaging HTML alone does not make an API usable**.

### 16.2. Deprecated APIs

When replacing a method:

~~~java
/**
 * Legacy way to create a greeting.
 *
 * @return legacy greeting
 * @deprecated use {@link Greeter#hello(String)}
 */
@Deprecated(since = "1.1", forRemoval = false)
public static String oldHello() {
    return "Hi";
}
~~~

This snippet is **illustrative only**, not part of the runnable source in Section 7. If actually added to `Greeter`, update the version/API contract and add tests accordingly. The Javadoc tool renders deprecation notices; `@Deprecated` annotations and Javadoc `@deprecated` tags complement each other.

### 16.3. Keep Docs Bound to the Exact Code Version

If the binary is version `1.0.0` yet documentation comes from code modified in `1.1.0`, users will see methods missing from the JAR they actually run. Binding `javadoc:jar` inside the same `package` build that generates the binary reduces this risk, yet CI should still check artifact provenance, build revision, and deployment coordinates.

Never build a documentation JAR by manually copying HTML from an earlier version and renaming the file to a new version.

---

## 17. Troubleshooting and Verification Exercises

### Exercise A — Distinguish the Goals

Answer: how do `jar:jar`, `javadoc:javadoc`, and `javadoc:jar` differ? Why does running `javadoc:javadoc` alone not prove `classifier=javadoc` was attached?

### Exercise B — Author Source with Documentation Comments

Use `package-info.java`, `Greeter.java`, and `Main.java` from Section 7. Explain the roles of `@param`, `@return`, `@throws`, `@since`, `{@code}`, and `{@link}`. Why doesn't a `// hello` comment produce a Javadoc method description?

### Exercise C — First Release Build

Run `mvn clean package`, verify **2 unit tests PASS**, and confirm both the binary JAR and Javadoc JAR exist. Use `jar tf` to prove the binary contains `Greeter.class` and the documentation JAR contains `Greeter.html`.

### Exercise D — Verify Stdout

Run:

~~~bash
java -jar target/api-javadoc-demo-1.0.0.jar
~~~

Stdout must be:

~~~text
Xin chào, Maven!
~~~

Explain why the Javadoc JAR is not an executable JAR.

### Exercise E — Verify Attachment

Run:

~~~bash
mvn clean install
~~~

Verify the local repository contains the same version of the binary JAR, POM, and `-javadoc.jar`. If the JAR appears only in `target`, distinguish `package` from `install` and check `attach`.

### Exercise F — Disable attach to Observe the Difference

In a **copy of the project**, change `<attach>true</attach>` to `<attach>false</attach>`, run `mvn clean install`, and inspect the new build's artifacts inside an isolated sandbox local repository. **Note:** if the local repo already holds `-javadoc.jar` from a prior run, the stale file remains and can mislead you. Do not wipe `~/.m2/repository`; use a different version/sandbox and compare logs and new artifacts.

### Exercise G — Broken Javadoc Link

In a copy of `Greeter.java`, replace `{@link Greeter#hello(String)}` with a non-existent method. Predict how the `javadoc` tool reports an invalid reference. Restore the link and re-run the build. Why do `javac` and `javadoc` impose different checks on documentation comments?

### Exercise H — Encoding Mismatch

Save Java sources containing `Xin chào` in UTF-8 yet tell the tool to read with another charset. Observe the errors/garbled HTML and fix `encoding/docencoding/charset` properly. Never fix it by removing Vietnamese diacritics from comments.

### Exercise I — Declare Plugin Without Binding Goal

Temporarily remove `<executions>` from the Javadoc Plugin while keeping it in `build/plugins`. Run `mvn clean package` and compare outputs. Then invoke `mvn javadoc:jar` directly and explain why “invoking the goal directly” differs from “automatically attaching during `package`”.

### Exercise J — Parent/pluginManagement

Design a parent managing version 3.12.0, with child `api-core` using goal `jar` at `package`. Why doesn't `pluginManagement` alone in the parent guarantee every child gets a Javadoc artifact?

### Exercise K — Multi-Module Aggregate

A reactor has three API libraries. Propose when to generate separate per-module Javadoc JARs, when to generate aggregate docs, and why not to bind `aggregate-jar` unconditionally in every child.

### Exercise L — CI Policy

Design a verification job checking:

1. Valid Maven/JDK versions.
2. `mvn clean verify` succeeds and unit tests actually ran.
3. Both binary and Javadoc JARs are created.
4. The Javadoc JAR contains at least `index.html` and `Greeter.html`.
5. No Javadoc errors remain; warning policy is enforced appropriately.
6. `mvn install` or release staging proves the attached artifact matches the exact version.
7. Before deploy, verify no sensitive info exists in documentation and valid repository credentials are used.

---

## 18. Quick Troubleshooting Reference

| Symptom | Common Cause | Check / Fix |
| --- | --- | --- |
| No `-javadoc.jar` after `mvn package` | Missing `javadoc:jar` execution at `package` | Inspect `build/plugins` and effective POM |
| HTML exists yet no Javadoc JAR | Ran `javadoc:javadoc` instead of `javadoc:jar` | Use `jar` goal or attach execution |
| `-javadoc.jar` in `target` yet missing from repo | Haven't run `install`/`deploy`, or `attach=false` | Run `mvn clean install` and inspect artifact |
| Javadoc JAR empty / lacks `Greeter.html` | Sources/packages not scanned, `show` config, or excludes | Check sources and Javadoc output |
| Javadoc reports invalid reference | Typo in `{@link ...}` name/signature | Fix link; verify package/class |
| Javadoc reports missing `@param`/`@return` | Comment lacks tags or strict doclint | Add complete documentation |
| Compilation PASS yet `package` FAIL | Javadoc goal runs in `package` and hit doc errors | Read Maven Javadoc Plugin error; do not disable gate |
| `javadoc:jar` reports missing javadoc tool | Missing JVM/JDK tool or wrong executable | `mvn -version`, `javadoc --version`, toolchain |
| Garbled Vietnamese text in HTML | Encoding mismatch | Align source/report/output to UTF-8 |
| Main JAR fails with `java -jar` | Manifest missing `Main-Class` | Check Maven JAR Plugin; not a Javadoc bug |
| Javadoc JAR fails with `java -jar` | It is an HTML archive, not an executable | Open `index.html` after extracting |
| Tests missing from Javadoc JAR | `javadoc:jar` uses main sources | Look at `javadoc:test-jar` if needed |
| No sources JAR | Javadoc Plugin does not create sources JARs | Configure Maven Source Plugin separately |
| Parent has Javadoc Plugin yet child lacks docs | `pluginManagement` manages versions, does not trigger executions | Declare plugin/exec in target module |
| Reactor builds extra docs or docs in wrong module | Plugin execution inherited unintentionally | Check per-module effective POM and `inherited` config |
| `mvn site` builds docs yet `package` does not attach | Reporting and build executions differ | Declare `build/plugins` + `javadoc:jar` |
| Offline CI fails resolving external links | External Javadoc links unreachable | Check `links/offlineLinks` and logs; minimize network reliance |
| Remote repo missing classifier artifact | Deploy policy/config did not publish attached artifact | Inspect staging repository, version, classifier |

### 18.1. Ordered Debugging Workflow

1. Identify the project, module, and exact command (`package`, `install`, `deploy`, or direct goal).
2. Inspect the effective POM for execution `attach-javadocs`, phase, and goal `jar`.
3. Check Maven logs to confirm `maven-javadoc-plugin:jar` ran.
4. Verify JDK/Javadoc tool, encoding, and comment/source errors.
5. Inspect `target/*-javadoc.jar` with `jar tf`.
6. Verify `attach=true` and the right artifact classifier.
7. After `install`/`deploy`, inspect local/remote repositories under exact coordinates.
8. Verify HTML content matches the API version and contains no secrets.

Helpful commands:

~~~bash
mvn help:effective-pom
mvn help:effective-pom -Dverbose
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-javadoc-plugin:3.12.0 -Dgoal=jar -Ddetail=true
~~~

`help:describe` prints parameters and defaults for the exact goal/plugin version; if the Help Plugin needs to download from a repository and fails on network/resolution, that error does not prove Javadoc Plugin is misconfigured.

---

## 19. Pre-Release Library Checklist

- [ ] Every significant public API has Javadoc describing behavior, parameters, return value, and exceptions.
- [ ] No broken `{@link}` or invalid HTML comments causing doclint failures.
- [ ] `package-info.java` documents public packages where appropriate.
- [ ] UTF-8 used consistently so Vietnamese text renders cleanly.
- [ ] Compatible Maven/JDK version with `javadoc` tool available.
- [ ] Maven Javadoc Plugin version is pinned and traceable.
- [ ] `javadoc:jar` goal is bound to `package` in modules publishing docs.
- [ ] Conventional `classifier=javadoc`, `attach=true`.
- [ ] Binary JAR contains classes and Javadoc JAR contains HTML, with no role confusion.
- [ ] Test/compile/package PASS, and Javadoc generation reports zero errors.
- [ ] `jar tf` shows `index.html` and key API class pages.
- [ ] `mvn install` or release staging has the attached Javadoc artifact under matching coordinates/version.
- [ ] Sources JAR configured separately if required by release policy.
- [ ] Verified in multi-module builds not to attach empty or duplicate docs.
- [ ] No secrets, sensitive data, or restricted internal links.
- [ ] CI validates real outcomes rather than relying only on a generic `BUILD SUCCESS` line.

**Conclusion:** The Maven Javadoc Plugin uses the **`javadoc:jar`** goal to generate Javadoc HTML, packages it into **`-javadoc.jar`**, and with `attach=true` attaches that file to the project as an artifact with **classifier `javadoc`**. To make this happen automatically in a single Maven `package`/`install`/`deploy` run, **bind the `jar` execution to the `package` phase**. This is the standard way to publish API docs consistently alongside the binary JAR, rather than embedding HTML inside the binary artifact.

## 20. Official Apache Maven and JDK Documentation

- [Apache Maven Javadoc Plugin — Introduction](https://maven.apache.org/plugins/maven-javadoc-plugin/): plugin purpose, primary goals, HTML and archives.
- [Apache Maven Javadoc Plugin — Usage](https://maven.apache.org/plugins/maven-javadoc-plugin/usage.html): examples of declaring the plugin in build/reporting and invoking `javadoc:javadoc`, `javadoc:jar`.
- [Apache Maven Javadoc Plugin 3.12.0 — javadoc:jar](https://maven.apache.org/plugins/maven-javadoc-plugin/jar-mojo.html): default phase `package`, classifier `javadoc`, attach default, release/encoding/doclint/visibility, and parameters.
- [Apache Maven Javadoc Plugin — FAQ](https://maven.apache.org/plugins/maven-javadoc-plugin/faq.html): deploying Javadoc artifacts, links, and encoding.
- [Apache Maven Javadoc Plugin — Aggregating Javadocs](https://maven.apache.org/plugins/maven-javadoc-plugin/examples/aggregate.html): multi-module Javadoc.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): roles of `package`/`install`/`deploy`.
- [Apache Maven — Guide to Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): configuring plugins/executions and `pluginManagement`.
- [Java 17 Documentation — Documentation Comment Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/javadoc/doc-comment-spec.html): Javadoc syntax, block/inline tags, and semantics.
- [Java 17 Javadoc Tool Documentation](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javadoc.html): JDK `javadoc` tool options, access visibility, doclint, and linking.