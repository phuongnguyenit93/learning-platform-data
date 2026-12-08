# External Dependencies and Component Provenance

> **Chapter:** Security  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and maintainable.

A Java application rarely runs only code written by its own team. It uses JSON libraries, web frameworks, database drivers, code generators, build plugins, and all the components those libraries pull in transitively. External components save development effort, yet they become **part of the system that executes, ships, or builds releases**.

For example, a team adds a receipt-reading library to save time. That library depends on another file-format decoder. If the decoder has a vulnerability when handling user-supplied input, the application can be affected even though the team's own code never directly calls that risky API. If the downloaded library file is not the release the team intended to use, reviewing the application's own source code will not catch the substitution.

Therefore, **code quality and security** also depend on answering: **which components are actually used, who published them, where they came from, whether they match approved artifacts, and what will be done when a component has an issue?**

After this lesson, you will be able to:

- Identify direct dependencies, transitive dependencies, and tools running during builds.
- Distinguish package identity, publishing origin, integrity, *provenance*, and vulnerability status.
- Use component inventories and dependency graphs to determine impact scope.
- Propose controls for versions, download sources, plugins, CI privileges, and updates.
- Design a Java boundary limiting blast radius when using third-party libraries, with appropriate tests.

## 1. External Dependencies Are Part of the Attack Surface

A **dependency** is any component that code, builds, or operations rely on to function. Not every dependency runs inside the deployed application; a build plugin or code generator may run only on build machines yet hold privileges to read source, access environment variables, and shape final artifacts.

Suppose an invoice-processing application has this graph:

```mermaid
flowchart TD
    A["Java application"] --> B["Receipt-reading library"]
    A --> C["Logging library"]
    B --> D["Format decoder"]
    D --> E["Compression library"]
    F["Build plugin"] --> G["Produces release artifact"]
    A -. "compiled / packaged" .-> G
```

In this diagram:

- `A -> B` is a **direct dependency**: the team explicitly declared or selected the receipt library.
- `B -> D -> E` are **transitive dependencies**: indirect components pulled into the resolved graph.
- `F` belongs to the **build toolchain**: it can influence the release artifact even without being packaged at runtime.

**Consequence:** listing a few libraries in a build file is rarely the complete list of what gets downloaded, executed, or packaged. Inspect the **actual resolved dependency graph for each configuration and artifact type**, including build toolchains.

### 1.1. Dependency Categories to Distinguish

| Category | Examples | Key Security Questions |
| --- | --- | --- |
| **Runtime** | JSON library, document parser, HTTP client | What data enters the library; what privileges does it run with? |
| **Compile-time** | API libraries, annotation processors | Does it execute code during compilation; what does it generate? |
| **Test** | Test frameworks, mocking libraries, test fixtures | Can it access secrets or real services inside CI? |
| **Build plugins / tools** | Gradle/Maven plugins, code generators | Who controls the plugin; can it read secrets and alter artifacts? |
| **Platform and environment** | JDK, base images, OS, CI runners | How are releases and provenance of build/deploy environments managed? |

Categories differ in execution context and exposure. However, a "test-only" dependency can still cause harm if CI runners give it access to sensitive data. **Never equate "does not run in production" with "zero risk."**

## 2. What Layers of Information Make Up Component Provenance?

When asking "where did this library come from?", separate multiple questions:

| Verification Layer | Question | Typical Evidence |
| --- | --- | --- |
| **Identity** | Which package and version do we intend to use? | Group/artifact/version, Maven coordinates, or package name |
| **Distribution source** | From which repository was the artifact fetched? | Internal repo, approved registry, distribution URL |
| **Integrity** | Do received bytes match the expected artifact? | Trusted digest/checksum, artifact verification metadata |
| **Authenticity** | Is there reliable proof of who signed or published it? | Verified signatures and publisher/signing-key identity |
| **Build provenance** | From what source and build process was the artifact built? | Verified and cross-checked build attestations or metadata |
| **Security status** | Does the component have known issues or incompatibility? | Advisories, SCA results, usage-scope assessment, tests |

A package with a valid checksum **is not safe by default**. Checksums only confirm bytes match a trusted reference value. If that reference value came from the same compromised source without independent verification, it proves nothing about source trustworthiness.

