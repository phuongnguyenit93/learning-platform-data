# Vulnerabilities in dependencies

A Java application may pass every unit test and code review, yet still use a file-processing library containing a vulnerability that allows an attacker to cause a denial of service when sending specially crafted data. That library might not appear directly in `build.gradle` or `pom.xml`: it was pulled in transitively through another dependency. If the team inspects only self-written code or direct dependencies, the risk is easily missed.

A **vulnerability in a dependency** is an **exploitable weakness in a component that the software or its build/operational process depends on**. A dependency can be an application library, transitive package, framework, driver, native component, OS library inside a container, build tool, plugin, or CI action. Impacts can affect confidentiality, integrity, availability, or supply-chain control.

In **security assurance** within the **SECURITY_SECURITY_ASSURANCE** module, the priority is not merely running a scanner and listing CVE IDs. The team must build grounded answers to: *which components are actually in use, under what conditions could the flaw impact the product, which controls protect it, what actions are needed, what evidence proves the risk is addressed, and which releases remain affected?*

## 1. Understanding dependency vulnerabilities properly

A dependency containing a vulnerability does not mean the system has been attacked. Conversely, seeing no CVEs does not prove a dependency is safe. Distinguish:

- **Vulnerability:** a design, implementation, or configuration weakness capable of producing a security impact under suitable conditions.
- **Affected version:** a version falling within the range identified as vulnerable by an advisory or technical assessment.
- **Exposure:** the extent to which the component, functionality, or related data is reachable.
- **Reachability:** whether an input/action can trigger the execution path containing the weakness.
- **Exploitability:** whether required preconditions can be met to cause impact in the specific context.
- **Impact:** consequences for organizational data, operations, identities, and obligations.
- **Residual risk:** risk remaining after controls and mitigations are applied.

The same library can sit in two systems with different risk levels: one accepts untrusted data from the Internet, the other processes only verified internal data; one runs with high privileges, the other is isolated in a sandbox. **Never equate a vulnerability's severity score with the final risk across every product using it.**

However, "exploitability not yet verified" does not mean "unexploitable." Explicitly record assumptions, untested areas, and confidence in the rationale.

### 1.1. How dependency vulnerabilities differ from application code bugs

| Scenario | Weakness origin | What can the dev team do? |
| --- | --- | --- |
| API skips object-level authorization check | Application code/design | Fix authorization logic, add tests |
| File-parsing library mishandles malformed input | Direct or transitive dependency | Upgrade version, swap library, restrict processing paths, retest |
| Image OS package has native library flaw | Container/base image | Select patched image, rebuild, deploy, re-verify |
| Build plugin vulnerable when parsing repo content | Toolchain/plugin | Upgrade plugin, restrict CI privileges, control sources |
| Dependency release account hijacked with malware | Supply-chain compromise; may lack CVE | Isolate origin, verify provenance/integrity, investigate artifacts, revoke credentials |

With dependencies, the team may not be able to patch the library source directly right away. Therefore manage versions, vendors, patch timelines, usage paths, compensating controls, and authorized risk acceptance decisions.

## 2. Dependency layers that can hold vulnerabilities

### 2.1. Direct and transitive dependencies

**Direct dependencies** are declared directly by the project. **Transitive dependencies** are pulled in by other packages. Both can participate in runtime or builds.

Hypothetical dependency graph:

```mermaid
flowchart LR
    APP["document-api"] --> PARSER["document-parser 3.0"]
    APP --> WEB["web-framework"]
    PARSER --> ARCHIVE["archive-reader 2.5"]
    ARCHIVE --> XML["xml-component 4.2"]
    WEB --> JSON["json-component"]
    XML -. "Advisory on version 4.2" .-> CVE["Finding F-17"]
```

Searching solely for `xml-component` in the project's `dependencies` block may miss it. Graph resolution and SBOMs explain **why a component is present**, which final version was chosen, and which releases carry it.

In real graphs, a package may enter via multiple branches, dependency management/BOMs can shift versions, and some packages get excluded from artifacts. **Declared versions are not necessarily resolved or packaged versions.**

### 2.2. Runtime, build, test, and container layers

| Dependency type | Examples | Risk surface |
| --- | --- | --- |
| **Application runtime** | JSON parsers, file converters, HTTP clients, DB drivers | Processes untrusted data, app privileges, production assets |
| **Transitive runtime** | Parsers, decoders, native libs pulled by frameworks | Hard to spot by checking only direct dependencies |
| **Build dependency / plugin** | Gradle/Maven plugins, code generators, bundlers | Executes in CI; can read source, tokens, and alter artifacts |
| **Test dependency** | Testing frameworks, mock servers, test runners | CI privileges, test data, execution environment; usually absent from prod artifacts |
| **Container/base image** | OS packages, OpenSSL, libc, shell tools | Native flaws and OS-level interaction surface |
| **CI/CD action/tool** | Registry-fetched actions, third-party build scripts | Supply-chain compromise, deploy rights, secrets |
| **Vendored/embedded library** | Manually copied JARs/binaries, shaded libraries | Easily missed by package managers |
| **Runtime-loaded component** | Plugins or binaries fetched at runtime | Build-time inventory may omit them |

A flaw in a test dependency does not necessarily expose the production API, yet can endanger CI/CD if test jobs handle untrusted input or hold sensitive credentials. Assess **by actual environment and privileges**, not merely the "test" label.

### 2.3. Vulnerable packages vs. malicious packages

Distinguish two related yet distinct risk categories:

