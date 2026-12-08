# Preparing `dependency:go-offline` and Verifying Offline Builds with Maven

## 1. Why does Maven need preparation before going offline?

Maven uses more than just the source code in the project directory. During a build, Maven may need to download:

- **Project dependencies**: JARs/POMs for main and test code, including transitive dependencies.
- **Maven plugins**: Clean, Resources, Compiler, Surefire, JAR, Dependency, Exec, etc., and plugin dependencies.
- **Parent POMs, BOMs, and metadata**: information Maven needs to construct the effective model and select versions.
- **Components triggered only at specific steps**: such as test engine/providers, code generators, packaging plugins, or dependencies loaded conditionally by a plugin.

Downloaded artifacts are normally stored in the **local Maven repository**, defaulting to `~/.m2/repository`, though it can be changed via `settings.xml` or `-Dmaven.repo.local`. When a machine loses network access, Maven can build the project only if all needed components already exist in the local repository or can be produced within the current reactor.

Maven provides two tools with **distinct roles**:

- **`dependency:go-offline`**: a Maven Dependency Plugin goal that proactively resolves and prepares dependencies, plugins, report plugins, and related dependencies before going offline.
- **`mvn -o ...`** (or `--offline`): switches Maven to offline mode so it does not fetch additional artifacts from remote repositories via normal dependency resolution.

**Key takeaway:** running `dependency:go-offline` successfully **does not prove by itself** that the entire build can run without network access. You must test the project's actual lifecycle/goals with **`-o`**, using the exact configuration and local repository you plan to use.

```text
POM + active profiles + settings + JDK + Maven
                       |
                 NETWORK ONLINE
                       |
        dependency:go-offline (prepare cache)
                       |
     run full real lifecycle/goals to warm cache
                       |
                  DISCONNECT NET
                       |
              mvn -o clean verify
                       |
                 BUILD SUCCESS?
                  /          \
               Yes             No
               |               |
       Cache sufficient   Inspect missing artifact,
       for tested cmds     plugin, profile, repo,
                            JDK error and fix
```

This lesson explains the mechanics, provides a runnable Maven Java 17 example with JUnit 5, shows how to use an isolated cache repository, verify offline builds, understand the limitations of `go-offline`, and diagnose builds failing after disconnecting.

## 2. Distinguishing `go-offline`, the offline flag, and normal dependency downloads

| Command/mechanism | What does it do? | Does it prove offline builds succeed? |
| --- | --- | --- |
| `mvn dependency:go-offline` | Resolves project dependencies, plugins, reports, and related dependencies | **Not yet**; prepares the cache per the model visible to the goal |
| `mvn -o clean verify` | Runs Maven up to `verify` without downloading artifacts from remote repositories | **Yes**, for the exact command, config, and environment just tested if it succeeds |
| `mvn clean verify` online | Builds and runs full tests, downloading components resolved dynamically during execution | Helps warm the cache, yet an online run alone does not prove offline readiness |
| `mvn -U clean verify` online | Forces Maven to check SNAPSHOT and metadata updates per policy | No; `-U` is not an offline flag |
| `mvn dependency:tree` | Displays the project's dependency graph | No; usually insufficient to verify plugins/providers needed at build time |
| `mvn -o package` | Builds through `package` using the local cache | Proves only up to `package`, not necessarily `verify`, `install`, or other goals |

**Do not confuse a goal with a phase:** `go-offline` is a **goal** of Maven Dependency Plugin, not a phase in the default lifecycle. Running `mvn dependency:go-offline` does not compile, test, package, or verify the project.

**Do not confuse `-o` with `go-offline`:** `mvn -o dependency:go-offline` on an empty cache usually fails. To download missing artifacts, the preparation run must execute in an environment able to reach appropriate repositories.

## 3. What does Maven need cached to build offline?

A Maven build involves multiple resolution layers:

### 3.1. Project dependencies

Example in POM:

```xml
<dependencies>
    <dependency>
        <groupId>org.apache.commons</groupId>
        <artifactId>commons-lang3</artifactId>
        <version>3.17.0</version>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

This is only a **POM fragment**, not a complete POM.

Maven needs more than just those two direct JARs: JUnit's POMs and transitive libraries can also be required for testing. Simply copying a JAR from the Internet without the necessary POMs/transitive dependencies can cause offline runs to fail.

### 3.2. Plugins and plugin dependencies

Even with zero declared dependencies, `mvn clean package` still needs the Maven plugins bound to the lifecycle: Clean, Resources, Compiler, Surefire, JAR, etc., depending on packaging and config.

Plugins have their **own classpath**. Plugin versions can be managed by the POM or default lifecycle; plugin JARs and the plugin's own dependencies must also be in the local cache. Thus running `dependency:resolve` only for project dependencies **is not equivalent** to preparing a full build.

### 3.3. Parent POMs, imported BOMs, extensions, and metadata

If a project inherits a parent or imports a BOM with `type=pom`, `scope=import`, Maven must read those POMs to construct the model. Builds using core/build extensions, plugin prefix resolution, version ranges, or dynamically chosen plugins can also require metadata or artifacts.

If a **parent POM** is missing, Maven can fail **before** entering the lifecycle, even if all Java code JARs are already present. Hence caching must be prepared against the project's actual configuration rather than an estimated library list.

### 3.4. Test providers, generated sources, and dynamically loaded tools

Some plugins discover or download components only when the goal actually executes. For instance, Maven Surefire can select a provider based on the test framework present; code-generation or integration-testing plugins may also require artifacts resolved conditionally at runtime.

Therefore **`dependency:go-offline` is an important preparation step, not an absolute guarantee**. After running it, a more reliable approach is **running a full build/test while still online**, then **repeating those exact commands with `-o`**.

## 4. Maven Dependency Plugin: how does `go-offline` work?

Standard goal:

```bash
mvn dependency:go-offline
```

Once the plugin resolves, Maven tries to download artifacts required for the project's dependency graph, plugins, and reports per the known model. Maven documentation describes its aim as resolving **project dependencies, plugins, reports, and their dependencies**.

An explicit-version invocation avoiding reliance on plugin prefix version selection:

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.9.0:go-offline
```

This uses **`groupId:artifactId:version:goal`** syntax. Version `3.9.0` is chosen for consistent examples and does not imply it is the newest version. When the POM already pins the Maven Dependency Plugin version, `mvn dependency:go-offline` is normally clear and convenient.

### Resolution scope and parameters to watch

Per goal documentation, by default it targets project dependencies across relevant scopes along with plugin/report dependencies. Notable filter parameters:

- `includeScope` and `excludeScope`: filter the dependency set; semantics follow **classpath thresholds**, not a plain string match against `<scope>` in the POM. By default **do not filter**, especially when tests must run.
- `excludeGroupIds`, `excludeArtifactIds`, `excludeTypes`: exclude artifact subsets from preparation; misusing them can break offline builds.
- `excludeTransitive`: when enabled, skips transitive dependencies in the filtered set; unsuitable for full offline preparation.
- `excludeReactor`: defaults to **`true`**; the plugin does not attempt to fetch reactor-local artifacts/plugins as if they were remote artifacts. In multi-module builds, account for modules built together.
- `skip`: prevents the goal from executing; avoid accidentally setting a skip flag in cache-prep pipelines.

**Do not add `-DincludeScope=compile` to "optimize the cache" and expect `mvn test` offline to work.** Test scope and test dependencies can be skipped depending on options; keep defaults or configure deliberately, then run a real offline test.

## 5. Standalone example: Java 17, Commons Lang, JUnit 5

To clearly observe caching of both project dependencies **and plugins**, create a small project with compilation, unit tests, JAR packaging, and an execution goal. Key plugins are version-pinned to reduce differences across machines' default plugin selection.

Structure:

```text
offline-maven-lab/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/example/
    │       ├── Greeting.java
    │       └── App.java
    └── test/
        └── java/dev/example/
            └── GreetingTest.java
```

### 5.1. Complete `pom.xml`

