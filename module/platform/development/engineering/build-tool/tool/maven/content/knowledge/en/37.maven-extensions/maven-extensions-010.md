# Registering Extensions Properly and Managing Versions in Maven

**A Maven extension is code loaded into the build system to extend Maven—not an application Java library and not an ordinary plugin goal.** An extension can add Maven components, enhance lifecycles, provide transport/packaging support, or integrate with a build cache. A wrong configuration or incompatible version can cause Maven to fail at startup—before reading the full POM or running unit tests.

This lesson belongs to **Extending Maven**, focusing on two practical decisions: **registering the extension in the right place** and **governing versions, compatibility, and rollbacks**. The lab uses **Maven 3.9.x, Java 17, and Apache Maven Build Cache Extension 1.3.0**, an official Apache release. Through a runnable example with POM, Java source, JUnit tests, and deterministic stdout, we examine core extensions in `.mvn/extensions.xml`, build extensions in `pom.xml`, and plugin-provided extensions with `<extensions>true</extensions>`, while covering Maven/JDK versions, repositories, classloaders, security, CI, multi-module builds, and common errors.

**Core principles:** declare extensions only when needed; follow the publisher's docs on **core** vs. **build** registration; pin explicit `groupId:artifactId:version` coordinates; never slap `<extensions>true</extensions>` onto every plugin; never mistake a Maven cache hit for proof that tests just executed; and always maintain a simple rollback path.

## 1. Distinguishing Extensions, Plugins, and Project Dependencies

| Component | Where Declared | Role |
| --- | --- | --- |
| Java dependency | `pom.xml / dependencies` | Java compile/runtime/test classpath by scope |
| Maven plugin | `pom.xml / build/plugins` | Runs goals/Mojos in lifecycle or CLI |
| Plugin management | `build/pluginManagement` | Manages default versions/config for plugins when used |
| **Core extension** | `.mvn/extensions.xml` | Loaded early into the Maven Core extension realm |
| **Build extension** | `pom.xml / build/extensions` | Loaded later per project model |
| **Plugin-provided extension** | `pom.xml / build/plugins/plugin/extensions=true` | Activates extension components supplied by a plugin |
| Maven Wrapper | `mvnw`, `mvnw.cmd`, `.mvn/wrapper` | Pins the Maven distribution; **does not install extensions** |
| Maven settings | `settings.xml` | Mirrors, repositories, proxies, credentials, profiles |

Everyday goals like `compiler:compile`, `surefire:test`, and `jar:jar` are plugin operations. You do not need an extension to compile Java, run JUnit, package JARs, or add dependencies. You need an extension when altering **Maven runtime or build lifecycle machinery** through a publisher-supported mechanism.

A Java library dependency:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.0</version>
    <scope>test</scope>
</dependency>
```

puts the JUnit API/Engine on the test classpath. It **does not** turn JUnit into a Maven core extension. Conversely, placing `maven-build-cache-extension` under `<dependencies>` does not enable build caching and clutters the project classpath.

### 1.1. Why Do Extensions Need Tighter Governance Than Regular Dependencies?

Extensions can load into the Maven process **immediately at startup** and execute code with the build account's permissions. They can interact with repository credentials, the filesystem, plugin configuration, and build artifacts. A Maven Core API incompatibility can prevent even `mvn validate` or `mvn help:effective-pom` from starting.

Do not use extension JARs from untrusted sources, do not manually drop binaries into a global installation, do not let CI run an undeclared version that differs from developers, and do not ignore CVEs/changelogs of dependencies pulled in by extensions.

## 2. Core Extensions vs. Build Extensions Differ in Load Timing

Apache Maven distinguishes **Core Extensions** and **Build Extensions**:

```text
Maven launcher / startup
         |
         v
Detect .mvn/extensions.xml
         |
         v
Resolve + load core extensions
         |
         v
Read/build project models: POM, parent, modules, profiles
         |
         +--> load build/plugin extensions as appropriate
         |
         v
Construct execution plan and run lifecycle goals
```

This is a **conceptual** diagram; exact ordering across settings, model builder, and components depends on Maven's implementation. The key distinction confirmed by Apache is: **core extensions load early; build extensions load late**.

| Question | Core Extension | Build Extension |
| --- | --- | --- |
| When loaded? | Startup, before full POM processing | When building the project model |
| Where declared? | `.mvn/extensions.xml` | `<build><extensions>` or plugin `extensions=true` |
| Classloading | Core extension classloader/realm | Project/plugin extension realms |
| Can affect bootstrap? | Yes, depending on the extension | Cannot replace early-loading core hooks |
| Pin version? | `<extension><version>` in descriptor | Extension/plugin version in POM |
| Best fit? | Early Maven hooks/caching | Project-specific packaging/transport/extension components |

**Do not swap them arbitrarily:** a publisher may support only one mode, or support both while preferring one. For **Apache Maven Build Cache Extension 1.3.0**, docs allow declaration in either `.mvn/extensions.xml` or `pom.xml / build/extensions`, while **recommending the core descriptor** for Maven API access.

## 3. Declaring a Core Extension Properly in `.mvn/extensions.xml`

Project layout:

```text
my-project/
├── .mvn/
│   └── extensions.xml
├── pom.xml
└── src/
```

`.mvn/extensions.xml` follows the Maven Core Extensions Descriptor format. With a real extension:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<extensions xmlns="http://maven.apache.org/EXTENSIONS/1.1.0"
            xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
            xsi:schemaLocation="http://maven.apache.org/EXTENSIONS/1.1.0 https://maven.apache.org/xsd/core-extensions-1.1.0.xsd">
    <extension>
        <groupId>org.apache.maven.extensions</groupId>
        <artifactId>maven-build-cache-extension</artifactId>
        <version>1.3.0</version>
    </extension>
</extensions>
```