- **Vulnerable package:** contains an exploitable security bug, even without maintainer malice.
- **Malicious package or trojanized update:** contains intentional harmful behavior or was published after account/source hijacking. Not guaranteed to appear in CVE databases.

CVE/SCA analysis addresses many known vulnerabilities; risks like dependency confusion, typosquatting, and artifact substitution also demand checking origins, permissions, checksums, provenance, and anomalous behavior.

## 3. Vulnerability data: understanding CVEs and advisories

### 3.1. Common identifier types

| Data | Function | Proper usage |
| --- | --- | --- |
| **CVE** | Public identifier for a specific vulnerability | Links advisories, scan outputs, and findings; does not equal app impact assessment |
| **CWE** | Weakness type classification | Aids understanding root causes, controls, and tests; not a specific flaw |
| **GHSA / vendor advisory / OSV record** | Vulnerability, package, and version-range notices from respective sources | Cross-reference ecosystem, package, affected range, fix, and exploit conditions |
| **CVSS** | Technical severity scale under defined criteria | Aids prioritization; does not replace system risk assessment |
| **EPSS** | Model estimating exploitation probability over a forecast window | Prioritization signal carrying uncertainty; does not prove a specific system was exploited |
| **CISA KEV** | Catalog of flaws with authority-recorded exploitation evidence | Raises attention and priority where applicable; does not confirm component presence |
| **VEX** | Statement of a product's impact status for a specific vulnerability | Requires rationale, scope, and trust; does not replace technical verification |

This table describes **concepts** and makes no claims about scores or exploitation status of any real CVE at any moment. In operations, consult current advisories and metadata from organization-approved sources, recording timestamps and assessment versions.

### 3.2. Questions when reading an advisory

Do not read only the CVE ID and score. Establish:

1. **Package identity:** which exact ecosystem, group/artifact, or package name does the advisory target? Is a identically named package from another ecosystem confused?
2. **Affected versions:** are affected ranges, pre-releases, vendor forks, or custom patches accounted for?
3. **Trigger conditions:** which inputs, APIs, configs, privileges, or OS are needed?
4. **Consequences:** data exposure, code execution, privilege escalation, DoS, data tampering, or other?
5. **Remediation:** what patched version, usage change, or recommended configuration exists?
6. **Exploit evidence:** are conditions or credible exploitation reports documented?
7. **Reliability and history:** has the notice been revised, withdrawn, merged, or supplemented?
8. **Our application:** which artifacts hold the component and which features route data to it?

One advisory may bundle multiple CVEs or multiple feeds may describe one CVE differently. Avoid counting one issue as multiple independent risks merely due to multiple feeds, while avoiding merging distinct weaknesses into one vague finding.

### 3.3. Package URL (purl) and CPE

**purl** identifies packages by ecosystem, namespace, name, and version—e.g., `pkg:maven/com.example/example-parser@4.2.1`. **CPE** is frequently used in vulnerability datasets to describe products/platforms. Mapping between them is not always one-to-one.

If a scanner mismatches a CPE, results can produce **false positives**; if packaged artifacts strip metadata or come from forks, scanners can miss them. Never dismiss a finding merely because display names fail to match 100%; cross-check hashes, package metadata, code, or vendor info.

## 4. From "package present" to "exploitable risk"

Impact evaluation should be layered. A useful framework:

1. **Present:** is the package or relevant code actually in the artifact/environment?
2. **Affected:** do version and configuration fall within the advisory's affected range?
3. **Reachable:** can vulnerable code paths be invoked from active features?
4. **Triggerable:** can required inputs, states, or privileges occur?
5. **Exploitable:** can preconditions produce security consequences in the deployment context?
6. **Impactful:** how severe are consequences to organizational assets, users, and obligations?
7. **Mitigated:** which controls reduce likelihood or impact, and how is efficacy verified?

```mermaid
flowchart TD
    A["Potentially relevant advisory"] --> B{"Package/version present?"}
    B -->|"Unclear"| U["Supplement inventory and evidence"]
    B -->|"No, justified"| N["Not affected: package absent"]
    B -->|"Yes"| C{"Build/config in affected range?"}
    C -->|"No, justified"| N2["Not affected: version/config"]
    C -->|"Yes or uncertain"| D["Analyze reachability and exploit conditions"]
    D --> E["Assess exposure, privileges, impact, compensating controls"]
    E --> F{"Risk within acceptable threshold?"}
    F -->|"No"| G["Patch / swap / remove / mitigate"]
    F -->|"Conditionally"| H["Authorized decision, deadline, monitoring"]
    G --> I["Rebuild, retest, verify deployment"]
    H --> J["Track changes or new advisories"]
    I --> J
    U --> B
```

This is an analysis model, **not an automatic clearance mechanism**. Notably, failing to find a call path in one static analysis pass does not absolutely prove no dynamic path exists via reflection, serialization, plugins, callbacks, or special configs.

### 4.1. Levels of reachability evidence

| Observation | What can be concluded? | Limitations |
| --- | --- | --- |
| Package in dependency graph | Selected by resolver for a scope | May not enter production artifact |
| Package packaged inside image | Component resides in image | Does not prove vulnerable code is called |
| Static call graph shows path | Evidence code can reach relevant API | May miss dynamic calls or data conditions |
| Runtime tracing observes call | Call path observed in some scenarios | Does not represent all inputs and times |
| Positive/negative attack-flow tests | Behavior verified for specific scenarios | Does not prove every exploit vector eliminated |
| Config disables affected feature | May reduce attack surface | Must prove no re-enable path or config tampering |
| Sandboxing/least privilege | Limits blast radius if exploited | Does not eliminate flaw inside package |

