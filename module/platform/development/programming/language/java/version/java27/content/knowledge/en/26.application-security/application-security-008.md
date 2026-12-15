# Updating the JDK, Checking Dependencies, and Securing the Supply Chain

A Java 27 application can have sound business logic, use TLS, and enforce strong access control, yet still be compromised if **the runtime is unpatched**, **a transitive library carries a vulnerability**, or **a build artifact is swapped for malware**. Security therefore does not end at source code: you must control the entire chain from JDK/toolchain through dependencies, builds, registries, and live deployments.

This lesson belongs to the **Java Application Security** chapter, within the scope of **Java 27 and related concepts**. All techniques are chosen to rely solely on currently applicable knowledge, avoiding deprecated plugins/extensibility or obsolete JDK security models. The aim is building a verifiable workflow rather than merely “running a scanner and seeing green.”

Three central questions:

1. **Which JDK, which patch level, and which publisher are we running?** — toolchain and runtime management.
2. **What components are we bringing into the application?** — inventory, dependency graph, Software Composition Analysis (**SCA**), Software Bill of Materials (**SBOM**).
3. **Is there proof the artifact was built from approved source and an approved pipeline?** — checksum/signature verification, provenance, CI/CD controls, and release permissions.

## 1. Viewing Supply Chain Security in Layers

An application typically crosses multiple trust points:

```mermaid
flowchart LR
    S["Source code + code review"] --> B["CI/build runner"]
    J["JDK + Maven/Gradle + plugins"] --> B
    D["Repository + direct/transitive dependencies"] --> B
    B --> A["JAR/container + SBOM + provenance"]
    A --> R["Artifact registry"]
    R --> P["Deployment runtime"]
    P --> M["Monitoring + updates"]
    M -. "Patches and re-verification" .-> S
```

Each link carries different risks:

| Link | Risk | Core Controls |
|---|---|---|
| JDK and JRE/runtime | Running an old patch level, wrong vendor, or wrong architecture | Inventory, update policy, verifying running binary/runtime |
| Direct libraries | Vulnerable versions or compromised maintainers | Source review, version policy, SCA, upgrade testing |
| Transitive libraries | Dangerous components buried deep in the dependency graph | Analyze **resolved** dependencies, SBOM, dependency management |
| Build plugins and build scripts | Arbitrary code executed during builds | Pin plugins and wrappers, review build logic, minimize runner privileges |
| Repositories/mirrors | Typosquatting, dependency confusion, substituted artifacts | Repository allowlists, namespace policy, checksum/signature verification |
| CI/CD | Leaked tokens, altered workflows, untrusted runners | Least privilege, branch protection, isolate untrusted PRs, short-lived credentials |
| Release | JAR/container mismatches source/release | Content digests, signing, provenance/attestations, verify at consumption |
| Production | Unupdated components, stale images still running | Runtime inventory, vulnerability monitoring, rollout/rollback |

A **validly signed dependency** can still contain vulnerabilities; a **dependency with no public CVE** can still contain malicious code. Multiple layers of defense are needed rather than a single indicator.

## 2. First, Know Which JDK You Are Running

Never conclude that production runs Java 27 simply because your IDE, `pom.xml`, or `build.gradle.kts` specifies Java 27.

Check the JDK on both build machines and runtime hosts:

```bash
java --version
javac --version
java -XshowSettings:properties -version
```

Minimum checks:

- **Feature version**: 27, 25, 21...; determines language/runtime features.
- **Update and build**: e.g., `27.0.1.1+4` differs from `27+...`. Two JVMs may both be Java 27 yet differ in patch level and fixed bugs.
- **Vendor/distribution**: Oracle, Eclipse Temurin, Amazon Corretto, Microsoft Build of OpenJDK...; identify the download source, update channel, support, and license for the **exact distribution**.
- **OS/architecture**: Linux/Windows/macOS, x64/AArch64, glibc/musl, container runtime.
- **Execution runtime**: `JAVA_HOME` and the CI JDK **do not prove** production images run the same binary.

### Self-Contained Example: Printing Java Runtime Details

Save as `RuntimeInventoryDemo.java`:

```java
public class RuntimeInventoryDemo {
    public static void main(String[] args) {
        Runtime.Version version = Runtime.version();

        System.out.println("Feature: " + version.feature());
        System.out.println("Runtime version: "
                + System.getProperty("java.runtime.version"));
        System.out.println("Java version: "
                + System.getProperty("java.version"));
        System.out.println("Vendor: "
                + System.getProperty("java.vendor"));
        System.out.println("Runtime name: "
                + System.getProperty("java.runtime.name"));
        System.out.println("Java home: "
                + System.getProperty("java.home"));
        System.out.println("OS: "
                + System.getProperty("os.name") + " / "
                + System.getProperty("os.arch"));

        if (version.feature() != 27) {
            System.err.println(
                    "Warning: runtime is not Java 27 feature release");
        }
    }
}
```

Run on JDK 27:

```bash
javac --release 27 RuntimeInventoryDemo.java
java RuntimeInventoryDemo
```

Actual output depends on the machine running it. Never write tests asserting that vendor, build number, or `java.home` matches the documentation example. `Runtime.version().feature()` only reports the **major feature**, not whether the runtime has received the **latest security patches**.

Record only necessary details in inventory/telemetry and protect the collection system: machine paths, hostnames, or environment configs can also be sensitive in some organizations.

## 3. JDK Update Cadence: Feature Releases, Patches, and LTS

Modern Java has periodic **feature releases** and **update releases** addressing bugs and security fixes. In real operations, track the **JDK branch supported by your vendor**, its update schedule, and support window.

**Illustrative timeline verified on November 27, 2026:**

- Java 27 was released on **September 15, 2026**; it is a feature release.
- Oracle's download page and consolidated release notes listed **JDK 27.0.1.1**, released **November 17, 2026**, at the time of verification.
- Oracle listed **JDK 25** as the nearest **LTS** branch at that time; Java 27 is not an Oracle LTS release.
- Support status, latest patches, and licensing terms **can vary across vendors and change over time**. Always verify your chosen distribution's official page before selecting a binary.

Accordingly, **`javac --release 27` does not ensure you are running JDK 27.0.1.1**, much less that the application is patched. The `--release` flag mainly restricts target API/language/bytecode at compile time; the production runtime is a separate artifact that must be updated and verified.

### Sensible Patching Policy

1. Monitor security advisories, release notes, and updates from the **specific vendor** you use.
2. Document the approved baseline: feature version, update/build, distribution, OS/arch, image digest.
3. Verify download source integrity, release artifacts, and signatures/checksums via trusted channels.
4. Run compatibility, regression, integration, performance, and security tests on updated releases.
5. Roll out in stages; support rollback **without reverting to a known-vulnerable release**.
6. Update **all** relevant environments: CI, developer machines, container/base images, production runtimes, batch jobs, and packaged `jlink` images.
7. Record deployment provenance and verify the actual version running post-rollout.

