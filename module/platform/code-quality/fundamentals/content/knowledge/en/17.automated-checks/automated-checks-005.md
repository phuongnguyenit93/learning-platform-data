# Checking External Components and Known Issues

> **Chapter:** Automated Checks  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and easy to change.

A Java application can pass all unit tests and formatting rules yet still depend on a library containing a published vulnerability. Team-authored code need not have bugs itself, yet the application may feed untrusted data into a flawed file parser, JSON processor, or compression component. Conversely, an automated report marking a library "high risk" is insufficient by itself to conclude every usage of that library is exploitable.

Therefore, **automated checking of external components** must solve two distinct yet related tasks:

1. **Discovery and traceability:** knowing which components and versions the build actually uses, including direct dependencies, transitive dependencies, and build tools matching the scan scope.
2. **Assessment and remediation:** matching components against known issues, verifying impact conditions, choosing remediation, and re-verifying artifacts after changes.

This activity is commonly called **Software Composition Analysis (SCA)**. It complements functional testing, source static analysis, configuration checks, and supply-chain controls. In **CODE_QUALITY_FUNDAMENTALS**, the goal is to understand how automated evidence keeps code **reliable, evaluable, and easy to change**, rather than merely learning one scanner command.

After this lesson, you will be able to:

- Distinguish **declared** dependencies from **resolved and packaged** dependencies.
- Understand how scanners match identity/versions against advisories and why results require review.
- Read warnings about vulnerabilities, end-of-life components, unapproved sources, and license policies in proper scope.
- Trace a transitive dependency in Gradle or Maven, select an appropriate fix, and verify the patch.
- Propose a CI workflow with control thresholds, time-bound exceptions, and clear accountability.
- Know what SCA **cannot prove**, especially when libraries process dangerous inputs.

## 1. Why scanning only your own code is not enough

Suppose a document-ingestion service has the following illustrative dependency graph:

```mermaid
flowchart TD
    A["Java application"] --> B["document-reader 2.4.1"]
    A --> C["logging-api 1.2.0"]
    B --> D["document-codec 1.8.0"]
    D --> E["compression-core 3.1.0"]
    F["Build plugin"] --> G["Deployment artifact"]
    A -. "built into" .-> G
```

All group/package names and versions in this example are **hypothetical**, not real verified libraries or vulnerabilities.

The development team only declares `document-reader` and `logging-api`, yet runtime may also use `document-codec` and `compression-core` pulled in by the first library. A warning on `document-codec` must be reviewed even though the team never wrote `implementation("...:document-codec:...")`.

Beyond runtime, a build plugin can execute code while assembling artifacts. It need not appear on `runtimeClasspath`, yet it can still affect release integrity and access CI runner permissions.

| Component | Role | What to check |
| --- | --- | --- |
| Direct dependency | Explicitly chosen and declared by the team | Name, version, source, advisories, updates |
| Transitive dependency | Pulled in through another dependency | Dependency path, resolved version, replaceability |
| Test/compile dependency | Participates in testing or compilation | Execution privileges, CI risk, scanner scope |
| Build plugin/tool | Runs configuration or artifact creation tasks | Plugin origin, version, runner permissions, releases |
| JDK/base image | Runtime or packaging platform | Version, patches, OS packages, provenance |

**Scanning the right scope** matters more than a "scan ran" badge. Scanning only runtime dependencies while ignoring plugins with publishing permissions cannot be interpreted as verifying the full build chain.

## 2. What can a "known issue" be?

Not every dependency-related warning carries the same meaning, severity, or remediation path.

### 2.1. Published vulnerabilities

An advisory record describes a flaw or weakness in a product/component, potentially affected versions, exploitation conditions, and remediation info if available. Identification systems may use codes such as **CVE**, **GHSA**, or other advisory identifiers depending on the source.

Security databases and advisory feeds differ in coverage and update timing. The same component may map to different identifiers; matching must avoid **double-counting one issue** or misidentifying similarly named packages.

### 2.2. End-of-life or unmaintained components

An unmaintained project does not necessarily have known vulnerabilities. However, if a bug surfaces or a compatibility patch is needed, the team may lack a reliable upgrade path.

Automated signals may rely on release dates, metadata, or support-status lists. These are **signals for evaluation**, not automatic proof that every library without recent releases is dangerous.

### 2.3. Versions or distribution sources violating policy

