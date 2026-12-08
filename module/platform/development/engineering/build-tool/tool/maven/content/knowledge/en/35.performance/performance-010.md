# Build Cache Extension and Proper Input Declaration Conditions in Maven

## 1. When Is Build Caching Faster, and When Is It Dangerous?

In a multi-module Java application, Maven often recompiles, retests, and repackages modules even though most of the codebase has not changed. **Apache Maven Build Cache Extension** lets you store build results and reuse them whenever a module's inputs match an earlier build.

The central challenge is not merely speed. If a plugin generates Java sources from `schemas/order.proto` without the extension including `order.proto` in the input fingerprint, editing the schema may leave the cache key unchanged. Maven could **HIT the cache and restore old outputs**, even though an uncached build would generate different code. The result could be `BUILD SUCCESS` with the **wrong** JAR.

> **Only reuse cached results when every input affecting the outputs your project cares about is tracked, or verified by an equivalently trustworthy mechanism.**

This lesson belongs to the **Performance – Build Tool Maven** track and explains **Apache Maven Build Cache Extension 1.3.0**, Maven **3.9.x**, and Java **17+**. Version 1.3.0 appears in Apache Maven's August 2026 release catalog. The demo uses the valid 1.3.0 XML model along with a genuinely compilable Java 17 / JUnit Jupiter 5 project.

### Learning Objectives

- Distinguish Maven's dependency cache `~/.m2/repository` from a build result cache.
- Understand fingerprints/cache keys, HIT, MISS, false HIT, and false MISS.
- Declare the extension in `.mvn/extensions.xml`, without confusing it with normal Maven dependencies or plugins.
- Configure `.mvn/maven-build-cache-config.xml`, input `glob`, `includes`, `excludes`, and plugin `dirScan`.
- Identify sources/resources, dependencies, effective POM, plugin parameters, and environment factors that can affect builds.
- Inspect `buildinfo.xml` instead of guessing which files were hashed.
- Modify a resource outside `src/main/resources` and observe cache invalidation.
- Distinguish `skipCache`, `skipSave`, `enabled=false`, and remote cache switches accurately.
- Verify restored outputs, goals with side effects, and remote cache access controls.
- Establish a workflow comparing correctness against clean uncached builds before optimizing hit rate.

## 2. Maven Local Repository vs. Maven Build Cache

| Cache Type | Contents | Purpose |
| --- | --- | --- |
| Maven local repository | JARs/POMs/plugins downloaded from repositories or via `mvn install` | Avoid re-downloading dependencies repeatedly |
| Build Cache Extension local cache | Records, input hashes, cached project outputs | Avoid recompiling/retesting/repackaging equivalent work |
| Remote build cache | Shared records and outputs across agents | Increase reuse across CI runners and developers |
| IDE compiler cache | IDE indexes and compiled classes/analysis | Speed up actions inside the IDE |

The Maven local repository normally lives at `~/.m2/repository`. Build Cache Extension defaults to a `build-cache` directory next to the local Maven repository (typically `~/.m2/build-cache`). Both serve distinct purposes. Deleting the dependency cache forces Maven to re-download dependencies; deleting the build cache removes records that allow skipping build work. Never wipe all of `~/.m2` just to fix an ordinary cache miss.

### 2.1. Processing Flow

```text
Git checkout + POM + resources + schemas + dependencies
                       |
                       v
             Maven Build Cache Extension
                       |
              Inspect configured inputs
                       |
                 Calculate cache key
                       |
                +------+-------+
                |              |
                v              v
             Cache HIT       Cache MISS
                |              |
                v              v
           Restore output    Run Maven goals
                |              |
                v              v
            Reconcile        Save cache
            plugin state      if allowed
                |              |
                +-------+------+
                        |
                        v
                 Build result
```

Build Cache Extension uses **file content hashes**, not naive timestamps. Per Apache documentation, key computation accounts for **sources, project dependencies, effective POM, and plugin parameters**; certain plugin properties are also checked at runtime via reconciliation. When a matching cache record exists, the extension can restore artifacts and skip repeating build goals.

However, Maven builds historically were not built around fully declared input/output contracts for every plugin. Custom plugins can read files outside the project, environment variables, network APIs, or write to unusual directories. Therefore, **the build owner is responsible for verifying the real input contract** rather than enabling the extension and trusting the cache blindly.

### 2.2. Cache HIT, MISS, and Two Very Different Errors

**True HIT:** Identical inputs reuse an artifact equivalent to a normal build's output.

**True MISS:** A meaningful input changed, so the extension re-runs the work to produce updated outputs.

**False MISS:** The cache key changed due to a harmless edit, such as `scratch/run.log`, wasting time on a rebuild. This is a performance issue.

**False HIT:** A functional input changed yet the key stayed identical, yielding stale outputs. This is a **correctness** bug that can bypass tests or ship broken binaries.

When choosing between occasional extra cache misses and risking a false HIT, **always prioritize eliminating false HITs**. Only exclude additional inputs to raise hit rate once you prove they do not affect any output or validation required by policy.

## 3. Cache Key: What Must Be Recognized

Think of a build as an abstract function:

```text
Output = Build(Source, Dependencies, BuildModel, Environment, ExternalState)
```

Where:
- **Source:** Java, resources, tests, templates, SQL, Proto, OpenAPI YAML/JSON.
- **Dependencies:** resolved JARs and POMs, transitive graph, annotation processors, plugin dependencies.
- **BuildModel:** effective POM, parent/BOM, active Maven profiles, compiler/surefire/resources settings.
- **Environment:** JDK version/vendor, OS/architecture, encoding, locale, filesystem behavior, toolchains.
- **ExternalState:** API/schema server data, env variables, credentials altering build behavior, clocks/random inputs.

Not all components are hashed identically. Some are captured in the effective POM or dependencies; some are checked via **plugin reconciliation**; others must be **environment-pinned** or cannot be cached reliably.

### 3.1. Easily Overlooked Files