If a flaw triggers via a parser handling user files, an API passing uploads to that parser is a notable risk signal. If the parser appears only in test builds outside production packaging, shift analysis to CI/test environment privileges and exposure.

### 4.2. Context matters more than a severity score

Factors to record:

- Is the app exposed to the Internet, file uploads, webhooks, or partner-supplied data?
- In which flow is the package called? Are authn/authz enforced beforehand?
- Are inputs constrained in size/format? Can those controls be bypassed?
- What privileges does the process/workload hold? Can it read secrets, databases, or cloud APIs?
- Are network segmentation, rate limits, sandboxes, seccomp, or compensating controls active?
- Do logs/alerts and isolation capabilities exist if exploitation occurs?
- Does the flaw affect single-tenant data, cross-tenant data, or the entire system?
- If not patched immediately, what are the exposure window and recovery options?

A high CVSS score may pose lower risk under a configuration truly bypassing the affected feature, yet **that must be proven**; conversely, a lower-scoring DoS bug may be unacceptable on a critical service.

## 5. Sources for detecting dependency vulnerabilities

Never rely on a single source. Complementary sources include:

- **SCA** on manifests, lockfiles, or resolved dependency graphs.
- **SBOM-based vulnerability matching** by package identity and version.
- **Container/image scanning** for OS packages and packaged binaries.
- **Build/artifact inspection** for JARs, shaded code, native libraries, and vendored binaries.
- **Vendor/security advisories**, maintainer bulletins, or national/cert notices.
- **Runtime inventories and deployment registries** for running artifacts.
- **Threat modeling, code review, or pentesting** uncovering unsafe library usage.
- **Incident response and exploit intelligence** revealing attack paths beyond prior assumptions.

### 5.1. What SCA can and cannot do

SCA typically can:

1. Identify packages, versions, and partial dependency relationships.
2. Match packages/versions against known advisories.
3. Display affected ranges, fixed versions, and priority hints where supported.
4. Automate ticketing, policy gates, and release reports.

Yet SCA can miss metadata for embedded code, miscalculate versions on forked packages, lack runtime context, or miss dynamically loaded plugins. It also cannot reliably catch app logic flaws like broken tenant authorization.

**"Zero findings" applies strictly within the inventory and database the tool checked at execution time.**

### 5.2. Freshness of detection data

Scanning must record when the inventory was generated, when advisories were queried, and when decisions were made. A release with unchanged code can require re-evaluation when a new CVE emerges or an advisory expands its affected range.

New intelligence can trigger post-release **vulnerability monitoring**; never wait solely for the next build to re-scan.

## 6. Lifecycle workflow for handling vulnerabilities

A structured workflow for engineering and security assurance teams:

### Step 1: Intake, normalize, and deduplicate

Record detection source, CVE/advisory ID, package identity, affected versions, timestamp, scan method, and release scope. If multiple scanners flag the same flaw on the same artifact, correlate sources without losing original evidence.

### Step 2: Verify the dependency truly exists in the assessed build

Trace resolved versions, packaged artifacts, and actual deployments. Check direct/transitive status, parent paths, container OS, build plugins, and embedded libraries. If version is unclear, classify as **insufficient evidence**, never assuming safe.

### Step 3: Verify advisory applicability

Check affected ranges, ecosystems, platforms, configs, features, and trigger preconditions. Vendor docs, source code, or independent verification help distinguish affected vs. not affected.

### Step 4: Assess risk in context

Combine technical severity, exploitability, exposure, code paths, privileges, data sensitivity, asset value, compensating controls, detectability, and urgency.

### Step 5: Select treatment option

Options include upgrading versions, removing dependencies, swapping libraries, updating configs, disabling affected features, applying virtual patches/filters, isolating workloads, or reducing privileges. Define verification criteria for whichever option is chosen.

### Step 6: Implement and run regression tests

Build new artifacts, check updated dependency graphs/SBOMs and images, and run appropriate security/regression tests. Check API compatibility, behavioral shifts, transitive drift, and any newly introduced attack surface.

### Step 7: Verify deployed artifacts

Prove in-scope environments transitioned to the remediated artifact. Hunt down pods, instances, jobs, or regions still running old versions. "PR merged" ≠ "production risk reduced."

### Step 8: Close finding or record residual risk

Store evidence of versions, scans, retests, deployments, and approvals. If unfixable immediately, record a policy-compliant exception with accountable owner, compensating controls, expiration, and review conditions.

### Step 9: Monitor new intelligence and supported versions

Advisories can gain new exploit details or expand affected ranges; older versions may linger in un-updated environments/customers. Per-release inventories enable ongoing investigation and action.

```mermaid
flowchart LR
    A["Advisory / scan / incident"] --> B["Normalize and verify component"]
    B --> C["Affected version + reachability + risk"]
    C --> D{"Treatment option"}
    D -->|Fix available| E["Upgrade / swap / remove"]
    D -->|Cannot fix immediately| F["Mitigation and risk acceptance"]
    E --> G["Build + tests + SBOM"]
    F --> H["Verify compensating controls"]
    G --> I["Verify deployment"]
    H --> J["Time-bound exception & monitoring"]
    I --> K["Retest and closure evidence"]
    J --> K
    K --> L["Continuous monitoring"]
```

## 7. Java example: vulnerable transitive dependency

