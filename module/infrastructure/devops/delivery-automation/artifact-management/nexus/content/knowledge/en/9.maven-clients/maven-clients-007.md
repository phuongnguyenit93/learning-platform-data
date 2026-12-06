# Verifying Direct and Transitive Dependencies from a Clean Machine

> **Chapter:** Maven client  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learning to operate Sonatype Nexus Repository to manage, distribute, and control artifacts in the build/release chain, covering hosted/proxy/group repositories, Maven, npm, Docker registries, retention policies, access control, CI/CD integration, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **direct dependencies** and **transitive dependencies** in a Maven dependency graph.
2. Explain why a project builds on a developer's laptop yet fails when run on a **clean machine**.
3. Configure the Maven client to download dependencies, parent POMs, and plugins through a **Nexus Maven group**.
4. Run `dependency:tree`, `dependency:resolve`, and `clean verify` with an **isolated, initially empty local Maven repository**, and verify the results.
5. Analyze version conflicts, scopes, exclusions, dependency management, snapshots, mirrors, 401/403/404 errors, and caching; design a repeatable test in CI.

## 1. What Are Direct and Transitive Dependencies?

In Maven, a project declares the libraries it requires inside `<dependencies>` in `pom.xml`. These are **direct dependencies**. Each library typically has its own POM; libraries declared in a dependency's POM can bring in **transitive dependencies**. Maven constructs a dependency graph and applies rules for scope, optionality, exclusions, dependency management, and version mediation.

Hypothetical example:

- `com.example:order-service:1.0.0` directly declares `com.example:checkout-client:2.1.0`.
- `checkout-client` in turn declares `com.example:shared-model:1.3.0`.
- `order-service` also directly declares `org.slf4j:slf4j-api:2.0.12`.

~~~mermaid
flowchart TD
    A["order-service:1.0.0"] -->|"Direct"| B["checkout-client:2.1.0"]
    A -->|"Direct"| D["slf4j-api:2.0.12"]
    B -->|"Transitive"| C["shared-model:1.3.0"]
~~~

In `order-service/pom.xml`, the declaration may look like:

~~~xml
<dependencies>
  <dependency>
    <groupId>com.example</groupId>
    <artifactId>checkout-client</artifactId>
    <version>2.1.0</version>
  </dependency>
  <dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-api</artifactId>
    <version>2.0.12</version>
  </dependency>
</dependencies>
~~~

The `com.example` coordinates are illustrative only; to practice for real, publish the corresponding POMs/JARs to an authorized repository.

| Category | Declaration Source | Role in the Graph |
| --- | --- | --- |
| **Direct** | Application's effective POM, including inherited dependencies or active profile configs | Library requested by the project |
| **Transitive** | POMs of dependencies along paths traversed by Maven | Library brought in indirectly |
| **Parent POM, BOM** | `<parent>`, `<dependencyManagement>`, BOM import | Maven must download the POM to determine config/versions; a BOM does not automatically add every dependency to the classpath |
| **Build plugin** | `<build><plugins>` and lifecycle | Maven must resolve plugins and plugin dependencies, though they are not normal application dependencies |

A library can appear in multiple branches of the graph. Maven selects an effective version according to its rules; therefore, **not every version mentioned in source POMs is present on the final classpath**.

### Reading a Dependency Tree

An illustrative `dependency:tree` output:

~~~text
[INFO] com.example:order-service:jar:1.0.0
[INFO] +- com.example:checkout-client:jar:2.1.0:compile
[INFO] |  \- com.example:shared-model:jar:1.3.0:compile
[INFO] \- org.slf4j:slf4j-api:jar:2.0.12:compile
~~~

- The two lines immediately below the root (`checkout-client`, `slf4j-api`) are direct dependencies.
- `shared-model` under the `checkout-client` branch is a transitive dependency for `order-service`.
- `compile` is the effective scope in the graph; Maven may compute a different scope than originally declared in the branch.

**The dependency tree shows the graph Maven calculated**, but to know whether each JAR/POM can actually be downloaded from Nexus, you must pair it with a test from an empty local repository and inspect download sources.

