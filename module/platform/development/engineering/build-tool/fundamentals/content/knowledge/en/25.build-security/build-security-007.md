# Vulnerability and License Scanning Within the Build Process

A Java project rarely contains only source code written by the team. Applications typically depend on many external libraries, and each library can pull in other dependencies. These components can contain security vulnerabilities, use licenses incompatible with how the product is distributed, or change status over time.

Scanning for vulnerabilities and licenses within the build process helps teams catch risks before merging or releasing. Scanning must cover both direct and transitive dependencies, distinguish runtime libraries from build-only tools, produce traceable reports, and enforce clear remediation policies.

Two goals must be distinguished:

- **Vulnerability scanning:** finding component versions associated with disclosed vulnerabilities and evaluating risk severity.
- **License scanning:** identifying the licenses of used components and checking whether they comply with the project's distribution policy.

A passing scan does not by itself prove software is secure or that every dependency's usage is license-compliant. Scanners provide data and alerts; teams must assess findings, remediate dependencies, or record controlled exceptions.

## 1. Why Scan Directly Within the Build Process?

A dependency can be added to a project with a single declaration line, yet its impact extends much further.

Gradle example:

```groovy
dependencies {
    implementation 'org.example:client-library:2.4.1'
}
```

`client-library` may depend on an HTTP client, JSON parser, logging framework, and many other components. If a transitive dependency has a vulnerability, the application can still be affected even if the team's code does not directly call the vulnerable API.

A dependency can also carry a license incompatible with the product's distribution model. Checking only the libraries developers declare directly misses the bulk of the dependency graph.

Scanning in the build brings several benefits:

- Detecting vulnerable dependencies before release.
- Identifying libraries with licenses needing review.
- Producing consistent reports for pull requests, main branches, and releases.
- Tracking risk changes when dependencies are upgraded or downgraded.
- Supporting SBOM generation for component inventory.
- Preserving evidence for investigations and audits.
- Setting quality gates to prevent severe risks from reaching releases.

The earlier scanning runs, the lower remediation costs typically are. An alert raised when adding a dependency is easier to investigate than one discovered after the artifact has been released.

## 2. Distinguishing Types of Security Scans

Vulnerability and license scanning of dependencies typically falls under Software Composition Analysis (SCA). SCA focuses on used software components and their metadata.

It differs from other types of checks:

| Check Type | Primary Scope | Example Findings |
|---|---|---|
| SCA | Direct and transitive dependencies | Libraries with CVEs, restricted licenses |
| SAST | Source code written by the project | SQL injection, unsafe data handling |
| Secret scanning | Source, history, and files | Committed API tokens or private keys |
| Container scanning | Images and packages inside containers | Vulnerable OS packages |
| IaC scanning | Infrastructure configurations | Publicly exposed storage, overly broad permissions |
| Dynamic testing | Running application | Security bugs exploitable via requests |

A mature pipeline may combine multiple scan types. However, each tool answers a different set of questions. SCA does not replace SAST; container scanning does not replace inspecting dependencies inside a JAR.

## 3. Direct and Transitive Dependencies

Direct dependencies are explicitly declared in build files. Transitive dependencies are brought into the graph by another dependency.

Example:

```mermaid
flowchart TD
    A["Java Application"] --> B["web-client"]
    A --> C["json-library"]
    B --> D["http-core"]
    B --> E["compression-library"]
    C --> F["common-utils"]
    E --> F
```

If `common-utils` has a vulnerability, the application may be affected via both branches despite not declaring it directly.

When scanning, identify:

- Direct dependencies.
- Transitive dependencies.
- Final resolved versions.
- Configurations or scopes each dependency belongs to.
- Whether a dependency is inside the release artifact or only used for build/testing.
- Whether a dependency is packaged inside a fat JAR, WAR, or container image.

### 3.1. Runtime vs. Build-Time Scope

Not every dependency present in a build is distributed with the application.

For instance, Maven has scopes:

- `compile`.
- `runtime`.
- `provided`.
- `test`.
- `system`.
- `import` in `dependencyManagement`.

Gradle has configurations such as:

- `implementation`.
- `api`.
- `compileOnly`.
- `runtimeOnly`.
- `testImplementation`.
- `testRuntimeOnly`.
- `annotationProcessor`.
- `buildscript`/plugin classpaths.

