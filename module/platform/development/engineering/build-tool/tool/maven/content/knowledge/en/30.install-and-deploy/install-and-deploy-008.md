# POM Metadata and Transitive Dependencies of Published Libraries in Maven

## 1. Why doesn't a library user only need the JAR file?

Suppose there are three Java components:

~~~text
consumer-app
    |
    | declares only direct dependency
    v
greeting-library:1.0.0
    |
    | dependency in the library's POM
    v
core-text:1.0.0
~~~

`greeting-library` calls a class in `core-text`. When a user adds just **one dependency** on `greeting-library`, Maven can automatically download `core-text` via **transitive dependencies**.

That only works properly when the repository supplies not just the binary JAR, but also the **POM describing the library and its dependency relationships**, and every referenced POM/artifact is resolvable.

If you simply copy a `greeting-library-1.0.0.jar` file to a machine and run it, the JVM does not automatically read Maven dependencies; if `core-text` is absent from the runtime classpath, library code can throw `NoClassDefFoundError`. If you deploy the JAR alongside an **empty POM containing only GAV**, consumer Maven also has no idea the library requires `core-text`.

**Main idea:** when publishing a Maven library, the POM is not “a build file solely for the author.” It is the **artifact descriptor** that downstream builds use to learn identity, origin, dependencies, scopes, optional flags, and related rules.

This lesson focuses on **Install and Deploy**: what POM contents must be right before installing/publishing a library, what a Maven consumer actually inherits through the dependency graph, and how to verify it with three independently run Java 17 Maven projects.

## 2. Distinguishing JAR artifact, POM, and `maven-metadata.xml`

Three file types have distinct functions:

| File | Role | What does a Maven consumer need it for? |
| --- | --- | --- |
| `greeting-library-1.0.0.jar` | Java bytecode/resources of the library. | Compiling/running the library's classes. |
| `greeting-library-1.0.0.pom` | Project Object Model published with the library. | Building the library's effective model; reading dependencies, scopes, exclusions, parent. |
| `maven-metadata.xml` | Metadata at group/artifact/version levels in a Maven repository. | Assisting version discovery, SNAPSHOT resolution, or related workflows. |

With standard repository layout and GAV `org.example.library:greeting-library:1.0.0`:

~~~text
org/example/library/greeting-library/
├── maven-metadata.xml                  # may exist at artifact level
└── 1.0.0/
    ├── greeting-library-1.0.0.jar
    ├── greeting-library-1.0.0.pom
    └── ... checksums/signatures if enforced by repository ...
~~~

**POM artifact ≠ `maven-metadata.xml`.** The `core-text` dependency is declared in `greeting-library-1.0.0.pom`, not in `maven-metadata.xml`. Snapshot builds may use metadata to map the base version `1.0.1-SNAPSHOT` to timestamped files, yet dependency contents still come from the corresponding POM.

A filename is not proof of valid metadata. Renaming a JAR file to `greeting-library-1.0.0.jar` does not tell Maven its POM or dependencies.

## 3. What layers of information does POM metadata contain?

A published POM should be examined across at least three layers:

**(1) Coordinates and packaging.** `modelVersion`, `groupId`, `artifactId`, `version`, `packaging`. This is the artifact identity that Maven consumers declare.

**(2) Metadata for humans and the ecosystem.** `name`, `description`, `url`, `licenses`, `developers`, `scm`, and optionally `organization`, `issueManagement`, `ciManagement`. This helps users identify authors, licensing, source code, and contact/maintenance info. Public repositories like Maven Central have specific requirements for these fields.

**(3) Descriptions for Maven to resolve the build graph.** `dependencies`, `dependencyManagement`, `parent`, `properties`, and information affecting the effective POM. This layer enables a consumer to download the right transitive libraries.

Example of a **properly placed dependency snippet** in the library's POM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.library</groupId>
        <artifactId>core-text</artifactId>
        <version>1.0.0</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
~~~

When an app declares `greeting-library` with `compile` scope, Maven can bring `core-text` into the app's dependency graph according to transitivity rules.

Conversely, adding `core-text` only to the library's `<dependencyManagement>` **does not create a dependency**. `dependencyManagement` manages versions/scopes for dependencies actually used in the model; it does not replace `<dependencies>`.

## 4. What does “library published” mean to a Maven consumer?

Normal flow:

~~~text
AUTHOR                                  CONSUMER
src/main/java + pom.xml               consumer/pom.xml
             |                              |
       mvn package                            |
             |                              |
       library.jar + POM                      |
             |                              |
        mvn install/deploy                    |
             |                              |
        Maven repository --------------------+
             |                              |
             +--> library-1.0.0.pom --- read dependencies
             +--> library-1.0.0.jar --- compile/run
             +--> core-text-1.0.0.pom - read next dependency
             +--> core-text-1.0.0.jar - add to classpath
~~~

`install` installs the artifact/POM into the build machine's **local repository**; `deploy` sends them to a **remote Maven repository** per authorized configuration. `package` normally creates the JAR in `target`, yet does not substitute for installing or publishing metadata so an independent consumer can resolve it.

If a library has been deployed to a remote repository yet its POM points to a dependency artifact absent from any repository the consumer can access, transitive resolution still fails.

The phrase “automatically downloads transitive dependencies” always assumes **the dependencies are accurately described and resolvable**.

## 5. Hands-on example: three independent projects, no shared reactor

To prove the POM is actually installed and read by the consumer, we deliberately **do not** use an aggregator combining all three into one reactor. Each project has its own POM:

~~~text
published-library-demo/
├── core-text/
│   ├── pom.xml
│   └── src/main/java/org/example/core/TextNormalizer.java
├── greeting-library/
│   ├── pom.xml
│   └── src/main/java/org/example/greeting/GreetingService.java
└── consumer-app/
    ├── pom.xml
    └── src/main/java/org/example/consumer/Main.java
~~~

The three projects are **sibling directories**, each built from its own POM, in order:

1. Build and `install` `core-text:1.0.0` into the local Maven repository.
2. Build and `install` `greeting-library:1.0.0`; its POM declares `core-text:1.0.0` as a dependency.
3. Build `consumer-app` with **one direct dependency `greeting-library:1.0.0`**, without declaring `core-text` directly.
4. Run `dependency:tree` and `copy-dependencies` to see both JARs appear in the runtime classpath.
5. Run Java 17; exact stdout can be derived directly from the three source files.

