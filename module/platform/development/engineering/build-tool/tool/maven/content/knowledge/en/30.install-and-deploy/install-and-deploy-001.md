# `install`: Putting the Artifact and POM into the Local Repository

## 1. What will you be able to do after this lesson?

When building a Java library with Maven, the `mvn package` command typically creates a JAR in `target/`. However, **another** Maven project does not automatically know where that JAR is located. If you want the second project to declare the newly built library using Maven dependency coordinates, the library needs to appear in a repository that Maven Resolver can access.

The `install` phase addresses this local development need:

~~~bash
mvn clean install
~~~

For a project with `<packaging>jar</packaging>`, Maven normally compiles, tests, packages the JAR, and then installs **the main JAR and its corresponding POM** into the **local Maven repository**. Afterward, another project can use the `groupId:artifactId:version` coordinates in `pom.xml` so that Maven resolves the JAR, without manually specifying a path to `target/foo.jar`.

After this lesson, you will:

1. Understand what a local repository is and the distinct roles of the **artifact file** and **POM metadata**.
2. Distinguish `package`, `verify`, `install`, and `deploy` in the default lifecycle.
3. Know when the `maven-install-plugin:install` goal is invoked.
4. Accurately predict the artifact/POM path in the local repository from Maven coordinates.
5. Build a Java 17 library, run `mvn clean install`, and then **consume it in an independent Java 17 project**.
6. Know when `install:install-file` is needed for JARs created outside Maven.
7. Configure the local repository using Maven settings or `-Dmaven.repo.local`.
8. Understand the effects of `-N`, multi-module reactor, classifiers, SNAPSHOT, local cache, and CI.
9. Diagnose artifact not found errors, wrong versions, stale JARs, POMs missing dependencies, and unexpected repository locations.

The examples use **Java 17+**, compatible Maven 3.9.x, and Maven Install Plugin **3.1.4**. These versions are pinned for learning and reproducing behavior; this does not claim they are always the latest versions.

## 2. What is the local repository?

Maven uses a system of repositories to find POMs, artifacts, and plugin dependencies. There are three concepts to distinguish:

- **Local repository:** a repository on the machine (or runner filesystem/container) that Maven uses to store/cache downloaded artifacts as well as artifacts you `install`.
- **Remote repository:** a Maven repository accessible over the network or a supported transport, such as Maven Central, Nexus, or Artifactory.
- **Reactor artifacts:** artifacts from modules participating in **the same Maven reactor build**; one module can use another module's artifact without necessarily installing it first.

Under common configurations, the local repository is located at:

~~~text
~/.m2/repository
~~~

On Unix-like systems, `~` typically represents the home directory. On Windows, the default repository is usually located under:

~~~text
C:\Users\<username>\.m2\repository
~~~

These are **illustrative paths**. Maven settings or CLI options can change the local repository, so the actual path cannot be inferred solely from the operating system.

**The local repository is not `target/`.** `target/` belongs to a specific project build; the local repository is a shared storage area reused across multiple projects and invocations.

## 3. An artifact is not just a JAR file

A Maven dependency has identifying coordinates:

~~~text
groupId : artifactId : version
~~~

For example:

~~~text
dev.learning.local : message-core : 1.0.0
~~~

In the usual case:

- `groupId=dev.learning.local`: namespace.
- `artifactId=message-core`: artifact name.
- `version=1.0.0`: released/installed version.
- `packaging=jar` in the POM: Maven produces a JAR main artifact.
- `type=jar` when declaring a default dependency: indicates the type of artifact to resolve.
- `classifier`, when present, distinguishes secondary artifacts such as `sources`, `javadoc`, or `tests`.

When Maven installs a JAR artifact, there are usually at least two files with different roles:

~~~text
message-core-1.0.0.jar
message-core-1.0.0.pom
~~~

The **JAR** contains the library's Java classes/resources. The **POM** contains the Maven project model and dependency information needed for consumer projects to know how to resolve transitive dependencies according to Maven's mechanism.

Without a suitable POM, resolving a JAR does not mean Maven knows all the dependencies that the library requires at runtime.

## 4. Local repository layout by Maven coordinates

Maven converts dots in `groupId` into directories:

~~~text
groupId:    dev.learning.local
artifactId: message-core
version:    1.0.0
packaging:  jar
~~~

The corresponding default path is:

~~~text
~/.m2/repository/
└── dev/
    └── learning/
        └── local/
            └── message-core/
                └── 1.0.0/
                    ├── message-core-1.0.0.jar
                    └── message-core-1.0.0.pom
~~~

These are the **main** files you need to recognize. Maven may create additional repository metadata, tracking files, and cache markers depending on the resolver/version; do not assume the directory contains only two files.

Consequences:

1. Changing `groupId` changes the group path.
2. Changing `artifactId` changes the artifact directory and filename.
3. Changing `version` creates a different version path.
4. Two different sources with the same GAV are not treated by Maven as two artifacts distinguished by source commit; Maven looks at **coordinates**.
5. If a file is placed at a path outside the repository structure, Maven does not automatically treat it as a dependency with valid coordinates.

**Do not manually copy a JAR into `~/.m2/repository/...`** to replace `install`: doing so easily leaves mismatched POM/metadata. The Maven Install Plugin is the supported way to install artifacts.

## 5. Where does `install` sit in the Maven default lifecycle?

When you run:

~~~bash
mvn install
~~~

Maven runs the required preceding phases of the **default lifecycle**, not just the `install:install` goal alone.

A diagram of the key phases:

~~~text
validate
   |
compile
   |
test
   |
package
   |
verify
   |
install
   |
deploy
~~~

In practice, there are many intermediate phases such as `process-resources`, `test-compile`, `pre-integration-test`, `integration-test`, and `post-integration-test`. The diagram above is simplified to show the order.

| Command | Main result |
| --- | --- |
| `mvn compile` | Compiles sources into the output directory |
| `mvn test` | Runs configured unit tests |
| `mvn package` | Creates the JAR/WAR or artifact according to packaging |
| `mvn verify` | Runs checks up to the verify phase |
| `mvn install` | Runs preceding phases, then installs the artifact/POM into the local repository |
| `mvn deploy` | Runs the lifecycle up to deploy and includes uploading the artifact/POM to a **remote repository** if configured |

**`install` is not `deploy`.** Install is a local step; deploy is a step for sharing to a remote repository. Running `mvn install` does not automatically upload the JAR for teammates or to Maven Central.

