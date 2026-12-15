# Dependency review in Secure development

## 1. What is dependency review and why is it necessary?

A Java application may contain only a few dozen classes written by the development team, yet incorporate hundreds of external software components through frameworks, libraries, build plugins, SDKs, and container images. When a component contains a vulnerability, is replaced by a malicious package, or is misconfigured, risk enters the system even if the team's own code has not changed.

Suppose the learning platform adds a PDF assignment upload feature. The team uses a document-processing library pulled in via a reporting SDK. A security alert triggers for the document-reading library at the transitive dependency layer. If the team inspects only direct dependencies declared in `pom.xml`, the issue can be missed. Conversely, if a scanner reports a vulnerability in a component that is never packaged or lacks a viable exploit path, blindly blocking every release without analysis can cause unnecessary disruption.

**Dependency review** is the process of inventorying, evaluating, and deciding how to use third-party or reused internal components within software. This process examines **known vulnerabilities, supply-source trustworthiness, suspicious behavior, maintainability, licensing, compatibility, and system impact**. Outputs must carry enough evidence to explain why a dependency is used, upgraded, replaced, constrained, or accepted under defined conditions.

Within the **Secure development** chapter of the **SECURITY_SECURITY_ASSURANCE** module, dependency review is a **security assurance** activity: from analyzing supply-chain risks, selecting security controls, testing and reviewing, to retaining evidence, auditing, and remediating findings across both development and operations. A single successful scan is insufficient to claim all dependencies are safe; you must know precisely what was checked, on which version, against which data sources, and under what limitations.

### Learning objectives

After this lesson, you can:

1. Identify direct, transitive, runtime, build, test, and non-Java dependencies.
2. Distinguish **dependency review**, **Software Composition Analysis (SCA)**, and **Software Bill of Materials (SBOM)**.
3. Describe risk categories: known vulnerabilities, malicious components, compromised supply sources, uncontrolled version drift, licensing, and unmaintained packages.
4. Execute a review workflow from inventory, detection, triage, and treatment to retesting and evidence retention.
5. Prioritize remediation using exploit scenarios and business impact rather than scanner severity scores alone.
6. Design controls and assurance claims for dependency review in CI/CD, at release, and in operations.

## 2. Key concepts to distinguish

| Concept | Meaning | Example |
|---|---|---|
| **Dependency** | Component a project needs to build, test, or run | HTTP library, JSON parser, JDBC driver |
| **Direct dependency** | Component explicitly declared by the project | `spring-boot-starter-web` in `pom.xml` |
| **Transitive dependency** | Component pulled in via another dependency | Logging library bundled with a framework |
| **Dependency graph** | Graph of relationships and resolved versions across components | App → SDK → parser |
| **SCA** | Software Composition Analysis to identify components, versions, and related risks | Scanning libraries against advisories |
| **SBOM** | Inventory of software components and dependency links generated for a scope and time | CycloneDX or SPDX for a build |
| **Security advisory** | Notice detailing a security issue and relevant metadata | Publisher, advisory database, or vendor notice |
| **CVE** | Identifier for a cataloged vulnerability under the CVE system | One CVE mapped to affected version ranges |
| **CVSS** | System for describing and scoring technical severity of a vulnerability | Base score shown by scanners |
| **EPSS** | Probabilistic estimate of real-world exploitation likelihood | A signal for prioritizing investigation |
| **KEV catalog** | Catalog of vulnerabilities with known active exploitation, such as CISA KEV | Signal warranting heightened attention |
| **Provenance** | Metadata on origin and how an artifact was built and released | Repository, commit, pipeline, publisher |
| **Risk acceptance/exception** | Authorized, conditional decision to accept residual risk | Allowing temporary use of an unpatched component within bounds |

**An SBOM is not a vulnerability report.** An SBOM answers “which components are in this release?”; SCA pairs component metadata with intelligence sources to detect issues. A complete SBOM aids review and incident response, but does not prove components are secure.

**An SCA match is not proof of exploitability.** A scanner may flag a version matching an advisory without confirming the component enters the final artifact, whether the vulnerable code path is reachable, or whether current configuration allows an attacker to trigger it. That is why triage and technical verification are mandatory.

## 3. Review scope: look beyond pom.xml libraries

### 3.1. Dependency categories

| Category | Examples | Why review is required |
|---|---|---|
| **Application runtime** | Frameworks, HTTP clients, parsers, JDBC drivers | Runs inside the app and may process untrusted data |
| **Transitive runtime** | Libraries pulled in by SDKs or frameworks | May harbor flaws even when not directly declared |
| **Build-time tools/plugins** | Maven plugins, compiler plugins, code generators | Can execute code during builds and access source, secrets, artifacts |
| **Test/development tools** | Test frameworks, test containers, formatters | Impacts CI, developer machines, and build-chain integrity |
| **Container/base images** | JDK images, OS packages, native libraries | Can introduce vulnerable OS or runtime packages |
| **Frontend and web assets** | NPM packages, JS bundles, CDN-loaded CSS/JS | Runs in browsers or loads from external origins |
| **Infrastructure and ops tooling** | Agents, exporters, sidecars, IaC modules | Holds privileges over systems and operational resources |
| **Third-party SDKs/APIs** | Payment, email, analytics SDKs | May transmit data, use tokens, and pull transitive dependencies |

