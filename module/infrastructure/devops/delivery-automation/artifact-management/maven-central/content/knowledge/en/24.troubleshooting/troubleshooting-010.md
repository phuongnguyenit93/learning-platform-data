# Handling Unresolvable Transitive Dependencies Even When the Main JAR Is Published

A library's main JAR can be downloaded from Maven Central yet still cause a consuming application build to fail because a transitive dependency cannot be found. For example, an application declares `com.acme.platform:telemetry-client:1.4.0`; the `telemetry-client` JAR downloads successfully, yet Maven reports `com.acme.platform:telemetry-codec:2.1.0` is missing. That does not necessarily mean the main JAR is corrupted. The build tool must also read the module's metadata to know which dependencies the library requires, then construct the dependency graph and download all artifacts.

In Maven, the most important metadata is the POM published alongside the component. In Gradle, metadata can be a Maven POM or Gradle Module Metadata (`.module`). If the POM was not published, the POM omits a dependency, a dependency is marked optional, the scope is non-transitive, a parent/BOM cannot be resolved, or the repository lacks the coordinates referenced by metadata, the main JAR may still download while the dependency graph remains incomplete.

This lesson belongs to the **Troubleshooting** chapter of the service for managing and publishing JVM libraries to Maven Central. The goal is to trace the dependency graph from consumer to published POM, pinpoint the broken dependency edge, fix the metadata source, and publish a new version that resolves cleanly.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why a main JAR can exist while a transitive dependency still fails to resolve.
2. Distinguish binary artifacts from metadata describing the dependency graph.
3. Inspect actual POMs and GAVs published publicly on Maven Central.
4. Trace backward up the dependency tree to locate the exact module declaring the missing dependency.
5. Distinguish failures caused by missing POM, wrong version, parent/BOM, scope, optional, exclusions, and classifiers.
6. Check transitive dependencies of transitive dependencies, not only direct dependencies.
7. Use Maven `dependency:tree`, `dependency:get`, `help:effective-pom`, and resolution logs to diagnose.
8. Use Gradle `dependencies`, `dependencyInsight`, `--info`, and `--refresh-dependencies`.
9. Distinguish repository, cache, metadata, and version conflict errors.
10. Remediate by publishing accurate metadata/dependency versions, then verify from a clean consumer project.

## 2. Why Does the Main JAR Download While a Transitive Dependency Fails?

Maven repositories store a component according to Maven Repository Layout. For coordinates:

```text
groupId:    com.acme.platform
artifactId: telemetry-client
version:    1.4.0
```

the corresponding path is usually:

```text
com/acme/platform/telemetry-client/1.4.0/
    telemetry-client-1.4.0.pom
    telemetry-client-1.4.0.jar
```

The JAR holds bytecode and resources. The POM describes GAV, packaging, dependencies, scopes, optionality, exclusions, parent, and dependency management. Maven reads the POM to learn which modules `telemetry-client` needs. Users can fetch a JAR file by URL or declare artifact-only dependencies in some build tools, yet that does not replace the metadata needed for normal GAV dependency resolution and does not build a transitive dependency graph automatically.

For example, the POM of `telemetry-client` must declare:

```xml
<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-codec</artifactId>
    <version>2.1.0</version>
  </dependency>
</dependencies>
```

When a consumer declares `telemetry-client`, Maven reads the POM and proceeds to resolve `telemetry-codec`. If that dependency does not exist, has the wrong version, or the repository does not serve it, the build fails even though the `telemetry-client` JAR downloaded successfully.

```mermaid
flowchart TD
    A["Consumer declares telemetry-client:1.4.0"] --> B["Download telemetry-client-1.4.0.jar"]
    A --> C["Read telemetry-client-1.4.0.pom"]
    C --> D["Dependency graph"]
    D --> E["telemetry-codec:2.1.0"]
    D --> F["jackson-databind:2.19.0"]
    E --> G{"Codec POM/JAR resolvable?"}
    F --> H{"Jackson POM/JAR resolvable?"}
    G -->|"Yes"| I["Graph complete"]
    G -->|"No"| J["Build failure"]
    H -->|"Yes"| I
    H -->|"No"| J
```

