# Dependency vulnerability

## 1. Objectives and scope

A dependency vulnerability is a flaw in a software component that a system uses directly or indirectly. That component may be an application library, a pulled-in library, a build tool, a plugin, an OS package, or part of a deployment image.

In the Dependency and supply chain chapter, security requirements need to turn the goal “do not introduce dangerous libraries into the system” into measurable and verifiable controls:

- Know exactly which components are present in each build and environment.
- Detect new vulnerability intelligence within a committed timeframe.
- Determine whether a finding actually applies to the product and active context.
- Prioritize remediation by risk instead of merely counting alerts.
- Control releases, exceptions, remediation, and post-deployment verification.
- Retain evidence connecting vulnerabilities to dependencies, artifacts, requirements, and accountable owners.

A scan result with zero alerts only indicates that the tool found no known vulnerabilities within that scan's data scope and analysis capability. It does not prove the software is free of vulnerabilities.

Package names, advisories, versions, and timelines in this lesson are **illustrative data or policies**, not descriptions of an existing real-world vulnerability.

## 2. Distinguishing concepts before writing requirements

| Concept | Meaning | Impact on specification |
| --- | --- | --- |
| Direct dependency | Component declared as used by the application | Must track the version selected by the resolver, not just the string in the declaration file |
| Transitive dependency | Component pulled in through another component | Must know paths in the dependency graph and actual packaged copies |
| Vulnerability advisory | Information describing a vulnerability, affected scope, and related data | Must verify package identifier, version, source, and freshness of information |
| Finding | A match result between a product component and vulnerability information | Input for analysis; not automatically a conclusion that the product is exploitable |
| False positive | Erroneous match, e.g., matching the wrong package or version | Requires evidence correcting the match and conditions for re-evaluation |
| Not affected in evaluated context | Component matched accurately, but impact conditions are proven absent | Must record assumptions, artifact scope, and testable evidence |
| Mitigation | Reducing exploitation likelihood or impact while the component remains | Must not be equated with having fixed the dependency |
| Remediation | Removing the applicable cause of the finding, such as upgrading or removing the component | Must be verified in the actual artifact and environment |
| SBOM | Component inventory of a product at a point in time | Must bind to the exact artifact; by itself it is not a safety certificate |

Vulnerable dependencies also differ from packages injected with malware or compromised publishing accounts. Such incidents can overlap, yet scanning vulnerability databases does not fully cover all origin and supply chain integrity risks.

Therefore, vulnerability requirements must connect with package source controls, dependency change permissions, pipeline trustworthiness, and artifact verification.

## 3. Starting from components actually used

### 3.1. Declarations, resolution results, and artifact contents

A Java application might declare:

```text
orders-api
  -> com.example:reporting-starter:4.8.0
       -> org.example:expr-engine:2.3.4
```

However, actual results can change due to centralized version management, dependency constraints, variant selection, exclusions, or another library bringing in a different version.

Distinguish between:

1. Version declared in source.
2. Version selected by the resolver for a specific build configuration.
3. Component actually present inside the artifact.
4. Component actually loaded or usable in the deployment environment.

An edited build configuration file does not prove a new artifact was created. A fixed artifact also does not prove all production instances were replaced.

### 3.2. Do not overlook components packaged differently

Inventory requirements need to consider related forms:

- Transitive dependencies and multiple paths to the same component.
- Nested JARs inside an executable JAR or distribution.
- Shaded, repackaged libraries, or source code copied into the repository.
- Components provided by the application server or runtime environment.
- OS and runtime packages inside an image.
- Client-side UI libraries if the product has a frontend.
- Plugins, build tools, and test-only dependencies.

Do not assume a component is absent just because it does not appear in the direct dependency list.

A dependency not packaged into runtime may not pose the same risk as a running API, yet can still affect the CI environment. Analyze build, test, and runtime scopes separately; do not automatically exempt all test dependencies from security management.

### 3.3. Identify accurately enough

Each component should have information suited to its ecosystem:

- Package name, namespace, or coordinates.
- Resolved version and relevant variant.
- Distribution source and artifact identifier.
- Digest when determinable.
- Path in the dependency graph.
- Build, test, or runtime scope.
- Product artifacts and environments containing it.

Illustrative identifier example:

```text
pkg:maven/org.example/expr-engine@2.3.4
```

Do not compare only short names like `expr-engine`. Two packages with different namespaces or ecosystems can share the same name.