**Transitive dependencies** often outnumber direct ones. Analyze the *actually resolved* versions rather than relying solely on declared configurations. `dependencyManagement`/BOMs can enforce versions; conflict resolution may select a version different from initial expectations.

### 3.2. Which artifact scope must be defined?

A review should explicitly record:

- Service name, repository, commit, and tag/release.
- Which build the dependency graph represents: production, test, CLI tool, or multi-module.
- Released artifacts: JAR/WAR, container images, frontend bundles, and other runtime components.
- Target environment and operating conditions: OS, Java runtime, feature flags, data-processing paths.
- Active registries, mirrors, and internal repositories.
- Unobserved components: dynamically loaded libraries, manually copied JARs, native libraries, install scripts, or private plugins.

A test-only dependency may pose CI risks without entering production runtime. Conversely, libraries baked into a container image or fetched at runtime may never show up in `mvn dependency:tree`. Separate build, runtime, and environment scopes instead of generalizing from a single list.

## 4. Threat model for the software supply chain

Dependency review does more than hunt for CVEs. Scenarios to evaluate include:

| Scenario | Risk path | Relevant controls |
|---|---|---|
| **Known vulnerable component** | Vulnerable version sits on an exploitable execution path | SCA, reachability triage, upgrades, and regression tests |
| **Malicious package** | Attacker publishes a package containing malicious behavior | Trusted registries, provenance review, behavior assessment, package policies |
| **Dependency confusion** | Build fetches a spoofed internal package name from a public registry | Namespace governance and source ordering, controlled registries/mirrors |
| **Typosquatting** | Developer adds a misspelled package name resembling a legitimate one | Manifest/lockfile diff review, allowlists where suitable |
| **Maintainer/repository compromise** | Component's publisher account or source repo is hijacked | Check provenance, release behavior, and trust permissions |
| **Build-tool compromise** | CI plugin executes code during build and exfiltrates secrets | Version pinning, plugin controls, least privilege, CI isolation |
| **Uncontrolled version drift** | Today's build resolves a different version than yesterday's | Locks/constraints, BOM governance, build reproducibility |
| **Unmaintained dependency** | Component receives no patches or is severely outdated | Track maintenance health, replacement plans |
| **License/contract issue** | License or terms conflict with distribution model | License and obligation review with legal/compliance |
| **Incomplete inventory** | Components in images, fat JARs, or dynamic loads go unrecorded | Multi-layer SBOMs, artifact scanning, manual path checks |

**Artifact checksums and signatures** verify integrity and origin under their designed trust mechanisms. They do not prove source code lacks vulnerabilities or malicious logic. A malicious package signed by a compromised publisher account still causes harm.

### Example risk chain

```mermaid
flowchart TD
    A["Learning application"] --> B["Report export SDK"]
    B --> C["Document processing library"]
    C --> D["User-uploaded PDF input"]
    D --> E{"Vulnerable processing path?"}
    E -->|Yes| F["Untrusted data processing risk"]
    E -->|Unverified| G["Investigate reachability and config"]
    E -->|No, with evidence| H["Document impact boundaries"]
    F --> I["Upgrade, isolate, or disable feature"]
    G --> I
    I --> J["Retest and update risk/evidence"]
```

Path A → B → C shows why transitive review matters. The link from user PDF input to the processing code determines exploitability. Assessing solely by library name and severity score misses actual runtime conditions.

## 5. A verifiable dependency review workflow

A complete, repeatable process includes:

1. **Inventory:** define scope, resolve dependency graph, and collect artifacts/SBOMs.
2. **Detect:** match advisories, scan components, inspect licenses, provenance, and supply-chain signals.
3. **Validate:** confirm package name, version, dependency path, scan findings, config, and affected scope.
4. **Prioritize:** assess exploitability, reachability, exposure, asset impact, and active exploitation status.
5. **Decide:** choose to upgrade, replace, remove, temporarily mitigate, conditionally accept, or document verified non-impact.
6. **Implement:** update dependencies/BOMs/plugins/images or protective configurations.
7. **Verify:** rebuild, run compatibility and security tests, re-scan, and inspect the final artifact.
8. **Record:** link finding, decision, owner, expiration date, evidence, and residual risk status.
9. **Monitor:** track new advisories, version shifts, provenance, registries, and evidence freshness.