Similarly, valid signatures or build attestations verify **who/what signed and the declared build process**, yet do not prove the code lacks vulnerabilities or malicious logic. Strong provenance enables traceability and release confidence; **testing, review, and vulnerability management remain necessary**.

### 2.1. Same Package Name Does Not Always Mean Same Artifact

In the Maven ecosystem, coordinates look like:

```text
groupId : artifactId : version
```

Hypothetical example:

```text
com.example.docs : receipt-reader : 1.4.2
```

These coordinates are illustrative; **not a recommendation of any real library**. Identifying the exact artifact in use also requires knowing its distribution repository, selected variant/classifier, byte contents, and how the dependency resolver handles version conflicts.

Pinning a fixed version string helps, yet **does not guarantee immutability across every repository**. Whether a published artifact can be overwritten depends on repository policy and controls. Thus, version pinning should pair with artifact verification and download-source controls.

## 3. Supply-Chain Risk Patterns to Recognize

### 3.1. Lookalike or Confusingly Named Packages (*Typosquatting*)

Attackers may publish a package whose name closely resembles a trusted library, waiting for developers to mistype or copy-paste a name wrongly. In Java, verify the **full group ID, artifact ID, repository, and expected publisher**, rather than recognizing a familiar keyword in the name.

**Mitigation:** take coordinates from authoritative documentation, review dependency diffs, and avoid adding libraries simply because they rank first in search results.

### 3.2. Confusion Between Internal and Public Packages (*Dependency Confusion*)

If a project uses an internal package and resolution permits pulling a package with the same identity from a public registry under uncontrolled rules, an unintended artifact can be downloaded. Exact mechanics depend on repository and resolver behavior; not all setups are equally exposed.

**Mitigation:** define authoritative repositories per package namespace, configure repository policies and matching rules, and inspect the resolved CI graph rather than reading only build declarations.

### 3.3. Compromised Publisher Accounts or Build Pipelines

A legitimately named package can still turn dangerous if maintainer accounts, signing keys, publishing systems, or repositories are compromised. Then "right project" no longer guarantees "the code and process the team vetted."

**Mitigation:** evaluate publishing channels, verify metadata/signatures/provenance where available, restrict keys and build-pipeline privileges, and monitor anomalous artifact changes.

### 3.4. Vulnerable or Altered Transitive Dependencies

A team may not directly declare an affected library yet pull it in through another component. Risk depends on the **actual resolved version, call paths reaching affected functionality, untrusted inputs, and existing controls**.

**Mitigation:** inspect dependency trees, run *Software Composition Analysis (SCA)*, read security advisories, and assess exploitability within the application's context.

### 3.5. Build Plugins or CI Tasks Executing Unintended Code

Plugins execute during configuration, compilation, testing, or packaging. If granted access to secrets, outbound networks, or artifact contents, risk shifts from application runtime to the **application creation pipeline**.

**Mitigation:** treat plugins like code dependencies, review versions and origins, restrict runner privileges, isolate secrets from jobs that do not need them, and protect publishing workflows.

### 3.6. Unmaintained Libraries

An unmaintained library **is not automatically vulnerable**, yet when bugs or platform shifts arise, teams lack responsible maintainers, reliable patches, or face maintaining forks themselves.

**Mitigation:** assess maintenance health and replaceability rather than relying solely on download counts or stars; consider narrowing usage, maintaining controlled forks, or migrating when justified.

## 4. Distinguishing "Has a Known Vulnerability" from "Exploitable Here"

SCA tools may flag a library version linked to an advisory. That is an **investigation signal**, not proof that every application containing that library faces equal risk.

A responsible assessment determines:

1. Is the **actually resolved artifact version** within the affected range?
2. Does the codebase include the **affected feature or call path**?
3. Can an attacker supply **triggering inputs or conditions**?
4. Under what **environment and privileges** does the library run?
5. Is there a **patch, alternative, mitigation**, or way to disable the risky path?
6. What remains **unverified**, and who accepts any residual risk?