Environment: **JDK 17+**, **Maven 3.9.x**, with access to download Maven plugins from an appropriate repository (or plugins already cached). Plugin versions in the example are pinned. This is a **local install experiment**; no files are uploaded to Maven Central or an organizational repo.

## 6. Complete POM of `core-text`: the lower-layer library

Create `core-text/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.library</groupId>
    <artifactId>core-text</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Core Text Example</name>
    <description>Utilities for normalizing text with Java 17.</description>
    <url>https://example.org/core-text/</url>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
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
~~~

`core-text` has coordinates `org.example.library:core-text:1.0.0` and no external project dependencies. The `example.org` URL is sample data, **not pointing to a real published library's website**.

This POM is sufficient for **local install testing**. To push a real artifact to Maven Central, you must prepare additional license/developer/SCM metadata, sources/Javadoc, signatures, namespace requirements, and the appropriate publishing workflow. **Never publish sample values like `org.example.library` or `example.org` as if domain/namespace ownership were verified.**

## 7. Java code of `core-text`

Create `core-text/src/main/java/org/example/core/TextNormalizer.java`:

~~~java
package org.example.core;

import java.util.Locale;

public final class TextNormalizer {
    private TextNormalizer() {
    }

    public static String normalize(String input) {
        return input.strip().toUpperCase(Locale.ROOT);
    }
}
~~~

This class uses only the JDK. `strip()` removes leading/trailing Unicode whitespace; `toUpperCase(Locale.ROOT)` uppercases independently of the machine's default locale. For example:

~~~text
TextNormalizer.normalize(" Maven ") -> "MAVEN"
~~~

The demo API assumes `input` is non-null. If null, calling `strip()` throws `NullPointerException`; null handling is unrelated to dependency metadata, so no synthetic policy is added.

The Java file sits at the exact package path `org/example/core`. `mvn package` creates `core-text-1.0.0.jar` with this class, **yet that alone does not create a POM artifact in a remote repository**; you must run `install`/`deploy` per the lifecycle.

## 8. Complete POM of `greeting-library`: the decisive metadata section

Create `greeting-library/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.library</groupId>
    <artifactId>greeting-library</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Greeting Library Example</name>
    <description>Java 17 greeting API built on core-text.</description>
    <url>https://example.org/greeting-library/</url>

    <licenses>
        <license>
            <name>Apache License, Version 2.0</name>
            <url>https://www.apache.org/licenses/LICENSE-2.0.txt</url>
            <distribution>repo</distribution>
        </license>
    </licenses>

    <developers>
        <developer>
            <id>example-maintainer</id>
            <name>Example Maintainer</name>
        </developer>
    </developers>

    <scm>
        <connection>scm:git:https://example.org/greeting-library.git</connection>
        <url>https://example.org/greeting-library/source</url>
        <tag>HEAD</tag>
    </scm>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.example.library</groupId>
            <artifactId>core-text</artifactId>
            <version>1.0.0</version>
            <scope>compile</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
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
~~~

**All of the XML above is a complete POM for the local example**, containing no `<parent>` and needing no aggregator. The `licenses/developers/scm` metadata illustrates fields commonly important when publishing, yet **authors of real libraries must substitute accurate legal/contact/source repository details**. Illustrative `example.org`/developer values are unsuitable for submitting a production release to Maven Central.

**The key section is `<dependencies>`:**

~~~xml
<dependencies>
    <dependency>
        <groupId>org.example.library</groupId>
        <artifactId>core-text</artifactId>
        <version>1.0.0</version>
        <scope>compile</scope>
    </dependency>
</dependencies>
~~~

This is an **actual dependency**, not mere version management. Maven records this relationship in the `install`ed/`deploy`ed POM artifact of `greeting-library`. Consumer Maven reads this relationship to resolve `core-text` transitively.

Do not equate source-level imports with Maven dependency discovery: Maven does not scan JAR bytecode to reliably infer `core-text`; **POM metadata** is the source used to build the graph.

## 9. Java code of `greeting-library`

Create `greeting-library/src/main/java/org/example/greeting/GreetingService.java`:

~~~java
package org.example.greeting;

import org.example.core.TextNormalizer;

public final class GreetingService {
    private GreetingService() {
    }

    public static String greet(String name) {
        return "Hello, " + TextNormalizer.normalize(name) + "!";
    }
}
~~~

`GreetingService` **actually calls a class from `core-text`**, rather than having a dependency “for show.” When compiling `greeting-library`, Maven needs `core-text:1.0.0` on the compile classpath.

With argument `" Maven "`, `TextNormalizer.normalize` returns `"MAVEN"`, and `GreetingService.greet` returns:

~~~text
Hello, MAVEN!
~~~

This class compiles once `core-text` has been installed/deployed with the right GAV. Runtime consumers also need the `core-text` JAR. If a user copies `greeting-library` JAR alone while omitting the `core-text` JAR, the failure may appear **when the method calling `TextNormalizer` executes**, not necessarily when the consumer class is first loaded.

## 10. Complete POM of `consumer-app`: only one direct dependency