```mermaid
flowchart TD
    A["Commit / release / new advisory"] --> B["Inventory graph, artifacts, SBOM"]
    B --> C["SCA and provenance / license review"]
    C --> D{"Findings?"}
    D -->|No| E["Save evidence, limits, and scan time"]
    D -->|Yes| F["Triage: version, scope, reachability, exploitability"]
    F --> G{"Action required?"}
    G -->|Not affected, with evidence| H["Document finding / rationale"]
    G -->|Yes| I["Upgrade / replace / mitigate"]
    I --> J["Build, test, and re-scan"]
    J --> K{"Criteria met?"}
    K -->|No| I
    K -->|Yes| L["Update residual risk and retain evidence"]
    F --> M["Time-bound exception if unfixable now"]
    M --> L
    E --> N["Continuous monitoring"]
    H --> N
    L --> N
    N --> A
```

A “no findings” result applies strictly to that specific component list, advisory database state, artifact version, and scan timestamp. Zero advisories today does not guarantee zero issues tomorrow.

## 6. Inventorying dependencies in Maven/Java projects

### 6.1. Read declarations, but verify resolved versions

Example application with direct dependencies:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>com.example.reporting</groupId>
        <artifactId>report-sdk</artifactId>
        <version>2.4.0</version>
    </dependency>
</dependencies>
```

In this hypothetical example, `report-sdk` depends on `document-parser`. Reading `pom.xml` alone fails to show all pulled libraries. Use Maven to inspect the resolved graph:

```bash
# Run at the root directory of the Maven project.
mvn -B dependency:tree

# Save output for reference during review.
mvn -B dependency:tree -DoutputFile=target/dependency-tree.txt
```

Truncated example output—**all `com.example` coordinates and version numbers are fictional**:

```text
com.example:learning-platform:jar:1.0.0
+- org.springframework.boot:spring-boot-starter-web:jar:<resolved-version>
\- com.example.reporting:report-sdk:jar:2.4.0
   \- com.example.reporting:document-parser:jar:1.7.0