| Path | Potential Impact | How to Handle |
| --- | --- | --- |
| `src/main/java` | Bytecode | Usually auto-discovered; still inspect metadata |
| `src/test/java` | Test behavior | Track sources and test execution policy |
| `src/main/resources` | Files inside artifact | Check packaging and input list |
| `src/test/resources` | Fixtures and tests | Include in fingerprint |
| `build-input/label.properties` | Config packaged into JAR | Explicit `include` or verify auto-discovery |
| `schemas/*.proto` | Generated Java | Add `*.proto`, directory, and generator options |
| `openapi/*.yaml` | OpenAPI-generated sources | Add YAML path/glob and plugin config |
| `templates/*.ftl` | Generated resources | Add templates folder/type |
| `db/migration/*.sql` | Test schemas/resources | Include if consumed by build or tests |
| `assembly/*.xml` | JAR/WAR/ZIP layout | Include descriptor |
| `frontend/package-lock.json` | Frontend bundle dependencies | Include lockfile and non-Maven dependencies |
| `docs/*.md` | Maven Site output | Include if site is a cached output, not forced into JARs |
| `scratch/*.log` | Temporary logs | Safe to exclude once proven not to affect outputs |

**Including a directory while forgetting to extend the file glob still misses files.** For instance, `<include>schemas</include>` paired with `<glob>{*.java,*.xml}</glob>` risks omitting `*.proto`. Always inspect filenames and paths listed in `buildinfo.xml`.

### 3.2. `BuildModel` Is More Than `pom.xml`

An effective POM aggregates parent POMs, BOMs, active profiles, `pluginManagement`, and properties. Changing `maven.compiler.release`, resource filtering, or Surefire `skipTests` alters outputs or validation even when `src/main/java` is untouched.

Specifically, a cached build created with `skipTests=true` must never satisfy an invocation requiring `skipTests=false`. Plugin runtime reconciliation or **always-run tests** policies must be enforced.

### 3.3. External Inputs Are Not Discovered Automatically

A codegen plugin might read `/opt/company/schema.json` or call an API service without declaring that external dependency to Maven. Hashing the source tree alone cannot guarantee equivalence. Options:
1. Package the schema as a versioned dependency or file.
2. Declare the input or plugin parameter so the cache engine tracks it.
3. Pin external tool/service versions and environment.
4. If impossible, disable caching for that module/goal or run that step every time.

Never "optimize" by excluding external config from the key simply because it lowers the hit rate.

## 4. Installing Apache Maven Build Cache Extension 1.3.0

### 4.1. Environment Prerequisites

Apache Maven Build Cache Extension requires **Maven 3.9.0 or newer**, with Maven 4 documentation available. This lab uses JDK 17.

```bash
mvn -version
java -version
```

`mvn -version` shows which JDK Maven actually runs on; `java -version` can differ if `PATH` and `JAVA_HOME` disagree. Pin Maven Cache Extension 1.3.0 and its config alongside your Maven toolchain / CI image so behavior stays uniform across agents.

### 4.2. `.mvn/extensions.xml`

At the project root, create `.mvn/extensions.xml`:

```xml
<extensions>
    <extension>
        <groupId>org.apache.maven.extensions</groupId>
        <artifactId>maven-build-cache-extension</artifactId>
        <version>1.3.0</version>
    </extension>
</extensions>
```

This is a **Maven core extension**, never placed in application `<dependencies>`. Apache also supports `<build><extensions>` inside a POM, yet `.mvn/extensions.xml` is recommended so the extension integrates early with Maven APIs.

Commit this file to Git. When upgrading the extension, re-test cache keys, output restoration, and version compatibility. Never use `LATEST` or untested snapshot extensions in release pipelines.

### 4.3. `.mvn/maven-build-cache-config.xml`

Optional configuration lives at `.mvn/maven-build-cache-config.xml`. For **1.3.0**, use the matching root namespace and schema version:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<cache xmlns="http://maven.apache.org/BUILD-CACHE-CONFIG/1.3.0"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:schemaLocation="http://maven.apache.org/BUILD-CACHE-CONFIG/1.3.0 https://maven.apache.org/xsd/build-cache-config-1.3.0.xsd">

    <configuration>
        <enabled>true</enabled>
        <hashAlgorithm>SHA-256</hashAlgorithm>
        <local>
            <maxBuildsCached>3</maxBuildsCached>
        </local>
        <debugs>
            <debug>FileHash</debug>
            <debug>EffectivePom</debug>
        </debugs>
    </configuration>

    <input>
        <global>
            <glob>{*.java,*.xml,*.properties}</glob>
            <includes>
                <include>build-input</include>
            </includes>
            <excludes>
                <exclude>scratch</exclude>
            </excludes>
        </global>
    </input>
</cache>
```

**Explanation of each element:**
- `enabled=true` enables the extension.
- `SHA-256` uses a schema-supported hash algorithm, though it can use more CPU than default `XX`. This is a lab choice, not a claim that SHA-256 is fastest.
- `maxBuildsCached=3` bounds local cache records per artifact; it does not limit Maven dependencies.
- `FileHash` records per-file digests in build metadata.
- `EffectivePom` saves the effective POM to diagnose misses; metadata may be sensitive, so inspect before sharing remotely.
- `glob` selects specific file types. Projects using YAML, Proto, Groovy, or templates **must add those extensions if they are inputs**.
- `include build-input` adds the custom resource path to tracked inputs.
- `exclude scratch` skips the demo folder holding temporary logs; safe only when that folder never affects outputs.

This is a **complete XML file** ready to drop into the lab. Advanced fragments in later sections will note clearly when they are **not standalone files**.

### 4.4. Should You Use `XX` or `SHA-256`?

Maven Build Cache Extension supports fast non-cryptographic hashes such as `XX`, `XXMM`, and `METRO` alongside SHA-1/SHA-256/SHA-384/SHA-512. `XX` is the performance-oriented default. SHA-256 addresses collision concerns of non-cryptographic hashes, yet **does not authenticate who wrote to a remote cache**.

A remote cache exposed to untrusted actors must be protected by **TLS/ACLs, separated write permissions, and artifact integrity/provenance**, not merely by changing `hashAlgorithm`. Choose hash algorithms based on speed and threat model without confusing them with digital signatures.

## 5. Proper `include` / `glob` / `exclude` Rules

### 5.1. Global `glob`

```xml
<input>
    <global>
        <glob>{*.java,*.xml,*.properties,*.yaml,*.yml,*.json,*.proto}</glob>
    </global>
