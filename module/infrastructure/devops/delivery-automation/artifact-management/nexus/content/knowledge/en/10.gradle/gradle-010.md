# Verifying a Published Library from an Independent Consumer Project

## Lesson Objectives

A Gradle pipeline reporting `BUILD SUCCESSFUL`, or Sonatype Nexus Repository showing a JAR in **Browse**, does not yet prove that **another project** can actually consume that library. The publication might lack a POM, carry wrong coordinates, omit Gradle Module Metadata, drop transitive dependencies, exist only in the author's local cache, or be unreadable using consumer read credentials.

In the **Gradle** chapter of the Sonatype Nexus Repository operations module, this lesson builds an **independent consumer** test: the library is built and published with Gradle to a Nexus Maven hosted repo; a completely separate Gradle project fetches that exact published version through a Maven group, compiles, executes real functionality, and verifies the dependency graph, metadata, checksums, permissions, and repeatability in CI.

After completing this lesson, you will be able to:

- Identify **release identity** via `groupId:artifactId:version` and the URLs for JAR, POM, and `.module`.
- Create a Gradle consumer **without** `project(...)`, `includeBuild(...)`, `mavenLocal()`, local JAR files, or a warm developer cache.
- Configure read-only repositories in `settings.gradle(.kts)` using least-privilege accounts/tokens.
- Verify a library through **compile + run + dependency graph**, including `api` and transitive dependencies.
- Distinguish "publish succeeded," "artifact exists," "consumer resolves," "runs correctly," and "re-deployable with identical bytes."
- Design CI smoke tests and diagnose `401/403/404`, metadata, variant, bytecode, and caching errors.

> **Scope:** Nexus Repository 3.x providing Maven hosted/proxy/group repositories; modern Gradle with `java-library`, `maven-publish`, and `application`. Coordinates, hostnames, and versions below are illustrative and should be replaced with enterprise values. The goal is **independent verification**, not rewriting every project's publishing setup.

## 1. Why Verify from an Independent Project?

A multi-module build can pass under shortcuts unavailable to external consumers:

- Gradle resolves `project(":billing-sdk")` directly from source/compiled classes, bypassing Nexus altogether.
- Developers enable `mavenLocal()`, loading artifacts from `publishToMavenLocal` even when Nexus lacks the release.
- Runners reuse warm `~/.gradle/caches`, masking permission, metadata, or upstream proxy failures.
- CI publishes a JAR without a POM/dependencies, letting downstream projects partially compile before failing at runtime.
- A consumer accidentally holds admin rights, succeeding where production read accounts lack permission.
- The same version gets silently overwritten, leaving consumers running different bytes than what passed testing.

Therefore, separate acceptance into five distinct layers:

| Layer | What Must Be Proven | Appropriate Verification |
|---|---|---|
| **Packaging** | Gradle builds the JAR and publication metadata | Build/test and `generatePomFileFor...`/`publish...` tasks |
| **Storage** | Nexus hosted actually stores the right version and files | Browse/API and HTTP GET on hosted |
| **Distribution** | Consumers read via the live group endpoint using read-only service accounts | Resolution on an isolated runner/cache |
| **Compatibility** | Public API, transitive deps, and variants work | Consumer `compileJava`, `run`, and graph inspection |
| **Integrity & Reproducibility** | Downloaded bytes match approved bits and never drift on reuse | SHA-256, Gradle verification, version/metadata checks, and CI repeats |

Only after every layer passes under **consumer-equivalent config and permissions** should a library be declared ready for consumption.

## 2. Publish → Consume Flow Through Nexus

Suppose the company has a Java library **billing-sdk** owned by the Payments team and an application **invoice-consumer** owned by another team.

~~~mermaid
flowchart LR
    subgraph Producer["Project A: billing-sdk"]
      Code["Source + build.gradle.kts"]
      Test["Gradle test / jar"]
      Pub["maven-publish"]
      Code --> Test --> Pub
    end
    subgraph Nexus["Sonatype Nexus Repository"]
      Host["maven-releases (hosted)"]
      Group["maven-public (read group)"]
      Proxy["maven-central-proxy"]
      Host --> Group
      Proxy --> Group
    end
    subgraph Consumer["Project B: invoice-consumer"]
      Settings["settings.gradle.kts: Nexus URL"]
      Resolve["Gradle resolve dependency"]
      Run["compile / run / verify"]
      Settings --> Resolve --> Run
    end
    Pub -->|"Write credentials, publish version 1.4.0"| Host
    Group -->|"Read-only credentials"| Resolve
    Proxy --> External["Maven Central upstream"]
~~~

**Note:** the arrow from proxy to upstream represents fetching external packages—not the consumer hitting the Internet directly. `maven-public` must include `maven-releases` as well as sources for transitive dependencies. Never assume a group contains every required repository; Nexus administrators control group members and ordering.

### Integration Contract