| Situation | Assessment Needed |
| --- | --- |
| Document library directly receives user files | Prioritize inspecting untrusted-data paths, resource limits, and patches |
| Library sits on classpath while vulnerable feature is unused | Verify applicability conditions; never declare absolute safety casually |
| Build-only plugin holds publishing token access | Assess CI takeover and artifact provenance risks, not only runtime |
| Scanner reports a version differing from actual build | Check lockfiles/resolved graph, scanner scope, and conflict resolution rules |

Exploitability documents like VEX (*Vulnerability Exploitability eXchange*) can communicate "affected or not" in a product's context. However, such statements require **evidence, timestamps, version scope, and update ownership**; they never replace real verification.

## 5. Review Checklist Before Adding a Java Library

Adding a dependency is more than inserting a line in a build script. Use these questions as a technical checklist:

| Question | Expected Evidence or Action |
| --- | --- |
| Is an external dependency truly needed? | Compare against standard JDK APIs or existing components |
| What does it do, and what privileges/data does it require? | Processing boundaries, sensitive data, I/O, network, files, native code if any |
| Are coordinates and source repositories accurate? | Cross-check authoritative docs; approved repository configs |
| Which version is selected? | Not just declared version, also resolved version in the graph |
| Which transitive dependencies are pulled in? | Inspect compile/runtime/test/build graphs |
| Are there notable advisories or maintenance issues? | SCA, release history, maintenance activity, impact assessment |
| Are artifact integrity and provenance verified? | Digests, signatures, or provenance with a suitable trust chain |
| Is there a stable contract to swap the library later? | Adapters, business domain types/DTOs, boundary tests |
| If an incident occurs, who owns upgrading or isolating it? | Clear owner, response workflow, regression test plan |

Do not treat **star counts, popularity, company name, or one green scan report** as sole proof. Those signals help inform choices yet do not substitute for usage-path review and project trust policies.

### 5.1. Minimize Privileges When Selecting Libraries

If the goal is merely parsing a text format, ask whether the library needs to:

- Fetch remote code or config over the network at runtime?
- Write files outside the intended processing directory?
- Spawn OS processes?
- Read environment data or secrets?
- Spawn background threads, invoke native code, or load dynamic plugins?

Answering "not needed" shapes boundaries that limit blast radius on failure. However, OS/process privileges in Java are **usually not isolated per library**; restricting system-level capabilities requires runtime isolation such as containers or separate processes rather than just a Java interface.

## 6. Gradle Example: Knowing What You Declare vs. What You Actually Use

Suppose a Java project needs an invoice-parsing library. An *illustrative* declaration in `build.gradle.kts`:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    // Hypothetical coordinates for illustration only; not a verified package.
    implementation("com.example.docs:receipt-reader:1.4.2")
}

dependencyLocking {
    lockAllConfigurations()
}
```

Do not run the snippet above expecting to download `com.example.docs`: **coordinates and versions are hypothetical**. In real projects, substitute verified packages, choose approved repositories, and check Gradle/Java compatibility.

Declaring fixed versions reduces unexpected drift compared to dynamic versions like `1.+` or `latest.release`. Yet **declared versions** and **final resolved versions** can differ due to transitive dependencies, constraints, or conflict resolution rules.

### 6.1. Inspecting the Dependency Graph

In a project with the Java plugin and `runtimeClasspath`, reference commands:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency receipt-reader --configuration runtimeClasspath
```

These commands are illustrative; **not executed in this lesson**. Multi-module projects may need explicit module task paths like `:app:dependencies`. If a library lives in test, compiler, or build-plugin configurations, inspect those corresponding configurations—checking only `runtimeClasspath` misses them.

The graph reveals how a transitive dependency entered and why a version won. It does not prove from which source the artifact came, whether it was properly signed, or whether its code is safe.

### 6.2. Version Locking Is Not Byte Verification

**Dependency locking** pins resolved versions across managed configurations. To be effective, teams must generate and manage lock data within build workflows, commit it with source where appropriate, and actively review lockfile diffs.

**Dependency verification** is a separate layer: checking downloaded artifacts against verification metadata, such as checksums or signatures when configured. With Gradle, initial verification metadata must be generated from a **verified set of artifacts and trusted sources**. Generating checksums straight from a compromised artifact and blindly accepting them teaches the tool to repeat that misplaced trust.