### Why use `clean install`?

~~~bash
mvn -B -ntp clean install
~~~

`clean` belongs to the clean lifecycle and typically deletes outputs in `target/` before building. `install` belongs to the default lifecycle, performing build/testing/packaging steps and then installing into the repository. Combining the two lifecycles reduces the risk of installing a JAR built from stale classes/resources.

**Not every installation requires `clean`**; however, for learning, verifying a release candidate, or investigating stale output bugs, `clean install` is an easy-to-control choice.

## 6. Maven Install Plugin: the `install:install` goal

The Maven Install Plugin handles placing project artifacts into the local repository.

The full goal has the form:

~~~text
org.apache.maven.plugins:maven-install-plugin:3.1.4:install
~~~

For `jar` packaging, the default lifecycle normally binds this goal to the `install` phase. You only need:

~~~bash
mvn install
~~~

if the project/lifecycle is configured properly.

According to the official documentation, `install:install` installs:

- The project's **main artifact**, such as JAR/WAR/EAR, when the packaging has a corresponding artifact.
- The project's **POM**.
- **Attached artifacts** if other plugins created/attached them during the lifecycle, such as a source JAR or javadoc JAR.

You should not assume that every dependency JAR of the project will be **copied** into the same directory as the artifact you just installed. Resolved dependencies remain at their **own coordinates** in the repository.

### Important parameters

- `maven.install.skip`: if true, skips installation for the corresponding project.
- `installAtEnd`: can defer installation until the end of a multi-module build; if the build fails, avoids partial installs according to the plugin's supported mechanism. This feature is marked as experimental in the documentation.
- `allowIncompleteProjects`: allows certain project types without a main artifact; defaults to false in Plugin 3.1.4, so design packaging properly rather than enabling it indiscriminately.

**Caution:** In Maven Install Plugin 3.x, the legacy `createChecksum` option is no longer a supported way to ask the plugin to generate checksums. If integrity checks are needed, use checksum tools or dedicated release/provenance mechanisms.

## 7. Lab: two independent projects without a shared reactor

To clearly see the effect of the local repository, we **do not create a root aggregator POM**. There are two independent Maven projects placed side by side:

1. `message-core` is a Java 17 library.
2. `message-cli` is a Java 17 application depending on `message-core:1.0.0`.

If you build `message-cli` before the library is installed and the local/remote repositories do not yet contain that artifact, Maven cannot resolve the dependency.

If you install `message-core` and then build `message-cli`, Maven resolves it from the local repository without needing to declare a `systemPath` to the JAR file.

Structure:

~~~text
install-local-lab/
├── message-core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/learning/core/MessageService.java
│       └── test/java/dev/learning/core/MessageServiceTest.java
└── message-cli/
    ├── pom.xml
    └── src/
        ├── main/java/dev/learning/cli/Main.java
        └── test/java/dev/learning/cli/MainTest.java
~~~

**Verification point:** the two POMs **do not have a `<parent>` pointing to each other**, have no `<modules>`, and do not build in the same reactor. After the library runs `install`, the consumer uses Maven's repository resolution directly.

### 7.1. Library: `message-core/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.local</groupId>
    <artifactId>message-core</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.4</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Points to understand:

- `groupId:artifactId:version` forms the coordinates `dev.learning.local:message-core:1.0.0`.
- `packaging=jar` causes the `package` phase to create a JAR.
- Compiler Plugin targets Java 17.
- Surefire runs JUnit Jupiter tests; the test dependency is not automatically included in the main JAR.
- Install Plugin has its version pinned for the lab; you do not have to invoke `install:install` directly when running `mvn install`.
- This POM declares no external runtime dependencies. The consumer only needs the `message-core` JAR and a JDK to run the example code.

### 7.2. `message-core/src/main/java/dev/learning/core/MessageService.java`

~~~java
package dev.learning.core;

public final class MessageService {

    private MessageService() {
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }
        return "Hello, " + name.strip() + " from message-core";
    }
}
~~~

The code uses `String.isBlank()` and `String.strip()`, both available in Java 17. It has no external runtime library dependencies.

### 7.3. `message-core/src/test/java/dev/learning/core/MessageServiceTest.java`