For vendor-backported patches, the upstream version alone is insufficient to conclude. Evidence proving the exact supplied package and build is needed. Conversely, do not self-label something “backported” without reliable evidence.

## 4. From advisory to impact conclusion

A reference pipeline:

```mermaid
flowchart LR
    A[Artifact and inventory] --> C[Component matching]
    B[Vulnerability intelligence] --> C
    C --> D[Evidence-backed finding]
    D --> E[Context analysis]
    E --> F[Prioritization and release decision]
    F --> G[Remediation or mitigation]
    G --> H[Artifact and deployment verification]
    H --> A
```

### 4.1. Checking match quality

Before deciding impact level, check:

- Is it the right package and ecosystem?
- Does the actual version fall within the affected range?
- Does the advisory carry platform, feature, or configuration conditions?
- Do multiple advisory identifiers describe the same vulnerability?
- Was the intelligence corrected, retracted, or supplemented?
- Did the tool fully identify the component?

Aliases of the same vulnerability should be linked to avoid creating multiple independent work items for one issue. Still, do not merge different vulnerabilities merely because they live in the same package.

Version comparison must follow ecosystem rules and advisory data. Do not compare strings lexicographically or assume every system uses the same semantic versioning rules.

### 4.2. Analysis states must have clear meaning

An internal set of states such as the following can be used:

| Illustrative state | Condition | Required evidence |
| --- | --- | --- |
| UNDER_REVIEW | Insufficient data to conclude | Open questions, owner, and analysis deadline |
| AFFECTED | Component and impact conditions apply | Version match and context analysis |
| NOT_AFFECTED | Evidence that impact conditions do not exist within defined scope | Technical rationale, assumptions, artifact, and re-evaluation triggers |
| FALSE_POSITIVE | Identification or matching error | Re-verified package, version, or mapping |
| FIXED | Remediation verified within scope to close | Replacement artifact, test results, and deployment status |

This is an illustrative state model, not a mandatory enum set of a specific exchange format.

An impact assessment document such as VEX can help communicate conclusions between parties. Verify the issuer, product scope, version, assessment time, basis for conclusion, and accepted trust level. A “not affected” statement from an external source does not automatically replace assessing the running product's context.

### 4.3. Unknowns must remain unknown

If the scanner cannot analyze a nested JAR, lacks inventory, or fails to download data, the result is missing evidence. Do not turn that situation into “no vulnerabilities found”.

Distinguish at least:

- Scan completed per committed scope.
- Scan covered only partially.
- Scan failed.
- Finding not yet finished analyzing.

Scan completeness and finding conclusion are two different types of status.

## 5. Assessing impactability and priority

### 5.1. Severity is one input

Severity scores like CVSS describe impact and exploitation characteristics under their corresponding scoring methodology. They do not directly indicate the probability that a specific deployment will be attacked.

When using scores, store the methodology version, vector, or relevant source data. Scores from different methodology versions must be interpreted in their proper context.

Prioritization decisions should consider additionally:

| Factor | Question to answer |
| --- | --- |
| Exploitability | Is there credible evidence of active exploitation or exploitation conditions? |
| Exposure | Does untrusted data reach the component? Is the route public or partner-facing? |
| Reachability | Can the relevant execution path be used under current configuration? |
| Privileges | What privileges does the component run with and what data can it access? |
| Blast radius | Could it affect one tenant, multiple tenants, or the build environment? |
| Existing controls | Which controls actually block exploitation conditions and have been tested? |
| Remediability | Is there a fix, way to remove the feature, or alternative option? |
| Certainty | Is the conclusion based on direct evidence or unverified assumptions? |

A lower-severity vulnerability may still need urgent handling if it applies directly to a sensitive access path. A high-severity finding matched to the wrong package needs its match corrected rather than forcing an upgrade of an unrelated library.

### 5.2. Reachability has limitations

Static call graph analysis can support assessment, but note:

- Reflection, dependency injection, and plugins can create non-obvious call paths.
- A feature disabled in this configuration may be enabled in another environment.
- Deserialization, class loading, or data processing can trigger behavior without easily recognizable direct calls.
- A path absent from observed traces does not prove it cannot occur.
- Results depend on exact artifact, configuration, and analysis assumptions.

Therefore, `unknown` must not automatically become `not reachable`.

