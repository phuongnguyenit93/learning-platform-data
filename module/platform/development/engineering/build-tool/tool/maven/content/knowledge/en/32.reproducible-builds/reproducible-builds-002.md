# Pinning Wrapper, JDK, Plugin Versions, and Dependency Sets in Maven

## 1. Goal: A Reproducible Build Is More Than "Works on My Machine"

A Java project may build successfully today yet fail or produce a different JAR tomorrow, even though the source code in Git has not changed. Causes can include a different Maven version, different JDK, unpinned Maven plugin versions, dependency ranges, updated `SNAPSHOT`s, repository mirrors, OS environment differences, or automatic timestamps inside the JAR.

A **reproducible build** in the strict sense means: given the same source, build instructions, and specified environment, different parties can produce **byte-for-byte identical artifacts**. This is a stronger goal than a build merely "succeeding" or code running the same way.

To move toward that goal with Maven, **at least four version layers** must be managed:

1. **Maven Wrapper**: locks the exact version of the Maven launcher/distribution used by the team.
2. **JDK**: controls the JDK used to run Maven, compile Java, and execute tests; do not confuse the Java target release with the JDK actually in use.
3. **Maven plugins**: declares versions of Compiler, Surefire, Resources, JAR, Clean, Failsafe, Shade, etc., according to the goals actually invoked.
4. **Dependency graph**: pins direct dependencies, manages transitive versions via BOM/`dependencyManagement`, and avoids uncontrolled dynamic versions.

To achieve **byte-for-byte reproducibility**, you also need to:

- Control file timestamps/ZIP metadata and automatically generated contents.
- Control build profiles, settings, properties, encoding, and OS/locale/time zone where they have an impact.
- Control annotation processors, code generators, toolchains, and external tools.
- Verify artifact hashes across independent builds, rather than just reading `BUILD SUCCESS`.
- Protect the integrity of the Maven distribution/plugins/dependencies and retain build provenance.

This lesson focuses on **pinning the Wrapper, JDK, plugin versions, and dependency set**, and explains how they contribute to reproducibility. Examples use Maven **3.9.9**, Apache Maven Wrapper Plugin **3.3.4**, **JDK 17**, Java 17, JUnit Jupiter, and Maven Enforcer. These pinned versions are **example values**, not claims of the latest releases.

## 2. Repeatable, Reproducible, and Hermetic Differ

| Term | Meaning | Example |
| --- | --- | --- |
| Build success | Maven returns exit code 0 | `mvn package` produces a JAR |
| Repeatable on one machine | Repeating in the same environment gives consistent results | Building twice on an existing CI runner |
| Reproducible byte-for-byte | Same source/instructions/specified environment produce identical artifact bytes | SHA-256 of two JARs match |
| Hermetic build | Build restricts inputs outside the declared set; network/OS side effects are controlled | Building with pinned toolchain and repository mirror/cached inputs |
| Verifiable release | Provides a way to independently verify a published binary against source/build instructions | Rebuilding and comparing digests/artifact contents |

**Do not infer** that "using Maven Wrapper" guarantees byte-identical JARs. The Wrapper only controls the **Maven distribution**. A compiler plugin using system timestamps or a changing `SNAPSHOT` dependency can still produce different binaries.

A matching hash check on the same laptop is also **not sufficient** to prove independent reproducibility, because both builds may share the same local cache, toolchain, or hidden inputs. It is a useful initial check, not a final certificate.

## 3. Why Must the Maven Version Be Pinned?

Maven is a build engine. Different versions can have differences in:

- Maven Core, model building, and dependency resolution.
- Default lifecycle/plugin bindings.
- Multi-module reactor handling, profiles, properties, and error handling.
- Maven Resolver/transport behavior.
- Default reproducible build mechanisms in newer versions.
- Handling of invalid POMs and special dependency graph edge cases.

If developer A uses Maven 3.9.x and the CI runner uses a different version, two `mvn clean verify` invocations **do not necessarily** run the same tools.

**Maven Wrapper** allows a project to declare its desired Maven version itself. The team invokes the same `./mvnw` or `mvnw.cmd` scripts instead of each person using whatever `mvn` happens to be on PATH.

## 4. What Does Maven Wrapper Consist Of?

Basic files in a project with an `only-script` type Wrapper:

~~~text
reproducible-lab/
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
│       └── maven-wrapper.properties
├── pom.xml
└── src/
~~~

- `mvnw`: script for Unix-like shells.
- `mvnw.cmd`: script for Windows.
- `.mvn/wrapper/maven-wrapper.properties`: holds the URL/details of the Maven distribution to execute.
- On startup, the wrapper downloads the Maven distribution if it is not yet cached, then runs the exact specified version.

**Not every Wrapper contains `maven-wrapper.jar`.** The `only-script` type in modern Apache Maven Wrapper only needs scripts and properties, downloading the Maven distribution directly. Other types such as `bin`, `source`, and `script` have their own layout/bootstrap mechanisms.

The Wrapper still requires Java and an environment capable of downloading (or already caching) the distribution. It is not a Java installer.

## 5. Creating a Wrapper Locking Maven 3.9.9

You need Maven preinstalled **once** to initialize the wrapper in a project that does not yet have one:

~~~bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.9 -Dtype=only-script
~~~

In the command above:

- `-N`: skips child modules of an aggregator when you only want to generate the Wrapper at the root.
- `maven-wrapper-plugin:3.3.4:wrapper`: calls a specific plugin version to avoid floating plugin prefix resolution during bootstrap.
- `-Dmaven=3.9.9`: pins the Maven distribution to 3.9.9.
- `-Dtype=only-script`: uses the wrapper implementation that does not require a binary wrapper JAR in the source tree.

After generation, commit the scripts/properties to version control. On Unix-like systems, you may need to ensure executable permissions:

~~~bash
chmod +x mvnw
git add mvnw mvnw.cmd .mvn/wrapper/maven-wrapper.properties
git update-index --chmod=+x mvnw
~~~

These Git commands are **suggested steps in a repository you are authorized to modify**; do not run them arbitrarily on someone else's project. Keep the wrapper files consistent within the same reviewed commit.

### Verifying the Wrapper

Linux/macOS:

~~~bash
./mvnw -version
./mvnw -B -ntp clean verify
~~~

Windows PowerShell:

~~~powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

The Maven version part of the output should show **Apache Maven 3.9.9** if the distribution is right. The Java version part may vary by machine: the Wrapper **does not** lock the JDK.

**Do not manually add `mvnw` to a repo by writing an arbitrary script** and calling it the official Wrapper. Use the Maven Wrapper Plugin or a trusted release source, and inspect the generated files.

## 6. Maven Wrapper Properties Contents

Example `.mvn/wrapper/maven-wrapper.properties`:

~~~properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.9/apache-maven-3.9.9-bin.zip
~~~

The actual file generated by the plugin may contain extra properties; **do not delete properties needed by the project's wrapper implementation** just to match a minimal snippet.

If a project changes `distributionUrl` to another version, the Wrapper will run a different Maven version. Therefore:

- Review this file in code reviews like any other critical build configuration.
- Do not point the URL to an uncontrolled mirror.
- If using an internal repository proxy, verify trusted origin and download policy.
- Do not use a Maven binary from an unknown source URL.

### Preventing Tampering with Checksums

Apache Maven Wrapper supports the property:

~~~properties
distributionSha256Sum=...
~~~

and, when using a wrapper type that requires a wrapper JAR:

~~~properties
wrapperSha256Sum=...
~~~