A build may download artifacts from an unapproved repository, use dynamic versions, or show unexpected dependency graph changes. Automated checks can detect deviations from allowlists, lockfiles, or verification metadata.

This is a **source-control and reproducibility issue**, not proof of malware in every case. Handling depends on the project's trust policy.

### 2.4. Incompatible licenses

A composition analysis tool may report *licenses* and compare them against organizational policy. This is primarily a **compliance/legal risk** and distribution condition, not a technical vulnerability. Heuristic license detection results must be cross-checked when conflicts or missing data occur.

### 2.5. Incomplete evidence or metadata

Missing versions, missing origins, unresolved identity, missing trusted digests, or incomplete SBOMs all reduce evaluability. **No evidence of an issue** differs from **evidence that no issue exists**.

| Warning category | Question to answer | Typical remediation direction |
| --- | --- | --- |
| Known vulnerability | Are the version and usage path affected? | Upgrade, mitigate, isolate, assess risk |
| Unmaintained | Who can fix things if an incident occurs? | Replace, managed fork, reduce coupling |
| Unapproved source | Why did the artifact come from this repo? | Block download, verify source, adjust repository policy |
| Lockfile/verification mismatch | Did artifacts or the graph change unexpectedly? | Review diff, update metadata after verification |
| Incompatible license | What are the usage/distribution terms? | Review with policy owners |
| Unidentified component | Did the scanner match the right component? | Add metadata, verify actual artifact |

## 3. Accurate inputs determine automated result quality

A scanner needs to know **exactly which components** are used. Searching text inside build files is insufficient because dependency resolvers pick versions via constraints, BOMs, lockfiles, rules, or transitive relationships.

### 3.1. Declared does not equal resolved version

Gradle Kotlin DSL example using hypothetical coordinates:

```kotlin
dependencies {
    implementation("com.example.docs:document-reader:2.4.1")
    // May pull in document-codec through the dependency graph.
}
```

Suppose another module requests `document-codec:1.8.2` while `document-reader` requests `1.8.0`. The actual version in a configuration may be chosen by Gradle per dependency resolution rules and project constraints. **Never infer the running version solely from one line declaring a parent library.**

Useful data sources:

| Source | What does it provide? | Limitations to remember |
| --- | --- | --- |
| Build file | Direct dependencies, repositories, plugins, selection rules | May not show the complete resolved graph |
| Resolved dependency graph | Selected versions and incoming paths | Requires the right configuration and module; does not verify safety by itself |
| Lockfile | Captures resolved versions for a locked scope | Does not prove artifact bytes are valid or vulnerability-free |
| Verification metadata | Helps verify checksums/signatures per configuration | Evidence must come from trusted sources; does not evaluate code |
| SBOM | Component inventory for a build/product scope | Quality depends on completeness, freshness, and generation method |
| Actual artifact/container | Packaged bytes and components | Must link accurately to deployment and environment |

### 3.2. Identity must be sufficiently precise

In the Maven ecosystem, coordinates usually comprise `groupId`, `artifactId`, and `version`. A library may also have classifiers/variants or be repackaged inside an artifact (*shading*), making automatic identification harder.

When a scanner flags a similar name, verify **the exact package, version, dependency path, and artifact bytes**, rather than relying solely on a JAR filename. A mismatched warning should not be treated as a confirmed application vulnerability.

## 4. Inspecting dependencies in a Java project

Before configuring a CI gate, know how to trace a component's path in the project.

### 4.1. Gradle

**Reference** commands when a Java module has a `runtimeClasspath` configuration:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency document-codec --configuration runtimeClasspath
```

In multi-module projects you may need to target the specific task, e.g.:

```bash
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:dependencyInsight --dependency document-codec --configuration runtimeClasspath
```

`dependencies` shows the resolved graph within a configuration; `dependencyInsight` reveals why a module/version was selected. If a library only appears in `testRuntimeClasspath`, `compileClasspath`, or build plugins, inspect the corresponding dependency path.

**No commands were executed in this lesson.** They are examples showing what evidence to gather from a real project.

### 4.2. Maven

In a Maven project, a reference command:

```bash
mvn dependency:tree
```

It can be filtered or further configured by goal and plugin version. An application's dependency tree **does not automatically cover all build plugins**, so inspect plugins and distribution sources separately when controlling the build chain.

### 4.3. Why must exact scope be identified?

A warning in library code packaged for runtime has a different exploitation path than a warning in a test-only tool. Still, build/test tools can access CI tokens, source code, or release artifacts, so **absence from runtime does not equal zero risk**.

When a scan report states a total "vulnerability" count, the description must include **scope**, such as runtime dependencies of module `app` at a specific commit, rather than generalizing to the whole product.

## 5. Advisory matching mechanism: detection is only step one

A simple SCA workflow:

```mermaid
flowchart TD
    A["Resolved dependency graph / SBOM"] --> C["Identify components and versions"]
    B["Advisory / policy feeds"] --> D["Match versions and conditions"]
    C --> D
    D --> E["Findings list with evidence"]
    E --> F["Verify impact in product"]
    F --> G["Remediate or approved exception"]
    G --> H["Build, test, and re-scan"]