If a not-affected conclusion relies on a feature being disabled, control that configuration and re-evaluate upon change. If relying solely on an endpoint being authenticated, still consider authorized users with access and account compromise scenarios.

### 5.3. Mitigations must be verifiable

Mitigation examples include disabling the relevant feature, blocking untrusted data from reaching a parser, or restricting process privileges.

A network rule or input filtering rule counts as a compensating control only within the scope it truly covers. Check alternate paths, architectural bypass possibilities, and maintenance duration.

Dependency status still needs tracking until remediated or covered by a valid risk decision. Do not change status to FIXED simply because an external filter was added.

## 6. Writing testable security requirements

| Code | Requirement | Acceptance criteria |
| --- | --- | --- |
| SEC-DEP-01 | Every released artifact must have an inventory or SBOM bound to an immutable artifact identifier | Components, versions, and scope are traceable; artifacts lacking full-scope evidence are not considered checked |
| SEC-DEP-02 | Vulnerability matching must use resolved components and artifact contents within defined scope | Detects the example's transitive dependency; does not inspect only declaration files |
| SEC-DEP-03 | Scan results must record data source, freshness, tool, and coverage scope | Stale data or incomplete analysis produces INCOMPLETE status instead of a clean result |
| SEC-DEP-04 | Findings must have package ID, advisory, artifact, dependency path, and owner | Each finding can be re-checked and routed to the right handling team |
| SEC-DEP-05 | Impact analysis must record conditions, evidence, and certainty | Does not use undetermined reachability to conclude unaffected |
| SEC-DEP-06 | Release gate must block risks exceeding policy or incomplete mandatory evidence | Blocking inputs produce rejection decisions; no fallback treating scanner errors as success |
| SEC-DEP-07 | Exceptions must have scope, authority, compensating controls, and expiration | Expired, wrong-artifact, or wrong-finding exceptions do not permit release |
| SEC-DEP-08 | Remediation must be verified on the new artifact and deployment scope | Do not close finding merely because a version change PR was merged in source |
| SEC-DEP-09 | Running products must be re-evaluated when new vulnerability intelligence arrives | New advisories matching inventory generate work and decisions within chosen deadlines |
| SEC-DEP-10 | Rollbacks must re-evaluate current vulnerability intelligence | An artifact previously permitted for release may be blocked if new risks exceed policy |
| SEC-DEP-11 | Evidence must be protected and traceable | Links build, artifact, inventory, analysis results, decisions, and actors |

Requirements need execution scopes. SEC-DEP-06 applies to release candidates; SEC-DEP-09 applies to deployed products. A new advisory does not automatically mean stopping every instance immediately, but must trigger the specified risk-handling workflow.

### Illustrative timelines

A service may adopt the following contract:

- Re-match active inventories within at most 24 hours from when an advisory appears in approved data sources.
- Data used for release decisions is no older than 24 hours per confirmed source update timestamp.
- For urgent findings, complete initial triage and apply needed mitigations within at most 4 hours from T0.
- For urgent findings, set a remediation deadline of 72 hours from T0; if uncompletable, go through exception workflow or record violation per policy.
- Urgent exceptions are valid for at most 7 days in this example and must be re-evaluated at least every 24 hours.

T0 is when the organization first receives credible evidence showing the finding applies or potentially applies to an artifact under managed scope. Do not reset T0 by recreating tickets, merging aliases, switching teams, or re-running scanners.

The 4-hour and 72-hour milestones both run from T0, not sequentially added. Real policies need to define on-call schedules, notification sources, and escalation criteria so commitments are achievable.

## 7. Designing release gates and decision data

### 7.1. Separating evidence state from decision

A useful model has three layers:

```text
scanStatus:
  COMPLETE | PARTIAL | FAILED

findingAssessment:
  UNDER_REVIEW | AFFECTED | NOT_AFFECTED | FALSE_POSITIVE | FIXED

releaseDecision:
  ALLOW | ALLOW_WITH_EXCEPTION | BLOCK | INCOMPLETE
```

For example, a COMPLETE scan can still lead to BLOCK. A risk-accepted finding does not turn into FALSE_POSITIVE; the decision can be ALLOW_WITH_EXCEPTION within an approved period.

A candidate lacking sufficient evidence must not receive ALLOW just because the finding count is 0.

### 7.2. Illustrative rules