For urgent patches with active exploitation in the wild, maintain an emergency rollout path guided by risk assessment rather than waiting for a long-term feature upgrade cycle. Conversely, **do not assume an immediate major JDK bump is always required** if your vendor provides security updates for an applicable LTS branch.

## 4. Choosing a JDK Distribution and Verifying Binaries

OpenJDK builds from different vendors can all comply with Java SE 27 while differing in **commercial support, update release cadence, backported fixes, stability guarantees, and licensing**.

When approving a distribution, check:

| Criterion | Verification Questions |
|---|---|
| Official source | Which release channel, domain, and owning organization host downloads? |
| Signature/digest | Does the vendor publish SHA-256 hashes, signatures, or attestations? |
| Support | Until when does this branch receive updates; what is the advisory response SLA? |
| License | Does it permit commercial operation and container redistribution? |
| Platform | Are builds available for the exact OS/CPU, libc, architecture, and deployment target? |
| Patching process | How does the vendor announce patches and security changes? |
| Reproducibility | Can you trace the exact binary used for a given release? |

**Do not trust a binary just because its filename contains `jdk-27`.** Downloaded binaries must be checked against checksums/signatures obtained from an authenticated channel; record the **source of the checksum value** too. A hash published on the same compromised page or repository can be altered alongside the binary.

### Hashes Confirm Contents, Not Publisher Identity

Examples for computing SHA-256 on systems with standard tools:

```bash
# Linux or environments with sha256sum
sha256sum jdk-archive.tar.gz
```

On Windows PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\jdk-archive.zip
```

Compare against the **authenticated expected value from the vendor**. SHA-256 proves only that the file matches the expected digest; **if the expected digest came from an untrusted source, matching provides no authenticity guarantee**. When the vendor provides signatures, verify signer key/certificate identity and trust policy as well.

## 5. Discovering Direct and Transitive Dependencies

A `pom.xml` or `build.gradle.kts` reveals only part of what an application actually uses. Library A may pull in B → C; build plugins have their own dependencies; packaging may include additional runtime components.

```mermaid
flowchart TD
    P["Java 27 Application"] --> A["direct dependency: A"]
    P --> X["direct dependency: X"]
    A --> B["transitive dependency: B"]
    B --> C["transitive dependency: C"]
    X --> C
    P --> G["build plugins / annotation processors"]
    P --> R["JDK runtime / container base image"]
```

For security inventory, identify the **resolved versions** actually selected by the build, not merely declared versions:

- **Compile/runtime/test** dependencies can differ; scan both what ships in the artifact and what can execute in CI.
- **Transitive** dependencies can carry exploitable components even if the application never imports them directly.
- **Build plugins, annotation processors, and Gradle init/settings scripts** execute code during builds—a distinct attack surface from runtime JARs.
- **Shaded/fat JARs**, nested JARs, native libraries, container layers, and custom runtime images can cause source-only inventories to diverge from shipped artifacts.

A one-time scan does not replace tracking the inventory of released artifacts. Maintain traceability from **commit → build run → resolved dependencies → SBOM → artifact digest → deployment**.

## 6. Maven: Inspecting the Resolved Dependency Graph

In Maven, the list of direct `<dependency>` entries does not show **which artifact version won** after dependency mediation. `dependencyManagement`/BOMs control versions across components, yet do not make every version safe.

Common commands (assuming the project has configured and approved the Maven Wrapper and plugin versions):

```bash
./mvnw dependency:tree
./mvnw dependency:tree -Dscope=runtime
./mvnw help:effective-pom
```

On Windows, use `mvnw.cmd` instead of `./mvnw`. These commands are **instructional examples**, not executed while authoring this lesson.

Distinguish:

- `dependency:tree` shows Maven's resolved dependency graph, useful for tracing “did component C enter via A or B?”.
- `help:effective-pom` shows configuration after inheritance, profiles, and management, but **does not replace** the runtime resolved graph and packaged artifact inventory.
- Plugins, extensions, annotation processors, and files downloaded by custom scripts also need inventory—they may not appear completely in runtime reports.
- Dependencies marked `provided`/`test` are omitted from the packaged app yet **can still execute during build/test**. Do not ignore build-time code risks.

### Dependency Convergence and Upper-Bound Rules

Maven Enforcer provides current rules such as:

- `dependencyConvergence`: flags when the same artifact appears with **different versions along dependency paths**.
- `requireUpperBoundDeps`: requires the resolved version to be no lower than any transitive version constraint.
- `requirePluginVersions`: enforces explicit plugin version declarations.
- `requireReleaseDeps`: prevents `SNAPSHOT` dependencies in builds requiring stability.

These rules improve **predictability and compatibility**, not CVE scanning. `requireUpperBoundDeps` does not mean picking the latest version on Maven Central or proving the absence of security flaws.

Example of transitive risk:

```text
app
+-- lib-a:2.0
|   \-- parser-core:1.7
\-- lib-b:3.1
    \-- parser-core:2.2

Actual used version = result of Maven dependency mediation/management,
not the list of initial requests.
```

If a scanner alerts on `parser-core`, determine the **actual selected version**, the paths pulling it in, and which code paths use it. Forcing an arbitrary version upgrade can break binary compatibility; check release notes, APIs, and run tests.

## 7. Gradle: Dependency Insight and Locking Resolved State

Gradle provides tools to inspect specific configurations:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency org.example:parser-core --configuration runtimeClasspath
```

`org.example:parser-core` is an illustrative coordinate; substitute your project's `group:name`. `dependencyInsight` answers “why did Gradle choose this version?” and typically shows dependency constraints and conflict resolution.

### Locking Versions to Prevent Unexpected Changes

Kotlin DSL example in `build.gradle.kts`:

```kotlin
plugins {
    java
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(27))
    }
}

repositories {
    mavenCentral()
}

dependencyLocking {
    lockAllConfigurations()
}
```

With Gradle versions supporting these APIs, you can generate/update lock state when configurations resolve:

```bash
./gradlew dependencies --write-locks
```

Commit the Gradle-generated lock files (typically `gradle.lockfile` per project). In CI, normal builds will detect if resolution no longer matches the recorded lock state.

**Important notes:**

- Locking pins the **selected version**, not the JAR's bytes, publisher, or CVE status.
- `dependencyLocking { lockAllConfigurations() }` covers project configurations; it **does not automatically lock every buildscript/plugin classpath**. Control plugin versions, buildscript configurations, and any included builds separately.
- Avoid `SNAPSHOT`/changing versions in builds requiring reproducibility: the same coordinate can resolve to different bytes without a version change.
- `--write-locks` **intentionally mutates lock state**: use it only in reviewed upgrade PRs, never automatically in every normal CI build.
- When updating a group of components, follow Gradle's `--update-locks` workflow and review transitive changes too.

**JDK toolchain `languageVersion=27` does not pin vendor or update build.** In tightly controlled environments, pin the JDK source/provisioning image and verify the runtime version at release.

## 8. Verifying Dependency Integrity: Version Locks vs. Checksums and Signatures

Related but distinct concerns:

| Mechanism | Solves | Does Not Solve |
|---|---|---|
| Dependency version locking | Prevents resolved module versions from shifting unexpectedly | Bytes swapped inside an artifact at the same version |
| SHA-256 checksum verification | Detects when a downloaded artifact differs from a trusted hash | CVEs in the original artifact; publisher identity if hash is untrusted |
| Signature verification | Verifies artifact was signed by an accepted key/trust identity | Publisher accidentally signing buggy code or compromised signing key |
| SCA vulnerability scanning | Finds **known vulnerabilities** in components | Proving artifacts were not swapped or lack novel malware |
| SBOM | Lists components and relationships | Automatically proving security or authenticity |
| Build provenance/attestation | Links output to source, runner, and build process | Guaranteeing source/dependencies are bug-free |

### Gradle Dependency Verification

Gradle can verify **checksums and signatures** for resolved dependencies, including artifacts, metadata, and plugins. Initial metadata can be generated with:

```bash
./gradlew --write-verification-metadata sha256
```

Gradle writes results to `gradle/verification-metadata.xml`. Once configured properly with valid metadata, Gradle verifies artifacts on every build; `strict` mode is the default when verification is enabled.

**Bootstrap trap:** the command above records hashes of **whatever was just downloaded from the current repository/cache**. If an artifact was already tampered with beforehand, you can inadvertently “pin” the malicious file's hash! Therefore:

1. Bootstrap from trusted repositories and a clean environment.
2. Review diffs to `verification-metadata.xml` when adding or upgrading dependencies.
3. Cross-check new hashes/keys against independent authenticated sources where possible.
4. Commit reviewed metadata to version control.
5. Never automatically run `--write-verification-metadata` and commit it in regular CI builds.
6. Never disable verification project-wide simply to bypass an uninvestigated failure.

Gradle supports signature verification and trusted key configuration per official documentation. To enable both:

```bash
./gradlew --write-verification-metadata pgp,sha256
```

Signatures have value only when **the exact signer key identity is trusted**; fetching any public key by ID does not prove the signer is the intended publisher. Never use MD5/SHA-1 as a basis for modern integrity checks when SHA-256/SHA-512 are available.

### Limits of Verification

Gradle verifies components resolved through its dependency resolution system; it does not automatically verify files fetched via `curl` in custom scripts, external tool binaries, container layers, or internally generated artifacts. Extend integrity policies across the entire pipeline.

## 9. SCA: Informed Scanning for Known Vulnerabilities

**Software Composition Analysis (SCA)** matches a dependency inventory against advisory/vulnerability databases and affected version conditions. Scan findings can include **CVEs**, severity ratings, affected ranges, dependency paths, and fixed versions.

Common sources and signals:

- **Vendor advisories** and release notes for the JDK, frameworks, and libraries.
- **OSV** or ecosystem advisory databases for package/version matching.
- **NVD/CVE** for vulnerability identifiers and details.
- **CISA Known Exploited Vulnerabilities (KEV)** to identify flaws **actively exploited in the wild**.
- **FIRST EPSS** to estimate the probability a CVE sees observed exploitation in the **next 30 days**; EPSS does not measure impact on your specific application.

### Example: OWASP Dependency-Check

OWASP Dependency-Check provides scanners for Java/Maven/Gradle and other ecosystems. With Maven, you can bind the plugin to a lifecycle phase or run `dependency-check:check` after **pinning an approved plugin version**.

Example command once the Maven plugin is properly configured in the POM:

```bash
./mvnw dependency-check:check
```

This plugin relies on external vulnerability/advisory data (including NVD) and needs controlled data updates. In production CI:

1. **Pin scanner versions**; monitor updates to the scanner itself.
2. Use fresh vulnerability feeds with an appropriate mirror/cache strategy for provider outages.
3. Define explicit **build-failure policies**; do not assume every scanner fails cleanly by strict CVSS thresholds out of the box.
4. Review false positives and false negatives; verify coordinates, versions, and environment context.
5. Record suppressions with **justification, owner, and expiration date**, never blanket-disabling findings.
6. Archive reports linked to commit/build/SBOM for auditability.

**Warning:** Dependency-Check relies on accurate JAR/POM metadata matching. If metadata/repository sources are unavailable, reports can become inaccurate; a scan showing “0 findings” against stale vulnerability data **does not prove the application is secure**.

### CVSS, KEV, and EPSS Do Not Replace Each Other

- **CVSS** describes technical severity under scoring criteria, not the probability of exploitation in your network.
- **KEV** indicates evidence of real-world exploitation; it is a high-priority signal.
- **EPSS** is a predicted 30-day exploitation probability, not an impact score or proof that your environment is affected.
- **Application context** decides whether a flaw is reachable/exploitable, what data is exposed, whether it is Internet-facing, and what mitigations already exist.

Remediation decisions should synthesize all signals; avoid mechanical rules like “fix only CVSS ≥ 9” while ignoring lower-scored flaws that are actively exploited on an exposed path.

## 10. Triaging and Fixing Vulnerabilities by Risk

Thousands of uncategorized alerts quickly become ignored “alert debt.” Design a triage workflow:

```mermaid
flowchart TD
    A["New SCA / advisory"] --> B["Confirm actual component + version"]
    B --> C{"Relevant to artifact / runtime?"}
    C -- "No" --> D["Document rationale and evidence"]
    C -- "Yes" --> E["Assess KEV/EPSS/CVSS + exposure + reachability"]
    E --> F{"Suitable patch available?"}
    F -- "Yes" --> G["Upgrade version, test, release"]
    F -- "No" --> H["Time-bound mitigation + owner + replacement plan"]
    G --> I["Rescan SBOM / released artifact"]
    H --> I
```

When handling a finding:

1. **Verify identity:** confirm exact `group:artifact:version`, hash, scope, and real package vs. misidentification.
2. **Verify applicability:** is the JDK version/runtime or library actually in the deployed artifact? Is it shaded, disabled by module/feature flags, or on an unreachable code path?
3. **Determine exposure:** Internet-facing endpoints, untrusted input, process privileges, exposed secrets/data.
4. **Prioritize:** KEV/exploit activity, EPSS, CVSS, business impact, system criticality, existing controls.
5. **Choose remediation:** upgrade to a fixed version, apply vendor backports, remove the dependency, swap libraries, isolate the feature, or apply temporary mitigations.
6. **Test:** API/binary compatibility, regression, integration, security tests; diff dependency graphs before/after.
7. **Release:** build fresh artifacts from a trusted pipeline, verify digests and SBOMs, roll out with monitoring.
8. **Confirm:** inventory live workloads running the new release and re-verify the finding; never close tickets merely at “POM updated.”

If no patch exists, never turn suppressions into permanent solutions. Record **owner, risk-acceptance decision, expiration/review date, and re-evaluation criteria**. Mitigations like a WAF or feature flag reduce risk without removing the vulnerable component from the artifact.

## 11. SBOM: Inventory of the **Built Product**