~~~java
package dev.learning.core;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class MessageServiceTest {

    @Test
    void greetsName() {
        assertEquals(
                "Hello, Maven from message-core",
                MessageService.greet(" Maven "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(
                IllegalArgumentException.class,
                () -> MessageService.greet("  "));
    }
}
~~~

The two tests verify both standard output and blank input handling. Do not put this test class into the main library JAR to be consumed as the main API.

## 8. Consumer project: `message-cli`

The consumer is an **independent** project. It has no knowledge of `message-core`'s source tree, only its dependency coordinates in the POM.

### 8.1. `message-cli/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.local</groupId>
    <artifactId>message-cli</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>dev.learning.local</groupId>
            <artifactId>message-core</artifactId>
            <version>1.0.0</version>
        </dependency>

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
~~~

Maven needs to find `dev.learning.local:message-core:jar:1.0.0` in the local repository or a configured repository. Once the library has been installed, the local repository contains the artifact for Maven to use.

**Do not use `<scope>system</scope>` and `<systemPath>...target/message-core.jar</systemPath>`.** That couples the dependency to a local machine path, does not fit Maven repository-based dependency management, and makes the project hard to reproduce.

### 8.2. `message-cli/src/main/java/dev/learning/cli/Main.java`

~~~java
package dev.learning.cli;

import dev.learning.core.MessageService;

public final class Main {

    private Main() {
    }

    public static String message() {
        return MessageService.greet("Maven");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

This class imports `MessageService` from the dependency JAR. If the dependency is missing, the compiler cannot find the package; with the right JAR and Java classpath, the class runs.

### 8.3. `message-cli/src/test/java/dev/learning/cli/MainTest.java`

~~~java
package dev.learning.cli;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class MainTest {

    @Test
    void usesInstalledLibrary() {
        assertEquals(
                "Hello, Maven from message-core",
                Main.message());
    }
}
~~~

The consumer test uses the class from the library, so passing the test after installation is useful evidence that the dependency has been resolved by Maven and placed on the test classpath.

## 9. Running the lab in the right order

From the parent directory `install-local-lab`, check the toolchain:

~~~bash
mvn -version
java -version
~~~

### Step 1 — Build and install the library

~~~bash
mvn -B -ntp -f message-core/pom.xml clean install
~~~

If Maven has write permission to the local repository, plugins/dependencies resolve, and tests PASS, the command ends with:

~~~text
BUILD SUCCESS
~~~

In the logs, you should see goals such as compiler, surefire, jar, and install. The Install Plugin may print messages with the meaning:

~~~text
Installing .../message-core/pom.xml to .../repository/dev/learning/local/message-core/1.0.0/message-core-1.0.0.pom
Installing .../message-core/target/message-core-1.0.0.jar to .../repository/dev/learning/local/message-core/1.0.0/message-core-1.0.0.jar
~~~

These are **illustrative log lines**, not an actual run transcript; `...` stands for absolute paths on the machine.

### Step 2 — Verify the two main files

In the default local repository, look for:

~~~text
~/.m2/repository/dev/learning/local/message-core/1.0.0/message-core-1.0.0.jar
~/.m2/repository/dev/learning/local/message-core/1.0.0/message-core-1.0.0.pom
~~~

The actual path must be adjusted if a custom local repository is used. Other metadata files may appear and are normal.

Inspect the JAR contents using the JDK:

~~~bash
jar tf message-core/target/message-core-1.0.0.jar
~~~

You should see the entry:

~~~text
dev/learning/core/MessageService.class
~~~

The main JAR **should not** contain `MessageServiceTest.class`, because tests reside in `target/test-classes`. And the installed JAR normally has contents matching the packaged artifact, not source files.

### Step 3 — Build the consumer

~~~bash
mvn -B -ntp -f message-cli/pom.xml clean verify
~~~

If `message-core:1.0.0` has been installed into the same local repository that the consumer uses:

- Maven resolves the dependency by coordinates.
- The `message-cli` compiler finds `MessageService`.
- `MainTest` PASSES.
- The consumer JAR `message-cli/target/message-cli-1.0.0.jar` is created.
- Maven can report `BUILD SUCCESS`.

If this step fails with artifact not found, check the coordinates, local repository path, and the install result from Step 1; do not just inspect the JAR filename in the library's `target` directory.

### Step 4 — Run Java via the Maven dependency classpath

~~~bash
mvn -B -ntp -f message-cli/pom.xml org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=dev.learning.cli.Main
~~~

The Exec Maven Plugin uses the project/dependencies classpath to run the Java main class. The exact line printed by the **application** is:

~~~text
Hello, Maven from message-core
~~~

Maven/Exec Plugin may print additional logs; the line above is the stdout of `System.out.println`, not the full goal transcript.

**Key point:** the consumer never specifies a path to `message-core/target/`. Maven resolved the library via the repository by GAV.

## 10. Running with `java -cp` to observe the local artifact

If the local repository is still at the default path and you are in `install-local-lab`, you can use the Java launcher directly to run the consumer:

Linux/macOS:

~~~bash
java -cp "message-cli/target/message-cli-1.0.0.jar:$HOME/.m2/repository/dev/learning/local/message-core/1.0.0/message-core-1.0.0.jar" dev.learning.cli.Main
~~~

Windows PowerShell:

~~~powershell
java -cp "message-cli\target\message-cli-1.0.0.jar;$HOME\.m2\repository\dev\learning\local\message-core\1.0.0\message-core-1.0.0.jar" dev.learning.cli.Main
~~~

Exact output:

~~~text
Hello, Maven from message-core
~~~

Distinguish the classpath separator: `:` on Unix-like systems, `;` on Windows.

**Warning:** With a custom `<localRepository>`, the command needs a different path. In production, do not write deployment scripts that directly depend on a developer's home Maven cache; create a distribution/startup script or executable packaging as required.

### Why not run `java -jar consumer.jar`?

`message-cli` in the lab is packaged as a **plain JAR** and has no `Main-Class` configured. Furthermore, a plain JAR **does not embed** the `message-core` dependency. Therefore:

~~~bash
java -jar message-cli/target/message-cli-1.0.0.jar
~~~

is not a valid execution command under the current design. To use `java -jar`, you need a manifest entry point and a strategy for providing runtime dependencies (sibling JARs with manifest `Class-Path`, a launcher script, Maven Shade Plugin, or another packaging).

**Maven `install` only serves resolution and local reuse; it does not turn the main JAR into a fat JAR.**

## 11. `install` is proven by another consumer, not by a JAR in `target`

A common misconception is thinking:

> “I see `target/message-core-1.0.0.jar`, so other projects can already use the dependency.”

That is **not enough**.

Maven can build the JAR successfully at `package`, yet the GAV is not in the local repository. Consumers resolve by coordinates; they do not automatically scan neighboring `target` directories.

To prove `install`:

1. The library has a `pom.xml` defining its GAV.
2. `mvn clean install` succeeds.
3. The local repository contains **the main artifact and POM** at the GAV path.
4. An **independent** project has the right dependency coordinates.
5. Maven on the consumer resolves, compiles, and tests successfully.
6. Use dependency tree or diagnostic logs when needed to see the exact resolved dependency.

Only projects in the **same reactor** are an important exception: the Maven Reactor can satisfy dependencies from sibling modules without **needing to install first**. That is why the lab deliberately uses two independent projects.

## 12. Inspecting the resolved dependency

Run from the parent directory:

~~~bash
mvn -B -ntp -f message-cli/pom.xml org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dincludes=dev.learning.local
~~~

Expected output excerpt:

~~~text
dev.learning.local:message-cli:jar:1.0.0
\- dev.learning.local:message-core:jar:1.0.0:compile
~~~

This is a **truncated tree excerpt**; actual output includes goal/report headers, test dependencies, and plugin version information.

This command proves Maven sees `message-core` in the consumer's resolved dependency graph. If you want to know the specific file used, inspect debug output/appropriate CLI goals for Maven Resolver, or check the Maven session's local repository.

**Limitation:** `dependency:tree` does not prove the main JAR was built from the latest source commit. It only reflects the graph resolved for the current repository/session.

## 13. Relationship between the installed JAR and POM

The Maven Install Plugin saves the **POM project model** alongside the artifact. When a consumer declares:

~~~xml
<dependency>
    <groupId>dev.learning.local</groupId>
    <artifactId>message-core</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

Maven needs the artifact metadata to determine packaging and transitive dependencies.

Suppose another library declares:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.14.0</version>
    </dependency>
</dependencies>
~~~

This is an **illustrative snippet**, not part of the `message-core` POM in the lab. If this library is installed with a proper POM, consumers will have the information needed to resolve Commons Lang as a transitive dependency according to Maven scope/optional/exclusions rules.

If you provide only a binary JAR without a real POM, consumers may lack information about required libraries. Passing a simple test case does not guarantee the entire runtime classpath is correct.

### Does a parent POM need to exist in the repository?

When an installed POM references a parent:

~~~xml
<parent>
    <groupId>dev.example</groupId>
    <artifactId>build-parent</artifactId>
    <version>1.0.0</version>
</parent>
~~~

The consumer/Maven Resolver may need the parent model to build effective dependencies/metadata. If the parent POM is not yet in an accessible repository and local `relativePath` does not apply in the consumer environment, dependency resolution may fail.

**Therefore:** when publishing or installing an artifact with a separate parent POM, ensure **the parent POM is also resolvable** (install/deploy the parent via the appropriate process). Do not copy only the child JAR.

## 14. When packaging is `pom`: what gets installed?

An aggregator/parent project typically has:

~~~xml
<packaging>pom</packaging>
~~~

This project **does not need to produce a main JAR**. When running:

~~~bash
mvn -N install
~~~

from a root aggregator POM in a multi-module repo, Maven can install just the **POM artifact** of the starting root into the local repository without building child modules.

For example, coordinates:

~~~text
dev.example:build-parent:pom:1.0.0
~~~

result in the local repository containing:

~~~text
~/.m2/repository/dev/example/build-parent/1.0.0/build-parent-1.0.0.pom
~~~

**Do not interpret:** `-N install` at the root automatically installs all child JARs; `-N` means non-recursive.

With a full multi-module build:

~~~bash
mvn clean install
~~~

Maven runs the `install` phase across the selected reactor projects in the appropriate build order. When root/children are valid, the root POM and child artifacts can all be installed together.

## 15. Multi-module Maven: when is pre-installing unnecessary?

In a reactor:

~~~text
multi-project/
├── pom.xml                  (packaging pom)
├── library/
│   └── pom.xml              (jar)
└── app/
    └── pom.xml              (jar, depends on library)
~~~

If root declares modules and `app` declares the `library` dependency with matching coordinates/version, running:

~~~bash
mvn -B -ntp clean verify
~~~

is normally sufficient for Maven to resolve `library` via the **reactor**, even when `library` has not been installed into the local repository.

Maven orders `library` before `app`. This differs from the independent lab in section 7, where the consumer does not participate in the same reactor as the library.

### Why is `install` still needed?

- When you want an **independent project outside the reactor** to resolve the library.
- When a parent POM is needed in the local repository for another project to inherit from.
- When a separate tool/build process consumes Maven coordinates from the repository.
- When preparing artifacts for subsequent steps within the same development environment.

In monorepo CI, `-pl :app -am verify` is often better than manually installing siblings one by one to avoid using a stale library build. `install` is no substitute for proper reactor dependency graph design.

## 16. `installAtEnd`: avoiding partial local installs in a reactor

Maven Install Plugin 3.1.4 provides the `installAtEnd` parameter:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-install-plugin</artifactId>
    <version>3.1.4</version>
    <configuration>
        <installAtEnd>true</installAtEnd>
    </configuration>
</plugin>
~~~

This is an **illustrative plugin configuration snippet**, not a standalone POM. When applied properly in a multi-module build, the plugin can defer installing artifacts until the end of the reactor; if a project fails, the goal is to avoid partially installing projects that built successfully earlier.

Notes:

- The plugin documentation describes this feature as **experimental**.
- By default `installAtEnd=false`, so some modules may already be installed before a later module fails.
- `installAtEnd` does not create an ACID transaction or roll back all filesystem modifications in the repository in every scenario.
- If CI requires atomic publishing for a team, design a separate remote repository/staging/release workflow; do not treat the local cache as an official distribution channel.

## 17. Intentionally skipping the `install` step

The plugin has the option:

~~~bash
mvn -B -ntp install -Dmaven.install.skip=true
~~~

When `maven.install.skip=true` is recognized by the plugin, the `install` goal can skip installing the artifact. Preceding phases such as compile/test/package **may still have run**.

This is useful in some testing workflows, but in the lab, if you use the skip flag, the consumer project should not expect a new artifact to appear in the local repository.

**CI warning:** A pipeline printing `BUILD SUCCESS` after a command with skip-install may not have installed the artifact. Read the install goal log and verify the exact files in the local repository.

Do not use skip-install to mask missing main artifact errors or broken packaging design.

## 18. `install` does not push artifacts to a remote repository

Exact comparison:

| Operation | Local repository | Remote repository |
| --- | --- | --- |
| `mvn package` | Does not necessarily install project artifact | Does not auto-upload |
| `mvn install` | Installs project artifacts/POM | Does not auto-upload |
| `mvn deploy` | Usually runs preceding phases, including install, per lifecycle | Attempts to upload artifact/POM to remote per deploy configuration |
| `mvn install:install-file` | Installs an external artifact | Does not auto-upload |
| `mvn deploy:deploy-file` | May have local activity depending on goal/runtime | Uploads external artifact to specified remote |

Remote deploy requires corresponding configuration (such as `distributionManagement`, Maven Deploy Plugin, repository URL, and credential mapping in `settings.xml`).

**Do not infer that teammates can download a dependency just because you ran `mvn install` on your laptop.** The local repo belongs to a specific user/machine or runner.

If a team needs to share a version, use a managed internal Maven repository or a proper release/deploy workflow.

## 19. Installing a JAR created outside Maven: `install:install-file`

Sometimes you have a JAR not created in a Maven project: a legacy internal library or a vendor binary distributed only as a file. The Maven Install Plugin provides the goal:

~~~text
install:install-file
~~~

This is a **different goal** from the lifecycle `install:install`. It is designed to install an existing file into the local repository.

### Example using coordinates from the CLI

Suppose an actual file exists:

~~~text
artifacts/vendor-utils-1.0.jar
~~~

and you choose internal coordinates:

~~~text
dev.vendor:vendor-utils:1.0.0
~~~

From the working directory containing that file, invoke:

~~~bash
mvn org.apache.maven.plugins:maven-install-plugin:3.1.4:install-file -Dfile=artifacts/vendor-utils-1.0.jar -DgroupId=dev.vendor -DartifactId=vendor-utils -Dversion=1.0.0 -Dpackaging=jar -DgeneratePom=true
~~~

This is a **conditional sample command**: the file `artifacts/vendor-utils-1.0.jar` must actually exist. In the Java 17 lab in section 7, we do not create this vendor file, so this command is not part of the main runnable build process.

Without a real POM, `generatePom=true` creates a minimal POM; it **cannot automatically infer all third-party dependencies** that the binary JAR requires.

### When the vendor provides a POM

If you have:

~~~text
artifacts/vendor-utils-1.0.jar
artifacts/vendor-utils.pom
~~~

you should use:

~~~bash
mvn org.apache.maven.plugins:maven-install-plugin:3.1.4:install-file -Dfile=artifacts/vendor-utils-1.0.jar -DpomFile=artifacts/vendor-utils.pom
~~~

The goal reads coordinates and metadata from the POM when valid. This is a better choice than generating a minimal POM if the vendor POM accurately describes the dependency graph.

### Avoiding confusion

- `install:install`: invoked for a Maven **project artifact** after lifecycle packaging.
- `install:install-file`: installs an **external file** into the repository using coordinates/POM.
- You should not run `install-file` on the output JAR of a normal Maven project if you can run `mvn install`: the project `install` goal keeps artifact/POM/attached artifacts relationships more consistent.
- Do not fabricate a fake POM with wrong dependencies just to silence Maven errors; consumers may encounter runtime failures.

## 20. When `install-file` needs a separate local repository

The Install Plugin supports the `localRepositoryPath` parameter for `install-file`. For example:

~~~bash
mvn org.apache.maven.plugins:maven-install-plugin:3.1.4:install-file -Dfile=artifacts/vendor-utils-1.0.jar -DgroupId=dev.vendor -DartifactId=vendor-utils -Dversion=1.0.0 -Dpackaging=jar -DlocalRepositoryPath=/tmp/maven-vendor-cache
~~~

This is a **Unix-like** example and also requires a real vendor file. This option controls the location **for the `install-file` goal**. If the consuming project uses a different local repository, the newly installed artifact may not be found.

When you want an **entire Maven invocation** to use an independent local repository, use:

~~~bash
mvn -Dmaven.repo.local=/tmp/maven-lab-repository clean install
~~~

The actual path must be writable and OS-appropriate. In CI, isolating the repository helps verify the project does not accidentally use stale artifacts from a developer cache; on the first run it will still need to resolve plugins/dependencies from remote if not yet cached.

## 21. Customizing the local repository via `settings.xml`

Maven Settings can define:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <localRepository>/opt/maven-repository</localRepository>
</settings>
~~~

This is an **illustrative configuration** for a Unix-like environment; the path must exist/be writable or Maven must be able to create it. The user configuration file is typically at:

~~~text
~/.m2/settings.xml
~~~

Additionally, Maven can use global settings and allows selecting a different settings file:

~~~bash
mvn -s path/to/settings.xml clean install
~~~

During diagnosis, use the Maven Help Plugin to inspect effective settings, for example:

~~~bash
mvn -B -ntp -f message-core/pom.xml help:effective-settings
~~~

**Caution:** settings may contain server credentials or internal details. Do not post full effective settings on public issues; if sharing is necessary, redact secrets/tokens/sensitive URLs.

### CLI override for a single build

~~~bash
mvn -B -ntp -Dmaven.repo.local=/tmp/isolated-m2 -f message-core/pom.xml clean install
~~~

If the consumer runs again with the default repository `~/.m2/repository`, it will **not automatically know** the artifact was installed at `/tmp/isolated-m2`.

Therefore, the consumer must use the same option:

~~~bash
mvn -B -ntp -Dmaven.repo.local=/tmp/isolated-m2 -f message-cli/pom.xml clean verify
~~~

**Lesson:** When debugging “I installed it but Maven still can't find it,” identify the exact local repository of **both the producer build and the consumer build**.

## 22. Checking the local repository via the filesystem

When using the default repository, you can inspect files via the OS:

Linux/macOS:

~~~bash
ls -l "$HOME/.m2/repository/dev/learning/local/message-core/1.0.0/"
~~~

Windows PowerShell:

~~~powershell
Get-ChildItem "$HOME\.m2\repository\dev\learning\local\message-core\1.0.0"
~~~

Expect at least:

~~~text
message-core-1.0.0.jar
message-core-1.0.0.pom
~~~

These are the two core files; additional metadata files are not an error.

You can read the installed POM to verify the coordinates and dependency declarations. Do not manually edit the POM in the local repository to “patch” a build; change the source POM and re-`install` or publish a controlled version.

### Verifying the exact same version

If `message-core-1.0.0.jar` in the repository differs from `message-core/target/message-core-1.0.0.jar` in the local build, perhaps the build/install went to a different repository, the build failed before the `install` phase, or the artifact was installed from an earlier run.

Comparing checksums is a helpful step, e.g., on Linux:

~~~bash
sha256sum message-core/target/message-core-1.0.0.jar
sha256sum "$HOME/.m2/repository/dev/learning/local/message-core/1.0.0/message-core-1.0.0.jar"
~~~

If the contents are identical, the SHA-256 hashes match. However, checksums do not replace build provenance; a file can belong to some source revision without further verification metadata.

## 23. Wrong version makes the artifact “disappear”

The library is installed as:

~~~text
dev.learning.local:message-core:1.0.0
~~~

But the consumer declares:

~~~xml
<dependency>
    <groupId>dev.learning.local</groupId>
    <artifactId>message-core</artifactId>
    <version>1.0.1</version>
</dependency>
~~~

Then Maven will look for **version 1.0.1**, and will not automatically use `1.0.0` just because the artifact name looks similar.

Verify all of the following:

- Exact `groupId`, including dots.
- Exact `artifactId`, including hyphens.
- Exact `version`.
- Appropriate `type/packaging`.
- `classifier` when declared.
- The local/remote repository being used.

**Do not fix this by renaming the JAR filename in the repository** without changing the POM/coordinates. Keep versions consistent between producer and consumer.

## 24. SNAPSHOT vs. release version

During development, the version may be:

~~~xml
<version>1.0.1-SNAPSHOT</version>
~~~

`-SNAPSHOT` denotes a version under development that can change across builds/installs. The Maven local repository stores SNAPSHOT artifacts and metadata according to resolver/repository-type rules.

A few rules:

- Running `install` multiple times with `1.0.1-SNAPSHOT` can update the local snapshot artifact.
- With a release version like `1.0.0`, rebuilding with the same GAV and installing to the local repo can **replace** the local artifact; this is not reliable release management for a team.
- Do not reuse a release GAV to represent different binaries in shared environments.
- If a consumer runs with a stale local artifact, build outcomes can differ between machines/CI even when POMs specify the same version.
- `-U` relates to the policy for checking snapshot/remote metadata updates, **not a command to “reinstall the project”**. If producer sources change, build/install the producer properly or build in the same reactor.

When a project has multiple developers, there should normally be an internal remote repository to publish snapshots/releases by policy, rather than everyone sharing personal `.m2` directories.

## 25. `install` and attached artifacts: sources, javadoc, classifier

A Maven project can produce additional artifacts with classifiers:

~~~text
message-core-1.0.0.jar
message-core-1.0.0-sources.jar
message-core-1.0.0-javadoc.jar
~~~

These attached artifacts are typically created by Maven Source/Javadoc Plugins and **attached to the project** during the lifecycle. When the `install` phase runs, the Maven Install Plugin can install the main artifact, POM, and attached artifacts.

**Running `install` does not guarantee `sources.jar` or `javadoc.jar` will exist.** You must configure the plugins/executions that generate and attach them before the `install` phase.

A consumer wanting to use the source JAR so an IDE can display source code does not change the runtime classpath:

~~~xml
<dependency>
    <groupId>dev.learning.local</groupId>
    <artifactId>message-core</artifactId>
    <version>1.0.0</version>
</dependency>
~~~

Maven/IDEs still use the main JAR for bytecode, and can download `sources`/`javadoc` classifiers when those artifacts exist.

If an artifact uses a `tests`, `all`, or `exec` classifier, the consumer must declare the exact classifier/type to resolve that artifact. Do not assume a classified artifact has the same layout as the main JAR.

## 26. Dependency scopes and the installed POM

When installing the POM, dependency declarations preserve their declared scopes:

- `compile`: API/library needed for compilation and usually runtime.
- `runtime`: needed only at runtime, not necessarily for compile.
- `provided`: expected to be provided by the environment at runtime, usually not transitive like `compile`.
- `test`: applies only to the project's own tests per Maven rules.
- `optional`: requires consumers to decide whether to declare that dependency directly.

Maven Resolver determines transitivity based on the POM, dependency graph, scopes, exclusions, and `dependencyManagement`. Not every dependency downloaded while building the producer is “bundled along” to the consumer.

In the lab, JUnit has `<scope>test</scope>`, so the consumer **does not automatically receive** JUnit just because `message-core` was installed; the consumer declares JUnit separately to run `MainTest`.

**The local repository stores binaries and metadata; it does not replace Maven's transitivity rules.**

## 27. Why shouldn't you use `system` scope?

A configuration snippet you should not use for the lab:

~~~xml
<dependency>
    <groupId>dev.learning.local</groupId>
    <artifactId>message-core</artifactId>
    <version>1.0.0</version>
    <scope>system</scope>
    <systemPath>/home/me/project/message-core/target/message-core-1.0.0.jar</systemPath>
</dependency>
~~~

This is an **anti-example**, not a recommended configuration.

Drawbacks:

- Depends on a single machine's filesystem path.
- Bypasses Maven repository metadata and normal resolution.
- Hard to reproduce on CI/Windows/teams.
- Consumer POM does not accurately state how the library is managed/published.
- Does not properly resolve transitive dependencies.

The proper approach when the producer is a Maven project: run `mvn install` on the producer, declare normal dependency coordinates in the consumer, or build both in a single reactor.

## 28. When should you use `install:install-file` instead of `install`?

| Situation | Approach |
| --- | --- |
| Maven project with standard POM and lifecycle | `mvn clean install` |
| Vendor JAR built outside Maven, no POM | `install:install-file` with GAV and controlled minimal POM |
| Vendor JAR with an accurate POM | `install:install-file -DpomFile=...` |
| Need to build two modules with shared source | Reactor `mvn -pl ... -am verify/install` |
| Need to share JAR with teammates | Deploy to a remote repository, not just local install |
| Need to create a single-file executable CLI | Packaging/manifest/dependency distribution; `install` does not solve this |
| Need to verify transitive deps | POM with accurate dependency metadata and `dependency:tree` |

**Note:** Some JARs created by Maven contain an embedded POM under `META-INF/maven/...`. Depending on the Install Plugin version and options, `install-file` can extract that metadata when appropriate. However, for a full Maven project, using `mvn install` remains simpler with less risk of POM drift.

## 29. Common errors and troubleshooting

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| `message-cli` reports Could not find artifact | Library not installed, wrong GAV, or different repo | Compare producer POM, consumer POM, local repo path |
| `message-core.jar` exists in `target` but consumer fails | Only ran `package`, not `install` | Run producer `clean install` |
| Consumer still uses old code/library | Local repo has an old artifact with the same GAV | Rebuild/install producer, compare checksum and GAV |
| JAR file exists but POM is missing | Manual install / corrupted repository | Use Install Plugin and proper POM, do not copy manually |
| Parent POM could not be resolved | Parent not yet in consumer's repository | Install/deploy parent or fix parent resolution |
| Offline build cannot find plugin | `-o` used but plugin/dependency not cached yet | Populate cache from a valid repo first |
| `mvn install` reports success but expected artifact is missing | Install skipped, `pom` packaging, classifier, or different repo | Check plugin logs, `maven.install.skip`, POM packaging |
| Running `install:install` directly reports missing main artifact | Did not run `package` phase first | Use lifecycle `mvn install` instead of goal alone |
| `install-file` generates POM but consumer fails at runtime | Minimal POM does not describe transitive dependencies | Use real vendor POM or add appropriate metadata |
| Maven cannot write to repository | File permissions, full disk, security software | Check actual path/ownership/quota, do not guess |
| Artifact has a classifier but dependency doesn't see it | Consumer is requesting the main artifact | Declare the proper classifier/type |
| CI differs from local | Different JDK/Maven/settings/local cache | Pin toolchain, log Maven version, isolate local repo |
| Rebuilt release version but consumer on another machine still gets old one | Local install does not publish remotely | Change version and officially deploy |
| `-N install` produces only parent POM | Non-recursive skips children | Run full reactor install if child artifacts are needed |
| JAR resolves but Java launcher fails | Runtime classpath missing dependency | Use proper classpath/distribution, do not blame `install` |
| Dependency tree displays unexpected version | Dependency mediation/management | Inspect tree, effective POM, and exclusions |

## 30. Diagnostic workflow for “installed it, but Maven can't find it”

When encountering the error:

~~~text
Could not find artifact dev.learning.local:message-core:jar:1.0.0
~~~

follow these steps in order:

1. Check the producer: does `message-core/pom.xml` have the right `groupId`/`artifactId`/`version`/`packaging`?
2. Check whether the producer command ran up to the `install` phase, or stopped at `package`/`verify`?
3. Check the build log for `install:install` and “Installing ... to ...” lines or skip/fail messages?
4. Determine the producer's actual local repo: default path, `settings.xml`, or `-Dmaven.repo.local`?
5. Look for both `message-core-1.0.0.jar` **and** `message-core-1.0.0.pom` at the GAV path.
6. Determine the **consumer's** local repo, and compare whether it matches the producer repo.
7. Check the consumer's dependency coordinates and classifier/type.
8. If the project is offline, verify both plugins and transitive dependencies are cached.
9. Run `dependency:tree` on the consumer to see the resolved graph.
10. If the library has a separate parent POM, ensure the parent is resolvable.
11. If the local artifact is suspected stale, clean build the producer, reinstall with the right GAV, and compare JAR checksums.
12. If CI requires isolation, use a dedicated local repository for the lab rather than modifying the machine-wide repository.

**Do not indiscriminately delete `~/.m2/repository`** to “fix Maven”: it can be huge and contain many artifacts used by other projects. If you genuinely need to investigate a corrupted cache, isolate a repository or handle the specific artifact path after verifying the root cause.

## 31. CI: when is local `install` necessary?

In a multi-module pipeline, the Maven reactor can resolve dependencies between modules automatically, so a full reactor `verify` does not need to “install each module then build the next module” just for the compiler to see sibling artifacts.

Conversely, if CI has **separate jobs**, each job's local repository may be a different filesystem/container. Running `mvn install` in job A **does not automatically transfer** artifacts to job B.

Intentional options:

1. Build/test all modules in a single Maven reactor.
2. Pass artifacts between jobs using the CI's official artifact storage system.
3. Deploy the tested version to an internal remote Maven repository and let downstream jobs resolve it.
4. Use a shared persistent cache if policy allows, without treating the cache as a release artifact.
5. Avoid file-copy commands without POM metadata, which prevent consumers from resolving the graph properly.

When building a release pipeline, clearly separate **cache**, **artifact transfer**, and **publication** goals. The local Maven repository primarily serves resolution within a build environment, not a controlled organization-wide release system.

## 32. Useful commands during work

| Command | Effect |
| --- | --- |
| `mvn -version` | Inspect the executing Maven/JDK |
| `mvn -B -ntp clean package` | Create artifact in `target` |
| `mvn -B -ntp clean verify` | Check build up to `verify`, without installing project artifact |
| `mvn -B -ntp clean install` | Build/test/package then install artifact/POM locally |
| `mvn -B -ntp install -Dmaven.install.skip=true` | Run through `install` but skip installation goal per plugin policy |
| `mvn -B -ntp -N install` | On an aggregator POM, install starting POM without building child modules |
| `mvn -B -ntp help:effective-settings` | Inspect Maven settings; protect secrets |
| `mvn -B -ntp help:effective-pom` | Inspect effective POM |
| `mvn -B -ntp dependency:tree` | View the project's dependency graph |
| `mvn -B -ntp -Dmaven.repo.local=/tmp/new-repo clean install` | Use an isolated local repo, Unix-like example |
| `mvn install:install-file ...` | Install an artifact file outside a Maven build |

Warning on the last row: `...` is shorthand notation, **not an actual CLI argument**. The complete `install-file` command template is in section 19.

## 33. Knowledge check exercises with answers

1. **Does `mvn install` differ from `mvn package`?**  
   **Answer:** Yes. `install` continues to the `install` phase and installs the artifact/POM into the local repo.

2. **Where is the default local Maven repository usually located?**  
   **Answer:** `~/.m2/repository`, unless configured otherwise.

3. **What is the main pair of files for a library JAR after `install`?**  
   **Answer:** The JAR and corresponding POM with the same GAV.

4. **How does the GAV `dev.learning.local:message-core:1.0.0` map to a path?**  
   **Answer:** `dev/learning/local/message-core/1.0.0/`.

5. **Does a Maven consumer automatically read `../message-core/target/*.jar`?**  
   **Answer:** No; it resolves dependencies via repository/reactor.

6. **Why does the lab use two independent projects?**  
   **Answer:** To prove the consumer needs the library from the repository rather than the reactor.

7. **Does invoking `mvn clean install` run tests?**  
   **Answer:** Yes, per the default lifecycle and configured plugins, unless skipped or configured otherwise.

8. **Does the installed JAR automatically contain JUnit test dependencies?**  
   **Answer:** No. A plain JAR does not automatically embed dependencies.

9. **What does the installed POM help the consumer do?**  
   **Answer:** Resolve metadata/packaging and transitive dependencies according to Maven rules.

10. **Does local `install` upload the JAR to Maven Central?**  
    **Answer:** No.

11. **Which phase should you use to push an artifact to a remote repository in a Maven workflow?**  
    **Answer:** `deploy` with proper remote repository configuration.

12. **What is the main goal of the Maven Install Plugin?**  
    **Answer:** `install:install`.

13. **Which command is used for a vendor JAR that is not part of a Maven project?**  
    **Answer:** `install:install-file`.

14. **If the vendor provides a POM, which option should be passed?**  
    **Answer:** `-DpomFile=...`.

15. **Does a minimal generated POM automatically describe all third-party dependencies?**  
    **Answer:** No.

16. **Why shouldn't you manually copy a JAR into `.m2/repository`?**  
    **Answer:** It easily breaks POM/metadata/repository consistency.

17. **What main file does a project with `pom` packaging usually have after `install`?**  
    **Answer:** A POM artifact, not necessarily a JAR.

18. **Does `mvn -N install` on an aggregator POM install child JARs?**  
    **Answer:** No, non-recursive only processes the starting project.

19. **Can the reactor resolve sibling dependencies when they have not been installed yet?**  
    **Answer:** Yes, in a proper multi-module build.

20. **What happens if the consumer uses version `1.0.1` while the producer installed `1.0.0`?**  
    **Answer:** Maven looks for `1.0.1`; it does not automatically treat `1.0.0` as equivalent.

21. **How do you change the local repository for a single Maven invocation?**  
    **Answer:** `-Dmaven.repo.local=<path>`.

22. **How do you configure the local repository via settings?**  
    **Answer:** `<localRepository>absolute/path</localRepository>`.

23. **What if the producer and consumer use two different repository paths?**  
    **Answer:** The consumer may not see the newly installed artifact.

24. **What problem does `installAtEnd` aim to solve?**  
    **Answer:** Defers installation in a reactor to limit partial installs when a build fails.

25. **What does `maven.install.skip=true` affect?**  
    **Answer:** Skips the artifact installation step when the plugin receives the option; it does not necessarily skip compile/test/package.

26. **Is a `sources` JAR installed by default in every project?**  
    **Answer:** No; an attached artifact created by the corresponding plugin is required.

27. **How does a classifier affect resolution?**  
    **Answer:** It distinguishes secondary artifacts from the main artifact; the consumer must request the exact type.

28. **Why is `java -jar message-cli.jar` not the main demo command?**  
    **Answer:** The lab creates a plain JAR without a `Main-Class` and does not embed the `message-core` dependency.

29. **What line does the consumer Java class print in the lab?**  
    **Answer:** `Hello, Maven from message-core`.

30. **After installing, what should you verify before concluding success?**  
    **Answer:** The install command and log, correct GAV, correct local repo, JAR + POM, and consumer resolution.

31. **How does a SNAPSHOT version differ from a release in a way that matters for local install?**  
    **Answer:** SNAPSHOT is an under-development version; the same coordinates can be reinstalled, easily producing stale artifacts if poorly managed.

32. **Should the local repo be treated as a release distribution tool for a team?**  
    **Answer:** No; use a controlled remote repository / CI artifact publication workflow.

33. **Can an unresolvable parent POM affect a consumer?**  
    **Answer:** Yes, if the consumer needs model metadata from the artifact referencing that parent.

34. **Does Maven install generate checksums via the `createChecksum` option as of plugin 3.x?**  
    **Answer:** No; that legacy option was removed from Install Plugin 3.x.

35. **When building CI in another container, is a library installed on a laptop available?**  
    **Answer:** Not automatically; configured repository/artifact transfer is required.

## 34. Checklist before using `install` in real projects

- [ ] Pin appropriate Maven/JDK/plugin versions or use Maven Wrapper.
- [ ] Producer POM has valid `groupId`/`artifactId`/`version`/`packaging`.
- [ ] Build and tests pass before the `install` phase.
- [ ] Use `mvn clean install` when stale build outputs must be avoided.
- [ ] Confirm the `install:install` goal actually runs and is not skipped.
- [ ] Confirm the JAR (or other artifact type) and POM are installed at the right path.
- [ ] Know where the actual local repository is; check settings/CLI overrides.
- [ ] Do not manually edit JAR/POM metadata directly inside the local repository.
- [ ] Consumer uses valid dependency coordinates, without hard-coded `systemPath`.
- [ ] Consumer resolves the artifact successfully from the right repository.
- [ ] If the producer has a separate parent POM, ensure the parent is also resolvable.
- [ ] For modules in the same reactor, consider `-am` instead of manually installing siblings.
- [ ] Do not confuse `install` with `deploy`/sharing artifacts with teammates.
- [ ] Do not confuse Maven repository resolution with the Java runtime classpath.
- [ ] Verify transitive dependencies/scope/optional/exclusions match the POM.
- [ ] Have a versioning strategy; avoid reusing release GAVs for different binaries.
- [ ] When sources/javadoc are needed, ensure attached artifacts are generated before `install`.
- [ ] If using `install-file`, prefer the original vendor POM when available.
- [ ] Do not treat a minimal generated POM as a complete description of runtime dependencies.
- [ ] For multi-job CI, use artifact storage or an explicit remote Maven repository.
- [ ] Do not rely on a persistent local cache as proof of release provenance.
- [ ] Do not delete the entire `.m2/repository` before identifying the error.
- [ ] When the repo is missing an artifact, check that producer and consumer use the same repository path.
- [ ] When a build fails, read the actual Maven/plugin error; do not guess permissions or firewalls.
- [ ] Record the build command, Maven version, artifact coordinates, and verification results for reproducibility.

## 35. Official documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `package`, `verify`, `install`, and `deploy` phases.
- [Apache Maven — Install Plugin Introduction](https://maven.apache.org/plugins/maven-install-plugin/): purpose of local installation, goals, and default repository path.
- [Apache Maven — install:install Goal](https://maven.apache.org/plugins/maven-install-plugin/install-mojo.html): project main artifact, POM, attached artifacts, `installAtEnd`, and skip.
- [Apache Maven — install:install-file Goal](https://maven.apache.org/plugins/maven-install-plugin/install-file-mojo.html): external file, `pomFile`, coordinates, and `localRepositoryPath`.
- [Apache Maven — Installing a Custom POM](https://maven.apache.org/plugins/maven-install-plugin/examples/custom-pom-installation.html): using a provided POM when installing a file.
- [Apache Maven — Installing an Artifact to a Specific Local Repository](https://maven.apache.org/plugins/maven-install-plugin/examples/specific-local-repo.html): `localRepositoryPath`.
- [Apache Maven — Guide to Installing 3rd Party JARs](https://maven.apache.org/guides/mini/guide-3rd-party-jars-local.html): `install-file` and why not to copy JARs manually.
- [Apache Maven — Maven Settings Reference](https://maven.apache.org/settings.html): `localRepository` and settings configuration.
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): repository resolution and local/remote repositories.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, scopes, and dependency management.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor and module dependencies.
- [Apache Maven — Deploy Plugin](https://maven.apache.org/plugins/maven-deploy-plugin/): comparing local install with remote deploy.
- [Apache Maven — Dependency Plugin: tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspecting the resolved dependency graph.
- [MojoHaus — Exec Maven Plugin](https://www.mojohaus.org/exec-maven-plugin/): running a Java main from the Maven project classpath.

**Conclusion:** `install` places **the project's artifact and POM** into the Maven local repository by coordinates so other projects can resolve the dependency. It **differs** from `package`, which only creates the artifact in `target`, and `deploy`, which shares the artifact via a remote repository. Verify the right JAR, POM, GAV, and local repository path, then test with an independent consumer project to prove that the installation truly works.