| Attribute | Example Value |
|---|---|
| Library coordinates | `com.acme.billing:billing-sdk:1.4.0` |
| Producer source | Git repository A: `billing-sdk` |
| Publish destination | `https://nexus.example.org/repository/maven-releases/` |
| Consumer read endpoint | `https://nexus.example.org/repository/maven-public/` |
| Expected main artifact | `billing-sdk-1.4.0.jar` |
| Expected descriptors | `billing-sdk-1.4.0.pom`, usually `billing-sdk-1.4.0.module` |
| Required transitive API dependency | `org.apache.commons:commons-lang3:3.17.0` |
| Consumer output | Prints `CONSUMER_OK INV-1042/VND` |
| CI identities | Producer holds hosted publish rights; consumer holds group read-only rights |
| Release policy | No overwriting `1.4.0`; record SHA-256 and release commit |

The example library **does not need to exist** at the placeholder hostname; learners should substitute real values from their active Nexus environment.

## 3. Illustrative Publication in the Library Project

This section outlines producer details for context, though **primary acceptance testing happens in Project B**. If your organization already published a library, skip creating the library and rely on the release owner's coordinates and evidence.

### 3.1. Producer Java Library and Published Metadata

Assumed layout:

~~~text
billing-sdk/                       # Git repository A
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew / gradlew.bat
└── src/main/java/com/acme/billing/BillingFormatter.java
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "billing-sdk"
~~~

`build.gradle.kts`:

~~~kotlin
plugins {
    `java-library`
    `maven-publish`
}

group = "com.acme.billing"
version = "1.4.0"

dependencies {
    // Pair appears in BillingFormatter's public method signature.
    api("org.apache.commons:commons-lang3:3.17.0")
}

publishing {
    publications {
        create<MavenPublication>("mavenJava") {
            from(components["java"])
        }
    }
    repositories {
        maven {
            name = "nexusReleases"
            url = uri("https://nexus.example.org/repository/maven-releases/")
            credentials {
                username = providers.gradleProperty("nexusPublishUser").orNull
                password = providers.gradleProperty("nexusPublishPassword").orNull
            }
        }
    }
}
~~~

Example producer Java class:

~~~java
package com.acme.billing;

import org.apache.commons.lang3.tuple.Pair;

public final class BillingFormatter {
    private BillingFormatter() {}

    public static Pair<String, String> invoice(String code, String currency) {
        return Pair.of(code, currency);
    }
}
~~~

Choosing `api(...)` here is **intentional**: `Pair` appears in the public method signature, so consumers require `commons-lang3` on **`compileClasspath`**. If the producer mistakenly declared `implementation` for a dependency exposed in the public API, the published library could cause consumer compilation errors. For ordinary internal dependencies, prefer `implementation`.

In practice, producers also configure Java toolchains, tests, release rules, and security checks. This example focuses on publication and consumer contracts rather than a complete release pipeline.

### 3.2. Publishing to Hosted and Recording Evidence

Before running, confirm `maven-releases` is **Maven 2 hosted**, accepts releases, and allows publishing from the service account. Nexus Maven groups serve reads; **never upload to a group** for standard Maven hosted workflows.

In a protected release job:

~~~bash
# ORG_GRADLE_PROJECT_* variables injected by the CI secret store:
# ORG_GRADLE_PROJECT_nexusPublishUser
# ORG_GRADLE_PROJECT_nexusPublishPassword

./gradlew --no-daemon clean build publish
~~~

These commands are described **for reference, not run** during lesson authoring. `publish` belongs to `maven-publish`; with publication `mavenJava` and repository `nexusReleases`, Gradle creates the corresponding publish task. Check logs to confirm **upload went to the hosted URL**, not `publishToMavenLocal`.

Handover metadata from Producer A to Consumer B:

1. Exact coordinates `com.acme.billing:billing-sdk:1.4.0`.
2. Consumer **read** URL (Maven group), not just the upload URL.
3. Release commit/tag, Gradle/JDK versions, publish timestamp, and job ID.
4. SHA-256 of the JAR, plus POM and Gradle Module Metadata (`.module`) if published.
5. Minimum Java version, public API under test, transitive dependencies, and access scopes.
6. Retention/immutability policies guaranteeing CI can re-download the exact version later.

## 4. Inspecting Artifacts in Nexus Before Creating the Consumer

### 4.1. Deriving URLs from GAV

Maven layout converts dots in groupId to `/` slashes:

~~~text
com.acme.billing
  → com/acme/billing

Repository base:
https://nexus.example.org/repository/maven-public/

Expected paths:
com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.pom
com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar
com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.module
~~~

Combine the base URL with each path for HTTP GET checks. Standard Gradle publications from a Java component normally emit `.module` **alongside the POM**, though it may be absent if disabled, unsupported by legacy tooling, or missing due to a failed upload—**never assume every Maven artifact must have `.module`**. See below for how Gradle uses module metadata.

### 4.2. Checking POM, JAR, and Gradle Module Metadata

Open **Browse** in Nexus on `maven-releases` to inspect paths, or test downloads through the group using a read-only account. Secret-free example:

~~~bash
BASE="https://nexus.example.org/repository/maven-public"
GAV_PATH="com/acme/billing/billing-sdk/1.4.0"

# If the endpoint allows public read, test without credentials.
curl -fsS -o billing-sdk-1.4.0.pom \
  "$BASE/$GAV_PATH/billing-sdk-1.4.0.pom"