This is a **runnable configuration**, not a placeholder. The artifact is published by Apache Maven under `org.apache.maven.extensions:maven-build-cache-extension:1.3.0` and requires **Maven 3.9.0+**. Java 17 in this lab is a requirement of the **project source/Compiler Plugin**; also check the extension's own runtime requirements in its documentation when deploying elsewhere.

### 3.1. Resolution and Loading Mechanism

When invoking:

```bash
mvn -B clean verify
```

Maven locates the project-root `.mvn/extensions.xml`, reads the pinned GAV, resolves the JAR and transitive dependencies using Maven Resolver/repository settings, and loads the extension. If coordinates are missing, the repository returns 401/403, proxy/truststore fails, or the extension is incompatible with Maven Core, the invocation can **fail very early** before even `validate`.

Conceptual flow:

```text
mvn command
  -> Maven bootstrap
  -> project .mvn/extensions.xml
  -> extension artifact G:A:V (+ dependencies)
  -> extension classloader/components
  -> project POM and lifecycle
  -> compiler / surefire / jar goals
```

**Do not** copy the JAR into `src/main/resources` expecting Maven to load it; that folder is for Java resources. Do not declare an extension as a project dependency, because Java code's classpath and Maven Core's classloader are separate.

### 3.2. Do Not Use POM Properties for Core Extension Versions

A pattern **to avoid** in the core descriptor:

```xml
<version>${build.cache.version}</version>
```

Core extensions load before the effective POM exists, so they cannot rely on reading `<properties><build.cache.version>...` from the project. Nor should you expect `dependencyManagement` or `pluginManagement` to govern core extension versions. Pin a **literal release version** and upgrade via PRs or mechanisms explicitly verified by Apache/the publisher.

### 3.3. Root `.mvn` and Multi-Module Builds

Example:

```text
workspace/
├── .mvn/extensions.xml
├── pom.xml                 # packaging pom, reactor root
├── core/pom.xml
├── service/pom.xml
└── cli/pom.xml
```

Place the descriptor at the **Maven project root**. Running from root with `-pl :service -am` still reads the same session descriptor. Do not duplicate the config into every child or place it in `target`. When running Maven directly from a submodule or an IDE embedder, verify the project base directory/root detected by Maven; changing the working directory can change `.mvn` discovery.

## 4. Build Extensions in `pom.xml`/`build/extensions`

If the publisher supports build extensions, you can declare:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
    ...
    <build>
        <extensions>
            <extension>
                <groupId>org.apache.maven.extensions</groupId>
                <artifactId>maven-build-cache-extension</artifactId>
                <version>1.3.0</version>
            </extension>
        </extensions>
    </build>
</project>
```

**This is a fragment showing POM placement, not a standalone runnable POM** (notice `...`). Apache Build Cache Extension docs state version 1.3.0 supports this form, yet recommend `.mvn/extensions.xml`. **Do not paste this into the lab POM while also keeping the core descriptor**—choose one supported registration per the publisher's docs.

Difference: the POM project model must be read enough to discover build extensions. Therefore, this form **cannot** satisfy extensions that must hook in before reading the POM. With parents/inheritance, verify which modules actually load the extension and which Maven version is running; do not assume extensions declared in an aggregator apply to every context outside the reactor.

### 4.1. Appropriate Use Cases for Build Extensions

- A project needs a Wagon/transport provider or component used only during the build.
- A project needs packaging/lifecycle support whose extension is documented by the publisher.
- The extension does not need initialization before POM processing.
- Configuration can be managed in a parent POM per dependency/plugin policy after checking actual inheritance.

**Do not confuse** `build/extensions` with `dependencies`. It does not put Java libraries into `src/main/java`. Nor is a POM extension a full substitute for a core extension when the publisher requires early loading.

## 5. Plugin-Provided Extensions: `<extensions>true</extensions>`

A Maven plugin can supply extension components. Apache Maven uses the **Maven Bundle Plugin** to illustrate this pattern:

```xml
<plugin>
    <groupId>org.apache.felix</groupId>
    <artifactId>maven-bundle-plugin</artifactId>
    <version>5.1.9</version>
    <extensions>true</extensions>