Create `offline-maven-lab/pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>offline-maven-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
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
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.9.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.5.0</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Why pin versions:

- **Clean Plugin** runs during the `clean` lifecycle.
- **Resources/Compiler/Surefire/JAR Plugins** handle building/testing/packaging for `jar` packaging.
- **Dependency Plugin** provides the `dependency:go-offline` goal.
- **Exec Plugin** runs the program using Maven's runtime classpath instead of assembling JARs manually.

Plugins in the POM **are not dependencies of Java code**. Conversely, `scope=test` JUnit does not enter the normal application runtime classpath. When preparing for offline use, both artifact kinds must be accounted for.

### 5.2. Java 17 code

Create `src/main/java/dev/example/Greeting.java`:

```java
package dev.example;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class Greeting {
    private Greeting() {
    }

    public static String forName(String name) {
        if (name == null) {
            throw new IllegalArgumentException("Tên không được null");
        }
        if (StringUtils.isBlank(name)) {
            return "Xin chào, Khách!";
        }
        String normalized = name.strip().toLowerCase(Locale.ROOT);
        return "Xin chào, " + StringUtils.capitalize(normalized) + "!";
    }
}
```

Create `src/main/java/dev/example/App.java`:

```java
package dev.example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.forName("  mAVeN  "));
    }
}
```

The program calls `StringUtils.isBlank` and `StringUtils.capitalize` from Commons Lang. The JVM needs Commons Lang on the runtime classpath; Exec Maven Plugin supplies the classpath from Maven's graph when configured properly.

### 5.3. Three JUnit Jupiter unit tests

Create `src/test/java/dev/example/GreetingTest.java`:

```java
package dev.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {
    @Test
    void normalizesName() {
        assertEquals("Xin chào, Maven!",
                Greeting.forName("  mAVeN  "));
    }

    @Test
    void usesFallbackForBlankInput() {
        assertEquals("Xin chào, Khách!",
                Greeting.forName("   "));
    }

    @Test
    void rejectsNullName() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeting.forName(null));
    }
}
```

The three tests are self-contained, accessing neither network, files, nor time; they require only main code, Commons Lang, JUnit, and an appropriate test runner. When executed via Surefire, the expected result is **3 tests passing, 0 errors, and 0 failures**.

### 5.4. Running the program normally

From the directory containing `pom.xml`:

```bash
mvn -version
mvn clean verify
mvn -q -Dexec.mainClass=dev.example.App exec:java
```

When dependencies/plugins can download and JDK is compatible, `verify` produces typical outputs:

```text
target/classes/dev/example/Greeting.class
target/classes/dev/example/App.class
target/test-classes/dev/example/GreetingTest.class
target/surefire-reports/
target/offline-maven-lab-1.0.0-SNAPSHOT.jar
```

Exact stdout **produced by the Java program**:

```text
Xin chào, Maven!
```

Maven prints its own logs. Do not treat `java -cp target/classes dev.example.App` failing due to missing Commons Lang as evidence of a bad cache: that JVM command does not automatically add external JARs to the classpath. Use Exec Plugin or a properly constructed runtime classpath.

## 6. Workflow for preparing an isolated cache and verifying offline

The experiment should use a **separate local repository** so you do not mistake success from previously accumulated caches of other projects on the machine for a complete preparation. We place the cache at `.maven-repo-lab/` inside the project directory **for practice purposes only**, and it must be ignored in Git.

**Do not delete or wipe the user's shared local repository.** An isolated cache makes it clear what Maven downloaded; it can use substantial disk space, yet does not affect the default `~/.m2/repository`.

### Step 1 — Choose a separate local repository

Bash/zsh on Linux/macOS (run from `offline-maven-lab`):

```bash
mvn -version
export MAVEN_LAB_REPO="$PWD/.maven-repo-lab"
```

Windows PowerShell:

```powershell
mvn -version
$MAVEN_LAB_REPO = Join-Path (Get-Location).Path ".maven-repo-lab"
```

Use the same repository path for every subsequent command. In Bash, `"-Dmaven.repo.local=$MAVEN_LAB_REPO"` is quoted as a whole so paths containing spaces are not split.

Add to `.gitignore` of the **lab project**:

```gitignore
target/
.maven-repo-lab/
```

This is an example `.gitignore` file content, not a shell command. Never commit Maven caches, local metadata files, or build artifacts.

### Step 2 — Prepare with `go-offline` while online

Bash/zsh:

```bash
mvn -B -ntp "-Dmaven.repo.local=$MAVEN_LAB_REPO" dependency:go-offline
```

Windows PowerShell:

```powershell
mvn -B -ntp "-Dmaven.repo.local=$MAVEN_LAB_REPO" dependency:go-offline
```

With the practice POM, the Dependency Plugin version is already pinned so Maven knows which plugin goal to invoke. If calling with full coordinates, the equivalent is:

```bash
mvn -B -ntp "-Dmaven.repo.local=$MAVEN_LAB_REPO" org.apache.maven.plugins:maven-dependency-plugin:3.9.0:go-offline
```

Flag meanings:

- `-B`: batch mode, suitable for CI.
- `-ntp`: suppresses download progress bars.
- `-Dmaven.repo.local=...`: specifies the local repository **for this invocation**.
- `dependency:go-offline`: proactively resolves dependencies/plugins/reports visible to the goal.

**Outcome to check:** Maven reports `BUILD SUCCESS` when the goal finishes. On `Could not transfer artifact`, `PKIX path building failed`, timeout, unauthorized, or similar errors, the cache may be incomplete. Fix connectivity/repositories/settings in the online phase; **do not dismiss the error or assume all artifacts are ready**.

### Step 3 — Warm the cache with the real build while online

Continue in the networked environment using the **exact same repository**.

Both Bash/zsh and PowerShell use:

```bash
mvn -B -ntp "-Dmaven.repo.local=$MAVEN_LAB_REPO" clean verify
mvn -q "-Dmaven.repo.local=$MAVEN_LAB_REPO" -Dexec.mainClass=dev.example.App exec:java
```

The first command must compile and run all three tests; the second runs `App` and prints `Xin chào, Maven!`. This step intentionally supplements `go-offline` because plugins can resolve some components **only when the execution actually runs**, such as test providers or dynamically selected helper tools.

If a real project additionally uses `javadoc:javadoc`, `spotbugs:check`, code generation, Docker/image building, integration tests, deploy, or custom goals, run **the exact goals needed after going offline** during the warm-up phase while network access is available. However, never run `deploy` to production environments merely to warm a cache; design safe preparation pipelines or use authorized test environments.

### Step 4 — Verify offline with Maven `-o`

Once the online phase succeeds, you can **disconnect from the network** and run:

Bash/zsh and PowerShell:

```bash
mvn -B -ntp -o "-Dmaven.repo.local=$MAVEN_LAB_REPO" clean verify
mvn -q -o "-Dmaven.repo.local=$MAVEN_LAB_REPO" -Dexec.mainClass=dev.example.App exec:java
```

This is the actual **offline verification test**.

Expected successful outcomes:

1. Maven finishes `clean verify` with `BUILD SUCCESS` in offline mode.
2. Surefire executes **3 tests**, all passing.
3. The main JAR exists at `target/offline-maven-lab-1.0.0-SNAPSHOT.jar`.
4. The offline Exec Plugin command succeeds and Java stdout is:

```text
Xin chào, Maven!
```

**Exact conclusion:** the tested cache is **sufficient for these two commands**, under the current **Maven/JDK/settings/profiles/POM/local repository**. It **does not automatically prove** other goals, other profiles, or a build after changing source/POM will run offline.

### Step 5 — Inspect the cache and controlled failure testing

From the project directory in Bash:

```bash
ls "$MAVEN_LAB_REPO/org/apache/commons/commons-lang3/3.17.0/"
ls "$MAVEN_LAB_REPO/org/junit/jupiter/junit-jupiter/5.11.4/"
ls "$MAVEN_LAB_REPO/org/apache/maven/plugins/maven-surefire-plugin/3.5.2/"
```

In PowerShell:

```powershell
Get-ChildItem (Join-Path $MAVEN_LAB_REPO "org/apache/commons/commons-lang3/3.17.0")
Get-ChildItem (Join-Path $MAVEN_LAB_REPO "org/junit/jupiter/junit-jupiter/5.11.4")
Get-ChildItem (Join-Path $MAVEN_LAB_REPO "org/apache/maven/plugins/maven-surefire-plugin/3.5.2")
```

Actual directories may contain JARs, POMs, and other metadata. Seeing these three directories **does not prove the cache is complete**, because other transitive/plugin dependencies could still be missing. The decisive check remains building with `-o`.

To understand what a missing cache looks like, you can point to **another completely empty lab cache** and run `mvn -o ... clean verify`. That command will typically report missing artifacts/plugins since the fresh cache was never prepared. **Do not delete shared caches or the lab cache you just verified** merely to induce an error. Use a new path, or skip destructive tests if the machine holds important data.

## 7. Why can `go-offline` succeed while `mvn -o` still fails?

This is the most important practical limitation.

### 7.1. Plugins load components dynamically at goal execution time

Some plugins pick dependencies/providers based on the project classpath, goal configuration, or runtime environment. `go-offline` can resolve statically declared dependencies, yet cannot know every component loaded dynamically later.

**Classic example:** Surefire test runner may resolve a suitable provider at test execution time. If that provider is absent from the local repository, `go-offline` can succeed while `mvn -o test` afterward still fails.

**Fix:** run real lifecycle phases/goals online such as `mvn clean verify` to warm the cache, then verify again with `-o`. Avoid claiming `go-offline` gives an absolute guarantee across all plugins/versions.

### 7.2. A different profile changes the dependency graph

If you prepared the cache without the `integration` profile, yet the offline build runs `mvn -P integration verify`, the profile may activate different dependencies, plugins, or repositories that were never downloaded.

Use the exact same profile flags in both phases:

```bash
mvn -P integration dependency:go-offline
mvn -P integration clean verify
mvn -o -P integration clean verify
```

This is a **workflow pattern**; run verbatim only when the POM actually defines an `integration` profile. The demo project in section 5 **lacks this profile**, so do not run those three commands on the sample POM.

### 7.3. Different settings, mirrors, or local repositories

Two Maven commands can hit different caches because:

- One uses `-s settings-ci.xml`, while the other uses `~/.m2/settings.xml`.
- One passes `-Dmaven.repo.local=/cache/a`, while the other passes `/cache/b`.
- Different mirror/repository IDs produce different artifact origin metadata, and Maven cannot confirm eligibility in offline mode.
- A machine/CI worker has an empty local repository even though a developer's laptop was warmed.

Having a folder named `repository` is not enough; ensure **exact path, exact repository origin, and exact artifacts resolved for the real build**.

### 7.4. POM, plugin versions, or JDK changed

If after warm-up you change:

- Versions of dependencies, imported BOMs, or parent POMs.
- Plugin versions, packaging, profiles, or build steps.
- JDK/toolchain or OS in a way that triggers different OS/arch dependencies/classifiers.
- Extended plugin configuration or modules built.

the old cache may no longer suffice. An offline build passing yesterday does not guarantee tomorrow's offline build passes after editing the POM.

### 7.5. SNAPSHOT versions and metadata

A `1.0.0-SNAPSHOT` can be published multiple times to a remote repository. While offline, Maven **cannot check for newer SNAPSHOTs on remotes**, so it may use the cached build or fail if suitable artifacts are missing.

During online preparation, use sensible update policies (optionally `-U` in an online command when needing the latest SNAPSHOT). **Do not combine `-U` with `-o` expecting Maven to fetch remote updates while offline.** For builds requiring high reproducibility, prefer immutable release versions and checksum/supply-chain controls.

### 7.6. Tests, reporting, and integrations outside Maven Resolver

`-o` prevents Maven from resolving artifacts from remote repositories via its standard mechanism. However, a **third-party plugin or application making its own HTTP calls** may still try reaching external services during goal execution; Maven's offline mode is not a firewall.

Examples include integration tests calling live APIs, Docker image pulls, plugins downloading browser executables, or code generators calling external endpoints. To prove **true zero network dependency**, also test in a genuinely disconnected or egress-blocked environment per policy, rather than relying solely on Maven's `BUILD SUCCESS` with `-o`.

## 8. Why distinguish Maven cache from `target/` and Git?

| Directory | Contents | Offline role |
| --- | --- | --- |
| `src/main/java`, `src/test/java`, `pom.xml` | Source code and project model | Required inputs; normally under version control |
| `target/` | Compiled classes, test reports, and built JARs | Cleared by `mvn clean`; not the Maven artifact cache |
| `~/.m2/repository` or path via `maven.repo.local` | Resolved dependencies, plugins, POMs, metadata | Local artifact source allowing Maven to run offline |
| `.mvn/wrapper/` and `mvnw` if present | Maven Wrapper config/scripts | Selects Maven version, yet the wrapper's Maven distribution must already exist on disk |
| `.maven-repo-lab/` in this exercise | Isolated local repository for testing | Never commit; lab cache only |

When running `mvn clean verify`, Maven deletes `target/` and rebuilds classes and reports. It **does not by default delete the local repository**. Thus a properly warmed cache still builds offline after `clean`.

Do not commit the entire `~/.m2/repository` to Git as a long-term solution. The cache can be huge, hold unrelated artifacts, and contain metadata tied to other repositories. In CI, cached artifacts should be governed by source trustworthiness and checksums; never treat a cache as a trusted source library merely because it sits on disk.

## 9. Maven Wrapper and JDK must also be present before going offline

If a project uses Maven Wrapper (`./mvnw` on Linux/macOS or `mvnw.cmd` on Windows), distinguish:

1. **Maven distribution** referenced by the wrapper (may need downloading on first run).
2. **Maven local repository** storing artifacts Maven uses.
3. **JDK/toolchain** for compiling source code.

`dependency:go-offline` focuses on **dependencies/plugins of the Maven project**, and does not guarantee you have downloaded the wrapper's Maven distribution or installed the JDK. A laptop that has never run the wrapper can fail offline **before Maven even starts**.

When preparing an offline machine:

- Run the wrapper online at least once so the Maven distribution is ready, or pre-provision Maven.
- Confirm `mvn -version` or `./mvnw -version` reports the right Maven and JDK.
- If using toolchains, annotation processors, or custom generators, ensure those components are ready too.
- Do not assume identical caches across Linux and Windows when OS/architecture-qualified dependencies exist.

## 10. Multi-module projects (reactor) and offline builds

A multi-module project can have the layout:

```text
parent/
├── pom.xml
├── common/
│   └── pom.xml
└── api/
    └── pom.xml