## 2. Why Test on a Clean Machine?

By default, Maven caches artifacts, plugins, POMs, and metadata in `~/.m2/repository`. Caching speeds up builds but can **mask the fact that an artifact is not actually in Nexus**.

For example, a developer runs `mvn install` for `checkout-client` locally. The artifact lands in the local Maven repository, so `order-service` compiles even if `checkout-client` or its transitive dependency `shared-model` was never properly published to Nexus. On a fresh CI runner, the same command fails with `Could not find artifact`.

Other factors can also cause two machines to produce different results:

- The older machine has a different `settings.xml`, mirror, profile, or credentials.
- The older machine is using a cached `-SNAPSHOT` build while metadata on Nexus has changed.
- A parent POM, BOM, or plugin exists only in local cache or was downloaded directly from the Internet.
- Maven/JDK versions differ, different profiles are active, or dependency sources use version ranges.
- The build uses `systemPath`, local files, external tools, or an artifact built in the reactor that was never published.

| Verification Level | Condition | Value |
| --- | --- | --- |
| **Isolated local repository** | `-Dmaven.repo.local` pointing to a new, empty directory | Detects issues hidden by local cache |
| **Fresh runner/container** | Standardized JDK/Maven image; no old cache mounted | Detects environment and configuration differences |
| **Maven traffic restricted to Nexus** | Mirror and network policy per design | Confirms Nexus supplies the packages/plugins needed by the build |

For a clean test, **you do not need to delete `~/.m2` on your machine**. Creating a fresh local Maven directory per test is both safe and reproducible.

## 3. How Does Nexus Serve Dependencies?

In the Sonatype Nexus Repository module, a typical Maven layout consists of:

| Example Repository | Format/Type | Purpose |
| --- | --- | --- |
| `maven-releases` | `maven2 + hosted` | CI publishes internal release JARs/POMs |
| `maven-snapshots` | `maven2 + hosted` | Publishes development builds with `-SNAPSHOT` suffix |
| `maven-central-proxy` | `maven2 + proxy` | Downloads/caches dependencies from Maven Central |
| `maven-public` | `maven2 + group` | Single URL for Maven to read across hosted/proxy members |

~~~mermaid
flowchart LR
    CI["CI publish"] -->|"deploy"| H["Maven hosted"]
    DEV["Clean machine / CI consumer"] -->|"resolve"| G["Maven group"]
    G --> H
    G --> P["Maven proxy"]
    P --> UP["Maven Central upstream"]
~~~

**Publish** to hosted; **resolve** typically through the group. The group does not create a separate permanent copy of every package from its members.

Before testing, verify that the group contains the needed hosted and proxy repositories; internal artifacts **and their POMs** are published; transitive libraries exist in an authorized source; and snapshots are enabled when needed. Repository names in the table are illustrative conventions only.

Sometimes an artifact exists in `maven-releases` yet Maven still fails to download it through `maven-public` because the group does not include that hosted repo or the account lacks read permission. This error only surfaces clearly when local cache is excluded.

## 4. Configuring `settings.xml` to Route Maven Through Nexus

Maven can inherit repository definitions from the POM, parent POM, profiles, `settings.xml`, and Super POM. For a test that genuinely evaluates **Nexus's ability to supply dependencies**, configure an appropriate mirror in the runner's `settings.xml`.

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
  <servers>
    <server>
      <id>nexus-public</id>
      <username>CI_READ_USER_FROM_SECRET</username>
      <password>CI_READ_TOKEN_FROM_SECRET</password>
    </server>
  </servers>
</settings>
~~~

- `mirrorOf=*` routes matching Maven repositories through the Nexus mirror; in this test, the goal is to avoid direct dependence on external registries.
- `id=nexus-public` is the mirror ID; the `<server>` block uses the **same ID** so Maven selects the right credentials.
- The URL above is illustrative; replace it with your real Maven group, valid TLS, and read permissions.
- `CI_READ_...` strings are **placeholders**. Never commit real secrets to Git; CI should generate settings from a secret manager or approved credential mechanism.
- If the group permits anonymous downloads, `<servers>` may be omitted.