| Control | What It Helps Protect | What It Does Not Solve Alone |
| --- | --- | --- |
| Fixed versions | Limits unexpected version bumps | Artifact bytes replaced under the same version |
| Lockfiles | Records resolved versions per scope | Origin, signatures, or code safety |
| Checksum/signature verification | Detects artifacts mismatching trusted metadata | Vulnerabilities inside verified artifacts |
| Approved repositories | Reduces unintended download sources | Compromised publisher accounts in that repo |
| SCA | Flags known issues within scanner coverage | Undisclosed flaws and real exploitability conditions |

A project does not have to use these exact tools or formats. The key idea is **managing both version selection and the actual sources and bytes entering builds**.

## 7. SBOM: Knowing Which Components Build the Product

A *Software Bill of Materials* (**SBOM**) is an inventory of software components used in a product or build, typically with identities and versions. Common formats include **CycloneDX** and **SPDX**.

An SBOM helps answer:

- Which direct and transitive libraries are inside this release?
- Which application versions contain an alerted component?
- Are any component versions or origins unidentified?
- When upgrading, how did the actual component inventory change?

Simplified component table example:

| Component (Hypothetical) | Version | Relationship | Origin/Trace Point |
| --- | --- | --- | --- |
| Invoice processing app | `2.3.0` | Primary product | Commit, build ID, release artifact |
| `com.example.docs:receipt-reader` | `1.4.2` | Direct dependency | Approved repository and artifact digest |
| `com.example.codec:format-decoder` | `3.1.0` | Transitive dependency | Dependency path via `receipt-reader` |

Coordinates in the table **are sample data only**. An SBOM must reflect **components actually present in the described release scope**, not merely copy initial build declarations. Define scope clearly: a runtime SBOM need not include CI tools, build plugins, or every base-image package; separate inventories may be needed depending on traceability goals.

**An SBOM is not a security certification.** It improves component visibility and impact queries during incidents. Its value depends on completeness, metadata accuracy, and linking it to the exact running artifact version.

## 8. Controlling Provenance Across Build and Release Pipelines

Artifact creation can be visualized as:

```mermaid
flowchart LR
    A["Reviewed source code"] --> B["Build runner"]
    C["Approved dependency registry"] --> B
    D["Build plugins/tools"] --> B
    B --> E["Release artifact"]
    B --> F["SBOM and build metadata"]
    E --> G["Verify and deploy"]
    F --> G
```

A pragmatic control chain addresses:

1. **Source code:** identify approved commits and changes; restrict direct edits to release branches.
2. **Dependencies:** fetch through managed repositories, verify identities and artifacts, review graph/lockfile diffs.
3. **Build tools:** manage plugin, task, and runner versions; treat them as executable code.
4. **CI privileges:** grant tokens, keys, and publish rights only to jobs needing them; keep untrusted jobs away from secrets.
5. **Artifacts:** record digests, build IDs, and provenance metadata; protect against replacement after approval.
6. **Deployment:** verify deployed artifacts match approved builds rather than trusting filenames or version labels alone.

High-assurance systems may adopt **attestations** or frameworks like **SLSA** to describe and strengthen build provenance verification. Verify **who generated the attestation, what was verified, and what assurance actually holds**, rather than merely seeing a provenance file exist.

### 8.1. Build Execution Rights Are a Security Boundary

If an unreviewed pull request can trigger a job running a new plugin with access to publishing tokens, an attacker needs no bug in the app itself—they can attack the artifact creation pipeline directly.

Reduce risk by separating untrusted build/test jobs from publishing jobs, protecting CI config changes, scoping secrets, and requiring appropriate approvals. Exact implementations depend on CI platforms and organizational trust models.

## 9. Wrapping External Libraries Behind a Meaningful Java Boundary

Checking provenance does not make every library harmless. When an app uses a library to parse user-supplied data, bound what crosses the interface, clarify contracts, and keep vendor-specific types from spreading throughout the codebase.

Example using an adapter around an external receipt decoder:

```java
// ReceiptDecoder.java
@FunctionalInterface
public interface ReceiptDecoder {
    ParsedReceipt decode(byte[] bytes);
}
```