```

Advisory feeds may list affected versions and fixed versions. However, **version comparison mechanisms are not always straightforward**: there can be multiple release branches, backported patches, specific configuration conditions, or delayed advisory updates.

To review a finding, at minimum know:

1. **Component:** detected package, version, and build scope.
2. **Origin:** which dependency, file/graph, and artifact introduced it.
3. **Advisory:** identifier and feed source, impact conditions, last updated time.
4. **Severity:** signals such as CVSS when present, alongside application exposure.
5. **Remediation:** verified fixed version if available, mitigations, or replacement options.
6. **Triage status:** unverified, affected, justified not-affected, remediated, or time-bound risk acceptance.

**Zero warnings from one scanner does not prove all dependencies are safe.** Advisories may not exist yet, feeds may be stale, the build may have been mis-scanned, components may be misidentified, or the flaw class may sit outside the check set.

## 6. Example reading an SCA report: warning in a transitive dependency

Suppose a tool returns a **completely hypothetical** finding:

| Sample report field | Illustrative value |
| --- | --- |
| Component | `com.example.codec:document-codec` |
| Detected version | `1.8.0` |
| Parent dependency | `com.example.docs:document-reader:2.4.1` |
| Advisory | `ADV-DEMO-001` — illustrative ID, not a real CVE/GHSA |
| Issue description | A special decoding path may consume excessive resources on untrusted data |
| Fixed version stated by hypothetical feed | `1.8.2` |
| Scope | Runtime of the document-ingestion service |
| Initial status | Needs impact verification and remediation plan |

Never rely on package names, advisory IDs, or versions in this table to draw conclusions about any real library.

### 6.1. Review questions

**Is the component actually in the build?** Check `runtimeClasspath`, lockfile, or final artifact. If the scanner read a stale declaration file, results may not describe what is running.

**Does the application pass user files into the affected decoding path?** If so, risk may be higher than when the library only processes controlled internal data. Still, verify exact APIs and trigger conditions rather than guessing from names.

**Is there a fixed version compatible with the dependency graph?** `document-codec:1.8.2` may exist hypothetically, yet you must check whether the current `document-reader` is compatible, whether another patch exists, and whether side effects changed.

**Can it be mitigated before upgrading?** Limiting input data size, enforcing timeouts/resource caps, or temporarily disabling a specific document type can serve as supporting controls, **without automatically replacing a patch** if other exploit paths remain.

### 6.2. From finding to evidence-based decision

| Evidence | Valid conclusion | What cannot yet be inferred |
| --- | --- | --- |
| Graph contains `document-codec:1.8.0` | Component is within the checked resolved scope | Vulnerable path is definitely invoked |
| Advisory states 1.8.0 is affected | Reason to evaluate the known vulnerability | Application has already been exploited |
| Service accepts user files | Untrusted data path needing investigation | Every file triggers the bug |
| Tests pass after upgrade | Tested cases did not break | No security issues remain anywhere |
| Re-scan shows 1.8.2, demo finding gone | Version and hypothetical warning evidence changed | Bytes, environment, or all other components are absolutely safe |

## 7. Prioritization: severity score is not total risk

A "High" label or CVSS score is an important signal, yet **does not by itself tell you how severely this system is impacted**. Also evaluate:

- Does the execution path invoke the affected code?
- Can untrusted actors control the input source?
- What data, network, filesystem, or secret permissions does the library have?
- Is the feature exposed to the Internet, internal networks, or only run offline?
- Are reliable configuration controls or mitigations in place?
- Consequence if triggered: data exposure, denial of service, integrity loss, or only a minor feature impact?
- Are trusted patches, alternatives, and testability available?

| Situation | Handling direction |
| --- | --- |
| Vulnerability matches user-uploaded file processing path | Prioritize verification and remediation; restrict ingestion flow if needed |
| Vulnerability in code proven unused under verified config | Record evidence and non-affected scope; monitor when conditions change |
| Build tool processes pull request code and holds release credentials | Evaluate CI permissions, plugin source, and artifact impact |
| Advisory mismatches actual package name/version | Re-verify component identity before assigning risk |
| No public patch exists | Define mitigations, alternatives, or conditional risk acceptance |

A **VEX**-style report can state an assessment of a vulnerability's impact on a product. Yet a "not affected" claim needs **rationale, evidence, version scope, owner, and review timestamp**. Never use VEX or suppression to erase warnings without investigation.

## 8. Remediating an affected dependency

### 8.1. Prefer publisher-supported upgrade paths

If a direct dependency pulls in a problematic transitive version, the team can:

1. Upgrade the parent dependency to a version confirmed by its publisher to use a clean transitive component.
2. Adjust version constraints or selection rules for the transitive dependency **after verifying compatibility**.
3. Replace the library or remove unnecessary functionality.
4. Apply an evaluated, time-bound mitigation if upgrading immediately is not possible.

Do not assume forcing the latest transitive version is safe. Libraries may depend on APIs, behaviors, or binary compatibility of a specific version range.

### 8.2. Gradle constraint example (illustrative only)

```kotlin
dependencies {
    implementation("com.example.docs:document-reader:2.4.1")

    constraints {
        implementation("com.example.codec:document-codec:1.8.2") {
            because("Review ADV-DEMO-001 in lesson example")
        }
    }
}
```

This is reference Gradle Kotlin DSL syntax using **hypothetical coordinates** and a hypothetical advisory. A constraint expresses a version-selection requirement during resolution; it **does not prove** parent compatibility or that the vulnerability is fixed in the application. In real projects, inspect `dependencyInsight`, builds/tests, and authoritative release notes.

Choosing between constraints and direct upgrades depends on versioning architecture, BOMs, lockfiles, and project policy. Avoid excluding a transitive dependency entirely if the parent library still needs it; missing dependencies can cause runtime failures.

### 8.3. Post-fix verification

A dependency fix has sufficient evidence only when:

1. The resolved graph shows the **expected version**, not merely an edited declaration line.
2. The build produces the expected artifact and **relevant tests** pass.
3. Integration/malformed-input tests are considered when the library handles risky data.
4. SCA re-runs on the **exact new build scope** with no matching finding or a documented remaining rationale.
5. Lockfiles, verification metadata, SBOMs, and related artifacts are updated and reviewed if used by the project.
6. Deployment impact and rollback capability are evaluated appropriately for the risk level.

**Changing a version in a build file is not proof the patch reached production.** Link commit, build ID, artifact digest, and running deployment to confirm deployed status.

## 9. Integrating checks into CI without making scanners the sole metric

A reference pipeline:

```mermaid
flowchart LR
    A["Pull request / commit"] --> B["Resolve dependencies & build"]
    B --> C["Unit / integration tests"]
    B --> D["SCA / policy checks"]
    C --> E{"Meets thresholds?"}
    D --> E
    E -->|Pass| F["Artifact + SBOM / report"]
    E -->|Fail| G["Review, fix, or controlled exception"]
