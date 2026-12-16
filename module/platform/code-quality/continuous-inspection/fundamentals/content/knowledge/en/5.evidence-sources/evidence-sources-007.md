# Dependency, Secret, and Security-Risk Code Scan Results

## 1. Why Must Security Scan Results Be Read Properly?

In a continuous code quality inspection process, scanners can run at commit, pull request (PR), CI, or pre-release stages. Beyond maintainability rules, pipelines typically need to check dependent libraries, exposed secrets, and code patterns carrying security risks.

These three check groups produce different types of evidence:

- **Dependency scanning (SCA):** identifies software components the product uses, their versions, and known risks such as vulnerabilities or license issues.
- **Secret scanning:** searches for tokens, passwords, keys, or credentials that may have entered source code, configs, Git history, or artifacts.
- **Security-risk code analysis (SAST):** finds implementation patterns that can lead to vulnerabilities, such as untrusted data entering queries, file paths, or system commands without proper controls.

Scan results serve as evidence for investigation and decision-making. A warning is not always an exploitable vulnerability; conversely, a zero-warning report does not prove the system is completely secure. File scope, dependency detection capability, rule configuration, input data, and scanner limits all affect results.

When reading a finding, answer four questions:

1. Which component or code snippet did the scanner observe?
2. What specific risk does the evidence indicate?
3. Under which conditions can the risk impact the product?
4. Who will verify, remediate, and re-check?

## 2. Three Primary Evidence Sources

| Source | Inspected target | Finding examples | Common remediation direction |
|---|---|---|---|
| Dependency scanning / SCA | Packages, versions, dependency trees, images, or artifacts | Dependency with CVE, end-of-life package, license needing review | Upgrade version, swap package, apply patch, or assess risk |
| Secret scanning | Source, config, commit history, and scanned artifacts | API tokens, private keys, passwords, or credentials | Revoke/rotate secret, investigate usage scope, remove from storage sources |
| SAST | Data flow and source code structure | SQL injection, path traversal, command injection, SSRF | Verify data path, fix code, add tests, and re-run scanner |

A product may integrate all three check types in one interface, yet their meanings must not be conflated. For instance, a CVE belongs to a dependency component; a token-like string belongs to secret detection; a dangerous data flow inside a request handler belongs to SAST. Each requires its own evidence, verification method, and remediation workflow.

## 3. Reading Dependency Scan Results

### 3.1. Where do scanners identify dependencies?

SCA (Software Composition Analysis) identifies software components used by a project. Data sources typically include:

- Manifests declaring packages and direct versions.
- Lockfiles recording resolved versions, including many transitive dependencies.
- SBOMs (Software Bill of Materials) describing component inventories of a product or artifact.
- Metadata of packages, binaries, container images, or vendored libraries.
- Source code or directory structure analysis to detect components when manifests are missing.

Manifests and lockfiles serve distinct roles. Manifests describe dependency requirements declared by the project; lockfiles allow reproducing the exact resolved version tree. Looking only at manifests can miss actual transitive versions. Scanning only lockfiles may still fail to fully detect manually copied binaries or third-party code.

Therefore, confirm which input types the scanner scanned and whether both direct and transitive dependencies are covered.

### 3.2. Direct and transitive dependencies

- **Direct dependency:** a package declared and used directly by the project.
- **Transitive dependency:** a package pulled into the dependency tree by another dependency.

An application may not directly declare a vulnerable library yet still use it through another package. For example:

~~~text
Application
└── web-framework
    └── request-parser
        └── vulnerable-library
~~~

In this case, the finding lies in the package at the bottom of the tree. The team needs to identify which parent package brings it in, which version is locked, and whether the parent package can be upgraded or the dependency overridden in a supported way.

Do not manually delete a transitive package from the lockfile if the package manager will regenerate the dependency tree. Changes must be made through the manifest, override/resolution mechanisms, or an appropriate parent dependency version, followed by regenerating the lockfile and testing.

### 3.3. Fields to read in an SCA finding

A useful SCA result typically provides:

| Field | Meaning |
|---|---|
| Component/package | Name of the identified component |
| Ecosystem | Package ecosystem, such as npm, Maven, NuGet, or PyPI |
| Installed version | Version present in the dependency tree or artifact |
| Affected range | Affected version range per advisory |
| Fixed version | Version stated as fixed, if available |
| Vulnerability ID | Identifier such as CVE or vendor advisory ID |
| Severity / CVSS | Severity level per data source |
| Dependency path | Path from the application to the affected package |
| Reachability | Evidence or estimate of whether code flows use the affected portion |
| Evidence source | Advisory database, SBOM, manifest, lockfile, or detection source |

Verify whether the version in use actually falls within the affected range. An advisory might apply only to a specific version branch, a specific configuration, or a certain feature.

If a fixed version exists, check compatibility and upgrade paths. If no fix exists yet, the team may need to replace the package, disable affected features, isolate the component, or apply vendor-recommended mitigations.

### 3.4. What do CVE, advisory, and CVSS tell us?

- **CVE** is a public identifier for a documented vulnerability.
- **Security advisory** provides details on impact scope, versions, exploitation conditions, and fixes. Advisories may be published by vendors or security databases.
- **CVSS** is a scoring system rating vulnerability severity based on technical characteristics. Scores help with initial comparison and sorting, but do not automatically determine project priority.

A CVE with high CVSS still needs to be placed in deployment context. The team should inspect whether the package is actually packaged or exists only in dev tools; whether affected features are enabled; whether the component is reachable from external flows; what data or privileges could be impacted; and what extra safeguards are active.

Conversely, a lower CVSS score does not mean it can be ignored. A vulnerability in a library handling authentication, authorization, or sensitive data may warrant high priority due to its role in the product.

### 3.5. Reachability and exploitability

Some tools provide reachability info estimating whether the application calls the affected code segment. This is useful evidence, though its limits must be understood:

- Absence of reachability evidence may result from missing build info, incomplete analysis, or dynamically constructed call flows.
- Having reachability indicates a call path may exist, though exploitation conditions are not guaranteed to be met.
- Reachability does not replace inspecting configuration, input data, permissions, and the actual environment.

Thus, do not automatically close a vulnerability simply because the scanner found no call path. If reachability results are unclear, mark for investigation and supplement evidence from builds, tests, or manual analysis.

### 3.6. Example of handling a vulnerable dependency

Suppose the scanner reports that package request-parser in the dependency tree has a version inside the affected range. Results indicate the package is pulled in by web-framework.

The team can:

1. Check the lockfile to confirm the actual version and dependency path.
2. Read the advisory to identify affected versions, exploitation conditions, and the fixed version.
3. Determine whether the package is in the release artifact or used only in development environments.
4. Check whether the application uses the affected feature and whether inputs can come from untrusted sources.
5. Upgrade web-framework to an updated version, or apply a supported resolution if needed.
6. Regenerate the lockfile, run build/tests, and run the SCA scan again.
7. Retain evidence of the new version and close the finding once the scanner confirms it is no longer affected.

If upgrading immediately is blocked by compatibility, record owner, rationale, risk level, mitigations, and review date.

## 4. Reading Secret Scan Results

### 4.1. What is a secret?

A secret is authentication or confidential data granting access to a system, service, or resource. Examples:

- API keys and access tokens.
- Account passwords or database connection strings containing credentials.
- Private keys, certificate keys, or signing keys.
- Cloud credentials, service account keys, and webhook secrets.
- Tokens used in CI/CD or service accounts.

A secret committed into a repository can be copied across clones, forks, logs, caches, artifacts, or backups. Removing the line containing the secret from the latest commit does not ensure the secret has been revoked from prior copies.

### 4.2. How do scanners detect secrets?

Secret scanners can combine multiple techniques:

- **Pattern matching:** searching for strings matching common formats or prefixes of a provider.
- **Entropy analysis:** detecting high-randomness strings that may be tokens or keys.
- **Context analysis:** inspecting variable names, file names, locations, and surrounding context.
- **Provider validation:** in some integrations, checking tokens against the issuing service to determine whether they remain active.

These methods can generate false positives. Sample strings in docs, test fixtures, or examples may resemble real credentials. Unusually formatted or split secrets may go undetected.

