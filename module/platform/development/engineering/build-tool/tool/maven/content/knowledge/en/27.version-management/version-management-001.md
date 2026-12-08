# Release and SNAPSHOT Versions in Multi-Module Maven Development

## 1. Goal and Real-World Problem

A Maven reactor has a parent/aggregator, a library, and an application:

~~~text
hello-parent  1.3.0-SNAPSHOT   packaging=pom
hello-api     1.3.0-SNAPSHOT   packaging=jar
hello-cli     1.3.0-SNAPSHOT   packaging=jar
  └── depends on hello-api:1.3.0-SNAPSHOT
~~~

When releasing `1.3.0`, not only does the root `<version>` need to change: the two child `<parent><version>` elements must also point to the new parent, and the CLI must request the right API version. If the CLI continues to request `hello-api:1.3.0-SNAPSHOT`, it can download an old SNAPSHOT from the local/remote repository, even when the `1.3.0` API module has just been built.

An illustrative lifecycle:

~~~text
1.3.0-SNAPSHOT (development) -> 1.3.0 (release) -> 1.4.0-SNAPSHOT (next development)
~~~

The post-release version can be `1.3.1-SNAPSHOT`, `1.4.0-SNAPSHOT`, or `2.0.0-SNAPSHOT` according to plan; **Maven does not automatically enforce bumping minor/patch as in the example**.

**Core rule:** the project version is part of the **Maven artifact coordinates**. The reactor does not automatically substitute a dependency that has a mismatched version just because the two artifactIds are listed in the same `<modules>`. This lesson guides you through the development/release strategy, a consistent POM model, and practical verification on Maven 3 + Java 17.

## 2. Maven Coordinates and Versions

A POM has:

~~~xml
<groupId>org.example.versions</groupId>
<artifactId>hello-api</artifactId>
<version>1.3.0-SNAPSHOT</version>
<packaging>jar</packaging>
~~~

Main coordinates of the artifact:

~~~text
org.example.versions:hello-api:1.3.0-SNAPSHOT
~~~

Meanwhile, the corresponding release is a **different** coordinate:

~~~text
org.example.versions:hello-api:1.3.0
~~~

Maven can resolve these two distinct artifacts, placed in different repository folders. Artifact coordinates consist of groupId, artifactId, version, and may also consider type/extension and classifier. `packaging` specifies the product/lifecycle type, and `build.finalName` affects the packaged filename in `target/`, but **renaming a filename via shell does not change the GAV version**.

Different version concepts:

- `project.version=1.3.0-SNAPSHOT`: Maven artifact identifier.
- `maven.compiler.release=17`: Java language/API/bytecode target configuration.
- `maven-compiler-plugin:3.13.0`: version of a build plugin.
- `junit-jupiter:5.11.4`: version of a test dependency.
- `hello-api:1.3.0-SNAPSHOT`: version of an internal dependency.

Do not use a single version number for all of them just because they are written in the same POM.

## 3. Release and SNAPSHOT Differ in Contract

| Attribute | SNAPSHOT | Release |
| --- | --- | --- |
| Example | `1.3.0-SNAPSHOT` | `1.3.0` |
| Meaning | Version under active development. | Published version. |
| Byte stability | May change after each new snapshot deployment. | **Should be immutable** per repository policy. |
| Typical distribution target | Snapshot repository. | Release repository. |
| Remote file | May carry a timestamp/build number. | Typically named `artifactId-version.jar`. |
| Cache | Metadata/updatePolicy affects which snapshot version is resolved. | Consumers expect the same coordinates to yield the same bytes. |
| Risk | Two builds from the same source/POM can download different binaries. | A repository allowing overwrites can break immutability. |

The Apache Maven Getting Started documentation treats SNAPSHOT as a version in development, with no guarantee of unchanging contents. A release version represents a more trustworthy milestone, but **does not automatically mean bug-free**.

Omitting the `-SNAPSHOT` suffix **does not automatically lock repository write permissions**. You must configure the release repo to block overwrites, and store artifact checksums, source tags, and provenance if you want auditability and reproducibility.

## 4. Parent, Aggregator, and Dependency Are Not the Same

In multi-module Maven, there are three distinct relationships:

1. **Parent inheritance:** a child declares `<parent>` to inherit `groupId`, `version`, properties, and dependency/plugin management.
2. **Aggregator:** the root declares `<modules>` so the Maven reactor collects/builds those subprojects.
3. **Dependency:** the CLI declares `<dependencies>` to actually use the API JAR.

Aggregator example:

~~~xml
<modules>
    <module>hello-api</module>
    <module>hello-cli</module>
</modules>
~~~

Dependency example in CLI:

~~~xml
<dependency>
    <groupId>org.example.versions</groupId>
    <artifactId>hello-api</artifactId>
    <version>1.3.0-SNAPSHOT</version>
</dependency>
~~~

The Maven reactor schedules building API before CLI if the actual dependency points to the exact API artifact/module present in the reactor. If CLI requests API `1.2.0-SNAPSHOT` while the reactor API is `1.3.0-SNAPSHOT`, the two coordinates do not match; Maven may use an old artifact from the repository or fail. Changing the order of the `<modules>` list **does not fix** a GAV mismatch.

`dependencyManagement` manages versions but does not add dependencies by itself. `pluginManagement` manages plugin configurations but does not automatically bind custom executions. The reactor prioritizes the project relationships that are actually declared.

## 5. Unified Versions vs. Independent Versions

| Criterion | Unified/lockstep | Independent |
| --- | --- | --- |
| Example | Parent/API/CLI all share `1.3.0-SNAPSHOT`. | Parent `3.2.0`, API `2.1.0-SNAPSHOT`, CLI `5.0.0-SNAPSHOT`. |
| Best fit | Single product, shared release cadence. | Libraries with separate releases/ownership. |
| Cross-child dependencies | Can use `${project.version}` if truly lockstep-versioned. | Must specify the exact API version or an appropriate property/BOM. |
| Advantage | Bumping and releasing together is simple. | Avoids bumping unchanged modules just for an app release. |
| Trade-off | All modules increment versions together. | Dependency graph management is more complex. |
| Common mistake | Forgetting to update child parent references. | Confusing the consumer version with the provider version. |

Maven supports both models. **Choose one before running bulk version-changing tools**. The runnable example below uses **unified versions** to make the SNAPSHOT → release transition easy to observe.

## 6. Runnable Java 17 Example Structure

~~~text
snapshot-reactor-demo/
├── pom.xml
├── hello-api/
│   ├── pom.xml
│   ├── src/main/java/org/example/versions/api/Greeting.java
│   └── src/test/java/org/example/versions/api/GreetingTest.java
└── hello-cli/
    ├── pom.xml
    └── src/main/java/org/example/versions/cli/Main.java
~~~

Requires JDK 17+, compatible Maven 3.9.x, and Maven plugins/JUnit artifacts downloadable or already cached. Root is **parent + aggregator**, API is a library, CLI uses API, and both children inherit version `1.3.0-SNAPSHOT`.

This example does not use the Java Platform Module System `module-info.java`; “module” in this lesson refers to a **Maven project module**.

## 7. Complete Root pom.xml