The `...` here is **explanatory notation only**, NOT a runnable configuration. You must replace it with a **real SHA-256 verified from an official release/trusted distribution source** before adding the property to the file.

- `distributionSha256Sum` verifies the SHA-256 of the downloaded Maven distribution.
- `wrapperSha256Sum` verifies the wrapper JAR when the wrapper type uses a wrapper JAR.
- With `only-script`, there is no wrapper JAR to check with `wrapperSha256Sum`.
- Pinning the version URL **without checksum verification** still leaves the risk of the downloaded binary being replaced at the source or over an insecure link.
- Do not compute a checksum from a binary just fetched from an untrusted source and treat it as proof of supply-chain integrity.

Safety rule: only commit digests verified from a trusted release source and review them when upgrading Maven.

## 7. The Wrapper Does Not Lock the JDK: Two Runtime Layers Must Be Separated

This is the most common mistake:

~~~bash
./mvnw -version
~~~

may print:

~~~text
Apache Maven 3.9.9
Java version: 21.x ...
~~~

even though the project targets Java 17. Because the Wrapper runs Maven 3.9.9 on a JDK **provided by the environment**.

Three distinct concepts:

1. **JDK running Maven**: depends on `JAVA_HOME`/PATH and launcher setup; Maven plugins generally run inside this JVM.
2. **Compiler JDK used for compilation**: defaults to the compiler from the JDK running Maven, though Maven Toolchains or plugin-specific fork/toolchain settings can pick another JDK.
3. **Bytecode/API target**: `maven.compiler.release=17` tells the compiler to use the appropriate Java 17 language/API level. It does not automatically install/switch the JDK running Maven.

Therefore:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

is **not sufficient** to guarantee the build uses JDK 17.

## 8. Locking Java Bytecode/API with `--release`

With a supporting Maven Compiler Plugin, use:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
~~~

or the property:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

The Compiler Plugin passes semantics equivalent to `javac --release 17` when supported by the JDK/compiler. Benefits:

- Restricts Java language features to release 17.
- Restricts visible platform APIs to the selected release according to `javac`.
- Produces a classfile version matching Java 17.

The Java 17 classfile major version is typically **61**. You can verify with:

~~~bash
javap -verbose -classpath target/reproducible-lab-1.0.0.jar dev.learning.repro.App
~~~

Look for the line:

~~~text
major version: 61
~~~

**However:** `--release 17` does not guarantee the same Java compiler build/vendor/patch, the same annotation processor, the same runtime test engine, or the same binary SHA-256. For strict toolchain pinning, the JDK distribution and build environment must be controlled.

## 9. Pinning the JDK Running Maven: Use Enforcer

Maven Enforcer Plugin has the `requireJavaVersion` rule. Example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-enforcer-plugin</artifactId>
    <version>3.6.3</version>
    <executions>
        <execution>
            <id>check-build-toolchain</id>
            <phase>validate</phase>
            <goals>
                <goal>enforce</goal>
            </goals>
            <configuration>
                <rules>
                    <requireJavaVersion>
                        <version>[17,18)</version>
                    </requireJavaVersion>
                </rules>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Meaning:

- The build only accepts a Java version in the range **from 17 inclusive, below 18** when the rule checks the Maven runtime Java version.
- If Maven runs on JDK 21, the rule fails early at `validate`.
- If running on JDK 17.0.4 or 17.0.15, both fall within the range.

**Note:** Range `[17,18)` locks the **major JDK**, not the vendor or patch release. If an organization requires bit-identical artifacts or consistent security patches, it must also pin the exact JDK image/distribution/digest in CI.

To ensure the exact Maven version, Enforcer has a corresponding rule:

~~~xml
<requireMavenVersion>
    <version>[3.9.9]</version>
</requireMavenVersion>
~~~

The notation `[3.9.9]` denotes **exact version 3.9.9** under Maven version range rules. This is an independent layer alongside the Wrapper: the Wrapper helps run the right version; Enforcer **fails** if someone bypasses the Wrapper or uses an unsuitable runtime.

## 10. JDK Toolchains: Compiler Can Differ from Maven Runtime

Some organizations need to run Maven on JDK 21 while using JDK 17 to compile/test a Java 17 module. Maven Toolchains supports selecting a JDK for **toolchain-aware** plugins rather than relying entirely on the JVM running Maven.

Structure of `toolchains.xml` on a build machine (paths are examples and must be replaced with real JDKs):

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<toolchains>
    <toolchain>
        <type>jdk</type>
        <provides>
            <version>17</version>
            <vendor>temurin</vendor>
        </provides>
        <configuration>
            <jdkHome>/opt/jdks/temurin-17</jdkHome>
        </configuration>
    </toolchain>
</toolchains>
~~~

This file usually lives at `~/.m2/toolchains.xml`. This is an **environment configuration**—do not commit personal machine paths into the project.

A POM can request a toolchain via Maven Toolchains Plugin per official documentation. Maven Toolchains Plugin 3.2.0 also has a discovery mechanism and `select-jdk-toolchain` goal; behavior depends on version/configuration.

**Both models are valid, but the choice must be explicit:**

- **Model A — simple for labs:** Maven runtime JDK 17, Compiler Plugin release 17, Enforcer `requireJavaVersion` 17. No toolchains needed.
- **Model B — multi-JDK CI:** Maven runs on a compatible JDK, Toolchains selects JDK 17 for toolchain-aware plugins. Enforcer `requireJavaVersion` for the Maven runtime must be configured appropriately—do not force a JDK 17 runtime if intending to run Maven on JDK 21.

**Warning:** Not every plugin is toolchain-aware. A plugin may continue using the JDK running Maven; check docs, actual `java.home`, and compiler/test logs. Toolchains does not automatically provide exact vendor checksums or control all subprocesses.

## 11. CI Pinning JDK by Image/Digest

In CI, a stronger way to reproduce the environment is using a build image with pinned JDK/Maven:

~~~text
JDK distribution: Temurin 17.x.y (pick a specific version)
OS image: approved SHA-256 digest
Maven: 3.9.9 via Wrapper
Timezone: UTC
Locale: explicitly specified
Architecture: amd64 or arm64 per build matrix
~~~

The `17.x.y` and SHA-256 placeholders above are **checklist templates**, not data to copy verbatim into a running config.

An image tag like `eclipse-temurin:17-jdk` **can change** over time; if you need a truly immutable environment, pin a verified digest and record the full version. At the same time, update JDK versions on a schedule according to security policy; reproducibility does not mean keeping a vulnerable toolchain forever.

### Comparing Assurance Levels

| Mechanism | What Does It Lock? | What Is Not Yet Guaranteed? |
| --- | --- | --- |
| Wrapper 3.9.9 | Maven distribution version | JDK, plugins, dependencies |
| `maven.compiler.release=17` | Java target API/classfile | JDK compiler vendor/patch |
| Enforcer `requireJavaVersion` | Maven runtime major/range | Exact JDK image digest |
| Maven Toolchains | JDK of toolchain-aware plugins | Every process/plugin/OS |
| Pinned CI image digest | Filesystem/toolchain baseline | Network/repository volatility, runtime external inputs |
| Verify JAR SHA-256 | Byte equality for the compared artifact | Independent reproducibility if both builds share hidden inputs |

## 12. Maven Plugin Versions: Where Drift Is Easily Missed

Suppose a POM declares:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
</plugin>
~~~

Without a version here or in effective `pluginManagement`, the build may depend on Maven default lifecycle bindings or plugin version resolution. This is unsuitable if you want to know exact compiler behavior across Maven upgrades.

