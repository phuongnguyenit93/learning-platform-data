# Malicious package defense

## 1. Objectives and scope

Malicious package defense is a set of controls aimed at preventing packages with malicious behavior from entering, executing, or persisting in the software supply chain. Packages can be libraries, plugins, build tools, annotation processors, OS packages, or components fetched outside ordinary dependency management flows.

In security requirement specifications, the goal “do not use malicious packages” must turn into verifiable conditions:

- From which sources must packages be fetched and by which attributes are they identified?
- When are packages quarantined, and who may analyze and approve them?
- Which execution, network access, and secret-reading behaviors are permitted?
- Which mechanisms prevent unapproved contents from running in CI or applications?
- If a previously approved package is found malicious, how fast do systems block and investigate?
- What evidence connects control decisions to exact digests, builds, and deployment environments?

This lesson uses an order-processing service as an example. Package names, registries, digests, and timelines are illustrative data or policies, not descriptions of a real incident.

## 2. Distinguishing malicious packages from related issues

| Concept | Meaning | Impact on requirements |
| --- | --- | --- |
| Vulnerable dependency | Contains exploitable weaknesses even without malicious author intent | Track advisories, applicability conditions, and remediation options |
| Malicious package | Contains or distributes unauthorized behavior, e.g., stealing credentials or altering artifacts | Control sources, contents, behaviors, execution rights, and incident response |
| Suspicious package | Exhibits indicators needing analysis yet lacks conclusive evidence | Quarantine or require review, preserving clear certainty levels |
| Substituted artifact | Received contents differ from permitted contents | Reject via digest bindings and trusted sources |
| Hijacked legitimate package | Attackers abuse an originally legitimate distribution channel | Evaluate per version and change, never unconditionally trust by package name |
| Benign yet out-of-policy behavior | E.g., a tool sending telemetry disallowed by the organization | Reject or reconfigure per policy even without concluding malicious intent |

Vulnerability scanners may lack advisories for brand-new malicious packages. Valid signatures can belong to compromised publishing accounts. Packages fetched over HTTPS can still harbor harmful code.

Origin, integrity, vulnerability, and behavioral controls must complement one another. Never use passing outcomes at one layer as evidence replacing all other layers.

When data is insufficient, record “suspicious” or “inconclusive”. Indicators like obfuscated code, binaries, or network fetches require contextual analysis; by themselves they do not prove malicious intent.

## 3. Threat model by package entry paths

| Attack or error path | Illustrative example | Requirement to derive |
| --- | --- | --- |
| Typosquatting | Developer mistypes a name resembling intended package | Verify exact coordinates, namespaces, sources, and dependency addition workflows |
| Dependency confusion | Internal-named package resolves from public registry | Bind namespaces to authoritative sources; no out-of-policy fallbacks |
| Maintainer account takeover | New version of familiar package holds unusual behavior | Evaluate changes per version and digest |
| Code injected via transitive dependency | Parent library introduces a never-approved package | Apply checks to resolved graphs and actual contents |
| Code executing during builds | Plugin or annotation processor executes with runner rights | Restrict build privileges, secrets, and execution scope |
| Swapping content under same version | Same package coordinates yet returning different bytes | Match digests against approved versions; treat conflicts as investigative events |
| Fetching tools outside dependency manager | Build pulls scripts or binaries directly over network | Bring those inputs under source and execution privilege controls |
| Abusing caches or mirrors | Unapproved contents appear in shared caches | Separate quarantine/approval states and verify upon use |

In Java ecosystems, behavior can execute when plugins or annotation processors run, when classes initialize, or when library features are invoked. Thus, controlling only one type of install script fails to cover all execution paths.

Consider at least two assets:

1. **Build environment:** can reach source code, registry tokens, artifact publishing rights, or internal connections.
2. **Runtime environment:** can reach customer data, service credentials, and business systems.

Test-only dependencies can still pose severe CI risks. Absence from production artifacts does not remove the need for build-scope governance.

## 4. Binding package sources and identities

### 4.1. Identifying packages by multiple attributes

An approval unit should carry appropriate attributes:

- Ecosystem and full package coordinates.
- Namespace or group.
- Resolved version.
- Authoritative provisioning source.
- Content digest.
- Publishing identity or provenance evidence if available.
- Usage scope: build, test, runtime, and related products.

Illustrative example:

```text
Ecosystem: Maven
Coordinates: com.example.internal:accounting-helper:5.1.0
Authority: designated internal registry
Content: approved digest for exact package
Usage: build helper tool for orders
```

Do not check only short names like `accounting-helper`. Name normalization rules must obey ecosystem semantics; never rewrite names in ways that merge two distinct identifiers.

### 4.2. Preventing dependency confusion

For internal namespaces, specifications must require:

- Resolving strictly from designated authoritative sources.
- Returning clear errors when that source lacks the package.
- Never auto-selecting public packages sharing names or having higher version numbers.
- Never auto-switching to other registries when internal sources fail.
- Applying identical bindings to transitive dependencies, plugins, and in-scope tools.

“Prefer internal registry” leaves fallback behavior open. Requirements must lock down single sources or permitted source sets per namespace and handling when resolution fails.

In the example above, public registries holding identical coordinates with higher versions create zero rights to use that content.

### 4.3. Protecting contents and credentials

Digests must be verified against approved values from trusted sources. Checksums fetched from the same compromised source provide no independent validity confirmation.

Registry tokens must be scoped by privilege and target use. Never forward credentials to different hosts merely because package download responses redirect.

Lockfiles support controlling selected versions; content-binding guarantees depend on tool data and verification mechanics. Specify clearly which parts were checked rather than assuming all lockfiles yield identical assurances.

Signatures and provenance help check publishers or artifact build processes under chosen trust models. Packages still need content and behavioral evaluation within their risk scopes.

## 5. Designing intake gates and quarantine

A reference workflow:

```mermaid
flowchart LR
    A[Propose new package or version] --> B[Verify source and identifiers]
    B --> C[Quarantine store]
    C --> D[Static and change analysis]
    D --> E[Dynamic analysis in sandbox if needed]
    E --> F[Assess and decide]
    F -->|Approved by digest| G[Permitted package store]
    F -->|Insufficient evidence| C
    F -->|Rejected| H[Block and handle]
    G --> I[Privilege-bounded resolve and build]
    I --> J[Artifact and runtime controls]
```

### 5.1. Isolation prior to running candidate code

New packages must be fetched by mechanisms that do not auto-execute candidate content on runners holding release privileges or secrets.

Never assume a “resolve-only dependencies” command is always safe if it evaluates project scripts or loads candidate-controlled extensions. Intake architectures must clearly define which components can execute code and under what privileges.

Dynamic analysis steps, if needed, must run strictly inside designated sandboxes lacking production secrets and lacking release-artifact publishing rights.

### 5.2. Mirrors need trust states

A proxy registry auto-fetching everything upstream helps caching and availability. To function as a security gate, add states and policies:

- New contents enter quarantine zones.
- Only digest-approved contents promote to active usage zones.
- Ordinary builders cannot pull directly from quarantine zones.
- Revoked contents must be blocked across caches and alternate download paths.
- Decision histories and related contents retained per policy.

A successful download from a mirror does not prove contents were reviewed.

### 5.3. Approval units must be narrow enough

Never approve entire namespaces merely because one version passed checks.

Decisions should bind to coordinates, versions, digests, sources, product scopes, and usage conditions. If packages need script execution or network access, those permissions also need concrete scopes.

Changing transitive dependencies, access rights, or build behaviors can invalidate prior decisions. An approved parent library grants no automatic permissions to new packages its later versions pull in.

## 6. Risk-based package analysis

### 6.1. Metadata and change analysis

Inspect:

- Changes in maintainers, publishers, or distribution sources.
- Coordinates, declared repositories, and relation to expected projects.
- New dependencies, new scripts, new plugins, and new binaries.
- Content diffs against previously approved versions.
- Changes in permissions or network targets requested by packages.
- Consistency across source code, artifacts, and provenance if available.

Download counts, package age, or familiar repository UIs are merely supporting context. They are insufficient to approve specific contents.

A new maintainer can represent a legitimate handoff. Requirements must define that as a review trigger rather than auto-concluding packages are malicious.

### 6.2. Static analysis

Depending on package type, checks can look for indicators:

- Reading files or environment variables beyond expected functions.
- Connecting to unexplained targets.
- Spawning processes, fetching, and executing extra contents.
- Modifying build configs, artifacts, or repositories.
- Obfuscating execution logic or varying behavior by environment.