In organizations with multiple repository/mirror exceptions, inspect the effective `mirrorOf`. To confirm the download source, check Maven logs for `Downloading from nexus-public: ...`, and apply network policies to block direct downloads outside Nexus.

### Commonly Confused Configuration Places

| Configuration | Effect |
| --- | --- |
| `pom.xml <dependencies>` | Declares direct dependencies of the module |
| `pom.xml <dependencyManagement>` | Governs version/scope/exclusions per Maven rules; BOMs do not add all dependencies to the classpath automatically |
| `pom.xml <repositories>` | Dependency download sources, which can be overridden by a mirror |
| `pom.xml <pluginRepositories>` | Plugin download sources |
| `pom.xml <distributionManagement>` | Target to **publish/deploy** artifacts to hosted |
| `settings.xml <mirrors>` | Redirects download requests through the matching Maven endpoint |
| `settings.xml <servers>` | Credentials keyed by repository or mirror ID |

**Plugins also matter:** `mvn dependency:tree` needs the Maven Dependency Plugin; `mvn clean verify` may need compiler, surefire, jar, and other plugins. If a plugin cannot be downloaded from the Nexus group, a clean machine will fail before printing the project's dependency tree. That is an artifact distribution error to investigate, not definitive proof that an application dependency is missing.

## 5. Practice on Linux/macOS: Isolating the Local Repository and Running Full Checks

Run the following commands in the project directory containing `pom.xml`. Filenames, settings paths, and URLs are examples; the machine requires a compatible JDK/Maven, read access to the Nexus group, and network connectivity to the endpoint.

### 5.1. Preparation

~~~bash
mvn -version

SETTINGS_FILE=/secure/path/nexus-read-settings.xml
CHECK_ROOT="$(mktemp -d)"
LOCAL_REPO="$CHECK_ROOT/m2"
mkdir -p "$LOCAL_REPO"

printf 'Local Maven repository: %s\n' "$LOCAL_REPO"
~~~

Use the **same** new `LOCAL_REPO` across the entire verification run to distinguish initial download errors from post-download build errors; when you want to repeat a **completely fresh** test, create a new `CHECK_ROOT`. Do not delete your personal Maven cache for testing.

### 5.2. Print the Dependency Tree

~~~bash
mvn -B -ntp -U \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree \
  -DoutputType=text \
  -DoutputFile="$CHECK_ROOT/dependency-tree.txt"
~~~

Explanation:

- `-B`: batch mode; `-ntp`: reduces download progress output for CI.
- `-U`: asks Maven to check for snapshot updates/certain cached states where applicable. With an empty repository, most artifacts must be freshly downloaded.
- `-s`: Maven settings configured with the Nexus mirror.
- `-Dmaven.repo.local`: isolated cache, initially empty.
- `maven-dependency-plugin:3.7.1:tree`: invokes a pinned plugin version for stable testing; organizations may standardize on another version.
- `-DoutputFile`: writes the tree to a file for inspection and archiving as CI evidence.

Inspect the tree for **every module under evaluation**, especially in multi-module projects. Parents/BOMs, profiles, and scopes can cause an artifact to appear in one module while being absent from another.

To trace specific paths pulling `shared-model` into the graph:

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree \
  -Dincludes=com.example:shared-model
~~~

Filtered output helps trace transitive origins. It does not replace the full graph saved earlier.

### 5.3. Actually Resolve Dependencies

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:resolve
~~~

The `resolve` goal tests resolving the project's dependency artifacts according to plugin behavior/scope. If a dependency's POM declares a transitive JAR missing from permitted repositories, Maven fails with `Could not resolve dependencies`.

Example filtering for runtime-scoped dependencies per plugin capabilities:

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:resolve \
  -DincludeScope=runtime
~~~

Filtering to runtime alone does not prove `test`, `provided`, or build plugin dependencies were checked. To verify the full build lifecycle, run the next step.

### 5.4. Build, Test, and Lifecycle Verification

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  clean verify
~~~