Results must be verified through secure procedures. Do not copy secret values into tickets, chats, or logs for discussion. Store only location, credential type, verification status, and necessary reference IDs.

### 4.3. Information to read

| Field | Meaning |
|---|---|
| Secret type | Type of token, key, or credential suspected by the scanner |
| File/path | File containing the suspicious string |
| Line/commit | Associated location and commit |
| Detection method | Pattern, entropy, context, or provider validation |
| Confidence | Detection confidence if provided by the tool |
| Validation status | Unverified, valid, invalid, or validation unsupported |
| Exposure scope | Current source, Git history, artifacts, logs, or other environments if determined |
| Owner | Team owning the credential or related system |

Determine whether the scanner scanned current files only or Git history as well. Some configurations inspect only PR diffs; others scan the entire repository or history. Do not assume a PR scan inspected all historical commits.

### 4.4. Handling a potentially exposed secret

If a credential is likely real, prioritize addressing whether the credential remains active:

1. Identify credential type and issuing system via secure internal procedures.
2. Revoke or disable the exposed credential.
3. Generate a new credential and update consumers per secret management procedures.
4. Inspect access logs and suspicious activity within the relevant timeframe.
5. Identify all places where the secret appeared: commits, Git history, PRs, logs, artifacts, caches, or other copies.
6. Purge the secret from source and history via approved procedures, after revoking the credential.
7. Re-run secret scanning and verify the corresponding finding is gone.
8. Document the incident, impact scope, and preventive measures.

**Revoking or rotating the credential is the top priority.** Rewriting Git history may reduce visibility of the string in the repository, yet does not invalidate the old credential. Any previously created clones or artifacts may also still contain the old value.

### 4.5. False positives and exempted cases

A warning can be a false positive when the string is merely a placeholder, dummy data, or an example unusable for authentication. Before exempting, verify that:

- The value is not a real credential and cannot be used to access systems.
- No real copy exists in history, artifacts, or related logs.
- The exception applies only to the necessary string or location.
- Rationale and verifier are recorded per process.

Do not create broad exceptions covering entire files or directories just for one sample string. Config files or tests can still receive real secrets in subsequent changes.

## 5. Reading Security-Risk Code Analysis Results

### 5.1. What issues does SAST find?

SAST (Static Application Security Testing) analyzes source code or intermediate program representations to find patterns that may lead to vulnerabilities. Common issue categories include:

- Injection: untrusted data passed into queries, commands, or interpreters.
- Path traversal: inputs able to control file paths outside permitted boundaries.
- SSRF: application sends requests to user-controlled destinations without proper checks.
- Insecure deserialization: data deserialized in ways that can trigger dangerous behavior.
- Broken access control: incomplete or misplaced permission checks.
- Cryptographic misuse: improper algorithms, modes, or key management.
- Unsafe file handling: handling uploads, file names, content types, or permissions with insufficient control.
- Sensitive data exposure: sensitive data logged, returned, or stored improperly.

Rule names, categorization, and detection capability depend on tool, language, and framework. A warning typically points out a suspicious code pattern or data path; reviewers need to verify execution conditions and application context.

### 5.2. Source, sink, and sanitizer

One way to read many SAST findings is to identify three elements:

- **Source:** where untrusted data enters the application, such as query parameters, request bodies, headers, file uploads, or external system data.
- **Sink:** where data is used sensitively, such as SQL statements, OS commands, file paths, request URLs, or rendered HTML.
- **Sanitizer/validation:** checks, normalization, encoding, or safe APIs preventing data from causing unintended behavior.

Illustrative SQL injection example:

~~~text
Source:
  request.query["name"]

Sink:
  SQL query concatenated directly from the name value

Mitigation:
  Use parameterized queries and appropriate business validation
~~~

When inspecting a warning, trace data from source to sink. Determine whether validation or safe APIs sit in between; check whether validation fits usage context rather than performing superficial checks. Stripping special characters with a generic filter usually cannot replace parameterized queries or dedicated APIs.

### 5.3. Why can SAST produce false alarms or misses?

SAST typically relies on language models, frameworks, data flow, and analysis configurations. Common limitations include:

- Data flows passing through reflection, dynamic dispatch, or custom frameworks are incompletely modeled.
- Internal sanitizers are unrecognized by the scanner.
- Data originates from external configs or services outside the analysis scope.
- Auto-generated code or dependencies lack corresponding source code.
- A call path appears only under special runtime conditions.
- Rules do not cover a new bug class or pattern.

Therefore, distinguish:
- **False positive:** warning does not reflect a vulnerability in real context.
- **False negative:** vulnerability exists yet the scanner did not detect it.
- **Needs review:** insufficient evidence to confirm or refute.

Do not close a warning simply because current tests fail to reproduce it. Check whether tests cover the right data path, configuration, and exploitation conditions.

### 5.4. Reading a SAST finding

A finding should be inspected across these fields:

| Field | Question |
|---|---|
| Rule ID / CWE | Which weakness class is the scanner describing? |
| File and location | Which code snippet contains the issue? |
| Source and sink | Where does data enter and where is it used? |
| Data flow | How did the scanner infer the data path? |
| Severity | How does the tool classify severity? |
| Confidence | Is evidence certain or merely heuristic? |
| Exploitability/context | Under which conditions can the issue be triggered? |
| Remediation guidance | Which safe API or implementation is recommended? |

CWE (Common Weakness Enumeration) is a classification system for software weakness types. CWE helps teams understand the nature of an issue and relate similar findings, though a CWE ID alone does not fully describe impact in a specific application.

### 5.5. Example of verifying a path traversal warning

Suppose SAST detects a filename from a request concatenated onto a storage directory. The team needs to:

1. Determine whether users can control the filename value.
2. Trace that value to the file read/write operation.
3. Verify whether the application normalizes the path and checks that the final path still stays inside the permitted directory.
4. Consider symlinks, encoding, and OS differences if relevant.
5. Prefer APIs identifying file IDs or mapped names rather than using arbitrary paths directly.
6. Add tests for valid paths, out-of-scope paths, and input variants.
7. Re-run SAST and tests to verify the fix.

Do not conclude safety simply because the input string lacks a pattern like ../. Inspect how the OS and API process paths after normalization.

## 6. Distinguishing Severity, Confidence, and Priority

These three attributes answer different questions:

- **Severity:** if the issue occurs, how serious could the technical impact be?
- **Confidence:** how reliable is the scanner's evidence?
- **Priority:** which tasks should the team handle ahead of others, based on risk and product context?

Examples:

- A high-severity SAST warning with low confidence may require rapid verification before deciding to block a PR.
- A medium-severity dependency CVE sitting in a public service, handling critical data, with a clear exploitation path may receive high priority.
- A secret scanner detecting a token confirmed as a real credential requires urgent handling because the credential may still be active, even if the scanner provides no CVSS score.

Do not use a single severity score to rank all finding types. Teams must also weigh exploitability, exposure, affected data and privileges, deployment scope, mitigations, patch status, and age of the finding.

## 7. Triage and Finding Handling Workflow

A consistent workflow prevents warnings from being closed without evidence or ignored due to excessive noise.

### 7.1. Recommended handling statuses

| Status | Meaning | Next step |
|---|---|---|
| New | Newly detected, unreviewed | Assign owner and verify |
| Confirmed | Evidence confirms risk exists | Prioritize and create remediation work |
| Needs investigation | Insufficient data to conclude | Add logs, tests, dependency paths, or review |
| False positive | Verified warning is incorrect in this context | Record rationale and exception scope |
| Accepted risk | Risk is understood and intentionally accepted | Record approver, mitigations, and review deadline |
| Fixed | Fixed or upgraded | Re-run scanner and tests to verify |
| Verified closed | Scanner no longer detects it and test evidence passes | Close finding per process |

Status names may differ across tools. Teams should align on meanings and transition criteria so reports across teams remain comparable.

### 7.2. Handling flow

~~~mermaid
flowchart TD
    A[Scanner produces finding] --> B[Check source and scope]
    B --> C{Sufficient evidence?}
    C -->|No| D[Needs investigation]
    D --> E[Add data, tests, or review]
    E --> B
    C -->|Yes| F{Risk confirmed?}
    F -->|No| G[False positive with rationale]
    F -->|Yes| H[Assess impact and priority]
    H --> I{Can remediate?}
    I -->|Yes| J[Fix code, upgrade dependency, or revoke secret]
    I -->|Not yet| K[Accepted risk with approver and deadline]
    J --> L[Re-run scanner and tests]
    L --> M{Verified?}
    M -->|No| D
    M -->|Yes| N[Verified closed]