Suppose a document processing system declares in Gradle:

```groovy
// Fictional example; package names and versions do not represent real flaws.
dependencies {
    implementation 'com.example:document-parser:3.0.0'
    implementation 'org.springframework.boot:spring-boot-starter-web'
    runtimeOnly 'org.postgresql:postgresql'
    testImplementation 'org.junit.jupiter:junit-jupiter'
}
```

An advisory warns that fictional `com.example:xml-component` across a version range has a flaw parsing untrusted input formats. `xml-component` is not directly declared; it is pulled in via `document-parser → archive-reader`.

### 7.1. Tracing version and dependency paths

The commands below **only illustrate investigation in an appropriate project; they were not executed while writing this lesson**.

**Gradle:**

```bash
# Runtime configuration graph; exact configuration name depends on project/plugins.
./gradlew dependencies --configuration runtimeClasspath

# Why is a package present and which version was chosen?
./gradlew dependencyInsight \
  --configuration runtimeClasspath \
  --dependency xml-component
```

**Maven:**

```bash
# Inspect Maven project dependency tree.
mvn dependency:tree

# Filter dependency by package coordinates in the example.
mvn dependency:tree -Dincludes=com.example:xml-component
```

Bind outputs to commit, build config, and artifact outputs. Dependency-listing commands **do not** inspect every container image component nor prove vulnerable code executes.

### 7.2. Building a realistic attack scenario

Context: `document-api` accepts files from multi-tenant users, enqueues jobs, and workers parse contents. Scenario to evaluate:

1. A user uploads a file in a supported format.
2. The file passes to the worker and the transitive parser is invoked.
3. If the vulnerable code path triggers, the worker may crash or suffer other advisory-described impacts.
4. If the worker holds overly broad permissions, potential blast radius may span tenants or secrets.

Verify whether the parser truly reaches the flawed path, whether input limits and sandboxes hold, what privileges the worker owns, and failure-mode risks. **You do not need to exploit real data or production to formulate hypotheses and design safe tests.**

### 7.3. Treatment options

| Option | Pros | What must be verified |
| --- | --- | --- |
| Upgrade `document-parser` to a version pulling a fixed dependency | Avoids custom overrides | Compatibility, resolved graph, parser behavior, regressions |
| Supported transitive version override/constraint | Fast mitigation when parent lags | No API/ABI clashes; final artifact actually packages new version |
| Swap library or temporarily disable risky format parsing | Narrows exploit path | All entry paths gated and users informed of impact |
| Input limits, sandboxing, drop worker privileges | Reduces likelihood or blast radius | Compensating controls verified; finding and patch plan remain open |
| Time-bound risk acceptance | Fits when residual risk stays within threshold | Authorized approval, compensating controls, monitoring, review triggers |

Avoid forcing transitive bumps solely to turn scanners green if doing so breaks compatibility or opens new bugs. Never treat "silencing alerts" as a technical remediation.

### 7.4. Post-fix evidence

A sample remediation record might contain:

- `FIND-XML-017`: description, advisory origin, and affected version.
- `RISK-INPUT-09`: untrusted input scenario and consequences.
- `PR-182`: dependency or configuration update.
- `EV-GRAPH-01`: dependency graph showing patched version.
- `EV-IMG-01`: artifact/image digest and SBOM.
- `EV-TEST-01`: regression tests covering file formats and malformed inputs.
- `EV-DEPLOY-01`: deployment status of new build across clusters.
- `DEC-RISK-01`: closure conclusion or approved exception.

Only when verification results support conclusions across the impacted scope can a finding close or be marked mitigated per policy.

## 8. Assessing vulnerabilities in build plugins and CI/CD

Do not focus exclusively on runtime artifacts. An exploited build plugin can tamper with artifacts or steal credentials even if the production JAR omits that plugin.

### 8.1. Questions to review

- Where are plugins/actions fetched from? Are versions or immutable identifiers pinned?
- Who can modify `build.gradle`, `pom.xml`, workflows, and repository configs?
- Do CI runners hold access tokens, cloud credentials, signing keys, or production secrets?
- Does the pipeline run fork/untrusted PR code on privileged runners?
- Do build scripts download/execute Internet files outside approved registries?
- Is there separation of duties between building, approving, and deploying?
- When a plugin gets an advisory, which pipelines and artifacts ran during the exposure window?

A critical investigation case is **artifacts built using a compromised toolchain**. Even after updating the plugin, evaluate provenance checks, clean rebuilds from trusted origins, and rotating potentially exposed credentials.

### 8.2. Differences between vulnerabilities and compromises

A CVE in how a plugin parses files might trigger only under certain configs. A maintainer account takeover can inject malware into updates without any public CVE. Monitoring must cover both advisories and anomalous signals across origin, permissions, checksums, build behavior, and packages.

## 9. Remediation strategies: update, replace, remove, mitigate

The preferred option is usually **eliminating the vulnerability source** via patches or removing unneeded components. Understand trade-offs and rollout timelines.

### 9.1. Updating and pinning versions

Upgrading direct/transitive dependencies or base images requires:

1. Confirming fixed versions via trustworthy advisories.
2. Checking API/ABI compatibility, default behaviors, and configs.
3. Resolving the graph and verifying the affected package vanished from artifacts.
4. Running functional, security, regression, and operational tests.
5. Verifying artifact provenance/digests.
6. Deploying, confirming old instances replaced, and monitoring.

Pinning preserves repeatability, yet pinned versions can develop new CVEs later. Automated updates still need risk-appropriate reviews and tests.