</plugin>
```

This is a **plugin fragment** (to place inside `<build><plugins>`), not a runnable OSGi POM; creating an OSGi bundle requires proper packaging/configuration per Maven Bundle Plugin docs. Version 5.1.9 is an actual release, illustrating **plugin version pinning**.

`<extensions>true</extensions>` tells Maven to load the plugin's extension components. It **does not mean** Maven automatically runs all goals of the plugin or moves a project dependency onto the plugin classpath. Plugin executions and extension activation are separate concepts.

### 5.1. When Not to Set `extensions=true`

Do not blindly add the flag to:

- Maven Compiler Plugin just to run `javac`.
- Maven Surefire Plugin just to run JUnit.
- Maven JAR Plugin just to build a JAR.
- Any plugin whose publisher does not document extension support.
- `pluginManagement` expecting it to activate the plugin. Management only handles default config/versions.

Add it only when a plugin genuinely provides extensions and its docs call for or explain it. If a packaging like `bundle` fails with `Unknown packaging`, check publisher docs, the plugin extension flag, coordinates, and compatible versions; do not "fix" it by slapping the flag onto unrelated plugins.

## 6. Maven 3.9.x/Java 17 Lab Registering a Real Core Extension

This lab uses **Apache Maven Build Cache Extension 1.3.0** with a JDK-only Java application and **4 JUnit Jupiter tests**. No database, Docker, or server is needed. First-time artifact resolution requires internet access to Maven Central or a valid internal mirror.

Directory tree:

```text
extension-registration-lab/
├── .mvn/
│   └── extensions.xml
├── pom.xml
└── src/
    ├── main/java/vn/example/extensions/
    │   ├── PriceMath.java
    │   └── Main.java
    └── test/java/vn/example/extensions/
        └── PriceMathTest.java
```

**Use strictly one registration method: `.mvn/extensions.xml` as in section 3.** Do not duplicate the extension in POM `build/extensions` or `build/plugins`.

### 6.1. Complete POM

File `extension-registration-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>extension-registration-lab</artifactId>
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
            <version>5.11.0</version>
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
                <configuration>
                    <release>${maven.compiler.release}</release>
                </configuration>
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
    </build>
</project>
```

Maven Compiler Plugin uses `--release 17`. JUnit Jupiter is in `test` scope, excluded from the main JAR. Plugin versions are pinned in the POM; the core extension version is pinned in the descriptor. Those are **two separate groups of build dependencies**.

### 6.2. `PriceMath.java`

File `src/main/java/vn/example/extensions/PriceMath.java`:

```java
package vn.example.extensions;

/**
 * Pure integer arithmetic for deterministic tests.
 */
public final class PriceMath {
    private PriceMath() {
    }

    /**
     * @param gross nonnegative amount
     * @param percent integer discount percentage, 0 to 100
     * @return the amount after discount, rounded down
     */
    public static int net(int gross, int percent) {
        if (gross < 0 || percent < 0 || percent > 100) {
            throw new IllegalArgumentException("invalid inputs");
        }
        return (int) ((long) gross * (100 - percent) / 100);
    }
}
```

Multiplying as `long` prevents `int` overflow; the result always stays within `[0, gross]` for valid inputs. The class uses no system time, randomness, or user-specific paths.

### 6.3. `Main.java`

File `src/main/java/vn/example/extensions/Main.java`:

```java
package vn.example.extensions;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("gross=250");
        System.out.println("net=" + PriceMath.net(250, 20));
        System.out.println("status=PASS");
    }
}
```

Run after `mvn package` or `mvn verify`:

```bash
java -cp target/extension-registration-lab-1.0.0.jar vn.example.extensions.Main
```

**Exact stdout from Java main:**

```text
gross=250
net=200
status=PASS
```

This is a plain JAR; the POM declares no `Main-Class` manifest entry, so run `java -cp ... fully.qualified.Main` rather than assuming `java -jar` works.

### 6.4. `PriceMathTest.java`

File `src/test/java/vn/example/extensions/PriceMathTest.java`:

```java
package vn.example.extensions;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PriceMathTest {

    @Test
    void appliesTwentyPercentDiscount() {
        assertEquals(200, PriceMath.net(250, 20));
    }

    @Test
    void roundsDown() {
        assertEquals(133, PriceMath.net(199, 33));
    }

    @Test
    void fullDiscount() {
        assertEquals(0, PriceMath.net(100, 100));
    }

    @Test
    void rejectsBadPercent() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PriceMath.net(100, 101)
        );
    }
}
```

There are **4 real test methods**. Surefire 3.5.2 picks up `PriceMathTest` via the `*Test` pattern. A valid cache hit can reuse build/test outputs without necessarily re-running tests in that exact invocation, which is why the CI check below separates **cache enabled** from **baseline testing**.

## 7. Running the Build and Verifying the Extension Loaded

Start with:

```bash
java -version
mvn --version
```

Requires Maven 3.9.x and JDK 17+. Ensure the repo has `.mvn/extensions.xml` in the right place and Maven can resolve the artifact. Run sequentially:

```bash
mvn -B -Dmaven.build.cache.enabled=false clean verify
mvn -B clean verify
mvn -B clean verify
```

Interpretation:

1. **Run 1:** the core extension still loads, while caching is turned off via the **Build Cache Extension** property. This establishes the correctness/test-execution baseline; **it is not "Maven without the extension."**
2. **Run 2:** default caching behavior is enabled, saving or reading cache per configuration/inputs.
3. **Run 3:** with unchanged sources, results may be reused, though a cache hit **is not guaranteed**; plugin reconciliation, cache config, profiles, and inputs can force a rebuild.

Signs to inspect in the Maven log: extension activation/cache initialization or cache-skip reason; test counts from the cache-disabled run; Main JAR; cache records (if saved successfully); and `buildinfo.xml`. **Do not invent a fixed `"CACHE HIT"` string** since wording and log details vary across extension versions.

### 7.1. Inspecting the JAR and Java Stdout

```bash
jar tf target/extension-registration-lab-1.0.0.jar
java -cp target/extension-registration-lab-1.0.0.jar vn.example.extensions.Main
```

The archive should include:

```text
vn/example/extensions/PriceMath.class
vn/example/extensions/Main.class
```

On the uncached `clean verify` run, Surefire is expected to output:

```text
Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