~~~

For potentially exposed secrets, credential revocation must happen immediately upon confirming or having reasonable grounds that the credential is real. Do not wait until completing the entire normal triage process before disabling the credential.

### 7.3. Evidence to retain

A good remediation ticket should record:

- Finding ID, scanner type, and tool version.
- Project, branch, commit SHA, and scan timestamp.
- Package/version, file/line, CVE/CWE, or appropriate secret type.
- Brief description of data flow or dependency path.
- Severity, confidence, and prioritization rationale.
- Owner, status, and deadline.
- Remediation approach or risk acceptance rationale.
- Re-scan results and related tests.

For secrets, do not store credential values in tickets or logs. Store only secret type, location, finding ID, and safe reference details.

## 8. Integrating Results into Commits, PRs, and CI

### 8.1. Scanning early and re-scanning at multiple milestones

A common strategy:

- **Commit/pre-commit:** fast checks for secrets and low-cost security rules to stop sensitive data from entering the repository.
- **Pull request:** scan changed dependencies, secrets in diffs, and SAST on new code or affected scope.
- **Main branch:** run fuller analysis to update baselines, dependency trees, and main branch security status.
- **Build/release:** scan actual artifacts, containers, or SBOMs about to be released.
- **Scheduled:** re-scan dependencies and artifacts to catch newly published advisories after commit time.

Scanning at PR provides early feedback, yet does not replace re-scanning dependencies later. A package with no advisories today may have a vulnerability published tomorrow.

### 8.2. Security quality gates

Quality gates can enforce conditions by finding type, for example:

- No confirmed secrets allowed in new changes.
- No new dependencies allowed with vulnerabilities exceeding the chosen risk threshold.
- No new SAST findings allowed in designated critical categories.
- Require high-risk findings to have an owner and decision before merge.
- No expired exceptions allowed.

Exact thresholds must fit the product, scanner capabilities, and organizational policy. Do not block pipelines based solely on total finding counts if figures include uncategorized legacy warnings or false positives. Conversely, do not lower gates merely to reduce pipeline failures.

### 8.3. Baseline and new code

For repositories with many historical warnings, teams can store a baseline and apply stricter gates on new findings. Ensure:

- Baselines tie to clear commits or reference milestones.
- Legacy findings continue to be tracked by age, severity, and owner.
- When PRs edit legacy code areas, related findings are re-examined.
- Dependency changes are not ignored simply because the package pre-existed.
- Old secrets in history are still addressed if credentials might remain active.

A baseline is a way to manage existing debt, not a mechanism to erase remediation responsibility.

## 9. Prioritizing Remediation by Context

A practical ranking combines severity with four factors:

1. **Exposure:** is the component reachable from the Internet, internal networks, logged-in users, or only build environments?
2. **Exploitability:** do real exploitation conditions, data paths, and required privileges exist?
3. **Impact:** which data, accounts, services, or business operations could be affected?
4. **Remediation:** is a safe patch, alternative version, or feasible mitigation available?

Prioritization examples:

| Scenario | Prioritization direction |
|---|---|
| Real credential committed and still active | Revoke/rotate immediately, then investigate exposure scope |
| Dependency with critical vulnerability in public component with exploit path | Prioritize urgent upgrade or mitigation |
| SAST detects injection in endpoint accepting untrusted input | Verify rapidly and prioritize fix by impact |
| CVE in test-only package, not packaged | Verify scope and evaluate under dependency policy |
| Low-confidence SAST warning lacking data path | Investigate and gather evidence before deciding |
| End-of-life dependency without CVE yet | Plan upgrade based on criticality and replaceability |

These are reasoning examples, not a fixed ranking table. Each organization must specify remediation SLAs per risk level and operational requirements.

## 10. Combined Example: A PR with Three Finding Types

Suppose a PR adds a customer data intake endpoint. CI reports three findings:

**Finding A — Dependency**