```java
// ParsedReceipt.java
import java.util.Objects;

public final class ParsedReceipt {
    private final String receiptId;
    private final long amountVnd;

    public ParsedReceipt(String receiptId, long amountVnd) {
        this.receiptId = Objects.requireNonNull(receiptId, "receiptId");
        this.amountVnd = amountVnd;
    }

    public String getReceiptId() {
        return receiptId;
    }

    public long getAmountVnd() {
        return amountVnd;
    }
}
```

```java
// ReceiptImportService.java
import java.util.Objects;

public final class ReceiptImportService {
    private static final int MAX_INPUT_BYTES = 1_048_576;
    private final ReceiptDecoder decoder;

    public ReceiptImportService(ReceiptDecoder decoder) {
        this.decoder = Objects.requireNonNull(decoder, "decoder");
    }

    public ParsedReceipt importReceipt(byte[] input) {
        if (input == null || input.length == 0
                || input.length > MAX_INPUT_BYTES) {
            throw new IllegalArgumentException("Invalid receipt size");
        }

        ParsedReceipt receipt = decoder.decode(input.clone());
        if (receipt == null || receipt.getReceiptId().isBlank()
                || receipt.getAmountVnd() < 0L) {
            throw new IllegalStateException("Invalid decoded receipt");
        }
        return receipt;
    }
}
```

This example uses `String.isBlank()` (Java 11+). `ReceiptDecoder` is an **internal contract**; a real adapter calls the API of an evaluated library. Nothing in the example assumes a library with the earlier hypothetical coordinates actually exists.

Benefits of this boundary:

- **Domain names and types** live in application code, limiting how many modules couple directly to vendor types.
- **Input size limits** are checked before passing data to the decoder. Cloning avoids letting the decoder mutate the caller's original array, though it does not stop all library side effects.
- **Decoded outputs are verified** against the application contract: non-blank receipt ID and non-negative amount.
- **Swapping libraries** stays localized inside the adapter if the internal contract holds.
- **Unit testing** can use a fake decoder to verify boundary logic independently of the external parser.

Important limitation: **capping input byte length does not prevent a decoder from consuming excessive CPU/memory**, and a Java interface **is not a sandbox**. If a risky parser runs in the same process with the same privileges as the application, it can still access whatever resources that process can reach. High-risk cases warrant process/container isolation, resource caps, timeouts, least privilege, and environment-appropriate controls.