```

Pay attention to the *effective POM*, `dependencyManagement`, imported BOMs, scopes, optional dependencies, exclusions, and active Maven profiles. Resolved versions in the graph can shift due to version mediation. When reviewing a release, inspect the packaged artifact itself rather than assuming everything in the graph enters production.

### 6.2. Build plugins are dependencies worth reviewing too

Maven plugins execute code during builds with CI job privileges. You must:

- Maintain a list of plugins and versions actually executed in the pipeline.
- Pin plugin versions and repository sources per policy.
- Review plugin changes in pull requests, especially new plugins or those making network calls.
- Restrict secrets, write scopes, and CI tokens exposed to jobs running external code.
- Review checksums, mirror/registry configs, and provenance where available.

A plugin's latest version still requires evaluation for trustworthiness and compatibility. Blindly “bumping to latest” does not replace change management.

### 6.3. Building SBOMs from artifacts

Common SBOM exchange formats include **CycloneDX** and **SPDX**. When designing pipelines, use approved, version-pinned Maven plugins to generate SBOMs per build/release. A useful SBOM typically captures:

- Component name, version, ecosystem, and package identifiers like **Package URL (purl)** where available.
- Dependency relationships, scope, or intended usage.
- Hashes or appropriate artifact identifiers.
- Timestamps, generator tool, and tool version.
- Target build/release, commit, and artifact described by the SBOM.
- License and origin metadata when obtainable.

A Maven SBOM may omit OS packages inside a container image or JavaScript frontend assets. For multi-layer applications, produce separate inventories or merge them deliberately rather than assuming a single-layer SBOM represents the full runtime.

## 7. Detecting and validating dependency issues

### 7.1. SCA and advisory sources

SCA typically identifies components via manifests, lockfiles, dependency graphs, binaries/artifacts, or SBOMs, matching them against advisory feeds. Common tools and intelligence sources include:

- **OWASP Dependency-Check:** identifies dependencies and known vulnerabilities across many component ecosystems.
- **OSV:** vulnerability database keyed to packages/ecosystems and version ranges.
- **Project/vendor advisories:** describe affected versions, configurations, and fixed releases.
- **CVE/NVD:** vulnerability identifiers and descriptive data.
- **CISA KEV:** signal indicating listed vulnerabilities have documented real-world exploitation under catalog criteria.
- **EPSS:** probabilistic signal estimating exploitation likelihood; evaluate alongside context and methodology.

No single database or scanner catches everything. Sources experience update lag, identifier or version mismatches, and occasional misattributions. Always record advisory sources, database update timestamps, and scanner versions.

### 7.2. Verifying finding validity

Upon receiving an alert, verify:

1. **Identity:** are package coordinates, ecosystem, and version accurately identified?
2. **Presence:** is the package actually in the affected artifact, runtime, or environment?
3. **Affected range:** does the version/config fall inside the advisory's affected bounds?
4. **Reachability:** does the application invoke the vulnerable function or expose a path to it?
5. **Exploit prerequisites:** what inputs, privileges, configs, or conditions does exploitation require?
6. **Exposure:** does the component process untrusted inputs, sit on an internet-facing path, or hold elevated privileges?
7. **Controls:** do existing authorization, sandboxing, input limits, or network segmentation actually mitigate the risk?
8. **Fix availability:** is an official patch, replacement version, or formal mitigation available?

**Failing to prove reachability does not prove non-impact.** Static analysis or runtime tracing can miss reflection, dynamic loading, native code, feature flags, or rare paths. A “not affected” conclusion must document methodology, scope, and limitations.

### 7.3. Explicit triage states

| State | When to use | Minimum evidence |
|---|---|---|
| **Confirmed affected** | Component/config is within affected range; plausible impact scenario exists | Artifact, version, advisory, impact path |
| **Potentially affected** | Insufficient information to conclude | Gaps, owner, investigation plan |
| **Not affected (verified)** | Technical evidence shows impact conditions do not hold | Version/config/execution path and verification checks |
| **False positive** | Tool misidentified package, version, or advisory | Identification trace, verification source, and rationale |
| **Fixed and verified** | Treatment deployed and tests/rescans pass | New build, test evidence, scan, release mapping |
| **Accepted with conditions** | Residual risk temporarily accepted by authorized party | Risk assessment, compensating controls, expiry, approver |

These states illustrate finding management; organizations may choose different labels, provided they never conflate “fixed,” “not yet seen exploited,” and “accepted.”

## 8. Risk-based prioritization

**CVSS measures technical severity, not business system risk.** A high-CVSS flaw in a library unused at runtime warrants different urgency than a lower-severity flaw exposing learner data over a public API.

Triage models should weigh:

| Factor | Question | Impact on decision |
|---|---|---|
| **Technical severity** | What technical impact do advisory and CVSS reflect? | Estimates technical seriousness |
| **Known exploitation** | Are there active exploitation signals or KEV listing? | Can elevate priority and demand rapid response |
| **Exploit probability** | What do EPSS and threat intelligence say, and how reliable are they today? | Aids investigation ordering; does not replace assessment |
| **Reachability** | Are the component and flawed function on a reachable path? | Distinguishes mere presence from actual exposure |
| **Exposure** | Who controls inputs; is the path internet-facing or internal? | Evaluates real-world attack avenues |
| **Privilege and blast radius** | Which privileges does it run with; how many tenants/services are affected? | Gauges consequence and scope |
| **Compensating controls** | Are verified mitigations active? | Adjusts likelihood or impact |
| **Asset and business impact** | Does it affect data, exams, payments, or obligations? | Aligns priority with organizational goals |
| **Remediation feasibility** | Is a compatible patch or temporary isolation available? | Guides feasible treatment plans and deadlines |
| **Uncertainty** | What evidence is missing, and what is the risk of waiting? | Drives further investigation, mitigation, or escalation |

Avoid computing pseudo-risk scores by multiplying arbitrary numbers without calibrated scales. Teams may use a likelihood × impact matrix or other methods, provided assumptions, owners, rationales, and threshold criteria are explicit.

### Illustrative prioritization matrix

| Hypothetical finding | Analysis | Treatment direction |
|---|---|---|
| Parser in untrusted PDF upload API with critical advisory and available patch | Accessible input path; impacts service holding sensitive data | High priority; consider temporarily restricting feature |
| Test-only dependency running alongside high-privilege CI tokens | No direct production runtime impact, but build-chain risk | Review CI permissions, package source, update, and isolate pipeline |
| Scanner misattributed CVE from another package sharing a name | Evidence proves package identity mismatch | Record documented false positive; adjust mapping if needed |
| Runtime library with medium severity used on admin path | Business impact and privileges may be high | Investigate exploit conditions; prioritize by real risk |
| No advisory, yet new package has opaque origin and custom install scripts | Malicious-package risk unreflected by CVEs | Review provenance, script behavior, and publisher before use |

Priorities must be updated when new advisories, new exploit evidence, feature changes, exposure shifts, or control failures occur.

## 9. Choosing treatments and verifying outcomes

Common treatment options:

| Action | When suitable | What to verify |
|---|---|---|
| **Upgrade/Patch** | Fixed or supported safe version exists | Build, tests, dependency graph, artifact, re-SCA |
| **Replace** | Dependency is abandoned, untrusted, or hard to patch | Functional parity, API impact, performance, license |
| **Remove** | Feature/package is unused | Dependency path gone, package absent from artifact |
| **Constrain/Override transitive version** | Transitive dependency pulls flawed version; version controllable | API/ABI compatibility, regressions, final graph |
| **Mitigate** | Immediate upgrade impossible or under investigation | Effectiveness of WAF, isolation, disabled feature, or input bounds |
| **Temporarily disable** | High-risk feature lacking adequate mitigations | Endpoint/feature genuinely unreachable |
| **Accept with conditions** | Residual risk within limits and authorized | Approval, owner, expiry, controls, monitoring, and review triggers |

### 9.1. When upgrading a dependency

Steps to perform:

1. Identify target version via official advisories, release notes, and authoritative sources.
2. Check changes in APIs, behavior, serialization, logging, security defaults, licenses, and runtime needs.
3. Update declarations or the BOM/`dependencyManagement` managing that version.
4. Rebuild; inspect the dependency graph to confirm the intended version actually resolved.
5. Run affected unit, integration, security regression, and business tests.
6. Inspect the final artifact/container; re-scan and generate an updated SBOM.
7. Link commit, pull request, build, test results, and finding to prove remediation is complete.

With Maven, overriding a transitive dependency can patch quickly, but compatibility with the parent SDK must be verified. A fix that merely changes a version string in `pom.xml` without updating the packaged component is not complete.

### 9.2. When no patch exists yet

Temporarily reduce risk by disabling untrusted-input paths, restricting access routes, dropping process privileges, sandboxing document parsing, or increasing monitoring. Test these mitigations against expected exploit scenarios and assign review deadlines. Never assume a WAF or network policy eliminates every library flaw.

If risk breaches thresholds or falls into unacceptable categories, delay release or disable the feature until adequate safeguards exist.

## 10. Assurance case for dependency review

In security assurance, convert broad assertions into **claims** evaluable with evidence.

| Claim | Verification criteria | Suitable evidence |
|---|---|---|
| **CLM-01: Release components are inventoried** | Scope and dependency identities complete across key layers | Graph, SBOM, manifests/lockfiles, binary/container scans |
| **CLM-02: Unverified-origin components are controlled** | Packages come from approved sources with sufficient policy provenance | Registry configs, allowlists/approvals, provenance, hashes/signatures |
| **CLM-03: Relevant advisories are evaluated** | Findings triaged with owners and verification rationales | SCA reports, advisory mappings, triage records |
| **CLM-04: Above-threshold risks are treated pre-release** | Patch/mitigation or authorized risk decision recorded | Risk records, PRs, tests, exception approvals |
| **CLM-05: Dependencies are updated and verified** | Resolved versions/paths and final artifacts reflect changes | Build outputs, trees, new SBOMs, passing scans and tests |
| **CLM-06: Monitoring continues post-release** | Triggers and owners exist for new advisories or package shifts | Alert subscriptions, backlogs, dashboards, review schedules |
| **CLM-07: Exceptions do not persist indefinitely** | Every exception has expiry, controls, approver, and reassessment triggers | Exception register, expiry reviews, compensating evidence |

### 10.1. Small assurance case example

```text
CLAIM: Release R no longer depends at runtime on the vulnerable parser version
  |
  +-- ARGUMENT: Dependency graph resolves the fixed version
  |     +-- EVIDENCE: dependency:tree at commit/release R
  |
  +-- ARGUMENT: Deployed artifact contains no old version
  |     +-- EVIDENCE: SBOM and JAR/container scan of build R
  |
  +-- ARGUMENT: Change breaks neither functionality nor related controls
  |     +-- EVIDENCE: Unit, integration, negative security regression tests
  |
  +-- ASSUMPTION: No additional parser is loaded dynamically at runtime
  +-- LIMITATION: SBOM does not cover one dynamically loaded plugin