### 9.2. Replacement or removal

Unused dependencies should be stripped from source, graphs, and artifacts. If a library goes unmaintained or lacks reliable patches, swap it out. Note that replacement libraries bring their own dependencies, licenses, and attack surfaces; assess before switching.

### 9.3. Compensating controls

Examples include:

- Restricting triggerable features.
- Authn, authz, and input validation prior to invoking parsers.
- Network segmentation and least-privilege workload identities.
- Sandboxes or process isolation shrinking blast radius.
- Size limits, timeouts, rate limits, and quotas.
- Monitoring, alerting, and response for anomalous behavior.
- Blocking specific access routes via gateways/proxies where efficacy is proven.

Compensating controls **do not erase the underlying bug**. Verify they genuinely block exploit preconditions or curb impact within the described scope, and keep tracking until a proper fix ships.

### 9.4. Inadequate treatments

- Merely changing severity labels in dashboards.
- Adding exclusions that hide dependencies from scanners while keeping them inside artifacts.
- Closing findings solely because functional tests pass.
- Assuming firewalls stop every exploitation scenario.
- Writing "not exploitable" without sources, precondition analysis, and limitations.
- Patching `main` while leaving older running releases unpatched.
- Assuming no upstream patch permits indefinite risk acceptance.

## 10. VEX and affected/not affected conclusions

**VEX** communicates a vulnerability's impact status for a product based on scope and rationale. Common statuses include `affected`, `not_affected`, `fixed`, and `under_investigation`; exact field names and structures depend on the format used.

| Status | Assessment meaning | Evidence requirement |
| --- | --- | --- |
| **Affected** | Product falls within impacted scope given current facts | Package/version, conditions, risk scenarios |
| **Not affected** | Specific evidence shows product unaffected within scope | Rationale like component absent, code unreachable, or flaw-free config, plus limits |
| **Fixed** | Fix/mitigation meets verified criteria per applicable definition | Artifact, version, tests, deployments |
| **Under investigation** | Insufficient information to conclude | Owner, plan, and reassessment deadline |

For instance, reporting "not affected – vulnerable code not in execution path" must specify call-path verification methods, versions, features, configs, and assumptions—not merely a dashboard dropdown click.

**"Not affected" is not a permanent warranty.** Enabling a new feature invoking the flawed API, or updating packages altering code paths, requires reassessment.

## 11. Release gates and exceptions

Security release gates must integrate dependency assessment outputs with other security checks. Gates blocking solely on `CVSS >= threshold` generate noise, yet dropping dependency evaluation is dangerous.

### 11.1. Risk-policy-driven gates

Illustrative policy for a production service holding sensitive data:

| Condition | Typically appropriate decision | Explanation |
| --- | --- | --- |
| Artifact lacks required valid SBOM/inventory | **BLOCK** or hold to supplement | Unknown what the build contains |
| Mandatory SCA scan skipped or errored | **BLOCK / NEEDS_REVIEW** | Missing data must never count as passing |
| Unaddressed vulnerability risk exceeds threshold | **BLOCK** | Fails release policy |
| Finding patched, tests pass, artifact matches | **PASS** for relevant criteria | Verified evidence within scope |
| Finding needs exception, reviewed and validly approved | **CONDITIONAL_APPROVAL** if policy allows | Must still disclose residual risk |
| Justified VEX "not affected" matching release | Policy-evaluated; may **PASS** | Monitor triggers invalidating assumptions |
| Deployed artifact digest differs from tested digest | **BLOCK** | Evidence does not apply directly |

Values are not universal industry mandates. Define mandatory gates, risk thresholds, and exception processes according to organizational assets, obligations, and approval authorities.

### 11.2. Time-bound, owned exceptions

A proper exception record should include:

- Finding/advisory ID, dependency, version, affected artifacts/releases/environments.
- Exploit scenario description and assessment rationale.
- Reason immediate remediation is blocked.
- Verified compensating controls and residual risk.
- Remediation owner and authorized risk-accepting approver.
- Expiration date, remediation plan, reassessment triggers.
- Review, test, and monitoring evidence.
- Actions upon expiration or changing conditions.

Never delete findings to make pipelines green. Conditional decisions must record "control unmet" or "accepted residual risk," never converting into claims that flaws do not exist.

## 12. Integrating vulnerability handling into CI/CD

Conceptual automation flow:

```mermaid
flowchart TD
    PR["PR edits code, dependency, or image"] --> BUILD["Build digest-identified artifact"]
    BUILD --> INVENTORY["Resolve graph + generate SBOM + image inventory"]
    INVENTORY --> MATCH["SCA and advisory matching"]
    MATCH --> TRIAGE{"New or unassessed finding?"}
    TRIAGE -->|No| VERIFY["Security tests + artifact checks"]
    TRIAGE -->|Yes| REVIEW["Risk assessment / owner / remediation"]
    REVIEW --> VERIFY
    VERIFY --> GATE{"Release gate"}
    GATE -->|PASS / approved conditional| DEPLOY["Deploy verified artifact"]
    GATE -->|BLOCK / missing evidence| FIX["Fix, supply evidence"]
    FIX --> BUILD
    DEPLOY --> MON["Monitor new advisories and deployed inventory"]
    MON --> MATCH
```

### 12.1. Logic-level policy template

This is **YAML pseudocode describing requirements**, not directly runnable CI vendor syntax:

```yaml
policy:
  name: "dependency-vulnerability-gate"
  version: "1"
  scope:
    environments: ["production"]
    artifacts: ["application", "container"]
  required:
    - id: "artifact-identity"
      condition: "tested_digest_equals_deployed_digest"
      on_missing: "BLOCK"
    - id: "inventory"
      condition: "resolved_dependencies_and_image_components_identified"
      on_missing: "BLOCK"
    - id: "sca"
      condition: "scan_completed_for_target_artifact"
      on_error: "BLOCK"
    - id: "risk-assessment"
      condition: "all_in_scope_high_priority_findings_triaged"
      on_missing: "NEEDS_REVIEW"
  decisions:
    unaccepted_risk_above_threshold: "BLOCK"
    approved_exception_within_scope: "CONDITIONAL_APPROVAL"
  exception_requirements:
    - "authorized_approver"
    - "expiry"
    - "remediation_owner"
    - "mitigation_and_evidence"
    - "release_and_environment_scope"
```

Proper implementations identify authoritative data sources per `condition` and protect them against tampering. If scanners fail to run or SBOM digests mismatch, never default findings to zero. Also test gate efficacy: can direct deploy paths bypass the control?

### 12.2. Post-release detections must feed back into Secure SDLC

CI tests only a point in time. New advisories, yanked patches, or fresh exploit intel can shift risk without any new commits. Link inventories, deployed artifacts, advisory monitoring, and incident/vulnerability response workflows.

Avoid scanning solely on PR merges if the organization aims to catch vulnerabilities disclosed post-build.

## 13. Security assurance evidence for dependency vulnerabilities

A sound security assurance case requires **Claim – Argument – Evidence**.

### 13.1. Scoped claim

Example:

> **CLM-SC-VULN-01:** Within the evaluated release and environment, in-scope runtime and container dependencies were identified and cross-referenced against vulnerability intelligence available at inspection time; findings exceeding policy thresholds were remediated or governed by valid risk decisions.

This claim **does not assert** zero unknown vulnerabilities exist, nor automatically cover CI plugins if excluded from scope.

### 13.2. Argument: why does evidence support the claim?

- Inventory stems from dependency resolution and artifact/image checks.
- Components are identified and linked to releases, commits, digests, and environments.
- Advisory matching used defined data sources with timestamped outputs.
- Significant findings verified package/version and analyzed exploitability.
- Fixes/mitigations were tested on updated artifacts or configs.
- Deployments reconciled against assessed artifacts.
- Unchecked areas, exceptions, and residual risks are disclosed.

### 13.3. Illustrative evidence matrix

| Evidence ID | Contents | Conclusion supported | Limitations |
| --- | --- | --- | --- |
| `EV-VULN-01` | Dependency graph + scope | Versions and transitive relationships per build config | Misses some vendored/runtime-loaded components |
| `EV-VULN-02` | App and image SBOMs | Packaged components per collection method | Depends on metadata and scanner coverage |
| `EV-VULN-03` | Timestamped SCA run + advisory sources | Known findings matched in scope | Misses undisclosed zero-days |
| `EV-VULN-04` | Reachability review / code paths | Basis for assessing advisory applicability | Retains assumptions on dynamic paths and inputs |
| `EV-VULN-05` | PR, version update, tests, and retests | Fix or mitigation effective in testing | Must verify production artifact and config |
| `EV-VULN-06` | Artifact digest & deployment inventory | Assessed version is genuinely deployed | Must monitor old instances, other regions, and drift |
| `EV-VULN-07` | Risk acceptance / VEX justification | How residual risk is governed | Bound by scope, approver, and expiration |
| `EV-VULN-08` | Monitoring / incident runbook | Ability to track changes and respond | Does not prove detecting every exploit |

### 13.4. Sample finding traceability record

```yaml
vulnerability_assurance_record:
  finding_id: "FIND-<id>"
  advisory_ids: ["<CVE-or-vendor-advisory-id>"]
  component:
    ecosystem: "maven"
    purl: "pkg:maven/com.example/xml-component@4.2.1"
    scope: "runtime"
    direct: false
    introduced_by:
      - "document-parser"
      - "archive-reader"
  affected_artifacts:
    - service: "document-api"
      release: "<release-id>"
      image_digest: "sha256:<digest>"
      environment: "production"
  assessment:
    source: "<advisory-and-sca-reports>"
    assessed_at: "<timestamp>"
    affected_range_verified: "<yes|no|unknown>"
    reachable_code_path: "<confirmed|not-observed|unknown>"
    exposure: "<description>"
    impact: "<description>"
    assumptions: ["<assumption>"]
    risk_decision: "<remediate|mitigate|accept|investigate>"
  remediation:
    owner: "<team>"
    action: "<updated-version-or-control>"
    test_evidence: "<ci-run-id>"
    artifact_evidence: "<sbom-or-digest-ref>"
    deployment_evidence: "<deployment-ref>"
  residual_risk:
    description: "<remaining-risk>"
    exception_id: "<if-applicable>"
    approved_by: "<authorized-risk-owner>"
    expires_at: "<timestamp-if-applicable>"
  status: "<open|in-progress|mitigated|verified-fixed|accepted>"
```

Values in angle brackets are **placeholders**, not verified data. Statuses like `verified-fixed` apply only after real test results and deployment evidence back the conclusion.

### 13.5. Tracing from advisory to systems