curl -fsS -o billing-sdk-1.4.0.jar \
  "$BASE/$GAV_PATH/billing-sdk-1.4.0.jar"

# .module may be absent if not emitted by the publication.
curl -fsS -o billing-sdk-1.4.0.module \
  "$BASE/$GAV_PATH/billing-sdk-1.4.0.module"
~~~

**If Nexus is private:** do not run verbatim without credentials. Use a **read-only** account via tools reading tokens from a secret store, keeping passwords out of shell history, URLs, and logs. Never embed tokens in examples or repositories. Files pulled with `curl` are solely for inspection; the Gradle consumer below must resolve directly from the live endpoint rather than consuming pre-downloaded local files.

In the POM, verify `groupId`, `artifactId`, `version`, and dependencies:

~~~xml
<!-- Illustrative POM excerpt, not full XML content -->
<groupId>com.acme.billing</groupId>
<artifactId>billing-sdk</artifactId>
<version>1.4.0</version>
<dependencies>
  <dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
    <scope>compile</scope>
  </dependency>
</dependencies>
~~~

Because the library uses `java-library` and `api`, the generated POM puts the API dependency in Maven `compile` scope; `implementation` dependencies usually publish under `runtime` scope. Details can change with version mapping, BOMs, custom POM blocks, and publication settings—**always read the actual POM** instead of assuming it matches examples.

`billing-sdk-1.4.0.module` is **Gradle Module Metadata**, typically describing `apiElements` and `runtimeElements` variants and per-variant dependencies. Gradle uses it to pick classpaths more accurately than POMs alone. `.module` **does not replace** the POM; both normally coexist so Gradle and Maven consumers work cleanly.

### 4.3. Do Not Conclude from Browse Alone

| Observation | What It Proves | What Remains Unproven |
|---|---|---|
| Nexus Browse lists the JAR | Asset is stored in that repository | Whether consumers have group read rights and can run it |
| GET POM returns 200 | POM is reachable at tested endpoint | Whether transitive dependencies and JAR contents are valid |
| GET JAR returns 200 | Binary served over tested endpoint | Whether bytecode/JDK/public API are compatible |
| GET `.module` returns 200 | Gradle Module Metadata exists | Whether variants accurately serve all consumer targets |
| Project A `build` passes | Library compiles/tests in producer | Whether POM/metadata/publish/independent consumers work |
| CI A `publish` passes | Client reported upload success | Whether Nexus group includes it and read-only consumers have access |

Proceed to **independent Project B**.

## 5. Creating a Completely Separate Consumer Project

### 5.1. Eliminating "Shortcuts" That Skew Results

Place the consumer in **a separate Git repository or directory outside the producer's multi-project or composite build**:

~~~text
workspace/
├── billing-sdk/               # Producer A source
└── invoice-consumer/          # Consumer B source, independent build
    ├── settings.gradle.kts
    ├── build.gradle.kts
    ├── gradlew / gradlew.bat
    ├── gradle/wrapper/...
    └── src/main/java/com/acme/consumer/Main.java
~~~

The consumer must **never** use:

- `implementation(project(":billing-sdk"))` (resolves within the same build).
- `includeBuild("../billing-sdk")` or dependency substitutions pointing to producer source.
- `mavenLocal()`, `flatDir`, `files("../billing-sdk/build/libs/...")`, or classpath entries pointing to freshly built JARs.
- The producer's Maven/Gradle cache or a shared global cache already holding the artifact.
- Publish or administrator credentials when read-only access suffices.

If a real application uses composite builds or `buildSrc`, create a dedicated **standalone test consumer** specifically to verify published artifacts rather than altering production architecture just to run tests.

### 5.2. settings.gradle.kts: Permitting Only Approved Sources

~~~kotlin
pluginManagement {
    // Gradle's built-in "application" plugin needs no external plugin repository.
    // Real projects using third-party plugins should configure a Nexus
    // Maven group for plugin markers and implementations.
    repositories {
        maven {
            url = uri("https://nexus.example.org/repository/gradle-plugins/")
        }
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)

    repositories {
        maven {
            name = "nexusReadOnly"
            url = uri("https://nexus.example.org/repository/maven-public/")
            credentials {
                username = providers.gradleProperty("nexusReadUser").orNull
                password = providers.gradleProperty("nexusReadPassword").orNull
            }
        }
    }
}

rootProject.name = "invoice-consumer"
~~~

Two points to verify:

1. `maven-public` is a Maven **group** containing `maven-releases` and the proxy serving `commons-lang3`. Resolving one internal JAR may pull multiple external packages.
2. If Nexus permits anonymous reads, **remove the `credentials` block** entirely; if auth is required, inject values from Gradle properties or the CI secret store. Using `.orNull` merely demonstrates property reading—it does not make a server accept empty credentials.

`RepositoriesMode.FAIL_ON_PROJECT_REPOS` stops subprojects and plugins from adding **project dependency repositories**; it **does not replace** controls over `pluginManagement`, `buildscript.repositories`, init scripts, Gradle Wrapper distribution URLs, or network egress. Production governance must cover those paths as well.

If the consumer uses no external plugins, omit `pluginManagement` entirely in simple test consumers. When present, it must sit at the top of settings per Gradle rules.