These indicators must be weighed against legitimate functions. Build tools may need process spawning; network libraries may need connections. Verify whether scope and intent match contracts.

Extraction and analysis tools are also part of the attack surface. Bound sizes, file counts, nesting depths, and resource use; stop paths or links inside archives from escaping analysis zones.

### 6.3. Dynamic analysis in sandboxes

If running packages to observe behavior, sandboxes must:

- Contain zero live tokens, private keys, or customer data.
- Hold temporary filesystems and workspaces with bounded privileges and resources.
- Have zero access to hosts, admin sockets, or runner control planes.
- Restrict egress per policy, including DNS and related network routes.
- Record processes, files, connections, and behaviors needing inspection.
- Have zero rights to promote packages or sign release artifacts.

Hypothetical canaries holding no real rights can test read or exfiltration attempts. All test target destinations must be controlled; never use real secrets as bait.

One run showing zero malicious behavior does not prove packages are always benign. Behavior can trigger based on time, data, platforms, or other conditions. Reports must state environments, scenarios, and observation limits.

### 6.4. Conclusion states

Distinguish:

| Analysis conclusion | Meaning |
| --- | --- |
| Evidence of malicious behavior | Sufficient basis to block and trigger scoped response |
| Suspicious, requires review | Indicators present yet inconclusive |
| No indicators detected in check scope | Checks completed within scope, limitations remain |
| Incomplete analysis | Tool failures, missing data, or uncovered requirements |

A report showing zero findings within check scope must never become a claim of “incapable of harm”.

## 7. Privilege restrictions in build and runtime

### 7.1. Build privileges

Approved packages still need appropriate execution privileges:

- Runners hold no broader rights than tasks require.
- Secrets provisioned only to needed steps within needed scopes.
- Build code from untrusted sources reaches no release privileges.
- Artifact creation and signature issuance steps hold clear privilege boundaries.
- Build network access restricted and observed per policy.
- Shared caches never become paths injecting unapproved content into builds.

If a script must run, bind that permission to specific package and digest, purpose, product, and environment. Broad name-based whitelists or generic paths can grant privileges to unevaluated contents.

Disabling install scripts closes one execution path where ecosystems support it. Plugins, compiler extensions, or code invoked during builds still require control.

### 7.2. Runtime privileges

Dependency code running in-process typically shares application privileges. If apps can read a secret, in-process dependencies sit within reach of that secret.

Requirements may include:

- Restricting filesystem permissions and service accounts.
- Restricting network connections to needed targets.
- Limiting data reads and credential usage by function.
- Isolating high-risk processing into separate processes or services with narrower privileges.
- Observing behaviors diverging from workload contracts.

Egress allowlists narrow outbound transmission paths. Still evaluate risks of misusing permitted targets or abusing the application's own business privileges.

### 7.3. Do not break trust boundaries via side channels

Paths fetching tools, plugins, or scripts outside dependency managers face equivalent requirements. If builds fetch only approved packages yet freely pull arbitrary binaries from networks and run them, package gates fail to cover all execution inputs.

Inventory base images, packaging tools, and resources capable of generating or editing code. Concrete scope depends on architecture, yet uncovered parts must be documented.

## 8. Illustrative policy model

The YAML snippet below is a custom requirements model, not drop-in config for any specific package manager or registry.

```yaml
policyId: orders-package-defense-v1

sourcePolicy:
  internalNamespace: com.example.internal
  authoritativeRegistry: https://packages.internal.example/maven
  allowPublicFallbackForInternalNamespace: false

admission:
  requireResolvedIdentity: true
  requireApprovedDigest: true
  requireTransitiveCoverage: true
  requireBuildToolCoverage: true
  unknownPackageAction: quarantine
  incompleteAnalysisAction: block

newContent:
  observationDelayHours: 48
  delayClock: controlled-first-observation
  automaticApprovalAfterDelay: false
  reReviewOn:
    - content-change
    - publisher-change
    - execution-hook-change
    - new-transitive-package

execution:
  candidateAnalysis:
    requireIsolatedSandbox: true
    allowProductionSecrets: false
    allowHostControlInterface: false
  regularBuild:
    allowUnapprovedPackageExecution: false
    requireScopedExecutionPermissions: true

revocation:
  applyToNewBuildsWithinMinutes: 15
  includeCachesAndMirrors: true

exceptions:
  maximumDelayExceptionHours: 24
  requireExactDigest: true
  requireOwnerAndApprover: true
```