```mermaid
flowchart LR
    ADV["Advisory / CVE"] --> PKG["Package + affected version"]
    PKG --> SBOM["SBOM / dependency graph"]
    SBOM --> ART["Artifact + release + digest"]
    ART --> ENV["Deployed environment"]
    ADV --> RISK["Threat scenario + risk assessment"]
    ENV --> RISK
    RISK --> CTRL["Upgrade / removal / mitigation"]
    CTRL --> TEST["Retest + scan + deployment evidence"]
    TEST --> DEC["Closure / residual-risk decision"]
```

This trace answers audit, security, and ops questions: *why is release X considered remediated for advisory Y, and which deployments lie outside that conclusion?*

## 14. When can a finding be closed?

Never conflate three states:

- **Code fix merged:** version/code PR merged into source.
- **Fix verified:** control tested effective on the right artifact/build.
- **Risk remediated across scope:** in-scope deployments upgraded or mitigated and verified.

Example: a library is patched on `main` yet cluster B runs the old image. Where scope covers all production, the finding cannot be closed as fully remediated.

### 14.1. Sample closure criteria

1. Affected component/version identified.
2. Remediation or mitigation documented.
3. Updated graph/SBOM shows component state post-change.
4. Relevant security/regression tests passed.
5. Artifact digest recorded and matching deployed artifact.
6. In-scope deployments verified free of affected version, or covered by valid exceptions.
7. Residual risk and monitoring conditions handled per policy.
8. Evidence, owner, timestamp, and closure confirmer stored.

If any criterion is unmet, record exact statuses like `mitigated` or `pending-deployment` rather than `fixed everywhere`.

## 15. Governance, roles, and remediation timelines

A vulnerability management program must assign responsibilities:

| Role | Primary responsibilities | Typical evidence owned |
| --- | --- | --- |
| **Developer / dependency owner** | Understand usage paths, update/swap libraries, fix compatibility | PRs, dependency trees, regression tests |
| **Build/Platform team** | Manage registries, plugins, base images, CI, artifacts | Build logs, SBOMs, provenance, image digests |
| **Security engineer** | Review advisories, triage, assess attack scenarios and compensating controls | Risk assessments, findings, review notes |
| **SRE/Operations** | Verify rollouts and running versions, monitor exploitation | Deployment evidence, telemetry, incident records |
| **Product/Risk owner** | Assess business impact and make risk decisions within authority | Approvals, exceptions, remediation priorities |
| **Assurance/Audit reviewer** | Verify traceability from objectives to evidence | Assurance cases, gap findings, release decisions |

### 15.1. Remediation timelines have no universal number

Set remediation targets by exposure, exploitability, impact, obligations, and mitigation options. An actively exploited flaw on an Internet-facing service holding sensitive data warrants emergency action, whereas an isolated test dependency follows approved standard cadences.

Avoid setting SLAs purely by CVSS scores while ignoring real exploits, intelligence signals, process privileges, or production scope. Adjust priorities dynamically as new intelligence emerges.

### 15.2. Process when no patch exists yet

When upstream lacks a fixed version:

1. Check if the affected feature can be safely disabled.
2. Evaluate compensating controls and verify efficacy.
3. Restrict exposure, privileges, and data flows where feasible.
4. Contact the vendor or monitor trustworthy remediation feeds.
5. Set reassessment dates and accountable owners.
6. Monitor exploitation indicators and verify recovery readiness.
7. If risk breaches tolerance, narrow scope, suspend features, or halt releases.

"No patch available" is decision context, never an automatic license to ignore unacceptable risk.

## 16. Metrics and effectiveness monitoring

| Metric | Question answered | Limitations to recall |
| --- | --- | --- |
| **Dependency inventory coverage** | How many artifacts/deployments hold valid inventories? | Having inventory ≠ identifying every component |
| **Finding triage coverage** | How many critical findings have assessments? | Assess rationale quality, not just ticket counts |
| **Time to identify affected deployments** | Time from advisory to affected deployment list | Hinges on timestamps and deployed inventory completeness |
| **Time to verified remediation** | Time until fix verified in target environments | Never count PR merge time as closure |
| **Open risk by exposure** | Which assets hold open flaws and at what exposure? | CVE counts do not directly measure risk |
| **Exception age / overdue rate** | How many exceptions near/past expiration? | Exceptions require scope and owners |
| **Reintroduced vulnerability rate** | How often do fixed flaws return via deps/images? | Distinguish version drift from updated advisories |
| **Build-supply-chain coverage** | Are plugins/actions and CI tools inventoried and controlled? | Runtime SBOMs miss build dependencies |

A dashboard showing "open CVEs dropping" may reflect patches, or broken scanners/shrinking inventories. Read metrics alongside **coverage, freshness, exceptions, and verification results**.

## 17. Common mistakes