That is an expected summary, not the entire log. Inspect `target/surefire-reports/TEST-vn.example.extensions.PriceMathTest.xml` to check counts when tests actually execute.

### 7.2. Maven Local Repository vs. Build Cache

Per Apache Build Cache docs, by default the local build cache is a `build-cache` folder sitting **next to** the local repository:

```text
~/.m2/
├── repository/      # Maven resolved artifacts/plugins/POMs
└── build-cache/     # Maven build cache records/outputs (default)
```

Paths can change via custom local repository settings or cache location properties. `repository` stores dependencies and installed artifacts; `build-cache` stores reusable build outputs. A file in `repository` **is not a cache hit**; a cache record **does not automatically mean** an artifact was installed for consumer projects.

### 7.3. Build Cache Extension Flags

| Property | Meaning | Should Not Be Confused With |
| --- | --- | --- |
| `-Dmaven.build.cache.enabled=false` | Disables cache features while extension still loads | "Extension not loaded" |
| `-Dmaven.build.cache.skipCache=true` | Skips cache read/lookup | Disabling all cache writes |
| `-Dmaven.build.cache.skipSave=true` | Does not save new cache entries | Disabling cache reads |
| `-Dmaven.build.cache.remote.enabled=false` | Disables remote cache access | Deleting local cache |
| `-Dmaven.build.cache.location=...` | Sets local cache directory | Setting Maven local repository |
| `-Dmaven.build.cache.cacheCompile=false` | Disables caching compile-only builds | Disabling package/verify caching |
| `-Dmaven.build.cache.restoreOnDiskArtifacts=false` | Controls restoring on-disk outputs | Guaranteeing `target` files stay complete |

These flags belong to the **Build Cache Extension**, not universal Maven options for managing arbitrary extensions.

### 7.4. Truly Disabling the Extension to Compare

If an extension fails at startup, `-Dmaven.build.cache.enabled=false` still loads its classes and may still fail. To test without the extension, use a **Git worktree/copy** without `.mvn/extensions.xml` (or revert the extension commit on a test branch) and run a fresh Maven invocation. Never wipe global Maven directories or modify the main project uncontrollably.

## 8. `.mvn/maven-build-cache-config.xml`: Behavior Config, Not Registration

`.mvn/extensions.xml` is **registration**. Meanwhile, `.mvn/maven-build-cache-config.xml`, if added, is **optional configuration** for the Build Cache Extension: choosing tracked inputs/exclusions, plugin parameter reconciliation, remote caching, and advanced behavior.

```text
.mvn/
├── extensions.xml
└── maven-build-cache-config.xml    # optional, matching extension schema
```

Do not fabricate XML config without reading the schema/version. Apache supplies an **official sample config** with guidance. Organizations should audit:

- Sources, resources, and generator inputs that truly shape artifacts.
- Environment, Java version, and compiler options affecting outputs.
- Plugin parameters cache reconciliation must track.
- Temporary files to exclude, **never excluding inputs that affect the build**.
- Remote cache credentials/trust/ACLs if enabled.
- Output restoration required for IDEs, packaged JARs, and attached artifacts.
- Cache size/eviction policies and version-change consistency.

A fast cache hit returning an old artifact because `api-schema.yaml` or a generated resource was omitted from tracking is a **correctness bug**, not an optimization.

## 9. Managing Extension Versions Like a Build-Runtime Dependency

Extension versions must be reviewed at the same rigor as Maven distributions, JDK toolchains, and release plugins. In the core descriptor, pin:

```xml
<extension>
    <groupId>org.apache.maven.extensions</groupId>
    <artifactId>maven-build-cache-extension</artifactId>
    <version>1.3.0</version>
</extension>
```

**Avoid** `LATEST`, `RELEASE`, version ranges, or `-SNAPSHOT` unless policy explicitly allows them. Dynamic selection causes drift, breaks reproducibility, and may not be supported identically in core descriptors as in project dependencies.