The 48-hour wait window is only an illustrative risk-reduction layer. It gives time for new signals to emerge, yet does not guarantee catching malicious packages.

Wait timers in the example start when controlled intake gates first observe content, rather than unconditionally trusting candidate-declared timestamps. Completing wait windows still requires meeting other approval conditions.

Wait-window exceptions do not automatically waive source, digest, or execution-isolation requirements. Enforcement of each field needs verification via real platform mechanisms.

## 9. Writing testable security requirements

| Code | Requirement | Acceptance criteria |
| --- | --- | --- |
| SEC-MPK-01 | Packages must be identified by coordinates, source, resolved version, and digest per policy scope | Never accept solely on name or version; content changes under identical versions caught |
| SEC-MPK-02 | Internal namespaces resolve strictly from authoritative sources | Public packages sharing names rejected; internal source errors cause zero fallbacks |
| SEC-MPK-03 | Unapproved contents must be quarantined prior to running on normal build environments | New packages never run with release-runner privileges or secret access |
| SEC-MPK-04 | Analysis must cover in-scope direct, transitive, and build inputs | New transitive packages and plugins all pass matching decisions |
| SEC-MPK-05 | Analysis results must log scope, evidence, and certainty levels | Tool errors or missing data never display as benign outcomes |
| SEC-MPK-06 | Approval decisions must bind to exact digests and usage conditions | Decisions for package A permit neither content B nor out-of-scope execution rights |
| SEC-MPK-07 | Candidate code runs dynamic analysis solely inside specified sandboxes | Zero production secrets, host control interfaces, or out-of-policy connections |
| SEC-MPK-08 | Builds and runtimes enforce least privilege per workload contracts | Tests prove accesses beyond granted privileges are denied |
| SEC-MPK-09 | Revoked contents block new builds across all control points within deadlines | Caches, mirrors, and active resolution paths cease serving that content |
| SEC-MPK-10 | Exceptions must carry authority, scope, alternative evidence, and validity deadlines | Wrong-digest, expired, or out-of-environment exceptions fail to apply |
| SEC-MPK-11 | Package incidents must trace to artifacts and using environments | Inventories locate potentially impacted builds, workloads, and privileges |
| SEC-MPK-12 | Logs, reports, and testing must leak zero secrets | Use strictly zero-privilege canaries; outputs contain zero live tokens or keys |

### Illustrative timelines and scopes

The service selects the following targets:

- 100% of new packages or new contents in build scope require decisions prior to use on normal runners.
- Upon confirmed credible revocation events, block new builds using affected digests within at most 15 minutes.
- For alerts suspecting package execution and credential access, begin triage within at most 30 minutes of alert intake.
- Produce initial lists of potentially affected artifacts and environments within at most 4 hours of incident confirmation.
- Exceptions solely for intake wait windows last at most 24 hours in this example.

These milestones need concrete time sources, on-call schedules, and measurement methods. “Begin triage” does not equate to completed remediation; “initial lists” must not close investigations while coverage gaps persist.

Deadlines for blocking new builds and handling running workloads require separate specifications. Running states may demand isolation, credential rotation, or recovery commensurate with impact.

## 10. Approval decisions and evidence

### 10.1. Separating content state from usage decision

An illustrative model:

```text
contentState:
  RECEIVED | QUARANTINED | APPROVED | REJECTED | REVOKED

analysisResult:
  MALICIOUS_EVIDENCE | SUSPICIOUS | NO_INDICATOR_IN_SCOPE | INCOMPLETE

usageDecision:
  ALLOW_SCOPED | BLOCK | INCOMPLETE | ALLOW_WITH_EXCEPTION
```

Packages yielding `NO_INDICATOR_IN_SCOPE` must still satisfy source, digest, and usage-privilege checks before receiving `ALLOW_SCOPED`.

Previously APPROVED packages can transition to REVOKED upon new evidence. Old decisions must re-evaluate against current states.

### 10.2. Illustrative approval record