A valid release therefore requires both binary artifacts and accurate metadata. Sonatype requires a POM with every deployment and recommends declaring dependencies accurately so build tools can resolve transitive dependencies for consumers. [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/) and [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html).

## 3. Ordered Diagnostic Tree

When an error occurs, do not start by wiping all caches or republishing the main JAR. Collect evidence in order:

1. **Record the missing coordinates:** `groupId`, `artifactId`, `version`, and `classifier`/`type` if any.
2. **Find the dependency edge:** which module requests those coordinates; is it a direct or transitive dependency?
3. **Check the main library's metadata:** do the POM (and `.module` if Gradle is used) declare the dependency properly?
4. **Check the missing dependency's metadata:** do the POM, JAR, referenced parent POM, and BOM exist?
5. **Check semantics:** do scope, optional, exclusions, classifier, and dependency management alter the graph?
6. **Check repository sources:** is the consumer querying the right repository, mirror, proxy, and namespace?
7. **Check caches:** are Maven/Gradle holding a cached not-found result or stale metadata?
8. **Check version conflicts:** did another dependency select a different version or did a constraint exclude the needed version?
9. **Fix at the producer:** fix the POM/build configuration or publish the missing dependency.
10. **Verify from a clean environment:** re-resolve from an independent consumer before announcing the fix.

Record both the main library coordinates and the missing coordinates. Recording only `Could not resolve dependencies` is insufficient to pinpoint the offending module.

## 4. Step 1: Confirm the Main Component Was Published Completely

Open the Maven Central path for the main library's GAV and verify the expected files:

| File | Purpose | What to verify |
| --- | --- | --- |
| `telemetry-client-1.4.0.pom` | Dependency and GAV metadata | Exists, valid XML, right dependencies |
| `telemetry-client-1.4.0.jar` | Main binary | Exists, right version |
| `telemetry-client-1.4.0-sources.jar` | Source archive | Present if release provides sources |
| `telemetry-client-1.4.0-javadoc.jar` | API documentation | Present if release provides Javadoc |
| `.asc` | Signatures | Filenames match corresponding artifacts |
| `.sha1`, `.md5`, or published checksums | Integrity check | Right file and matching digest per repository |

Example verification path:

```text
https://repo.maven.apache.org/maven2/com/acme/platform/telemetry-client/1.4.0/
```

If the JAR exists yet the POM returns 404, consumers have no standard Maven metadata to fetch transitive dependencies. Check the original bundle and publish workflow to see whether the POM was staged/uploaded. Do not assume Central will auto-generate dependencies from JAR contents; no such mechanism exists.

If the POM exists, download or open the exact publicly published POM to inspect. Compare against `target/telemetry-client-1.4.0.pom` or the effective POM in the producer build. A valid local POM does not prove the published POM is also valid.

## 5. Step 2: Read the Published POM, Not Only the Source POM

Inspect these sections in the main component's POM:

- `groupId`, `artifactId`, `version`, `packaging`.
- `<parent>` and parent version.
- `<dependencies>` containing dependencies that must propagate to consumers.
- `scope`, `optional`, `type`, `classifier` of each dependency.
- `<exclusions>` excluding which dependencies.
- `<dependencyManagement>` managing which versions.
- BOM imports if the POM uses `scope=import`.
- Profiles that might alter the effective dependency list during builds.
- Placeholders/properties resolved at publish time.

Example of a POM missing a dependency:

```xml
<project>
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-client</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>

  <dependencies>
    <!-- telemetry-codec was omitted in the published POM -->
  </dependencies>
</project>
```

The JAR may have compiled with `telemetry-codec` on the classpath in the producer workspace, yet if the dependency does not appear in the published POM, consumers do not know to download it. This is a release metadata error. Fix the source POM and release a new version, such as `1.4.1`; do not attempt to modify the POM of the already published `1.4.0` version.

### 5.1. Dependencies in dependencyManagement Do Not Automatically Become Dependencies

This is a common mistake when authoring POMs manually or configuring BOMs. `<dependencyManagement>` supplies default versions and managed metadata for dependencies when those dependencies are declared. It does not add dependencies to the graph merely because they appear in the managed list.