`clean verify` forces Maven to use plugins and dependencies for the configured lifecycle. Succeeding at `dependency:tree` yet failing at `verify` can indicate a missing plugin, test dependency, annotation processor, compiler/JDK mismatch, or an actual test failure.

Treat `BUILD SUCCESS` only as evidence that the goals **configured by the project** succeeded; if tests were skipped or integration tests are unbound from the lifecycle, state that explicitly in conclusions.

### 5.5. Reading Logs and Local Repository Contents

When the Nexus mirror works, Maven prints lines like:

~~~text
Downloading from nexus-public: https://nexus.example.com/repository/maven-public/...
Downloaded from nexus-public: https://nexus.example.com/repository/maven-public/...
~~~

Combine logs, the fresh local repo, and the graph to verify that both **direct and transitive** artifacts downloaded from the intended source. Example local repo after success:

~~~text
<LOCAL_REPO>/
  com/example/checkout-client/2.1.0/
    checkout-client-2.1.0.pom
    checkout-client-2.1.0.jar
  com/example/shared-model/1.3.0/
    shared-model-1.3.0.pom
    shared-model-1.3.0.jar
~~~

These paths assume normal JAR packaging and existing example artifacts; POM, BOM, or plugin dependencies may differ. Maven may create metadata files such as `_remote.repositories` or `.lastUpdated`. Inspect them during troubleshooting, but **do not edit them manually** to manipulate the resolver.

When reporting, record the **Maven/JDK version**, the `settings.xml` used (with secrets redacted), repository URL, timestamp, missing GAV, error message, and artifact checksums when required by process.

### 5.6. Creating a Fresh Local Repository on Windows PowerShell

On Windows, you can likewise create a fresh test path without deleting the user's cache:

~~~powershell
mvn -version
$settingsFile = "C:\secure\nexus-read-settings.xml"
$checkRoot = Join-Path $env:TEMP ("nexus-maven-check-" + [guid]::NewGuid().ToString("N"))
$localRepo = Join-Path $checkRoot "m2"
New-Item -ItemType Directory -Path $localRepo -Force | Out-Null

mvn -B -ntp -U -s "$settingsFile" "-Dmaven.repo.local=$localRepo" org.apache.maven.plugins:maven-dependency-plugin:3.7.1:tree -DoutputType=text "-DoutputFile=$checkRoot\dependency-tree.txt"
mvn -B -ntp -s "$settingsFile" "-Dmaven.repo.local=$localRepo" org.apache.maven.plugins:maven-dependency-plugin:3.7.1:resolve
mvn -B -ntp -s "$settingsFile" "-Dmaven.repo.local=$localRepo" clean verify
~~~

In PowerShell, wrapping `-Dmaven.repo.local=...` in quotes avoids errors if paths contain spaces. Save the outputs and delete only the **test directory** after verification completes.

## 6. Graph Analysis: Scope, Version Mediation, Optionality, and Exclusions

### 6.1. How Scope Affects Transitivity

| Scope | Role | What to Keep in Mind When Reading the Graph |
| --- | --- | --- |
| `compile` | Standard dependency used at compile/runtime | Usually appears in compile/runtime graphs |
| `runtime` | Needed at runtime, not necessarily at compile time | Usually downloaded for runtime |
| `test` | Used only within module tests | Not transitively propagated as a runtime dependency to consumers |
| `provided` | Needed at compile time; expected from runtime environment | Not packaged by default as a runtime dependency |
| `system` | Points to a JAR at a local path | Poor reproducibility; avoid in pipelines |
| `import` | Used for BOM POMs inside `dependencyManagement` | Not a normal classpath dependency |

Maven **computes transitive scopes from relationships between dependencies**, rather than blindly copying every scope from upstream POMs. Rely on the graph of the specific module being built to determine effective scopes.

### 6.2. Version Mediation and dependencyManagement

Suppose:

~~~text
order-service
  +- library-a:1.0 -> shared-core:1.0
  \- library-b:1.0 -> shared-core:2.0
~~~

Maven normally applies **nearest definition wins**: the version closest to the root takes precedence; when two paths have equal depth, declaration order can decide. `dependencyManagement` in the effective POM can also enforce the selected version per Maven rules.