A test-only library may not end up in the runtime artifact, yet still poses risks in the CI environment. Build plugins can also execute code inside the pipeline and require security governance.

Therefore, maintain at least two perspectives:

1. **Runtime/product inventory:** components included in the product or present when the application runs.
2. **Build/test tool inventory:** plugins, compiler extensions, test frameworks, and tools executed in the pipeline.

Do not ignore build-time dependencies just because they are absent from the released JAR. A compromised plugin can directly affect artifact creation.

## 4. How Are Dependency Vulnerabilities Identified?

Security databases record vulnerabilities using identifiers and details about affected components and versions.

Common data sources:

- CVE (Common Vulnerabilities and Exposures).
- NVD (National Vulnerability Database).
- GHSA (GitHub Security Advisories).
- OSV (Open Source Vulnerabilities).
- Library publisher advisories.
- Aggregated security databases maintained by scanner vendors.

Scanners attempt to map resolved dependencies to package and version entries in vulnerability data. Mapping can be imperfect, especially for artifacts with missing metadata, forked packages, or similar product names.

### 4.1. CVEs and Affected Versions

An advisory typically describes:

- Affected component.
- Vulnerable version range.
- Fixed version if available.
- Exploitation conditions.
- Severity level.
- Remediation or mitigation guidance.

Illustrative example:

```text
Component: example-parser
Installed version: 1.8.2
Affected versions: 1.0.0 through 1.8.4
Fixed version: 1.8.5
Advisory: CVE-YYYY-NNNN
Severity: High
```

This is synthetic data illustrating how to read a report, not an actual advisory.

Do not simply match library name strings in a report. Verify package coordinates, version, ecosystem, and affected version range.

### 4.2. CVSS and Severity Levels

CVSS (Common Vulnerability Scoring System) provides a score and severity rating based on technical characteristics of a vulnerability.

Common bands:

| Level | Common CVSS Range |
|---|---:|
| Critical | 9.0–10.0 |
| High | 7.0–8.9 |
| Medium | 4.0–6.9 |
| Low | 0.1–3.9 |
| None | 0.0 |

These bands aid rapid triage, but should not be the sole criterion for remediation decisions.

CVSS does not by itself answer:

- Does the application invoke the vulnerable code?
- Is the component exposed to the Internet?
- Is there a public exploit or active exploitation?
- Is a compatible patch available?
- Are runtime mitigations in place?
- Is the dependency only on the test classpath or runtime?
- What sensitive data could be affected?

### 4.3. Evaluating Exploitability and Relevance

A High alert does not necessarily carry the same risk in every application. Teams should evaluate:

- **Severity:** published score and severity rating.
- **Exploitability:** conditions and ease of exploitation.
- **Known exploitation:** whether evidence of active exploitation exists.
- **Reachability:** whether the application can reach the vulnerable code or execution path.
- **Exposure:** whether the component is accessible over the network or via untrusted input.
- **Impact:** consequences if exploitation succeeds.
- **Fix availability:** whether a compatible patched version exists.
- **Compensating controls:** whether verified mitigations exist.

Some platforms provide EPSS or exploitation signals. These are supplemental prioritization inputs, not definitive proof that a vulnerability will or will not be exploited.

### 4.4. Not Every Alert Is a Final Conclusion

False positives can occur when a scanner mis-maps a package or fails to distinguish a fork. False negatives can occur when advisories are not yet updated, package metadata is incomplete, or versions are misidentified.

Therefore, verify significant findings against official advisory sources and publisher details.

## 5. How Should Software Licenses Be Checked?

Dependencies can be distributed under many kinds of licenses. A license governs permissions to use, modify, and distribute, along with accompanying obligations.

Common license categories:

- Permissive licenses.
- Copyleft licenses.
- Weak copyleft licenses.
- Proprietary/commercial licenses.
- Dual-license or multi-license options.
- Unknown licenses or unclear metadata.

You cannot conclude a dependency is suitable merely from its library name or because it is free to download.

### 5.1. Common License Examples

| License | General Category | Considerations |
|---|---|---|
| MIT | Permissive | Retain copyright and license notices |
| Apache-2.0 | Permissive | Retain license/notice; includes patent clauses |
| BSD-2-Clause | Permissive | Retain copyright and disclaimer |
| BSD-3-Clause | Permissive | Adds non-endorsement clause for author names |
| MPL-2.0 | Weak copyleft | Obligations may apply to modified MPL-covered files |
| LGPL | Weak copyleft | Linking and distribution mechanics must be reviewed |
| GPL | Strong copyleft | Distribution obligations may affect combined products |
| AGPL | Strong network copyleft | Must evaluate network service provisioning scenarios too |