Wrong if the goal is to propagate the dependency to consumers:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-codec</artifactId>
      <version>2.1.0</version>
    </dependency>
  </dependencies>
</dependencyManagement>
```

If `telemetry-client` genuinely needs `telemetry-codec` at runtime, the POM must declare it under `<dependencies>`:

```xml
<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-codec</artifactId>
    <version>2.1.0</version>
  </dependency>
</dependencies>
```

You can use `dependencyManagement` to manage that dependency's version within the same POM, yet an actual `<dependency>` declaration must still exist. The same applies to BOMs: importing a BOM manages versions; it does not automatically add every library listed in the BOM onto the classpath. [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html).

## 6. Step 3: Check Whether the Missing Dependency Was Published

Extract the coordinates from the error message and check directly:

```text
groupId:    com.acme.platform
artifactId: telemetry-codec
version:    2.1.0
```

Corresponding Maven path:

```text
com/acme/platform/telemetry-codec/2.1.0/
    telemetry-codec-2.1.0.pom
    telemetry-codec-2.1.0.jar
```

Cases:

| Observation | Likely cause | Remedy |
| --- | --- | --- |
| Neither POM nor JAR exists | Component not published yet or wrong GAV/version | Publish the dependency first or fix coordinates |
| JAR exists yet POM is missing | Bundle lacked POM or uploaded with wrong layout | Create a new release with a valid POM |
| POM exists yet JAR is missing | Wrong component packaging/sidecar or missing main artifact | Check packaging, classifier, and bundle |
| POM/JAR exist yet consumer still gets 404 | Wrong repository, proxy, cache, or URL | Check request URL and repository logs |
| POM has unresolvable parent | Parent GAV not published or wrong version | Publish parent first and fix parent reference |
| POM imports unresolvable BOM | BOM GAV/version absent from consumer repository | Publish BOM or fix version |
| POM has dependency version placeholders | Published POM was not interpolated/flattened properly | Check effective POM and packaged POM |

Do not inspect only the main library. Each transitive dependency also has its own POM and can pull in further dependencies. Repeat this step until the entire graph branch resolves.

## 7. Step 4: Check Scope, Optional, and Exclusions

Maven does not propagate all dependencies to consumers in the same way. Scope and optionality can prevent a dependency from appearing on the consumer's classpath or graph.

### 7.1. Scope

| Scope in producer POM | Propagated to consumer? | Primary behavior |
| --- | --- | --- |
| `compile` | Yes, on compile and runtime classpath | Standard dependency; default if scope omitted |
| `runtime` | Yes, per runtime semantics | Needed at runtime, not needed to compile producer |
| `provided` | No | On producer compile/test classpath; runtime container/JDK expected to supply it |
| `test` | No | Used only for producer tests |
| `system` | No | Uses a local path; not resolved from normal repositories and not portable |
| `import` | Not a transitive dependency | Only imports a `pom`-type BOM inside `dependencyManagement` for version management |

If the producer marks `telemetry-codec` as `provided` yet consumers need that library to run standalone, Maven will not propagate it as a regular runtime dependency. If marked `test`, consumers do not receive it at all. Check the real intent: if the library needs the dependency at execution time, use an appropriate scope instead of `provided` or `test`.

### 7.2. Optional Dependencies

A dependency marked:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-codec</artifactId>
  <version>2.1.0</version>
  <optional>true</optional>
</dependency>
```

is not automatically propagated to consumers through this dependency. Producers use `optional` when a dependency is only needed for an optional feature or specific integration. If a consumer uses that feature, the consumer must declare the corresponding dependency directly.

Do not remove `optional=true` merely to silence a resolution error if the dependency is genuinely optional. Determine the API/runtime behavior and document the feature's requirement.

### 7.3. Exclusions

A consumer or intermediate dependency can exclude coordinates from a graph branch:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-client</artifactId>
  <version>1.4.0</version>
  <exclusions>
    <exclusion>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-codec</artifactId>
    </exclusion>
  </exclusions>