A **Software Bill of Materials (SBOM)** lists software components and their relationships, answering: “Which dependencies are inside release X?”. Common standard formats include **CycloneDX** and **SPDX**.

An SBOM can include:

- Component names/versions/identities, such as Maven `group:artifact:version` or package URL (`purl`).
- Direct and transitive components and dependency relationships.
- Component/artifact hashes when collected by the tool.
- Supplier, license, and related metadata.
- BOM generator identity, timestamp, and version to assess data trustworthiness.

**Do not confuse two concepts sharing the word “BOM”:**

| BOM Type | Function |
|---|---|
| **Maven BOM** | A `dependencyManagement` POM aligning/selecting dependency versions at build time |
| **Software Bill of Materials** | An inventory describing **which components were included** in a concrete product/build |

Importing a Maven BOM **does not create a security SBOM**. Conversely, an SBOM does not enforce version constraints during builds.

### Binding SBOMs to Specific Artifacts

A standard pipeline might emit:

```text
release-2026-11/
  application.jar
  application.jar.sha256
  application.cdx.json
  provenance.intoto.jsonl
  release-manifest.json
```

This is an **illustrative directory tree**, not real files created in this lesson. In real deployments, the manifest must bind artifacts and accompanying documents via **content digests**; timestamps or paths alone are insufficient. Publish SBOMs alongside or directly linked to the exact artifact/version they describe.

### Limitations of SBOMs

- An SBOM **does not** prove packages lack vulnerabilities.
- An SBOM produced by a compromised pipeline can be incomplete or falsified; verify creation identity/provenance.
- An SBOM built solely from source resolution can miss shaded JARs, native binaries, dynamically loaded code, and container/JDK image packages.
- For multi-module, multi-architecture, or multi-profile builds, know **which artifact variant an SBOM describes**.
- License fields in SBOMs aid compliance management, yet compliance does not equal security.

## 12. Generating a CycloneDX SBOM for a Maven Project

CycloneDX provides a Maven plugin supporting per-module BOMs and **aggregate BOMs** for multi-module projects. Current goals:

- `makeBom`: generates an SBOM for a single Maven module.
- `makeAggregateBom`: generates an aggregated SBOM at the reactor root across module dependencies.
- `makePackageBom`: targets `war`/`ear` packages.

**Illustrative** `pom.xml` configuration for a multi-module project:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.cyclonedx</groupId>
      <artifactId>cyclonedx-maven-plugin</artifactId>
      <!-- Select and pin an approved release version -->
      <version>PINNED_PLUGIN_VERSION</version>
      <executions>
        <execution>
          <phase>package</phase>
          <goals>
            <goal>makeAggregateBom</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

**Before use**, replace `PINNED_PLUGIN_VERSION` with an **approved stable release version** and check Maven/JDK compatibility. The snippet illustrates plugin structure rather than a complete copy-pasteable POM. When fully configured, the plugin runs during the appropriate build phase. Consult plugin docs for output paths, formats, and multi-module settings.

Post-SBOM workflow:

1. Inspect the JSON/XML and verify critical dependencies, including transitive ones.
2. Cross-check against the packaged artifact and resolved dependency graph.
3. Add container/runtime inventory if the software ships as a container or custom JDK image.
4. Store the SBOM next to the artifact digest and provenance attestation.
5. Use the SBOM for post-release advisory monitoring, not only build-time scans.

Gradle also has CycloneDX/SBOM plugins; pick a tool fitting your project, **pin the plugin version**, and verify the plugin artifact itself. Never assume a single Maven/Gradle command shares identical configuration or output across all plugin versions.

## 13. Provenance and SLSA: Knowing **Where and How** an Artifact Was Built

**Provenance** is verifiable evidence of an artifact's origin and build process—such as source revision, builder identity, build invocation, and subject digest. It answers: “Did this JAR/container genuinely come from the approved pipeline?”.

```mermaid
flowchart TD
    SRC["Reviewed Git commit"] --> CI["Builder in CI"]
    DEP["Controlled dependencies"] --> CI
    TOOL["Pinned JDK + build tool"] --> CI
    CI --> ART["Artifact with SHA-256 digest"]
    CI --> PROV["Build provenance / attestation"]
    ART --> V["Verifier at release/deploy"]
    PROV --> V
    POL["Policy: repo, branch, runner, workflow, identity"] --> V
    V --> GO{"Matches subject digest + trust policy?"}
    GO -- "Yes" --> DEPLOY["Allow deployment"]
    GO -- "No" --> STOP["Reject and investigate"]
```

Under **SLSA v1.2 Build Track**, levels raise tamper-resistance and verifiability:

| Build Level | Focus per Specification |
|---|---|
| L0 | No SLSA guarantees |
| L1 | Provenance exists documenting the build |
| L2 | Signed provenance generated by a hosted build platform |
| L3 | Hardened build platform strengthening resistance to tampering during builds |

SLSA also defines a separate **Source Track**; do not call Build levels a certificate that “all source code is completely clean.” A SLSA level does not eliminate CVEs, malicious dependencies, or logic flaws.

### Verifying Provenance Properly

When verifying an attestation/provenance, check all of these together:

1. **Subject digest** matches the exact digest of the artifact about to be deployed.
2. **Signer/issuer or builder identity** is within the organization's approved trust policy.
3. **Source repository + commit** match reviewed source and an official release tag.
4. **Build workflow** matches the approved definition, path, and version.
5. **Provenance was generated by a trusted environment** protected from untrusted PR workflows.
6. **Timestamps, input dependencies, and invocation details** satisfy audit requirements if present.

**Never trust a `provenance.json` file simply because it sits beside an artifact.** If an attacker can swap both the JAR and a self-asserted JSON file, the metadata proves nothing. You need a signature or attestation verified against an independent trusted identity/root.

Tools like Sigstore/cosign can sign and verify artifacts/attestations under specific workflows. However, **verification commands must enforce expected identity/issuer and digest**, not merely check that “some signature exists.”

## 14. Java 27 Example: Verifying SHA-256 Before Using an Artifact

The JDK provides `MessageDigest` and `HexFormat` to compare an artifact's bytes against a **SHA-256 digest from a trusted channel**. The standalone example below requires no external libraries.

Save as `VerifyArtifactDemo.java`:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.HexFormat;