```

Not every project needs every scan at the same trigger point. A pragmatic strategy:

- **On pull requests:** detect new dependencies, version changes, source changes, and critical new findings.
- **On releases:** scan actual artifact scope and store build-linked evidence.
- **On schedule:** re-scan active versions to catch advisories published **after** the application shipped, even when code has not changed.
- **On urgent alerts:** identify affected releases and services and make risk-based remediation decisions.

### 9.1. Choosing purposeful quality gates

A useful CI rule typically answers:

1. Which findings must block merge/release immediately per policy?
2. Does it distinguish **newly introduced vulnerabilities** from pre-existing issues with an active remediation plan?
3. When the advisory database is unreachable, does the job **fail** or record "unable to verify"? Who decides?
4. Does every exception require approval, an owner, and a review date?
5. Where do developers see the **component, dependency path, and recommended action**?

**Illustrative** policy examples, not mandatory standards:

| Signal | Sample action |
| --- | --- |
| New dependency added from outside allowlisted repositories | Block until verified/approved |
| Finding directly affects a sensitive data-processing path | Prioritize fixing before release |
| Pre-existing finding with an active approved exception | Continue tracking; do not silently discard |
| Scan lacks advisory feed data | Record indeterminate status; handle per pipeline risk |
| Noisy alert caused by package misidentification | Fix metadata/mapping and record evidence; do not arbitrarily disable the whole scanner |

Avoid mechanical thresholds like "block everything with CVSS >= X regardless of context" without evaluating impact, urgency, and remediation capacity. Technical thresholds can assist automation, yet **must pair with clear rationale and exception workflows**.

### 9.2. Guard scan-job privileges

Dependency scanners are external software too. When running in CI, manage the scanner's own origin and version, apply least privilege, avoid leaking secrets into logs/reports, and avoid running untrusted PR code alongside release tokens.

Reports containing internal package names, infrastructure paths, or sensitive metadata should be shared within appropriate access boundaries. Automation does not remove pipeline data-protection requirements.

## 10. Managing exceptions, false positives, and missing data

Not every finding can be fixed via a same-day upgrade. However, an unjustified "ignore" makes the issue disappear from dashboards without disappearing from the product.

A high-quality exception record should contain:

```yaml
# ILLUSTRATIVE DATA, not a real advisory.
finding: ADV-DEMO-001
component: com.example.codec:document-codec
affectedVersion: 1.8.0
scope: invoice-import-runtime
decision: temporary-mitigation
reason: >
  Restricted file upload stream and currently testing compatible
  upgrade path with document-reader library.