</dependency>
```

An exclusion applies on the dependency path where it is declared. If the same component enters the graph through another branch, it can still appear from that branch. Use the dependency tree to locate the exact edge carrying the exclusion rather than just searching for the `artifactId` string across the entire POM.

Apache Maven defines optional dependencies and exclusions as mechanisms to control transitivity; exclusions are placed on individual dependency paths. [Apache Maven — Optional Dependencies and Dependency Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html).

## 8. Step 5: Check Parent POM and BOM

A POM may depend on a parent POM or import a BOM. If those coordinates do not yet exist in the repository the consumer is using, dependency resolution fails even when the main library's JAR is present.

### 8.1. Parent POM

Check:

- Parent `groupId`, `artifactId`, `version`.
- Whether the parent POM has been published.
- Whether the parent version matches the referenced version.
- Whether the consumer POM depends on an inaccessible internal parent.
- Whether the parent POM itself references another parent.

Inside the producer workspace, Maven can locate a parent via `relativePath` or the local reactor. External consumers do not have that source tree. Therefore, the parent must be published and resolvable from repositories consumers use.

### 8.2. BOM Import

Example:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>telemetry-bom</artifactId>
      <version>1.4.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Consumers must be able to resolve the BOM's POM. A BOM manages versions and does not substitute for each component's POM/JAR. If the BOM imports cleanly yet a dependency managed by the BOM has not been published, consumers will still fail when declaring that dependency.

Do not import a BOM defined in a submodule of the very POM doing the importing; Maven cannot resolve that circularity. When publishing, verify the BOM is generated and published as an independent POM component.

## 9. Step 6: Check Version Conflicts and Dependency Mediation

A dependency can appear along multiple branches with different versions:

```text
application
├── telemetry-client:1.4.0
│   └── telemetry-codec:2.1.0
└── telemetry-exporter:3.0.0
    └── telemetry-codec:1.9.0
```

Maven uses the nearest-definition rule to pick the version closest to the consumer in the dependency tree; if distances are equal, declaration order can decide. An omitted version can be seen in `dependency:tree -Dverbose`. Gradle has its own conflict resolution/constraints mechanism and may pick a higher version or a version forced by a constraint/rule.

Symptoms to check:

- `omitted for conflict with ...` in the Maven dependency tree.
- Versions forced or constrained in Gradle.
- Parent/BOM dependency management overriding the expected version.
- The chosen version exists in one repository yet does not exist in the repository the build is using.
- A transitive dependency requesting a version different from what was published.
- Version ranges or dynamic versions causing the graph to shift across builds.

Do not rush to add a direct dependency just to mask the error. First understand why that version was selected. If consistent version management is needed, update the BOM/parent or apply an appropriate constraint and release a new version.

## 10. Step 7: Check Classifier, Type, and Packaging

GAV alone is often insufficient if a dependency uses a different classifier or type. For example, main coordinates are:

```text
com.acme.platform:telemetry-client:1.4.0
```

yet the producer published only:

```text
telemetry-client-1.4.0-tests.jar
telemetry-client-1.4.0-javadoc.jar
```

Consumers look by default for a JAR artifact without a classifier. They do not treat `tests` or `javadoc` classifiers as the main JAR.

Check that the dependency declaration has:

- `<type>` matching the published artifact.
- `<classifier>` matching the filename.
- Packaging in the POM matching the main artifact.
- Secondary artifacts attached and uploaded with the right layout.
- POM not declaring a classifier/type that the publisher never generated.

If a specific classifier is needed, declare it explicitly:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-client</artifactId>
  <version>1.4.0</version>
  <type>test-jar</type>
  <classifier>tests</classifier>
</dependency>
```

Do not use Javadoc or sources classifiers as runtime dependencies. Those are documentation/source artifacts, not substitutes for the main JAR.

## 11. Step 8: Check Repositories and Metadata Caches

Even when the POM/JAR exist on Central, consumers may fail to resolve because they use another repository, a proxy is out of sync, or a cache stored a not-found result.

### 11.1. Maven

Check:

- Does `settings.xml` have a `mirrorOf=*` mirror pointing to an internal repository manager?
- Is the profile active and does it contain the right repository?
- Does the repository manager proxy allow that `groupId`?
- Did the proxy/cache store a negative lookup or stale metadata?
- Does the URL called by the consumer follow Maven Repository Layout?
- Is the consumer running offline?