```

Module `api` may depend on module `common` at the same SNAPSHOT version. When building the full reactor, Maven can resolve inter-module dependencies from outputs built inside the reactor, **without downloading `common` from a remote repository**.

In Maven Dependency Plugin `go-offline`, `excludeReactor` defaults to `true`, meaning it does not try resolving artifacts belonging to the current reactor as remote dependencies. This is usually the right behavior to warm external dependencies.

However, if offline you build only module `api` and skip `common`, that internal dependency is no longer in the reactor. Then you must:

- Build dependent modules together (e.g. `-pl api -am` from root).
- Or have previously installed/published `common`'s artifact into a suitable local repository.

Example **exclusively for a multi-module project that actually has an `api` module**:

```bash
mvn -pl api -am clean verify
mvn -o -pl api -am clean verify
```

`-pl` selects the module; `-am` tells Maven to also build modules the selected module depends on. The demo project in section 5 is **single-module** and has no `api`; do not run these commands on it.

**Common pitfall:** the cache holds external dependencies, yet lacks internal modules needed when building selectively. `go-offline` cannot replace proper reactor selection or installing/publishing internal modules.

## 11. Preparing caches for CI or air-gapped environments

A pipeline can split into two phases:

### Phase A: online with repository access

- Check out the exact commit and use the exact Maven/JDK/settings/profiles.
- Run `dependency:go-offline`.
- Run the real lifecycle (e.g. `clean verify`) plus any plugin goals needed later to warm dynamic downloads.
- Store the appropriate local Maven repository cache in CI's cache store if platform policy permits.
- Control access permissions, repository sources, checksums, cache size, and retention lifecycle.

### Phase B: offline environment

- Use the exact same commit/POM and compatible configuration.
- Restore the cache into the **exact local repository** specified to Maven.
- Verify Maven/JDK/toolchains and external tools are provisioned.
- Run `mvn -o clean verify` or matching commands without adding unwarmed goals.
- Report exact missing artifacts/plugins on failure; never secretly enable network access to "fix" an offline build.

**Note:** CI caches often key on POMs and lockfile/wrapper/JDK/OS versions; overly broad keys can harbor stale artifacts or artifacts from untrusted repos. Caches do not replace an internal artifact repository or dependency version governance.

### Two-stage Bash skeleton example

Assuming the repository sits at `$PWD/.maven-repo-lab` and the real pipeline already provides Maven/JDK:

```bash
# Online preparation
REPO="$PWD/.maven-repo-lab"
mvn -B -ntp "-Dmaven.repo.local=$REPO" dependency:go-offline
mvn -B -ntp "-Dmaven.repo.local=$REPO" clean verify

