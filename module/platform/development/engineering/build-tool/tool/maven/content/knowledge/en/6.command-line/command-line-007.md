# Offline Mode -o and Ensuring All Dependencies and Plugins Are Available in Maven

When the network is unreliable, when working on an air-gapped machine, or when running CI in a restricted-connectivity environment, Maven can build in **offline mode** using `-o` or `--offline`. However, offline mode **does not mean Maven already has every library**: every artifact and metadata file required for that build must already be present in the local repository, or be supplied by modules in the same reactor following the proper build order.

This lesson focuses on how `-o` works, what must be prepared (dependencies, transitive dependencies, parent POMs, plugins, and plugin dependencies), cache-warming workflows, testing on a fully disconnected machine, and pinpointing exactly what is missing.

## 1. What Does `-o`/`--offline` Actually Do?

Basic commands:

```bash
mvn -o package
# Equivalent:
mvn --offline package
```

If the project includes Maven Wrapper, use the project's pinned Maven version:

```bash
# Linux/macOS
./mvnw -o package
```

```powershell
# Windows PowerShell
.\mvnw.cmd -o package
```

In offline mode, the **Maven Resolver** does not contact remote artifact repositories to download missing artifacts/metadata or check for updates; it must resolve everything from data already present in the local repository and artifacts built by the reactor. `-o` only sets repository resolution behavior for the **current Maven invocation**; by itself it does not generate dependencies, download plugins, or alter `pom.xml`.

Distinguishing options:

| Option | Meaning | Does It Download Missing Dependencies When Offline? |
| --- | --- | --- |
| `-o` / `--offline` | Do not access remote repositories to resolve artifacts | **No**; requires a populated cache |
| `-B` / `--batch-mode` | Run non-interactively, useful in CI | No |
| `-U` / `--update-snapshots` | When online, force checks for snapshot updates and certain metadata | No; does not fix missing artifacts offline |
| `-DskipTests` | Skip running tests per plugin config while still running related build steps | No; plugins may still need to be resolved |
| `-Dmaven.repo.local=...` | Select a different local repository | Only if that repository already contains all required artifacts |

**Limitation:** Maven's offline mode primarily controls **artifact resolution through Maven**. Plugins or build processes that make their own HTTP calls, call external services, download Node/runtimes, or check URLs may still require network access; some goals require online mode and refuse to run offline. Therefore, a passing `mvn -o verify` is far more reliable evidence than merely seeing the `-o` flag.

## 2. Prerequisite: Having the Right Artifacts in the Local Repository

Maven typically uses the local repository directory:

```text
Linux/macOS: ~/.m2/repository
Windows:     C:\Users\<username>\.m2\repository
```

This directory can be overridden via `<localRepository>` in `settings.xml` or `-Dmaven.repo.local=...`. The local repository is structured by artifact coordinates (`groupId`, `artifactId`, `version`, `type`, `classifier`), not as an arbitrary folder of JARs.

For instance, the dependency `org.junit.jupiter:junit-jupiter:5.11.0` may result in files such as (illustrative, non-exhaustive):

```text
~/.m2/repository/
└── org/junit/jupiter/junit-jupiter/5.11.0/
    ├── junit-jupiter-5.11.0.pom
    └── junit-jupiter-5.11.0.jar
```

Having the direct JAR **may not be enough**: Maven usually needs the artifact's POM to read transitive dependencies, and the resolver may require metadata and repository source tracking. The JAR itself is only one piece of the dependency graph.

### Groups That Must Be Prepared

| Category | Examples | Why Offline Might Miss Them |
| --- | --- | --- |
| **Direct dependencies** | `junit-jupiter`, `slf4j-api` | Exact version JAR/POM not yet downloaded |
| **Transitive dependencies** | Libraries required by other dependencies | Not listed directly in `pom.xml`, yet resolved by Maven |
| **Parent POM** | `spring-boot-starter-parent` or internal parent | Maven must read the parent to build the effective POM even before compiling |
| **BOM / import POM** | BOMs in `dependencyManagement` | Maven needs the imported POM to resolve managed versions |
| **Build plugins** | `maven-compiler-plugin`, `maven-surefire-plugin` | Lifecycle can only run if plugins and their descriptors exist locally |
| **Plugin dependencies** | Internal libraries used by Surefire, Compiler, Checkstyle, etc. | Plugins also have their own dependency trees |
| **Build/core extensions** | Declared in `.mvn/extensions.xml`, plugin extensions | Loaded very early, before regular goals |
| **Profile / module / phase artifacts** | `-Pci`, `integration-test`, `site` | Only fetched when the corresponding profile/goal is activated |
| **Plugin metadata** | `maven-metadata.xml` for prefix mapping or version selection | Short goal names or dynamic versions may need uncached metadata |