### 5.3. build.gradle.kts: Using Published Coordinates

~~~kotlin
plugins {
    application
}

dependencies {
    implementation("com.acme.billing:billing-sdk:1.4.0")
}

application {
    mainClass.set("com.acme.consumer.Main")
}
~~~

Do not declare `repositories { ... }` here—settings centralizes it. And **do not add `org.apache.commons:commons-lang3` directly**: this test specifically verifies that `commons-lang3` flows transitively through **library metadata** (published as `api` by the producer).

### 5.4. Java Consumer Actually Calling the Published API

Create `src/main/java/com/acme/consumer/Main.java`:

~~~java
package com.acme.consumer;

import com.acme.billing.BillingFormatter;
import org.apache.commons.lang3.tuple.Pair;

public final class Main {
    public static void main(String[] args) {
        Pair<String, String> result =
                BillingFormatter.invoice("INV-1042", "VND");

        if (!"INV-1042".equals(result.getLeft())
                || !"VND".equals(result.getRight())) {
            throw new IllegalStateException("Unexpected library result");
        }

        System.out.println("CONSUMER_OK "
                + result.getLeft() + "/" + result.getRight());
    }
}
~~~

If Project B compiles **without declaring `commons-lang3` directly**, the API dependency propagated properly through Gradle-resolved metadata (placing `Pair` on the compile classpath). If execution succeeds and prints:

~~~text
CONSUMER_OK INV-1042/VND
~~~

you have confirmed public API linkage and runtime dependencies for the published library—though not yet full backward compatibility, integrity across all targets, or production readiness.

### 5.5. Equivalent Groovy DSL Version

If the consumer uses Groovy, put in `settings.gradle`:

~~~groovy
dependencyResolutionManagement {
    repositoriesMode = RepositoriesMode.FAIL_ON_PROJECT_REPOS
    repositories {
        maven {
            name = 'nexusReadOnly'
            url = uri('https://nexus.example.org/repository/maven-public/')
            credentials {
                username = providers.gradleProperty('nexusReadUser').orNull
                password = providers.gradleProperty('nexusReadPassword').orNull
            }
        }
    }
}

rootProject.name = 'invoice-consumer'
~~~

And `build.gradle`:

~~~groovy
plugins {
    id 'application'
}

dependencies {
    implementation 'com.acme.billing:billing-sdk:1.4.0'
}

application {
    mainClass = 'com.acme.consumer.Main'
}
~~~

Pick **one DSL** and stick to it. Never keep both `settings.gradle` and `settings.gradle.kts` expecting Gradle to merge them.

## 6. Running the Consumer in an Isolated Environment and Identity

### 6.1. Preparing the Gradle Wrapper

Assume the consumer tracks a Gradle Wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, `gradle-wrapper.properties`) in Git. For a fresh project, generate the Wrapper using an approved Gradle distribution rather than copying wrapper JARs from unverified locations.

**Note:** the Wrapper's `distributionUrl` fetches the **Gradle distribution** through its own mechanism and **bypasses** `dependencyResolutionManagement`. In restricted networks, provide an approved distribution or internal mirror. A Wrapper download failure **is not** a Nexus Maven repository failure.

### 6.2. Supplying Read Permissions via CI

Example environment variables **injected by the CI secret store**, never committed to scripts or Git:

~~~text
ORG_GRADLE_PROJECT_nexusReadUser       = (CI read-only username)
ORG_GRADLE_PROJECT_nexusReadPassword   = (CI read-only token)
~~~

Gradle turns `ORG_GRADLE_PROJECT_...` into project properties. On developer machines, `~/.gradle/gradle.properties` works similarly if file permissions are restricted and **uncommitted**. Never run `--info`/`--debug` to dump entire environments or credentialed URLs; sanitize logs before sharing.

Identity flow:

~~~mermaid
sequenceDiagram
    participant CI as Consumer CI
    participant Gradle as Gradle consumer
    participant Nexus as Nexus Maven group
    participant Hosted as Nexus Maven hosted
    participant Proxy as Nexus Maven proxy
    CI->>Gradle: Run Wrapper + read-only credentials
    Gradle->>Nexus: Resolve billing-sdk:1.4.0
    Nexus->>Hosted: Locate internal POM/JAR/.module
    Hosted-->>Gradle: Metadata + binary via group
    Gradle->>Nexus: Resolve commons-lang3:3.17.0
    Nexus->>Proxy: Locate upstream/cached dependency
    Proxy-->>Gradle: POM/JAR via group
    Gradle->>Gradle: compileJava / run
    Gradle-->>CI: CONSUMER_OK or failure
~~~

This diagram illustrates logical responsibilities; real requests may be served from caches at different hops.

### 6.3. Running with an Isolated Gradle Cache

A reliable test runs on a dedicated runner or with a fresh `GRADLE_USER_HOME` sharing no cache with the producer:

~~~bash
# Unix shell example, executed inside the invoice-consumer directory.
# In CI, use a runner-managed temporary cache directory.
export GRADLE_USER_HOME="$(mktemp -d)"

./gradlew --no-daemon --version
./gradlew --no-daemon clean run
~~~