# After transferring the cache to the offline environment:
mvn -B -ntp -o "-Dmaven.repo.local=$REPO" clean verify
```

This is a **logical template**, not a provider-specific CI config. Copying/caching across environments must follow pipeline policy. Never embed absolute paths containing personal machine usernames inside cached artifacts, as they will not match new runners.

## 12. Error messages in offline builds and how to handle them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Cannot access ... in offline mode` | Maven needs an artifact from a remote repository missing from the applicable cache | Return to online phase with same settings/repos, warm the artifact, and retry |
| `Plugin ... has not been downloaded from it before` | Required plugin or metadata is missing from that cache | Pin plugin version, run goal/lifecycle online, then verify offline |
| `No plugin found for prefix ...` | Plugin prefix/metadata unresolved or plugin not explicitly declared | Declare plugin in POM or invoke full coordinates and warm online |
| `Could not resolve dependencies` during tests | Missing JUnit/transitives/provider or test profile differed during prep | Warm `clean verify` online with right profile; inspect dependency tree |
| `Non-resolvable parent POM` | Missing parent or repository holding parent | Check parent coordinates, offline cache, and `relativePath` if applicable |
| `Could not find artifact ... SNAPSHOT` | Snapshot uncached, version changed, or source metadata differed | Download matching SNAPSHOT online with corresponding repo/settings |
| `go-offline` passes yet offline `verify` fails | Plugin resolves additional artifacts during execution | Run full lifecycle online to warm, then verify with `-o` |
| Offline passes on laptop yet fails on CI | CI has empty cache, different settings/mirror, or different JDK/OS | Compare cache paths, POMs, profiles, settings, wrapper/JDK |
| Maven Wrapper fails before loading POM | Maven distribution not yet on machine | Provision/warm wrapper while online |
| `mvn -o clean verify` passes yet HTTP tests fail | Tests/plugins call external services outside Maven Resolver | Mock/stub services or provision offline test services |
| Entries exist in `~/.m2/repository` yet Maven demands download | Repository-scoped metadata, different local repo path, or missing POM/JAR | Check effective settings and full error; do not copy JARs randomly |
| Offline `mvn dependency:go-offline` fails immediately | Running preparation goal while cache is still incomplete | Run in a download-permitted phase before switching to `-o` |
| Only offline `package` passes while `verify` fails | Goals in verify/reporting/integration tests need extra artifacts | Warm the exact required phases/goals |
| `mvn clean` deletes `target` yet cache remains | `clean` does not delete the local Maven repository | Expected normal behavior |