SCA detects a parser package in the dependency tree whose version lies within an affected range. The package is pulled in by the framework in use.

Handling: check lockfile, advisory, dependency path, and fixed version; upgrade framework or adjust dependency in a supported way; run compatibility tests and re-scan SCA.

**Finding B — Secret**

Secret scanner detects an API-token-formatted string in a test config file.

Handling: verify via secure procedure whether it is a placeholder or a real credential. If real or potentially exposed, revoke/rotate first, check copies, and remove the string from source. If dummy data, document evidence and create a narrow exception if needed.

**Finding C — SAST**

SAST detects request data concatenated into a query string.

Handling: trace source and sink, verify whether the query API supports parameters, switch to parameterized queries, add tests with special inputs, and re-run SAST.

The three findings should not be handled with one generic action. The dependency requires upgrading the component; the secret requires protecting the credential and investigating exposure; SAST requires fixing data processing flow. CI should only let the PR pass once gate conditions are satisfied or policy-approved exceptions exist.

## 11. Limitations to Document

Every scanner type has blind spots:

- SCA may miss manually copied packages, binaries without metadata, or build-generated components.
- Advisory databases may update late, lack details, or differ in ratings across sources.
- Secret scanning can miss encrypted, split, or dynamically generated credentials; it can also flag sample strings.
- SAST depends on language models, frameworks, build configurations, and data-flow inference capabilities.
- Reports can be skewed if scanners scan the wrong commit, miss files, or use stale build/test data.
- Source scan results do not necessarily reflect the exact packaged and deployed artifact.

Therefore, combine scanners with reviews, security testing, dependency management, runtime monitoring, and incident response processes. When a scope goes unscanned, document the gap and compensating controls.

## 12. Monitoring Scanning Effectiveness

Beyond total finding counts, teams can track:

| Metric | Management meaning |
|---|---|
| New findings by type and severity | Where new risks are emerging |
| Mean time to triage | Time from detection to decision |
| Mean time to remediate | Time from confirmation to remediation |
| Overdue findings | Issues exceeding policy remediation deadlines |
| False positive rate | Rule quality and relevance |
| Outdated dependencies overdue for update | Component upgrade debt |
| Secrets revoked on time | Responsiveness when credentials are exposed |
| Recurring findings | Quality of remediation or preventive processes |
| Successful scan coverage | Completeness of inspected source, dependencies, and artifacts |

Define denominators and measurement scopes. For instance, falling finding counts might mean better code, or it might mean the scanner stopped scanning a directory or changed rules. When comparing over time, record tool versions, configurations, baselines, and scan scopes.

## 13. Checklist for Reading and Handling Reports

- [ ] Confirm the report belongs to the right project, branch, commit, and artifact.
- [ ] Verify the scanner scanned complete source, manifests, lockfiles, and required scope.
- [ ] For SCA, check package, ecosystem, version, affected range, fixed version, and dependency path.
- [ ] For CVEs, read advisories and evaluate exposure, exploitability, impact, and upgrade feasibility.
- [ ] For secrets, verify credential type securely and avoid copying values into logs/tickets.
- [ ] If a secret is potentially exposed, revoke or rotate the credential and inspect impact scope.
- [ ] For SAST, trace source, sink, data flow, and validation/sanitizers.
- [ ] Distinguish severity, confidence, and priority.
- [ ] Assign owner, status, deadline, and remediation method for confirmed findings.
- [ ] Document rationale and scope for false positives or accepted risks.
- [ ] Re-run scanners and tests after fixing.
- [ ] Monitor legacy findings, exceptions, and new advisories after merge/release.

## 14. Conclusion

Dependency, secret, and security-risk code scan results are three complementary evidence sources in continuous inspection. SCA helps teams understand software components and known vulnerabilities; secret scanning detects potentially exposed credentials; SAST highlights code patterns that may introduce vulnerabilities during data processing.

The value of scanners depends on teams reading evidence properly, verifying context, and choosing appropriate actions. Every finding needs an owner, status, and re-check outcome. Even a zero-finding report must be understood within tool scope and capability limits. When results are integrated cleanly into commits, PRs, and CI, teams can detect risks early, prioritize fixes by impact, and track improvements with verifiable data.