In a multi-module project, `mvn -pl module-b -am verify` can build internal dependency modules from the **reactor**. If you run `module-b` alone without installing the internal dependency into the local repository first, offline mode can fail. Use `-am` to build required modules in the same reactor, or install prerequisites beforehand.

### Exact Version, Classifier, and Scope Matter

`demo:1.0.0` and `demo:1.0.1` are two distinct artifacts. `tests`, `sources`, `javadoc`, and main JARs also have different classifiers or types. Having `1.0.0` cached does not satisfy a requirement for `1.0.1`.

`test` dependencies are still required when running tests; `provided` dependencies may be required during compilation; plugin dependencies may be needed even if your source code never imports those libraries. Maven uses whatever artifacts match the dependency graph, scopes, and invoked goals.

## 3. What `-o` Does Not Guarantee: Maven Wrapper and Maven Repo Are Two Cache Layers

Maven Wrapper (`mvnw`/`mvnw.cmd`) may need to download the **Maven distribution** before launching Maven. By default, Wrapper downloads distributions into:

```text
~/.m2/wrapper/dists/
```

Meanwhile, Maven Resolver stores plugins and dependencies in:

```text
~/.m2/repository/
```

These are **two separate directories serving two separate purposes**. If a clean machine lacks the Maven distribution and runs `./mvnw -o verify`, Wrapper may try to download the ZIP before Maven ever receives `-o`. Caching only `~/.m2/repository` will not fix this error.

Before moving a project into an air-gapped environment:

1. On an online machine, run `./mvnw --version` or `.\mvnw.cmd --version` so Wrapper downloads/unpacks the pinned Maven distribution.
2. Verify the exact Maven and Java versions in use; when copying caches, preserve paths, versions, and file permissions.
3. Warm the local repository for the **exact project and set of goals** you plan to run.
4. Retest offline using Wrapper and the exact same JDK version.

Do not wipe `~/.m2/wrapper/dists` or `~/.m2/repository` right before an offline build. Inspect both when troubleshooting CI failures.

## 4. Why Can Plugins Be Missing Even When Dependencies Are Complete?

A common misconception:

> "I downloaded all dependencies declared in `<dependencies>`, so `mvn -o package` will definitely work."

This is false because the **Maven lifecycle invokes plugins**. For example, packaging a JAR requires plugins for resources, compile, test, and jar; running `clean verify` also requires `maven-clean-plugin`. Every plugin has its own version, POM, and dependencies.

These two commands have **different requirements**:

```bash
mvn -o compile
mvn -o clean verify
```

`compile` does not require everything `verify`, `clean`, or integration/report goals need. A machine may pass `mvn -o compile` yet fail `mvn -o test`, `mvn -o package`, or `mvn -o site` due to a missing plugin.

**Pin plugin versions** in `<build><plugins>` or `<pluginManagement>` in the parent POM to reduce differences across environments caused by resolving newer versions or default plugins. Still, declaring a version is not enough: the plugin artifact must also exist in the local repository.

### Plugin Prefixes May Also Require Resolution

When running:

```bash
mvn -o dependency:tree
```

Maven must resolve which plugin the prefix `dependency` maps to (normally `org.apache.maven.plugins:maven-dependency-plugin`), choose a version, and locate the plugin. Repository prefix-mapping metadata may be part of this step. If the local repository lacks it, you may see `No plugin found for prefix`, `PluginResolutionException`, or missing version errors.

You can invoke a plugin by full coordinates and explicit version to avoid prefix/version guessing:

```bash
mvn -o org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
```

Full coordinates **do not materialize the plugin out of thin air**: `maven-dependency-plugin:3.11.0` and its dependencies must still reside in the local repository. This syntax mainly makes the plugin name and version explicit.

## 5. Preparing Before Disconnecting: dependency:go-offline

Apache Maven Dependency Plugin provides the **`dependency:go-offline`** goal to resolve project dependencies, build plugins, report plugins, and their dependencies while still connected.

Example in the project directory, while **online**:

```bash
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline
```

Using Maven Wrapper on Linux/macOS:

```bash
./mvnw -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline
```

On Windows PowerShell:

```powershell
.\mvnw.cmd -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline
```

Because full `groupId:artifactId:version:goal` coordinates are specified, this command does not rely on Maven guessing the Dependency Plugin version. Version `3.11.0` is a published example in official documentation; a project can pin another verified version.

**Note:** the first time you run this goal, Maven **must also download the Dependency Plugin itself and its dependencies**. Therefore, network connectivity or an already-populated cache is mandatory during preparation. Do not pass `-o` expecting `go-offline` to fetch missing artifacts.

### Handling Profiles, Modules, and Internal Repositories

Warm the exact context you intend to use:

```bash
# Example preparing for the ci profile
./mvnw -B -Pci org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline
```

Only run that command if the project actually defines a `ci` profile; `ci` is an **illustrative profile name**, not built into every Maven project. For multi-module projects, run from the root reactor declaring `<modules>` to warm all relevant parts, and keep `-P`, `-pl`, and `-am` options consistent between warming and offline runs.

**Important: `dependency:go-offline` does not guarantee 100% that every future build can run offline.** Some plugins resolve artifacts dynamically during execution, fetch providers at runtime (such as test frameworks), need custom toolchains, or have profile/OS/JDK-specific dependencies. Nor does this goal pre-download artifacts for unselected targets. Consequently, always run the **exact target lifecycle/goals once while online**, then verify again with `-o`.

### Recommended Project Workflow

1. **Pin the environment:** lock down POM/parent, plugin versions, profiles, Maven Wrapper, JDK, settings/mirrors, and the local repository to use.
2. **Prepare while online:** run Maven Wrapper `--version` and `dependency:go-offline`.
3. **Run all target goals online:** e.g., `clean verify`, plus any specialized goals that will run in the closed network.
4. **Disconnect / block outbound traffic and rerun with `-o`** against the same cache; test each required profile/goal individually.
5. **Snapshot, distribute, or cache the verified data** to offline/CI machines per security and licensing policies.

Maven settings and mirrors must also stay aligned: artifacts cached from one repository are not always accepted by Maven as valid for a different repository, especially when tracking metadata/origin files. When transferring caches between environments, check repository IDs, mirrors, and resolution behavior instead of copying a few JARs manually.

## 6. Java 17 Hands-On Example: Build Online, Then Run Offline

This is a small JAR project with Java source, a JUnit test dependency, and pinned build plugins. It clearly shows why Maven needs lifecycle plugins in addition to JUnit. Use **JDK 17** and **Maven 3.9.x** (or a verified compatible environment) to follow along.

Directory tree:

```text
offline-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/offline/App.java
    └── test/java/vn/example/offline/AppTest.java
```

Contents of `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>offline-demo</artifactId>
    <version>1.0.0</version>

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

Contents of `src/main/java/vn/example/offline/App.java`:

```java
package vn.example.offline;