```

When limitations impact the claim, never state “fully verified.” Either narrow the claim or add checks to close the gap.

### 10.2. Traceable evidence requirements

A dependency review record should capture:

- Service/repository, PR/commit, release, build ID, artifact digest, and environment.
- Manifests, dependency graph, SBOM, scanner tools, and scanner versions.
- Scan timestamp, advisory database timestamp, and advisory sources.
- List of findings with package/version/dependency-path identifiers.
- Severity and risk analysis, priority rationale, owner, and due date.
- Decision to fix, mitigate, mark non-affected, or conditionally accept.
- Remediation commit, test results, rescans, reviewer, and final status.
- Uncovered scope, assumptions, and reassessment triggers.

Store artifacts with access control and tamper protection, retaining them to satisfy audit and investigation needs. Never record secrets, registry tokens, or sensitive data in broadly shared reports.

## 11. End-to-end example: reporting SDK pulls a vulnerable parser

Suppose a multi-tenant Java/Spring Boot learning platform lets instructors upload grade PDFs. `report-service` declares `com.example.reporting:report-sdk:2.4.0`, which pulls in `com.example.reporting:document-parser:1.7.0`.

**All `com.example` group names, versions, and findings in this example are fictional data for learning the workflow, not notices of real vulnerabilities.**

### 11.1. Detection

After a pull request, SCA reports:

```text
Finding: DEMO-PARSER-001 (illustrative)
Component: com.example.reporting:document-parser:1.7.0
Introduced by: report-sdk:2.4.0
Affected range: < 1.8.0 (hypothetical)
Fixed version: 1.8.0 (hypothetical)
Possible impact: handling malicious input in parser
Detection source: hypothetical scanner and advisory source
```

The team does not immediately declare the service exploitable from the scanner output alone. Reviewers verify the SDK actually invokes the parser, the runtime build bundles it, and an API accepts user-supplied PDFs.

### 11.2. Risk analysis

| Factor | Hypothetical investigation outcome |
|---|---|
| Asset | Grade data and availability of the reporting service |
| Exposure | PDF upload endpoint accessible by authenticated users |
| Reachability | Upload flow feeds files into the affected parser |
| Impact | Parser could disrupt processing; full impact requires deeper check |
| Current controls | File size limits, rate limits, tenant authz, restricted container privileges |
| Uncertainty | Trigger conditions and full impact scope not yet fully assessed |
| Fix | Version 1.8.0 available per hypothetical advisory; SDK compatibility test needed |
| Decision | Prioritize remediation; restrict uploads if necessary before release |

Controls like file size limits or tenant authorization do not prove the parser is flaw-free. They reduce certain conditions, but do not replace patching when an exploit path remains.

### 11.3. Remediation

The team tries upgrading the SDK to a release bundling the patched parser, or—if the SDK lags—evaluates controlled transitive version overriding. Next:

1. Run Maven dependency tree to confirm `document-parser` actually resolves to the fixed version.
2. Rebuild the JAR/container and verify the final artifact's inventory.
3. Run tests for valid PDFs, malformed PDFs, anomalous uploads, tenant authorization, and report exports.
4. Re-run SCA; inspect any newly introduced dependency shifts.
5. Save the new SBOM, test results, scan, and risk conclusion.

If the SDK is incompatible with the patched parser, the team may need to swap SDKs or pause the feature. Temporary risk acceptance requires a risk owner, verified compensating controls, an expiration date, and appropriate approval authority.

### 11.4. Illustrative review record

```yaml
finding_id: DEMO-PARSER-001
service: report-service
release: "2026.11-demo"
component:
  package: "com.example.reporting:document-parser"
  version_detected: "1.7.0"
  introduced_by: "report-sdk:2.4.0"
  environment: "production-runtime"