`snapshot-reactor-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.example.versions</groupId>
    <artifactId>hello-parent</artifactId>
    <version>1.3.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>hello-api</module>
        <module>hello-cli</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>5.11.4</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.13.0</version>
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
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

Analysis:

- Root version `1.3.0-SNAPSHOT` is the parent POM version used to identify parent coordinates.
- Packaging `pom` means the root **does not produce a main JAR itself**.
- `<modules>` aggregates the two children; here root is also the parent because the children have `<parent>` pointing to it.
- `dependencyManagement` only manages the JUnit version; a child still needs to declare JUnit in `<dependencies>` if it has tests.
- `pluginManagement` pins the versions of plugins used by the Maven jar lifecycle.
- No root → API/CLI dependency is needed: root only configures and aggregates the build.

## 8. Complete hello-api/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.example.versions</groupId>
        <artifactId>hello-parent</artifactId>
        <version>1.3.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>hello-api</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

The child does not declare its own `groupId` or `version` because it inherits them from the parent. However, **`<parent><version>1.3.0-SNAPSHOT</version>` is still a versioned reference that must be managed** when the root parent changes version.

JUnit Jupiter gets version `5.11.4` as specified by parent dependencyManagement; if you remove the dependency from the child completely, the test compiler will not automatically import JUnit from management alone.

## 9. Complete hello-cli/pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.example.versions</groupId>
        <artifactId>hello-parent</artifactId>
        <version>1.3.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>hello-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.example.versions</groupId>
            <artifactId>hello-api</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
~~~

The `hello-api` dependency is **actually declared** in CLI. Because both modules inherit the same version from the parent, `${project.version}` resolved in CLI evaluates to `1.3.0-SNAPSHOT`, matching the reactor API.

If a team uses independent versions, they must **not use this formula** when the API and CLI versions differ; Section 22 explains that case.

## 10. Java 17 Source and Unit Test

`hello-api/src/main/java/org/example/versions/api/Greeting.java`:

~~~java
package org.example.versions.api;

public final class Greeting {
    private Greeting() {
    }

    public static String greet(String rawName) {
        String name = rawName.strip();
        if (name.isEmpty()) {
            name = "guest";
        }
        return "Hello, " + name + "!";
    }
}
~~~

`hello-api/src/test/java/org/example/versions/api/GreetingTest.java`:

~~~java
package org.example.versions.api;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void formatsNames() {
        assertEquals("Hello, Maven!", Greeting.greet(" Maven "));
        assertEquals("Hello, guest!", Greeting.greet("   "));
    }
}
~~~

`hello-cli/src/main/java/org/example/versions/cli/Main.java`:

~~~java
package org.example.versions.cli;

import org.example.versions.api.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("message=" + Greeting.greet(" Maven "));
    }
}
~~~

The three source files above are **complete**. `String.strip()` exists in Java 11+ and runs on JDK 17. The JUnit Jupiter test `GreetingTest` has 1 method and 2 assertions; the class name matches Surefire's `*Test` convention. `Greeting.greet` assumes non-null input because this is a minimal example.

## 11. Build the SNAPSHOT and Run the Program

At the root containing parent `pom.xml`:

~~~bash
mvn --version
java --version
javac --version
mvn -B -ntp clean verify
~~~

Maven collects the root and both children, building API before CLI because of the CLI → API dependency. Expected main JAR outputs:

~~~text
hello-api/target/hello-api-1.3.0-SNAPSHOT.jar
hello-cli/target/hello-cli-1.3.0-SNAPSHOT.jar
hello-api/target/surefire-reports/
~~~

The list above shows the **key outputs**, not every file generated by Maven. The parent with POM packaging does not create a main JAR. The build passes if plugins/JUnit resolve and the tests produce the results matching the source.

Linux/macOS:

~~~bash
java -cp "hello-cli/target/hello-cli-1.3.0-SNAPSHOT.jar:hello-api/target/hello-api-1.3.0-SNAPSHOT.jar" org.example.versions.cli.Main
~~~

Windows PowerShell/CMD:

~~~powershell
java -cp "hello-cli\target\hello-cli-1.3.0-SNAPSHOT.jar;hello-api\target\hello-api-1.3.0-SNAPSHOT.jar" org.example.versions.cli.Main
~~~

**Exact stdout of the Java program itself:**

~~~text
message=Hello, Maven!
~~~

Do not use `java -jar hello-cli-...jar` with this setup: the JAR does not declare `Main-Class` and does not bundle the API. The way to run it is `java -cp` with **both** JARs. The SNAPSHOT suffix does not alter Java runtime behavior; it is a Maven artifact version.

## 12. Check Effective Versions and Dependency Graph

Inspect each module from the root:

~~~bash
mvn -B -ntp -pl :hello-api org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate -Dexpression=project.version -q -DforceStdout
mvn -B -ntp -pl :hello-cli org.apache.maven.plugins:maven-help-plugin:3.5.1:evaluate -Dexpression=project.version -q -DforceStdout
~~~

Expected output for **each individual command**:

~~~text
1.3.0-SNAPSHOT
~~~

Verify that CLI actually requests the right API version:

~~~bash
mvn -B -ntp -pl :hello-cli org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

The dependency graph should contain a line equivalent in meaning to:

~~~text
org.example.versions:hello-api:jar:1.3.0-SNAPSHOT:compile
~~~

This is a **meaningful excerpt**, not the full Maven log. It matters more than just looking at `<modules>`: if CLI requests an older API version, Maven can resolve it from the repository instead of switching to the reactor API.

## 13. Local SNAPSHOT Install

Run:

~~~bash
mvn -B -ntp clean install
~~~

The command runs through the lifecycle and installs the parent POM + child artifacts/POMs into the **local Maven repository**. The default path for API typically looks like:

~~~text
~/.m2/repository/org/example/versions/hello-api/1.3.0-SNAPSHOT/
    hello-api-1.3.0-SNAPSHOT.jar
    hello-api-1.3.0-SNAPSHOT.pom
~~~

If `settings.xml` or `-Dmaven.repo.local` is used, the local repository path may differ. `mvn install` **does not automatically publish for teammates**.

Comparison:

- `mvn package`: produces files in `target/`.
- `mvn install`: places artifacts in the local repository on the build machine.
- `mvn deploy`: publishes to the remote repository configured via `distributionManagement`/settings/credentials.

When building the entire reactor from source, a separate `install` is not needed just so CLI can find API within the same reactor.

## 14. Timestamped SNAPSHOTs in a Remote Repository

A remote SNAPSHOT repository may store:

~~~text
org/example/versions/hello-api/1.3.0-SNAPSHOT/
    hello-api-1.3.0-20261110.142530-1.jar
    hello-api-1.3.0-20261110.142530-1.pom
    maven-metadata.xml
~~~

**The timestamp and build number here are illustrative examples only**; no real artifacts are generated in this lesson. In the consumer POM, `1.3.0-SNAPSHOT` is still used as the **baseVersion**, whereas the repository may store **unique timestamped snapshot versions**.

The Maven version-level `maven-metadata.xml` provides snapshot/time/build information and maps artifacts by extension/classifier so the resolver picks the matching file.

This explains why **the same dependency version string** can download a newer binary after the team deploys another SNAPSHOT. Two timestamped builds can come from different source commits or dependencies, so a SNAPSHOT does not carry an immutability contract.

When investigating a build, record the Git commit ID, resolved snapshot timestamp, checksum, remote repository, and CI run ID. Merely noting “used 1.3.0-SNAPSHOT” may not be sufficient.

## 15. Update Policy, -U, and Offline Mode

Illustrative repository configuration snippet:

~~~xml
<repository>
    <id>development-snapshots</id>
    <url>https://repo.example.invalid/snapshots</url>
    <releases><enabled>false</enabled></releases>
    <snapshots>
        <enabled>true</enabled>
        <updatePolicy>daily</updatePolicy>
    </snapshots>
</repository>
~~~

`example.invalid` is a dummy URL for training; do not use it as-is in production. Real repositories are typically configured by the organization in settings/mirrors.

Maven supports policy values such as:

| Value | Meaning |
| --- | --- |
| `always` | Attempts to check for updates per policy every applicable time. |
| `daily` | Checks on a daily cycle. |
| `interval:X` | Checks after X minutes. |
| `never` | Does not auto-update per policy. |

The command:

~~~bash
mvn -B -ntp -U clean verify
~~~

forces Maven to **check for snapshot updates** according to resolver/repository policies; it does not change `<dependency><version>` in the POM and is not guaranteed to bypass every caching layer/mirror.

The command:

~~~bash
mvn -B -ntp -o clean verify
~~~

runs offline; it may use an old cached snapshot if present, or fail if an artifact is missing. `-o` cannot guarantee “the latest remote version”.

**Common mistake:** overusing `-U` to cure a version mismatch between CLI and API. You must fix the GAV or select the right reactor modules, not just increase cache check frequency.

## 16. Why Do SNAPSHOTs Cause Non-Reproducible Builds?

Suppose the remote snapshot repo has two publishes:

~~~text
Build A: hello-api-1.3.0-20261110.100000-1.jar
Build B: hello-api-1.3.0-20261110.160000-2.jar
~~~

The two files may have been built from two different source revisions while sharing the same base GAV `hello-api:1.3.0-SNAPSHOT`. CLI source/POM does not change, yet tests run at different times may use A or B.

In multi-module setups, **version skew** can also happen: core is fetched from a new SNAPSHOT while an integration adapter still uses an old SNAPSHOT, causing API/binary compatibility errors that do not appear when building the entire graph from the same commit.

Ways to reduce risk:

1. Build project dependencies in the same reactor from a single unified source commit.
2. Use `-pl :hello-cli -am` when checking only one downstream module.
3. Record resolved artifacts + checksums in CI.
4. Do not use mutable external SNAPSHOTs for a release requiring auditability.
5. If forced to use a specific snapshot, use intentional version management/timestamp locking and check repository policy.
6. Retain artifact publication/CI provenance to know which source produced each binary.

SNAPSHOTs are useful for rapid development, but **do not replace a reproducible build policy**.

## 17. A Release Repository Must Not Be Arbitrarily Overwritten

Once `hello-api:1.3.0` is published, consumers expect the same coordinates to yield the same binary. A repository manager that allows overwriting releases can create this situation:

~~~text
Machine A: downloads 1.3.0 with checksum X
Machine B: downloads 1.3.0 after overwrite -> checksum Y
Both call the artifact "1.3.0"
~~~

This breaks traceability and rollback. Therefore, the release process should:

- Disable release overwrites/redeploys in the repository manager.
- Fix bugs with a new version, never by replacing bytes at the same GAV.
- Store source tags, artifact checksums, CI run IDs, and license/provenance.
- Verify the JAR, POM, and attached classifiers/sources/javadoc if they are part of the release set.
- Test that a consumer resolves dependencies and parent POM from a clean environment.

**Note:** A release does not automatically become “stable” in quality if tests are missing; immutability is **artifact governance**, not a certification of being bug-free.

## 18. Bump Version Using Versions Maven Plugin

MojoHaus Versions Maven Plugin provides the `versions:set` goal to change the project version and update necessary references according to the plugin's module matching/layout rules.

From the demo root, when the team decides to release `1.3.0`:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:set -DnewVersion=1.3.0 -DgenerateBackupPoms=false
~~~

This command **edits POMs in the working tree**. It does **not** automatically create a Git tag, deploy to a remote repository, or guarantee that every module in every layout was updated perfectly.

After the command, review the target state:

~~~text
root/pom.xml
    <version>1.3.0</version>

hello-api/pom.xml
    <parent><version>1.3.0</version></parent>

hello-cli/pom.xml
    <parent><version>1.3.0</version></parent>
    <dependency><artifactId>hello-api</artifactId>
                <version>${project.version}</version></dependency>
~~~

`${project.version}` in the CLI dependency **stays unchanged** because it will resolve to effective version `1.3.0`. Parent references in child POMs must be updated. If they still read `1.3.0-SNAPSHOT`, release consistency is **not achieved**.

### Separate the POM-Editing Invocation from the Build Invocation

~~~bash
git diff -- pom.xml hello-api/pom.xml hello-cli/pom.xml
mvn -B -ntp clean verify
~~~

Run `versions:set` **first, in a separate Maven invocation**, then run `clean verify`. Maven loads the project model at the start of an invocation and is not guaranteed to reload it automatically after Versions Plugin edits files on disk.

`processAllModules=true` is an option for Versions Plugin when you need to process modules that do not match the default GAV criteria. **Do not enable it indiscriminately** in a reactor with modules using independent versions. Always review the docs for the pinned plugin version and check `git diff`.

### Backup and Rollback

The demo command sets `-DgenerateBackupPoms=false`, so it **does not create `pom.xml.versionsBackup` files**. Do not run `versions:revert` expecting the plugin to find backups that do not exist. Use Git to review/roll back safely according to team workflow; do not run `git reset --hard` on a workspace containing someone else's uncommitted changes.

## 19. Verify the Release Build After Changing Versions

After root and child references have switched to release `1.3.0`, run:

~~~bash
mvn -B -ntp clean verify
~~~

Outputs under default finalName:

~~~text
hello-api/target/hello-api-1.3.0.jar
hello-cli/target/hello-cli-1.3.0.jar
~~~

Linux/macOS:

~~~bash
java -cp "hello-cli/target/hello-cli-1.3.0.jar:hello-api/target/hello-api-1.3.0.jar" org.example.versions.cli.Main
~~~

**Stdout remains exact:**

~~~text
message=Hello, Maven!
~~~

Changing the Maven artifact version does not automatically embed the version into Java runtime output.

Quality gates before publishing: root/child effective versions are correct, inter-module dependency tree is correct, no disallowed external SNAPSHOTs remain, tests pass, release/tag/commit source is identified, and checksums and repository publication policy are ready.

`mvn deploy` is a remote publication action requiring permissions/credentials; this example does not require executing it.

## 20. Bump the Next Development Version

Once release `1.3.0` is finalized, a next development strategy might use `1.4.0-SNAPSHOT`:

~~~bash
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.22.0:set -DnewVersion=1.4.0-SNAPSHOT -DgenerateBackupPoms=false
~~~

Verify again in a separate invocation:

~~~bash
git diff -- pom.xml hello-api/pom.xml hello-cli/pom.xml
mvn -B -ntp clean verify
~~~

Target state of the unified reactor:

~~~text
hello-parent = 1.4.0-SNAPSHOT
hello-api    = 1.4.0-SNAPSHOT
hello-cli    = 1.4.0-SNAPSHOT
hello-cli -> hello-api:1.4.0-SNAPSHOT
~~~

Do not alter the version of a release that has already been tagged/published to simulate next development. The next version should follow the release plan, not an assumption that “Maven auto-increments patch/minor”.

## 21. Maven Release Plugin: How It Differs from versions:set

Release Plugin supports an SCM-integrated release workflow:

- `release:prepare` checks release preconditions such as source/SCM state and snapshot dependencies, transforms project versions, runs configured tests/verify, commits and tags source, and transitions the working copy to the next development version.
- `release:perform` checks out a release tag and builds/deploys according to release configuration.

For unified multi-module builds, an optional configuration is:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-release-plugin</artifactId>
    <version>3.3.1</version>
    <configuration>
        <autoVersionSubmodules>true</autoVersionSubmodules>
    </configuration>
</plugin>
~~~

This is an **optional plugin config snippet**, not part of the demo's runnable POM. `autoVersionSubmodules=true` handles child versions using the same release/development version as the parent in a lockstep release plan.

These commands are **for reference only**; do not run them carelessly on a repository with publish rights:

~~~bash
mvn -B -ntp release:prepare -DdryRun=true
mvn -B -ntp release:prepare
mvn -B -ntp release:perform
~~~

Actual prepare can modify POMs/commit/tag; perform can deploy remote artifacts. A dry run may generate temporary files that need review, but it does not perform actual SCM commits/tags per plugin semantics.

Maven Release Plugin typically checks SNAPSHOT dependencies, especially external ones not yet released; do not bypass this policy just to get a green build. If the team already uses Versions Plugin + custom Git/CI publishing, do not mechanically run Release Plugin afterward and cause a double bump/tag.

## 22. Independent Versions: The project.version Error in Dependencies

Independent model:

~~~text
company-build-parent:3.2.0
hello-api:2.1.0-SNAPSHOT
hello-cli:5.0.0-SNAPSHOT
hello-cli -> hello-api:2.1.0-SNAPSHOT
~~~

If CLI writes:

~~~xml
<dependency>
    <groupId>org.example.versions</groupId>
    <artifactId>hello-api</artifactId>
    <version>${project.version}</version>
</dependency>
~~~

then Maven requests API `5.0.0-SNAPSHOT` because that is **CLI's version**, not API's `2.1.0-SNAPSHOT`.

A more suitable approach in an independent release plan:

~~~xml
<properties>
    <hello-api.version>2.1.0-SNAPSHOT</hello-api.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.example.versions</groupId>
        <artifactId>hello-api</artifactId>
        <version>${hello-api.version}</version>
    </dependency>
</dependencies>
~~~

This is merely an **illustrative snippet of another strategy**; do not replace the unified runnable POM with it. Parent dependencyManagement or a BOM can be used if the organization wants centralized version management. The reactor still requires **exact dependency GAVs**, even when modules share the same aggregator.

## 23. CI-Friendly Versions in Maven 3

Maven 3 specially supports these version placeholders:

~~~text
revision
sha1
changelist
~~~

**CI-friendly alternative** configuration snippet:

~~~xml
<version>${revision}${changelist}</version>
<properties>
    <revision>1.3.0</revision>
    <changelist>-SNAPSHOT</changelist>
</properties>
~~~

The default effective version is `1.3.0-SNAPSHOT`. CI can build an effective release using:

~~~bash
mvn -B -ntp -Drevision=1.3.0 -Dchangelist= clean verify
~~~

In Maven 3 multi-module builds, a child parent version can declare:

~~~xml
<parent>
    <groupId>org.example.versions</groupId>
    <artifactId>hello-parent</artifactId>
    <version>${revision}${changelist}</version>
    <relativePath>../pom.xml</relativePath>
</parent>
~~~

And inter-module dependencies use:

~~~xml
<version>${project.version}</version>
~~~

Per the Maven CI Friendly documentation, do not arbitrarily replace `${project.version}` with `${revision}` in inter-module dependencies. In Maven 3, to **install/deploy a consumable published POM**, the official documentation instructs using **Flatten Maven Plugin** to resolve CI-friendly placeholders, for example with mode `resolveCiFriendliesOnly`.

Reference config snippet (not part of the main demo):

~~~xml
<plugin>
    <groupId>org.codehaus.mojo</groupId>
    <artifactId>flatten-maven-plugin</artifactId>
    <version>1.6.0</version>
    <configuration>
        <updatePomFile>true</updatePomFile>
        <flattenMode>resolveCiFriendliesOnly</flattenMode>
    </configuration>
    <executions>
        <execution>
            <id>flatten</id>
            <phase>process-resources</phase>
            <goals><goal>flatten</goal></goals>
        </execution>
        <execution>
            <id>flatten-clean</id>
            <phase>clean</phase>
            <goals><goal>clean</goal></goals>
        </execution>
    </executions>
</plugin>
~~~

When using it, you must properly configure parent/child inheritance and plugin lifecycle, and verify the published POM from a clean consumer. **Do not treat building with `-Drevision` as having published a release**, nor mechanically mix the CI-friendly strategy with the Versions/Release Plugin workflow. Maven 4 has its own changes regarding version resolution and subprojects; this exercise is targeted at Maven 3.

## 24. External SNAPSHOT Dependencies in a Release

Even if all modules in the reactor have moved to `1.3.0`:

~~~text
hello-cli:1.3.0
  └── hello-api:1.3.0
        └── org.example.common:utils:4.0.0-SNAPSHOT
~~~

an **external SNAPSHOT** still allows builds to download different bytes across different runs.

Before releasing, review:

- Direct project dependencies in each child.
- Resolved transitive graph using Maven Dependency Plugin.
- BOM and `dependencyManagement` versions.
- Build plugin dependencies/extensions per release policy.
- Test-only snapshots if they affect QA reproducibility.
- Repo metadata, update policy, and remote mirrors.

The command:

~~~bash
mvn -B -ntp -pl :hello-cli org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

reveals dependency coordinates, but **does not verify** signed or reproducible binaries by itself. Record resolved artifact checksums and build provenance if auditing is required.

## 25. When Running a Child Standalone, Cache Easily Masks Version Skew

From the root:

~~~bash
mvn -B -ntp -pl :hello-cli -am clean verify
~~~

Maven can build API alongside CLI because API is a reactor dependency of CLI.

However, when entering `hello-cli/` directly and running:

~~~bash
mvn -B -ntp clean verify
~~~

Maven does not automatically assemble the full reactor from root just because CLI has a parent at `../pom.xml`. If the local repo still holds an old cached `hello-api:1.3.0-SNAPSHOT`, CLI may use a binary different from the API source you just edited; if no matching artifact exists, the build may fail.

**Preferred:** build from the aggregator root with `-pl/-am` or establish an explicit install/deploy workflow. Do not assume `-U` will compile source modules you did not select.

## 26. Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| CLI still uses API `1.2.0-SNAPSHOT`. | Old hardcoded dependency version. | Inspect CLI POM and effective dependency tree. |
| `Non-resolvable parent POM` after bump. | Child parent refs or relativePath still have old/wrong version. | Fix parent GAV properly. |
| Root build passes, standalone CLI build fails. | API not in repository, `-am` not used. | Build from root with `-pl :hello-cli -am`. |
| Today's SNAPSHOT differs from yesterday's. | Newer remote timestamped SNAPSHOT. | Inspect metadata, checksum, and source SHA. |
| `-U` does not change API version. | Snapshot update option does not edit POM. | Align dependency GAV per release/version policy. |
| Offline build fails. | Missing cached artifact/plugin. | Ensure cache is populated or run online against proper repo. |
| `mvn install` passes, another machine cannot resolve. | Local install is not remote deploy. | Use release/snapshot repo per policy. |
| Remote rejects redeploying release version. | Release repo is immutable. | Increment version; do not overwrite. |
| `versions:set` only updates some POMs. | Plugin GAV matching/scope differs from expectation. | Review `git diff` and goal options. |
| `versions:set clean verify` does not see new model. | Maven invocation does not reload POM. | Run two separate Maven commands. |
| Release Plugin requires SCM/tag. | SCM-integrated workflow. | Configure SCM and use dry run first. |
| Release blocked by external snapshot. | Mutable dependency violates quality gate. | Switch to release/resolve policy. |
| Maven 3 CI-friendly deployed POM not consumable. | Version placeholders not flattened. | Flatten and test with a clean consumer. |
| Module A and CLI versions differ. | May be valid independent versioning. | Check policy and GAV; do not force equality mechanically. |
| Java version differs from Maven artifact version. | Two independent versioning systems. | Check compiler/toolchain and GAV separately. |

**Investigation order:** root + child effective versions → parent refs → internal GAV → reactor selection → local/remote metadata/cache → source tests and binaries → published POM/tag/checksum.

## 27. Multi-Module Release/SNAPSHOT Checklist

- [ ] Chosen **unified** or **independent** versions with clear rationale.
- [ ] Root parent and child effective versions match the release plan.
- [ ] Child `<parent><version>` points to the correct parent version.
- [ ] Inter-module dependency GAV matches the producer artifact.
- [ ] `${project.version}` is only used when producer and consumer share the same version.
- [ ] Tests and app are runnable from source in a single reactor build.
- [ ] Module-specific builds use `-pl/-am` when upstream source is needed.
- [ ] `dependency:tree` and `help:evaluate` confirm the graph/version.
- [ ] Mutable external SNAPSHOTs are audited before release.
- [ ] `-U`/offline/updatePolicy are properly understood and not used to mask POM mismatches.
- [ ] Release repository has a no-overwrite policy.
- [ ] Source tag, checksum, CI run ID, and artifact version are traceable.
- [ ] `versions:set` is reviewed with Git diff before building further.
- [ ] If using Release Plugin, prepare/perform and SCM/deploy permissions are understood.
- [ ] Maven 3 CI-friendly projects are flattened into a consumable published POM.
- [ ] Java/compiler/plugin versions are not confused with project GAV.
- [ ] Consumer resolution is tested from a clean local repository when publishing externally.
- [ ] Next development version is incremented after release completion.

## 28. Self-Check Questions

1. **Are `1.3.0-SNAPSHOT` and `1.3.0` the same Maven version?** No; they are two distinct GAVs.
2. **Does SNAPSHOT guarantee immutable contents?** No; a remote snapshot repository can publish newer timestamped builds.
3. **Does a release become immutable merely by dropping SNAPSHOT?** No; repository policy is required.
4. **Does simply adding `<module>hello-api</module>` allow CLI to import API?** No; an actual dependency with the right GAV is required.
5. **When should `${project.version}` be used in the CLI dependency?** When API/CLI share the same effective version under a unified strategy.
6. **If API is `2.1.0-SNAPSHOT` and CLI is `5.0.0-SNAPSHOT`, should `${project.version}` be used to reference API?** No; the API's version must be used.
7. **After bumping the root POM, do child parent refs update automatically on disk?** Not without using an appropriate tool/edit; you must verify them.
8. **Does `mvn install` publish to a remote repo?** No; it only installs locally.
9. **How is a timestamped SNAPSHOT resolved?** Via Maven repository metadata and resolver policy.
10. **Does `-U` change dependency versions in the POM?** No.
11. **Does `versions:set` create an SCM tag and deploy a remote release?** No.
12. **Why separate `versions:set` and `verify` into distinct invocations?** Because the Maven project model does not automatically reload after the plugin edits POMs.
13. **Which plugin owns `autoVersionSubmodules`?** Maven Release Plugin.
14. **Which placeholders exist in Maven 3 CI-friendly versions?** `revision`, `sha1`, `changelist`.
15. **Why must Maven 3 CI-friendly builds consider Flatten Plugin when deploying?** So the published POM contains resolved versions that consumers can read.
16. **Does Maven `maven.compiler.release=17` determine SNAPSHOT/release?** No; that is the Java target.
17. **Is a green build enough to publish a release?** No; versions, tests, repository policy, and artifact provenance are also required.

## 29. Official Documentation

- [Apache Maven — Getting Started Guide](https://maven.apache.org/guides/getting-started/index.html) — meaning of SNAPSHOT and artifact versions.
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html) — reactor sorting and `-pl/-am`.
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html) — timestamped SNAPSHOT mapping.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — version, parent, modules, and dependency management.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html) — snapshot/release policies and updatePolicy.
- [Apache Maven — CI Friendly Versions](https://maven.apache.org/guides/mini/guide-maven-ci-friendly.html) — `revision`/`sha1`/`changelist`, multi-module, Flatten Plugin.
- [MojoHaus — Versions Maven Plugin, versions:set](https://www.mojohaus.org/versions/versions-maven-plugin/set-mojo.html) — version-change goal options.
- [MojoHaus — Versions Maven Plugin Usage](https://www.mojohaus.org/versions/versions-maven-plugin/usage.html) — backups and separate invocations.
- [Apache Maven Release Plugin — Prepare Release](https://maven.apache.org/maven-release/maven-release-plugin/usage/prepare-release.html) — release prepare and autoVersionSubmodules.
- [Apache Maven Release Plugin — Introduction](https://maven.apache.org/components/maven-release/maven-release-plugin/) — release prepare/perform.
- [Apache Maven Dependency Plugin — dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — resolved dependency graph.
- [Apache Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html) — effective child project versions.

**Conclusion:** `-SNAPSHOT` is a development version that can be deployed multiple times with remote timestamped snapshots; releases require an immutable repository policy. In multi-module builds, verify synchronized parent/children versions and Maven dependency GAVs; use the reactor to build from source properly, Versions Plugin for reviewed POM edits, Release Plugin for SCM workflows, and Flatten Maven Plugin when publishing Maven 3 CI-friendly versions. Never treat `BUILD SUCCESS` or a JAR filename as sufficient proof of a valid release.