When analyzing errors, read the **missing artifact/plugin coordinates**, **relevant repository ID/URL**, **failing phase/goal**, and **actual local repository**. Offline errors usually indicate a missing input, not a broken `-o` flag.

**Never do the following:** wipe all of `~/.m2/repository` on a shared work machine to "refresh" before diagnosing; overwrite release artifacts with JARs downloaded from unknown sites; secretly switch `-o` back to online builds in CI without reporting; or skip tests just to achieve `BUILD SUCCESS`.

## 13. Does offline build equal reproducible or hermetic build?

Three related yet distinct concepts:

- **Offline build:** Maven does not need to fetch more artifacts from remote repositories via normal resolution and still builds from already-present inputs.
- **Reproducible build:** given equivalent inputs and tooling, generated artifact contents can be recreated consistently; also depends on timestamps, encoding, toolchain, filesystem, and plugin configuration.
- **Hermetic build:** controls all inputs and blocks undeclared external dependencies; `-o` affects only Maven Resolver and is insufficient by itself to guarantee hermeticity.

A lab run can prove `mvn -o clean verify` passes without proving JARs are bit-for-bit identical across machines. Likewise, `mvn -o` does not stop a plugin from opening HTTP requests to services outside Maven.

If an organization requires reproducible and high-assurance builds, combine version pinning, controlled repository mirrors, checksum verification, explicit toolchains, environment variable control, secret isolation, and a genuinely network-restricted build environment.