This table provides high-level descriptions only. Applicability depends on the exact license text, version, how software is combined and distributed, and organizational policy.

### 5.2. License Metadata Can Be Incomplete

POM or package metadata may list a license identifier, yet that metadata can be:

- Missing.
- Using non-standard names.
- Listing multiple licenses.
- Not reflecting actual files in the source archive.
- Outdated relative to the current version.
- Ambiguously describing dual-license choices.

If a scanner reports `UNKNOWN` or `NOASSERTION` for a license, do not automatically treat it as permissive. Inspect the POM, `LICENSE`, `NOTICE`, official repository, and publisher documentation.

### 5.3. SPDX Identifiers

SPDX provides standardized identifiers to describe licenses. Examples:

```text
MIT
Apache-2.0
BSD-3-Clause
MPL-2.0
GPL-3.0-only
GPL-3.0-or-later
NOASSERTION
```

Some licenses have `only` or `or-later` variants; they are not synonymous. Compound license expressions can also use `AND`/`OR` to describe choices or combined licenses.

Example:

```text
MIT OR Apache-2.0
```

This expression denotes a choice as modeled by SPDX metadata; do not misinterpret it as an obligation to comply with both simultaneously. When a license choice exists, verify publisher terms and organizational policy.

## 6. License Scanning Is Not Copyright Header Checking

Some plugins check license headers inside source files to ensure source files carry a standard copyright notice. That is a different task from identifying licenses of third-party dependencies.

Distinguish between:

- **Source license header check:** whether project source files have the required header.
- **Third-party dependency license inventory:** which licenses external libraries use.
- **License policy/compliance review:** whether those licenses fit how the product is used and distributed.

A plugin checking source headers cannot replace an SCA license scan. Conversely, a dependency license report does not ensure all team-written source files carry required headers.

## 7. Dependency Vulnerability Scanning Tools

Many tools can integrate into builds or CI.

| Tool / Tool Group | Common Scope |
|---|---|
| OWASP Dependency-Check | Identifies dependencies and checks against vulnerability data |
| OSV-Scanner | Matches dependencies/lockfiles against OSV data |
| Trivy | Scans dependencies, container images, and various artifacts |
| Grype | Scans packages and images against vulnerability databases |
| Snyk Open Source | Analyzes dependencies, advisories, and remediation advice |
| GitHub dependency alerts | Dependency alerts in supported repositories |

Each tool differs in package identification, advisory sources, ecosystem coverage, and database update policies. You can run one primary tool on pull requests and add others at release time or on a schedule if needed.

### 7.1. Choosing a Tool for Your Needs

When selecting a tool, evaluate:

- Support for Maven and Gradle.
- Transitive dependency detection.
- Understanding of lockfiles and resolved graphs.
- Vulnerability data sources and update frequency.
- License scanning and license report export.
- Support for CycloneDX or SPDX SBOMs.
- Offline mode or internal mirror support.
- Quality gates and suppression policies.
- Exporting reports in JSON/SARIF/HTML.
- How API keys and credentials are protected.
- Cost, privacy, and where data is processed.

Do not pick a tool simply because it produces more alerts. Accuracy, explainability, and remediation workflows determine real value.

## 8. Integrating Vulnerability Scanning into Maven

OWASP Dependency-Check provides a Maven plugin. The plugin analyzes dependencies and matches them against supported vulnerability data.

Example configuration in `pom.xml`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.owasp</groupId>
            <artifactId>dependency-check-maven</artifactId>
            <version>12.1.0</version>
            <executions>
                <execution>
                    <id>dependency-vulnerability-scan</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <failBuildOnCVSS>7.0</failBuildOnCVSS>
                <formats>
                    <format>HTML</format>
                    <format>JSON</format>
                </formats>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The plugin version in the example is pinned for illustration; projects should select a vetted version and update per tool policy.

Run:

```bash
./mvnw clean verify
```

Or invoke the goal directly:

```bash
./mvnw org.owasp:dependency-check-maven:12.1.0:check
```