owner: security-and-platform-team
reviewBefore: 2027-01-15
```

This YAML snippet **only illustrates the structure of an assessment record**; it is not a specific scanner's suppression config. Field names and values are lesson-invented and should not be copied verbatim into production.

Reasons an expiration date is needed:

- Conditions making the code unaffected **may change** as features are added.
- A fixed version **may be released** after the initial assessment.
- An exception acceptable at low exposure may become unsuitable once a service opens to the Internet.
- Advisory data **may be revised** as more evidence emerges.

**False positives** need analysis: did the scanner match the wrong coordinates, version range, or actual artifact? If misidentified, fix evidence or exclude **narrowly**, rather than disabling an entire class of tool warnings.

**False negatives** also exist: scanners can miss issues due to stale feeds, shaded code, out-of-scope components, or unpublished flaws. Thus, a scan reporting "no issues found" must never be interpreted as absolute safety.

## 11. Testing external components: SCA does not replace behavioral checks

A scanner can report "the dependency is on a version outside known affected ranges," yet it does not verify every aspect of **how the application uses** that library.

For example, a document-import API can establish clear boundaries:

```java
// DocumentDecoder.java
@FunctionalInterface
public interface DocumentDecoder {
    DecodedDocument decode(byte[] data) throws DocumentDecodeException;
}
```

```java
// DecodedDocument.java
import java.util.Objects;

public final class DecodedDocument {
    private final String documentId;

    public DecodedDocument(String documentId) {
        this.documentId = Objects.requireNonNull(documentId, "documentId");
    }

