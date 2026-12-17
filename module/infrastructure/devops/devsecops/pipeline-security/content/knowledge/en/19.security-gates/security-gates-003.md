# Prioritizing Findings by Severity, Exploitability, and Context

CI/CD security gates can surface hundreds of issues from SAST, SCA, secret scanning, IaC scanning, container scanning, runner checks, and provenance verification. If every alert is treated identically, development teams become overwhelmed, critical bugs get buried in long lists, and operators tend to ignore warnings. Conversely, relying solely on scanner severity scores can cause a pipeline to block a low-impact issue while missing a real exploit path capable of leaking credentials or tampering with release artifacts.

Within **DEVSECOPS_PIPELINE_SECURITY**, findings must be prioritized by real risk: technical impact severity, exploitability, reachability of the affected component, the asset's role in the pipeline, release stage, and existing mitigations. CVSS scores, EPSS, known exploited vulnerability catalogs, and scanner outputs are important inputs; they do not replace contextual evaluation. Security gates need explicit decision rules, accountable owners, remediation deadlines, and a controlled exception mechanism.

## 1. Distinguishing Severity from Priority

These two terms are often used interchangeably:

- **Severity:** describes the technical impact if an issue is exploited under certain assumptions. For example, a vulnerability may enable remote code execution, sensitive data reading, or privilege escalation.
- **Priority:** determines which issues must be addressed first in a specific environment, based on severity, exploitability, exposure, asset value, blast radius, and time to remediate.

A high-severity vulnerability is not always the highest immediate risk in every application. A medium-severity flaw located in a component processing untrusted input, with an active exploit in the wild and running on a runner holding release credentials, may require immediate remediation. Conversely, a critical alert in a test-only dependency with no execution path in production and strong isolation may rank behind an issue opening a path to production secrets.

Never use context to arbitrarily downgrade every alert. If an active exploit exists, critical assets are exposed, or mitigations are unverified, priority must be elevated even when the initial severity score is not high.

## 2. Signals to Combine When Ranking

A prioritization decision can rely on the following signal groups:

| Group | Question to answer | Reference data |
|---|---|---|
| Severity | What is the maximum technical impact? | CVSS, CWE category, code execution capability, data read/write, privilege escalation |
| Exploitability | Is it exploitable under real-world conditions? | EPSS, public exploits, exploit maturity, authentication requirements, and complexity |
| Known exploitation | Has the vulnerability been exploited in the wild? | CISA KEV and vendor/threat intelligence advisories |
| Reachability | Is the component or code path actually invoked? | Call paths, runtime inventory, package usage, routes, and deployment configuration |
| Exposure | Who can reach the weakness? | Internet-facing, network boundaries, pull requests, registries, runners, or control planes |
| Asset criticality | Which assets does the component protect? | Production, signing services, secret managers, release registries, build runners |
| Pipeline stage | At which stage does the issue appear? | Source, dependency, build, artifact, publish, signing, or deployment |
| Blast radius | If exploited, what is the impact scope? | Repositories, projects, tenants, environments, runner pools, and credential scope |
| Mitigations | Which active, verified mitigations exist? | Network policies, disabled features, WAFs, permission boundaries, isolation |
| Confidence | Is the finding reliable and reproducible? | Scanner evidence, file/line, package version, configuration, and false-positive review |

Not every scanner provides all of these fields. Explicitly record which fields are observed data, which are inferred, and which are missing. Missing critical data should increase caution rather than automatically lowering priority.

## 3. Evaluating Severity

Severity is the starting point for understanding impact, not the final conclusion. When reading a finding, examine:

- Which security properties may be impacted: confidentiality, integrity, or availability.
- Exploitation outcomes: code execution, secret reading, artifact tampering, privilege escalation, denial of service, or configuration changes.
- Prerequisites required before exploitation.
- Whether user interaction or special conditions are required.
- Whether impact is confined to one job/repository or spreads to runner pools, registries, or production.
- Whether unauthorized actions can be recovered from or detected.