**Pin the version of every plugin actually used**:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
</plugin>
~~~

Plugins commonly needing attention:

- Maven Clean Plugin (clean lifecycle).
- Maven Resources Plugin (copy/filter resources).
- Maven Compiler Plugin.
- Maven Surefire Plugin (unit tests).
- Maven Failsafe Plugin (integration tests, if used).
- Maven JAR/WAR Plugin (packaging).
- Maven Shade/Assembly Plugin (fat JAR/distribution, if used).
- Maven Source/Javadoc Plugin (attached artifacts, if used).
- Maven Install/Deploy Plugin.
- Maven Enforcer Plugin.
- Code-generation plugins, annotation processing, OpenAPI/Protobuf, or image build plugins used.
- Plugins invoked **directly in CI** such as Dependency/Help/Exec Plugin; use versioned fully-qualified goals or pin in the POM.

A plugin version change can alter generated sources, resources, ZIP entry order, manifest, test runner, or compiler options **even when project dependencies have not changed**.

## 13. `build/plugins` vs. `pluginManagement`

Two POM locations to distinguish:

**Declaring direct plugin execution:**

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-enforcer-plugin</artifactId>
            <version>3.6.3</version>
            <executions>
                <execution>
                    <id>quality-gate</id>
                    <phase>validate</phase>
                    <goals><goal>enforce</goal></goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

**Managing versions/configuration for child modules:**

~~~xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
~~~

In a parent POM:

- `pluginManagement` stores default versions/configurations for plugins when used/bound; **it does not mean every execution declared inside runs automatically**.
- `build/plugins` activates the declared plugin and can be inherited by child modules.
- For `jar` packaging, standard lifecycle plugin goals may be bound by default; `pluginManagement` can supply versions for them.
- For custom goals (such as Enforcer), putting only the version in `pluginManagement` **without activating an execution** does not guarantee the quality gate runs.

In multi-module projects, check `help:effective-pom` on a child module to see actual effective plugin versions/executions.

## 14. Blocking Unpinned Plugin Versions with Enforcer

Enforcer has the `requirePluginVersions` rule. Example added to `<rules>`:

~~~xml
<requirePluginVersions>
    <banMavenDefaults>true</banMavenDefaults>
    <banLatest>true</banLatest>
    <banRelease>true</banRelease>
    <banSnapshots>true</banSnapshots>
</requirePluginVersions>
~~~

Meaning:

- Plugins cannot have floating versions.
- Do not use `LATEST`/`RELEASE` to pick plugins.
- Do not use SNAPSHOT plugins if policy forbids them.
- With `banMavenDefaults=true`, the rule can require the project to declare versions **even for default plugins** inherited from the Maven lifecycle/super POM.

**Be careful when enabling this rule:** it can cause legacy projects to fail because default plugins such as Resources, Clean, Install/Deploy, or site/reporting plugins are not yet pinned. The right fix is **intentionally adding version pins**, not leaving Enforcer permanently skipped.

If `banMavenDefaults=false`, Maven defaults may be accepted per the pinned Maven version; control is weaker, though it can serve as a transitional step. That decision should be documented in the build policy.

## 15. Dependency Set: Inspect Both Direct and Transitive

In a POM:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

this is a **direct dependency** with a specific version.

However, the dependency graph might look like:

~~~text
app
├── framework-A:4.1
│   └── shared-lib:2.0
└── framework-B:5.2
    └── shared-lib:2.1
~~~

Maven **dependency mediation** selects one version according to rules (nearest path wins; on equal depth, earlier declaration usually wins). If a parent/BOM/`dependencyManagement` intervenes, the resolved version can also differ.

**Pinning direct dependencies alone does not always fix all transitive artifacts.** Transitive dependencies may carry ranges/dynamic SNAPSHOTs or change due to managed versions, profiles, exclusions, and repositories.

For better reproducibility:

1. Use explicit release versions for direct dependencies.
2. Use `dependencyManagement` or a version-pinned BOM to coordinate important transitive coordinates.
3. Record the resolved dependency tree and compare it during upgrades.
4. Use Enforcer rules to block ranges/dynamic versions, dependency conflicts, and banned artifacts per policy.
5. Maintain repository immutability and checksum verification.
6. Ensure CI uses the proper profiles/settings/mirrors.
7. Do not rely on an arbitrary local cache to decide which version gets selected.

## 16. `dependencyManagement`: A Single Source of Version Truth

In a POM or parent:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

In a child module:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
    </dependency>
</dependencies>
~~~

When effective `dependencyManagement` provides the version, the consumer does not need to repeat the version under `<dependencies>`; the resolved version can be managed centrally.

**Remember:**

- `dependencyManagement` does not automatically add a dependency to the project.
- It manages version/scope/exclusions under Maven model rules for dependencies that are present.
- Project `dependencyManagement` **does not automatically pin Maven plugin dependencies**; those belong to the separate plugin classpath.
- A project may use multiple BOMs/parents; check precedence/import order/effective POM.
- Do not treat `dependencyManagement` as a cure-all for incompatibilities: new versions must still be tested against other libraries.

## 17. BOM Import to Align a Group of Libraries

A BOM (Bill of Materials) is a POM containing a list of managed dependency versions. It can be imported:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-dependencies</artifactId>
            <version>3.4.2</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

This is a **BOM syntax example** (not part of the runnable lab later), not a requirement that every project use Spring Boot.

Benefits:

- A framework BOM pins versions of libraries tested together.
- Reduces scattered version properties across modules.
- Changing the BOM version becomes a single reviewable/testable update.
- Modules importing the same BOM tend to share an aligned dependency graph.

However, a BOM **does not automatically lock**:

- Maven Wrapper/Maven Core.
- Compiler/plugin versions if the BOM is not a parent configuring plugins.
- JDK vendor/patch and CI environment.
- Any transitive dependencies outside the BOM's scope.
- Runtime dependencies provided by an external server/container.

**Do not mix a release BOM with uncontrolled dependency ranges and assume the graph is completely locked.**

## 18. Why Do Version Ranges, `LATEST`, `RELEASE`, and `SNAPSHOT` Cause Risk?

### Version Range

~~~xml
<version>[1.0,2.0)</version>
~~~

allows the resolver to pick a version from a set based on repository metadata. When the repository gains a new release, a later build can fetch a different version without the source POM changing.

### Dynamic `LATEST`/`RELEASE`

Legacy declarations `LATEST` or `RELEASE` are unsuitable for strict reproducibility; behavior also depends on Maven version/metadata. **Do not use** them for modern release builds.

### `SNAPSHOT`

~~~xml
<version>1.1.0-SNAPSHOT</version>
~~~

is a logical version that can correspond to multiple binary builds. If the SNAPSHOT repository updates, the same source project can resolve a different binary at another point in time.

During active development, SNAPSHOTs have value. For release reproducibility, distinguish clearly:

- SNAPSHOTs may be allowed on development branches.
- Block SNAPSHOT/dynamic dependencies on release branches.
- When a development artifact must be used, record exact artifact identity/checksum and apply repository retention policy.
- Do not treat `-U` or the local Maven cache as a "version lock".

**Maven 3.x does not provide a default universal lockfile equivalent to npm's `package-lock.json`** covering the entire project/plugin/transitive graph. BOMs and explicit pins are important building blocks, but freezing the full graph for auditing usually requires dependency tree/SBOM reports and additional processes.

## 19. Enforcer Rules for Dependency Policy

Add rules to the Enforcer configuration as appropriate:

~~~xml
<rules>
    <dependencyConvergence/>
    <banDuplicatePomDependencyVersions/>
    <requireReleaseDeps/>
    <banDynamicVersions/>
</rules>
~~~

This is an **illustrative rules snippet**, not a mandatory default ruleset for every project.

| Rule | Purpose |
| --- | --- |
| `dependencyConvergence` | All paths to the same dependency should agree on version |
| `requireUpperBoundDeps` | Prevents resolved version from being lower than highest declared requirement per rule |
| `banDuplicatePomDependencyVersions` | Blocks duplicate GA/type/classifier declarations in a POM |
| `requireReleaseDeps` | Disallows SNAPSHOT dependencies when policy requires releases |
| `banDynamicVersions` | Blocks dynamic/range dependency versions per rule |
| `bannedDependencies` | Blocks artifacts/versions forbidden by policy |
| `requirePluginVersions` | Requires plugin versions to be pinned |
| `requireMavenVersion` | Locks Maven runtime version/range |
| `requireJavaVersion` | Locks Java runtime version/range |

**Pay attention to the scope/optional/transitive semantics of each rule.** For example, convergence and `bannedDependencies` have their own options and cannot be assumed to share defaults. Enabling every rule without evaluating the dependency graph can cause false alarms or block an intentional internal SNAPSHOT module.

Quality gates should **fail at `validate`** with clear causes and must not be skipped in release CI.

## 20. Complete POM: Java 17 Project with Pinned Versions

Standalone runnable project:

~~~text
reproducible-lab/
├── pom.xml
├── mvnw
├── mvnw.cmd
├── .mvn/
│   └── wrapper/
│       └── maven-wrapper.properties
└── src/
    ├── main/
    │   └── java/dev/learning/repro/App.java
    └── test/
        └── java/dev/learning/repro/AppTest.java
~~~

Generate the wrapper scripts/properties using the command in Section 5. Source files/POM are shown below.

### 20.1. `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.repro</groupId>
    <artifactId>reproducible-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
        <commons-lang3.version>3.14.0</commons-lang3.version>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons-lang3.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-install-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-deploy-plugin</artifactId>
                <version>3.1.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>enforce-versions</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9.9]</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,18)</version>
                                </requireJavaVersion>
                                <dependencyConvergence/>
                                <banDuplicatePomDependencyVersions/>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Why this POM helps stabilize the build:**

1. Maven must be exactly 3.9.9 when the lifecycle reaches Enforcer.
2. The JDK **running Maven** must be major version 17.
3. Java compiler target `release=17`.
4. UTF-8 encoding is declared.
5. `project.build.outputTimestamp` sets a stable timestamp for plugins supporting reproducible archive output.
6. Direct dependencies use explicit versions via properties.
7. Key Maven plugins of the build and invoked goals have explicit versions.
8. `dependencyConvergence` and `banDuplicatePomDependencyVersions` prevent two classes of graph/model issues.
9. JUnit Jupiter is declared in `test` scope.
10. Exec Plugin is pinned so the application can run via Maven dependency classpath.

**Limitations to state clearly:**

- The POM does not enable `requirePluginVersions` in the baseline, because enabling the rule may require inventorying **every** active default/reporting plugin. You can add the rule after verifying the effective build.
- Although direct dependency versions are pinned, the transitive graph must still be inspected with `dependency:tree`; this is not yet an absolute lockfile.
- Stable timestamps aid archive reproducibility, while bytecode and generated files still depend on JDK/vendor/OS and plugins.
- Do not invoke `mvn deploy` with the lab POM unless you actually configure and are authorized to publish to an appropriate repository. There is no `distributionManagement` in the example.

### 20.2. `App.java`

File `src/main/java/dev/learning/repro/App.java`:

~~~java
package dev.learning.repro;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class App {
    private App() {
    }

    public static String message() {
        return "repro-lab:" + StringUtils.upperCase("stable", Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

**Significance:** uses a real external dependency (Commons Lang 3) at compile/runtime. `Locale.ROOT` makes uppercase conversion independent of the machine's default locale.

The **exact stdout line printed by the program**:

~~~text
repro-lab:STABLE
~~~

### 20.3. `AppTest.java`

File `src/test/java/dev/learning/repro/AppTest.java`:

~~~java
package dev.learning.repro;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void producesStableMessage() {
        assertEquals("repro-lab:STABLE", App.message());
    }
}
~~~

The test verifies a fixed behavioral output. **Test PASS does not prove the JAR is byte-for-byte identical**; the hash comparison later handles a separate part of verification.

## 21. Running the Lab Properly

Assume you have JDK 17 installed and the Wrapper files have been generated and committed.

Linux/macOS:

~~~bash
java -version
./mvnw -version
./mvnw -B -ntp clean verify
~~~

Windows PowerShell:

~~~powershell
java -version
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
~~~

Expected output in essence:

~~~text
Apache Maven 3.9.9
Java version: 17...
...
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
...
BUILD SUCCESS
~~~

These are **expected summary lines**, not a literal transcript; Maven logs include many plugin headers and OS-specific paths.

If the Maven runtime is JDK 21, Enforcer `requireJavaVersion` will FAIL at the `validate` phase; it will not proceed to compiler/tests. If using Maven 3.9.8 or 3.10.x, `requireMavenVersion` will FAIL (if you reach that goal), even when Java 17 is valid.

### Running App via Maven Dependency Classpath

Linux/macOS:

~~~bash
./mvnw -B -ntp exec:java -Dexec.mainClass=dev.learning.repro.App
~~~

Windows PowerShell:

~~~powershell
.\mvnw.cmd -B -ntp exec:java "-Dexec.mainClass=dev.learning.repro.App"
~~~

The application prints:

~~~text
repro-lab:STABLE
~~~

Note that Maven may print additional plugin logs. The stdout above is only **the line printed by `App.main`**.

## 22. Why Not Use `java -jar` with the Lab's JAR?

The POM produces a **plain JAR** and does not set `Main-Class` in the manifest. Moreover, `App` uses `commons-lang3`, which is a separate JAR and is **not automatically embedded** into the main artifact.

Therefore:

~~~bash
java -jar target/reproducible-lab-1.0.0.jar
~~~

is not a runnable command by demo design.

If you want to run via the JDK launcher without going through Maven, the classpath must include **both the application JAR and the `commons-lang3` JAR**:

Linux/macOS with default local repository:

~~~bash
java -cp "target/reproducible-lab-1.0.0.jar:$HOME/.m2/repository/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar" dev.learning.repro.App
~~~

Windows PowerShell with default local repository:

~~~powershell
java -cp "target\reproducible-lab-1.0.0.jar;$HOME\.m2\repository\org\apache\commons\commons-lang3\3.14.0\commons-lang3-3.14.0.jar" dev.learning.repro.App
~~~

Output:

~~~text
repro-lab:STABLE
~~~

Both commands **assume the Maven local repository is at the default location** and the library JAR has already been resolved by Maven. If using a custom `maven.repo.local`, update the path accordingly.

If a project requires a fat JAR or executable JAR, configure the Maven Shade/Assembly Plugin or appropriate packaging, **and pin that plugin's version** to preserve reproducibility.

## 23. `project.build.outputTimestamp`: Stabilizing JAR ZIP Timestamps

A JAR is a ZIP archive. If a plugin writes the current timestamp into entries, two builds from the same source code can still yield binaries with different hashes.

In the Maven POM:

~~~xml
<properties>
    <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

Plugins supporting reproducible build mode, such as compatible versions of Maven archiving plugins, can use that property to assign stable archive entry timestamps.

**Caution:**

- `outputTimestamp` does not automatically control the content of files generated by every plugin.
- A custom plugin might write the current date/user path/Git branch into resources and break byte equality.
- Even with the same timestamp, a different JDK compiler can emit different classfiles.
- Different POM/source revisions naturally produce different artifacts.
- Do not change the timestamp between two builds and expect identical archive hashes.
- Newer Maven versions have default reproducible mode mechanisms based on Maven Core changes, but for the Maven 3.9.9 lab we **set the property explicitly** to avoid relying on default behavior of other versions.

Per official documentation, reproducibility is a collection of **plugin-level behaviors** requiring actual artifact comparison; there is no single Maven flag guaranteeing every plugin produces identical binaries.

## 24. Verifying SHA-256 Across Two Builds

From the project root on Linux/macOS:

~~~bash
./mvnw -B -ntp clean verify
sha256sum target/reproducible-lab-1.0.0.jar
cp target/reproducible-lab-1.0.0.jar /tmp/repro-first.jar

./mvnw -B -ntp clean verify
sha256sum target/reproducible-lab-1.0.0.jar
sha256sum /tmp/repro-first.jar
cmp /tmp/repro-first.jar target/reproducible-lab-1.0.0.jar
~~~

If `cmp` returns exit code 0, the two files have identical content (byte equality). SHA-256 hashes must match when bytes match.

**Do not provide a fake digest as expected output.** The specific SHA-256 value depends on the built artifacts; running the command in your environment generates the real digest.

### Verifying on Windows PowerShell

~~~powershell
.\mvnw.cmd -B -ntp clean verify
Copy-Item "target\reproducible-lab-1.0.0.jar" "$env:TEMP\repro-first.jar"

.\mvnw.cmd -B -ntp clean verify
(Get-FileHash -Algorithm SHA256 "target\reproducible-lab-1.0.0.jar").Hash
(Get-FileHash -Algorithm SHA256 "$env:TEMP\repro-first.jar").Hash
~~~

Compare the two hash strings. If they differ, investigate the source of nondeterminism before concluding the release is reproducible.

**An integrity note:** SHA-256 compares bytes, but **does not itself prove** that the source, Maven distribution, or dependencies are safe. Signatures/provenance/trusted checksum sources are a separate control layer.

## 25. Testing Reproducibility with Maven Artifact Plugin

Apache Maven guides using Maven Artifact Plugin to check build outputs:

~~~bash
./mvnw clean install
./mvnw clean verify artifact:compare
~~~

This is a **command pattern from the official guide**, dependent on plugin goal resolution/configuration of the actual Maven/Artifact Plugin version. In strict CI setups, pin a specific version of Maven Artifact Plugin in the POM or invoke the fully-qualified goal to avoid plugin version drift.

Meaning:

1. The first run builds and installs the artifact as a local reference.
2. The next run builds up to `verify` and compares the artifact against the reference.
3. If they differ, the plugin helps identify mismatched artifacts.

Maven documentation also recommends:

~~~bash
mvn artifact:check-buildplan
~~~

to inspect plugin versions/plans for reproducible build compatibility, and `diffoscope` when inspecting differing artifact contents.

**Limitation:** two builds on the same machine still share the JDK, filesystem, and Maven cache. To verify independent reproducibility, repeat on a clearly described and controlled second build environment and compare binaries.

## 26. Fixing a Build When SHA-256 Mismatches

Root-cause investigation workflow:

1. Record the Maven version of both builds.
2. Record the JDK version/vendor/patch and Java home.
3. Compare effective POM/plugin versions/active profiles.
4. Compare the resolved dependency tree and repository origins.
5. Compare local Maven repository settings/mirror/proxy.
6. Use ZIP listings and `diffoscope` to inspect JAR entry names, order, timestamps, and byte differences.
7. If classfiles differ: check compiler JDK, annotation processing, source generation, and debug paths.
8. If manifest/`pom.properties` differ: check archiver, build properties, and timestamps.
9. If resources differ: check filtering, CRLF/LF, locale, file encodings, and generated files.
10. If a plugin fetches data outside the Maven repository: pin/cache or redesign per policy.
11. Once fixed, run two independent builds and compare again.

**Do not "fix" by ignoring a hash mismatch** when release attestation is the goal; do not blame differences on "build time" without determining which artifact entries actually differ.

## 27. Why Can the Local Maven Cache Hide Issues?

The local repository is typically at:

~~~text
~/.m2/repository
~~~

If two developers use the same GAV but one holds an old snapshot JAR, local results can differ despite identical POMs. When building in CI:

- Cached dependencies speed up builds, but you must understand **cache validity/integrity**.
- Prefer a trusted Maven mirror/proxy, immutable releases, and checksums.
- When testing reproducibility, consider an **isolated local repository** to expose builds relying on manually installed artifacts.
- With offline mode `-o`, the build succeeds only if the Maven distribution (Wrapper) and needed plugins/dependencies are already cached; offline success does not prove cached artifacts have valid provenance.

Example running with an isolated repo on Unix-like systems:

~~~bash
./mvnw -B -ntp -Dmaven.repo.local=/tmp/repro-lab-m2 clean verify
~~~

This repo path applies to Maven artifact resolution **during that run**; it does not change where the Wrapper downloads the Maven distribution into its own wrapper cache. An initially empty isolated repository may require network access to Maven Central or an internal mirror.

### Windows PowerShell

~~~powershell
.\mvnw.cmd -B -ntp "-Dmaven.repo.local=$env:TEMP\repro-lab-m2" clean verify
~~~

Do not delete someone else's entire `~/.m2/repository` just to reproduce a bug; a controlled isolated local repo is safer.

## 28. Capturing the Dependency Graph via Reviewable Reports

Maven Dependency Plugin lets you inspect dependencies:

~~~bash
./mvnw -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

To focus on a dependency scope:

~~~bash
./mvnw -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -Dscope=runtime
~~~

To write a report:

~~~bash
./mvnw -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -DoutputFile=target/dependency-tree.txt
~~~

Save dependency reports/SBOMs for reviews/version updates; however, **do not call that text tree file a lockfile** if actual builds continue resolving dynamic versions from remote metadata.

For larger projects, version-pinned SBOM plugins and vulnerability/license checks can be used, with a release process that compares generated reports. An SBOM describes components/provenance; it does not replace configuring Maven versions and repository immutability.

### Effective POM

~~~bash
./mvnw -B -ntp help:effective-pom -Doutput=target/effective-pom.xml
~~~

Effective POM shows versions inherited from parent/BOM/`pluginManagement`, though if using an unversioned `help` goal, plugin version resolution is a separate input. In strict CI, use the fully-qualified Help Plugin goal with an approved version.

## 29. Other Causes Beyond the Four Version Layers

Even after pinning Wrapper/JDK/plugins/dependencies, these inputs can still make binaries differ:

| Input | Drift Example | Risk Mitigation |
| --- | --- | --- |
| OS line endings | Windows CRLF, Linux LF | Normalize sources/resources in Git, controlled filtering |
| Charset | Different default charset | Declare UTF-8, check tool-specific encodings |
| Locale | Case conversion using default locale | Use `Locale.ROOT` or explicit locale where appropriate |
| Timezone | Timestamps generated from local time | UTC, fixed build timestamps |
| Current clock | `LocalDateTime.now()` written to resource | Avoid nondeterministic generated metadata |
| Working directory | Absolute paths embedded in outputs | Avoid embedding paths, use reproducible plugin config |
| Username/hostname | BuildInfo includes builder's name | Record only stable/permitted info |
| Git state | Dirty tree, uncommitted files | Build from clean tagged commit, record commit |
| Code generator | Downloading unpinned schema/CLI | Pin generator version/input checksum |
| Annotation processing | Processor updates | Pin annotation processor versions and execution JDK |
| File enumeration | Unsorted directory iteration | Sort deterministically |
| Platform architecture | OS-specific native dependencies | Matrix build per target platform |
| Network source | API/server returns fresh data | Do not fetch unversioned dynamic data during build |
| Maven settings | Different mirrors/profiles | Explicit CI config, do not hardcode secrets in Git |

Binary reproducibility is limited by the weakest link in the input chain. A team must **actually run artifact comparisons**, not just tick a checklist.

## 30. Wrapper and Maven Properties: Do Not Confuse `.mvn` Paths

Different files serve different roles:

~~~text
.mvn/wrapper/maven-wrapper.properties
.mvn/maven.config
.mvn/jvm.config
~/.m2/settings.xml
~/.m2/toolchains.xml
pom.xml
~~~

- `maven-wrapper.properties`: Maven distribution URL/version and checksum.
- `.mvn/maven.config`: project default Maven command-line options; can hold consistent flags, should not hold secrets.
- `.mvn/jvm.config`: JVM options used when running Maven per launcher support.
- `~/.m2/settings.xml`: Maven user settings, mirrors, proxies, credentials, local repo, and profiles.
- `~/.m2/toolchains.xml`: maps JDK toolchains and installation paths.
- `pom.xml`: project model, plugins/dependencies/lifecycle.

**Do not put a developer's JDK installation path into Maven Wrapper properties** to pretend to lock the JDK: Wrapper and Toolchains/environment config serve two different purposes.

## 31. Distinguishing the JDK Running Tests from the Bytecode Target

Model:

~~~text
JDK 17 runs Maven
        |
        +-- Compiler Plugin --release 17 -> classfile major 61
        |
        +-- Surefire Plugin -> fork JVM/test runtime per configuration
        |
        +-- Jar Plugin -> ZIP artifact
~~~

If Maven runs on JDK 17 and Surefire uses the default runtime in the lab, tests run on a JDK 17-compatible JVM. In real projects, however, Surefire can configure `jdkToolchain` or a different fork; verify actual test logs when needed.

When CI runs Maven on JDK 21 while the compiler toolchain uses 17, Enforcer `requireJavaVersion [17,18)` will block the build based on the **Maven runtime JDK**, even if the compiler uses 17. If this is an intentional design, adjust the Enforcer policy for the **Maven launcher** and use toolchain selection to pin compiler/test JDKs separately.

**Do not arbitrarily relax Enforcer requirements** just because a local machine has JDK 21; decide on a consistent toolchain policy.

## 32. Multi-Module: Which Parent Should Hold Versions?

Suppose:

~~~text
platform/
├── pom.xml              packaging pom
├── core/pom.xml          jar
└── app/pom.xml           jar
~~~

Most common setup:

1. Wrapper at the platform root; CI runs `./mvnw` from the root.
2. Parent POM sets `maven.compiler.release`, `project.build.outputTimestamp`, and version properties.
3. Parent `dependencyManagement` pins shared library versions.
4. Parent `pluginManagement` pins shared plugin versions.
5. Enforcer Plugin execution in `build/plugins` is inherited by child modules if the policy applies to all.
6. Child POMs declare the dependencies/plugins they actually use, avoiding unnecessary custom version overrides.
7. CI builds **the right reactor selection**; `-N` only checks the root POM, not all child projects.

**Do not confuse**: a parent having `<modules>` only lists modules—it does not put `core` onto `app`'s classpath; child dependencies must be declared properly.

When building `app` specifically along with modified reactor dependencies:

~~~bash
./mvnw -B -ntp -pl :app -am clean verify
~~~

When building/testing all modules:

~~~bash
./mvnw -B -ntp clean verify
~~~

**A shared Wrapper and parent POM reduce drift**, though child profiles/overrides must still be reviewed.

## 33. Negative Test: Intentionally Using the Wrong JDK

With the lab POM:

~~~xml
<requireJavaVersion>
    <version>[17,18)</version>
</requireJavaVersion>
~~~

Suppose you run Maven from JDK 21:

~~~bash
./mvnw -B -ntp validate
~~~

Enforcer must report a `requireJavaVersion` violation and fail the build at `validate`.

That is the **desired** behavior of a quality gate: do not silently produce artifacts using an out-of-policy toolchain.

### How to Fix

- Set an installed and verified JDK 17 in `JAVA_HOME`/PATH for the Maven launcher.
- Or use a pinned JDK 17 CI image.
- Or if Maven runtime is intentionally JDK 21 while the compiler toolchain is 17, design the Toolchains/Enforcer policy properly and verify each plugin.
- Do not permanently remove `requireJavaVersion` just to make a job green.

**Do not set a dummy `JAVA_HOME` value**: only use the actual path of JDK 17 on the host.

## 34. Negative Test: Intentionally Using the Wrong Maven Version

The Wrapper targets Maven 3.9.9; the POM has:

~~~xml
<requireMavenVersion>
    <version>[3.9.9]</version>
</requireMavenVersion>
~~~

If a developer bypasses `mvnw` and invokes a different `mvn` on PATH, Enforcer can FAIL.

This illustrates **Wrapper + Enforcer working together**:

- The Wrapper conveniently provides the exact version.
- Enforcer ensures other versions do not slip past the quality gate.

CI should invoke `./mvnw`/`mvnw.cmd`; Enforcer is an additional guardrail, not a Maven installer.

## 35. Negative Test: Changing a Dependency Version

In the lab POM, change:

~~~xml
<commons-lang3.version>3.14.0</commons-lang3.version>
~~~

to another **valid release version**, then rebuild. The Java code may still print:

~~~text
repro-lab:STABLE
~~~

and the JAR hash **does not necessarily** change: a normal main application JAR contains **application code**, not an embedded Commons Lang. Since the bytecode of class `App` referencing the library API can be identical across two versions, the main JAR can remain byte-identical even though the runtime resolved dependency differs.

This is a **very important point**:

**Matching SHA-256 hashes of a plain JAR do not prove identical dependency graphs or runtime classpaths.**

To fully verify release inputs, you must control all of:

- Main artifact hash.
- Effective dependency graph/BOM versions.
- Runtime dependencies/distribution.
- Parent/settings/plugin versions.
- Binary/SBOM/provenance of the published release.

A fat JAR that embeds dependencies has different hash-change characteristics than a plain JAR; do not apply one conclusion across all packaging strategies.

## 36. Handling Duplicate Dependencies and Convergence

When a project has:

~~~text
app
├── helper-a:1.0 → api:2.0
└── helper-b:2.0 → api:2.1
~~~

Maven picks an `api` version via mediation; Enforcer `dependencyConvergence` will report when paths disagree.

However, convergence **does not automatically resolve**:

- Duplicate declarations with the same GA/type/classifier in a POM.
- Two JARs with different coordinates containing the same fully-qualified class.
- Artifacts/versions with security vulnerabilities.
- Unpinned plugin dependencies.
- `SNAPSHOT` contents changing over time.

Separate rules/tools are needed: `banDuplicatePomDependencyVersions`, `bannedDependencies`, MojoHaus Extra Enforcer Rules `banDuplicateClasses`, vulnerability scanning, SBOMs, and plugin version policies.

**Do not "fix" every error by adding overly broad `<excludes>*</excludes>`** in convergence rules. The broader the exceptions, the less meaningful the quality gate becomes.

## 37. When Should Both Wrapper Distribution and Dependencies Be Hashed?

There are two goals:

**Integrity of build tools**: a project can record a valid SHA-256 of the Maven distribution in Wrapper properties; CI images are also digest-pinned.

**Integrity of resolved artifacts**: Maven/Resolver/repository managers provide checksum and metadata mechanisms; release pipelines should use trusted repositories, immutable releases, signature/provenance policies, and avoid artifact uploads from untrusted sources.

Simply writing:

~~~text
maven=3.9.9
commons-lang3=3.14.0
~~~

does not guarantee that file bytes downloaded from mirror A and mirror B are the same binary. Version pinning must go hand in hand with repository governance.

**Be careful when generating checksums**: hashing a file you just downloaded can help detect subsequent changes, but confirming authenticity requires a digest/signature from a trusted source or verified artifact provenance.

## 38. Release Builds vs. Development Builds Differ in Policy

Development:

- May allow SNAPSHOTs for cross-team integration testing.
- Caching speeds up local builds.
- May allow preview Maven/JDK in separate branches.
- May allow reviewed plugin experiments.

Release:

- Pin Maven Wrapper/JDK/plugin versions.
- Pin all relevant release dependencies and BOM versions.
- Ensure proper snapshot/range policies, avoiding floating inputs.
- Build on a clean source revision in a controlled CI image.
- Generate and store checksums/SBOM/provenance.
- Run tests/integration/packaging validation.
- Publish immutable release coordinates.
- Verify the artifact can be independently rebuilt.

**Do not apply an exceptionless SNAPSHOT ban across all branches** if the development workflow genuinely depends on snapshot artifacts; cleanly separate profiles/CI policies while enforcing strict rules for releases.

## 39. CI Workflow: Steps Worth Recording

A reliable pipeline can:

~~~text
Checkout immutable commit/tag
          |
          v
Set CI JDK 17 image (pinned digest)
          |
          v
Verify ./mvnw and Maven distribution checksum
          |
          v
./mvnw -version
          |
          v
./mvnw -B -ntp clean verify
          |
          +-- Enforcer: Maven/JDK/Dependency policy
          +-- Compiler: release 17
          +-- Surefire: unit tests
          +-- Jar: fixed output timestamp
          |
          v
Record JAR SHA-256 + dependency tree/SBOM
          |
          v
(Optional) independent rebuild and compare
          |
          v
Publish artifact with provenance
~~~

**Do not rely on directly invoked plugin goals without pinning versions**. For example, to export the dependency tree in CI, call the fully-qualified goal:

~~~bash
./mvnw -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree -DoutputFile=target/dependency-tree.txt
~~~

If the pipeline uses generated code/protobuf, also pin generator/plugin versions and input schemas/tool binaries. If the pipeline builds container images, pin base image digests and control layer metadata with the corresponding tools.

## 40. Checklist Before Calling a Build "Reproducible"

- [ ] Wrapper scripts/properties are in Git and reviewed.
- [ ] Wrapper uses a pinned Maven version, e.g., 3.9.9.
- [ ] Maven distribution checksum has a real value from a trusted source and is verified.
- [ ] Team uses `./mvnw` or `mvnw.cmd`, not arbitrary `mvn`.
- [ ] JDK Maven runtime version/range is checked via Enforcer or CI.
- [ ] JDK vendor/patch/container image is pinned if the release requires an exact environment.
- [ ] `maven.compiler.release` is explicitly declared.
- [ ] If Toolchains are used, compiler/test plugins actually pick up the intended toolchain.
- [ ] Maven Compiler/Surefire/Resources/JAR/Clean versions are pinned.
- [ ] Plugin versions for goals invoked directly in CI are also pinned.
- [ ] If using Enforcer `requirePluginVersions`, default lifecycle plugins are fully inventoried.
- [ ] Direct dependencies have explicit or managed versions.
- [ ] BOM/`dependencyManagement` versions are pinned and reviewed.
- [ ] No ranges/`LATEST`/`RELEASE`/`SNAPSHOT` outside allowed policy.
- [ ] Resolved dependency tree is saved/compared on significant changes.
- [ ] Test/integration plugins and code generators have pinned versions.
- [ ] Active profiles and Maven settings/mirrors are controlled.
- [ ] Repository releases are immutable, and checksums/provenance are verified.
- [ ] Encoding/locale/timezone are explicitly set where they affect output.
- [ ] `project.build.outputTimestamp` has a fixed value or equivalent reproducible mode is used.
- [ ] No random timestamps/hostname/current path are embedded in generated files.
- [ ] Clean/immutable source revision is recorded.
- [ ] JAR/ZIP hashes are compared across builds.
- [ ] Do not conclude runtime dependency graphs match solely because plain JAR hashes match.
- [ ] Independent rebuild verification is performed when preparing critical releases.
- [ ] Hash mismatches are diagnosed with `diffoscope`/artifact comparison.
- [ ] CI logs record Maven/JDK/build image versions and artifact SHA-256s.
- [ ] Versions are upgraded on a security schedule with regression testing.
- [ ] Team distinguishes bit-identical artifacts from functional equivalence.
- [ ] Do not delete another person's Maven cache when investigating drift.

## 41. Common Issues and How to Handle Them

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Local passes, CI fails on Java API | Runtime/compile JDK mismatch | Pin CI JDK, `release`, Enforcer |
| Wrapper runs right Maven but wrong Java | Wrapper does not install JDK | Configure `JAVA_HOME`/CI image/Toolchains |
| Maven 3.9.9 Wrapper yet IDE uses another Maven | IDE bypasses Wrapper | Point IDE to Maven Wrapper |
| Plugin version drifts upward | Missing plugin version pin or using `LATEST` | Declare explicit plugin version |
| Parent has `pluginManagement` yet Enforcer doesn't run | Plugin not activated | Put Enforcer in `build/plugins` and bind execution |
| Dependency graph differs between two builds | Different ranges/SNAPSHOT/metadata/repo | Pin versions, BOM, mirror, scan tree |
| Maven build succeeds yet JAR hash differs | Timestamp/manifest/generated resource | `outputTimestamp`, `diffoscope`, fix generator |
| JAR hash matches yet app runtime differs | Plain JAR does not bundle transitive deps | Compare dependency tree/runtime classpath |
| `./mvnw` on Linux Permission denied | Script not executable | Commit executable bit and `chmod +x mvnw` |
| Windows cannot run `./mvnw` | Shell does not use Unix script | Use `.\mvnw.cmd` |
| Wrapper fails to download distribution | Network/proxy/checksum/URL | Check trusted URL, proxy, and checksum |
| `-o` offline fails | Cache missing plugin/dependency/distribution | Populate cache from trusted repos |
| Enforcer Java 17 fails when running Maven 21 | `requireJavaVersion` checks runtime JDK | Pick consistent runtime/Toolchains policy |
| `requirePluginVersions` fails many plugins | Lifecycle defaults unpinned | Add versions, do not skip long-term |
| ZIP entry timestamps change | Archiver plugin not using reproducible mode | Upgrade plugin, `outputTimestamp` |
| JAR differs on Windows vs. Linux | Newlines/encoding/file iteration | Normalize resources and test cross-platform |
| JAR differs between two CI jobs | Different build image/locale/timezone | Pin image digest and environment |
| Flaky test failures | Locale/timezone/order/external services | Isolate tests and remove nondeterminism |
| Dependency tree shows parent only, not child | Goal run on wrong project | Use `-f` or `-pl` for target module |
| Pinned SNAPSHOT yet binary changes | SNAPSHOT is a mutable logical version | Use releases/immutable artifacts with digests |
| Republished same GAV yet binary differs | Release repository allows overwrite | Enforce immutability/versioning |
| CI compares before/after hashes in same cache | Not independent in inputs | Run second rebuild in fresh controlled env |
| Maven plugin reads system clock | Plugin not reproducible | Upgrade/configure plugin or remove timestamp |
| Build uses credentials outside CI | Different settings | Secret manager, explicit settings/profiles |

## 42. Exercises with Answers

1. **What does the Wrapper pin?**  
   **Answer:** Maven distribution/version and the launcher mechanism for the project.

2. **Does the Wrapper automatically install JDK 17?**  
   **Answer:** No.

3. **Command in this lesson to generate a Wrapper pinned to Maven 3.9.9?**  
   **Answer:** `mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.9 -Dtype=only-script`.

4. **With an `only-script` Wrapper, is committing `maven-wrapper.jar` required?**  
   **Answer:** No; this implementation does not require a wrapper JAR.

5. **Which file stores the Maven distribution URL?**  
   **Answer:** `.mvn/wrapper/maven-wrapper.properties`.

6. **Which checksum property verifies the Maven distribution?**  
   **Answer:** `distributionSha256Sum`.

7. **Should you enter `distributionSha256Sum=...` literally?**  
   **Answer:** No; a real SHA-256 hash verified from a trusted source is required.

8. **How does the Maven runtime JDK differ from compiler `release`?**  
   **Answer:** Runtime executes Maven/plugins; `release` selects the Java API/classfile target.

9. **Does `maven.compiler.release=17` guarantee Maven runs on JDK 17?**  
   **Answer:** No.

10. **Enforcer rule that locks Maven runtime?**  
    **Answer:** `requireMavenVersion`.

11. **Enforcer rule that locks Java runtime?**  
    **Answer:** `requireJavaVersion`.

12. **Does `[17,18)` pin an exact JDK patch?**  
    **Answer:** No, only the range for major version 17.

13. **What do Toolchains help with?**  
    **Answer:** Selecting a JDK for toolchain-aware plugins, potentially different from the Maven runtime.

14. **Which plugin compiles Java code?**  
    **Answer:** Maven Compiler Plugin.

15. **Which plugin runs the lab's unit tests?**  
    **Answer:** Maven Surefire Plugin.

16. **Does `pluginManagement` automatically execute every plugin?**  
    **Answer:** No; it manages versions/configuration when plugins are used.

17. **Which rule detects plugins missing a version?**  
    **Answer:** `requirePluginVersions`.

18. **Which `type`/`scope` does a BOM import use in Maven 3?**  
    **Answer:** `type=pom` and `scope=import` in `dependencyManagement`.

19. **Does `dependencyManagement` automatically add dependencies?**  
    **Answer:** No.

20. **Does Maven 3 have a default dependency lockfile covering all plugins/transitive versions like npm?**  
    **Answer:** No.

21. **Is version range `[1.0,2.0)` good for strict reproducibility?**  
    **Answer:** No; it can resolve different versions when repository metadata changes.

22. **Is a `SNAPSHOT` guaranteed to have an immutable binary?**  
    **Answer:** No; a logical `SNAPSHOT` version is typically mutable.

23. **Which rule checks that dependency paths converge?**  
    **Answer:** `dependencyConvergence`.

24. **Which plugin inspects the resolved dependency tree?**  
    **Answer:** Maven Dependency Plugin, goal `tree`.

25. **Which property helps fix ZIP timestamps?**  
    **Answer:** `project.build.outputTimestamp` with supporting plugins.

26. **Does an identical JAR SHA-256 prove an identical runtime dependency graph?**  
    **Answer:** No, especially for a plain JAR that does not bundle dependencies.

27. **How do you verify byte equality of two builds?**  
    **Answer:** Compare artifact bytes or SHA-256 across two builds, then run an independent rebuild when needed.

28. **Which tool inspects deep differences inside ZIP/JAR files?**  
    **Answer:** `diffoscope`.

29. **What is the usual Java 17 classfile major version?**  
    **Answer:** 61.

30. **What is the stdout line from `App.main` in the lab?**  
    **Answer:** `repro-lab:STABLE`.

31. **Why not run `java -jar` with the lab's plain JAR?**  
    **Answer:** There is no `Main-Class` and runtime dependency `commons-lang3` is not embedded.

32. **How can the default locale break build output?**  
    **Answer:** Generated text casing or date/number formatting may differ.

33. **Why is `Locale.ROOT` used in `App`?**  
    **Answer:** To keep uppercasing independent of the default locale.

34. **Does a clean build with the same local cache prove independent reproducibility?**  
    **Answer:** No; hidden inputs are still shared.

35. **What is the ultimate principle of reproducible builds?**  
    **Answer:** Pin tools/plugins/dependencies, control the environment, and **verify actual artifact bytes/provenance**.

## 43. Official Documentation and Further Learning

- [Apache Maven Wrapper](https://maven.apache.org/tools/wrapper/): Wrapper purpose, distribution types, scripts, checksum properties.
- [Apache Maven Wrapper Plugin — wrapper:wrapper](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/wrapper-mojo.html): flags `maven`, `type`, distribution URL, SHA-256.
- [Apache Maven Wrapper Plugin — Usage](https://maven.apache.org/tools/wrapper/maven-wrapper-plugin/usage.html): Wrapper variants and initialization.
- [Apache Maven — Configuring for Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): `project.build.outputTimestamp`, buildplan, `artifact:compare`, `diffoscope`.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): mediation, BOM, `dependencyManagement`, scopes.
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html): JDK Toolchains, Maven runtime vs. compiler.
- [Apache Maven Toolchains Plugin](https://maven.apache.org/plugins/maven-toolchains-plugin/): toolchain selection/discovery.
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): `maven.compiler.release` and JDK/compiler semantics.
- [Apache Maven Enforcer Plugin](https://maven.apache.org/enforcer/maven-enforcer-plugin/): build policy gates.
- [Enforcer — Require Maven Version](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html): Maven runtime range policy.
- [Enforcer — Require Java Version](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html): JDK runtime range policy.
- [Enforcer — Require Plugin Versions](https://maven.apache.org/enforcer/enforcer-rules/requirePluginVersions.html): `banMavenDefaults`, banned dynamic plugin versions.
- [Enforcer — Dependency Convergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html): graph conflicts.
- [Enforcer — Ban Dynamic Versions](https://maven.apache.org/enforcer/enforcer-rules/banDynamicVersions.html): avoiding version ranges/SNAPSHOTs per policy.
- [Enforcer — Require Release Dependencies](https://maven.apache.org/enforcer/enforcer-rules/requireReleaseDeps.html): banning snapshot dependencies in releases.
- [Apache Maven Dependency Plugin — tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): resolved dependency tree.
- [Apache Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/): archive packaging and reproducibility options.
- [Apache Maven — Maven Settings Reference](https://maven.apache.org/settings.html): mirrors, repositories, local cache, credentials.

**Conclusion:** A reproducible build does not come from a single configuration file. **Maven Wrapper** ensures everyone uses the same Maven; **JDK/Toolchains + compiler release** stabilize the environment and Java target; **plugin versions** stabilize build logic; **BOM/`dependencyManagement`/Enforcer** control the resolved dependency graph. Afterward, you must still control timestamps, profiles, repositories, and generated files, and verify artifact SHA-256s—ideally through independent rebuilds.