The plugin can produce HTML and JSON reports. Default locations are typically under `target/dependency-check-report.*`; inspect actual project configuration to set accurate report upload paths.

### 8.1. Vulnerability Database

Dependency-Check requires advisory data to analyze. The first run can take time to update the database; in CI, repeated updates can slow pipelines or hit data service rate limits.

You should:

- Use an API key if the data source requires and provides one.
- Store keys in a secret store.
- Never print keys in logs or put them in the POM.
- Use caching or a properly managed database.
- Monitor database update timestamps.
- Never treat results from a stale database as current state.
- Have a strategy when the scanner cannot reach advisory sources.

Do not permanently disable database updates just to make pipelines faster.

### 8.2. Limits of Severity Gates

Setting a CVSS threshold of 7.0 in the example fails the build on alerts meeting the configured threshold. This helps block High/Critical alerts on the chosen scale, but can generate many failures if a project has an old backlog.

In practice, establish a baseline, separate new findings from existing ones, prioritize runtime dependencies, and define exception handling. A CVSS threshold is one part of policy, not the entire evaluation process.

## 9. Integrating Vulnerability Scanning into Gradle

OWASP Dependency-Check also provides a Gradle plugin.

Example `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'org.owasp.dependencycheck' version '12.1.0'
}

dependencyCheck {
    failBuildOnCVSS = 7.0
    formats = ['HTML', 'JSON']
}
```

Run the task:

```bash
./gradlew dependencyCheckAnalyze
```

You can wire the task into the project's verification lifecycle if the team wants it to run during mandatory builds. One way is making `check` depend on the scan task:

```groovy
tasks.named('check') {
    dependsOn tasks.named('dependencyCheckAnalyze')
}
```

This makes dependency scanning part of the `check` task. Consider database update time and running on every developer build; fast local modes and mandatory CI checks can be separated if policy permits, provided release pipelines never skip mandatory scans.

### 9.1. Selecting Configurations to Scan

Gradle projects have many configurations. Understand which configurations the scanner analyzes and whether results reflect runtime or the entire dependency graph.

In multi-project builds, ensure every released module is scanned. A root-level task does not automatically cover every subproject unless plugins or configurations are properly applied.

## 10. License Scanning with Maven

The Maven License Plugin can generate reports on third-party dependencies. Illustrative example:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.codehaus.mojo</groupId>
            <artifactId>license-maven-plugin</artifactId>
            <version>2.5.0</version>
            <executions>
                <execution>
                    <id>third-party-license-report</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>aggregate-add-third-party</goal>
                    </goals>
                </execution>
            </executions>
            <configuration>
                <thirdPartyFilename>THIRD-PARTY.txt</thirdPartyFilename>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Specific plugins and goals must be verified for the chosen version. A third-party report inventories libraries and license metadata; it does not decide on its own that every license is permitted in the product.

Run:

```bash
./mvnw verify
```

After running, inspect the report generated in `target` or the configured location. If the plugin fails to identify a license, investigate rather than ignoring that component.

### 10.1. Reading License Reports

Reports should be grouped by:

- Dependency and version.
- License identifier or license name.
- Direct/transitive.
- Consuming module.
- Identification status.
- Accompanying license files or instructions.

If a dependency declares multiple licenses, read the expression and source documentation. Never pick a convenient license arbitrarily without basis.

## 11. License Scanning with Gradle

A popular option is the Dependency License Report plugin.

Example configuration in `build.gradle`:

```groovy
plugins {
    id 'java'
    id 'com.github.jk1.dependency-license-report' version '2.9'
}
```

Run the task:

```bash
./gradlew generateLicenseReport
```

The plugin generates license reports for the dependency graph per its configuration. Report paths can be customized; inspect task outputs and documentation for the version in use.

In multi-module projects, confirm the report covers all released modules. If modules have separate dependencies or publications, you may need an aggregate report or root-project configuration.

### 11.1. Reports Do Not Replace Policy

A license report is an inventory. Teams must map licenses to policy:

- Allowed: usable under defined conditions.
- Restricted: requires review or approval.
- Prohibited: must not enter the product unless policy explicitly changes.
- Unknown: requires further verification.

Do not automatically classify unknown licenses as allowed. Missing or inaccurate metadata must be treated as an incomplete item.

## 12. Evaluating Licenses by Product Distribution Model