assessment:
  status: "CONFIRMED_AFFECTED"
  exposure: "PDF upload by authenticated users"
  reachability: "Observed in upload processing"
  impact: "Service disruption; further impact under review"
  owner: "report-service risk owner"
decision:
  action: "UPGRADE_AND_RETEST"
  target_version: "1.8.0"
evidence_required:
  - "Resolved dependency tree at release commit"
  - "Build artifact inventory and SBOM"
  - "SCA re-scan and parser regression tests"
verification:
  status: "PENDING"
  accepted_residual_risk: false
```

This record intentionally leaves `verification.status: PENDING`. Only after verification completes on the target artifact and is reviewed should the state transition to verified. Bumping a version on an undeployed code branch does not prove the running system is safer.

## 12. Integrating dependency review into SDLC and CI/CD

Reviews work best when combining automated triggers with context-aware decisions:

| Checkpoint | Activity | Output |
|---|---|---|
| **Design / library selection** | Define needs; favor maintained, trustworthy libraries; check licenses, data flows | Decision record, dependency owner |
| **Pull request** | Inspect manifest/lockfile/BOM/plugin diffs; scan and review new packages | PR comments, SCA report, triage |
| **Build/CI** | Resolve graph, verify sources, scan artifacts, generate SBOM, test | Commit-bound build evidence |
| **Release gate** | Review threshold-exceeding findings and exceptions; verify final artifact | Release approval/evidence |
| **Operations** | Re-scan SBOMs/artifacts on new advisories; track aging packages | Alerts, backlog, risk updates |
| **Incident response** | Identify which services use affected components and deployed versions | Impact inventory, mitigation, retest |

### 12.1. Dependency changes in pull requests

Reviewers should ask:

- What requirement justifies adding this dependency? Can existing libraries or standard APIs be used?
- Were package name, publisher, registry, provenance, and license checked?
- Is the version pinned via BOM, lockfile, or appropriate constraints?
- Which transitive components—including plugins and native artifacts—are pulled in?
- Are there install scripts, code generators, or build-time network calls?
- What permissions and data can the dependency access?
- Are there changelogs, upgrade paths, maintenance history, and a security reporting policy?
- Are impacted business flows and security boundaries covered by tests?
- Who owns ongoing advisory tracking and maintenance?

Do not treat star counts, package age, or download volume as absolute proof of quality. They are merely reference signals alongside provenance, release practices, maintenance activity, and fitness for purpose.

### 12.2. Automated gates and controlled exceptions

A CI policy may stipulate:

```text
On each PR:
  - Check manifest, lockfile, BOM, and plugin changes.
  - Resolve dependency graph.
  - Scan components and verify package origins.
  - Generate commit-bound reports.
  - If findings exceed thresholds: require triage/approval.