</input>
```

This is a **fragment**, not a complete root config. It illustrates projects adding YAML, JSON, and Proto. In practice, list only file types actually consumed by codegen/plugins rather than arbitrarily matching everything.

**Common mistake:** `glob` contains only `*.java` while the project generates Java from `*.proto`. Editing the schema leaves the cache key unchanged and causes a false HIT.

### 5.2. Global `include`

```xml
<input>
    <global>
        <includes>
            <include>schemas/</include>
            <include>build-input/</include>
        </includes>
    </global>
</input>
```

Relative paths resolve against the **module basedir**. In a multi-module build, the same `schemas/` string in modules A and B points to two different module directories. Never assume a root `include` automatically points to a single shared sibling directory for all modules.

### 5.3. Use `exclude` Carefully

```xml
<input>
    <global>
        <excludes>
            <exclude>scratch</exclude>
        </excludes>
    </global>
</input>
```

Exclude only directories genuinely unused by the build. If `scratch/report.json` is consumed by a plugin producing artifacts or test reports, excluding it causes false HITs. Files generated inside `target` are normally **outputs**, not inputs, though verify how custom plugins interact with them.

### 5.4. Auto-Discovery May Already Suffice

Maven Cache Extension introspects the Maven project, sources, resources, and plugin configurations to discover many input paths automatically. If you declared a custom resource directory in the POM, the extension **may detect it automatically**.

Accordingly, this lab **does not claim deleting `include` is guaranteed to cause a false HIT**. Verify via `buildinfo.xml`:
1. Check whether cache metadata lists `build-input/label.properties`.
2. If already listed, explicit `include` may be redundant yet serves as readable documentation.
3. If missing, adjust `include`, `glob`, or plugin `dirScan`.
4. Edit the file and verify the next build does not serve the stale artifact.
5. Confirm with stdout and a clean uncached build.

### 5.5. Plugin `dirScan` When Introspection Falls Short

A plugin using a `protoBaseDirectory` property missed by the scanner may need a rule:

```xml
<input>
    <global>
        <glob>{*.java,*.xml,*.properties,*.proto}</glob>
    </global>
    <plugins>
        <plugin artifactId="protoc-maven-plugin">
            <dirScan mode="auto">
                <tagScanConfigs>
                    <tagScanConfig tagName="protoBaseDirectory"
                                   recursive="true"
                                   glob="{*.proto}"/>
                </tagScanConfigs>
            </dirScan>
        </plugin>
    </plugins>
</input>
```

**This is an advanced fragment** assuming a plugin with a parameter named as above; exact tag names depend on the project's plugin and version. Use only after inspecting plugin configuration and input metadata. Do not paste into the lab POM if there is no Proto generator.

### 5.6. Project-Level Overrides

Maven Build Cache Extension also supports module/POM properties:
- `maven.build.cache.input.glob`: overrides global glob for a module.
- `maven.build.cache.input.*`: adds module paths.
- `maven.build.cache.exclude.*`: excludes.
- `maven.build.cache.processPlugins`: toggles plugin introspection.
- `maven.build.cache.skipCache` and `maven.build.cache.skipSave`: project-specific behavior.

Use these only when a module has a distinct input contract. If someone overrides `input.glob` to `*.java` in a child POM, global settings will no longer cover YAML or Proto files in that module; check effective properties and build metadata to catch this.

## 6. Java 17 / JUnit Jupiter Project to Verify Resource Input Tracking

This sample places `label.properties` in `build-input` outside the standard resource directory. Maven Resources Plugin packages it into the JAR. Changing `alpha` to `beta` **must change the application output**—providing a simple negative test for cache correctness.

### 6.1. Directory Tree

```text
cache-input-lab/
├── pom.xml
├── .mvn/
│   ├── extensions.xml
│   └── maven-build-cache-config.xml
├── build-input/
│   └── label.properties
├── src/
│   ├── main/java/dev/example/cache/CacheExample.java
│   └── test/java/dev/example/cache/CacheExampleTest.java
└── .gitignore
```

The extension and cache XML files appear in full in sections 4.2-4.3; the remaining files are provided below. No database, Docker, or separate repository is needed to run the local cache demo.

### 6.2. Complete `pom.xml`

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>cache-input-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <name>Cache Input Lab</name>
    <description>Demonstrate correctness of Maven build-cache inputs</description>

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
        <resources>
            <resource>
                <directory>build-input</directory>
                <filtering>false</filtering>
                <includes>
                    <include>*.properties</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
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

**Read carefully:**
- `<resources>` tells Maven Resources Plugin to read from `build-input` instead of `src/main/resources`.
- `<filtering>false</filtering>` preserves raw resource bytes.
- `<include>*.properties</include>` is a **POM resource selector**; it differs from `<input><global><includes>` in the cache config.
- Extension 1.3.0 **does not** belong in `<dependencies>` or `<build><plugins>`.
- Normal builds use Java 17 / JUnit 5 with pinned Compiler, Resources, Surefire, and JAR Plugin versions.
- When a real project uses both `src/main/resources` and `build-input`, declare both resource roots inside `<resources>` so standard resources are not accidentally dropped.
- The POM defines no deploy repositories or credentials; demo commands only compile, test, and package without publishing.

### 6.3. `build-input/label.properties`

```properties
demo.label=alpha
```

This is the input tracked in the fingerprint. Modifying this file must change the copied resource and packaged JAR accordingly.

### 6.4. `src/main/java/dev/example/cache/CacheExample.java`

```java
package dev.example.cache;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class CacheExample {

    private CacheExample() {
    }

    public static String currentLabel() {
        try (InputStream input =
                     CacheExample.class.getClassLoader()
                             .getResourceAsStream("label.properties")) {

            if (input == null) {
                throw new IllegalStateException(
                        "Missing resource label.properties");
            }

            Properties values = new Properties();
            values.load(
                    new InputStreamReader(input, StandardCharsets.UTF_8));

            String result = values.getProperty("demo.label");
            if (result == null || result.isBlank()) {
                throw new IllegalStateException(
                        "Missing demo.label");
            }
            return result.strip();
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    }

    public static String format(String label) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException("blank label");
        }
        return "cache-label=" + label.strip();
    }

    public static void main(String[] args) {
        System.out.println(format(currentLabel()));
    }
}
```

Maven Resources Plugin copies `label.properties` to the classpath root inside the JAR. `getResourceAsStream` loads that resource. The code uses no clocks, network, database, randomness, or environment variables, making it straightforward to verify which input caused output changes.

`Properties.load(Reader)` with `UTF-8` handles Unicode characters properly. `String.isBlank/strip` come from Java 17. Missing resources or keys throw immediately rather than falling back silently and masking stale artifacts.

### 6.5. `src/test/java/dev/example/cache/CacheExampleTest.java`

```java
package dev.example.cache;

