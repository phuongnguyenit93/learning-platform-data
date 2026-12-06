# Locking Versions and Auditing Transitive Dependencies

In a Java application using **Spring Vault** to read KV secrets via `VaultTemplate`, log in to HashiCorp Vault with workload identity, manage tokens/leases, or invoke Transit encryption and PKI, writing `spring-vault-core:4.1.2` in the build file **does not guarantee** a valid, safe set of libraries at runtime. `spring-vault-core` also depends on Spring Framework, an HTTP client, and a JSON mapper, and may coexist with Spring Cloud Vault, Reactor, Spring Data, or cloud authentication SDKs. Every library brings its own dependency graph; a BOM, an override, or a conflict resolution rule can make the final resolved version differ from what a developer thought they selected.

**Chapter:** Versions and Dependencies. This lesson focuses on **version pinning/locking and inspecting transitive dependencies** when deploying SPRING_VAULT. You will learn to distinguish direct from transitive dependencies, use Maven BOMs/Enforcer or Gradle platforms/lockfiles, inspect resolved versions, verify security patches, and automate checks in CI.

> **Reference baseline: 2026-11-25.** Illustrative examples use Spring Boot **4.2.0**, Spring Cloud release train **2026.0.0**, Spring Cloud Vault **5.1.0**, and Spring Vault Core patch **4.1.2**. Those are **four distinct version labels**, not versions of the same artifact. Spring announced fixes for CVE-2026-41698 in Spring Vault **4.0.5 and 4.1.2** on 2026-11-19. Always verify the actual resolved version rather than inferring Core's version solely from the release train name.

## 1. Direct Dependencies, Transitive Dependencies, and BOMs Are Not the Same

### 1.1. Path from Starter to Core

The diagram below is a **conceptual illustration**, not the literal dependency tree of a specific build:

```text
Spring Boot Application
  │
  ├── Spring Boot parent/BOM
  │      └── manages Spring Framework, Jackson, Reactor, HTTP client...
  │
  ├── Spring Cloud BOM (release train)
  │      └── manages Spring Cloud Vault, Commons, Config...
  │
  ├── spring-cloud-starter-vault-config           [direct]
  │      └── spring-cloud-vault-config            [transitive]
  │             └── spring-vault-core             [transitive]
  │                    └── spring-web and core libraries
  │
  ├── spring-webflux                              [only when using reactive]
  ├── spring-data-keyvalue                        [only when using repositories]
  ├── tools.jackson.core:jackson-databind         [when JSON mapper is needed]
  └── cloud SDK                                   [per auth method]
```

A **direct dependency** is an artifact declared in the application's `dependencies`. A **transitive dependency** is pulled in because another artifact declares it. A **BOM** (`Bill of Materials`) selects/manages versions for a group of artifacts, yet **does not add artifacts to the classpath automatically** merely by being imported.

For example, when declaring `spring-cloud-starter-vault-config`, `spring-vault-core` usually arrives transitively. There is no need to declare Core a second time with an arbitrary version just to access `VaultTemplate`. Conversely, using `spring-vault-core` alone **does not bring in** Spring Cloud Vault's `spring.config.import: "vault://"` mechanism.

### 1.2. Which Mechanism Actually "Locks" Versions?

| Mechanism | Effect | What It Does **Not** Guarantee |
| --- | --- | --- |
| Direct version, e.g., `spring-vault-core:4.1.2` | States one specific version requirement | Does not lock the entire transitive dependency graph |
| Maven `dependencyManagement` / BOM | Coordinates versions according to project policy | Does not create a complete, immutable lockfile for the full graph |
| Gradle `platform(...)` / dependency constraints | Feeds version constraints into the resolution algorithm | Does not automatically freeze every transitive dependency across builds |
| Gradle `dependencyLocking` | Saves resolved versions per configuration into `gradle.lockfile` | Does not verify checksums or safety of JAR contents |
| Gradle `verification-metadata.xml` | Verifies artifact checksums/signatures | Does not decide which CVE patches need to be applied |
| Maven Enforcer | Can fail non-convergent or upper-bound-violating dependency graphs | Does not replace CVE analysis, API compatibility checks, or Vault testing |
| Dependency tree, SBOM, scan reports | Shows what is actually present and known risks | An accurate report does not update dependencies automatically |