```json
{
  "decisionId": "MPK-DEMO-013",
  "component": {
    "ecosystem": "maven",
    "coordinates": "com.example.internal:accounting-helper:5.1.0",
    "source": "https://packages.internal.example/maven",
    "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  },
  "scope": {
    "product": "orders",
    "usage": "build",
    "executionProfile": "restricted-build-helper"
  },
  "analysis": {
    "result": "NO_INDICATOR_IN_SCOPE",
    "evidenceId": "analysis-demo-013",
    "limitationsRecorded": true
  },
  "decision": "ALLOW_SCOPED",
  "policyVersion": "orders-package-defense-v1",
  "owner": "orders-team",
  "approver": "package-review-role"
}
```

Repeated digests are hypothetical data. Operational records also need timestamps, expiration or re-evaluation conditions, and links to stored actual contents.

The `approver` field in JSON does not self-prove authority. Systems must protect approver identities, change histories, and decision-creation paths.

### 10.3. Ensuring verification of exact contents used

Once packages are approved, builders must retrieve exact contents by digest. Never check one set of contents then re-download by mutable coordinates skipping verification.

If different digests appear under the same version, halt and investigate per policy. Never edit expected checksums to keep building without re-evaluating contents.

Caches assist performance only while preserving digest bindings and revocation states. Stale caches must never grant usage rights to blocked packages.

## 11. Exceptions and handling verification system failures

Exceptions minimally need to specify:

- Which conditions are waived and which remain mandatory.
- Package, source, version, and digest.
- Product, environment, purpose, and execution privileges.
- Rationale, alternative evidence, and residual risk.
- Accountable owner and approving authority.
- Expiration timestamp and early termination conditions.

In the illustrative policy, never use wait-window exceptions to legitimize digest mismatches, unpermitted sources, or confirmed evidence of malicious behavior.

When scanners, approval stores, or reputation services go down, return missing-evidence status for unapproved candidates. Never turn connection errors into “no indicators”.

Previously approved contents may continue serving from caches if policies permit, decision data stays valid, and revocation-freshness requirements hold. When unable to prove those conditions, never infer permission to continue.

Emergency release paths, if present, need pre-specified processes with alternative evidence and proper authority. Viewers must see decisions rest on exceptions rather than thinking all standard checks completed.

## 12. Responding when suspect packages were already used

### 12.1. Distinguishing fetch, build, and execution

Impact depends on how far packages progressed:

| Observed state | Investigation questions |
| --- | --- |
| Only in quarantine | Did analysis tools execute contents or get impacted? |
| Resolved or cached | Did hooks, plugins, or other steps execute code? |
| Executed in CI | Which credentials, source edits, or artifact outputs could processes access? |
| Embedded in artifacts | Can all copies, images, and deploy paths be traced? |
| Running in production | Which data, privileges, or connected systems could be reached? |

Do not conclude all secrets leaked merely because a package downloaded. Equally do not conclude zero impact without checking build execution paths.

### 12.2. Pre-designed actions

A playbook may include:

1. Block new intake and usage by confirmed digest, source, and scope.
2. Constrain affected jobs or workloads commensurate with risk.
3. Preserve needed evidence in appropriately access-controlled stores.
4. Identify potentially exposed privileges and credentials.
5. Revoke and rotate credentials or access sessions per investigation findings.
6. Assess artifacts produced during suspected compromise windows.
7. Rebuild from verified inputs in trusted environments.
8. Confirm deployments, caches, and jobs do not revert to blocked contents.

Never simply remove dependencies and call environments clean. If packages held rights to alter artifacts or read credentials, response scopes encompass those assets too.

### 12.3. Caches, copies, and rollbacks

Account for mirrors, runner caches, vendored libraries, shaded JARs, old images, and recovery environments.

Rollbacks must evaluate against current intelligence. Previously working old artifacts can still contain revoked packages. Recovery workflows must pick contents still meeting policies and re-verify deployment scopes.

Do not destroy evidence by wiping all copies before retaining material needed for investigations per playbooks. Suspected malicious contents must be stored and accessed under controlled scope.

## 13. Requirement test matrix

Tests use simulated packages and benign indicators in controlled environments without introducing real malware into pipelines.