import java.util.Set;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class CacheExampleTest {

    @Test
    void formatsLabel() {
        assertEquals("cache-label=demo",
                CacheExample.format(" demo "));
    }

    @Test
    void rejectsBlankLabel() {
        assertThrows(IllegalArgumentException.class,
                () -> CacheExample.format(" "));
    }

    @Test
    void findsPackagedResource() {
        assertTrue(Set.of("alpha", "beta")
                .contains(CacheExample.currentLabel()));
    }
}
```

There are **3 JUnit Jupiter unit tests**. The last test intentionally accepts both `alpha` and `beta`: when switching between valid inputs, the build does not fail merely for hardcoding the initial value. If `label.properties` is missing from the JAR, the test fails immediately. Production tests may be stricter per business requirements.

### 6.6. `.gitignore`

```gitignore
target/
.m2-isolated/
scratch/
*.log
```

Do not ignore `build-input` or `.mvn/*.xml`. These are **input/configuration files to commit and review**, not cache outputs. The default `build-cache` folder lives outside the project under `~/.m2`.

### 6.7. Running the First Build

```bash
mvn -version
mvn -B -ntp clean verify
java -cp target/cache-input-lab-1.0.0-SNAPSHOT.jar dev.example.cache.CacheExample
```

With Maven 3.9.x, Java 17+, and working dependency/plugin resolution, the build runs 3 tests and creates the JAR. Build Cache Extension stores a local record on success.

**Illustrative Maven log lines (not guaranteed verbatim):**

```text
[INFO] Loading cache configuration from .../.mvn/maven-build-cache-config.xml
[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
```

**Exact application stdout:**

```text
cache-label=alpha
```

`java -cp ...jar ClassName` does not require `Main-Class` in the manifest, unlike `java -jar`.

### 6.8. Re-Running with the Same Input

```bash
mvn -B -ntp clean verify
java -cp target/cache-input-lab-1.0.0-SNAPSHOT.jar dev.example.cache.CacheExample
```

When a valid cache record matches, `[CACHE]` logs appear indicating restore/reuse and skipped work. The application must still print **`cache-label=alpha`**. Never claim a cache HIT solely from `BUILD SUCCESS` or faster execution: Maven's dependency cache also speeds up second runs even without an extension HIT.

### 6.9. Changing Input from `alpha` to `beta`

Linux/macOS:

```bash
printf 'demo.label=beta\n' > build-input/label.properties
mvn -B -ntp clean verify
java -cp target/cache-input-lab-1.0.0-SNAPSHOT.jar dev.example.cache.CacheExample
```

Windows PowerShell:

```powershell
[System.IO.File]::WriteAllText(
    "build-input/label.properties",
    "demo.label=beta" + [Environment]::NewLine,
    [System.Text.Encoding]::UTF8
)
mvn -B -ntp clean verify
java -cp target/cache-input-lab-1.0.0-SNAPSHOT.jar dev.example.cache.CacheExample
```

**Exact stdout when the updated resource is packaged into the JAR:**

```text
cache-label=beta
```

When the input contract is right, editing the resource alters the fingerprint and prevents reusing the old `alpha` JAR. If the cache still HITS or stdout stays `alpha`, check whether you edited the wrong folder, misconfigured POM resource roots, excluded the file from hashing, restored a stale artifact, ran the wrong JAR, or hit an engine bug. **Never draw conclusions from a single log line.**

### 6.10. Comparing Against an Uncached Build

```bash
mvn -B -ntp -Dmaven.build.cache.enabled=false clean verify
java -cp target/cache-input-lab-1.0.0-SNAPSHOT.jar dev.example.cache.CacheExample
```

The application must output `cache-label=beta` when the input file says `beta`. This is your **correctness baseline**. Compare cached builds against uncached clean builds on identical inputs, checking JAR resources and tests—not just Maven's exit code.

When comparing binary JAR hashes, consider `project.build.outputTimestamp`, archive entry ordering, and plugin reproducibility. Two JARs can differ in timestamp metadata while behaving identically. Depending on policy, require byte-for-byte equality or functional equivalence, and state the criterion clearly.

## 7. How Do You Know an Input Is Inside the Cache Key?

### 7.1. Inspecting `buildinfo.xml`

After the extension builds and saves a record, open the build cache directory. Apache docs recommend reading `buildinfo.xml` to verify which source files and plugin inputs were actually hashed.

Linux/macOS:

```bash
find "$HOME/.m2/build-cache" -name buildinfo.xml -type f
```

PowerShell:

```powershell
Get-ChildItem -Path "$HOME/.m2/build-cache" -Filter buildinfo.xml -Recurse -File
```

If a custom location was set via `maven.build.cache.location`, check the actual path printed in logs. Never conclude the extension failed to run simply because the default folder is empty.

### 7.2. What to Verify in the Record

For the demo project:
- `build-input/label.properties`;
- `CacheExample.java`;
- `CacheExampleTest.java`;
- relevant effective POM;
- Maven Resources Plugin settings;
- Compiler release 17, plugin versions;
- dependency graph / JUnit test settings;
- cache key/digest and build outcome.

If `build-input/label.properties` was already included via auto-discovery, explicit `include` serves as **defensive configuration hardening** rather than proof it was the sole reason the file was tracked.

### 7.3. `FileHash` and `EffectivePom`

In cache config:

```xml
<debugs>
    <debug>FileHash</debug>
    <debug>EffectivePom</debug>
</debugs>
```

These two options reveal:
- Which file's digest changed.
- Which effective POM or plugin setting differed.
- Why two machines or profiles failed to share a record.

Do not turn on overly verbose debug metadata in production remote caches if it exposes internal paths, repository URLs, or sensitive configuration. Manage retention and read permissions.

### 7.4. Diffing Against a Remote Baseline

Documentation describes `failFast` and `baselineUrl` for diagnosing mismatches against a real baseline report. Example command (**cannot run verbatim** without a real remote cache URL):

```bash
mvn verify -Dmaven.build.cache.failFast=true -Dmaven.build.cache.baselineUrl=https://cache.example.invalid/project/build-cache-report.xml
```

With a valid baseline, the extension can write `buildsdiff.xml` and `buildinfo-*.xml` in `target/incremental-maven`. Inspect the mismatch cause: file hash, effective POM, plugin property, dependency, or runtime environment. Never drop a tracked property just to inflate hit rates.

## 8. Compiler, Surefire, and Runtime Plugin Reconciliation

### 8.1. Why File Hashes Alone Are Insufficient

Two builds from identical source files can still differ because:
- `maven.compiler.release` changed from 17 to 21;
- annotation processor paths or generator versions changed;
- Maven Resources filtering toggled on/off;
- Surefire `skipTests`, includes/excludes, `argLine`, or system properties changed;
- Maven Shade/Assembly layout changed;
- source timestamp, locale, or encoding changed;
- different profiles activated plugin executions;
- version normalization modified manifest metadata.

Much of this lives in the effective POM, yet runtime properties cannot always be verified by file scans alone. Build Cache Extension provides runtime reconciliation to validate critical plugin parameters. Check actual implementation and reports rather than assuming every parameter is tracked automatically.

### 8.2. Functional vs. Non-Functional Differences

| Difference | Can Change Output/Tests? | Decision |
| --- | --- | --- |
| Java compiler release 17 vs. 21 | Yes | Track or separate caches |
| Resources filtering true/false | Yes | Track |
| Codegen version/schema | Yes | Track |
| Surefire `skipTests` true/false | Yes (test validation) | Reconcile / always-run |
| Test JVM `argLine` agents/properties | Potentially | Do not exclude blindly |
| Log verbosity `-X` | Usually no | Safe to omit once verified |
| Temporary work directory path | Usually no | Normalize/exclude conditionally |
| Thread count | Can affect race ordering | Measure/test before ignoring |
| Locale/timezone | Potentially | Pin or include in contract |
| Version embedded in manifest | Yes | Track project version or adjust output |

### 8.3. Excluding Plugin Effective POM Properties

Extension documentation illustrates excluding `argLine` to reduce misses when its value changes without altering output equivalence:

```xml
<input>
    <plugins>
        <plugin artifactId="maven-surefire-plugin">
            <effectivePom>
                <excludeProperties>
                    <excludeProperty>argLine</excludeProperty>
                </excludeProperties>
            </effectivePom>
        </plugin>
    </plugins>
</input>
```

This is an **advanced fragment, not a recommended default**. If `argLine` alters a JaCoCo agent, JVM system property, or test behavior, excluding it causes false HITs. Apply only after confirming parameter variations do not affect output equivalence or required test policies.

### 8.4. Test Execution on Cache HIT

A cache HIT can skip re-running certain Maven goals. In PR CI requiring every commit to be thoroughly tested, verify:
- Is there a fresh/valid test report for this run?
- If cached test results are permitted, does provenance prove identical sources, inputs, and environment?
- Are `skipTests` and test selectors reconciled?
- Do tests that must execute every time (flaky/external integration) use `runAlways`?
- Test artifacts must never come from a lower-trust domain.

Do not mistake `mvn verify` for "Surefire definitely ran this time" when the extension restores cached results. Where policy requires real execution, configure cache `executionControl` or run an uncached test check separately.

## 9. Build Outputs and Generated Sources

### 9.1. Not Every File Is Restored

A cache record normally stores Maven artifacts and partial build state. Yet a project may emit:
- class files in `target/classes`;
- generated Java in `target/generated-sources`;
- files in `generated/` outside `target`;
- test reports and coverage data;
- custom archive or plugin outputs;
- side effects such as database migrations or network uploads.

Never assume every path is restored exactly as if a normal Maven lifecycle ran. IDE support docs warn about partial restoration. The lab intentionally runs the class from the built/restored **JAR artifact** instead of assuming `target/classes` is always populated.

### 9.2. Attached Outputs

If a project needs generated-source directories restored as well, configure `attachedOutputs` inside `<configuration>` of the cache config:

```xml
<configuration>
    <attachedOutputs>
        <preservePermissions>true</preservePermissions>
        <dirNames>
            <dirName>generated-sources/apt</dirName>
        </dirNames>
    </attachedOutputs>
</configuration>
```

This is a **fragment**, not a complete root file. `dirName` is typically relative to the Maven build output directory (`target`). Verify real paths and permissions. Never hash `target/generated-sources` as an input in place of the original schema/template; outputs generated *after* codegen are not independent inputs.

### 9.3. Side-Effect Goals Cannot Be "Restored Instead of Executed"

Examples:
- `maven-deploy-plugin:deploy`;
- `maven-install-plugin:install` when local repo updates are needed;
- artifact signing;
- container/image uploads;
- database migrations;
- live integration checks;
- mandatory per-run compliance reports.

Maven cache config provides `executionControl/runAlways` for plugins/goals that must execute even on a cache HIT. Fragment:

```xml
<executionControl>
    <runAlways>
        <plugins>
            <plugin groupId="org.apache.maven.plugins"
                    artifactId="maven-deploy-plugin"/>
        </plugins>
    </runAlways>
</executionControl>
```

**`runAlways` neither grants publishing permissions nor replaces security approvals.** For production releases where correctness and auditability outweigh speed, disabling caching, running a clean build, verifying outputs, and then deploying is far easier to guarantee.

## 10. Commonly Used Cache Control Properties

| Property | Primary Effect | Common Pitfall |
| --- | --- | --- |
| `maven.build.cache.enabled=false` | Disables build caching | Use as uncached baseline |
| `maven.build.cache.skipCache=true` | Skips lookup/restoration | **Still allows saving** a new cache entry |
| `maven.build.cache.skipSave=true` | Skips saving new entry | **Still allows reading** existing cache entries |
| `maven.build.cache.remote.enabled=false` | Disables remote cache reads | Local cache still active |
| `maven.build.cache.remote.save.enabled=true` | Enables remote writes if configured | Use only for trusted writers |
| `maven.build.cache.remote.save.final=true` | Prevents overwriting corresponding remote record | Does not replace server ACLs |
| `maven.build.cache.location=...` | Changes local `build-cache` folder | Distinct from `maven.repo.local` |
| `maven.build.cache.mandatoryClean=true` | Requires `clean` lifecycle per cache-save policy | Reduces saving dirty build leftovers |
| `maven.build.cache.cacheCompile=false` | Disables caching compile-only phases | Per current docs |
| `maven.build.cache.alwaysRunPlugins=...` | Forces specific plugins/goals to run | For side effects or verification |
| `maven.build.cache.maxLocalBuildsCached=...` | Caps stored records per project | Affects disk usage and hit rate |

### 10.1. Forcing a Rebuild While Still Allowing Saving

```bash
mvn -B -ntp -Dmaven.build.cache.skipCache=true clean verify
```

Exact semantics: `skipCache=true` skips reading/restoring existing cache entries, **without blocking saving**. Do not use it when you want zero cache side effects.

### 10.2. Read-Only Caching (No Writes)

```bash
mvn -B -ntp -Dmaven.build.cache.skipSave=true clean verify
```

Useful when PR jobs may read local/remote caches without writing into a shared release trust domain. However, if the runner holds PUT credentials for the remote server, a CLI flag is not a sufficient security control: enforce read-only permissions on the server itself.

### 10.3. Bypassing the Cache Completely to Verify Correctness

```bash
mvn -B -ntp -Dmaven.build.cache.enabled=false clean verify
```

This runs the normal Maven lifecycle as the baseline for exact uncached behavior. Disabling remote caching via `remote.enabled=false` **is not equivalent** to disabling caching because the local cache can still HIT.

## 11. JDK, OS, Line Endings, and Environment

### 11.1. JDK / Compiler Toolchain

Identical source commit built with JDK 17 on CI A and JDK 21 on CI B: bytecode, annotation processors, classpath APIs, or test outcomes can differ. Even with `maven.compiler.release=17` in the POM, runtime and vendor differences are not guaranteed identical.

Governance practices:
- Pin Maven Wrapper and JDK in CI.
- Track compiler release/options and plugin versions.
- Partition remote caches by toolchain if needed.
- Cross-check outputs across environments before allowing reuse.

### 11.2. CRLF vs. LF

Apache Maven Build Cache Extension hashes **raw file bytes**, without normalizing line endings. Checking out the same commit with CRLF on Windows and LF on Linux yields different digests and causes false MISSes.

An example `.gitattributes`:

```gitattributes
*.java text eol=lf
*.xml text eol=lf
*.properties text eol=lf
```

Applying this to an existing repository requires review since it can touch many files in Git. Never reformat an entire codebase haphazardly in an unplanned commit just to boost cache hits.

### 11.3. Environment, Clocks, and Randomness

If a plugin embeds `BUILD_NUMBER`, Git SHA, timezone, locale, or timestamps into outputs without fingerprinting or reconciling them, identical file inputs can produce differing outputs.

Mitigations:
- Move functional properties into tracked POM/plugin configurations.
- Set a reproducible `project.build.outputTimestamp` where appropriate.
- Pin locale, JDK, and OS per policy.
- Separate external-API-dependent integration tests from cached packaging.
- Never cache inherently non-hermetic tasks unless external inputs are controlled.

### 11.4. Project Version Normalization

Build Cache Extension supports reuse across project versions via `projectVersioning`:

```xml
<projectVersioning adjustMetaInf="true"
                   calculateProjectVersionChecksum="true"/>
```

This is a **configuration fragment**. `calculateProjectVersionChecksum=true` includes the project version in the key, reducing reuse while preventing stale versions inside outputs. `adjustMetaInf` updates manifest metadata in certain cases, though it is not guaranteed to rewrite every generated file containing a version string. For production releases, do not blindly assume version-agnostic caching is safe.

## 12. Remote Caching: Performance and Access Control

### 12.1. Enable Remote Only After Local Correctness Works

Local HIT/MISS and changed-input negative tests must pass first. Remote caching shares outputs across CI agents, adding concerns for:
- Authentication and permissions;
- Network HTTP PUT/GET/HEAD latency;
- Cache storage and retention;
- Cross-platform portability;
- Untrusted writes and cache poisoning.

### 12.2. Remote Configuration Fragment

```xml
<remote enabled="true" saveToRemote="false"
        id="team-cache" transport="resolver">
    <url>https://cache.example.invalid/build-cache</url>
</remote>
```

This is **not a real URL**; place this fragment inside `<configuration>` when using a compatible remote cache server. `saveToRemote=false` suits read-only consumers. Apache docs describe backends such as a Nexus raw repository, Artifactory generic repo, or an HTTP server supporting required operations.

Maven settings server authentication (fragment):

```xml
<servers>
    <server>
        <id>team-cache</id>
        <username>${env.CACHE_USER}</username>
        <password>${env.CACHE_TOKEN}</password>
    </server>
</servers>
```

`${env.CACHE_TOKEN}` uses Maven's environment property syntax. In real CI, inject secrets only into authorized jobs and never commit credentials into public POMs or settings files.

### 12.3. Cache Write Access Is a Trust Boundary

Pull requests from forks can run Maven plugins or code authored by unvetted contributors. If PR runners hold PUT access to a cache consumed by release pipelines, an attacker could inject poisoned records or artifacts into the shared store.

Recommended policy:
- PR pipelines: least-privilege runners with no remote cache write credentials; allow cache reads only if policy permits.
- Trusted CI on protected branches: dedicated write credentials with auditing.
- Releases: consider uncached builds or verify provenance and signatures of restored artifacts.
- Storage: enforce access control, TLS, monitoring, and immutable record policies where needed.

`skipSave` and `remote.save.final` are helpful flags, **not substitutes for server-side ACLs**. Likewise, `hashAlgorithm=SHA-256` does not verify the identity of the writer.

## 13. Multi-Module Builds and Subtrees

Consider a Maven reactor:

```text
parent/
├── api/
├── service/      depends on api
├── cli/          depends on api
└── docs/
```

If `api` changes, `service` and `cli` are affected through the dependency graph, while `docs` can reuse cached outputs if genuinely independent. Build Cache Extension supports incremental/subtree builds, yet cannot fix an incorrectly declared dependency graph.

For sources outside a module's basedir:
- Verify relative `include` paths resolve properly regardless of which module runs.
- Packaging shared schemas as a versioned Maven module/artifact is usually cleaner than `../..` relative references.
- Check active profiles and full reactor discovery. The schema provides `multiModule/discovery/scanProfiles` when modules live inside specific profiles.

Example fragment:

```xml
<configuration>
    <multiModule>
        <discovery>
            <scanProfiles>
                <scanProfile>full-reactor</scanProfile>
            </scanProfiles>
        </discovery>
    </multiModule>
</configuration>
```

Do not copy this into the single-module sample project, which has no `full-reactor` profile. Use it only in real projects defining that profile.

## 14. Fair Speed Benchmarking

Compare:
1. **Warm Maven dependencies, cache disabled:** baseline Maven lifecycle build duration.
2. **Warm dependencies, cache enabled with identical inputs:** genuine cache HIT duration.
3. **Warm dependencies, one input edited:** valid MISS/rebuild duration.

Avoid using the very first run downloading JUnit and plugins as your sole baseline, since dependency caching speeds up the second run even without Build Cache Extension. Run multiple repetitions, take the median, and record CI runner CPU/RAM/disk, JDK/Maven versions, file count, and remote latency.

Metrics to track:
- HIT rate by module and build type.
- False HIT incidents (target: 0).
- Miss reasons (source hash, effective POM, plugin parameter).
- Build wall time, CPU, and CI minutes.
- Remote cache network traffic and storage footprint.
- Output equivalence and test execution coverage.

If HIT rates are low, inspect `buildinfo.xml` and `buildsdiff.xml` to hunt down false MISSes rather than trimming functional inputs blindly.

## 15. Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Maven does not load extension | Maven too old, wrong extension coordinates | Check Maven 3.9+, `.mvn/extensions.xml`, version |
| No cache logs appear | File placed outside `.mvn`, extension disabled | Verify root location and `enabled` |
| No `buildinfo.xml` found | Custom cache location or never saved | Check logs and `location` |
| Second run always MISSES | Temp file, POM, profile, or env changes | Inspect `FileHash`, `EffectivePom`, diff |
| Edited resource yet still prints `alpha` | File not fingerprinted or stale JAR | Inspect `buildinfo`, `glob`, `include`, artifact path |
| Edited Proto does not invalidate | `*.proto` missing from `glob`/`dirScan` | Add path and extension |
| `include` has no effect | Relative path wrong for module basedir | Inspect resolved paths |
| HIT yet `target/classes` missing | Partial restoration | Check outputs, `attachedOutputs`, IDE setup |
| Cache HIT from a `skipTests` build | Insufficient reconciliation | Track skip flags and `alwaysRun` |
| Cache HIT across different JDKs | Toolchain not distinguished | Pin JDK or split namespaces |
| Windows misses Linux cache | CRLF/LF or path differences | `.gitattributes`, portable config |
| Cache miss from scratch log | Noisy untracked/extra input | Exclude once proven harmless |
| `skipCache=true` still saves | Flag only skips reading | Add `skipSave` if needed |
| `skipSave=true` still HITS | Flag only skips saving | Use `enabled=false` to bypass cache completely |
| Disabling remote still HITS | Local cache still active | Use `enabled=false` |
| Remote 401/403 | Credentials, server ID, or ACL issue | Inspect `settings.xml` and permissions |
| Remote cache contains PR data | Cache poisoning | Isolate trust domains, enforce server ACLs |
| Generated files not restored | Non-standard output directory | Configure `attachedOutputs` or always-run generator |
| Deploy goal gets skipped | Side-effecting execution cached | Configure `runAlways` or uncached release |
| Fast build yet wrong JAR | False HIT | Compare uncached baseline, audit inputs |
| No speedup observed | Hashing/I/O overhead outweighs small work | Benchmark and fix false MISSes cleanly |

### 15.1. Runbook When Suspecting a False HIT

1. Halt using cached artifacts for releases.
2. Record Maven, JDK, extension, and plugin versions plus commit SHA.
3. Determine expected output from real inputs, e.g., `cache-label=beta`.
4. Run `mvn -Dmaven.build.cache.enabled=false clean verify`.
5. Compare uncached vs. cached outputs against approved criteria.
6. Inspect `buildinfo.xml`: did the file, resource, or schema participate in hashing?
7. Inspect global `glob`, `includes`, `excludes`, and plugin `dirScan`.
8. Inspect effective POM and compiler/resources/surefire reconciliation.
9. Check env, OS, JDK, line endings, and external inputs.
10. Re-run both the changed-input negative test and same-input HIT test.
11. For remote caches, audit permissions and published records, quarantining bad entries per policy.
12. Re-enable caching only after correctness is re-confirmed.

## 16. Self-Check Questions

**1.** Is the build cache the same as `~/.m2/repository`? **No.** One stores downloaded/installed dependencies; the other stores build outputs.

**2.** What is a false MISS? **A harmless input edit changes the key**, slowing builds down without necessarily breaking correctness.

**3.** What is a false HIT? **A functional input changes yet the cache still hits**, risking stale artifacts.

**4.** Where is the extension declared? `.mvn/extensions.xml` or a supported Maven build extension location—not an application dependency.

**5.** What is the minimum Maven version required for Build Cache Extension 1.3.0? Maven **3.9.0**.

**6.** Where does the default configuration file live? `.mvn/maven-build-cache-config.xml`.

**7.** Is writing `<include>schemas</include>` enough if the global `glob` excludes `*.proto`? No; check file-type globs too.

**8.** Why shouldn't you claim removing the `build-input` include definitely causes a false HIT? Because the extension can auto-discover POM resource directories.

**9.** When `label` changes from `alpha` to `beta`, what is the right stdout? `cache-label=beta`.

**10.** Why do the tests accept both `alpha` and `beta`? Both are valid negative-test inputs; we verify change detection via the printed output.

**11.** Does `-Dmaven.build.cache.skipCache=true` prevent saving? No; it skips cache lookup and can still save.

**12.** Does `-Dmaven.build.cache.skipSave=true` prevent restoring from cache? No; it only skips saving.

**13.** Does disabling remote caching disable local caching? No; use `enabled=false` to bypass the cache entirely.

**14.** Why doesn't SHA-256 prove a remote cache record is trustworthy? Because a hash does not authenticate who wrote the entry.

**15.** Why is compiler `release` a functional input? It can change bytecode and API compatibility.

**16.** Why do CRLF vs. LF differences cause MISSes? Hashing operates on raw bytes without automatic line-ending normalization.

**17.** Does `BUILD SUCCESS` alone prove a cache HIT occurred? No; check logs and metadata.

**18.** What is an uncached build used for? Providing a clean baseline output independent of restored cache records.

**19.** If codegen emits generated Java into `target`, is hashing that output enough? No; hash the source schema, template, and generator config.

**20.** Should unreviewed PR code write to a shared release cache? No under least-privilege policy; enforce read/write separation on the server.

**21.** Can you always exclude Surefire `argLine` to raise hit rates? No, not if it affects JVM options or test behavior.

**22.** When the project version changes, is reusing the cache always safe? No; inspect version-embedded metadata and `projectVersioning` policy.

## 17. Team Rollout Checklist

- [ ] Maven version supports the extension and is pinned in CI.
- [ ] Extension 1.3.0 is declared in `.mvn/extensions.xml`.
- [ ] Cache config uses the matching namespace/schema and is committed.
- [ ] File types and source/resource roots are complete.
- [ ] Global `glob` does not omit active Proto, YAML, JSON, or template files.
- [ ] Explicit `includes` match module `basedir` where required.
- [ ] `excludes` apply only to files proven harmless.
- [ ] `buildinfo.xml` includes every critical input.
- [ ] Output-affecting plugin parameters are reconciled.
- [ ] Surefire skip/selector flags and test execution policies are clear.
- [ ] JDK, OS, locale, line endings, and env are pinned or controlled.
- [ ] Generated sources and attached outputs restore properly.
- [ ] Side-effecting goals are not wrongly skipped by the cache.
- [ ] Same-input HITs are verified via logs and metadata.
- [ ] Changed-input MISSes produce updated outputs properly.
- [ ] Cached builds were validated against clean uncached builds.
- [ ] Remote caching is enabled only after local correctness is proven.
- [ ] Untrusted/PR jobs lack write permissions to trusted release caches.
- [ ] Remote cache enforces TLS, ACLs, provenance, and retention policies.
- [ ] Release builds retain a way to bypass caching for audits.
- [ ] Wall time, HIT/MISS rates, and false HIT detection are monitored.
- [ ] Re-verify periodically when upgrading plugins, JDK, Maven, CI images, or source layout.

## 18. Conclusion

**Maven Build Cache Extension is an effective optimization if and only if the input model is accurate.** It fingerprints sources, dependencies, and build configuration to avoid redundant work, yet cannot automatically guess every custom generator, environment variable, or external dependency. A false MISS merely wastes time, whereas a **false HIT can produce wrong artifacts behind a green `BUILD SUCCESS`**.

The disciplined workflow is to pin the extension, inspect `buildinfo.xml`, verify file types, paths, and plugin parameters, mutate each critical input to confirm invalidation, and compare cached outputs against clean uncached builds. In the `build-input/label.properties` example, switching `alpha` to `beta` must produce an artifact printing **`cache-label=beta`**. Speed only matters when the output remains right.

### Official Apache Maven Documentation

- [Apache Maven — Available Extensions](https://maven.apache.org/extensions/index.html)
- [Maven Build Cache Extension — Getting Started](https://maven.apache.org/extensions/maven-build-cache-extension/)
- [Maven Build Cache Extension — Concepts](https://maven.apache.org/extensions/maven-build-cache-extension/concepts.html)
- [Maven Build Cache Extension — Usage](https://maven.apache.org/extensions/maven-build-cache-extension/usage.html)
- [Maven Build Cache Extension — How-To](https://maven.apache.org/extensions/maven-build-cache-extension/how-to.html)
- [Maven Build Cache Extension — Parameters](https://maven.apache.org/extensions/maven-build-cache-extension/parameters.html)
- [Maven Build Cache Extension — BuildCacheConfig schema](https://maven.apache.org/extensions/maven-build-cache-extension/build-cache-config.html)
- [Maven Build Cache Extension — Remote Cache Setup](https://maven.apache.org/extensions/maven-build-cache-extension/remote-cache.html)
- [Maven Build Cache Extension — Cache diff schema](https://maven.apache.org/extensions/maven-build-cache-extension/build-cache-diff.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