### 9.1. Where Are Versions Managed?

| Component | Where Pinned |
| --- | --- |
| Core extension | Directly in `.mvn/extensions.xml` |
| POM build extension | `build/extensions/extension/version` |
| Plugin-provided extension | `build/plugins/plugin/version`, `extensions=true` |
| Maven distribution | Maven Wrapper or CI setup |
| JDK toolchain | CI/IDE/toolchains + Compiler Plugin `release` |
| Java dependencies | `dependencies` / `dependencyManagement` |
| Maven plugins | `build/plugins` / `pluginManagement` |

`dependencyManagement` does not affect `.mvn/extensions.xml`; `pluginManagement` does not run a plugin or turn on plugin extensions automatically. When an extension's GAV differs from the Maven project's GAV, **never use `${project.version}` as the extension version**.

### 9.2. Checking Compatibility Before Upgrading

An extension may depend on Maven Core APIs, Maven Resolver, Sisu/Plexus, ClassWorlds, Java runtime versions, and plugins. Cross-check:

- **Minimum supported Maven** (Build Cache Extension 1.3.0: Maven 3.9.0+).
- JDK running Maven and JDK compiling sources.
- Plugin versions/executions, especially compilers, test runners, and generators.
- Maven Wrapper distribution and IDE embedded Maven.
- Classloader realms, packages, and exported components.
- Remote cache schemas, serialized formats, and invalidation behavior.
- Transitive dependencies, CVEs, provenance, and publisher signatures.

Do not upgrade Maven 3.9 to 4 blindly just because an extension claims "supports Maven 4"; a repository also contains other plugins that may not yet support Maven 4. Pin and test **the entire build environment**.

### 9.3. Trusted Sources and Security

Because extensions execute inside the Maven process:

1. Fetch artifacts only from Apache/Maven Central or an organization-trusted mirror.
2. Verify GAV/version/signatures/checksums per supply-chain policy.
3. Audit release notes, changelogs, and transitive dependencies.
4. Never store repository passwords in POMs/`extensions.xml`; use `settings.xml`/CI secrets.
5. Review remote cache read/write permissions and cache poisoning risks.
6. Never merge an extension via an unreviewed PR, as it can execute **before build tests**.
7. Separate publishers/verifiers when releases require strong provenance.
8. Never expose `-X` logs publicly if they contain internal repo URLs or credentials.

### 9.4. Upgrade Process: `1.2.3` -> `1.3.0`

Example version bump:

```diff
 <extension>
     <groupId>org.apache.maven.extensions</groupId>
     <artifactId>maven-build-cache-extension</artifactId>
-    <version>1.2.3</version>
+    <version>1.3.0</version>
 </extension>
```

This diff is **illustrative**; do not blindly apply it to another project. Both 1.2.3 and 1.3.0 are actual Maven Build Cache Extension releases. Process:

1. Record baseline `mvn --version`, `java -version`, current extension version, and CI config.
2. Read release notes, especially compatibility and cache-format changes.
3. Open a PR changing only the extension version/cache config with clear rationale.
4. Run **`clean verify` with caching disabled**, checking all 4 tests and JAR/stdout.
5. Run with caching enabled, checking hit/miss logs and output restoration.
6. Intentionally modify source or resource inputs on a test branch to verify cache invalidation.
7. Test on a multi-module reactor if production uses multi-module builds.
8. Test on supported JDK, Maven, IDE, and CI runners.
9. Benchmark elapsed time and memory across multiple runs rather than a single run.
10. Verify remote cache policies, credentials, and integrity if enabled.
11. Merge with a rollback plan; expand gradually after a pilot.
12. On failure, revert version/config, start a fresh Maven invocation, and re-verify artifacts.

### 9.5. When Should You Roll Back?

Roll back if Maven startup fails, `NoSuchMethodError`/`ClassNotFoundException` appears after upgrading, cache restores stale outputs after input edits, unit tests are unexpectedly bypassed, Java artifacts become inconsistent, or CI/IDE/Maven behavior violates policy.

The cleanest rollback is **`git revert`** on the extension descriptor/config—not wiping `~/.m2/repository` or hacking global `lib/ext`. If the old cache is suspect, isolate the cache location or disable caching during triage per organizational retention policy.

## 10. `.mvn`, Maven Wrapper, and `settings` Each Have Distinct Roles

Inside a repository:

```text
.mvn/
├── extensions.xml
├── maven.config
├── jvm.config
└── wrapper/
    └── maven-wrapper.properties
mvnw
mvnw.cmd
```

- `extensions.xml`: declares core extensions.
- `maven.config`: CLI arguments applied to the Maven project (Maven 3.9+: **one argument per line**).
- `jvm.config`: JVM flags launching Maven (e.g., heap memory).
- `wrapper/maven-wrapper.properties`: Maven distribution for the wrapper.
- `settings.xml`: mirrors, proxies, servers/auth, active settings profiles, local repository.

A valid `.mvn/maven.config` might be:

```text
-B
--no-transfer-progress
```