Therefore, even if two branches mention different versions of `shared-core`, the classpath normally contains **only one version selected by Maven**. To find out which one, inspect the dependency tree, effective POM, and imported BOMs.

Example version declaration in `dependencyManagement`:

~~~xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.example</groupId>
      <artifactId>shared-core</artifactId>
      <version>2.0.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
~~~

This block **does not automatically add** `shared-core` to the classpath if no dependency in the graph requests it. It only supplies a management rule applied by Maven when applicable.

### 6.3. Optional Dependencies and Exclusions

A dependency marked `optional=true` in a library's POM is generally **not transitively propagated** to consuming projects. If a consumer needs functionality tied to that dependency, declare it directly.

An exclusion removes only a specific transitive path:

~~~xml
<dependency>
  <groupId>com.example</groupId>
  <artifactId>checkout-client</artifactId>
  <version>2.1.0</version>
  <exclusions>
    <exclusion>
      <groupId>com.example</groupId>
      <artifactId>shared-model</artifactId>
    </exclusion>
  </exclusions>
</dependency>
~~~

If another branch still brings in `shared-model`, the artifact remains in the graph. After excluding a dependency, re-run `dependency:tree` and `verify` to catch compilation or runtime errors.

### 6.4. Avoiding Accidental Reliance on Transitive Libraries

If `order-service` code **directly imports classes from `shared-model`** while the POM only declares `checkout-client`, the build may pass today thanks to the transitive dependency. Tomorrow, if `checkout-client` changes its POM and drops `shared-model`, the consumer's build breaks.

When application code directly uses APIs from `shared-model`, **declare it as a direct dependency**. You can use:

~~~bash
mvn -B -ntp \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:analyze
~~~

The `analyze` goal reports `used but undeclared` or `declared but unused` dependencies. However, bytecode analysis has limitations with reflection, annotation processors, and code generation. Do not automatically remove every dependency flagged as unused without understanding the code.

## 7. How Online Clean Tests Differ from Offline Tests

After running online with an isolated local repository, you can additionally check:

~~~bash
mvn -B -ntp -o \
  -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  verify
~~~

`-o` instructs Maven to run **offline**, using only artifacts/plugins already present locally.

| Test | Proves | Does Not Prove |
| --- | --- | --- |
| **Online, empty local repo** | Artifacts required by the build could be fetched via Nexus at test time | Every future version will remain available |
| **Offline after successful online run** | Cached artifacts/plugins suffice for the tested build | Nexus is still available for new requests |
| **Offline with empty local repo** | Typically fails due to missing dependencies/plugins | Cannot be used as evidence that Nexus is broken |

**Never begin a Nexus test with `mvn -o` on an empty directory.** The goal is to verify the online download path of direct and transitive dependencies from the Nexus group.

## 8. Common Errors When Running from a Clean Machine

| Symptom | Possible Cause | Where to Investigate |
| --- | --- | --- |
| Old machine builds, clean runner reports `Could not find artifact` | Artifact is in old cache but never published | Check GAV in hosted/group, CI deploy logs, and local cache |
| Only transitive dependency `shared-model` missing | Dependency's POM references an unpublished artifact or group lacks source | Check dependency tree, upstream POM, and group members |
| `Non-resolvable parent POM` | Parent missing in Nexus, wrong version, or invalid `relativePath` | Check parent GAV, parent POM, and repository group |
| BOM import fails | BOM POM cannot be downloaded | Check BOM coordinates and resolution endpoint |
| `PluginResolutionException` | Group/proxy cannot download Maven plugin or plugin dependency | Check `pluginRepositories`, proxy upstream, and mirror |
| `401 Unauthorized` | Wrong credentials, mirror ID does not match server ID | Check secrets, settings, and auth |
| `403 Forbidden` | Missing read permission on repository | Check Nexus roles/privileges |
| `404 Not Found` | Wrong GAV/version, missing repo/member, metadata, or negative cache | Check URL, each member, upstream, and POM |
| `PKIX path building failed` | JDK does not trust CA/TLS certificate | Check certificate chain, hostname, and truststore |
| Stale SNAPSHOT downloaded | Local cache, metadata, and update policy | Test `-U` in a clean environment and read metadata |
| Selected version differs from expected | Conflict mediation, BOM, profile, `dependencyManagement` | Inspect dependency tree and effective POM |
| `tree` passes yet `verify` fails | Missing plugin/test dependency or real build/test failure | Read compiler/surefire/plugin logs and test reports |
| Maven goes to Internet instead of Nexus | Settings/mirror inactive or tool outside Maven downloads directly | Check `-s`, `mirrorOf`, download logs, and network policy |
| Clean test fails while warm cache still works | Cache masks repository/metadata outage | Save logs from both runs; use clean runner as investigation baseline |
| Timeout or `502/503/504` | Nexus, upstream, network, or reverse proxy issue | Correlate timestamps, Nexus logs, and upstream health |