Create `consumer-app/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.consumer</groupId>
    <artifactId>consumer-app</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <name>Consumer App Example</name>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.example.library</groupId>
            <artifactId>greeting-library</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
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
~~~

**Intentionally omit declaring `core-text` in the consumer.** Maven obtains this dependency **transitively from `greeting-library`'s POM**. That does not violate the rule of “declaring libraries used directly in source code”: the consumer code in section 11 **only imports `GreetingService`**, not `TextNormalizer`.

`scope` on the `greeting-library` dependency is omitted so it defaults to `compile`. If the consumer directly uses a `core-text` type in its own source code, declaring `core-text` directly is the better choice even when it arrives transitively, because it keeps the consumer's contract explicit and stable if `greeting-library` changes implementation dependencies.

## 11. Java code of `consumer-app` and expected result

Create `consumer-app/src/main/java/org/example/consumer/Main.java`:

~~~java
package org.example.consumer;

import org.example.greeting.GreetingService;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(GreetingService.greet(" Maven "));
    }
}
~~~

The program has no `import org.example.core.TextNormalizer`. Maven compiles against `greeting-library`, and when calling `GreetingService.greet` at runtime, the JVM will require class `TextNormalizer`.

**Exact stdout of the application when both dependency JARs are present:**

~~~text
Hello, MAVEN!
~~~

To ensure output is easily verifiable on every terminal, the example uses an ASCII string, avoiding console encoding differences in some Windows environments when displaying Vietnamese characters.

## 12. Building and installing in order without a root aggregator

From `published-library-demo/` (parent directory of the three subfolders), run each command as **a separate Maven invocation**:

~~~bash
mvn -B -ntp -f core-text/pom.xml clean install
mvn -B -ntp -f greeting-library/pom.xml clean install
mvn -B -ntp -f consumer-app/pom.xml clean package
~~~

Explanation:

1. The first command compiles, packages, and installs `core-text` into the local repository along with its POM.
2. The second resolves `core-text` from the local repository, compiles `greeting-library`, and installs its own JAR + POM.
3. The third builds `consumer-app`; Maven locates `greeting-library:1.0.0` and reads its installed POM, resolving `core-text:1.0.0` as well.

Packaging `consumer-app` into a JAR is not strictly necessary for an API; the goal is to demonstrate consumer dependency resolution. Since the example has no test sources, `clean install` runs the appropriate lifecycle without demo unit tests.

If the second command runs **before** `core-text` in a clean local repository, Maven will fail to resolve `core-text`. This is expected behavior, not “Maven transitive dependencies are broken.”

**Important:** `mvn -f greeting-library/pom.xml install` installs the library into the **local repository**, not automatically to Maven Central. Consumers running on another machine need artifacts/POMs deployed to a remote repository that machine can access.

## 13. Inspecting `dependency:tree` from the consumer

In `published-library-demo/consumer-app/`:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

The result will have an equivalent structure (omitting log/banner lines):

~~~text
org.example.consumer:consumer-app:jar:1.0.0
\- org.example.library:greeting-library:jar:1.0.0:compile
   \- org.example.library:core-text:jar:1.0.0:compile
~~~

In the Maven tree depiction above, `\-` is just text formatting for hierarchy; actual Maven output may use `+-` and `\-` depending on branch position.

The verification point is not indentation style, but that:

- `greeting-library` appears as a **direct dependency** of the consumer.
- `core-text` appears **one level deeper** beneath `greeting-library`.
- Both have version `1.0.0` and effective scope `compile` in this setup.
- Consumer POM **does not** directly declare `core-text`.

You can inspect the dependency graph with a single command from the parent directory using `-f`:

~~~bash
mvn -B -ntp -f consumer-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Both ways of reading the same POM may log different paths, yet the GAV dependency graph is identical.

## 14. Running Java with transitive runtime dependencies

In `consumer-app/`, after building:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies -DincludeScope=runtime
~~~

Maven Dependency Plugin copies project dependencies whose effective scope fits the **runtime classpath**—including direct compile `greeting-library` and transitive compile `core-text`—into the default output directory `target/dependency/`:

~~~text
consumer-app/
├── target/classes/org/example/consumer/Main.class
└── target/dependency/
    ├── greeting-library-1.0.0.jar
    └── core-text-1.0.0.jar
~~~

Next, on **Linux/macOS** run:

~~~bash
java -cp "target/classes:target/dependency/*" org.example.consumer.Main
~~~

On **Windows PowerShell/CMD**, use `;` as the classpath separator:

~~~powershell
java -cp "target\classes;target\dependency\*" org.example.consumer.Main
~~~

**Exact stdout of the Java command alone:**

~~~text
Hello, MAVEN!
~~~

`target/dependency/*` is the Java launcher's wildcard classpath syntax: putting all JARs inside that directory on the classpath. The `*` is quoted so the shell does not expand it unintentionally; the JVM/launcher handles classpath wildcards. It **does not mean** Maven packaged an uber-JAR.

If you run only:

~~~bash
java -cp "target/classes" org.example.consumer.Main
~~~

the consumer cannot find `GreetingService`. If you add only `greeting-library-1.0.0.jar` without `core-text`, the call to `TextNormalizer` fails with a missing class. Having a transitive dependency in Maven **does not** make a manual `java -cp` command load JARs unless you supply an appropriate runtime classpath.

## 15. Installing to the local repository: which POM is actually saved?

After `mvn install` of the libraries, the default local repository layout typically looks like:

~~~text
~/.m2/repository/
└── org/example/library/
    ├── core-text/1.0.0/
    │   ├── core-text-1.0.0.jar
    │   └── core-text-1.0.0.pom
    └── greeting-library/1.0.0/
        ├── greeting-library-1.0.0.jar
        └── greeting-library-1.0.0.pom
~~~

The local repository can be changed via `settings.xml` or `-Dmaven.repo.local=...`; thus `~/.m2/repository` is only the common default. Other metadata/sidecar files may exist, though listing them all is unnecessary to understand the mechanism.

Reading:

~~~text
.../org/example/library/greeting-library/1.0.0/greeting-library-1.0.0.pom
~~~

normally shows a **POM artifact** preserving the dependency on `core-text`, rather than a POM with only GAV. Consumer Maven uses that descriptor to compute the transitive graph.

**Do not manually edit the POM file in the local repository** and claim the workflow is fixed. That only hides bugs in the source POM, does not change any remotely deployed version, and causes builds on your machine to diverge from teammates'. Fix the source `greeting-library/pom.xml` and publish an appropriate version.

## 16. What happens when publishing a “bare JAR” with a generic POM?

The Maven Install Plugin or Deploy Plugin has an option to generate a **generic/minimal POM** when you only have a third-party JAR and no original POM. A generic POM usually contains minimal fields:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.library</groupId>
    <artifactId>greeting-library</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>
</project>
~~~

The POM above **does not declare `core-text`**. If consumer Maven sees only this generic POM, it lacks the metadata to know what the library really needs. When a consumer compiles a class calling only `GreetingService`, the build may **appear to succeed**, yet at runtime a Java command missing `core-text` can throw `NoClassDefFoundError`.

**Distinguish two use cases:**

- **Installing a third-party JAR without a POM:** a generic POM is a limited workaround acceptable for an isolated artifact whose dependencies are managed externally.
- **Publishing your own Maven library:** publish the **real** POM with accurate dependencies/scopes/optional/exclusions and metadata. Never use a generic POM just to “avoid writing XML.”

Tools such as `install:install-file`/`deploy:deploy-file` provide a `pomFile` parameter to supply a real POM when needed manually; normally for Maven projects, **prefer `mvn install`/`mvn deploy` from the source POM**.

Do not run `install-file` onto an already-installed GAV and silently overwrite a POM with dependencies with a generic POM. That corrupts the graph in your local repository, is hard to debug, and does not reflect a valid release process.

## 17. How does Maven read transitive dependencies?

For a dependency graph:

~~~text
A (consumer)
  -> B (greeting-library)
       -> C (core-text)
~~~

Maven reads B's POM and finds dependency C; it continues reading C's POM to compute the graph (which can be many levels deep). Maven does not conceptually limit resolution to “just two levels,” though dependency cycles or conflicts can cause errors.

In our example:

- A declares B with effective scope `compile`.
- B declares C with `scope=compile`.
- A receives C transitively, typically with effective scope `compile`.

This is driven by **POM dependency metadata**, not by A sharing a Git repository with B/C or Maven scanning bytecode.

Several mechanisms restrict or transform the graph: **scope**, **optional**, **exclusions**, **dependency mediation** (version selection on conflicts), and the consumer's **`dependencyManagement`**. Hence “B depends on C” does not mean **every consumer** always gets C on **every classpath**.

## 18. How do scopes affect transitive dependencies?

Under the Maven Dependency Mechanism, direct dependency scope and transitive dependency scope interact to determine the final classpath:

| Scope of C in B's POM | B is a `compile` dependency of A | Typical result in A |
| --- | --- | --- |
| `compile` (or omitted) | A → B `compile` | C is included in A with effective scope `compile`. |
| `runtime` | A → B `compile` | C is included in A with effective scope `runtime`, not on A's compile classpath. |
| `provided` | A → B `compile` | C is not propagated transitively to A per the Maven matrix. |
| `test` | A → B `compile` | C is not propagated transitively to A. |
| `system` | A → B `compile` | Unsuitable for publishing portable libraries; `systemPath` is tied to the build machine. |
| `import` | Valid only on `pom`-type dependencies in `dependencyManagement`. | Not a runtime dependency scope; used to import BOM management. |

Key scopes:

- **compile**: default; used at compile/test/runtime and propagated to downstream consumers as appropriate.
- **runtime**: not needed to compile the declaring module, yet needed when the application runs; propagates transitively with runtime semantics.
- **provided**: needed to compile/test the declaring module, expected to be supplied by the environment/container at runtime; should not be expected to flow transitively to consumers.
- **test**: only for test compile/runtime of the declaring module; never propagated as a production dependency to consumers.
- **system**: uses a specified local path instead of downloading from a repository; poorly portable and unsuitable for public libraries.
- **import**: only for BOMs inside `<dependencyManagement>` with type `pom`.

**Do not put a dependency needed by `GreetingService.greet` into `test` or `provided` scope** and expect consumers to get `core-text` on their runtime classpath. In the demo, `core-text` is declared `compile` because the library's implementation actually uses it at runtime.

## 19. API dependencies vs. implementation dependencies: choosing scopes intentionally

A library can use a dependency in two ways:

**Used purely internally in the implementation.** `GreetingService.greet(String)` returns `String`, while the code inside calls `TextNormalizer`. The consumer never imports `core-text` in its own source code, yet the library's runtime still needs the `core-text` JAR. In standard Maven, a `compile` dependency remains transitively present when the consumer declares `greeting-library`.

**Exposing a dependency's type in the public API.** **Illustrative snippet**, not part of runnable sources:

~~~java
package org.example.greeting;

import org.example.core.TextNormalizer;

public final class GreetingApi {
    private GreetingApi() {
    }

    public static TextNormalizer normalizerTypeExample() {
        throw new UnsupportedOperationException("Only an API-shape illustration");
    }
}
~~~

The snippet above only illustrates a **public type depending on another library**, not meaningful business API design; in real code, use a usable public type. When public method parameters, return types, annotations, or generics reference types from a dependency, the consumer compiler may require those types on the compile classpath. Misconfigured `provided`/`optional`/`exclusions` can break downstream compilation.

Principle: **a dependency that a library requires directly should be declared directly**, rather than hoping an intermediate library happens to pull it in. Similarly, a consumer directly importing `TextNormalizer` in its own source should add `core-text` to the consumer POM even if it currently arrives transitively; this keeps the consumer from implicitly relying on `greeting-library`'s implementation details.

## 20. Optional dependencies: letting the library avoid forcing every consumer to download a feature

Suppose a library supports an optional secondary feature (such as a database adapter). It can declare:

~~~xml
<dependency>
    <groupId>org.example.addons</groupId>
    <artifactId>database-adapter</artifactId>
    <version>2.0.0</version>
    <optional>true</optional>
</dependency>
~~~

This is a **hypothetical POM fragment**, not part of the runnable demo, and artifact `org.example.addons` is not published in this lesson. `optional=true` means the dependency serves the library's build/feature yet **is not transitively pulled into consumers by default**. When a consumer wants that feature, the consumer declares `database-adapter` directly at the needed version.

Avoid marking a **mandatory** dependency for core execution paths as optional. Changing `core-text` to optional when `GreetingService.greet` always needs `TextNormalizer` causes consumers using the basic feature to hit `NoClassDefFoundError` unless they declare `core-text` separately. That creates an awkward and error-prone POM contract.

When a library has several large optional features, splitting them into separate module artifacts is often easier to manage than piling many optional dependencies into one JAR.

## 21. Exclusions: consumer actively dropping a dependency branch

A user may want to exclude a specific transitive dependency due to a conflict, vulnerability, or desire to swap implementations. In the consumer POM, place the exclusion on **the dependency edge that introduces the path into the graph**:

~~~xml
<dependency>
    <groupId>org.example.library</groupId>
    <artifactId>greeting-library</artifactId>
    <version>1.0.0</version>
    <exclusions>
        <exclusion>
            <groupId>org.example.library</groupId>
            <artifactId>core-text</artifactId>
        </exclusion>
    </exclusions>
</dependency>
~~~

This is a **snippet illustrating the effect of exclusions**, not to be applied to the demo's runnable POM. With `GreetingService` directly calling `TextNormalizer`, excluding it leaves runtime **missing `core-text`** unless a suitable replacement artifact is supplied.

An exclusion attaches to the **A → B relationship edge**, not as a global ban across all paths that might pull C into the graph. If C enters via another dependency, it can still appear. To ensure an artifact group never enters the classpath, use Maven Enforcer Plugin with a banned dependencies policy and audit all paths.

**Do not exclude indiscriminately just to shorten the dependency tree.** First confirm the artifact is unneeded or incompatible, then run real tests.

## 22. Conflicting versions: dependency mediation

Suppose an app has the graph:

~~~text
consumer
├── greeting-library:1.0.0
│   └── logging-api:1.2.0
└── other-library:1.0.0
    └── logging-api:2.0.0
~~~

This is a **theoretical example with artifacts absent from the runnable demo**. Maven 3 normally applies the **nearest definition** rule when the same artifact appears at multiple versions: the path closer to the consumer wins. At equal depth, declaration order can decide the selected version when no other management rules apply.

When version matters, the consumer can:

- Declare a direct dependency on `logging-api:2.0.0` to explicitly choose the version.
- Use `dependencyManagement` in the consumer/parent to govern transitive versions.
- Use Maven Enforcer rules such as `dependencyConvergence` or `requireUpperBoundDeps` per release policy to catch graph conflicts.
- Run `dependency:tree` and tests to verify binary/API compatibility, because **picking one version** does not guarantee all dependencies using it are compatible.

**Specifically:** `dependencyManagement` in the **consumer's effective POM** can influence the chosen transitive version and takes precedence differently from nearest mediation. `dependencyManagement` does not govern Maven build plugin dependencies the same way it governs project dependencies.

A consumer that builds today can break after a library publishes an update with new dependency versions; therefore, published libraries must track compatibility and semver/release notes.

## 23. `dependencyManagement` and BOMs do not create dependencies

A `dependencyManagement` fragment in the consumer:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.library</groupId>
            <artifactId>core-text</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This block **only sets a version rule** if `core-text` appears in the graph. It does not automatically supply `core-text` to the consumer compiler/runtime if no actual dependency brings it in.

**BOM import** is another case:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.example.platform</groupId>
            <artifactId>library-bom</artifactId>
            <version>1.0.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is an **illustrative fragment**, not a BOM published in the demo. It imports the BOM's dependency management entries into the consumer model; it does **not** automatically add those libraries as dependencies.

A BOM POM is a separate artifact from a library JAR, typically using `pom` packaging. Maven consumers must be able to resolve that BOM if the consumer's POM or parent imports it.

**Do not use a BOM instead of a library's dependency metadata**: `greeting-library` still must declare that its code actually depends on `core-text`, even if a platform BOM manages the version.

## 24. A parent POM can complicate metadata publication

Example of a library published under a parent:

~~~xml
<parent>
    <groupId>org.example.build</groupId>
    <artifactId>company-build-parent</artifactId>
    <version>3.1.0</version>
    <relativePath>../parent/pom.xml</relativePath>
</parent>

<artifactId>greeting-library</artifactId>
~~~

This is a **child POM fragment**, not part of the runnable demo (which intentionally omits a parent). When consumer Maven reads `greeting-library`'s published POM, it may need to resolve parent `org.example.build:company-build-parent:3.1.0` to build the **effective model** and determine inherited metadata/`dependencyManagement`.

`relativePath` on the author's machine does not help consumers outside the source tree if the parent POM is absent from accessible repositories. If the parent lives only on a laptop, a local build on the author's machine may pass while users report `Non-resolvable parent POM`.

A library with a parent must publish so that:

1. The parent POM at the **exact GAV/version** is resolvable in the target repository or an appropriate repository.
2. The published child POM has an accurate parent reference.
3. `dependencyManagement`/properties from the parent actually yield the required versions.
4. Consumers are tested in an environment lacking the parent's source.
5. If using a private shared parent, consider public compatibility and access permissions when publishing a public library.

The standalone library in this lesson has no parent, eliminating one source of error while learning transitive dependency resolution.

## 25. A POM published to a repository must be consumable, not only buildable in source

A source POM may use:

~~~xml
<version>${revision}${changelist}</version>
~~~

under **Maven 3 CI-friendly versions**, or a complex set of properties/BOMs/parents. The source reactor can build because local properties/parents exist, yet the **published POM** must be readable/resolvable properly by consumers outside the source tree.

For Maven 3 CI-friendly versions, Apache Maven recommends using the **Flatten Maven Plugin** (e.g., `resolveCiFriendliesOnly` mode) when appropriate so the published POM holds resolved versions. Flattening must be configured/tested carefully: **do not strip away dependencies needed for transitive resolution** while generating the published descriptor.

Regardless of plugin choice, verify the actual artifact in the repository:

- POM GAV matches the artifact/JAR.
- `dependencies` retains dependencies actually needed by consumers.
- `scope`, `optional`, and `exclusions` are accurate.
- Any still-referenced `parent`/BOM imports are resolvable.
- CI-friendly placeholders or dynamic properties are not published broken.
- Sources/Javadocs/signatures/licenses satisfy target repository policies.

**A JAR built cleanly alongside a published POM missing dependencies is a broken release with respect to metadata.**

## 26. Distinguishing library POMs from plugin and build dependency POMs

Maven maintains two distinct graphs that must be kept separate:

- **Project dependencies** under `<dependencies>` serve the application's compile/test/runtime.
- **Plugin dependencies** of Maven plugins serve the build process, not Java libraries automatically carried along to every consumer using your JAR.

Example build plugin snippet:

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
        </plugin>
    </plugins>
</build>
~~~

`maven-compiler-plugin` is used during compilation, yet **consumers do not need this plugin on their application runtime classpath** just because the library POM has build configuration. Maven uses separate plugin class realms.

Similarly, if the library uses test dependency `junit-jupiter` with `scope=test`, consumers should not automatically receive JUnit as a production transitive dependency just because the library's tests use it.

When analyzing “why did Maven download file X?”, distinguish **the resolver downloading a build plugin** from **the resolver downloading a project dependency**. Consumer `dependency:tree` focuses on project dependencies; debugging plugins requires checking effective POM/build logs and plugin dependency resolution separately.

## 27. Using `dependency:analyze` to avoid missing/extra direct declarations

Apache Maven Dependency Plugin supports the `analyze` goal:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:analyze
~~~

This goal analyzes class references in bytecode to detect cases such as:

- Source code directly using classes from a dependency that only enters **transitively** (*used undeclared*).
- A directly declared dependency that the program does not actually use per static analysis (*unused declared*).

However, bytecode-based analysis has limitations with reflection, `ServiceLoader`, annotation processors, DI frameworks, and dynamic loading. Never delete an important runtime dependency solely because `analyze` reports it unused. Cross-check POM semantics and behavior.

In the runnable demo, `consumer-app` only imports `GreetingService`, so a direct dependency on `greeting-library` suffices; `core-text` is a valid transitive runtime dependency. If the consumer adds an import for `TextNormalizer`, declare `core-text` directly in the consumer POM for clear dependency ownership.

## 28. Clean consumers and testing with an isolated local cache

If you build only on the author's machine, an existing `~/.m2/repository` full of cached artifacts can mask publication bugs. For example, if the author installed `core-text` locally yet forgot to deploy it remotely, their consumer passes while a real user on a clean machine fails to resolve the transitive dependency.

Reliable release test workflow:

1. Publish the library JAR + **accurate POM** and all required parent/BOM artifacts to an authorized staging/test repo.
2. Specify a **separate local repository** when checking the consumer to avoid accidentally using artifacts installed in the dev environment.
3. Use a consumer POM declaring only the library directly.
4. Run `dependency:tree`/`copy-dependencies`.
5. Run unit/runtime smoke tests against the downloaded JARs.
6. Verify the repository manager shows the exact POM, checksums, and release version.

Example parameter to isolate local cache:

~~~bash
mvn -B -ntp -Dmaven.repo.local=./isolated-m2 dependency:tree
~~~

This command is illustrative; it only succeeds if the consumer can reach repositories containing the artifact, parent, plugins, and dependencies. **Do not run this cache-isolation command in the local-install runnable demo in section 12 and conclude the library is broken**: locally installed artifacts exist only in the prior local repository, not in a fresh cache.

In CI, do not rely on artifacts sitting accidentally in a home directory; configure explicit repo/mirror settings and published versions.

## 29. `install` vs. `deploy` in a publishing workflow

| Command | Main result | Audience scope |
| --- | --- | --- |
| `mvn package` | Creates JAR in `target/`. | Workspace build. |
| `mvn install` | Places artifact/POM in local repository. | Maven projects sharing the same local repo on that machine. |
| `mvn deploy` | Deploys artifact/POM to remote repository per config. | Clients with permissions and config to resolve from the remote repo. |
| `install:install-file` | Installs an arbitrary artifact file, with provided or generic POM. | Local; must be careful with metadata. |
| `deploy:deploy-file` | Pushes an arbitrary artifact to remote; optional `pomFile`. | Remote; requires permission and accurate POM. |

For a Maven library with source/POM, normally prefer lifecycle `install`/`deploy` over `install-file`/`deploy-file`; Maven derives the POM descriptor from the real project. Plugins **do not automatically guarantee** licensing or POM content accuracy—the project owner is responsible for that.

**Do not run `mvn deploy` in the demo** without configuring `distributionManagement`, repository credentials, namespace, and authorization. Remote deploy is a publishing action with external side effects.

Illustrative remote repository configuration (not part of the runnable POM):

~~~xml
<distributionManagement>
    <repository>
        <id>release-repo</id>
        <url>https://repo.example.org/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>snapshot-repo</id>
        <url>https://repo.example.org/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
~~~

`example.org` is an illustrative domain, not real endpoints. In practice, credentials are normally managed in Maven `settings.xml` or CI secrets matching the `<id>`; **never put tokens/passwords directly in `pom.xml`**.

## 30. Release/SNAPSHOT and metadata consistency

For release `1.0.0`, a well-configured repository **disallows overwriting** the same GAV. If a published POM has wrong dependencies, do not silently edit `greeting-library-1.0.0.pom` in the release repo while keeping the JAR unchanged after consumers may have cached the old descriptor. The proper fix is normally to **publish a new version** and announce the metadata correction.

For `-SNAPSHOT`, remote repositories may store timestamped builds under the base version; the same `1.0.1-SNAPSHOT` can differ in bytes/POM across deploys. Version-level Maven metadata guides the resolver to pick a snapshot. This helps during development yet hurts consumer reproducibility if artifacts are not locked.

Before releasing:

- Ensure internal and external dependencies of the library use released versions per repository policy.
- Pin plugin/dependency versions when reproducibility is needed.
- Keep POM and JAR from **the same source commit / same release artifact set**.
- Verify parent/BOM and POM transitive dependency GAVs are all resolvable.
- Verify checksums/signatures/artifact provenance per repository rules.
- If a release candidate holds external mutable SNAPSHOT dependencies, assess risk and resolve per policy.

Maven Central has specific requirements for public releases (sources/Javadoc/signatures/metadata/namespace); **read the repository provider's latest requirements** before configuring a real pipeline.

## 31. Public publication metadata: fields real users need

A public library should provide complete descriptive metadata:

| Field | Why it matters |
| --- | --- |
| `name` | Friendly name for users searching/reviewing. |
| `description` | Explains functionality and scope/limits. |
| `url` | Accessible documentation/homepage link. |
| `licenses/license` | License matching actual distribution rights. |
| `developers/developer` | Maintainer contacts for bug reports/contributions. |
| `scm/connection`, `scm/url` | Source location, verifying corresponding versions/tags. |
| `groupId:artifactId:version` | Coordinates for consumers to declare. |
| `dependencies` | List needed for dependency resolution. |
| `parent` | Source of inherited metadata if any; must be resolvable. |
| `packaging` | Type of published artifact. |

Per Sonatype Central official documentation, public publishing may require **sources/Javadoc JARs, signatures, and POM details** under current policy. **The local example in this lesson is not a complete upload package for Central**, because it uses example coordinates/URLs and merely illustrates metadata fields.

**Separate two concepts:** nice `<name>` and `<description>` tags are not enough for Maven to download dependencies; and accurate `<dependencies>` alone are not enough for a public repo to accept publication if license/developers/SCM/signatures are missing.

## 32. Fat JARs, shaded JARs, and POM transitive dependencies

Some libraries package an **uber-JAR** (Shade/Assembly), embedding classes from third-party dependencies directly inside one JAR. This **does not automatically mean** the published POM must strip every dependency, or that consumer Maven stops using transitive resolution.

Scenarios:

1. **Normal library JAR:** dependencies remain separate JARs, and the POM declares them completely.
2. **Executable application uber-JAR:** usually intended for standalone execution; POM deployment for an app has a different purpose than a consumer library.
3. **Shaded library:** dependencies are relocated/embedded; you must configure published POM info, classifiers, and dependency-reduced POMs **strictly per plugin settings**, avoiding double inclusion or class conflicts.

**Never publish a JAR with embedded classes while mechanically leaving the same dependencies in the POM**, which causes consumers to get both embedded classes inside the JAR and separate dependency JARs outside it. Conversely, do not drop required dependencies from the POM just because some JARs were bundled.

In this lesson, **Shade/Assembly is not used**: the two JARs `core-text` and `greeting-library` remain separate artifacts, keeping the consumer graph transparent and illustrating transitive dependencies directly.

## 33. Troubleshooting: consumer downloads wrong or missing dependencies

| Symptom | Possible cause | Diagnostic direction |
| --- | --- | --- |
| `Could not find artifact greeting-library:1.0.0`. | Library only installed locally on author's machine, not deployed remotely, or wrong repo URL/permissions. | Check GAV, repository, and publication. |
| Consumer sees `greeting-library` yet misses `core-text` in tree. | Library POM lacks `dependencies`, `core-text` is `optional`/`test`/`provided`, or consumer excluded it. | Inspect **published POM** and `dependency:tree`. |
| `NoClassDefFoundError: TextNormalizer` when running Java manually. | Runtime classpath missing `core-text` JAR. | Use `copy-dependencies` and wildcard classpath; check effective scope. |
| Generic POM has only GAV. | Used `generatePom=true` instead of source POM with dependencies. | Publish real POM, new release version if needed. |
| `Non-resolvable parent POM`. | Published library POM references private/missing/wrong-version parent. | Publish parent with exact GAV or design consumable descriptor. |
| `Non-resolvable import POM`. | BOM in `dependencyManagement` not published or lacks repo access. | Check BOM GAV/repository credentials. |
| Consumer gets different `core-text` version than author. | Dependency mediation/management override or conflicts. | Check `dependency:tree`, effective POM, versions. |
| Added `dependencyManagement` yet library still lacks C. | Management creates no actual dependency. | Add `core-text` to library `<dependencies>`. |
| `provided` dependency does not reach consumer. | Scope is non-transitive per matrix. | Set scope per runtime contract or require container to provide it. |
| Enabling `optional=true` causes runtime missing C. | Consumer does not inherit optional dependencies. | Have consumer declare directly or revise API/library contract. |
| Exclusion did not remove C from whole graph. | C enters via another branch. | Inspect all paths in dependency tree and Enforcer rules. |
| Library builds on author's machine, fails on clean CI. | Local cache held missing parent/BOM/library. | Test against clean repo/staging and valid source artifacts. |
| CI consumer gets a different SNAPSHOT version. | Metadata/updatePolicy altered resolved build. | Pin releases or record snapshot timestamp/provenance. |
| JAR published without `-sources.jar`. | Maven Source Plugin/required publication not configured. | Add sources/javadoc packaging per policy. |
| Maven Central rejects upload. | Missing metadata, signatures, namespace, or file policies. | Check current Central/portal requirements. |
| `dependency:analyze` says unused yet runtime fails when removed. | Reflection/`ServiceLoader`/dynamic loading hidden from static analysis. | Review code and test runtime/feature paths. |
| Java JAR already compiled yet Maven plugins download more artifacts. | Confusing project dependencies with plugin dependencies. | Inspect plugin resolution logs separately. |

**Investigation order:** consumer POM → artifact GAV/remote availability → **published library POM** → parent/BOM availability → dependency scopes/optional/exclusions → mediation → runtime classpath → CI/cache/repository policy.

## 34. QA process before publishing a reusable library

**Step 1 — Verify binary.** Compile, unit tests, integration tests, Java target/JDK compatibility, public API surface.

**Step 2 — Verify source POM.** Accurate GAV, packaging, name/description/license/developers/SCM, direct dependencies, scopes, optional flags, and exclusions.

**Step 3 — Verify model.** Run `help:effective-pom` to inspect parent/BOM/properties resolution and inspect the library's dependency tree.

**Step 4 — Local test install.** `mvn clean install`, inspect JAR/POM in local repository. Do not use `install-file` generic POM when the source POM has real dependencies.

**Step 5 — Consumer smoke test.** A project outside the reactor declares only the library as a direct dependency; use `dependency:tree` and runtime tests to verify transitive deps. For public publication, test with an isolated local cache and remote staging.

**Step 6 — Verify remote repository.** POM, JAR, sources/javadoc/signatures/checksums, parent/BOM, and every transitive artifact are available under real access permissions.

**Step 7 — Finalize release.** Fix metadata issues before publishing; if the release is already immutable, use a new version per policy instead of silently overwriting the same GAV.

Sample verification commands:

~~~bash
mvn -B -ntp -f core-text/pom.xml clean install
mvn -B -ntp -f greeting-library/pom.xml clean install
mvn -B -ntp -f consumer-app/pom.xml clean package
mvn -B -ntp -f consumer-app/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

Afterward, from `consumer-app/`, run `copy-dependencies` and `java -cp` as in section 14. None of the commands in this checklist automatically publish remote artifacts.

## 35. Self-check questions

1. **Why is simply copying a JAR to a repository insufficient for a Maven library?**  
   Because consumers need the POM artifact for project metadata and transitive dependencies.

2. **Does `maven-metadata.xml` directly list `greeting-library`'s `core-text` dependencies?**  
   No; dependencies reside in the POM artifact.

3. **When a consumer declares `greeting-library`, does `core-text` appear automatically?**  
   Yes, if the library POM declares the dependency properly, scopes/optional/exclusions do not block it, and the artifact is resolvable.

4. **Does `dependencyManagement` in the library's POM automatically add `core-text` for consumers?**  
   No; an actual dependency entry is required.

5. **Does a `test`-scoped `core-text` in a library propagate to the app runtime?**  
   No; `test` scope is not a production transitive dependency.

6. **Does `optional=true` mean “Maven will always download the dependency at runtime”?**  
   No; consumers do not automatically pull optional dependencies from a library.

7. **Does an exclusion remove a GAV from every path in the graph?**  
   Not by default; exclusions attach to a specific dependency edge.

8. **When multiple versions appear transitively, how does Maven choose?**  
   Maven 3 uses nearest definition, with declaration order at equal depth; consumer management/direct declarations can override.

9. **If a library is published with a POM that has a parent, what does the consumer need?**  
   The parent POM at the exact version must be resolvable to construct the effective model.

10. **Why can `install:install-file -DgeneratePom=true` lose transitive dependencies?**  
    A generic POM normally contains only GAV/packaging without knowing real dependencies.

11. **Does `mvn install` create a remote artifact for teammates?**  
    No; `install` is for the local repository, while `deploy` is for remote publication.

12. **If a user declares only `greeting-library`, must they also include the `core-text` JAR when running Java manually?**  
    Yes if the library uses `core-text` at runtime; Maven resolution does not configure a user's handwritten `java -cp`.

13. **Why should a consumer declare a library directly if its source code actually imports types from it?**  
    To make dependency ownership explicit rather than relying accidentally on another library's transitive graph.

14. **Does `<plugin>maven-compiler-plugin</plugin>` in a published POM become a runtime dependency of the app?**  
    No; build plugins and project dependency classpaths are separate worlds.

15. **How can you verify the remote POM rather than the POM in the author's workspace?**  
    Inspect the published POM or test a consumer from staging/fresh local cache, checking tree and runtime.

16. **Can a release library with an external SNAPSHOT dependency lose reproducibility?**  
    Yes, if the mutable snapshot changes over time.

17. **Why should you never overwrite a release POM after publishing?**  
    Because clients may cache the old descriptor, causing the same GAV to yield different graphs; publishing a new version is safer.

18. **Do `name`/`description`/`license`/`SCM` fields replace dependency metadata?**  
    No; they are ecosystem and human-facing metadata, whereas `dependencies` governs the graph.

## 36. Quick checklist for library authors and consumers

- [ ] JAR's GAV, packaging, and version match the published POM.
- [ ] Library POM has `<dependencies>` matching actual code.
- [ ] Do not leave only a generic POM when the library has mandatory dependencies.
- [ ] `compile`/`runtime`/`provided`/`test` scopes reflect the classpath contract.
- [ ] Optional/exclusions are intentional decisions that do not break primary use cases.
- [ ] BOM/parent POMs are published or resolvable at exact versions.
- [ ] `name`/`description`/`url`/`licenses`/`developers`/`scm` metadata are accurate.
- [ ] External dependencies use versions resolvable from authorized repositories.
- [ ] Release artifacts are immutable; snapshot update policies are understood.
- [ ] Never use `systemPath` for libraries needing portable distribution.
- [ ] Consumers do not rely on the author's accidental local cache.
- [ ] Consumer tests exist **outside the reactor**, running `dependency:tree` and runtime smoke tests.
- [ ] Use `dependency:analyze` while double-checking reflection/runtime paths.
- [ ] Use Maven's deploy lifecycle or `deploy-file` with a real POM, without losing metadata.
- [ ] Include sources/Javadoc/signatures when required by the target repository.
- [ ] When Shade/uber-JAR is used, the published POM reflects the real artifact packaging.
- [ ] Never assume Maven build plugins are transitive dependencies of the library.
- [ ] Publish only after a consumer from a clean repository resolves the graph and runs cleanly.

## 37. Official references

- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, mediation, scopes, exclusions, optional, and management.
- [Apache Maven — Introduction to Optional and Excludes Dependencies](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies): semantics of optional and exclusions.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html): dependencies, metadata, parent, `dependencyManagement`, repository.
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html): POM model, effective inheritance, and project structure.
- [Apache Maven — Frequently Asked Questions About Project Metadata](https://maven.apache.org/project-faq.html): why metadata and dependencies in published POMs must be accurate.
- [Apache Maven — Maven Repositories](https://maven.apache.org/repositories/): repository layout and artifacts.
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html): distinguishing repository metadata from POM artifacts.
- [Apache Maven — Maven Install Plugin](https://maven.apache.org/plugins/maven-install-plugin/): `install`/`install-file` and local publication.
- [Apache Maven — Generating a Generic POM](https://maven.apache.org/components/plugins/maven-install-plugin/examples/generic-pom-generation.html): limitations of a minimal auto-generated POM.
- [Apache Maven — Maven Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/): deploy lifecycle, `deploy-file`, and remote artifacts.
- [Apache Maven — Disable the Generation of Generic POM](https://maven.apache.org/plugins/maven-deploy-plugin/examples/disabling-generic-pom.html): `generatePom` with `deploy-file`.
- [Apache Maven — Dependency Plugin, tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspecting the resolved graph.
- [Apache Maven — Dependency Plugin, copy-dependencies](https://maven.apache.org/plugins/maven-dependency-plugin/copy-dependencies-mojo.html): gathering runtime JARs for practical testing.
- [Apache Maven — Dependency Plugin, analyze](https://maven.apache.org/plugins/maven-dependency-plugin/analyze-mojo.html): warnings for used undeclared and unused declared dependencies.
- [Apache Maven — Maven CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html): published POMs when using revision/changelist.
- [Sonatype Central — Publishing Requirements](https://central.sonatype.org/publish/requirements/): public repository requirements for POM metadata/sources/Javadoc/signatures.

**Conclusion:** When publishing a Maven library, **the JAR supplies the executable code, while the POM supplies the dependency contract for consumers**. In the example, the consumer declares only `greeting-library`, yet Maven still resolves `core-text` thanks to `<dependencies>` in `greeting-library`'s installed/deployed POM. Verify the graph, scopes, optional/exclusions, parent/BOM, and actual published POM; **never let a generic POM or a JAR-only artifact drop transitive dependencies**. A trustworthy release requires consistent binary, POM, and referenced artifacts resolvable in a clean consumer environment.