## 14. Checklist to verify `go-offline` reliability

Before concluding a project supports offline builds, verify:

1. Using the **exact POM/commit/branch** that will run offline.
2. **Maven and JDK** are installed or the wrapper distribution is prepared.
3. POM pins versions of critical dependencies and plugins; parents/BOMs resolve.
4. **Identical settings, mirrors, active profiles, and local repository** are used in both prep and offline phases.
5. `dependency:go-offline` succeeded **online** without accidentally excluding needed scopes/tests/transitives.
6. Executed the **entire required lifecycle/goals** online to warm dynamic downloads.
7. Cache holds POMs/JARs/plugins and metadata matching the resolved repositories.
8. Executed **`mvn -o clean verify`** with the same config; not merely `compile` or `package` if CI runs `verify`.
9. Tested **custom goals** or integration tests needed offline with `-o`.
10. If **true zero network** is required, tested in a network-disconnected or egress-blocked environment.
11. For multi-module builds, selected the proper reactor and ensured internal modules are available.
12. Documented the proven scope: **which commands, profiles, JDK/Maven, and cache** passed.

## 15. Exercises and self-check questions

1. Explain the difference between `dependency:go-offline` and `mvn -o clean verify`. Which command mainly **prepares**, and which **verifies**?
2. Create the `offline-maven-lab` project, choose `.maven-repo-lab/` as the cache, and run `go-offline` while online.
3. Run `mvn clean verify` online against the **same local repository**, confirming all three tests PASS. Why is warming the test goal more thorough than reading a dependency list?
4. Disconnect from the network or block repository access, run `mvn -o clean verify` and `mvn -o exec:java`. Verify stdout `Xin chào, Maven!`.
5. Pick a **different, empty** local repository and try `mvn -o clean verify`. Predict the error class and explain why the earlier cache did not follow to the new path.
6. In another project, run only `go-offline` without warming tests. If Surefire needs a provider resolved at test runtime, what can happen offline?
7. Create a test profile (in a separate test POM) enabled only via `-P integration`. Why can preparing without that profile miss dependencies?
8. Why does `mvn dependency:tree` not replace full verification covering Maven plugins and custom goals?
9. In a multi-module project with `common` and `api`, why use `-pl api -am` when selecting only `api` for an offline build?
10. Distinguish missing parent POM, missing plugin, missing test provider, unprovisioned JDK, and HTTP failures from tests calling external services.
11. If a new SNAPSHOT dependency was just published, will `-o` automatically pick up the new build? Why?
12. A team wants to claim "hermetic builds" merely because `mvn -o clean verify` passes. What other conditions are required for that claim to be accurate?

## 16. Conclusion

**`dependency:go-offline` is a preparation step, `mvn -o` is the offline execution mode, and proper verification must run the real workflow.** Maven needs more than main-code JARs: parent POMs, BOMs, plugins, transitive dependencies, test providers, and sometimes dynamically resolved components.

Most reliable workflow to learn and apply:

1. Use an explicit local repository, never confusing it with `target/`.
2. Run `dependency:go-offline` while online.
3. Warm the full lifecycle/goals while online.
4. Re-run the exact workflow with `-o` against the same cache, ideally in a disconnected environment when required.
5. On failure, fix missing artifacts/plugins or configuration mismatches **based on evidence**, without wiping caches blindly or skipping tests.

## 17. Official documentation

- [Apache Maven Dependency Plugin — dependency:go-offline](https://maven.apache.org/components/plugins/maven-dependency-plugin/go-offline-mojo.html)
- [Apache Maven Dependency Plugin — Overview](https://maven.apache.org/plugins/maven-dependency-plugin/)
- [Apache Maven — Introduction to Repositories, Building Offline](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