### 9.1. JUnit 5 Boundary Tests Without Vendor Libraries

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ReceiptImportServiceTest {
    @Test
    void acceptsValidDecodedReceipt() {
        ReceiptDecoder decoder = bytes ->
                new ParsedReceipt("REC-1", 200_000L);
        ReceiptImportService service = new ReceiptImportService(decoder);

        ParsedReceipt actual = service.importReceipt(new byte[] {1, 2});

        assertEquals("REC-1", actual.getReceiptId());
        assertEquals(200_000L, actual.getAmountVnd());
    }

    @Test
    void rejectsEmptyInputBeforeCallingDecoder() {
        ReceiptDecoder mustNotRun = bytes -> {
            throw new AssertionError("Decoder must not be called");
        };
        ReceiptImportService service = new ReceiptImportService(mustNotRun);

        assertThrows(IllegalArgumentException.class,
                () -> service.importReceipt(new byte[0]));
    }

    @Test
    void rejectsInvalidDecodedData() {
        ReceiptImportService service = new ReceiptImportService(
                bytes -> new ParsedReceipt("REC-2", -1L));

        assertThrows(IllegalStateException.class,
                () -> service.importReceipt(new byte[] {5}));
    }
}
```

These tests prove the **adapter's contract for the stated cases**, not that the real library safely handles malicious files. Add integration tests with the real library version, valid/malformed samples, resource bounds, and error flows matching product risk.

### 9.2. Avoid Letting External Dependencies Dictate the Whole Domain

An API like:

```java
VendorReceiptDocument loadReceipt(byte[] input);
```

exposed across many modules couples callers to `VendorReceiptDocument`'s structure and behavior. Changing vendors or upgrading major versions then ripples widely. Instead, `ParsedReceipt` exposes only what the application needs.

You do not need an adapter for every tiny utility. Create boundaries where libraries parse risky data, expose complex contracts, churn frequently, or leak implementation details that should stay contained.

## 10. Updating Dependencies While Protecting Behavior

"Bump to latest" is not a complete process. A new release may fix a security issue while changing APIs, error conditions, transitive dependencies, or input handling. Teams need both **short exposure windows to known issues** and evidence that the app still meets its contract.

An update workflow can include:

1. **Identify reason:** security patch, end-of-life, compatibility improvement, or feature need.
2. **Confirm publishing origin:** coordinates, repository, publisher, metadata, and integrity of the new artifact.
3. **Compare changes:** direct version, transitive graph, plugins/build tools, and lock/metadata files.
4. **Assess impact:** release notes, advisories, API/behavior shifts, new Java/runtime or config requirements.
5. **Test by risk:** unit, integration, negative tests, untrusted inputs, performance, or compatibility where relevant.
6. **Controlled release:** verify artifact and monitor errors, latency, and data integrity post-deploy.
7. **Record evidence:** tested scope, results, residual risks, and follow-up owner.

For severe vulnerabilities, you need not wait for a giant upgrade bundling unrelated changes. Prioritize targeted patches, isolate risky paths, or apply verified short-term mitigations. **Mitigation** does not automatically equal **permanent fix**; document expiration and scope limits.

### 10.1. Updating One Dependency Can Change Many Components

Suppose upgrading `receipt-reader` from `1.4.2` to `1.5.0` causes the resolver to pick a different `format-decoder` version. Tests covering only normal happy paths may miss regressions on corrupt files or large payloads.

Therefore, review **dependency graph diffs** and failure scenarios tied to the updated components. Lockfiles and SBOMs for the new build record exactly what changed.

### 10.2. Rollbacks Do Not Undo Every Consequence

If a dependency version wrote corrupt data or leaked secrets, rolling back to an older artifact stops ongoing bugs yet **does not repair corrupted data or revoke leaked information**. Incident response must still assess impact, reconcile, fix data, handle secrets, and issue notices where required.

## 11. When a Dependency Is Suspected Compromised

Never continue downloading or shipping a suspected component "just to test if anything happens" on machines holding sensitive data. Response steps scale with severity, typically including:

1. **Identify the artifact:** coordinates, version, digest, download source, build time, and affected products/releases.
2. **Contain spread:** pause risky updates or releases, quarantine artifacts per internal process, restrict secrets and related permissions.
3. **Assess scope:** runtime, builds, CI, users, data, and connected systems.
4. **Cross-check evidence:** build logs, SBOMs, release metadata, advisories, and authoritative sources; never assume a matching package name suffices.
5. **Recover safely:** select verified versions, rebuild via a trusted chain, rotate/revoke credentials if needed, deploy, and monitor.
6. **Document lessons learned:** approval gaps, verification improvements, and future response readiness.

If CI runners or build pipelines themselves are suspected compromised, merely changing a version in `build.gradle` may be insufficient. Verify **the trustworthiness of the artifact-building environment**; a fresh build on a compromised runner does not produce a trustworthy artifact.

## 12. Common Misconceptions and Tradeoffs

### "Popular packages are definitely safe."

Popularity reflects broad community adoption, not immunity from vulnerabilities or account takeovers. Evaluate specific artifacts and usage paths.

### "Pinning the version is enough."

Fixed versions prevent accidental version upgrades, yet do not verify downloaded bytes, publishing origins, or vulnerabilities. Pair pinning with lockfiles, repository policies, and verification.

### "Having a checksum means the library has no malware."

A checksum from a trusted source verifies a sequence of bytes, not code intent. If the original published artifact contained malware, its own checksum still matches. Distinguish **integrity** from **content safety**.

### "No CVEs found means no risk."

Advisories and SCA reflect known, cataloged issues within tool scope. Undisclosed flaws, integration bugs, or build-pipeline compromises can still exist.

### "Build-only or test-only libraries don't matter."

They can execute in CI and affect artifacts or secrets. Evaluate by **execution privileges and blast radius**, not solely whether they ship in runtime bundles.

### "An SBOM proves the product is secure."

An SBOM is an inventory for traceability and analysis; it does not prove code reviews happened, download sources were governed, or issues were resolved. Its value depends on accuracy and binding to real releases.

### "A Java interface can sandbox a dangerous library."

Interfaces manage **contracts and coupling**, yet code in the same process usually shares OS privileges. High-risk untrusted inputs need resource limits and execution isolation.

### "Fewer libraries is always better regardless of quality."

Eliminating unneeded dependencies shrinks attack surface and maintenance load, yet rolling your own complex parser or unvetted cryptography can be far riskier than using a well-maintained, reviewed component. Balance **dependency risk** against **build-it-yourself risk**.

## 13. Reviewer and Release Checklist

| Question | If Unanswered |
| --- | --- |
| Do we know all direct and transitive dependencies in this build? | Inspect resolved graph and SBOM scope |
| Are coordinates, versions, and repositories approved? | Cross-check authoritative origins; avoid name/repo confusion |
| Are integrity and provenance checks in place? | Build trusted metadata chains; never take checksums from questionable sources |
| Are known security issues tracked? | Add SCA/advisories and assess usage paths |
| Are build plugins and CI runners treated as trusted code needing control? | Review permissions, secrets, releases, and pipeline configs |
| Does the library receive untrusted input? | Check bounds, malformed samples, resources, and sandboxing if needed |
| Are vendor types and details leaking across the codebase? | Consider adapters and domain APIs |
| Can components be traced precisely to running artifacts? | Link SBOM, commit, build ID, digest, and deployed version |
| During updates, are transitive changes reviewed? | Diff lockfiles/graphs and test results |
| If a dependency compromise occurs, do we know how to halt, inspect, and recover? | Assign owners and define response procedures |

## 14. Applied Exercise

A team develops a Java service receiving customer-uploaded invoice files. They plan to add:

```kotlin
dependencies {
    // Two purely hypothetical coordinates for this exercise.
    implementation("com.example.docs:receipt-reader:1.4.2")
    implementation("com.example.tools:report-helper:2.0.0")
}
```

During review, the team discovers:

- `receipt-reader` pulls in `format-decoder` and `compression-core` as transitive dependencies.
- A security advisory affects certain versions of `format-decoder`, though it is not yet clear which version this build actually selects.
- `report-helper` comes from a repository not on the approved list.
- The CI pipeline runs a packaging plugin with access to publishing tokens.
- The application currently returns a generic error code on parse failure and has no upload file-size limit.

Answer the following:

1. Draw the dependency graph, distinguishing direct dependencies, transitive dependencies, and build-only tools.
2. What facts must be gathered before deciding to use `receipt-reader`? Distinguish **package name**, **download source**, **resolved version**, **checksum**, and **vulnerability status**.
3. If an alerted version appears on the classpath, what must be verified to evaluate risk for a service handling user files?
4. For `report-helper` from an unapproved source, what checks and controls would you enforce before letting the build download it?
5. Propose how to distinguish invalid input, parser errors, and success instead of swallowing errors and returning an empty receipt.
6. Sketch a minimal Java boundary between the application and the receipt library. State where file-size limits, result verification, and integration tests belong.
7. If `format-decoder` is updated, what evidence confirms the new build uses the approved artifact and still handles valid legacy files?
8. If a CI plugin is suspected compromised, why might upgrading only runtime libraries be insufficient? Describe how to limit impact on secrets and release artifacts.

**Hint:** do not stop at "run a scanner and accept if green." A strong answer identifies **exact components in use, from which sources, with what privileges, along which paths, and which evidence gives the team confidence the usage meets contracts and acceptable risk**.

## Key Takeaways

External dependencies enable reuse while expanding the **trust boundary** of both the product and the build process. Managing them requires visibility into direct and transitive dependencies, verifying identity/origin/artifacts, tracking vulnerabilities, protecting CI, and preserving traceability to exact releases. Checksums, signatures, SBOMs, and SCA each answer different questions; none guarantees complete safety alone. Reliable code quality comes from **evidence-based component choices, clear boundaries, appropriate testing, and readiness to respond when trust in an upstream source changes**.