Do not put `<extensions>` XML into `maven.config` or `jvm.config`. Do not hardcode `C:\Users\...` paths to an extension JAR into shared team Maven configs when standard GAV descriptors exist.

### 10.1. Wrapper Does Not Replace Extension Versioning

On Unix:

```bash
./mvnw -B clean verify
```

In PowerShell:

```powershell
.\mvnw.cmd -B clean verify
```

Use wrapper commands only when the repo already includes the Wrapper files. The wrapper pins the Maven distribution; **it does not install JDK 17** or replace `.mvn/extensions.xml`. To ensure the project uses a supported Maven 3.9.x distribution and extension 1.3.0, verify **both**.

### 10.2. Maven 3.10 Added Global Extension Config Paths

Updated Maven documentation notes that starting in **Maven 3.10.0**, Maven also supports:

```text
${user.home}/.m2/extensions.xml
${maven.home}/conf/extensions.xml
```

Do not assume the **Maven 3.9.x** in this lab supports those two global paths. On 3.9.x, the reproducible choice is project-level `.mvn/extensions.xml`. Legacy options like `${maven.home}/lib/ext` or `-Dmaven.ext.class.path=extension.jar` can work in special cases, yet require manual file/CLI management and are unfriendly to teams and CI.

### 10.3. Repository Bootstrap and Settings

Core extensions resolve early; if a project only declares repositories in its POM and an extension fails to download at startup, inspect **settings mirrors, repository auth, proxy/truststore, and global/user settings**. Never "fix" it by adding the extension to application dependencies. In CI, inject credentials from a secret manager matching server IDs in repository settings without committing secrets.

## 11. Classloader Realms and Cryptic Errors

Maven uses multiple realms:

```text
Maven Core runtime
    |
    +-- Core extension classloader
    |     └─ cache extension + dependencies
    |
    +-- Project/build extension realm
    |
    +-- Maven plugin realm
          └─ compiler/surefire/jar plugins + plugin dependencies

Java project classpath
    └─ target/classes + declared project dependencies
```

The Java project layer **does not** automatically inherit an extension's transitive dependencies, and Maven extension realms **do not** automatically consume arbitrary application dependencies. Thus extension errors cannot be fixed by adding JARs to the Java app's `<dependencies>`.

The core descriptor offers an option:

```xml
<classLoadingStrategy>self-first</classLoadingStrategy>
```

The Maven CoreExtensions reference documents **`self-first`** as the default, alongside `parent-first` and `plugin`. **Keep the default unless the publisher or classloading documentation states otherwise**. Changing it arbitrarily alters class resolution and can trigger binary incompatibilities.

### 11.1. Error Diagnosis Table

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| `ExtensionResolutionException` | GAV/version/repository failed to resolve | Descriptor, mirror/settings/auth |
| `ClassNotFoundException` at startup | Extension dependency or realm visibility | Binary versions/classloader/docs |
| `NoClassDefFoundError` in Maven Core | Incompatible extension API/implementation | Maven version vs. extension version |
| `NoSuchMethodError` | Binary API differs from Maven Core/Resolver | Release notes, transitive deps |
| Unknown packaging `bundle` | Plugin-provided extension not activated | `extensions=true` and plugin config |
| No cache hits | Changed inputs/bad config/feature disabled | Cache logs and config |
| Cache returns stale artifact | Missing input selectors or critical plugin params | Reconcile cache inputs, disable cache |
| Maven IDE fails while CLI passes | Different IDE Maven embedder/JDK or root detection | Wrapper/IDE importer settings |
| Build green yet tests never actually ran | Cache reuse or skip flags/test phase | Surefire XML/gate and policy |
| Maven 3.9 ignores user-global descriptor | Maven 3.10 feature not available | Project `.mvn/extensions.xml` |
| Extension version uses POM property | Descriptor read before POM | Literal GAV version |
| 401/403 at startup | Auth/proxy/mirror | Maven settings; do not copy random JARs |
| Extension declared in multiple places | Duplicate components/classloader conflict | Register via one supported mode only |

### 11.2. Debugging When Maven Cannot Even Run `validate`

```bash
mvn -B -X validate
```

`-X` prints Maven bootstrap, extension resolution, classloading/repository errors, and properties. **Redact secrets and internal URLs** before sharing logs. If a core extension fails before the POM model is built, `mvn help:effective-pom` will fail too; use a clean Git worktree, revert the descriptor, or inspect settings rather than hacking the global Maven installation.

## 12. Build Cache Correctness and CI

**A fast build is not necessarily a correct build.** To cache safely, the extension must track every input that genuinely affects outputs:

- `src/main/java`, `src/test/java`, resources, generated source definitions.
- Effective plugin configs, compiler flags, test selectors, and profiles.
- BOM/parent dependencies, Java toolchains, and environment settings affecting outputs.
- Config files outside source roots like API specs, templates, and codegen inputs.
- Maven build session scopes, module dependencies, and plugin executions.

If `openapi.yaml` changes yet cache selectors omit it, stale JARs can be reused. That is a correctness bug: disable caching, fix configuration, and write validation tests before re-enabling.