Before release:
  - Scan final artifact and generate release-bound SBOM.
  - Reconcile open findings and valid exceptions.
  - Run relevant tests for modified dependencies.
  - Permit release only when policy is met or authorized decision exists.

After release:
  - Monitor new advisories against deployed SBOMs/artifacts.
  - Create findings with owners and risk-based SLAs.
  - Retest after remediation; update status and evidence.
```

Automated gates should check measurable conditions. Cases needing reachability analysis, mitigation adequacy checks, or risk acceptance require human judgment and clear authority. Disabling scanners to make a pipeline green or maintaining perpetual allowlists destroys assurance value.

### 12.3. Version pinning and reproducible builds

- Pin dependency versions or use BOMs/lockfiles/constraints per ecosystem.
- Pin plugin versions and control download sources.
- Inspect registries/mirrors to avoid unexpected source shifts.
- Bind builds to commits, toolchains, and artifact digests.
- Record sufficient metadata to reproduce the dependency graph.

Pinning curbs drift, yet **does not patch vulnerabilities on its own**. A pinned version can become risky when a new advisory publishes; scheduled updates and continuous monitoring remain necessary.

## 13. Managing findings, exceptions, and risk decisions

Each finding should specify: ID, affected system and artifact, package/version, advisory, impact evaluation, owner, deadline, status, treatment, and evidence. Status transitions must follow consistent criteria.

### 13.1. Who decides?

| Role | Responsibility |
|---|---|
| **Development/service owner** | Understands dependency paths, selects technical fixes, executes changes |
| **Security/AppSec** | Provides tooling, triage, threat guidance, and evidence review |
| **Platform/CI owner** | Secures build sources, registries, plugins, and pipelines |
| **Risk owner** | Assesses service risk and proposes treatment/acceptance within authority |
| **Legal/compliance** | Evaluates licenses, contracts, and obligations where relevant |
| **Exception approver** | Decides per risk-appetite delegation and records conditions |
| **Independent audit/assurance** | Samples processes, evidence, and decision quality within scope |

Never default to making the security team the owner of every dependency risk. The unit owning the service and data must remain accountable for consequences in its scope, with security supporting and overseeing appropriately.

### 13.2. Exceptions must expire

Suppose a CI plugin lacks a patch. When requesting an exception, record:

- Exact scope: pipeline, plugin, version, repository, and permissions involved.
- Risk scenario, impact, reason it cannot be resolved now, and assumptions.
- Compensating controls such as runner isolation, restricted tokens, and blocking untrusted PR access to secrets.
- Owner, approver, expiration date, and review schedule.
- Reassessment triggers: patch release, new exploit, source compromise, build changes, or exception expiration.
- Evidence demonstrating compensating controls are actually effective.

Re-evaluate whenever conditions shift. Never leave an exception in “accepted” indefinitely or auto-renew without review.

## 14. Metrics to evaluate effectiveness

| Metric | Interpretation | Notes |
|---|---|---|
| **Inventory coverage** | % critical artifacts/services with current dependency inventories/SBOMs | Clear denominator required; check both runtime and build layers |
| **Scan freshness** | Age of scan results relative to builds and advisory feeds | Stale scans miss newly published advisories |
| **Open risk by severity** | Finding counts by risk level post-triage | Do not equate scanner severity with actual risk |
| **Mean/median time to remediate** | Time from discovery to fix and verification | Group by risk tier; avoid premature closures to game KPIs |
| **SLA breach** | % findings past policy remediation deadlines | Examine causes and impact |
| **Exception age/expiry** | Open and overdue exceptions | Track compensating controls and owners |
| **Transitive finding ratio** | % findings originating from transitive dependencies | Useful for planning BOMs and SDK upgrades |
| **Fix verification rate** | % remediations backed by post-fix build, tests, and scans | Verify against deployed artifacts |
| **Dependency update cadence** | Frequency of updating critical components | High frequency is not automatically better; requires testing |
| **Supply-chain provenance coverage** | % critical artifacts with traceable origins and build metadata | State trust level, scope, and verification mechanism |

Metrics should expose gaps and guide investment. Measuring only declining finding counts may incentivize reducing scan scope or delaying triage. Combine coverage, triage quality, residual risk, and remediation evidence.

## 15. Common mistakes and how to avoid them

| Mistake | Consequence | Fix |
|---|---|---|
| Reading `pom.xml` only and ignoring the dependency graph | Misses transitive dependencies and version conflicts | Resolve the graph and inspect the final artifact |
| Scanning source code without scanning containers/base images | Misses OS runtime packages and native libraries | Multi-layer inventories and built-image scanning |
| Treating “green scanner” as full assurance | Misses pre-advisory risks and shady origins | Review provenance, behavior, licenses, and risk |
| Blocking every alert without triage | Hurts availability and pressures teams to bypass gates | Assess version, exposure, reachability, and impact |
| Closing findings right after bumping versions | Deployed artifact may still contain the old version | Build, test, re-scan, and verify the new artifact |
| Using CVSS as the final risk score | Lacks asset context and exploit path awareness | Combine exploitability, controls, and business impact |
| Auto-updating everything to latest | Risk of breaking compatibility or pulling malicious releases | Review changelogs, test, and verify sources |
| Ignoring plugins/CI dependencies | Can leak source code or pipeline tokens | Review build tooling and CI privileges |
| Unowned, non-expiring exceptions | Unmonitored risk lingers indefinitely | Enforce approvals, expirations, compensating controls, and re-reviews |
| Reusing one SBOM across every environment | Fails to reflect differences in artifacts, images, and configs | Bind SBOMs to specific builds/releases and scopes |

## 16. Practical checklist for a dependency review

Before approving a dependency or release, verify:

- [ ] Are service, commit, release, artifact, and target environment clearly identified?
- [ ] Do dependency graphs and inventories cover direct and transitive dependencies?
- [ ] Are build plugins, container images, and frontend/native dependencies scoped appropriately?
- [ ] Do new dependencies have documented justification, owners, provenance, and license reviews?
- [ ] Do resolved versions match versions packaged inside the final artifact?
- [ ] Does the SCA report record advisory sources and database update timestamps?
- [ ] Were findings validated for package identity, affected range, exposure, reachability, and impact?
- [ ] Does prioritization weigh real-world exploit signals, business risk, and uncertainty?
- [ ] Is there an explicit decision: upgrade, remove, replace, mitigate, or authorized acceptance?
- [ ] For dependency changes, did functional, compatibility, and security regression tests pass?
- [ ] Was the rebuilt artifact re-scanned, SBOM regenerated, and remediation verified?
- [ ] Do findings/exceptions carry owners, deadlines, rationales, and evidence?
- [ ] Is continuous advisory monitoring active for deployed artifacts?
- [ ] Is evidence stored with full audit traceability while exposing no secrets?

Checklists support completeness. Assurance conclusions must still rest on actually verified evidence and scope.

## 17. Self-review questions

1. Why can a vulnerability in a transitive dependency impact an application even when the team never directly declared that library?
2. How do SBOM and SCA differ functionally? Is having an SBOM enough to claim a release is secure?
3. A scanner reports a high CVSS score on a test-only library. Which questions must be answered before prioritizing treatment?
4. Why cannot a finding be closed solely based on editing a version number in `pom.xml`?
5. If a CI plugin is suspected of malicious behavior, which assets and controls beyond runtime app code must be assessed?
6. If a dependency lacks a patch, what content belongs in the exception record and assurance evidence?
7. Build a claim → evidence matrix proving a vulnerable parser version has been eliminated from the deployed artifact.

## 18. Key takeaways

- **Dependency review** examines vulnerabilities, supply-source trustworthiness, versioning, licenses, maintainability, and system impact.
- **SCA** detects and aids analysis of issues; **SBOM** inventories components for a scope/build. Both have limitations.
- Reviews must span direct, transitive, build/plugin, runtime, and related artifact layers.
- Prioritize treatment by **risk**: affected range, reachability, exposure, exploitability, controls, and impact—not CVSS alone.
- Remediation completes only when the **actual artifact changes** with build, test, and rescan/review evidence.
- Governance assigns owners, authority, expirations, and exceptions; assurance links **claim → control → evidence → residual risk → decision**.
- Dependency reviews run at library selection, dependency updates, releases, and whenever new advisories affect running software.

### Further reading and standards

- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** secure software development practices, component management, and vulnerability response.
- **OWASP Software Component Verification Standard (SCVS):** reference for software component verification and governance requirements.
- **OWASP Dependency-Check:** tool supporting dependency identification and known-vulnerability matching.
- **CycloneDX / SPDX:** SBOM exchange formats for software component metadata.
- **OpenSSF Scorecard and SLSA:** references for project security posture signals and build supply-chain provenance.
- **OSV, CVE, CISA KEV, EPSS:** vulnerability intelligence sources supporting identification and prioritization.

Tools and databases vary in coverage, limitations, update cadence, and reliability. When applying them, verify official documentation, organizational policies, and evidence reproducibility against real artifacts.