A dependency used internally can trigger different obligations when distributed. Consider:

- Whether the product is proprietary, open source, or combined.
- Whether the dependency is packaged directly, shaded, statically linked, or dynamically linked.
- Whether the dependency's source code is modified.
- Whether the product is distributed as binaries or source.
- Which license/notice files end users receive.
- Whether obligations require providing source code or modification notices.
- Whether patent, attribution, or trademark clauses apply.
- Whether commercial licenses or custom terms exist.

Do not deduce legal obligations solely from labels like permissive or copyleft. Read the license text and organizational policy; escalate complex cases to legal or compliance owners.

### 12.1. Licenses of Transitive Dependencies

A direct dependency licensed under Apache-2.0 does not mean the entire graph is Apache-2.0. It may pull in dependencies under MIT, BSD, EPL, or other licenses.

Thus, license inventories must cover transitive dependencies and the modules actually released.

### 12.2. Licenses of Plugins and Build Tools

Plugins or tools running only in CI are still software used by the organization. Even when not distributed with the product, their licenses may still matter for internal organizational tool usage.

Separate product dependency reports from build tooling dependency reports so reviewers clearly understand scope.

## 13. Generating an SBOM to Support Inventory

An SBOM (Software Bill of Materials) is a structured list of software components in a product or artifact.

An SBOM typically describes:

- Component name.
- Version.
- Package URL (`purl`) if available.
- Supplier or publisher if known.
- Dependency relationships.
- Licenses.
- Hashes.
- External references.
- Vulnerability information in some extended formats.

Two common formats are CycloneDX and SPDX.

An SBOM helps:

- Know which libraries a product contains.
- Find affected products when a new CVE emerges.
- Support license inventories.
- Provide information to customers or operations teams.
- Bind dependencies to specific artifacts.

An SBOM does not by itself prove an artifact is safe or its licenses are approved. It serves as input to analysis and governance workflows.

### 13.1. Generating an SBOM from the Resolved Graph

An SBOM should reflect the actual dependency graph resolved for the artifact, not just the declared dependencies in build files.

If a build has multiple variants or modules, per-artifact SBOMs or an aggregate SBOM with clearly stated scope may be needed.

When releasing a fat JAR or container image, check whether the SBOM covers the actual packaged components. Dependencies omitted from the artifact may still appear in graph reports, so distinguish build inventory from product inventory.

### 13.2. Binding the SBOM to the Release

Store the SBOM alongside the version, commit SHA, and artifact checksum. If an SBOM was generated from a different build or source revision, it may not accurately describe the released artifact.

When dependencies change, regenerate the SBOM and store it with the corresponding release.

## 14. Setting Quality Gates in CI

Scanners can produce hundreds of alerts. If every alert fails the build, teams face noise from false positives or legacy backlogs, rendering CI ineffective. If no alert blocks builds, severe risks slip through.

A policy must balance protection with actionability.

### 14.1. Example Policy by Severity and Context

| Condition | Suggested Action |
|---|---|
| Critical with patch affecting runtime | Block merge/release per policy |
| Newly detected High in runtime dependency | Block or require urgent approval |
| Medium exploitable from untrusted input | Prioritize and potentially block based on exposure |
| Low with no relevant exploitation path | Record and remediate on schedule |
| Proven false positive with evidence | Suppress with rationale, owner, and expiration |
| Policy-prohibited license | Block publication until replaced or approved |
| Unknown license | Require review before release |
| Restricted license | Route to compliance/legal review per workflow |

This is an illustrative template only. Thresholds and actions should reflect your threat model, product, contractual obligations, and organizational policies.

### 14.2. Block New Alerts Rather Than Keeping CI Permanently Red

For mature projects, old findings may already exist. A practical rollout approach:

1. Create a reviewed baseline.
2. Record existing findings.
3. On pull requests, diff new findings against the baseline.
4. Block new findings exceeding policy thresholds.
5. Track the legacy backlog with owners and deadlines.
6. Periodically tighten the baseline after remediation and review.

Do not silently strip all legacy findings from reports. Baselines control regressions, while backlogs must still be tracked and remediated.

### 14.3. Scheduled Scanning Outside Builds

A dependency unchanged today can have a new CVE disclosed tomorrow. Therefore, scanning only on commits is insufficient.

Have scheduled scans to:

- Resolve or inspect current dependencies.
- Update vulnerability databases.
- Re-scan released artifacts when new advisories appear.
- Create tickets for new findings.
- Refresh SBOMs and inventories.

Scheduled scans do not replace pull request scans. The two complement each other.

## 15. Handling False Positives and Suppressions

Scanners can misreport due to package mapping or incomplete data. Suppression is a mechanism to exclude a specific finding from blocking or mark it as reviewed.

Never suppress merely because an alert failed the build.

Before suppressing, verify:

- Whether the dependency and version are accurate.
- Whether the CVE/advisory applies to this package.
- Whether a fork or custom patch is present.
- Whether the vulnerable code is inside the artifact.
- Whether a call path reaches the affected code.
- Whether a patch or mitigation exists.
- Who is responsible for re-reviewing it.

Illustrative suppression file example for Dependency-Check:

```xml
<suppressions>
    <suppress>
        <notes>
            Placeholder example only. Replace with a reviewed finding,
            documented evidence, owner and review ticket.
        </notes>
        <cve>CVE-YYYY-NNNN</cve>
    </suppress>
</suppressions>
```

The CVE in the example is a placeholder, not an actual finding. Suppression structure must match the schema of the exact scanner version used.

Each exception should be managed with:

- Finding ID or CVE.
- Component and version.
- Suppression rationale.
- Technical evidence.
- Owner.
- Ticket or review decision.
- Approval date.
- Expiration or re-review date.
- Mitigations.

Avoid broad wildcards suppressing an entire package or all CVEs without strong justification. Suppression must never become a way to disable the scanner.

## 16. Remediating Vulnerabilities Detected by Scanners

Once a finding is confirmed, remediation typically includes:

1. Identifying the dependency and path pulling it into the graph.
2. Identifying affected scope/configurations and artifacts.
3. Reading the advisory and affected version range.
4. Identifying the patched version or mitigations.
5. Checking API, JDK, and dependency graph compatibility.
6. Upgrading the direct dependency or parent dependency pulling the transitive one.
7. Running compile, unit tests, and integration tests.
8. Re-scanning to confirm the finding is gone.
9. Updating lockfiles, BOMs, or version catalogs if needed.
10. Saving reports and remediation decisions.

If no compatible patch exists, you may need to remove the library, replace it, disable affected features, or apply mitigations. Record decisions with a review deadline.

### 16.1. Do Not Blindly Force Transitive Dependency Versions

If a parent dependency pulls in a vulnerable version, forcing a newer transitive version can break compatibility.

Before overriding, check:

- Versions supported by the parent dependency's publisher.
- API/binary compatibility.
- Related dependencies.
- Test results.
- Runtime behavior.
- Release notes of the chosen version.

Prefer upgrading the parent dependency to an updated release whenever possible. Overrides should be used only with full understanding and thorough testing.

## 17. Scanning Dependencies in Containers and Final Artifacts

A Java project may build a JAR and package it into a container image. Scanning the build dependency graph does not necessarily cover the whole image.

A container can hold:

- JRE or JDK base image.
- OS packages.
- Native libraries.
- Application JARs.
- Agents or sidecar binaries.
- Scripts and config files.

Therefore, scan both the Java dependency graph and the final container image if the product is distributed as a container.

For fat JARs, shaded JARs, or WARs, verify which libraries are actually packaged. A test-only dependency may be absent from the product, while an embedded library may no longer appear under its original package coordinates if shaded/relocated.

Scanning the final artifact reconciles inventory with the actual product.

## 18. Reporting and Preserving Evidence

Scan results must be archived so reviewers can inspect them.

A useful report bundle can include:

- Vulnerability report in HTML or JSON.
- License inventory.
- CycloneDX or SPDX SBOM.
- Diff of new findings vs. baseline.
- Suppression/exception records.
- Commit SHA and version.
- Scanner version.
- Vulnerability database update timestamp.
- Quality gate outcome.

Archive reports even when builds fail to aid investigation. However, release artifacts should be published only when mandatory policy gates pass.

Never put API keys, tokens, or sensitive data into reports. If reports contain internal details, restrict access and retention per policy.

## 19. Managing Scanners and Vulnerability Data

The scanner itself and the data it relies on must also be governed.

Principles:

- Pin plugin or scanner versions.
- Upgrade scanners periodically.
- Track release notes and database source changes.
- Update vulnerability databases frequently enough.
- Record the scanner version in reports.
- Monitor network errors, rate limits, and database updates.
- Never turn a database update failure into a "no vulnerabilities found" result.
- Provide a way to re-run scans when advisory sources recover.

If a scanner cannot download updated data, the proper status is scan incomplete or stale data, not clean.

In CI, distinguish between:

- Scan completed with findings.
- Scan completed with no findings.
- Scan failed.
- Scan completed with stale data.
- Policy gate failed.

This ensures consumers understand the exact status.

## 20. Example Maven Check Sequence in CI

A Maven pipeline can run build and scans in the `verify` lifecycle:

```bash
./mvnw --batch-mode clean verify
```

If Dependency-Check and license report plugins are bound to the lifecycle, they execute according to their declared executions.

Commands can be separated for clearer logs:

```bash
./mvnw --batch-mode clean test
./mvnw --batch-mode verify
```

In practice, avoid re-running tests unnecessarily. Choose lifecycle and plugin bindings so scans and tests run as designed.

A CI job should:

1. Check out the commit.
2. Select the JDK.
3. Run Maven Wrapper.
4. Resolve dependencies.
5. Compile and test.
6. Run vulnerability scans.
7. Generate license reports and SBOMs.
8. Apply quality gates.
9. Upload reports even if the job fails.
10. Publish artifacts only if all release conditions pass.

## 21. Example Gradle Check Sequence in CI

A Gradle pipeline can run:

```bash
./gradlew clean check dependencyCheckAnalyze generateLicenseReport
```

This command assumes the project has applied the respective plugins and tasks. If license report or dependency scan tasks are unconfigured, Gradle will report tasks not found.

In multi-module projects, confirm root tasks cover the right modules and configurations to scan.

Pipelines should archive:

- Dependency-Check HTML/JSON reports.
- License reports.
- SBOMs if present.
- Build/test reports.
- Commit SHA and scanner version.

Do not upload reports as public release artifacts if they expose internal data unauthorized for external users.

## 22. Policy Matrix by Dependency Scope

A policy can differentiate by usage scope:

| Dependency Scope | Vulnerability Handling | License Handling |
|---|---|---|
| Runtime/implementation | High priority because present when app runs | Mandatory review per distributed product |
| API/public dependency | Assess impact on consumers and runtime | Check license in publications |
| Compile-only/provided | Evaluate the execution environment supplying it | Identify who distributes the component |
| Test-only | Still scan because executed in CI; prioritize by exposure | Track in tool/test inventory |
| Build plugin/tool | Scan because code executes in pipeline | Check against tooling policy |
| Container OS package | Scan final image and OS packages | Check OS package licenses per distribution model |

Do not exclude test or build dependencies from all reports. Classify them to prioritize properly and avoid confusing product inventory with tooling inventory.

## 23. Common Pitfalls

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Scan misses transitive dependencies | Scanning only direct declarations or incomplete inputs | Scan the resolved dependency graph |
| Report has many irrelevant findings | Wrong package mapping or version matching | Verify coordinates and original advisories |
| Build always fails on old CVEs | No baseline or threshold-only policy | Separate new vs. legacy findings, plan backlog remediation |
| Scan reports clean despite stale database | Advisory source update failed | Mark stale/incomplete and update database |
| License report shows `UNKNOWN` | Missing metadata or unrecognized license | Inspect `LICENSE`/POM/repository and require review |
| Checking licenses only for direct dependencies | Ignoring transitive dependencies | Build inventory across the full graph |
| License report treated as legal approval | Confusing inventory with compliance decision | Apply policy and review complex cases |
| Suppressions persist forever | Missing owner or review date | Attach ticket, rationale, owner, and expiry/review date |
| Dependency scan passes yet container has CVEs | Scanning only Java graph | Scan final image and OS packages too |
| Scan plugin does not run in CI | Task/goal not bound to lifecycle | Check execution binding and CI command |
| Upgrading dependency to patch CVE breaks build | New version incompatible | Check migration notes, dependency graph, and tests |
| Reports lost when pipeline fails | Upload runs only on success | Use always/post steps for reports |
| API key appears in logs | Secret passed or printed improperly | Use secret store, mask logs, and restrict access |
| One module lacks reports | Scan applied only to part of multi-module build | Configure aggregation or run per module |