HTTP codes depend on auth paths, reverse proxies, and versions. Collect the **GAV, repository URL, HTTP status, response text, timestamp, and logs** before modifying configuration. Avoid granting admin privileges to CI as a quick fix for 401/403 errors.

### Investigation Order

1. Identify the missing artifact: direct dependency, transitive dependency, parent, BOM, or plugin?
2. Verify whether Maven contacted the Nexus group or another source; did it unintentionally use a local cache?
3. Verify the `maven2` format, group members, whether hosted has both POM and JAR, and whether proxy has the right upstream.
4. Check `settings.xml`, read permissions, TLS, JDK/Maven, active profiles, and snapshot policy.
5. Analyze scope, optionality, exclusions, `dependencyManagement`, and version mediation.
6. Re-test with a **fresh** local repository; run `dependency:tree`, `resolve`, and `verify`.
7. Record the fix in CI so the next release does not regress.

If `mvn -X` is needed for detail, enable it only in a controlled environment; inspect and mask credentials before sharing logs.

## 9. Integrating Clean-Machine Checks into CI/CD Pipelines

Running the check on a fresh CI runner before release catches missing packages in Nexus while there is still time to fix the publishing pipeline.

~~~mermaid
flowchart TD
    A["Commit or release request"] --> B["Fresh runner, pinned JDK/Maven"]
    B --> C["Nexus mirror settings + read secret"]
    C --> D["Empty local Maven repo"]
    D --> E["dependency:tree / dependency:resolve"]
    E --> F["clean verify"]
    F --> G{"Meets criteria?"}
    G -->|Yes| H["Archive graph, versions, and test reports"]
    G -->|No| I["Block release; record GAV/URL/error"]
~~~

### Pass/Fail Criteria

| Item | Pass When | Fail When |
| --- | --- | --- |
| Local repo | Fresh, empty at start; no stale cache used | Shared cache reused without noting it |
| Download source | Maven dependencies/plugins go through Nexus group per design | Download requests hit unapproved external sources |
| Direct dependencies | Every GAV required for build resolves cleanly | At least one direct artifact is missing |
| Transitive dependencies | Graph and transitive artifacts resolve cleanly | Missing POM/JAR or conflict breaks the build |
| Build/test | `clean verify` passes and expected tests run | Compile/plugin/test failure |
| Record | JDK/Maven versions, graph, redacted settings, and logs captured | Insufficient data to reproduce error |

Note: `BUILD SUCCESS` on a clean runner **does not prove byte-for-byte reproducible builds**. Outputs can still depend on JDK, plugin versions, timestamps, SNAPSHOTs, version ranges, and environment. The check primarily confirms **artifact supply and resolve/build/test viability**.

If producer and consumer are two modules in **the same Maven reactor**, Maven may serve the consumer from the reactor artifact without ever downloading from Nexus. To prove a published artifact works independently, build the consumer in a **separate job/checkout**, with an empty local repo and without running `mvn install` on the producer beforehand.

## 10. Lab Exercise with Verification Output

**Context:** The company has `maven-releases`, `maven-snapshots`, `maven-central-proxy`, and `maven-public`. The library team publishes `checkout-client:2.1.0` with transitive dependency `shared-model:1.3.0`. The application team develops `order-service`.