public class App {
    public static String message() {
        return "Maven offline OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

Contents of `src/test/java/vn/example/offline/AppTest.java`:

```java
package vn.example.offline;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void messageIsStable() {
        assertEquals("Maven offline OK", App.message());
    }
}
```

The test file uses the JUnit Jupiter API; `junit-jupiter` pulls in required JUnit modules, and Surefire may need to resolve its own test provider as well. Having test source ensures `verify` exercises the test path rather than just compiling.

**Online preparation run**, from `offline-demo`:

```bash
# If the project has Maven Wrapper, use ./mvnw instead of mvn.
java -version
mvn --version
mvn -B org.apache.maven.plugins:maven-dependency-plugin:3.11.0:go-offline
mvn -B clean verify
```

The online `clean verify` command is essential: even after `go-offline` completes, it ensures the actual lifecycle plugins and test runtime resolve everything needed. When using Wrapper, run `./mvnw --version` online first so the Maven distribution is cached.

**Offline verification run**, without changing POM/JDK/settings/cache:

```bash
mvn -B -o clean verify
java -cp target/offline-demo-1.0.0.jar vn.example.offline.App
```

On Windows PowerShell with globally installed Maven:

```powershell
mvn.cmd -B -o clean verify
java -cp target/offline-demo-1.0.0.jar vn.example.offline.App
```

If the project uses Wrapper, substitute `./mvnw -B -o clean verify` on Unix or `.\mvnw.cmd -B -o clean verify` on Windows. Once artifacts and plugins are present, tests and packaging succeed; the application command prints **exactly**:

```text
Maven offline OK
```

Do not expect identical stdout for Maven commands, because logs, timings, Maven versions, plugin names, cache sources, and test summaries vary. If the offline build fails, check section 7 for the missing artifact or plugin; do not treat the example versions above as a requirement for every real project.

## 7. Diagnosing Offline Errors from Actual Messages

### 7.1. Missing Direct or Transitive Dependency

The error typically reads along the lines of:

```text
Cannot access <repository> in offline mode
and the artifact <groupId>:<artifactId>:<version> has not been downloaded before.
```

This is a **message pattern**, not fixed verbatim stdout across all Maven versions. Find the full artifact coordinates in the log, including `type`/`classifier`, and determine whether the artifact was requested by the project, parent, plugin, or a transitive dependency.

Resolution: reconnect to a properly authorized repository/mirror, run the **matching goal/profile** online to download the complete artifact, and rerun `-o`. Avoid manually dropping a JAR into the cache without its POM/metadata or proper repository source tracking.

### 7.2. Missing Plugin or Plugin Dependency

If the log reports `PluginResolutionException`, `PluginDescriptorParsingException`, `NoPluginFoundForPrefixException`, or states that Maven cannot find a plugin offline, check:

- Which plugin was actually invoked? `clean`, `compiler`, `surefire`, `jar`, `failsafe`, `site`, or a custom plugin.
- Are plugin versions pinned? `pom.xml`, parent, `pluginManagement`, and active profiles can determine the version.
- Are the plugin JAR, POM, and plugin dependencies in the cache?
- If using a short prefix like `dependency:tree`, is prefix-mapping metadata needed? Use full versioned plugin coordinates to remove ambiguity.
- Does this goal download extra artifacts at runtime? If so, warm using that exact goal online.

For instance, warming with `mvn verify` and then running `mvn clean verify` offline may fail if `maven-clean-plugin` was never resolved beforehand. **Warm and test the exact same set of goals.**

### 7.3. Missing Parent POM or BOM

`Non-resolvable parent POM` or `Non-resolvable import POM` errors usually appear **before** any compile plugin runs. Download the missing parent/BOM online using proper mirror settings; if the parent is a module in the same reactor, check directory layout and `relativePath` rather than merely copying dependency JARs. Do not assume this is a Java source error.

### 7.4. SNAPSHOTs, Dynamic Versions, and Metadata

Maven SNAPSHOTs can rely on metadata to map a base version to a timestamped build; version ranges or unpinned versions may require fresh metadata. Offline mode never contacts servers to check for newer releases or snapshots.

For reproducible offline builds:

- Pin concrete release versions for dependencies and plugins whenever possible.
- Avoid version ranges, `LATEST`/`RELEASE`, or "latest version" declarations that depend on remote metadata.
- If SNAPSHOTs are unavoidable, verify the exact snapshot, POM, artifact, and metadata are present from the expected repository.
- Do not combine `-o` with `-U` expecting to pull a new snapshot.

### 7.5. Artifact Exists in Cache Yet Maven Still Reports It Missing

The presence of a `.jar` file does not prove Maven Resolver can use it. The local repository also stores POMs, repository source markers like `_remote.repositories`, failed-attempt markers `*.lastUpdated`, or files with different versions/classifiers. An artifact fetched from a different repository or copied by hand is not always accepted by Maven in the same way.

Check first:

1. Which local repository is Maven actually using? `-Dmaven.repo.local`, `settings.xml`, and CI environment variables can change the path.
2. Do the full coordinates match `groupId/artifactId/version/type/classifier`?
3. Did settings, mirrors, or repository IDs differ between the online and offline runs?
4. Are the artifact's POM, transitive dependencies, and plugin dependencies all present?
5. Is a cached file corrupted, or are there only `.lastUpdated` failure markers?

When online, run the exact goal online so Maven repairs/caches the proper artifact. Never wipe `~/.m2` out of reflex; doing so deletes other needed artifacts and makes offline builds fail even more.

### 7.6. A Goal Genuinely Requires Online Access

If a plugin declares that a goal requires network access, or calls an external API outside Maven repositories, `-o` alone cannot substitute for that service. Adjust the workflow, use local data supported by the plugin, disable that goal offline if appropriate for business rules, or run that step in an online stage. Never report a full offline build as passing if a mandatory check was silently skipped.

## 8. Offline Configuration in settings.xml and CI Environments

Beyond the CLI, Maven settings offers an `<offline>` option:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <offline>true</offline>
</settings>
```

This is an **illustrative settings snippet**, not a directive to overwrite existing settings. Do not turn on `<offline>true</offline>` permanently just to test one command: `-o` is clearer per build and easier to drop when downloading new artifacts. Setting offline globally in settings applies broadly and can unexpectedly prevent other projects on the same machine from resolving dependencies.

For CI pipelines with offline steps, the cache must include:

- The Wrapper's Maven runtime distribution if the pipeline uses `mvnw`.
- The Maven local repository with **all plugins and dependencies** needed by the permitted goals and profiles.
- Any extensions, toolchains, compilers, or external tools outside Maven must also be pre-provisioned.

A cache key based on `pom.xml`, `settings.xml`, `.mvn/extensions.xml`, and the Wrapper version helps avoid reusing stale caches when dependencies or plugins change. Distinguish a **job cache** from a curated, trusted local repository; a CI "cache hit" does not guarantee artifacts exist for a goal that has never run yet.

**Good verification practice:** after warming, rerun all required commands with `-o` in a network-blocked environment using the exact same Maven/JDK, settings, and profiles. A passing `mvn -o validate` alone does not prove `test`, `package`, `verify`, or `site` can run offline.

## 9. Misconceptions to Avoid

| False Assumption | Accurate Understanding |
| --- | --- |
| "`-o` pre-downloads all dependencies." | `-o` **blocks remote access** during resolution; it does not download anything. |
| "Having all `<dependencies>` is enough." | Parent/BOMs, transitive dependencies, plugins, plugin dependencies, extensions, and metadata are also needed. |
| "If `mvn -o compile` works, `mvn -o verify` will work." | Different lifecycle phases require different plugins and artifacts. |
| "Caching `~/.m2/repository` is enough for Wrapper to start." | Wrapper distributions usually live in `~/.m2/wrapper/dists`, a separate layer. |
| "`dependency:go-offline` guarantees every future goal works offline." | It helps warm dependencies/plugins/reports; you still must test the real goals. |
| "Combining `-U` with `-o` forces downloading missing dependencies." | Offline mode never fetches from remote repositories; `-U` cannot bypass that. |
| "The JAR is in the cache, so Maven will definitely find it." | POMs, coordinates, classifiers, metadata, and repository origin tracking also matter. |
| "An offline build performs zero network calls." | Maven Resolver skips remote artifacts, but individual plugins or tools may still access the network. |
| "Deleting the entire cache fixes offline issues." | Deleting the cache removes even more artifacts; fix only the identified missing piece. |

## 10. Practical Deployment Checklist

1. **Pin the exact final command:** `clean verify`, `package`, `site`, or a specific goal; record related profiles, modules, JDK, and settings.
2. **Standardize versions:** prefer Maven Wrapper, pin plugin/dependency versions, and verify parent/BOMs.
3. **While online:** initialize Wrapper once, run Dependency Plugin `go-offline`, and run the **full actual command** to download anything remaining.
4. **Test:** disconnect the network or block outbound traffic and rerun with `-o`, e.g., `./mvnw -B -o clean verify`.
5. **If errors occur:** read the log for artifact/plugin coordinates, distinguish parent/BOM, plugins, dependencies, and Wrapper cache; fetch only the missing pieces while online.
6. **In CI / air-gapped environments:** transfer both required cache layers via approved channels, preserve integrity, use matching mirror/repo settings, and re-verify on the real runner.

Think of `-o` as a **readiness test for building from the local repository**, whose result is valid only for the exact code, Maven/JDK, settings, profiles, and commands verified.

## Official References

- [Apache Maven — Introduction to Repositories, Building Offline](https://maven.apache.org/guides/introduction/introduction-to-repositories)
- [Apache Maven Dependency Plugin — dependency:go-offline](https://maven.apache.org/components/plugins/maven-dependency-plugin/go-offline-mojo.html)
- [Apache Maven Dependency Plugin — Goals Overview](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Apache Maven — Introduction to Plugin Prefix Mapping](https://maven.apache.org/guides/introduction/introduction-to-plugin-prefix-mapping.html)
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/wrapper/)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