public class VerifyArtifactDemo {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java VerifyArtifactDemo <path> <trusted-sha256-hex>");
        }

        Path artifact = Path.of(args[0]);
        byte[] expected = HexFormat.of().parseHex(args[1]);

        if (expected.length != 32) {
            throw new IllegalArgumentException(
                    "SHA-256 must be exactly 32 bytes (64 hex characters)");
        }

        MessageDigest sha256 = MessageDigest.getInstance("SHA-256");

        try (InputStream input = Files.newInputStream(artifact)) {
            byte[] buffer = new byte[8_192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                sha256.update(buffer, 0, count);
            }
        }

        byte[] actual = sha256.digest();
        if (!MessageDigest.isEqual(actual, expected)) {
            throw new SecurityException(
                    "Artifact does not match approved SHA-256");
        }

        System.out.println("SHA-256 matches trusted digest");
    }
}
```

Compile with JDK 27:

```bash
javac --release 27 VerifyArtifactDemo.java
```

To practice, create a test file yourself and obtain its digest from an **independently trusted source**. Replace `<path>` and `<trusted-sha256-hex>` with real values when running; do not run literal placeholders.

**Security limitation of the example:** hash comparison protects **integrity only against a known digest**. If an attacker can alter both the file and the hash string supplied to the program, the check succeeds for the malicious file. It **does not** verify publisher origin or build policy; authenticity requires trusted signatures/provenance.

## 15. JAR Signing and Artifact/Container Signing

The JDK includes `jarsigner` to verify JAR signatures:

```bash
jarsigner -verify -verbose -certs library.jar
```

This command has security value only when:

- The JAR is actually signed and the signature is valid under permitted algorithms.
- Signatures cover all entries requiring protection.
- The signer's certificate/public key is checked against an **approved trust identity**.
- Warnings about certificate chains, algorithms, timestamps, signers, or signature scope are addressed.

You can pass `-strict` to turn severe warnings into errors per the tool's contract, though never treat “tool exited 0” as a substitute for a trust policy. **An arbitrary signer successfully signing a JAR does not mean it is the right publisher.**

For container images, signatures must bind to the **specific image digest**, not mutable tags. Verify signatures/provenance before deploying and block images from unapproved registries or identities. A JAR hash and a container digest are **two separate artifact identities**: a valid JAR inside a base image carrying an unpatched JDK still leaves the product exposed.

## 16. Reproducible Builds Detect Differences, Not Automatic Safety

A **reproducible build** aims to produce **identical byte output** from identical source, toolchain, and inputs under controlled conditions. This supports auditing and spotting discrepancies between an expected artifact and a vendor-supplied artifact.

Sources of divergence:

- Timestamps and entry ordering in JAR/ZIP archives.
- Build timestamps, build numbers, or host metadata embedded in outputs.
- Dependencies changing bytes under the same version, or `SNAPSHOT`/changing modules.
- Differing JDK, vendor, build tool, or plugin versions.
- Locale, timezone, encoding, and filesystem traversal order.
- Code-generating plugins or annotation processors with non-deterministic state.

A reproducible build **is not automatically a safe build**: if a backdoor was planted in source code, two people rebuilding the same backdoor will produce matching digests. Conversely, a build failing byte-for-byte reproducibility **does not automatically prove an attack**—investigate the cause of variance.

When verifying releases:

1. Pin source commit, JDK distribution/update/build, Maven/Gradle/plugin versions, and dependency graph.
2. Eliminate non-deterministic inputs and downloads outside dependency management.
3. Enable toolchain reproducible-archive support where available.
4. Build in a clean, controlled environment and compare output digests.
5. Investigate any byte diff under clear release policies; retain build evidence.

Combining reproducibility with provenance and artifact signing yields stronger assurance than any single control alone.

## 17. Protecting Download Sources: Dependency Confusion, Typosquatting, and Repository Shadowing

Not every supply chain attack needs a CVE. Attackers can try introducing a **confusingly named new package** into the dependency graph or replacing artifacts via repository configuration.

Three classic scenarios:

| Risk | Description | Defense |
|---|---|---|
| **Typosquatting** | Using coordinates resembling a popular library, off by a few characters | Carefully review exact coordinates, namespaces, and owners |
| **Dependency confusion** | An internal package name matches a public one; the resolver may pick the public source | Repository routing policy, internal namespace control |
| **Repository shadowing** | A prioritized repository serves an artifact with the same coordinates as the intended one | Allow only approved repositories; verify checksums/signatures/identities |

Suppose an organization uses internal coordinates `com.company.platform:auth-core`. If a public repository hosts an artifact with matching coordinates, **repository ordering, mirror setup, and resolution rules** can cause the wrong artifact to be fetched. Claiming matching package names on public registries is not a complete defense on its own.

Controls:

- Declare a **repository allowlist**; restrict adding new repositories in submodules or unreviewed scripts.
- Use an internal repository manager/mirror with controlled routing and publish permissions.
- Apply content filters, exclusive repository mappings, or namespace policies supported by Maven/Gradle and organizational tooling.
- Never allow an arbitrary repository to “shadow” approved internal artifacts.
- Verify dependency hashes/signatures and review any artifact whose source changes.
- Monitor for newly published packages whose names resemble internal or popular packages.

Even over HTTPS to Maven Central, evaluate **which packages** and **which publisher identities** are actually permitted. TLS protects transport to the repository; it does not prove every package hosted there is trustworthy.

## 18. Securing Maven/Gradle Wrappers and Build Toolchains

Wrappers are commonly committed to repositories to standardize tool versions. Because wrappers can download **build tool distributions and/or bootstrap code**, they are themselves an attack surface.

### Maven Wrapper

Per Apache Maven Wrapper documentation, `.mvn/wrapper/maven-wrapper.properties` can contain checksum properties:

```properties
distributionUrl=https://repo.example.com/maven/apache-maven.zip
distributionSha256Sum=PINNED_TRUSTED_SHA256_HEX
wrapperSha256Sum=PINNED_TRUSTED_WRAPPER_SHA256_HEX
```

This illustrates **property structure**, not real URLs or checksums. Use the right distribution version and a verified digest from an approved source. `wrapperSha256Sum` applies when the chosen wrapper type uses/downloads `maven-wrapper.jar`.

Never treat an unauthenticated internal mirror as “automatically trusted” for new artifacts merely because its URL is on the corporate network. Mirrors, repository managers, and their admin accounts must also be hardened.

### Gradle Wrapper

The Gradle Wrapper consists of scripts, distribution properties, and potentially `gradle-wrapper.jar`. During reviews:

- Inspect changes to `gradle/wrapper/gradle-wrapper.properties` and the bootstrap JAR.
- Pin the Gradle distribution and enforce its checksum via supported wrapper settings.
- Never auto-accept wrapper changes in untrusted PRs.
- Upgrade wrappers through official workflows and review generated files.
- Ensure the selected Gradle version supports JDK 27; a new Java release does not mean older Gradle/Maven versions run on it cleanly.

No version lock suffices if the **build tool itself is altered** or a plugin able to run arbitrary code is compromised. Pin and verify tooling too, not just runtime libraries.

## 19. CI/CD: Where Dependencies Become Executable Code

Build scripts, plugins, test runners, and annotation processors execute with the **build runner's** permissions. Thus, a malicious build-time dependency can exfiltrate secrets, alter outputs, or publish tainted artifacts even if the runtime application never loads that JAR.

Current controls:

1. **Least-privilege tokens:** source-read access for normal builds; grant publish permissions strictly to release jobs.
2. **Short-lived credentials:** prefer identity federation/OIDC or short-lived tokens where supported; never hardcode passwords/PATs in repos.
3. **PR isolation:** code from forks or untrusted pull requests never runs with production secrets or release registry write access.
4. **Branch/tag protection:** releases occur only from reviewed refs with approvals and change control.
5. **Pinned build actions/images:** avoid floating tags on sensitive actions; verify source/commit digests per CI capabilities.
6. **Ephemeral runners:** reduce cross-build contamination; scope cache keys/permissions and verify integrity.
7. **Repository policy:** block unapproved repositories and scan every new dependency.
8. **Separation of duties:** isolate build from release/signing privileges, verifying artifact digests and provenance.
9. **Secure logs:** never print secrets, auth tokens, private keys, or sensitive config files in logs/reports.
10. **Response plan:** be ready to revoke tokens, lock workflows, halt releases, and identify affected releases if a runner or dependency is compromised.

**Never sign artifacts with a static private key inside a runner that can execute untrusted PR code.** When using a signing service/KMS, only authenticated/approved jobs may sign the **exact built digest**, with full audit trails.

## 20. Final Runtime: Base Images, `jlink`, and Production Environments

A Java 27 app can have completely clean source and dependencies yet still run on an **outdated JDK build inside its container**. Updating developer workstations or CI toolchains alone is insufficient.

Deployment forms requiring distinct inventory:

| Deployment Form | Components to Track |
|---|---|
| `java -jar app.jar` on a host | Actual `java` in `PATH`/service launcher, vendor, update, OS |
| Container with JDK/JRE | Base image digest, embedded JDK runtime, OS packages |
| Custom runtime image via `jlink` | Exact JDK build used to link, packaged modules/patches |
| Native executable or `native-image` from non-JDK toolchains | Product-specific runtime/stdlib/toolchain; dedicated patch process |
| Serverless / scheduled jobs | Platform runtime or custom image, rollout timestamp |
| Desktop/user-installed Java apps | Installer/updater and bundled runtime |

### Custom `jlink` Runtimes Do Not Auto-Patch

If you used `jlink` to package needed JDK modules, that image embeds the **JDK runtime from build time**. Updating the JDK on a developer machine **does not change bytes inside old images**. Rebuild the image from the patched JDK, generate a new artifact/digest/provenance, and redeploy.

```bash
# Illustrates module inventory tools; not a vulnerability scanner.
java --list-modules