**Principle:** `BOM = version policy`, `lockfile = snapshot of resolved versions`, `checksum/signature = downloaded artifact integrity`, `advisory/SBOM = security evaluation data`. Never substitute one mechanism for another.

Sources: [Maven – Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html), [Spring Boot – Build Systems](https://docs.spring.io/spring-boot/reference/using/build-systems.html), [Gradle – Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html).

## 2. Select an Entire "Version Stack," Not Spring Vault in Isolation

| Application | Spring Stack to Cross-Check | Questions Before Locking |
| --- | --- | --- |
| Plain Spring Framework using `VaultTemplate` | Spring Framework **7.x** + Spring Vault **4.1.x** (or another compatible generation) | Are Java, Jackson, and HTTP client aligned? |
| Spring Boot **4.2.x** + Cloud Vault starter | Spring Cloud **2026.0.x**, Spring Cloud Vault **5.1.x** | Is Core actually **4.1.2 or newer in a patched branch**, or an older build? |
| Spring Boot **4.0.x / 4.1.x** + Cloud Vault starter | Spring Cloud **2025.1.x** (e.g., **2025.1.5**), Cloud Vault **5.0.x** | Which 4.0.x Core patch is resolving? |
| Spring Boot **3.5.x** / Framework **6.2.x** | Spring Vault **3.2.x** and Cloud release train matching Boot 3.5 generation | Are OSS support and security patches still available? |
| Java 17 runtime not yet on Framework 7 | Do not choose Spring Vault 4.x based on JDK alone | Upgrade Framework/Boot or stay on a compatible Vault 3.x line |

For instance, **Spring Cloud 2026.0.0** ships Spring Cloud Vault **5.1.0** and notes the baseline bump to Spring Vault **4.1**; that alone **does not tell you whether Core patch 4.1.2** resolves in a given build. On the same date (2026-11-20), release train **2025.1.5** shipped Spring Cloud Vault **5.0.4** compatible with Boot **4.0.x/4.1.x**. Never pair Cloud 2026.0.0 with Boot 4.1 just because it is a newer train.

In production, **compatible does not always mean security-supported**. For older projects, verify each generation's support policy and advisories, including cases where 3.x patches are commercial-only. Never force Core 4.1 into Boot 3.x / Framework 6.x just to patch a CVE.

Sources: [Spring Cloud – Compatibility](https://spring.io/projects/spring-cloud/), [Cloud 2026.0.0 GA](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/), [Cloud 2025.1.5 GA](https://spring.io/blog/2026/11/20/spring-cloud-2025-1-5-has-been-released/).

## 3. Maven: Managing Versions with Boot Parent, Cloud BOM, and `dependencyManagement`

### 3.1. Example Application Using Spring Cloud Vault

In the following example, **Spring Boot parent 4.2.0** manages core libraries; **Spring Cloud BOM 2026.0.0** manages Cloud modules; an **application-level** `dependencyManagement` entry selects Spring Vault Core **4.1.2** due to a published patch requirement.

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>4.2.0</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>orders-vault-demo</artifactId>
  <version>1.0.0</version>

  <properties>
    <java.version>17</java.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <!-- Keep this override only while the BOM does not select the patched Core;
           verify via dependency:tree and integration tests. -->
      <dependency>
        <groupId>org.springframework.vault</groupId>
        <artifactId>spring-vault-core</artifactId>
        <version>4.1.2</version>
      </dependency>

      <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-dependencies</artifactId>
        <version>2026.0.0</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-starter-vault-config</artifactId>
    </dependency>
  </dependencies>
</project>
```

**Distinguishing the three sections:**

- `<parent>` inherits both plugin/build configuration and Spring Boot's dependency management.
- `<dependencyManagement>` manages versions (and potentially other attributes) for direct or transitive dependencies. Putting Core here **does not add Core** unless something depends on it; in this example, the Cloud Vault starter pulls in Core.
- `<dependencies>` actually adds the starter. Its version is chosen by the Spring Cloud BOM, so no manual version number is written on `spring-cloud-starter-vault-config`.

**The 4.1.2 override is conditional, not a permanent default.** Once a newer BOM manages the patched Core release, remove the override, rebuild, and re-check the dependency tree. While overriding Core, you must still test against Cloud Vault 5.1, Spring Framework 7, Jackson 3, KV v1/v2, tokens/leases, Transit, and PKI.

### 3.2. When Using Spring Vault Core Directly

Plain Spring Framework applications or apps not using Config Data only declare Core and feature-driven dependencies:

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.vault</groupId>
    <artifactId>spring-vault-core</artifactId>
    <version>4.1.2</version>
  </dependency>
  <dependency>
    <groupId>tools.jackson.core</groupId>
    <artifactId>jackson-databind</artifactId>
    <!-- Version from Spring Boot BOM or imported compatible BOM -->
  </dependency>
</dependencies>
```

Spring Vault 4.x **does not pull Jackson in transitively**, letting users choose Jackson 3 or Jackson 2. Without a BOM, specify the Jackson version explicitly and manage Spring Framework / HTTP client consistently. Add WebFlux/Reactor only when using `ReactiveVaultTemplate`; add Spring Data KeyValue only when using `@EnableVaultRepositories`; add AWS/GCP SDKs only per authentication method.

## 4. Why Maven Can Resolve a Version Different from What You Expect

Maven applies **dependency mediation**: when multiple paths request the same `groupId:artifactId` at different versions, the default rule prefers the dependency "closest" to the project in tree depth; on equal depth, the first declaration wins. Project `dependencyManagement` can override the chosen version.

**Hypothetical** graph to illustrate the algorithm:

```text
orders-api
  ├── lib-a
  │    └── example:http-util:1.4
  └── lib-b
       └── lib-c
            └── example:http-util:1.8

Without dependencyManagement:
example:http-util:1.4 has a shorter path → it can be selected.
```

**Do not assume "Maven always picks the newest version."** Likewise, declaring `spring-vault-core:4.1.2` in branch A does not imply all Spring components, Jackson, or Apache HttpComponents get upgraded accordingly.

Other mechanisms that alter the classpath:

| Maven Mechanism | Impact on Spring Vault |
| --- | --- |
| `optional=true` | A library's optional dependencies **are not passed transitively** to consumers; e.g., Jackson/WebFlux/Spring Data/cloud SDKs must be added per feature |
| `scope=runtime` | Present at runtime, not necessarily on the compile classpath |
| `scope=test` | Not a production runtime dependency; appropriate for JUnit/Testcontainers |
| `provided` | Expected from the target runtime environment; do not assume it is bundled inside executable JARs |
| `exclusions` | Drops a dependency from a specific transitive branch; can accidentally strip a JSON mapper or HTTP transport |
| `dependencyManagement` | Overrides the resolved version per management policy; does not add the JAR by itself |
| BOM import order and inheritance | Multiple BOMs managing the same artifact can yield different versions; inspect effective POM and the final graph |

**Special note on Jackson:** `com.fasterxml.jackson.core:jackson-databind` (Jackson 2) and `tools.jackson.core:jackson-databind` (Jackson 3) have **different `groupId`s** and can coexist on the classpath. Maven mediation does not treat them as the same artifact to pick just one. Spring Vault 4.x prefers Jackson 3 when both are present; custom converters/serializers and DTOs must be tested specifically.

Sources: [Maven – Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html), [Spring Vault – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html).

## 5. Maven: Inspecting the Dependency Tree and Blocking Conflicts

### 5.1. Diagnostic Commands

```bash
# Java/Maven versions actually used by CI
mvn -version

# BOMs, parent, and dependency management after inheritance/imports
mvn help:effective-pom

# Full dependency graph; the plugin supports multiple output formats
mvn dependency:tree

# Focus strictly on runtime dependencies
mvn dependency:tree -Dscope=runtime

# Only resolved Spring Vault artifacts
mvn dependency:tree -Dincludes=org.springframework.vault:*

# Check JSON converters, where two Jackson generations often appear
mvn dependency:tree -Dincludes=tools.jackson.core:*,com.fasterxml.jackson.core:*

# When you also need nodes omitted due to conflicts/duplicates
mvn dependency:tree -Dverbose
```

`-Dincludes` filters **tree display**; it does not alter dependency resolution. `-Dverbose` reveals nodes omitted due to conflicts depending on the Maven Dependency Plugin version. When capturing graphs for review, newer plugin versions also support `-DoutputType=json`; verify the actual plugin version in your build.

**Check both presence and absence:** which `spring-vault-core` version resolved? Is `spring-cloud-vault-config` from the right train? Is Jackson 3 genuinely present? Is `spring-webflux` present when using reactive, `spring-data-keyvalue` when using repositories, or a cloud SDK matching the auth method? Not seeing an optional dependency is normal if that feature is unused.

### 5.2. Maven Enforcer: Catching Certain Conflicts in CI

Maven Enforcer provides two notable rules:

- `requireUpperBoundDeps`: fails when the **selected version is lower** than the highest version requested across inspected branches. Useful when a core library gets mediated down to an older version.
- `dependencyConvergence`: stricter, requiring **all branches to request the exact same version** of an artifact; spots non-convergent graphs, though it can trigger noise in multi-BOM ecosystems where *requested* versions differ even though the resolver picks one.

Example enabling `requireUpperBoundDeps` during `validate` (plugin version illustrative from Maven docs):

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-enforcer-plugin</artifactId>
      <version>3.6.3</version>
      <executions>
        <execution>
          <id>check-dependency-bounds</id>
          <goals><goal>enforce</goal></goals>
          <configuration>
            <rules>
              <requireUpperBoundDeps/>
            </rules>
          </configuration>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

**Do not blindly turn on `dependencyConvergence` and silence every warning with exclusions.** Investigate why two branches request different versions, confirm supported BOMs, and fix at the management source first. If an exception is truly necessary, scope it to the artifact, document why, and track it during upgrades.

Sources: [Maven Enforcer – requireUpperBoundDeps](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html), [dependencyConvergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html), [Maven Dependency Plugin – tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html).

## 6. Gradle: Platforms, Constraints, and Locking Transitive Dependencies

### 6.1. Configuring a Version Stack and a Targeted Patch

The Gradle Kotlin DSL below illustrates an app using the Cloud Vault starter, two BOMs, and an **intentional constraint** for Core. The `dependencyLocking` block persists the exact resolved graph for locked configurations.

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:4.2.0"))
    implementation(platform("org.springframework.cloud:spring-cloud-dependencies:2026.0.0"))

    implementation("org.springframework.cloud:spring-cloud-starter-vault-config")

    constraints {
        implementation("org.springframework.vault:spring-vault-core") {
            version {
                strictly("4.1.2")
            }
            because("Published Core patch for CVE-2026-41698")
        }
    }
}

dependencyLocking {
    lockAllConfigurations()
    lockMode = LockMode.STRICT
}
```

This is a **version-pinning example**, not a Vault connection setup. `LockMode.STRICT` requires lock state to exist for every locked configuration when resolved; after configuring it, generate initial lockfiles. `strictly("4.1.2")` enforces **exact** Core 4.1.2; if a future module demands an incompatible version, Gradle fails resolution. That is valuable for spotting version drift, provided you proactively **remove or bump the constraint once the BOM supports a newer patch**.

**A difference from Maven:** Gradle's `platform(...)` feeds *constraints* into version resolution without forcibly overriding everything in the BOM. `enforcedPlatform(...)` forces the entire BOM and can affect downstream consumers when publishing libraries; use it intentionally rather than by default. For a single Core patch, a per-artifact `strictly` constraint is usually cleaner to review than forcing both BOMs.

### 6.2. Generating Lockfiles and Committing to Git

```bash
# Inspect resolved versions before locking
./gradlew dependencies --configuration runtimeClasspath

# Generate lock state for resolved configurations
./gradlew dependencies --write-locks

# Optionally run build/test to resolve additional configurations
./gradlew test --write-locks

# After committing gradle.lockfile: CI runs normally WITHOUT rewriting locks
./gradlew clean test
```

Gradle writes `gradle.lockfile` at the **root of each project/subproject** being locked, listing each `group:name:version` coordinate and its configurations. **Commit lockfiles alongside build-script changes.** Never hand-edit lines in a lockfile, as that can corrupt resolution state.

In multi-module projects, `./gradlew dependencies --write-locks` at the root **does not necessarily resolve configurations in every subproject**; run the appropriate task per module or a dedicated task that resolves all configurations needing locks. Do not assume an entire repository is locked just because one `gradle.lockfile` exists at the root.

**Lockfiles do not lock the contents of `-SNAPSHOT` or `changing` dependencies** where coordinates stay constant while bytes can change; prefer stable releases. Nor do lockfiles cover plugin/buildscript classpaths unless locking is enabled for them as well.

### 6.3. Selective Updates for Security Patches

Suppose a security PR needs to bump Core to 4.1.2 without replacing every BOM:

1. Confirm the CVE, the currently resolved Core version, and the compatible Framework/Cloud Vault stack.
2. Update the appropriate constraint or BOM first so the lockfile does not clash with the new requirement.
3. Run `dependencyInsight` to verify the selected Core version and why; then selectively update the lock state:

```bash
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core

# Unlocks and updates only the named artifact; related branches
# may still shift if required by resolution.
./gradlew dependencies --update-locks org.springframework.vault:spring-vault-core
```

`dependencies --configuration runtimeClasspath` prints the **whole tree**, whereas `dependencyInsight --dependency spring-vault-core` focuses on **one artifact**; do not pass `--dependency` to the `dependencies` task.

4. Review `gradle.lockfile`, then run `./gradlew clean test`, Vault integration tests, and CI security checks.
5. Also update lock states for test/runtime configurations or other modules if used.

`--update-locks` only controls **which modules are allowed to update in lock state**—it does not bump versions if BOMs/constraints still pin an older release. Related dependencies may still shift due to mediation/constraints; **inspect diffs and `dependencyInsight`**.

Sources: [Gradle – Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html), [Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html), [Platforms](https://docs.gradle.org/current/userguide/platforms.html).

## 7. Verifying Exact Resolved Dependencies with Gradle

```bash
# Runtime dependency list
./gradlew dependencies --configuration runtimeClasspath

# Why did Core resolve to this version? BOM, lockfile, or constraint?
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-vault-core

# Also check Cloud Vault starter and Spring Framework
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-cloud-vault-config
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-core

# Find the JSON mapper Vault is using
./gradlew dependencyInsight --configuration runtimeClasspath --dependency jackson-databind

# If using WebFlux/ReactiveVaultTemplate
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-webflux
./gradlew dependencyInsight --configuration runtimeClasspath --dependency reactor-core

# If using Vault repositories
./gradlew dependencyInsight --configuration runtimeClasspath --dependency spring-data-keyvalue
```

On Windows, use `gradlew.bat`. In `dependencies` output, `(c)` indicates a *constraint*, not guaranteed JAR presence; `requested -> selected` arrows show the chosen version. `dependencyInsight` reveals which paths pull a module and the selection reason—helpful when a lockfile or BOM overrides what you declared.

**Illustrative** example, not actual output from a repository:

```text
org.springframework.vault:spring-vault-core:4.1.0 -> 4.1.2
  Selection reasons:
    - By constraint (strict 4.1.2)

spring-cloud-vault-config:5.1.0
  \--- spring-vault-core:4.1.0 -> 4.1.2
```

Do not treat this example as evidence that Spring Cloud Vault 5.1.0 **actually** requests 4.1.0: verify against your own build's graph. When multiple modules use Core/Framework differently, also inspect `compileClasspath`, `testRuntimeClasspath`, and the final `bootJar`/artifact, not just one configuration.

## 8. Optional Dependencies, Scopes, and Artifacts That "Look Present"

For Spring Vault, several dependencies only appear when a feature is used:

| Spring Vault Feature | Artifact to Verify on Runtime Classpath | Common Trap |
| --- | --- | --- |
| KV/Transit/PKI via `VaultTemplate` | `spring-vault-core` plus needed Spring Web / JSON mapper | Missing Jackson even though Core compiles cleanly |
| Jackson 3 on Framework 7 | `tools.jackson.core:jackson-databind` | Jackson 2 also present; custom mapper picks wrong generation |
| Reactive `ReactiveVaultTemplate` | `spring-webflux`, `reactor-core`, and HTTP connector | Having Reactor Core without WebClient |
| Vault repositories | `spring-data-keyvalue`, `spring-data-commons` | Confusing repositories with Core-only; forgetting `list` policy |
| AWS IAM auth via SDK v2 API | `software.amazon.awssdk:auth` and related modules | Copying SDK v1 snippet for v2 signatures |
| GCP IAM Credentials auth | `com.google.cloud:google-cloud-iamcredentials` | Missing transitive GAX/gRPC/Google Auth or `signJwt` permission |
| Spring Cloud Vault Config Data | `spring-cloud-starter-vault-config` | Having Core and expecting `vault://` to work automatically |
| Integration testing | `testcontainers-vault` in `test` | Shipping container tooling into production runtime |

**Optional artifacts should not be added "just in case."** To shrink attack surface and image size, declare JSON, repositories, reactive, and cloud SDKs strictly per requirement. In Maven, dependencies marked `optional` in a library's POM do not propagate to consumers. In Gradle, variant/metadata resolution can behave differently from Maven; always inspect the resolved runtime classpath.

**Verify application packaging too:** a dependency present in `testRuntimeClasspath` yet absent from `runtimeClasspath` lets integration tests pass while production throws `ClassNotFoundException`. Conversely, `test` dependencies must never leak into the executable archive.

## 9. Locking Versions Is Not Enough: Checking Integrity, CVEs, and Provenance

### 9.1. Spring Vault Security Example from 2026-11-19

Per advisory **CVE-2026-41698**, affected versions could process unsanitized traversal segments in secret paths in certain KV/repository APIs. Spring released OSS fixes in **4.0.5** and **4.1.2**; for older lines, check the advisory for fixed releases and support channels.

What to check in applications using Spring Cloud Vault:

1. **The resolved `spring-vault-core` version**, not just the Cloud Vault starter or release train.
2. **Vault Server configuration and token permissions**: overly broad tokens worsen path-traversal impact. Enforce least privilege and validate IDs/paths from external inputs.
3. **Framework and companion dependency versions**, since overriding Core alone across generations can break binary APIs.
4. **Integration tests** covering KV v1/v2, policies blocking reads outside the keyspace, Transit/PKI, tokens/leases, and error handling.

A tree line showing a recent `spring-cloud-starter-vault-config` version **does not prove** Core is patched. CI should inspect the exact artifact and advisory, then review PRs bumping BOMs/overrides/lockfiles.

Sources: [Spring Vault 4.0.5 & 4.1.2 release announcement](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/), [Spring Vault CVE-2026-41698 advisory](https://spring.io/security/cve-2026-41698/).

### 9.2. Gradle Dependency Verification Checks Downloaded Bytes

Gradle offers **dependency verification** separate from lockfiles. You can generate checksum metadata:

```bash
# Run against a vetted dependency set and trusted repositories
./gradlew --write-verification-metadata sha256 help
```

This creates or updates `gradle/verification-metadata.xml`. Future artifact downloads are checked against checksums; `pgp` signatures can be added where upstream provides them. **Never blindly trust freshly generated metadata**: if the initial source was compromised, checksums will lock in those malicious bytes. Review metadata and trusted keys, and commit only after verifying critical sources and artifacts.

**Distinction:** `gradle.lockfile` records **artifact versions**, while `verification-metadata.xml` verifies **artifact bytes/signatures**. An artifact with a valid checksum can still contain a CVE; conversely, a safe new patch without an approved checksum will fail CI verification.

Sources: [Gradle – Verifying Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html), [Gradle – Securing Dependencies](https://docs.gradle.org/current/userguide/securing_dependencies.html).

### 9.3. SBOM and Vulnerability Scanning

For secrets-handling systems, release pipelines can generate an **SBOM** for the final runtime artifact, run vulnerability scanners, and cross-check Spring Security Advisories / NVD per organizational policy. SBOMs help uncover CVEs buried in **transitive dependencies** never listed directly in the POM.

However:

- Scanners can produce false positives or lag behind new advisories; verify affected version ranges and exploitability conditions before acting.
- A Java JAR built with an older BOM yet deployed alongside libraries from another classpath must be checked against the **actual runtime image**.
- Never equate zero reported CVEs with absolute safety. Token scoping, Vault ACLs, TLS, and secret path validation remain mandatory.

## 10. Safe Dependency Upgrade Workflow in CI

A workflow applicable to `orders-api` when updating Spring Vault:

1. **Snapshot state:** JDK, Boot version, Spring Cloud train, Spring Vault Core, Framework, Jackson, WebFlux, Spring Data, cloud SDKs, and the current dependency tree. Save the output in build artifacts without leaking secrets into logs or artifacts.
2. **Choose compatible BOMs:** do not bump Cloud Vault starter alone across Boot generations. When changing Boot/Cloud trains, review release notes and deprecated/breaking APIs.
3. **Evaluate advisories:** determine the smallest patched Core release within the **same compatible generation**. For CVE-2026-41698, check 4.0.5 or 4.1.2 and affected conditions.
4. **Update the source of truth:** Maven `dependencyManagement` or Gradle platform/constraints first; never hand-edit lockfiles. Keep overrides only while needed for patching and document why.
5. **Resolve + review:** Maven `dependency:tree` / effective POM / Enforcer; Gradle `dependencyInsight`, `--update-locks`, and `gradle.lockfile` diff review. Inspect transitive JSON, HTTP, Reactor, and SDK dependencies.
6. **Verify supply chain:** checksum/signature verification with Gradle, SBOM/vulnerability scans, and trusted artifact repositories.
7. **Run tests:** unit tests for `VaultOperations` logic; integration tests against a test Vault server covering workload login, KV v1/v2, tokens/leases, Transit, PKI, TLS, and ACLs.
8. **Canary/rollout:** monitor 401/403 login errors, TLS handshakes, timeouts, lease renewal/rotation, HTTP 429/5xx, and Vault request rates. Keep a coordinated rollback plan for **BOM, lockfile, and artifact together**.
9. **Clean up overrides:** once a newer BOM manages the needed patch, drop temporary constraints or `dependencyManagement` overrides, regenerate lockfiles, and re-test before merging.

### Verification Tests Not to Skip

| Test | Why |
| --- | --- |
| Startup with the new dependency set | Catches `NoSuchMethodError` / `NoClassDefFoundError` |
| KV v1/v2 reads, including nonexistent paths | Verifies HTTP/JSON converters and `data/` path handling |
| Workload auth and expired token recovery | Cloud identity SDKs and session managers can change behavior |
| Token with policy restricted to one keyspace | Avoids root-token tests masking missing ACLs |
| Transit encrypt/decrypt or PKI issue | Confirms domain APIs work after Framework/HTTP upgrades |
| Lease renewal, rotation, or revocation | A green build does not prove clients adopt new credentials |
| TLS/timeout/HTTP 403 errors | Confirms fail-fast, bounded retries, and secret-free logs |

## 11. Version Resolution Troubleshooting Table

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Version in `pom.xml` differs from `dependency:tree` | BOM, `dependencyManagement`, mediation | Check `effective-pom`, tree with `-Dverbose`, and version rules |
| Gradle picks a different version than declared | Platform/constraint, conflict resolution, or lockfile | Run `dependencyInsight` to inspect "selection reasons" |
| Gradle build fails on lock state | Build script/BOM changed without updating locks | Review changes, run `--update-locks` or `--write-locks` on the right configuration |
| CI and local resolve different Core versions | Uncommitted lockfile, differing Maven/Gradle settings, repos, or JDK | Compare wrappers, BOMs, lockfiles, metadata, and runtime classpaths |
| `NoSuchMethodError` in Spring Framework | Mixing Spring Framework 6.x with Vault 4.x / Framework 7 | Re-align Boot/Framework/Vault to the same generation |
| Jackson class/mapping failures | Missing Jackson 3, mixed Jackson 2/3, module mismatch | Inspect both `groupId`s and active converters |
| `ClassNotFoundException` for `WebClient` | Optional WebFlux missing at runtime | Add `spring-webflux` when using `ReactiveVaultTemplate` |
| Repository fails to initialize | Missing Spring Data KeyValue/Commons or wrong scan package | Check dependency tree and `@EnableVaultRepositories` |
| AWS/GCP auth SDK errors | Missing optional SDK or mismatched API generation | Compare Javadoc signatures and SDK dependency tree |
| Scanner still flags CVE after "upgrading Cloud" | Core still resolves to old release or BOM override | Inspect resolved `org.springframework.vault:spring-vault-core` |
| Maven Enforcer fails many artifacts | Non-convergent branches; clashing BOMs/overrides | Investigate per artifact rather than blanket exclusions |
| Build passes yet Vault returns 403 | Wrong workload identity, policy, or namespace | Check Vault roles and ACLs before blaming dependencies |

## 12. Pre-Release Version-Locking Checklist

- [ ] A single **compatible and patched stack** of Boot / Framework / Cloud Vault / Spring Vault is selected.
- [ ] One clear source of version management exists: Maven parent/BOM/`dependencyManagement` or Gradle platforms/constraints.
- [ ] Transitive dependencies have been audited on the actual **`runtimeClasspath`**, not just direct declarations.
- [ ] `spring-vault-core`, Jackson, HTTP client, Reactor/WebFlux, Spring Data, and cloud SDKs match actual application features.
- [ ] Gradle lockfiles are generated, reviewed, and committed for each locked module; Maven uses Enforcer/reports or equivalent controls.
- [ ] No wildcards, version ranges, or `-SNAPSHOT` dependencies appear in production releases; builds are reproducible.
- [ ] Checksum/signature verification and vulnerability/SBOM scanning are in place, recognizing lockfiles do **not** verify artifact bytes or CVEs.
- [ ] Spring Vault patch level has been checked against advisories (including CVE-2026-41698 when on affected branches).
- [ ] Tests for workload auth, KV secrets, tokens/leases, Transit encryption, PKI, error handling, and TLS have run and passed.
- [ ] Any patch override has a documented reason, owner, and removal plan once the BOM updates.

**Key takeaway:** **read the BOM to see recommended versions, inspect the dependency tree to see resolved versions, use lockfiles to stabilize the graph, use verification to validate artifact bytes, and read advisories to know what must be patched.** With Spring Vault, final validation still comes from running the app with a **least-privilege Vault token**, properly configured secrets engines, and tested token/lease lifecycles.

### References

1. [Spring Vault – Dependencies](https://docs.spring.io/spring-vault/reference/introduction/dependencies.html)
2. [Spring Boot – Build Systems and Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
3. [Spring Cloud – Boot Compatibility](https://spring.io/projects/spring-cloud/)
4. [Spring Cloud 2026.0.0 GA (2026-11-20)](https://spring.io/blog/2026/11/20/spring-cloud-2026-0-0-has-been-released/)
5. [Spring Cloud 2025.1.5 GA (2026-11-20)](https://spring.io/blog/2026/11/20/spring-cloud-2025-1-5-has-been-released/)
6. [Maven – Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
7. [Maven Dependency Plugin – dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html)
8. [Maven Enforcer – requireUpperBoundDeps](https://maven.apache.org/enforcer/enforcer-rules/requireUpperBoundDeps.html)
9. [Maven Enforcer – dependencyConvergence](https://maven.apache.org/enforcer/enforcer-rules/dependencyConvergence.html)
10. [Gradle – Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html)
11. [Gradle – Viewing and Debugging Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html)
12. [Gradle – Platforms](https://docs.gradle.org/current/userguide/platforms.html)
13. [Gradle – Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html)
14. [Spring Vault 4.0.5/4.1.2 released (2026-11-19)](https://spring.io/blog/2026/11/19/spring-vault-4-0-5-4-1-2-available/)
15. [CVE-2026-41698 – Spring Security Advisory](https://spring.io/security/cve-2026-41698/)