```text
If mandatory inventory is missing, scan failed, or data is stale:
    INCOMPLETE

If an applicable or undetermined finding exists,
and credible active exploitation evidence exists:
    BLOCK, unless a valid exception per urgent policy applies

If an applicable or undetermined critical finding exists:
    BLOCK, unless a valid exception applies

If remaining findings are triaged,
with owners and deadlines meeting policy:
    ALLOW or ALLOW_WITH_EXCEPTION as applicable

If uncertainty remains that policy does not permit:
    BLOCK or INCOMPLETE depending on cause
```

These are illustrative rules for a service, not a universal ranking algorithm for every organization. Exposure risk, asset type, and mitigation conditions can create extra decision branches, but must be clearly specified to avoid arbitrary handling.

### 7.3. Binding decisions to exact inputs

Decisions need binding to:

- Candidate artifact digest.
- Inventory or SBOM version.
- Vulnerability data timestamp and identifier.
- Policy version.
- Analysis results and active exceptions.

If a rebuild produces a different artifact, changes base image, alters dependencies, or impact conditions change, relevant evidence must be re-evaluated.

A report signature can protect the report's origin and integrity under the chosen trust model. It does not by itself prove inventory completeness or correctness of vulnerability conclusions.

## 8. Example finding with sufficient context

The following data uses hypothetical advisory `ADV-DEMO-001`. Suppose the advisory describes a flaw in the expression processing feature of `org.example:expr-engine`, affecting versions from 2.0.0 up to before 2.3.7.

```json
{
  "findingId": "F-DEMO-017",
  "advisoryIds": ["ADV-DEMO-001"],
  "component": {
    "purl": "pkg:maven/org.example/expr-engine@2.3.4",
    "resolvedVersion": "2.3.4",
    "scope": "runtime",
    "dependencyPath": [
      "com.example:orders-api:1.0.0",
      "com.example:reporting-starter:4.8.0",
      "org.example:expr-engine:2.3.4"
    ]
  },
  "productArtifactDigest": "<digest-artifact-A>",
  "inventoryId": "inventory-demo-A",
  "scanStatus": "COMPLETE",
  "assessment": {
    "status": "AFFECTED",
    "reachability": "confirmed",
    "reason": "Expression processing feature accepts untrusted data"
  },
  "owner": "orders-team",
  "policyVersion": "dependency-risk-demo-v1",
  "targetFixVersionForThisAdvisory": "2.3.7"
}
```

`<digest-artifact-A>` is a placeholder that must be replaced by an actual digest identifier in deployed systems. An operational finding also needs detection timestamp, advisory source, remediation deadline, and detailed evidence links.

Do not embed customer data, tokens, or secrets used during reproduction into general reports. Sensitive evidence requires a separate store with appropriate access permissions.

### Scenario interpretation

1. The affected package is a transitive dependency, not directly declared in the application.
2. The resolved and packaged version is 2.3.4.
3. The relevant feature is enabled and has a path receiving untrusted data.
4. The finding is determined to apply to artifact A.
5. Version 2.3.7 is assumed to fix this advisory, yet compatibility and other findings must still be checked.

“Upgrade to 2.3.7” is the remediation path for the hypothetical finding, not a claim that that version has zero vulnerabilities.

## 9. Remediation options and verification

### 9.1. Options

| Option | When usable | What to verify |
| --- | --- | --- |
| Upgrade direct dependency | Component has a compatible fix | Resolver selects right version; functionality and security controls remain intact |
| Upgrade parent component | Newer starter or framework pulls in fixed dependency | Actual graph no longer contains affected version on other paths |
| Constrain transitive version | Can swap dependency separately and compatibility assessed | Constraints take real effect; does not break parent API, behavior, config, or support |
| Remove dependency or feature | No longer needed | No copies remain in artifact and no needed usage paths remain |
| Apply vendor patch | Backport evidence exists for exact package | Origin, build identifier, and patch scope |
| Temporary mitigation | Fix unavailable or transition time needed | Compensating control efficacy, residual risk, and time-boxed exception |

Do not force every transitive dependency to a latest version number while ignoring compatibility. A security patch may alter behavior or require configuration changes, needing an appropriate test plan.

Dependency locking helps control selected versions, yet does not prove those versions lack vulnerabilities. Digest checks detect content changes against trusted values, yet do not replace vulnerability analysis and supply source trustworthiness.

### 9.2. Verification across multiple boundaries

For the example above:

1. Select a compatible starter version or constrain the fixed dependency.
2. Re-resolve the graph and check all paths introducing `expr-engine`.
3. Build a new artifact and confirm actual contents.
4. Re-scan with fresh data per policy.
5. Run functional and security tests related to expression processing.
6. Deploy following approved process.
7. Confirm in-scope instances, jobs, or environments no longer run artifact A.
8. Save evidence and update finding status according to completed scope.

A meaningful regression test must prove security behavior changed at the relevant boundary, not just confirm a version string changed.

### 9.3. Closing findings with accurate scope

One can record “fixed in build B” once artifact B is verified. Close production scope only when all targets requiring replacement have been handled as required.

If an old image is still used by a scheduled job or a recovery environment, the inventory must reflect that. Updating the primary deployment does not automatically cover every place able to relaunch the old artifact.

## 10. Exceptions and risk acceptance

An exception minimally needs:

- Specific finding and component.
- Clearly identified artifact or artifact set.
- Applicable environment, feature, and duration.
- Reason remediation is not yet possible.
- Residual risk and evidence-backed mitigations.
- Remediation owner and risk-accepting authority.
- Expiration time and early re-evaluation triggers.
- Fix plan and completion verification method.

Re-evaluation triggers can include new exploitation info, exposure changes, enabling related features, changing artifacts, or compensating controls becoming ineffective.

### Suppression is not a risk decision

A suppression merely hides or changes how tool output displays. It neither creates false-positive evidence nor replaces an exception.

If suppression is needed to reduce noise, it must reference an approved conclusion, with scope and expiration. Do not use wildcards covering an entire package or all advisories when assessment basis applies to a single finding.

Expired exceptions must return to blocked or require assessment per policy. Unlimited auto-renewal defeats the purpose of deadline requirements.

### Emergency releases when tools fail

If an emergency release path is needed, pre-specify authority, alternative evidence, artifact restrictions, and deadline to complete missing checks. Do not treat a failed scanner as a clean scan result.

Emergency workflows must clearly display that the decision relies on an exception or alternative evidence. Report viewers must be able to distinguish it from a full normal check.

## 11. Post-release monitoring and rollback

A dependency might have no advisory at release time and have a vulnerability disclosed later. Therefore, re-match inventories of running products when data sources change.

The management system must answer:

- Which artifacts contain the affected component?
- Which environments, instances, jobs, or customer groups hold that artifact?
- Which versions were replaced and which still remain?
- Which exceptions currently permit continued use?
- Does new intelligence invalidate prior not-affected conclusions?

Post-release monitoring can reuse stored inventories for re-matching. When inventory data is missing or suspected inaccurate, re-inventory or scan the artifact rather than simply re-matching an incomplete list.

Rollback is a release decision carrying its own risks. An old artifact might have been approved before a new advisory emerged. Evaluate against current intelligence rather than unconditionally reusing old decisions.

During incidents, measures may include rolling back to a build still meeting policy, disabling a feature, restricting access paths, or deploying a patch. The choice must weigh both security risk and recoverability specified for the service.

## 12. Designing tests from requirements

| Scenario | Expected result | Related requirements |
| --- | --- | --- |
| Direct dependency has no findings in test data scope | Result scoped accurately, no absolute safety claim | SEC-DEP-03 |
| Transitive dependency falls in affected range | Generates finding with accurate dependency path | SEC-DEP-02, SEC-DEP-04 |
| Declaration file and resolved version differ | Evaluates resolved version and actual artifact | SEC-DEP-02 |
| Two packages share short name across namespaces | Does not cross-match advisories | SEC-DEP-04, SEC-DEP-05 |
| Two advisory IDs are aliases of the same vulnerability | Linked properly, avoiding duplicated work | SEC-DEP-04 |
| Two copies of library exist in artifact | Identifies the copy still affected | SEC-DEP-01, SEC-DEP-02 |
| Scanner fails to read a JAR within mandatory scope | PARTIAL or INCOMPLETE, no ALLOW based on 0 findings | SEC-DEP-03, SEC-DEP-06 |
| Advisory data exceeds allowed age | Does not decide as if data were fresh | SEC-DEP-03, SEC-DEP-06 |
| Reachability undetermined | Retains uncertain status and applies corresponding policy | SEC-DEP-05 |
| NOT_AFFECTED evidence applies only to artifact A | Not auto-applied to artifact B or other configs | SEC-DEP-05, SEC-DEP-07 |
| Build-only dependency | Evaluates CI risk, not treated as unmanaged | SEC-DEP-01 |
| Expired or wrong-digest exception | Does not bypass release gate | SEC-DEP-07 |
| Suppression configuration broader than approved conclusion | Detects and rejects invalid suppression | SEC-DEP-07 |
| PR merged but artifact still contains old version | Finding not considered remediated in artifact | SEC-DEP-08 |
| New artifact clean of findings while a job still runs old build | Affected deployment scope not yet closed | SEC-DEP-08, SEC-DEP-09 |
| New advisory appears post-release | Triggers re-evaluation and work items within deadline | SEC-DEP-09 |
| Rollback to artifact with new risk exceeding policy | Blocks or requires valid exception | SEC-DEP-10 |
| Report contains sensitive test contents | Stores evidence only in appropriate scope and permissions | SEC-DEP-11 |