| Mistake | Why dangerous | Improvement |
| --- | --- | --- |
| Checking only direct dependencies | Misses transitive package flaws | Resolve full graph, inspect artifacts, SBOMs |
| Assessing declared instead of packaged versions | Wrong target assessed | Record resolved/packaged/deployed versions |
| Treating all high-CVSS CVEs as equally exploitable | Misprioritizes and creates noise | Analyze reachability, exposure, impact |
| Treating "never saw flaw execute" as absolute proof | Misses dynamic paths or rare configs | Record limits and supplemental checks |
| Scan reports lacking risk owners | Findings sit untriaged/unfixed | Assign owners, risk-based SLAs, tracking |
| Deleting findings or lowering severity to pass gates | Loses audit trails and hides risk | Transparent triage, time-bound exceptions |
| Pinning versions and never updating | Pinned versions accumulate CVEs | Monitor advisories, safe update cadences |
| Overriding transitive versions without tests | Breaks compatibility or adds new risks | Inspect graphs, test, maintain rollbacks |
| Patching app code while ignoring OS image layers | Native/container flaws persist | Inventory and scan container images |
| Ignoring CI plugins | Pipelines exploited before artifacts build | Control toolchains and CI privileges |
| Reusing old SBOMs for rebuilt images | Evidence no longer applies | Bind SBOMs to artifact digests |
| Equating "green scan" with complete safety | Scanners have limits and data evolves | CAE, multiple methods, transparency |
| Forgetting deployments running old versions | Production remains unpatched | Track deployments and runtime inventories |
| Claiming "not affected" without basis | Severe false negatives | VEX/justifications, reviews, reassessment triggers |
| Ignoring unpatched upstream flaws | Risks linger indefinitely | Mitigations, scope limits, owners, expiries |
| Skipping post-remediation verification | Incomplete fixes or missed related paths | Retests, regressions, audit evidence |

## 18. Checklist for assessing a dependency vulnerability

- [ ] Component ID, ecosystem, origin, and advisory ID clearly established.
- [ ] Matched exact affected versions, not just package names.
- [ ] Verified direct/transitive relationships and scopes (runtime/build/test/container).
- [ ] Identified **resolved, packaged, and deployed** versions in relevant scope.
- [ ] Inventory/SBOM bound to commit, build, artifact digest, and environment.
- [ ] Conducted proportional analysis of exposure, reachability, preconditions, and impact.
- [ ] Verified compensating controls and documented assessment method limits.
- [ ] Assigned finding owner, remediation priority, and review milestone.
- [ ] Evaluated upgrade, swap, removal, feature disable, or mitigation options.
- [ ] When fixed, captured updated graph/SBOM plus security/regression tests.
- [ ] Verified new artifact deployed across target environments; checked stale instances.
- [ ] If risk accepted, documented scope, compensating controls, approver, and expiry.
- [ ] "Not affected" or VEX backed by evidence and assumption-change triggers.
- [ ] Release gate never turns missing scans/evidence into `PASS`.
- [ ] Evidence and decisions traceable to exact release and environment.
- [ ] Ongoing monitoring for new advisories, exploit intel, and supported releases.
- [ ] Build plugin, container OS, or source compromise findings scoped appropriately.

## 19. Scenario questions

### Scenario A: dependency not declared directly

An advisory affects `xml-component`. `build.gradle` lacks this package, yet `dependencyInsight` reveals it as a transitive runtime dependency. Can the finding be closed because it is not direct?

**No.** If packaged and vulnerable paths can be triggered, risk persists. Verify version, affected range, call paths, artifacts, and appropriate remediation.

### Scenario B: scanner flags Critical, yet no execution path observed

Security finds no tests invoking the flawed API. Can `not_affected` be recorded immediately?

**Insufficient.** Check dynamic invocations, configurations, rarely exercised features, and source/binary evidence. If sufficient technical rationale holds within scope, record `not_affected` with justification and reassessment triggers; otherwise hold `under_investigation`.

### Scenario C: patch merged, old pods persist in production

The team bumps the library and merges the PR. One production cluster still runs the old image. Can the finding close across all production?

**No.** Separate code fixes from verified remediation and deployed status. Update remaining deployments or record valid exceptions.

### Scenario D: flaw confined to a build plugin

The build plugin was updated, yet CI previously held access to artifact signing tokens. Must prior builds be reviewed?

**Potentially yes.** Analyze exploit preconditions and exposure window; if toolchain abuse was plausible, inspect artifact provenance, runners, logs, credentials, and rebuild/revocation procedures. Updating the plugin addresses ongoing risk, not past builds automatically.

### Scenario E: no upstream patch available

A file-format library has an advisory with no fixed version while the service exposes customer uploads. Can teams proceed simply because no upgrade exists?

**Not automatically.** Assess impact, seek mitigations or feature restrictions, verify efficacy, and seek risk owner decisions against thresholds; if mandatory requirements remain unmet, defer releases or disable the risky path.

### Scenario F: SCA finds zero CVEs

A package is embedded inside a shaded JAR and missed by SCA tooling. Does "0 findings" prove the package has no vulnerabilities?

**No.** Inventory coverage is insufficient. Inspect artifacts/binaries via supplemental methods, identify embedded components, and log tool limitations.

### Scenario G: CVE marked `fixed` by vendor

An advisory marks `fixed` for a new package release, while the app still uses the older version. Can the product report `fixed` because an upstream patch exists?

**No.** An upstream fix is only an opportunity to remediate. Integrate that version into artifacts, test, and verify in-scope deployments before concluding the product is fixed.

## 20. Conclusion

**Vulnerabilities in dependencies** stem from components that software or build/operational chains rely upon—including transitive dependencies, native libraries, container OS layers, and CI tools. Accurate detection requires complete inventories and reliable advisory intelligence; accurate evaluation requires checking affected versions, exposure, reachability, exploit preconditions, impact, and compensating controls.

In **security assurance**, every vulnerability conclusion requires explicit scope: which package, version, artifact, environment, test and deployment evidence, residual risks, and accepting authority. SBOMs, SCA, risk assessments, release gates, evidence manifests, and post-release monitoring reinforce one another to build grounded confidence.

**The objective is not clearing dashboard alerts at all costs, but accurately identifying which risks the system faces, reducing them with verified controls, and keeping evidence aligned with the software actually running.**