    public String documentId() {
        return documentId;
    }
}
```

```java
// DocumentDecodeException.java
public final class DocumentDecodeException extends Exception {
    public DocumentDecodeException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// DocumentImportException.java
public final class DocumentImportException extends RuntimeException {
    public DocumentImportException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

```java
// DocumentImportService.java
import java.util.Objects;

public final class DocumentImportService {
    private static final int MAX_INPUT_BYTES = 1_048_576;
    private final DocumentDecoder decoder;

    public DocumentImportService(DocumentDecoder decoder) {
        this.decoder = Objects.requireNonNull(decoder, "decoder");
    }

    public DecodedDocument importDocument(byte[] data) {
        if (data == null || data.length == 0 || data.length > MAX_INPUT_BYTES) {
            throw new IllegalArgumentException("Invalid document size");
        }

        try {
            DecodedDocument result = decoder.decode(data.clone());
            if (result == null || result.documentId().isBlank()) {
                throw new IllegalStateException("Invalid decoded document");
            }
            return result;
        } catch (DocumentDecodeException cause) {
            throw new DocumentImportException("Could not decode document", cause);
        }
    }
}
```

This example uses `String.isBlank()`, available since Java 11. `DocumentDecoder` is an **internal contract**; a real implementation can wrap a reviewed external library. These Java files are standalone files in the same package when integrated into a project.

This is not a **sandbox**. If a malicious decoder runs in the same process, the interface and input size check do not prevent it from using process privileges. Small files can still trigger large memory/CPU usage while decoding; for high-risk inputs, add time/resource limits, execution isolation, or appropriate handling.

### 11.1. JUnit tests checking input and failure contracts

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class DocumentImportServiceTest {
    @Test
    void validDocumentReturnsDecodedResult() {
        DocumentDecoder decoder = data -> new DecodedDocument("DOC-100");
        DocumentImportService service = new DocumentImportService(decoder);

        assertEquals("DOC-100",
                service.importDocument(new byte[] {1, 2}).documentId());
    }

    @Test
    void emptyInputNeverReachesDecoder() {
        DocumentDecoder decoder = data -> {
            throw new AssertionError("Decoder must not be called");
        };
        DocumentImportService service = new DocumentImportService(decoder);

        assertThrows(IllegalArgumentException.class,
                () -> service.importDocument(new byte[0]));
    }

    @Test
    void decoderFailureRemainsARealFailure() {
        DocumentDecodeException failure =
                new DocumentDecodeException("Bad format", null);
        DocumentImportService service = new DocumentImportService(data -> {
            throw failure;
        });

        DocumentImportException actual = assertThrows(
                DocumentImportException.class,
                () -> service.importDocument(new byte[] {3}));

        assertSame(failure, actual.getCause());
    }

    @Test
    void invalidDecoderResultIsNotAccepted() {
        DocumentImportService service =
                new DocumentImportService(data -> new DecodedDocument(" "));

        assertThrows(IllegalStateException.class,
                () -> service.importDocument(new byte[] {4}));
    }
}
```

The test suite protects **application boundary behavior**, not proof that `document-codec` or a specific external library is patched. Combine:

| Evidence | What does it prove? |
| --- | --- |
| SCA on new resolved graph | Known advisories in the scan scope matched against present components |
| Artifact/origin verification | Artifact bytes and download sources match trusted metadata per configuration |
| Adapter unit tests | Inputs, outputs, and errors conform to application contract |
| Integration tests with real library | Real processing paths with valid, invalid, and critical boundary inputs |
| Resource limit / isolation tests | How the application handles abnormal time/memory/process conditions within test scope |
| Operational monitoring | Detecting anomalies and impact scope after deployment |

**No single signal replaces all others.** The goal is evidence matched to real risk paths.

## 12. Measuring component-check effectiveness without chasing "0 warnings"

A dashboard showing only "0 vulnerabilities" easily creates overconfidence. Add metrics indicating **detection quality and remediation capacity**:

| Signal | Purpose | What to avoid |
| --- | --- | --- |
| Scan coverage by module/artifact | Know what was actually checked | Summing counts across overlapping scopes |
| Ratio of components with clear identity/version | Assess traceability | Treating any generated SBOM file as complete |
| New vs. open findings | Track emerging vs. backlog risk | Counting raw volume without considering impact |
| Time to triage findings | Measure team responsiveness | Encouraging fake closures to improve metrics |
| Time to remediate by risk level | Track verified fixes | Applying one rigid SLA to every flaw type |
| Expiring exceptions | Prevent temporary mitigations from becoming permanent | Ownerless or unreviewed suppressions |
| Advisory database freshness | Know when results may be stale | Reading a stale green scan as current proof |
| Whether deployed build was scanned | Link reports to actual running artifacts | Substituting branch scans for production |

When fresh advisory data cannot be fetched, the system should report **incomplete or indeterminate scan** per tool mechanisms instead of "no vulnerabilities found." That helps decision-makers gauge trust in the result.

## 13. Common misconceptions

### "Green CI scan means all libraries are safe"

No. Scanners only evaluate targets, data feeds, and rules supported at scan time. Unknown bugs, novel malware, misconfigurations, and behavioral flaws can sit outside scope.

### "Reading declared dependencies is enough"

Insufficient. Resolver-chosen transitive versions, build plugins, packaged artifacts, and base images affect the outcome. State scope and gather actual evidence.

### "Seeing a High advisory proves the system is being exploited"

No. An advisory provides a reason to investigate, not proof of active exploitation. Assess usage paths, inputs, and exposure; at the same time, do not treat lack of exploit proof as absolute safety.

### "No CVE means no vulnerability"

Not every flaw is reported as a CVE, and discovery/disclosure can lag behind bug existence. Risks also involve artifact provenance, CI privileges, or API misuse.

### "Just force all transitive dependencies to the latest version"

Forcing an incompatible version can break runtime or alter behavior. Prefer supported upgrade paths, review the graph, and test real usage paths.

### "Ignoring a finding reduces risk"

Ignoring/suppressing only hides alerts, not code issues. If justified as unaffected or temporarily mitigated, record evidence, ownership, and re-evaluation conditions.

### "Upgraded, tests green, so definitely patched"

Verify the resolved version, actually packaged artifact, origin, and deployment of the new build. Green tests only cover tested cases.

### "There must be one standard scanner for every situation"

Tools differ in scope and capability: Maven/Gradle analysis, SBOM scanning, container scanning, license checks, artifact verification. Pick tools to match the system and policy rather than mistaking one tool for complete control.

## 14. Checklist when reviewing automated check results

When reading an external-component finding, ask:

1. Which specific **commit, build, or artifact** does the report cover?
2. How far does scope extend across **runtime, compile, test, build plugins, and containers**?
3. Is the component accurately identified by **name, version, and origin**?
4. Is it a direct or transitive dependency? Can its introduction path be traced?
5. Where does the advisory or warning rule come from; is it current and applicable to this version?
6. Is the affected processing path actually used by the application? Is untrusted data involved?
7. How are consequences, exposure, and component privileges evaluated?
8. Is the patch/remediation **verified compatible**?
9. After updating, do the dependency graph, lockfile/SBOM, and artifact reflect the expected version?
10. Are there unit/integration tests and failure checks matching the risk path?
11. If an exception is accepted, does it have a **reason, owner, and expiration date**?
12. Are incomplete scans or unreachable feeds explicitly flagged instead of reported as "green"?

## 15. Practice exercise

A Java service accepts user-uploaded PDF files. The project directly declares a document-parsing library and uses an artifact-packaging plugin in CI. Illustrative report:

```text
Application: invoice-import-service
Direct dependency: com.example.docs:document-reader:2.4.1
Transitive dependency: com.example.codec:document-codec:1.8.0
Finding: ADV-DEMO-001 (hypothetical)
Description: decoder can suffer excessive resource usage on crafted input
Fixed version in exercise scenario: document-codec 1.8.2
Scan scope: application runtimeClasspath
Missing info: build plugin versions and container image package scope
```

All names, advisory IDs, and versions are **for exercise purposes only**, not real scan results.

Solve:

1. Distinguish direct dependencies, transitive dependencies, and build tools. Why is a runtime report insufficient to evaluate the whole pipeline?
2. State an appropriate Gradle or Maven command to inspect the **resolved version and path bringing `document-codec` into the application**. Distinguish command output from deployed-artifact evidence.
3. List questions needed to evaluate impact when the service accepts user PDFs. How do untrusted inputs and resource limits affect risk?
4. Propose **at least two remediation options**, such as upgrading the parent library or applying a verified constraint, and state the risks of forcing incompatible transitive versions.
5. Describe evidence to gather after fixing: graph, tests, re-scan results, SBOM, checksums/provenance if controlled, and running artifact.
6. Suppose the scanner cannot reach the advisory database yet the pipeline outputs "0 findings." Why is that misleading? How should status be reported?
7. Design a pull request quality gate: what must block; what needs risk review; which fields must exceptions include?
8. Write a Java/JUnit test at the file-ingestion boundary verifying the decoder **is not called** when a file is empty or exceeds the size limit. Explain why this test does not prove the external library is free of vulnerabilities.
9. One month later, a new advisory appears for the running version even though code has not changed. State the detection mechanism and how to link affected releases.
10. If someone proposes "turn off the scanner because we can't fix it today," what evidence, ownership, and plan would you require before deciding?

**Hint:** a strong answer does not stop at "update to the latest version." It must clarify **which bytes are used, what the warning says, how the application could be impacted, how remediation works, and what evidence proves the fix reached the right artifact**.

## Key takeaways

Automated external-component checks turn the question "which libraries do we have and what known issues exist?" into **traceable, actionable evidence**. Scan the right dependency graphs and artifacts, understand advisory feeds, analyze impact conditions, act according to risk, and re-verify resolved versions and post-upgrade behavior. SCA, lockfiles, SBOMs, dependency verification, and testing each answer a different piece of the puzzle; **zero warnings is never absolute safety proof**. Good control exists when the team knows **what was checked, what remains uncertain, and who owns the next step**.