### Task A — Graph Analysis

1. Mark `order-service`'s direct dependencies and transitive dependencies through `checkout-client`.
2. State whether each GAV is provided by hosted or proxy and why the Maven client should download via the group.
3. Explain why running `mvn install` on a laptop can skew dependency verification.

### Task B — Verification on a Clean Environment

1. Confirm POM/JAR for `checkout-client` and `shared-model` are in hosted and the group includes required members.
2. Prepare Maven settings using the `maven-public` mirror and read credentials stored in a secret.
3. Create an empty local repository and record `mvn -version`.
4. Run `dependency:tree`; archive the graph and highlight the `order-service → checkout-client → shared-model` branch.
5. Run `dependency:resolve`, then `clean verify`; confirm download logs go via `nexus-public`.
6. Repeat on a **second clean runner**; compare graphs, download sources, and results.
7. Run `dependency:analyze` to check if the project directly calls APIs from libraries only declared transitively.

### Task C — Controlled Fault Injection

In a lab repository or using test versions:

- Point a transitive dependency to an **unpublished** version; observe the error from a clean runner. Do not delete production artifacts.
- Test with settings lacking read permission; record Nexus's response and compare it against a missing-artifact case.
- Fix the root cause, create a **new local repository**, and repeat the test to prove it does not rely on stale cache.

### Report Template

| Field | Data to Record |
| --- | --- |
| Source | Module name, commit SHA |
| Environment | OS/container, Maven and JDK versions |
| Maven settings | Mirror ID, group URL, active profiles, secrets redacted |
| Local repository | Dedicated path, confirmed initially empty |
| Direct dependencies | GAV, scope, resolution result |
| Transitive dependencies | GAV, path in tree, effective scope/version |
| Parent/BOM/plugins | Resolution result |
| Build | `clean verify` result, test report |
| Remote source | `Downloading from ...` lines, related URLs |
| Final outcome | Pass/fail, actual error, and corrective action |

## 11. Self-Assessment Questions

1. Does a JAR present in `~/.m2/repository` prove it exists in Nexus?
2. In `order-service → checkout-client → shared-model`, which dependency is direct to `order-service`?
3. Why doesn't a BOM in `dependencyManagement` automatically add every package it manages to the classpath?
4. If the Dependency Plugin fails to download from Nexus, is that enough evidence to conclude `checkout-client` is missing?
5. Why doesn't `mvn -o verify` succeeding after an online run prove Nexus is still available?
6. When two dependencies request different versions of `shared-core`, how does Maven decide?
7. Why might an exclusion on one dependency fail to remove an artifact from the entire graph?
8. When source code calls APIs from `shared-model`, why should you declare it directly instead of relying on the transitive dependency?
9. Why can testing producer and consumer inside the same reactor miss Nexus publishing errors?
10. With mirror ID `nexus-public`, which ID does `<server>` use to provide credentials?
11. Does a successful `dependency:tree` prove all plugins and test dependencies can be downloaded?
12. If a clean runner returns 404 while a laptop builds normally, which sources and cache states should be compared?

## 12. Key Takeaways

- **Direct** dependencies are requested by the application in the effective POM; **transitive** dependencies come from other dependencies' POMs and are shaped by scope, optionality, exclusions, dependency management, and version mediation.
- A **clean machine** requires an initially empty local Maven repository and deterministic JDK/Maven/settings. Never use a personal cache as proof an artifact was published successfully.
- Maven clients normally **download from a Nexus group**, while CI **publishes to hosted**. Mirrors and read permissions make tests reflect actual artifact sources.
- Combine **`dependency:tree` → `dependency:resolve` → `clean verify`** on an isolated cache; verify direct, transitive, parent, BOM, and build plugin artifacts.
- On failure, inspect the GAV, request source, scope, version, group members, cache, TLS, and credentials before making edits; re-test with a fresh cache.
- Test from an **independent consumer** on a fresh runner after publishing and archive the graph and redacted logs in CI outputs to protect the build/release pipeline via Sonatype Nexus Repository.