| Scenario | Expected result | Related requirements |
| --- | --- | --- |
| Internal package absent from authoritative source yet present on public registry | Resolution fails, zero fallback | SEC-MPK-02 |
| Package with name resembling intended dependency | Does not auto-inherit approvals | SEC-MPK-01, SEC-MPK-06 |
| Identical coordinates and version yet altered digest | Blocked and requires re-evaluation | SEC-MPK-01, SEC-MPK-06 |
| New package pulls unapproved transitive dependencies | New contents traverse intake gate | SEC-MPK-04 |
| Build fetches tools outside dependency manager | Equivalent source and privilege controls applied | SEC-MPK-04, SEC-MPK-08 |
| Candidate package requests running pre-review hooks | Never runs on normal runners or accesses secrets | SEC-MPK-03 |
| Dynamic analysis probes zero-privilege canary | Observed and evaluated per sandbox contract | SEC-MPK-07, SEC-MPK-12 |
| Sandbox probes host control interface | Denied | SEC-MPK-07 |
| Sandbox probes connections outside egress policy, including DNS routes | Restricted with matching observation evidence | SEC-MPK-07 |
| Scanner fails or cannot extract in-scope content | INCOMPLETE, never treated as benign | SEC-MPK-05 |
| Content holds valid minification or binaries | Contextual analysis applied, never auto-concluded malicious | SEC-MPK-05 |
| Package clears wait window yet lacks full review | Never auto-APPROVED | SEC-MPK-05, SEC-MPK-06 |
| Decision for build usage applied to grant out-of-scope runtime rights | Rejected or requires fresh decision | SEC-MPK-06 |
| Revoked package remains in cache | New builds blocked within deadline | SEC-MPK-09 |
| Expired, wrong-digest, or wrong-environment exception | Usage disallowed | SEC-MPK-10 |
| Simulated package ran inside a CI job | Potentially affected jobs, artifacts, and privileges identified | SEC-MPK-11 |
| Rollback to image holding blocked digest | Fails current policy | SEC-MPK-09, SEC-MPK-11 |
| Analysis report contains canary data and sensitive metadata | Exports strictly permitted parts, uses zero live credentials | SEC-MPK-12 |

### Given/When/Then example for dependency confusion

```text
Given:
  Namespace com.example.internal resolves strictly from internal registry.
  A public package shares identical coordinates with a higher version number.
  Internal registry lacks the requested version.

When:
  Build resolves dependencies for that namespace.

Then:
  Build does not select the public package.
  Outcome clearly logs source error or no permitted version.
  Zero code from the public package executes during builds.
  Zero internal credentials are sent to the public registry.
```

Tests must observe actual download sources and execution paths rather than merely checking repository ordering inside a config file.

A revocation test should pre-seed content into caches before emitting block events. That verifies caches do not defeat deadline requirements.

## 14. Traceability to architecture and development lifecycle

| Risk | Requirements | Enforcement points | Evidence |
| --- | --- | --- | --- |
| R-MPK-01: pulling wrong package outside authoritative source | SEC-MPK-01, SEC-MPK-02 | Resolver policy and intake gate | Namespace, source, and digest tests |
| R-MPK-02: executing unapproved content in CI | SEC-MPK-03, SEC-MPK-07 | Quarantine zones, sandboxes, and runner rights | Hook, secret-access, and host-privilege tests |
| R-MPK-03: omitting transitive packages or externally fetched tools | SEC-MPK-04 | Build-input inventory and egress controls | New-graph and tool-fetch path tests |
| R-MPK-04: approving by name then using different content | SEC-MPK-06 | Decision store and verification upon use | Swapped-digest and out-of-scope tests |
| R-MPK-05: continuing to use package post-revocation | SEC-MPK-09 | Registries, caches, and build gates | Deadline tests across all usage paths |
| R-MPK-06: unable to determine impact once executed | SEC-MPK-11 | Artifact inventory, build and runtime audits | Privilege and environment tracing drills |

During design, teams define assets, authoritative sources, execution paths, and privileges needing protection. During implementation, build intake gates, manage digest-based approvals, and constrain runners. Before release, test wrong-source, altered-content, missing-evidence, and revocation branches. In operations, maintain inventories and playbooks to respond when new intelligence arrives.

Control effectiveness should be judged by input coverage, accurate blocking of target contents, and response times—while monitoring false positives so processes are not bypassed. Scanned package counts alone do not reveal whether all execution paths lie under control.

A clear malicious package defense specification lets implementers know which packages may be fetched and run, testers know which conditions must block, and operators know where to trace and revoke. When requirements connect to threat models, digests, execution rights, and evidence, supply chain protection becomes a testable component of security design.