On Windows, use `gradlew.bat` and Windows environment variables, or run inside an isolated Windows runner. On air-gapped runners that cannot reach public Wrapper URLs, pre-stage a verified Wrapper distribution per policy—never work around it by dropping the producer's JAR into the consumer classpath.

**Core PASS criterion:** from the independent consumer, the build resolves `billing-sdk:1.4.0` from Nexus with read-only permissions, compiles against the API, and outputs `CONSUMER_OK INV-1042/VND`. Running `./gradlew dependencies` without compiling and executing leaves runtime unverified.

## 7. Inspecting the Dependency Graph, Metadata, and Variants

### 7.1. Checking Selected Compile and Runtime Dependencies

In the consumer:

~~~bash
./gradlew --no-daemon dependencies --configuration compileClasspath
./gradlew --no-daemon dependencies --configuration runtimeClasspath

./gradlew --no-daemon dependencyInsight \
  --configuration compileClasspath \
  --dependency billing-sdk

./gradlew --no-daemon dependencyInsight \
  --configuration compileClasspath \
  --dependency commons-lang3
~~~

What to record:

- Gradle resolves exact `com.acme.billing:billing-sdk:1.4.0` with no conflict-resolution bump to another version.
- `commons-lang3:3.17.0` appears on both `compileClasspath` and `runtimeClasspath` as promised by the producer's `api` declaration, unless the consumer applies constraints/platforms selecting another version—if it differs, document why.
- Logs/provenance show metadata fetched from the Nexus group endpoint, not `mavenLocal` or a local file path.
- Zero missing dependencies, variant mismatches, or classpath errors.

Gradle's conflict resolution may upgrade a transitive dependency to a higher version. Thus expecting `3.17.0` assumes no conflicting constraints exist; always record the **selected version** and resolution reason rather than treating every version bump as a failure.

### 7.2. Differences Between POM and .module

| Aspect | Maven POM | Gradle Module Metadata |
|---|---|---|
| Coordinates | Has `groupId`, `artifactId`, `version` | Has component identity |
| Dependencies | Maven scopes (`compile`, `runtime`) | Per-variant dependencies |
| Variant attributes | Limited | Supports attributes, capabilities, rich constraints |
| Consumers | Maven and many tools | Gradle and format-aware consumers |
| Acceptance benefit | Validates baseline Maven compatibility | Catches anomalies in Gradle variant selection |

With standard `maven-publish` publications, Gradle emits `.module` alongside the POM. The POM carries a marker indicating Gradle Module Metadata exists, and Gradle consumers generally prefer `.module` when present. With POM-only artifacts, Gradle falls back to deriving variants from Maven metadata, though Gradle-specific features cannot be conveyed completely.

When the same GAV serves both Maven and Gradle consumers, test **at least one client from each ecosystem** if cross-ecosystem compatibility is required. This lesson focuses on an independent Gradle consumer.

### 7.3. Verifying API vs. Implementation

Suppose the producer mistakenly switches to:

~~~kotlin
dependencies {
    // Wrong for this example while Pair remains in the public method signature:
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

In the consumer project, `Pair` disappears from `compileClasspath` (since implementation dependencies are not exported as API), causing `compileJava` to fail with a missing type error. That is a **public API / publication design bug**, not a Nexus bug—POM/`.module` faithfully reflected what the producer declared.

Conversely, dependencies used solely internally should stay in `implementation` to avoid leaking into consumer APIs. Independent consumer testing verifies the two-sided contract in ways producer-only builds cannot.

### 7.4. Binary and JDK Compatibility

If the producer compiles bytecode targeting a newer JDK than the consumer's runtime, the consumer hits `UnsupportedClassVersionError`; if Gradle Java variant attributes mismatch, resolution fails with **No matching variant** before execution.

Acceptance records must capture: **producer JDK target/toolchain, consumer Gradle/JDK versions, and target runtime environment**. Never test only on the producer's machine. If a library claims Java 17 support, test a consumer running real Java 17 rather than building everything on Java 21 and assuming backward compatibility.

## 8. Verifying Integrity and Repeatability

### 8.1. Releases Must Have Stable Identities

Version `1.4.0` is truly stable only when the repository **forbids arbitrary overwrites**. Maven SNAPSHOTs mutate over time via timestamped builds—useful for integration, unsuitable as immutable production evidence.

Release records should capture:

- GAV, corresponding JAR/POM/`.module`, and binary SHA-256.
- Commit/tag, build ID, approver, and test/scan status.
- Target hosted repository storing the original and the group used by consumers.
- Retention/backup schedules ensuring the artifact stays available for rollbacks.

If a repeat consumer run one month later downloads the **same version** with a different SHA-256, treat it as an incident (overwrite, corruption, source shift, or rogue publication), never as normal.

### 8.2. Gradle Dependency Verification

Gradle supports `gradle/verification-metadata.xml` to verify SHA-256 checksums and/or signatures on artifacts, POMs, and `.module` files. Once a consumer has verified trusted sources, you can generate a baseline:

~~~bash
# Run in the consumer project after verifying artifact provenance.
./gradlew --write-verification-metadata sha256 help
~~~

**Warning:** auto-generating checksums records **whatever bytes the server returned at that moment**. If a package was already tampered with, bootstrapping trusts the compromised checksum. Always **review** the generated file, cross-check hashes against trusted release records/independent channels, and commit it to Git—never treat blind generation as a security seal.

Under strict verification, substituting different artifact/metadata bytes fails the build, catching silent mutations. For SNAPSHOTs or changing modules, hashes shift across publishes and require tailored policies; never fix a verification failure by disabling verification across CI.

### 8.3. Caching and Misleading Tests

| Test | Proves Nexus Read Path Works? | Note |
|---|---|---|
| Producer builds with `project(...)` | **No** | Shortcuts directly to source |
| Consumer uses `mavenLocal()` | **Uncertain** | May read local artifacts |
| Consumer has warm Gradle cache | **Uncertain** | May skip calling Nexus |
| `--offline run` passes | **No** | Reads cached packages only |
| Fresh consumer, isolated cache, via group with read-only account | **Strong evidence** | Still correlate access logs/egress and checksums |
| `--refresh-dependencies` | Helps re-verify cache only | Does not match a clean runner's full binary fetch |
| GET JAR returns 200 yet consumer compile fails | **Insufficient** | Metadata, JDK, or API may still be broken |

CI should run at least one **cache-isolated clean runner** verification job for library releases. Routine dev jobs can keep caches for speed, while independent verification runs on a policy-defined cadence or release gate.

## 9. Acceptance Criteria and Evidence Table

A concise acceptance record can look like:

| Criterion | Expected Evidence | PASS When |
|---|---|---|
| Coordinates & hosted | GAV + release URL + Nexus Browse | Expected version JAR/POM present |
| Group read path | Nexus group membership + HTTP response | Consumer downloads via group using read-only creds |
| Independent consumer | Separate Git repo/path and B's settings | No source refs, local JARs, `mavenLocal`, or build substitutions |
| Clean cache | Dedicated runner / `GRADLE_USER_HOME` | Independent of producer cache |
| Build API | `compileJava` | Compiles against `BillingFormatter` |
| Transitive API | `compileClasspath` + `dependencyInsight` | Commons Lang present in expected scope |
| Runtime | `./gradlew run` | Prints exact `CONSUMER_OK INV-1042/VND` |
| Metadata | POM/`.module`, selected variants if any | Accurate dependencies and variants |
| Integrity | SHA-256 + metadata verification | Hash matches approved release |
| Security | Nexus roles and CI secret scope | No publish/admin credentials required |
| Repeatability | Re-run same GAV on another runner | Identical behavior/contents, zero overwrites |
| Recoverability | Retention/backup owner | Release remains servable throughout rollback window |

**Note:** passing on modern Gradle does not automatically verify Maven consumers, Android, Kotlin Multiplatform, Java modules, or every target JDK. Expand the test matrix to cover every platform the library promises to support.

### Sample Verification Log

~~~text
Consumer project: invoice-consumer (Git repo B)
Tested artifact: com.acme.billing:billing-sdk:1.4.0
Read endpoint: https://nexus.example.org/repository/maven-public/
Authentication: read-only CI service account
Gradle/JDK: <fill in actual versions used>
Cache isolation: isolated GRADLE_USER_HOME
Hosted browse: PASS
POM/JAR: PASS
.module: PASS or reason omitted
compileClasspath: billing-sdk + commons-lang3 (selected version)
compileJava: PASS
run: CONSUMER_OK INV-1042/VND
SHA-256: <fill in actual hash from approved source>
CI job / commit: <fill in>
Result: PASS or FAIL with specific error
~~~

Never fabricate hashes or version numbers for production evidence: every field must come from an actual run.

## 10. CI Verification Workflow Upon Library Release

Instead of embedding consumer tests inside the producer's source with `project(...)`, add a **post-publish** stage or standalone pipeline triggered with the published coordinates.

~~~mermaid
flowchart TD
    Commit["Commit/tag Producer A"] --> Build["Gradle build + test"]
    Build --> Gate{"Test/scan/release gate passed?"}
    Gate -->|No| Stop["Abort release publish"]
    Gate -->|Yes| Publish["Gradle maven-publish -> Nexus hosted"]
    Publish --> Record["Record version, SHA-256, commit, and POM/.module"]
    Record --> Consumer["Run repo B on isolated runner/cache"]
    Consumer --> Resolve["Resolve via Nexus group, read-only token"]
    Resolve --> Compile["compileJava + dependencyInsight + run"]
    Compile --> Result{"Behavior, transitives, hash OK?"}
    Result -->|Yes| Approved["Mark release ready for consumption"]
    Result -->|No| Incident["Block announcement; investigate publication/metadata/Nexus"]
~~~

**Division of responsibilities:**

- **Producer owner:** public API, versioning, ABI/JDK targets, publication metadata, source code, and unit tests.
- **Platform/Nexus owner:** hosted/proxy/group setup, routing, TLS, RBAC, caching, retention, and storage operations.
- **CI/Release owner:** publish gating, secrets, isolated consumer runs, and archiving verification reports.
- **Consumer owner:** validating version/JDK/behavioral compatibility in their application rather than relying solely on producer tests.

### Separating Permissions and Risks of Staging Artifacts

If company policy forbids uploading releases until all gates pass, verify inside a **hosted staging/candidate** repository before promoting to release. Promotion/copying/re-uploading must be supported for the format and guarantee **identical bytes**, metadata, and provenance—never "rebuild a fresh copy" after testing and call it verified. Promotion mechanics depend on your Nexus edition and workflow.

Once an immutable release has been published and cannot be overwritten, if the consumer test fails, **halt release announcements**, fix the root cause, and publish a patched new version. Never edit JAR/POM files inside the blob store or delete random files on the Nexus host.

## 11. Troubleshooting Matrix

| Symptom in Consumer | Causes to Check | Responsible Team |
|---|---|---|
| `Could not find com.acme.billing:billing-sdk:1.4.0` | Wrong GAV, unpublished, group missing hosted member, version deleted | Producer + Nexus |
| HTTP `401` | Missing/invalid read token, CI omitted credentials, wrong realm/URL | CI/Identity + Nexus |
| HTTP `403` | Account lacks read/browse privileges; repository policy blocked | Nexus RBAC |
| `404` on POM/JAR yet visible in Nexus Browse | Wrong group URL, missing asset, group member or negative cache | Nexus + Producer |
| JAR downloads, `Pair` not found | `commons-lang3` missing from API transitive metadata, wrong variant/POM | Producer |
| `No matching variant` | Incompatible Java/Gradle attributes, target JVM, or broken metadata | Producer + Consumer |
| `UnsupportedClassVersionError` | Producer compiled bytecode newer than consumer JDK | Producer + Consumer/Runtime |
| `NoClassDefFoundError` at runtime | Missing runtime dependency, wrong variant, incomplete package contents | Producer + Consumer |
| Passes with `mavenLocal`, fails via Nexus | Published locally only; missing from remote hosted/group | Producer CI |
| Old consumer passes, clean CI fails | Local cache hid missing wrapper/plugin repo or different CI permissions | CI + Nexus |
| JAR hash mismatches approved build | Overwrite, wrong source, corruption, or altered artifact | Platform/Security + Release |
| POM present yet `.module` missing | Metadata publishing disabled, partial upload, or legacy tool | Producer (check if consumer needs `.module`) |
| Dynamic version picks unexpected build | `latest`/version range, conflict resolution, metadata/cache | Consumer / Producer |
| Publish passed yet consumer misses update | Wrong group membership, client cache, version policy, or permissions | Nexus / CI |
| Consumer lacks dependencies only when offline | Cache lacks transitive dependencies | Consumer CI (not a Nexus outage) |

### Scenario A — Producer Builds Fine, Consumer Lacks Pair

Producer used `implementation("org.apache.commons:commons-lang3:3.17.0")` while returning `Pair` in a public API. The consumer does not declare Commons Lang directly, so `compileJava` fails. Fix the API boundary: change producer declaration to `api` when architecturally appropriate, publish a **new version**, and re-test. Nexus cannot guess which dependencies belong to the public API.

### Scenario B — Package Visible in Nexus Browse, Runner Hits 404

Check whether the consumer URL points to `maven-public`; whether the group includes `maven-releases`; whether the artifact sits at `com/acme/billing/billing-sdk/1.4.0`; whether the service account has read rights; and whether negative caches or stale local Gradle caches are involved. If it exists in hosted yet not in the consumer's group, **never hack the build script to copy local JARs into the workspace**.

### Scenario C — Build Passes Only on the Author's Machine

The author's laptop ran `publishToMavenLocal` and enabled `mavenLocal()`; independent CI lacks the JAR and fails. That means the consumer test caught a real gap. Grant read access and point consumers to the Nexus group—never copy local Maven repos onto CI runners as a "fix."

### Scenario D — Metadata or Checksum Mismatch

Nexus serves version 1.4.0 with a different SHA-256 than the producer recorded at release. Pause consumption/rollout per severity, trace repository origin, publish tasks, overwrite policy, and logs. If metadata is corrupt, run Nexus repair tasks only after backups and review—**never edit blobs or databases directly**. Release a new version if identical approved bytes cannot be guaranteed.

## 12. Common Mistakes

**Mistake 1 — Testing consumption inside the producer's multi-project build.** That only checks internal source/classpath wiring, never Nexus artifact distribution.

**Mistake 2 — Treating `publishToMavenLocal` as release proof.** It writes solely to the local Maven repo; independent CI consumers never see it.

**Mistake 3 — Downloading the JAR with `curl` and declaring success.** POMs, transitive dependencies, variant metadata, JDK compatibility, and runtime behavior remain untested.

**Mistake 4 — Sharing one admin account for publisher and consumer.** Real CI/CD consumer permissions go untested while increasing write/delete exposure.

**Mistake 5 — Leaving uncontrolled `mavenCentral()` or `mavenLocal()` fallbacks.** Dependencies may resolve outside Nexus, breaking provenance tracking and policy enforcement.

**Mistake 6 — Using `1.+`, `latest.release`, or SNAPSHOTs to verify a fixed release.** Selected builds can shift on later runs; always pin exact GAVs and record checksums.

**Mistake 7 — Failing to test consumers on a lower JDK than the producer.** A JAR can publish cleanly yet crash on the customer's runtime.

**Mistake 8 — Testing only on runners with warm caches.** Always include at least one clean-cache test verifying real network resolution.

## 13. Practical Exercises

### Exercise 1 — Designing an Independent Consumer

A published library has coordinates:

~~~text
groupId:    org.example.finance
artifactId: tax-rules
version:    2.6.0
Maven read: https://nexus.example.org/repository/maven-company/
~~~

Write `settings.gradle.kts` and `build.gradle.kts` for an independent console app using solely this Maven group and `FAIL_ON_PROJECT_REPOS`. Write Java code calling a real public method of the library. Explain how read-only tokens are injected and how to prove `mavenLocal()` is unused.

**Reference solution:** settings declares only the approved Maven group; build declares `implementation("org.example.finance:tax-rules:2.6.0")`; consumer lives in a separate Git repo with an isolated Gradle user home, running `compileJava` and `run` under a read-only account. Exact method names come from the published API, never guessed.

### Exercise 2 — Analyzing Transitive API Dependencies

A producer has a public method returning `Pair` from `commons-lang3` yet declared `implementation`. The consumer uses the return type without declaring `commons-lang3`. Predict the error on `compileClasspath` and how to resolve it.

**Reference solution:** transitive public API dependencies disappear from compile classpath. The producer must fix `api`/publication metadata, release a new version, and re-run consumer verification; never patch the consumer by adding dependencies to mask a broken library contract.

### Exercise 3 — Ranking Evidence Sufficiency

Classify these observations as sufficient or insufficient for release sign-off:

1. Producer `./gradlew build` passes.
2. Nexus Browse displays the JAR.
3. HTTP GET on POM + JAR via group with read-only creds both return 200.
4. Independent Gradle consumer, clean cache, compiles and runs cleanly.
5. Re-running a week later yields unchanged version/hash.
6. Consumer runs cleanly on the lowest supported JDK.

**Reference solution:** (1) and (2) check local/storage state only; (3) proves basic HTTP distribution; (4) proves functional compatibility in the tested environment; (5) helps verify repeatability/integrity; (6) adds JDK baseline assurance. Production sign-off requires the combined evidence set matching product requirements rather than any single check alone.

### Exercise 4 — Designing a Verification Pipeline

Outline a CI job triggered after publishing `billing-sdk`:

- Receives coordinates/version from the release output.
- Checks out consumer repo B with isolated permissions.
- Runs the Gradle Wrapper on an isolated runner/cache directory.
- Injects only a **read token** and resolves through the Nexus group.
- Executes `compileJava`, `dependencyInsight`, and `run`; asserts `CONSUMER_OK`.
- Records commit, Gradle/JDK versions, checksums, task logs, and CI job ID.
- Halts release announcements if any check fails.

Describe how to handle cases where the group lacks the hosted repo, tokens expire, or rollback artifacts were purged by overly aggressive retention.

## 14. Library Acceptance Checklist

- [ ] Producer publishes **exact GAV** and JAR/POM (plus `.module` when Gradle Module Metadata is used).
- [ ] Hosted repo has the right Maven format, version policy, and publish rights; consumer group contains hosted and required transitive sources.
- [ ] Consumer resides in a **separate Git repo/build**, without `project(...)`, `includeBuild`, `mavenLocal()`, or local JARs.
- [ ] `settings.gradle(.kts)` configures the read endpoint and `FAIL_ON_PROJECT_REPOS` where enforcement is needed.
- [ ] Consumer credentials hold **read-only** access, never publish/admin tokens; zero secrets in logs or Git.
- [ ] Gradle Wrapper and JDK versions are pinned; runner uses an isolated cache or clean environment.
- [ ] Consumer `compileJava` passes while calling **real public APIs**.
- [ ] Transitive `api` dependencies appear on compile classpath; runtime dependencies appear on runtime classpath.
- [ ] `run` or integration tests verify expected runtime behavior.
- [ ] POM and Gradle Module Metadata (if present) accurately reflect dependencies, versions, and variants.
- [ ] SHA-256 or dependency verification matches the approved release; old releases are never overwritten.
- [ ] Tested on the minimum supported JDK/environment and other supported clients if cross-ecosystem compatibility is promised.
- [ ] CI runs an independent verification job, archives evidence, and blocks release promotion on failures.
- [ ] Nexus retention and backups preserve releases throughout rollback windows; runbooks exist for missing artifacts/metadata.

## References

- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html): publishing to Maven repositories, POMs, and publications.
- [Gradle — Gradle Module Metadata](https://docs.gradle.org/current/userguide/publishing_gradle_module_metadata.html): variant metadata and POM interaction.
- [Gradle — The Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): distinguishing `api` and `implementation`.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): centralized repositories and `FAIL_ON_PROJECT_REPOS`.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): `dependencies` and `dependencyInsight`.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): SHA-256, PGP, and verification metadata.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): caching, `--refresh-dependencies`, dynamic/changing modules.
- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): running applications with `run`.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): distributing Gradle versions for consumers and CI.
- [Sonatype — Nexus Repository](https://help.sonatype.com/en/sonatype-nexus-repository.html): hosted/proxy/group repositories, read permissions, and artifact management.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven format, release/snapshot configuration, and read/write paths.