CVSS provides a structured way to describe severity. Read the vector and scoring assumptions rather than looking only at Critical/High/Medium/Low labels. A CVSS score does not indicate whether the component is deployed, network-accessible, or actively exploited in a specific environment.

For pipeline misconfigurations, there may be no CVSS score. For instance, a workflow granting broad write tokens to every pull request is a privilege and architectural risk; evaluate token permissions, event sources, repositories, runners, and resources the token can modify.

## 4. Evaluating Exploitability

Exploitability depends on technical conditions and the threat landscape:

- Are there public exploits or automated exploit scripts?
- Is the vulnerability listed in known-exploited catalogs such as CISA Known Exploited Vulnerabilities (KEV)?
- Do EPSS or threat intelligence feeds show rising short-term exploitation probability?
- What initial access does an attacker require?
- Can it be exploited remotely, via pull requests, dependencies, or input artifacts?
- Does it require rare configurations or user interaction?
- Are there scan/attempt indicators in organizational logs?

EPSS estimates the probability of exploitation over a timeframe based on FIRST data and models; it is not the probability that a specific organizational system will be breached. KEV indicates a vulnerability has been observed being exploited in the wild; presence in KEV is a strong prioritization signal, though affected products, versions, and exposure still must be checked.

The absence of a public exploit does not mean something cannot be exploited. Techniques may exist privately or remain unobserved. For privileged assets such as signing services, administrative runners, or secret managers, remain cautious when exploitability is unclear.

## 5. Reachability and Exposure in the CI/CD Context

A vulnerable dependency poses application risk only when deployment and execution conditions align. However, do not rely on a "not reachable" conclusion if analysis tools do not fully cover runtime, plugins, or indirect call paths.

Reachability questions:

- Is the package included in the actual artifact or image?
- Is the component called at runtime or present only in the build/test toolchain?
- Is the vulnerable code path exercised by an enabled feature?
- Can an attacker control inputs reaching that code path?
- Is the component dynamically loaded, invoked via reflection, plugins, or native bindings?
- Is the dependency used in build scripts, test runners, or pipeline actions?

Exposure in a pipeline can differ from application exposure:

- A package does not run in production, but its lifecycle hook executes during dependency installation on a runner holding secrets.
- A CI action is triggered only by pull requests, yet holds a repository write token.
- An internal service is not exposed to the Internet, but runners have network routes to it and accept code from contributors.
- A container image is not public, yet is deployed to production with access to critical data.

Therefore, reachability assessment must cover both build time and runtime. A "dev-only" dependency can still be dangerous if its scripts run in a privileged pipeline.

## 6. Evaluating Asset Criticality and Blast Radius

Not every runner, registry, or repository carries the same value. Tagging assets with criticality aligns prioritization with breach impact.

| Asset | Example impact if compromised | Attention level |
|---|---|---|
| Signing service/HSM/KMS | Signing forged artifacts or abusing signing privileges | Very high |
| Release registry/package namespace | Replacing packages trusted by many consumers | Very high |
| Production deployment identity | Altering production workloads or environments | Very high |
| Shared runner with secrets/broad access | Reading credentials, poisoning caches, or affecting multiple repositories | Very high |
| Secret manager | Reading additional credentials and expanding attack scope | Very high |
| Isolated development runner | Affecting a single project or test environment | Scoped |
| Test artifact store | Distributing malicious files or exposing test data | Per access permissions and consumers |

Blast radius increases when one principal is shared across repositories, runners mix job trust tiers, caches are broadly shared, or registries permit overwrites. A finding on a shared component must be evaluated across all consumers, not only the repository where a scanner first flagged it.

## 7. Considering the Pipeline Stage Where a Finding Appears

A finding's context changes by location:

| Stage | Example finding | Prioritization question |
|---|---|---|
| Source/workflow | Hardcoded secret, workflow injection, unpinned action | Can untrusted code steal tokens or modify workflows? |
| Dependency fetch/install | Malicious package, install hook, dependency confusion | With what permissions do scripts run and which secrets/networks can they reach? |
| Build/runner | Weak runner hardening, Docker socket, broad host privileges | Can a job affect the host, other jobs, or credentials? |
| Artifact | Secret in package, modified binary, SBOM digest mismatch | Does the final artifact match the verified content? |
| Registry/publish | Broad write token, mutable tag, package overwrite | Which principals can alter consumer-trusted artifacts? |
| Signing/provenance | Loose signer identity, attestation subject mismatch | Who can sign and does the verifier check the exact digest? |
| Deployment | Approval bypass, wrong digest deployed, broad production permissions | Are the artifact and environment verified prior to deployment? |

Late-stage findings can have large blast radii because artifacts are close to production. Yet flaws in source/workflows or dependencies can open paths across multiple downstream stages. Ranking must consider propagation potential, not only detection location.

## 8. Making Prioritization Decisions with a Contextual Matrix

A qualitative matrix can support triage. The matrix does not replace policy, but helps teams remain consistent when a calibrated quantitative model is unavailable.

| Combined conditions | Remediation priority | Suggested gate action |
|---|---|---|
| High severity; active or reliable exploit; critical/exposed asset | Urgent | Block release/deploy; open incident or hotfix; assess blast radius |
| High severity; reachable; accessible from untrusted input or impacts credentials | Very high | Block affected job/release; require owner and short remediation deadline |
| Medium severity with path to secrets, signing, registry, or production identity | High | Block privileged step or require verified mitigation |
| High severity but proven unreachable, component undeployed, and effective isolation | Downgradeable after review | Record evidence, owner, conditions, and review date; never auto-suppress |
| Low/medium severity, limited exposure, no exploit, minor impact | Planned | Create ticket, set SLA deadline, and track |
| Low-confidence finding or likely false positive | Verification triage | Do not suppress yet; inspect evidence and confirm via review |
| Missing reachability, asset, or exploitability data on critical assets | High caution | Gather data; keep gate blocked or in manual review per policy |

Any decision to downgrade priority must state supporting facts. For example, "not reachable" must rest on architecture, call graphs, runtime configuration, or empirical testing—not merely because the package is marked as a development dependency.

## 9. Risk Scoring Models: Use for Ordering, Not False Precision

An organization may use an internal scoring scale to order backlogs. If used, publish evaluation dimensions, weights, data sources, missing-data handling, and calibration owners. Avoid directly summing heterogeneous scales like CVSS, EPSS, and criticality without normalization.

A qualitative model can evaluate:

- Severity: technical impact.
- Exploitability: likelihood and maturity of exploitation.
- Exposure/reachability: attacker accessibility.
- Asset criticality: value and privileges of the asset.
- Blast radius: scope of impact if exploited.
- Mitigation confidence: effectiveness and verifiability of controls.

Findings can be grouped into Critical/High/Medium/Low after evaluating these dimensions. If using a numeric formula, test it against historical data to prevent one dimension from dominating or producing counterintuitive results. Never claim a finding has "risk score 8.7" if input data is missing, the model is uncalibrated, or readers cannot understand the calculation.

Scores help sort lists; block, exception, and deploy decisions must rely on explicit policies and concrete evidence.

## 10. Applying Priority to Security Gates

Security gates must turn scanner results into consistent decisions:

### 10.1. Block

Block when a finding exceeds policy thresholds or introduces unacceptable risk for the next step. Examples:

- Active secret in source or artifact.
- Dependency with an active exploit reachable from untrusted input.
- Workflow granting broad write permissions to pull request jobs.
- Privileged runner accessible by untrusted code.
- Final artifact missing mandatory provenance or failing digest match.
- Invalid signing identity or unauthorized release principal.
- Vulnerability/configuration allowing out-of-policy changes to production or critical registries.

Blocks must identify the finding, rule, evidence, owner, and action needed to unblock. Never return just "pipeline failed" without telling developers how to resolve it.

### 10.2. Warn or ticket

Warn is appropriate when an issue needs fixing without exceeding current blocking thresholds—such as low-severity findings in low-exposure components or time-bound technical debt. Warnings must never be used to bypass known issues that expose secrets or tamper with trusted artifacts.