# Inspect static module dependencies of a JAR at the bytecode level.
jdeps --print-module-deps application.jar
```

`jdeps` analyzes static/module dependencies; it **does not check CVEs or prove safety**. Applications loading libraries via reflection, plugins, or JNI can still harbor dependencies absent from static analysis. Combine with SBOMs and final artifact inspection.

### Never Use Security Manager to Sandbox Plugins

Starting in **JDK 24**, the Java Security Manager was **permanently disabled**. In Java 27, `java.security.policy` or enabling `SecurityManager` is no longer an available sandboxing option. **JPMS `exports`/`opens` also do not isolate malicious code from OS privileges.**

If you must execute build plugins or code from untrusted sources, use **process/container/VM isolation, least-privilege OS accounts, network egress controls, and bounded resources**, instead of expecting a plugin inside the same JVM to be blocked from I/O by `SecurityManager`.

## 21. A Verifiable Java 27 Release Workflow

A pipeline does not have to be perfect on day one, but it must define **evidence at each stage** and release-rejection gates.

| Stage | Checks | Output Evidence |
|---|---|---|
| 1. Source review | Branch protection, reviewers, secret scanning, build-logic review | Approved commit/PR |
| 2. Provision | JDK vendor/update/build; Maven/Gradle wrapper; runner image | Toolchain identity/digest |
| 3. Resolve | Repository allowlist; transitive graph; lock & verification metadata | Dependency graph and lock state |
| 4. Build/test | Compile, unit/integration, regression, hardening, quality gates | Logs and test reports |
| 5. SCA | Scan with fresh advisory data, triage findings | Report and risk decisions |
| 6. SBOM | Generate manifest for exact shipped artifact/variant | SBOM JSON/XML bound to digest |
| 7. Sign/provenance | Generated from approved identity/runner, sign/attest | Signature, provenance, source commit |
| 8. Publish | Upload by digest, restricted publish permissions | Registry record/audit |
| 9. Deploy | Verify artifact digest, signer, provenance policy, release approval | Deployment record |
| 10. Monitor | Workload inventory, KEV/advisory tracking, patch rollouts | Live running version state |

Key **gates** to define explicitly:

- Never build releases with a toolchain/JDK outside the approved vendor or patch baseline.
- Never accept dependency checksum/signature mismatches without investigation.
- Never sign/publish from untrusted PRs or jobs lacking required approvals.
- Never deploy artifacts whose digest/provenance mismatches an approved release.
- For known vulnerabilities: prioritize by risk, specify build-blocking thresholds, and enforce time-bound exception workflows.
- If advisory feeds fail to update, report **scanner/data unavailable** clearly rather than reporting “0 CVEs.”
- Retain enough records to trace any deployed binary back to the commit, toolchain, dependencies, and pipeline that built it.

### Distinguish “Release Succeeded” from “Production Patched”

Merging a Maven/Gradle version-bump PR **does not mean** workloads are running the updated library. Building a new release JAR **does not mean** container images were rebuilt with a patched JDK. Having a signed image in the registry **does not mean** live environments switched image digests.

Close a finding only when deployment inventory and checks verify the system is in the target state, or when a valid risk acceptance exists.

## 22. Real-World Scenario: Vulnerability Found in a Transitive Dependency

Suppose a Java 27 API service uses `report-core`. A new SCA report flags a vulnerability in `json-parser` pulled in transitively by `report-core`:

```text
order-service
  \-- report-core:4.2
        \-- json-parser:2.3   <-- new advisory reported