## 24. Controlled Finding Handling Workflow

A finding detected by a scanner should pass through these steps:

```mermaid
flowchart TD
    A["Scanner detects finding"] --> B["Identify package, version, and scope"]
    B --> C["Read original advisory and license"]
    C --> D["Assess exposure, reachability, and obligations"]
    D --> E{"Valid finding?"}
    E -->|No| F["Record evidence and time-bound suppression"]
    E -->|Yes| G{"Patch/alternative available?"}
    G -->|Yes| H["Upgrade or replace dependency"]
    G -->|No| I["Mitigation and owner-assigned exception"]
    H --> J["Build, test, and re-scan"]
    I --> K["Track deadline and re-review"]
    F --> L["Archive report and decision"]
    J --> L
    K --> L
```

An exception should never be just a suppression config line. It needs rationale, evidence, an owner, and an expiration. When patches arrive or exploitation conditions change, re-evaluate the finding.

## 25. Checklist for Integrating Vulnerability and License Scanning into Builds

- [ ] Identify modules and artifacts within release scope.
- [ ] Scan both direct and transitive dependencies.
- [ ] Classify runtime, test, and build-time dependencies.
- [ ] Scan plugins and tools executed in CI.
- [ ] Use managed and updated vulnerability data sources.
- [ ] Record scanner version and database update timestamp.
- [ ] Evaluate severity alongside exploitability, exposure, and reachability.
- [ ] Generate a license inventory for the dependency graph.
- [ ] Verify unknown and dual-licensed dependencies.
- [ ] Maintain an allowed/restricted/prohibited/unknown policy.
- [ ] Generate an SBOM for releasable artifacts.
- [ ] Set quality gates on new findings by risk level.
- [ ] Manage baselines and legacy backlogs.
- [ ] Enforce suppressions with rationale, owner, and review expiration.
- [ ] Preserve reports even when the pipeline fails.
- [ ] Scan final containers/images if distributed as images.
- [ ] Publish release artifacts only when mandatory conditions pass.
- [ ] Run scheduled scans to catch advisories disclosed post-release.

## 26. Key Takeaways

- SCA scans dependencies to find vulnerabilities and identify licenses.
- Transitive dependencies can introduce risk even when not directly declared by the project.
- Runtime dependencies, test dependencies, and build plugins carry different risk scopes; classify them.
- CVSS helps categorize severity, but does not replace exploitability, reachability, and exposure assessments.
- Advisories must be verified against package coordinates, version, and data sources.
- License metadata can be missing or wrong; `UNKNOWN` requires review.
- SPDX identifiers represent licenses uniformly, while `AND`/`OR` expressions must be interpreted accurately.
- A license inventory does not by itself prove compliance; evaluate against policy and distribution model.
- OWASP Dependency-Check integrates with Maven and Gradle to generate vulnerability reports.
- License reports must cover the dependency graph and be reviewed against organizational policy.
- SBOMs aid component inventory without by themselves proving product safety.
- Quality gates need baselines, thresholds, owners, and exception workflows.
- Suppressions must be specific, backed by evidence, and have a re-review date.
- Scheduled scans catch newly disclosed vulnerabilities when dependencies have not changed.
- Java dependency scanning does not replace container image scanning or other security layers.

## 27. Self-Check

1. How does SCA differ from SAST and secret scanning?
2. Why is scanning transitive dependencies necessary?
3. Do test-only dependencies need scanning? Why?
4. Is a CVSS score alone enough to decide whether a finding blocks a release?
5. What information do reachability and exposure add to severity?
6. Why should `UNKNOWN` licenses never default to allowed?
7. What role do SPDX identifiers play in license inventories?
8. How does a license report differ from license compliance approval?
9. How can OWASP Dependency-Check be bound to the Maven `verify` lifecycle?
10. How can vulnerability scan and license report tasks be run in Gradle?
11. Why run scheduled dependency scans even when source code has not changed?
12. What information should a valid suppression include?
13. How do the goals of an SBOM differ from checksums and digital signatures?
14. Why scan the container image too when a Java app is distributed as an image?
15. How should a pipeline behave if a scanner fails to update its vulnerability database?

When you can scan the entire dependency graph, distinguish vulnerabilities from license obligations, evaluate findings in usage context, and feed results into controlled quality gates, you have built a software supply chain control layer directly into the Java build process.