Tickets must capture severity, priority, exploitability, affected asset, evidence, owner, due date, and status. When context changes, priority must be recalculated.

### 10.3. Manual review

Manual review is appropriate when:

- Scanner confidence is low or reachability data is insufficient.
- Mitigations exist but require operational verification.
- A finding touches a critical asset without an obvious exploit path.
- Impact across multiple consumers or environments must be assessed.

Manual reviews must have an accountable person and a deadline. Never leave findings pending indefinitely while pipelines keep releasing unrestricted.

## 11. SLAs and Remediation Ordering

SLAs should bind to priority and asset type, not severity alone. Organizations must set deadlines according to operational capacity and compliance mandates. An illustrative policy example:

| Priority | Action | Illustrative target timeframe |
|---|---|---|
| P0 - Critical | Contain immediately, block affected releases, incident response | Immediately; continuous evaluation until mitigated |
| P1 - High | Assign owner, mitigation/hotfix, and verify | Within a few business days per policy |
| P2 - Medium | Schedule fix and track release | Within a sprint or defined cycle |
| P3 - Low | Log in backlog, address with routine maintenance | Per maintenance schedule |

These timeframes are examples for designing SLAs, not universal mandates. Findings with active exploits, exposed secrets, or threats to signing/deployment may require immediate action regardless of severity label. If an SLA is missed, escalate to the owner and risk approver; never extend deadlines automatically by changing labels.

## 12. Example Comparing Two Pipeline Findings

**Case A:** A high-CVSS dependency appears in a development tool and is absent from the production artifact. Builds run in ephemeral runners without secrets; the call path is excluded by build configuration; runtime inventory and package scans confirm it is not packaged. The finding still requires tracking and updates when dependencies change, but can be prioritized behind an issue exposing release credentials.

**Case B:** A medium-severity dependency is installed on a runner receiving pull request code. The package's lifecycle hook executes during installation; the runner holds a repository write token and network egress to the registry. Despite lower severity, the ability to abuse the token and modify workflows/packages gives this finding high priority. Gates can block permissions or the install step until the job no longer has secrets/write tokens and network access is restricted.

These two cases show that priority cannot be derived directly from a severity number. Execution paths and reachable assets must be evaluated.

## 13. Example Findings Involving Secrets and Permissions

A secret scanner detects a token in a configuration file. Before deciding, verify:

- Is the token active, which principal owns it, and what is its scope?
- Can the token write to repositories, registries, cloud resources, or read other secrets?
- Was the file committed, uploaded as an artifact, or written to logs/caches?
- Is the repository public or accessible to unauthorized consumers?
- Do audit logs show the token was used?

If the token is active and holds write access to a release registry, prioritize immediate containment and revocation; do not wait for a routine ticket cycle. If the detected string is an inert placeholder, confirm a false positive with evidence and document the reason. Never suppress based solely on a variable name or a comment saying "this is a test token."

## 14. False Positives, Suppressions, and Exceptions

A false positive is a finding that does not reflect a real issue in the inspected context. Suppression is the action of excluding a finding from one or more gate decisions. This is a risky privilege because it can hide genuine alerts.

A valid suppression requires:

- Finding ID and rule/scanner version.
- Specific repository, branch, package/version, file, or resource.
- Verifiable technical justification.
- Supporting evidence: code paths, configurations, tests, or confirmation of invalid token.
- Requester and approver.
- Applicable scope and expiration.
- Re-evaluation date or auto-invalidation condition.

Do not apply broad suppressions across an entire rule or organization when only one finding was verified. When package version, code path, environment, or exposure changes, re-evaluate. If mitigation relies on a WAF, network rule, or feature flag, telemetry/health checks must prove the control remains active.

Exceptions allow temporarily accepting a known risk. They require a risk owner, rationale, scope, expiration, mitigations, and approval. Exceptions do not turn findings into false positives and must never delete audit trails.

## 15. Avoiding Double Counting and Managing Findings by Origin