Commands:

```bash
# Print detailed dependency tree, including versions omitted due to conflicts
mvn -U dependency:tree -Dverbose

# Inspect only a specific dependency or branch
mvn -U dependency:tree -Dincludes=com.acme.platform:telemetry-codec

# Test resolving a GAV and its transitive dependencies
mvn -U dependency:get \
  -Dartifact=com.acme.platform:telemetry-client:1.4.0 \
  -Dtransitive=true

# View effective POM and repository configuration in the project
mvn help:effective-pom
mvn help:effective-settings
```

`-U` forces Maven to re-check missing releases and updated snapshots. It helps when the cache holds a missing-artifact result, yet it does not fix a broken POM, wrong GAV, or missing component in the repository. If detailed logs are needed, run `-X` in a secure environment and redact tokens/credentials before sharing.

Maven stores its local cache in the user's repository (usually `~/.m2/repository`). Delete only the specific failing GAV folder if you have confirmed local cache corruption; avoid wiping the entire cache unnecessarily.

### 11.2. Gradle

Use these commands:

```bash
# Inspect runtime graph
./gradlew dependencies --configuration runtimeClasspath

# Inspect why a module's version was selected
./gradlew dependencyInsight \
  --dependency telemetry-codec \
  --configuration runtimeClasspath

# Refresh metadata/artifact cache and re-resolve
./gradlew --refresh-dependencies build

# Enable info logging to trace resolution
./gradlew --info build
```

Gradle caches metadata per repository. Once a module's metadata is found in one repository, Gradle fetches that module's artifacts from the same repository; it does not mix a POM from repository A with a JAR from repository B as a combined pool. Therefore, if a repository manager has the POM yet lacks the JAR or holds a stale POM, the build can fail even if another repository has the needed file.