Goal: identify deployed version, impact,
upgrade safely, and prove the patch reached production.
```

Response workflow:

**Step 1 — Identify affected deployments.** Check build IDs, artifact digests, SBOMs, and running instances. Never search only the latest source branch.

**Step 2 — Locate the transitive path.** Run `mvn dependency:tree` or `gradle dependencyInsight` on the exact source/configuration of the deployed build. Check for multiple paths pulling in `json-parser` or shaded copies.

**Step 3 — Verify the advisory.** Check affected versions, fixed versions, trigger conditions, and exploit evidence. Review KEV/EPSS/service exposure; record results with timestamps. Misidentified findings must be resolved with evidence rather than arbitrary suppressions.

**Step 4 — Plan remediation.** Prefer upgrading `report-core` to a compatible version that resolves the issue. If overriding `json-parser` directly, test binary/API compatibility and check release notes; never assume higher versions are automatically safe or compatible.

**Step 5 — Build and verify.** Regenerate the resolved dependency graph, review lock/verification metadata, run tests, scan, and emit a new SBOM. Sign the new artifact only in a trusted pipeline; preserve digest/provenance.

**Step 6 — Roll out and confirm.** Deploy the new image to all target instances, monitor errors, and verify exact running image digests/runtime components. Avoid rolling back to vulnerable images unless risk is explicitly accepted.

**Step 7 — Post-patch follow-up.** Check other systems sharing the component, update asset inventories, and refine future alerts. Preserve the trace from advisory → decision → patch → build → deployment.

If no upstream fix exists yet, you may need to disable the vulnerable feature, apply a vendor backport, or isolate temporarily. Record **owner, review deadline, and scope limits of the mitigation**.

## 23. When Supply Chain Compromise Is Suspected

Upon spotting a checksum mismatch, unexpected new plugin, leaked runner secret, or release failing provenance, respond as a **security incident**, not merely by tweaking `pom.xml` and rebuilding.

Priority steps:

1. **Halt publishing/deploying** unverified artifacts; isolate suspect runners or registry tokens.
2. **Preserve evidence**: CI logs, commits, workflow changes, dependency metadata, lockfiles, binary hashes, provenance, audit logs, and timestamps.
3. **Determine scope**: which builds, artifacts, and deployments shared the affected toolchain, plugin, cache, or credentials?
4. **Revoke/rotate credentials** and lock down untrusted publish paths per incident response plan.
5. **Rebuild from a clean environment** with verified toolchain/dependencies; issue fresh digests and provenance.
6. **Inspect affected runtimes**: anomalous access, egress, secret reads, downloaded artifacts, and execution behavior.
7. **Notify per policy**, conduct post-incident review, add preventive controls, and update monitoring.

In particular, if a malicious build dependency ran inside CI with access to production secrets, **upgrading the dependency version does not make exposed secrets safe again**. Remediate compromise scope and rotate affected credentials accordingly.

## 24. Common Misconceptions and Process Errors

### 24.1. “Running Java 27” Means Fully Patched

False: `feature=27` does not specify the running update, build, or vendor. Read the actual production runtime version and compare against the distribution's patch advisories.

### 24.2. “Zero CVEs” Means the Artifact Is Safe

False: advisory feeds lag or miss issues, malicious packages may lack CVEs, and scanners can misidentify packages. Combine inventory, integrity, provenance, and review.

### 24.3. “Having a Lockfile” Means JARs Cannot Be Swapped

False: lockfiles typically pin versions, not byte contents. Pair with checksum/signature verification against trusted sources.

### 24.4. “Computing Hashes in CI” Proves Integrity by Itself

False: if the same compromised pipeline can alter both the artifact and the hash, self-comparison proves nothing. You need a trust root and independent verification before deployment.

### 24.5. “Signed” Means From the Right Publisher

False: you must verify signer identity, certificate/issuer, algorithm, scope, and policy. An attacker can sign an artifact with their own key.

### 24.6. “Using a Maven BOM” Means We Have an SBOM

False: Maven BOMs manage build versions; SBOMs inventory the components of a built product. Generate/inventory the actual artifact.

### 24.7. “Updated Source” Equals “Patched Production”

False: you must build, package, sign, deploy, and confirm the live deployed digest/runtime version.

### 24.8. Ignoring Build Plugins Because They Don't Ship to Runtime

Build plugins execute code and can access runners and secrets. Govern toolchains, plugins, actions, scripts, and CI permissions.

### 24.9. Always Running Scanners Offline with Stale Data

Outdated scans miss new advisories. Monitor feed freshness, update failures, and fail-closed behavior when feeds are unreachable.

### 24.10. Suppressing Alerts Indefinitely

Indefinite suppressions/exceptions hide emerging risks. Always record rationale, owner, evidence, expiration, and periodic reviews.

### 24.11. Running Untrusted PR Builds with Release Tokens

A malicious dependency or script in a PR can execute on the runner and steal credentials. Separate privileges, isolate PRs, and release only through controlled workflows.

### 24.12. Using `SecurityManager` from Old Java Guides to Isolate Plugins

This is invalid on Java 27 because the Security Manager was disabled in JDK 24. Use process/OS/container/VM isolation instead.

## 25. Security Pipeline Testing Matrix

Do not test only the “happy path.” Add **negative tests** proving the pipeline **rejects** policy violations.

| Scenario | How to Simulate in Test Environment | Expected Outcome |
|---|---|---|
| Wrong JDK feature | Run inventory on a non-Java-27 runtime | Flags baseline mismatch if policy requires 27 |
| Java 27 with stale patch | Use test image with `java.runtime.version` below baseline | Policy warns/blocks per approved threshold |
| Transitive dependency version drift | Modify config so resolution diverges from lockfile | Gradle lock / CI detects drift |
| Artifact bytes modified | Copy test JAR and alter a byte in the **test file** | SHA-256 verification fails and rejects |
| Digest “generated from the same tampered file” | Use fresh hash of modified file | Demonstrates why independent trusted digests are required |
| Missing checksum in dependency verification | Add test package absent from approved metadata | Build fails verification under strict policy |
| Scanner loses CVE feed access | Point to an unreachable test mirror | Reports “scanner unavailable/stale”, never “0 vulnerabilities” |
| SCA false positive | Use test advisory with mismatched version/identity | Triage logs evidence; suppression has owner/expiration |
| SBOM mismatches artifact | Pair an SBOM from a different build | Gate detects mismatch at manifest/subject binding |
| Provenance from untrusted builder | Sign test attestation with non-allowlisted identity | Verification policy rejects despite mathematically valid signature |
| Artifact digest differs from attestation | Swap test artifact while keeping old provenance | Gate blocks deployment |
| Untrusted PR | Run test workflow without production secrets | Denied signing/publishing rights |
| Unauthorized repository added | Add non-allowlisted repo in test branch | Review/build policy rejects |
| Build with stale base image | Run inventory on test image flagged outdated | Requires rebuild/redeploy on approved image |
| New runtime JAR but old deployment | Leave test canary/instance on old digest | Inventory flags unpatched instance |

Never plant real malware or read real production credentials in tests. Supply-chain tests should use **benign artifacts, test repositories, and isolated environments**.

### Negative Verification Matters More Than “Feature Enabled” Logs

A log line saying `"dependency verification enabled"` is not enough. Prove that swapping a verified test artifact with mismatching bytes causes the build to **fail**, and that provenance with an invalid signer/build identity causes deployment to **be rejected**.

Likewise, SCA must distinguish **real zero findings** from **broken scanners**, never reporting “no vulnerabilities” just because advisory data failed to download.

## 26. Practice Exercises

**Exercise 1 — JDK inventory.** Run `RuntimeInventoryDemo` in both a development environment and a test container. Compare `feature`, `java.runtime.version`, `java.vendor`, `java.home`, and architecture. Explain why `javac --release 27` does not control the runtime image.

**Exercise 2 — Dependency graph.** In a sample Maven or Gradle project, print the `runtimeClasspath`/runtime scope tree. Pick one transitive library, trace which direct dependency pulls it in, and explain why the actual version can differ from the indirectly declared version.

**Exercise 3 — Gradle locking.** Enable `dependencyLocking`, generate locks with `--write-locks`, and commit to a test branch. Alter a dependency and observe build behavior against the old lockfile. Explain when lock states should be updated under review.

**Exercise 4 — Integrity verification.** Create a test text file, save its verified SHA-256, and run `VerifyArtifactDemo`. Modify the file to observe failure. Then compute a new hash and explain why “new hash matches new file” does not prove authenticity.

**Exercise 5 — SCA and triage.** Run a configured dependency scanner on a test project. Pick one finding, verify package/version, affected range, dependency path, KEV/EPSS/exposure, and remediation plan. Write a risk decision with an owner and deadline, even if concluding it is a false positive.

**Exercise 6 — SBOM.** Generate a CycloneDX SBOM for a multi-module test project. Inspect direct/transitive components and note which plugins or runtime dependencies might be absent from the app SBOM. Explain how to bind the SBOM to the artifact digest.

**Exercise 7 — Provenance policy.** Design a gate requiring artifact digest, source repo/commit, builder identity, and release workflow to match an allowlist. Create two mock attestations: one valid and one with a mismatched source/build identity. Define rejection conditions.

**Exercise 8 — Base image / JDK patch.** Describe how to rebuild a container or `jlink` custom runtime after a JDK vendor releases a security update. Define steps confirming production runs the new image digest.

**Exercise 9 — Incident scenario.** Suppose a Maven/Gradle plugin publisher account is compromised and a malicious plugin ran in CI. Write a plan to identify affected builds, assess secret exposure, revoke credentials, re-release, and preserve evidence.

**Exercise 10 — Fail-closed testing.** Design a test triggering a dependency checksum mismatch or provenance signer mismatch in a simulated environment. Confirm the pipeline blocks release rather than merely emitting a warning.

## 27. Java 27 Supply Chain Security Checklist

### Runtime and Toolchain

- [ ] Inventoried the **actual runtime** (vendor, feature/update/build, OS/arch) across all workloads?
- [ ] Tracking patches/advisories and support timelines for the chosen JDK distribution?
- [ ] Updated container/base images, `jlink` images, batch jobs, and CI runners as well?
- [ ] Verified JDK binary checksums/signatures against trusted sources?
- [ ] Pinned, reviewed, and verified Maven/Gradle wrappers and plugin versions?
- [ ] Avoided the obsolete `SecurityManager` sandbox and designed proper isolation?

### Dependencies and Scanners

- [ ] Inventoried **direct, transitive, runtime, build plugins, and annotation processors**?
- [ ] Applied repository allowlists/namespace policies to reduce dependency confusion?
- [ ] Enabled suitable dependency version locking and artifact verification?
- [ ] Avoided floating/changing versions in release builds without explicit policy?
- [ ] Configured SCA with up-to-date advisory feeds and explicit alerts when feeds are unreachable?
- [ ] Prioritized findings by KEV/EPSS/CVSS **plus application context**, not scores alone?
- [ ] Recorded suppressions/exceptions with owner, rationale, evidence, and review dates?
- [ ] Tested compatibility and re-scanned after updating transitive dependencies?

### Artifacts, CI/CD, and Production

- [ ] Generated SBOMs for **released artifacts/variants**, including container/image components?
- [ ] Bound and stored SBOMs, artifact digests, and provenance with each release?
- [ ] Verified signatures/provenance against approved signer/builder identities, sources, and workflows?
- [ ] Isolated untrusted PRs from secrets and release permissions?
- [ ] Enforced least privilege and audit logging on build runners/caches, registries, and KMS/signing services?
- [ ] Configured gates to fail on digest/signature/provenance mismatches rather than only warning?
- [ ] Capable of tracing any release from deployed image back to build, source, JDK, and dependencies?
- [ ] Planned rollbacks/incident response without reverting to known-vulnerable releases?
- [ ] Monitored advisories **after product release**, not solely during CI builds?

## 28. Official References and Further Reading

### JDK and Java Tools

- [Oracle — Java Downloads](https://www.oracle.com/java/technologies/downloads/): JDK distributions/releases published by Oracle; verify version, license, and download links at time of use.
- [Oracle — Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): updates, patches, and release details for JDK 27.
- [Java SE 27 — `Runtime.Version`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Runtime.Version.html): Java runtime version at the API level.
- [Java SE 27 — `MessageDigest`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/security/MessageDigest.html): SHA-256 digest generation and byte comparison.
- [Java SE 27 — `HexFormat`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/HexFormat.html): hex encoding/decoding.
- [Java SE 27 — `jdeps`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html): static/module dependency analysis, not a vulnerability scanner.
- [Java SE 27 Security Overview](https://docs.oracle.com/en/java/javase/27/security/java-security-overview1.html): security components and `jarsigner`/`keytool` utilities.
- [JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): explains why `SecurityManager` must not be used as a sandbox in Java 27.

### Dependencies, SBOMs, and Supply Chain

- [Apache Maven — Dependency Plugin](https://maven.apache.org/plugins/maven-dependency-plugin/): reading dependency trees and analyzing Maven dependencies.
- [Apache Maven — Enforcer Rules](https://maven.apache.org/enforcer/enforcer-rules/index.html): version/toolchain policies, dependency convergence, and upper-bound rules.
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/wrapper/): `distributionSha256Sum`, `wrapperSha256Sum`, and distribution controls.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): locking resolved versions and lock-state update workflows.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): verifying dependency checksums/signatures and metadata bootstrap limits.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): securing wrappers, caches, build logic, and repositories.
- [OWASP Dependency-Check](https://dependency-check.github.io/DependencyCheck/): scanning components for known vulnerabilities and updating feeds.
- [OWASP Dependency-Check Maven Plugin](https://dependency-check.github.io/DependencyCheck/dependency-check-maven/index.html): Maven integration and vulnerability data considerations.
- [CycloneDX Maven Plugin](https://cyclonedx.github.io/cyclonedx-maven-plugin/): generating CycloneDX SBOMs for Maven.
- [SLSA v1.2 — Build Track Basics](https://slsa.dev/spec/v1.2/build-track-basics): provenance protection levels and build platforms.
- [SLSA v1.2 — Provenance](https://slsa.dev/spec/v1.2/provenance): artifact origin and attestation model.
- [CISA — Known Exploited Vulnerabilities](https://www.cisa.gov/known-exploited-vulnerabilities-catalog): vulnerabilities confirmed to have real-world exploitation.
- [FIRST — EPSS](https://www.first.org/epss/): predicted 30-day exploitation probability and metric limits.
- [OSV](https://osv.dev/): querying vulnerabilities by package ecosystem and version.

**Conclusion:** Securing the Java 27 supply chain is a **continuous process**. Know the exact JDK running and patch promptly; inspect direct, transitive, and build-time dependencies; verify bytes and identities of fetched artifacts; and retain SBOMs, digests, and provenance for every release. No single control is enough: **version locking does not replace checksums**, **checksums do not replace signatures/provenance**, **signatures do not replace SCA**, and **SCA does not prove an application lacks undisclosed flaws**. A release is genuinely controlled only when you can connect **reviewed source → trusted build → verified artifact → patched runtime → post-release monitoring and response**.