### 12.1. A Cache Hit Does Not Prove Tests Just Ran

Build Cache Extension can reuse previously validated outputs. In CI, separate:

1. **Quick-feedback jobs:** cache reads can fit when inputs/attestation are trusted.
2. **Required unit-test jobs:** policy may require Surefire to run live in the current invocation; use `-Dmaven.build.cache.enabled=false clean verify` or an organization-approved workflow.
3. **Release jobs:** verify artifacts, required tests, and signatures/provenance per policy rather than releasing solely on a cache hit.

Never treat `BUILD SUCCESS` or presence of `target/surefire-reports` as proof tests just ran if files were restored from cache. Explicitly track "fresh execution" vs. "reused trusted result."

### 12.2. Multi-Module Root and Consistency

```text
workspace/
├── .mvn/extensions.xml
├── pom.xml                 # <modules>
├── core/pom.xml
└── app/pom.xml
```

One Maven invocation has one root core extension policy. Never declare extension version A at root and version B in children expecting Maven to run both independently in the same JVM. Use the root descriptor and pin one version per build session. If a project needs two distinct policies, separate invocations or workspaces per extension docs.

### 12.3. Reference Linux CI Shell Script

The following fragment assumes the CI runner has already checked out the repo and provisioned JDK 17 / Maven 3.9.x:

```bash
#!/usr/bin/env sh
set -eu

java -version
mvn --version

mvn -B --no-transfer-progress \
    -Dmaven.build.cache.enabled=false clean verify

test -s target/extension-registration-lab-1.0.0.jar
java -cp target/extension-registration-lab-1.0.0.jar \
    vn.example.extensions.Main
```

If Maven fails, `set -eu` fails the job. The JAR must exist and be non-empty; check Surefire reports to confirm **4 tests executed, zero failures/errors**. This script does not provision tools or secrets itself. A separate job can run a cache-enabled build to measure performance and verify input invalidation.

### 12.4. Windows PowerShell Reference

```powershell
java -version
mvn.cmd --version
mvn.cmd -B "-Dmaven.build.cache.enabled=false" clean verify
java -cp "target\extension-registration-lab-1.0.0.jar" vn.example.extensions.Main
```

Run from the project root with valid Maven/JDK/repository settings. Keep PowerShell commands single-line to avoid line-continuation mistakes. Never confuse Windows `\` path separators with XML/URI syntax.

## 13. An Operational Rollout/Rollback Workflow

**Rolling out a new extension should isolate layers of risk:**

```text
Understand requirement
    ↓
Choose core vs build extension mode
    ↓
Pin GAV/version and document compatibility
    ↓
Review trusted publisher + transitive dependencies
    ↓
PR with clean/uncached baseline
    ↓
CI cache-enabled + invalidation + multi-module tests
    ↓
Pilot rollout
    ↓
Monitor cache hit/miss, memory, build outputs, test coverage
    ↓
Production rollout; keep revert procedure
```

**Rollback without touching the Maven Core installation:** revert the tracked `.mvn/extensions.xml` version/config in Git, launch a fresh invocation, run a clean build, and validate. If an old local build cache is suspect, change the cache location or disable caching rather than wiping all of `~/.m2` without evidence.

Extension changes must undergo code review on par with compiler/plugin toolchain updates because they execute code early in the build. With remote caches, establish trusted-branch policies, ACLs, and cache output integrity checks so untrusted pipelines cannot overwrite artifacts consumed by release pipelines.

## 14. Anti-Patterns to Avoid

**Mistake 1 — treating an extension as a project dependency:**

```xml
<dependency>
    <groupId>org.apache.maven.extensions</groupId>
    <artifactId>maven-build-cache-extension</artifactId>
    <version>1.3.0</version>