### Given/When/Then example for release gate

```text
Given:
  Artifact A contains org.example:expr-engine:2.3.4.
  Hypothetical advisory ADV-DEMO-001 applies to this version.
  The finding falls under the policy's blocking category.
  No valid exception exists.

When:
  The pipeline requests to release artifact A.

Then:
  The decision is BLOCK.
  Artifact A is not deployed through that release gate.
  Result records exact digest, advisory, package, and policy version.
  Renaming tickets or re-running the same scan does not erase the finding.
```

Another test must induce scanner failure or stale data and confirm an INCOMPLETE result. The two cases “risk blocked” and “insufficient evidence” must be distinguished in reports, even though both can prevent release.

## 13. Linking risks, architecture, and evidence

| Risk | Requirements | Enforcement point | Evidence |
| --- | --- | --- | --- |
| R-DEP-01: missing vulnerable transitive library | SEC-DEP-01, SEC-DEP-02 | Resolver, artifact inventory, and matcher | Inventory and test with affected transitive dependency |
| R-DEP-02: releasing when scanner fails | SEC-DEP-03, SEC-DEP-06 | Release gate | Scanner failure test and INCOMPLETE decision |
| R-DEP-03: falsely assessed as unaffected | SEC-DEP-05 | Triage process and evidence management | Conclusion with scope, assumptions, and re-evaluation triggers |
| R-DEP-04: exceptions lasting indefinitely | SEC-DEP-07 | Exception store and release-time verification | Expiration, wrong-artifact, and renewal control tests |
| R-DEP-05: source fixed while production retains old build | SEC-DEP-08, SEC-DEP-09 | Artifact verification and deployment inventory | Digest reconciliation across remediation scope |
| R-DEP-06: recovering with artifact no longer meeting policy | SEC-DEP-10 | Rollback workflow | Re-evaluation with current advisory intelligence |

Design must clearly assign platform teams to own tools and data, product teams to own usage context and remediation, and authorized personnel to own risk decisions. Authority to approve exceptions should not be inferred merely from permissions to edit build files.

When changing scanning tools, advisory sources, packaging methods, or framework versions, review coverage and result interpretation. A benchmark test suite against known synthetic data helps detect when a pipeline suddenly drops scope unnoticed.

## 14. Common mistakes and how to complete specifications

| Mistake | Way to improve |
| --- | --- |
| Checking only directly declared dependencies | Inventory resolved builds, transitive dependencies, and artifact contents |
| Using CVE count as the sole metric | Evaluate impact, exposure, exploitability, and residual risk |
| Treating no call in traces as impossible to be affected | Record analysis limitations and preserve unknown when evidence lacks |
| Turning failed scans into zero findings | Separate scan state, finding conclusion, and release decision |
| Adding suppressions to pass gates without records | Bind suppressions to time-boxed conclusions or exceptions |
| Updating only version numbers in source | Verify graph, artifact, behavior, and deployment |
| Using newer version and calling it vulnerability-free | Re-evaluate findings and available data on the new artifact |
| Assuming an SBOM or signature certifies zero vulnerabilities | Separately verify completeness, origin, and vulnerability intelligence |
| Resetting remediation deadlines on ticket changes | Keep T0 per rules, store history and change reasons |
| Reusing old safety decisions on rollback | Evaluate against current advisories, policies, and context |

A complete specification helps developers know which component to change, testers know which conditions must block, and operators know which artifacts remain affected. When findings are bound to exact components, contexts, deadlines, and evidence, dependency vulnerability management becomes a verifiable part of the secure development lifecycle.