`--refresh-dependencies` forces Gradle to re-verify metadata and artifact caches, yet does not mean re-downloading every file. Gradle checks checksums and re-downloads only when needed. It does not fix bad metadata published on the server. [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html) and [Gradle — Graph Resolution](https://docs.gradle.org/current/userguide/graph_resolution.html).

### 11.3. Gradle Module Metadata and Maven POM

Gradle can read `.module`, POM, or Ivy metadata. If a module publishes both Gradle Module Metadata and a Maven POM, Gradle may use `.module` for finer-grained variants, capabilities, and dependencies. If `.module` metadata references a variant/artifact that no longer exists, Gradle can fail while a Maven consumer reading only the POM succeeds.

When Gradle and Maven yield different results:

1. Check the published POM.
2. Check the published `.module` and marker inside the POM if present.
3. Compare the dependency graph constructed by each tool.
4. Check variants/attributes and classifiers/artifact files selected by Gradle.
5. Check whether the repository manager synced both the POM and `.module` for the same version.

Do not inspect only the JAR; Gradle metadata can drive variant and artifact selection. [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html).

## 12. Fixing Properly at the Producer

Once you confirm the error lies in the published library's POM or dependency metadata:

1. Fix the source POM/build configuration.
2. Inspect the effective POM to verify dependencies appear with intended scope/optional/exclusions.
3. Confirm transitive dependencies are actually published and referenced versions exist.
4. Create a new release version, e.g., `1.4.1`.
5. Build cleanly and generate the JAR, POM, sources/Javadoc, signatures, and checksums per requirements.
6. Open the bundle or staging output to confirm the exact POM being uploaded.
7. Upload the new release via Central Publisher Portal.
8. Wait for validation and publish to succeed.
9. Inspect the public POM of the new version.
10. Resolve from a clean consumer project with an empty cache or fresh repository cache.

Published releases on Maven Central are immutable. You cannot alter POM or JAR contents under the same GAV/version. If `1.4.0` lacks a dependency, release `1.4.1` and instruct consumers to upgrade. If the missing dependency is a separate component that was never published, publish that component with its proper GAV and re-test the consumer.

### 12.1. If the Dependency Was Published Under a Different Version

Suppose `telemetry-client:1.4.0`'s POM requires `telemetry-codec:2.1.0`, yet the producer only published `2.0.1`. There are two paths:

- If `2.1.0` was the intended version and its source is ready, publish `telemetry-codec:2.1.0`.
- If the POM referenced the wrong version, fix the source and release `telemetry-client:1.4.1` pointing to the actual published version.

Do not fabricate files or rename a `2.0.1` JAR to `2.1.0`. GAVs must accurately reflect the artifact's content and API.

## 13. Worked Example: JAR Present, POM Missing Dependency

**Symptom:** consumer adds:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>telemetry-client</artifactId>
  <version>1.4.0</version>
</dependency>
```

Maven downloads `telemetry-client-1.4.0.jar`, yet the application fails to compile due to missing `TelemetryCodec`.

### Investigation

1. Run `mvn -U dependency:tree -Dverbose`.
2. Identify that `telemetry-codec` does not appear in the dependency tree.
3. Open the public POM `telemetry-client-1.4.0.pom`.
4. Compare with the producer's source/effective POM.
5. Discover `telemetry-codec` is present only inside `<dependencyManagement>`, not inside `<dependencies>`.

### Resolution

Fix the producer POM:

```xml
<dependencies>
  <dependency>
    <groupId>com.acme.platform</groupId>
    <artifactId>telemetry-codec</artifactId>
    <version>2.1.0</version>
  </dependency>
</dependencies>
```

Then release `telemetry-client:1.4.1`. The consumer switches to the new version and re-checks:

```bash
mvn -U dependency:tree \
  -Dincludes=com.acme.platform:telemetry-client,com.acme.platform:telemetry-codec
```

Expected result: the dependency tree displays `telemetry-client:1.4.1` and the `telemetry-codec:2.1.0` branch; both GAVs resolve from the repository the consumer uses.

## 14. Practice Exercise: Tracing a Missing Transitive Dependency

**Context:** Team Acme publishes:

```text
com.acme.platform:telemetry-client:1.4.0
com.acme.platform:telemetry-codec:2.1.0
com.acme.platform:telemetry-json:3.0.0
```

A consumer declares `telemetry-client:1.4.0`. The main JAR downloads successfully, yet Maven reports `telemetry-codec:2.1.0` cannot be found.

### Part A — Checking Central

1. Check the POM/JAR of `telemetry-client:1.4.0`.
2. Check the POM/JAR of `telemetry-codec:2.1.0`.
3. Record which files exist/are missing and the HTTP responses.
4. Read the dependency list in the client's POM.
5. Determine whether the dependency is declared under `<dependencies>` or only under `<dependencyManagement>`.

### Part B — Checking Semantics

1. Run Maven dependency tree with `-Dverbose`.
2. Check the scope of `telemetry-codec`.
3. Check for `optional=true`.
4. Check exclusions on each dependency path.
5. Check parent POMs and BOMs.
6. Check version conflicts and classifiers.

### Part C — Checking Repositories and Caches

1. Inspect effective Maven settings and mirrors.
2. Check whether the repository manager proxies the right namespace.
3. Run `mvn -U dependency:get` for the client GAV with transitive enabled.
4. Run Gradle `dependencyInsight` if the consumer uses Gradle.
5. Run `--refresh-dependencies` and compare results.
6. Record the actual repository URL and metadata/artifact errors.

### Part D — Fixing and Releasing

1. Fix the producer POM so the dependency is declared properly.
2. Confirm the dependency version already exists on Central.
3. Create a new client version `1.4.1`.
4. Build cleanly and inspect the POM inside the bundle.
5. Publish and wait for validation.
6. Resolve from a clean consumer project.
7. Confirm the full dependency tree and passing runtime tests.

### Assessment Questions

1. Why does downloading the main JAR not prove the dependency graph is complete?
2. What role does the POM play in Maven dependency resolution?
3. Why does a dependency in `dependencyManagement` not propagate automatically to consumers?
4. How do `provided` and `test` scopes affect transitivity?
5. What does `optional=true` mean to consumers?
6. Is an exclusion applied project-wide or on a single dependency path?
7. Why can an unresolvable parent POM or BOM cause a consumer to fail?
8. What types of errors does `dependency:tree -Dverbose` help uncover?
9. Why might Gradle not fetch a JAR from another repository if metadata already came from the first repository?
10. Does `--refresh-dependencies` fix an already published broken POM?
11. If the referenced dependency version does not exist, should you publish the component at that version or re-release the library with the right referenced version?
12. Why must the main library's version be bumped when fixing a published POM?

**Suggested Answers:**

| Question | Answer |
| --- | --- |
| 1 | The JAR holds only binaries; POM/module metadata describes dependencies to resolve. |
| 2 | The POM provides GAV, parent, dependencies, scope, optionality, exclusions, and dependency management. |
| 3 | `dependencyManagement` manages versions/metadata; it does not add dependencies to the graph. |
| 4 | `provided` and `test` do not propagate like standard compile/runtime dependencies. |
| 5 | The dependency serves only an optional feature and is not automatically propagated to consumers. |
| 6 | On the dependency path where the exclusion is declared; another branch can still bring the component into the graph. |
| 7 | Consumers need to resolve parent/BOM metadata to read the effective model or version management. |
| 8 | Version conflicts, omitted dependencies, which branch introduces a dependency, and the selected scope. |
| 9 | Gradle binds module metadata to the repository that provided it and fetches the module's artifacts from that same repository. |
| 10 | No. It only refreshes caches; bad metadata on the server remains broken. |
| 11 | Publish the component with the right GAV if that version was intended; if metadata referenced the wrong version, fix and release a new version of the library. |
| 12 | Published releases are immutable; a new POM must be attached to a new GAV/version. |

## 15. Checklist Before Concluding the Error Is Fixed

**Producer metadata**

- [ ] Published POM exists and is valid XML.
- [ ] GAV in POM matches artifact GAV.
- [ ] Dependencies that must propagate to consumers are inside `<dependencies>`.
- [ ] Scopes and optionality match compile/runtime behavior.
- [ ] Exclusions do not mistakenly exclude dependencies.
- [ ] Parent POM and BOM are resolvable.
- [ ] Dependency versions, types, and classifiers are all right.
- [ ] Gradle `.module` and Maven POM are consistent if both are published.

**Repository and consumer**

- [ ] POM/JAR of every missing GAV were checked directly.
- [ ] Consumer uses the right repository/mirror.
- [ ] Repository manager proxy does not mistakenly block the namespace.
- [ ] Maven/Gradle are not unexpectedly running offline.
- [ ] Caches were refreshed after fixing repository/metadata.
- [ ] Dependency tree/insight shows the right version and path.

**Release and verification**

- [ ] Public GAVs were not altered.
- [ ] New version was built cleanly and published with complete POM/JAR/sidecars.
- [ ] Portal validation passed and deployment is `PUBLISHED`.
- [ ] Public POM of the new version has accurate dependencies.
- [ ] Clean consumer project resolves the entire graph.
- [ ] Compile/test/runtime smoke tests all pass.

## 16. Official References

- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/): required POM, GAV, and recommendation to declare dependencies accurately so consumers resolve transitive dependencies.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes, transitivity, dependency management, and version mediation.
- [Apache Maven — Optional Dependencies and Exclusions](https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html): optional dependencies and per-path exclusions.
- [Apache Maven — Dependency Plugin: tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspecting dependency graphs and version conflicts.
- [Apache Maven — Dependency Plugin: get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html): testing resolution of a GAV from a repository.
- [Gradle — Dependency Resolution](https://docs.gradle.org/current/userguide/dependency_resolution.html): graph resolution and artifact resolution.
- [Gradle — Graph Resolution](https://docs.gradle.org/current/userguide/graph_resolution.html): metadata retrieval, repository selection, and dependency graphs.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): metadata cache, repository-specific cache, and `--refresh-dependencies`.
- [Gradle — Supported Metadata Formats](https://docs.gradle.org/current/userguide/supported_metadata_formats.html): POM, Gradle Module Metadata, and metadata's role in transitive dependencies.

GAVs, namespaces, and versions in this lesson are examples. In real operations, use the publicly published POM and consumer resolution logs as evidence; do not assume dependencies were released merely from seeing the main JAR in the repository.