A single vulnerability can be reported by multiple scanners: SCA, container scanners, runtime inventory, and SBOM analyzers. Creating a separate ticket for each alert can cause duplicate effort or miss impacted artifacts.

Normalize findings by:

- CVE/CWE or rule ID.
- Package/component and version.
- Artifact digest or source revision.
- Repository, service, and environment.
- Scanner, policy version, and detection timestamp.
- Reachability and exploitability evidence.

Deduplicate findings when they share a single root cause and remediation scope, while preserving links to every impacted artifact and consumer. A vulnerable dependency across multiple images may have one root cause yet require multiple release actions. Do not merge distinct findings solely because they share a CVE if privileges, exposure, or mitigations differ.

## 16. Automatically Updating Priority When Context Changes

Priority is not a static label over a finding's lifecycle. Recalculate when:

- A CVE is added to KEV or a public exploit emerges.
- EPSS or threat intelligence changes significantly.
- A service transitions from internal to Internet-facing.
- A dependency enters a production artifact or a new code path.
- A runner is granted additional secrets, tokens, or network access.
- A registry/package namespace gains trusted consumers.
- A mitigation expires, is disabled, or loses supporting telemetry.
- An artifact is promoted to a higher-criticality environment.
- Key/signing identities or provenance policies change.

Scanners and vulnerability platforms should retain priority history, change reasons, input data, and approvers. When priority rises, reopening a gate or re-evaluating released artifacts may be required.

## 17. Reporting and Measuring Prioritization Quality

Do not measure only closed-finding counts. A good prioritization process helps teams reduce real risk and address the right issues first.

Metrics to track:

- Time from detection to triage and from triage to mitigation.
- P0/P1 findings overdue against SLA by asset/team.
- Percentage of findings with owner, evidence, and priority rationale.
- Rate of active vs. overdue suppressions/exceptions.
- Findings reopened due to exploitability or exposure changes.
- Post-review false positive rate and verification time.
- Artifacts/releases blocked due to digest, provenance, or signer mismatch.
- Percentage of dependencies with reachability evidence.
- Percentage of multi-consumer findings accurately linked.
- Incidents where affected artifacts deployed before detection.

Avoid optimizing for goals like "reduce alert count" or "close more tickets." That encourages broad suppression or priority downgrades. Reports must show remaining risk, finding age, asset scope, and evidence quality.

## 18. Checklist for Prioritizing Findings in Security Gates

- [ ] Severity is distinguished from priority with clear explanations.
- [ ] CVSS/vectors are read with assumptions; scores are not used as the sole decision factor.
- [ ] Exploitability, EPSS, KEV, and threat intelligence are factored in where relevant.
- [ ] Reachability is evaluated at both build time and runtime.
- [ ] Pipeline exposure, asset criticality, and blast radius are documented.
- [ ] Findings on runners, secret managers, signing services, and release registries receive elevated attention.
- [ ] Missing critical data never automatically lowers priority.
- [ ] Gates produce clear block/warn/manual-review decisions with accountable owners.
- [ ] SLAs and escalations tie to priority, asset, and exploit context.
- [ ] False positives/suppressions include evidence, scope, approver, and expiration.
- [ ] Exceptions include risk owner, mitigation, deadline, and audit records.
- [ ] Duplicate findings are linked without losing the list of impacted artifacts/consumers.
- [ ] Priority recalculates when threats, exposure, dependencies, or environments change.
- [ ] Dashboards show residual risk and overdue findings, not just closed counts.

## Conclusion

Prioritizing findings in CI/CD must combine severity, exploitability, reachability, exposure, asset criticality, blast radius, and mitigation reliability. CVSS, EPSS, KEV, and scanner outputs are input signals; they do not independently dictate which findings block. An issue may merit high priority if it opens a path to secrets, runners, signing identities, or release registries, even when its severity is not the highest tier. Security gates must turn evaluations into clear decisions with evidence, owners, SLAs, time-bound exceptions, and update triggers when context shifts. This enables teams to address impactful risk paths first while maintaining consistency and auditability.