</dependency>
```

This does not enable build caching. Use `.mvn/extensions.xml` or `build/extensions` per the docs.

**Mistake 2 — letting versions float dynamically:**

```xml
<version>LATEST</version>
```

Do not use dynamic versions for core extensions if you need reproducible builds. Pin a literal release and upgrade through review.

**Mistake 3 — using a POM property in the core descriptor:**

```xml
<version>${project.version}</version>
```

Core extensions load early; `project.version` is the application version, not the extension release version.

**Mistake 4 — adding `extensions=true` to every plugin:**

Ordinary plugins do not need extension component loading to run goals; this flag can alter behavior or cause bootstrap errors. Read plugin docs first.

**Mistake 5 — disabling the cache and assuming the extension is unloaded:**

`-Dmaven.build.cache.enabled=false` still loads Maven Build Cache Extension. To test without the extension, use a worktree or revert the descriptor with a fresh Maven invocation.

**Mistake 6 — skipping quality gates after a cache hit:**

Caching alters build execution flow; verify output correctness, invalidation, and test/report policies. Never release solely on `BUILD SUCCESS`.

**Mistake 7 — manually dropping JARs into global Maven `lib/ext`:**

Legacy `lib/ext` causes drift between developers and CI and makes version/transitive dependency audits difficult. Prefer project descriptor GAVs.

## 15. Review Questions and Answers

**1.** Where do core extensions differ from build extensions? **Answer:** load timing and classloader; core loads early via `.mvn/extensions.xml`, whereas build loads later per POM.

**2.** When adding JUnit to a project, do you need an extension? **Answer:** no; use a `test` dependency and the Surefire plugin.

**3.** Should you declare Build Cache Extension 1.3.0 in both the POM and `.mvn/extensions.xml`? **Answer:** no; choose one supported registration, with Apache recommending the core model.

**4.** Does Maven Wrapper pin extension versions? **Answer:** no; the wrapper pins the Maven distribution, while extensions are pinned separately.

**5.** Why doesn't `pluginManagement` substitute for `<extensions>true</extensions>`? **Answer:** `pluginManagement` manages default configs/versions without activating plugin extensions.

**6.** Does `maven.build.cache.enabled=false` stop the core extension from loading? **Answer:** no; it disables cache features after the extension loads.

**7.** Why are literal versions needed in `.mvn/extensions.xml`? **Answer:** extensions load before the effective POM and need deterministic bootstrap; POM properties are not a reliable version source there.

**8.** If Maven fails before `validate` after an upgrade, what should you do? **Answer:** inspect descriptor/repository/Maven compatibility, use Git rollback, and start a fresh invocation.

**9.** Is the Maven build cache local directory `~/.m2/repository`? **Answer:** by default it is a sibling `build-cache` directory, separate from the dependency repository.

**10.** Can a startup `ClassNotFoundException` be solved with a project dependency? **Answer:** not normally; the error involves the extension classloader or Maven runtime artifact/dependency resolution.

**11.** Does Maven 3.9 automatically read `~/.m2/extensions.xml`? **Answer:** do not assume so; user/global descriptor support is documented starting in Maven 3.10.0.

**12.** Does a cache hit guarantee Surefire just ran in that invocation? **Answer:** no; enforce test execution policy and proper reporting/attestation.

**13.** Should you change `classLoadingStrategy` on upgrade? **Answer:** only if the publisher/API docs specify and it has been tested; keep the `self-first` default otherwise.

**14.** Where do you fix a 401 error when resolving a core extension? **Answer:** Maven settings/mirror/proxy/auth/repository availability—not by copying random JARs into `lib/ext`.

**15.** How should an extension be rolled back? **Answer:** revert the pinned descriptor/config, run a fresh Maven invocation with `clean verify`, and verify artifacts/tests.

## 16. Acceptance Checklist

- [ ] Confirmed which Maven runtime problem the extension solves without confusing it with a plugin/dependency.
- [ ] Publisher docs confirm core or build registration fits.
- [ ] Core extension declared in `.mvn/extensions.xml` with real GAV/version at project root.
- [ ] Build extension/plugin extension declared only if supported by the publisher.
- [ ] Did not enable `extensions=true` mechanically or double-register the extension.
- [ ] Maven 3.9.x, JDK 17, and extension compatibility verified.
- [ ] Maven Wrapper, settings, repositories, and credentials work prior to Maven bootstrap.
- [ ] Literal version pinned; no dynamic versions or unsupported POM properties.
- [ ] Uncached `clean verify` runs 4 JUnit tests and builds the right JAR.
- [ ] Java app stdout prints `gross=250`, `net=200`, `status=PASS`.
- [ ] Cache-enabled behavior, input invalidation, and build outputs verified separately.
- [ ] Did not confuse a cache hit with newly executed tests.
- [ ] Remote cache has ACL, integrity, and branch trust policies where used.
- [ ] Multi-module session uses a single unified core descriptor.
- [ ] Upgrades go through PR, changelog/security review, matrix tests, and performance data.
- [ ] Rollback uses Git revert without breaking Maven installation or wiping all of `~/.m2`.
- [ ] On startup errors, check extension GAV/classloader/compatibility and secret-redacted Maven `-X` logs.
- [ ] Project, CI, and IDE align on Maven root, toolchain, and extension version.

## 17. Official Sources

- [Apache Maven — Using Extensions](https://maven.apache.org/guides/mini/guide-using-extensions.html)
- [Apache Maven — Configuring Maven](https://maven.apache.org/configure)
- [Apache Maven 3.9 — Core Extensions descriptor](https://maven.apache.org/ref/3.9.16/maven-embedder/core-extensions.html)
- [Apache Maven — Maven classloading](https://maven.apache.org/reference/maven-classloading.html)
- [Apache Maven — POM reference/build extensions](https://maven.apache.org/pom.html)
- [Apache Maven — Build Cache Extension Getting Started](https://maven.apache.org/extensions/maven-build-cache-extension/)
- [Build Cache Extension — Usage](https://maven.apache.org/extensions/maven-build-cache-extension/usage.html)
- [Build Cache Extension — Parameters](https://maven.apache.org/extensions/maven-build-cache-extension/parameters.html)
- [Build Cache Extension — Config Template](https://maven.apache.org/extensions/maven-build-cache-extension/maven-build-cache-config.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Available Extensions](https://maven.apache.org/extensions/index.html)