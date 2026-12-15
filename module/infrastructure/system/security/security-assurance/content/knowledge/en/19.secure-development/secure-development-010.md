# SDLC evidence: proving software is developed and released securely

## 1. Why does the SDLC need evidence?

A development team declares: “We always run code reviews, security scans, and tests before releasing.” When an assessor asks whether the currently running release was reviewed, they find only a green dashboard screenshot of a dev branch from last month. The screenshot fails to show which commit was checked, which tool configuration ran, whether any alerts were suppressed, and whether the deployed build is actually the one tested.

This gap highlights the difference between **performing security activities** and **proving those activities occurred and were effective for the protected target**.

**SDLC evidence (Software Development Life Cycle evidence)** is the collection of traceable records, verification outputs, decisions, configurations, and artifacts across the software development lifecycle. It enables accountable parties to answer questions such as:

- Which security requirements does the system have, and which risks do they derive from?
- How were the architecture and major changes evaluated?
- On which exact version was source code reviewed and tested?
- Within what scope were dependencies, secrets, configurations, and build pipelines inspected?
- Which findings remain open? Who decided on remediation or risk acceptance?
- Was the deployed artifact genuinely produced from verified code, tools, and processes?
- When the system changes or new vulnerabilities emerge, do assurance conclusions still hold?

Within the **Secure development** chapter of the **SECURITY_SECURITY_ASSURANCE** module, SDLC evidence connects secure development to **security assurance**: justified evaluation that the system satisfies security objectives, from risk analysis, requirements, and controls to testing, audits, finding resolution, and continuous monitoring across development and operations.

### Learning objectives

After this lesson, you can:

1. Distinguish SDLC activities, artifacts, evidence, assurance claims, and risk acceptance decisions.
2. Build a traceability matrix from risks and requirements to controls, tests, and evidence.
3. Select appropriate evidence across requirements, design, coding, CI/CD, release, and operations phases.
4. Evaluate evidence quality by provenance, integrity, coverage, freshness, and repeatability.
5. Design a release evidence package for a multi-tenant Java/Spring Boot system.
6. Handle missing, mis-scoped, stale, or contradictory evidence.

## 2. Foundational concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **SDLC** | Lifecycle from requirements, design, development, testing, and release to operations and change | API service release workflow |
| **Security objective** | Security outcome to achieve | Prevent tenant A users from viewing tenant B data |
| **Security requirement** | Concrete, verifiable security condition | API must enforce both object-level and tenant authorization |
| **Security control** | Safeguard designed to prevent, detect, or treat risk | Service-layer authorization, negative integration tests |
| **Assurance claim** | Assertion to substantiate within a defined scope | Every result-reading endpoint in release R enforces tenant checks |
| **Evidence** | Provenance- and scope-bound information supporting or refuting a claim | Test reports, code reviews, policies/configs, audit logs |
| **Finding** | Deviation or weakness discovered during verification | Export API omits tenant filtering |
| **Residual risk** | Risk remaining after accounting for control effectiveness | Possibility of an uncovered new endpoint |
| **Release evidence package** | Aggregated links and metadata for evidence tied to a release | Commit, build, SBOM, tests, scans, approvals, risk decisions |
| **Provenance** | Origin and construction metadata of an artifact | Repo, commit, workflow, builder, timestamp, artifact digest |

**Evidence does not have to be a static file attachment.** An immutable link to CI results, an audit-trailed approval record, or a reference to an artifact in an access-controlled store all qualify as evidence, provided assessors can retrieve and verify relevance.

**Having evidence does not guarantee absolute security.** Evidence always carries bounded scope, timing, and reliability. A passing test proves behavior under tested conditions; it does not implicitly guarantee unverified business flows behave identically.

### Distinguishing activity, artifact, and evidence

| Activity | Generated artifact | When does an artifact become useful evidence? |
| --- | --- | --- |
| Threat modeling | Data flow diagrams, threat lists | Carries scope/version, risk owners, decisions, and requirement mappings |
| Code review | Pull requests, comments, approvals | Bound to exact diff, reviewers, review criteria, timestamps, and outcomes |
| Static analysis | SAST reports | Bound to commit, tool version, ruleset, findings, triage, and scan limits |
| Integration testing | Test results, logs | Records expected/actual, test data/configs, and tested build |
| Build release | Binaries/container images | Carries digest, source origin, toolchain, and pipeline traceability |
| Risk acceptance | Decision records | Specifies scope, finding, risk owner, approval authority, conditions, and expiry |

A “completed” checklist is merely a process statement. Evidence must show **what target was examined, how, what resulted, and within what scope the conclusion holds**.

## 3. Traceability chain as the foundation of security assurance

SDLC evidence should follow the chain:

**Risk scenario → Security objective → Requirement → Control → Claim → Verification activity → Evidence → Finding/decision → Monitoring.**

```mermaid
flowchart TD
    A["Risk: cross-tenant grade disclosure"] --> B["Objective: isolate data across tenants"]
    B --> C["Requirement: verify object and tenant permissions"]
    C --> D["Control: backend policy and tenant-scoped queries"]
    D --> E["Claim: APIs in release R return no unauthorized data"]
    E --> F["Verify: review + negative tests + config checks"]
    F --> G["Evidence: PR, test report, build, deployment"]
    G --> H{"Criteria met?"}
    H -->|Yes| I["Record residual risk and release decision"]
    H -->|No| J["Finding, owner, remediation, retest"]
    J --> F
    I --> K["Monitor and reassess on change"]
    K --> A
```

Every link needs a stable identifier or reference. A SAST report untethered from any requirement or claim cannot tell you whether the system meets critical security objectives.

### Example traceability matrix

| ID | Risk/requirement | Control and claim | Expected evidence | Pass criteria |
| --- | --- | --- | --- | --- |
| R-01 / REQ-01 | No cross-tenant learning data exposure | Tenant checks in service/queries; CLM-01 | Access matrix, PR reviews, negative tests, prod config | Every in-scope read path rejects wrong-tenant access |
| R-02 / REQ-02 | No credentials leaked in repo/build | Secret management, secret scanning; CLM-02 | Scanner rules/configs, PR scans, CI privilege checks | Zero active secrets in artifacts/logs; findings handled |
| R-03 / REQ-03 | Limit vulnerable dependency risk | SCA/SBOM, triage, patching; CLM-03 | Dependency graph, SBOM, scans, risk decisions | Above-threshold findings treated or covered by valid exceptions |
| R-04 / REQ-04 | Deployed artifacts come from approved builds | Controlled CI, provenance/digest; CLM-04 | Build records, source revisions, artifact digests, deploy records | Deployed digest matches verified and approved artifact |
| R-05 / REQ-05 | Recoverable after data loss incidents | Backups, restore tests, recovery policies; CLM-05 | Backup logs, restore drill outputs, review minutes | Drills meet approved recovery targets |

One control can serve multiple requirements; one requirement typically needs multiple controls and verification methods. Never force rigid one-to-one mappings if doing so obscures key impact paths.

## 4. Evidence across SDLC phases

### 4.1. Initiation and requirements analysis

Early on, the questions are **what needs protection, against which scenarios, and by what criteria**.

Useful evidence:

- Inventories of critical assets, data, users, and services.
- Data classifications, processing flows, and trust boundaries.
- Risk register: scenarios, likelihood/impact, owners, assumptions, and priorities.
- Verifiable security requirements linked to user stories/epics.
- Legal, contractual, or internal policy obligations applicable to project scope.
- Security acceptance criteria, especially for authentication, authorization, and data handling.

Vague requirement example: “The API must be secure.”

Verifiable requirement:

> Across every API returning learning results, the backend must authenticate the subject and verify permissions on both the data object and tenant; unauthorized requests must be denied without returning data from other tenants.

Evidence is more than a prose page. You need to know who approved the requirement, which version applies, and which tests or reviews verify it.

### 4.2. Design and threat modeling

Architectural decisions must show risk consideration:

- Context/data-flow diagrams, components, trust boundaries, and privileged flows.
- Threat models listing threats, assumptions, mitigations, and untreated risks.
- Architecture Decision Records (ADRs) capturing choices, rationales, trade-offs, and approvers.
- Security design reviews covering authorization, authentication, key/secret management, encryption, logging, and data retention.
- Mappings connecting threats to corresponding requirements/controls.
- Review evidence whenever architecture, vendors, or trust boundaries change.

Example: an application uses an API gateway for token validation, yet tenant checks live inside each service. Design docs must explain **why the gateway alone is insufficient**, which layer enforces object authorization, and how background jobs are prevented from bypassing that layer.

A clean diagram does not prove the architecture was implemented as designed. Subsequent phases must verify via code, configuration, and testing.

### 4.3. Development and code review

Evidence typically includes:

- Changes submitted via PR/MR linking issues/requirements, diffs, and review histories.
- Branch protections, required reviewers, and mandatory check statuses.
- Review records for sensitive flows: authorization, input validation, logging, cryptography, error handling.
- SAST and secret scan outputs alongside triaged findings.
- Unit tests, property-based tests, or negative-path tests for security requirements.
- Configuration artifacts and dependency/BOM/lockfile diffs.

A PR marked “Approved” only proves approval under the configured workflow. To serve as evidence for a security claim, verify the reviewer inspected **the exact commit/diff**, sensitive edits followed matching review criteria, and no subsequent commit invalidated approval.

**Java authorization review example:**

```java
@PreAuthorize("@accessPolicy.canReadResult(authentication, #tenantId, #resultId)")
public ResultDto getResult(String tenantId, UUID resultId) {
    return repository.findByTenantIdAndId(tenantId, resultId)
        .map(mapper::toDto)
        .orElseThrow(ResultNotFoundException::new);
}
```

This snippet illustrates only one control. Reviewers must still confirm `accessPolicy` relies on trusted identity/permissions, method security is enabled, no bypass paths exist, queries filter tenants accurately, and export/batch APIs enforce the same rules. Evidence is stronger with **commit-bound code review** and **negative tests** for unauthorized conditions.

### 4.4. Security testing

Retain results categorized by method and test objective:

| Method | Can provide evidence on | Limitations to state explicitly |
| --- | --- | --- |
| **Unit tests** | Validation logic, authorization policies, data handlers | Does not prove full integration flows or production configs |
| **Integration/API tests** | Object permissions, tenant boundaries, authentication, business errors | Depends on tested data, configs, and API scope |
| **SAST** | Dangerous code patterns per ruleset, analyzable data flows | False positives/negatives; cannot replace business-logic review |
| **SCA/dependency review** | Components with known flaws, versions, partial provenance | Depends on inventory, advisory, and reachability quality |
| **Secret scans** | Signs of secrets leaked in scanned code, history, or artifacts | Does not cover all secrets or everywhere they spread |
| **DAST** | Live app behavior under tested requests/scenarios | Covers only configured environments and crawled paths |
| **Fuzzing** | Reactions to malformed inputs, crashes, or parser bugs | Needs appropriate corpora, runtimes, and coverage |
| **Manual penetration testing** | Chained attack paths, business logic, contextual assessment | Bound by scope, skill, and time; point-in-time results |
| **Configuration/IaC review** | Network rules, IAM, secrets, TLS, deployment configs | Does not prove runtime has not drifted |
| **Resilience/restore tests** | Recovery capability, incident handling, RTO/RPO under test conditions | Does not guarantee real incidents match rehearsed scenarios |

For every test, record **test ID, requirement/claim, build, environment, data/conditions, expected result, actual result, and evidence**. Failing outcomes are valuable evidence too and must be tracked as findings.

### 4.5. CI/CD, builds, and artifacts

Key assurance questions:

- Which source code produced the artifact?
- Which pipeline executed, on what environment and toolchain?
- Who or what can modify pipelines/builds?
- Do test/scan results belong to the exact commit and artifact?
- Could the artifact have been modified or swapped between testing and deployment?

Evidence includes commit SHAs, workflow definition versions, build/job IDs, gate outcomes, SBOMs, provenance, artifact digests, signatures where applicable, approval logs, and deployment manifests.

A **digest** identifies artifact content. Comparing digests verifies the deployed artifact matches the approved content. Yet a digest alone proves neither a trustworthy build nor benign source code; it must link back to source, builder, and policy.

### 4.6. Release and deployment

Before releasing, evidence should answer:

- Which mandatory checks completed, and on which build?
- Were critical findings fixed and retested?
- Do active exceptions have owners, conditions, and proper authority?
- Does deployment use the exact reviewed artifact, configs, secret references, and policies?
- Who approved release, and against which criteria?

Post-deployment, run authorization smoke tests, check critical configs, record running digests, and review health/security checks. Staging evidence does not automatically guarantee identical production configs.

### 4.7. Operations and continuous improvement

SDLC does not stop at deploy. Operational evidence includes:

- Risk-appropriate audit logs, alerts, and monitoring reports.
- Access reviews and changes to roles and privileged accounts.
- Re-scan results upon new advisories or configuration shifts.
- Vulnerability management reports, incidents, and root-cause analyses.
- Backup/restore drills, incident response exercises, and recovery checks.
- Remediation statuses, retest results, finding closure dates, and risk reviews.

A newly disclosed flaw can invalidate a release-time “SCA pass” for concluding low current residual risk. Assurance must refresh on events and risk levels.

## 5. Evidence quality: having files does not equal assurance

Criteria for evaluating evidence:

| Criterion | Question to ask | Weak evidence example |
| --- | --- | --- |
| **Relevance** | Does evidence directly support the claim or requirement? | Using dependency scans to prove tenant authorization |
| **Coverage** | Are APIs, roles, actions, environments, and components sufficiently covered? | Testing one endpoint and concluding the whole API is safe |
| **Correctness** | Are methods, data, and expected/actuals sound? | Asserting 403 without checking background jobs still wrote data |
| **Freshness** | Bound to currently running code, policies, and configs? | Old pentest predating an identity provider migration |
| **Provenance** | Who/which tool produced it, when, from which inputs and build? | Manual report lacking commit, author, and environment |
| **Integrity** | Are tampering or unauthorized edits detectable? | Results file freely edited after sign-off |
| **Repeatability** | Can someone else re-run or reconcile results? | Writing “tested OK” with no conditions or test cases |
| **Independence** | Review independence commensurate with risk? | Critical control built, verified, and self-approved by one person |
| **Availability** | Does evidence persist and stay retrievable for audits/incidents? | Links to CI jobs/logs purged after short retention |
| **Consistency** | Do evidence and decisions contradict or lack linkage? | SCA report fails while release notes claim “zero risks” |

Not every evidence type needs identical independence, retention, or testing depth. Scale to asset sensitivity, control failure impact, and conclusion uncertainty.

### What metadata does “pass” evidence need?

A sound record includes fields like these (field names illustrative):

```yaml
evidence_id: "EV-AUTHZ-2026-011"
claim_id: "CLM-TENANT-01"
requirement_ids:
  - "REQ-AUTHZ-01"
service: "learning-result-service"
source:
  repository: "learning-platform"
  commit: "0123456789abcdef0123456789abcdef01234567"
build:
  id: "ci-4821"
  artifact_digest: "sha256:<actual-digest>"
verification:
  method: "integration-test"
  test_suite: "TenantIsolationIT"
  environment: "staging-isolated"
  expected: "Cross-tenant read requests are denied"
  actual: "All defined negative test cases passed"
  status: "PASS"
  executed_at: "2026-11-28T09:00:00+07:00"
  tool_version: "<actual-version>"
artifact:
  uri: "artifact-store://ci-4821/tenant-isolation-report"
review:
  reviewer: "security-reviewer"
  reviewed_at: "2026-11-28T09:15:00+07:00"
limitations:
  - "New export flow on production not yet tested"
```

Commit, digest, URI, timestamp, and service values above are **fictional** and must be replaced with real system values. Evidence still holds limits: PASS applies solely to the recorded test suite and environment; if exports remain untested, never claim all data read paths are proven.

## 6. Assurance case model: claim, argument, and evidence

An **assurance case** presents a structured argument showing an objective is met based on evidence. Avoid overly broad claims.

**Overly broad claim:** “The application is secure.”

**Verifiable claim:** “In release R, every learning-result read API in the approved inventory denies cross-tenant access requests per policy REQ-AUTHZ-01 under the verified production configuration.”

```text
GOAL / CLAIM:
  Release R enforces tenant-scoped access to learning results
  |
  +-- ARGUMENT 1: Access path inventory covers scope adequately
  |     +-- EVIDENCE: API inventory, DFD, export/batch job reviews
  |
  +-- ARGUMENT 2: Design and code enforce authorization checks
  |     +-- EVIDENCE: ADR, policy mappings, PR reviews, source inspection
  |
  +-- ARGUMENT 3: Behavior is verified on build R
  |     +-- EVIDENCE: Negative integration tests, test reports, build ID
  |
  +-- ARGUMENT 4: Production artifact and config match approved baseline
  |     +-- EVIDENCE: Image digest, deployment record, smoke tests
  |
  +-- ASSUMPTIONS: Inventory is complete, identity provider works properly
  +-- LIMITATIONS: Does not yet cover an unreleased experimental integration
```

If assumptions go unverified or the inventory misses a new path, gather extra evidence or narrow the claim. Assurance evaluations must separate **what is proven, what is reasonably inferred, and what remains unknown**.

### One piece of evidence can support multiple claims

Authentication integration reports can support session and token-validation claims; authorization test reports support object-permission claims. Reuse evidence only where appropriate to each claim—never cite login test results to claim tenant isolation is sound.

## 7. Evidence in CI/CD: automating collection and linkage

CI/CD enables repeatable evidence collection. A typical pipeline can:

1. Ingest commits/PRs and record change origins.
2. Resolve dependency graphs; verify manifests, lockfiles, or BOMs.
3. Run code quality, SAST, secret scanning, and policy checks within scope.
4. Execute unit/integration/security regression tests.
5. Build identified artifacts with digests.
6. Generate SBOMs and scan final artifacts or container images.
7. Reconcile findings and exceptions against release policies.
8. Store artifacts/evidence with metadata and retention.
9. Route to approval, signing/attestation where applicable, and deploy the assessed artifact.
10. Post-deploy, verify digests/configs and critical smoke tests.

```mermaid
flowchart TD
    A["PR / commit"] --> B["Reviews and security requirements"]
    B --> C["SAST / SCA / secret scan / tests"]
    C --> D{"Gate passed?"}
    D -->|No| E["Finding: triage, fix or exception"]
    E --> C
    D -->|Yes| F["Build artifact and generate SBOM"]
    F --> G["Artifact scan + provenance + digest"]
    G --> H["Release evidence package"]
    H --> I{"Risk and approvals valid?"}
    I -->|No| E
    I -->|Yes| J["Deploy approved artifact"]
    J --> K["Smoke tests / drift monitoring"]
    K --> L["Operational evidence and feedback"]
    L --> A
```

Pipelines must preserve **failed test states and remediation history**, not merely final snapshots. Where reruns are permitted, distinguish individual run outcomes and explain why prior failures were resolved.

### 7.1. Release gates require verifiable conditions

Example release policy:

```text
INPUT:
  release candidate R
  source commit C
  artifact digest D
  security requirements / risk register / exception register

REQUIRED:
  - Mandatory reviews applied to commit C
  - Critical security test suite PASS on corresponding artifact
  - SAST/SCA/secret scans completed within release scope
  - Above-threshold findings treated or covered by valid exceptions
  - Artifact digest D recorded in release evidence package
  - Authorized approval per policy

AFTER DEPLOYMENT:
  - Running digest matches D
  - Security smoke tests pass
  - Monitoring and owners are ready

IF EVIDENCE IS MISSING:
  - Mark status NOT_VERIFIED
  - Block or escalate per policy and risk level
```

This illustrates policy logic, not a directly executable tool. Thresholds, exceptions, and approval tiers must be established by the organization based on risk appetite, system criticality, and obligations.

### 7.2. Reject results from different branches or artifacts

A common assurance mistake is “tests passed on commit A, deployed commit B.” If B contains untested edits, A's results do not prove B meets requirements. Link:

**Source revision → CI run → test/scan evidence → built artifact digest → approval → deployed digest.**

In multi-stage, multi-environment pipelines, define which evidence can be reused and what forces re-execution. Changes to source, dependencies, build recipes, policies, or relevant configs can invalidate prior evidence.

## 8. Artifact provenance and integrity evidence

**Software supply chain provenance** describes where and how an artifact was built, supporting verification from source code to release.

Useful metadata:

- Repository, commit/tag, and source control system.
- Build definition, workflow, and pipeline configuration revision.
- Builder/runner identity and toolchain where available.
- Inputs such as dependencies and critical build artifacts.
- Build invocation, outcome, timestamp, and artifact digest.
- Signature/attestation or provenance verification policies if enforced.

**SBOMs** describe components inside an artifact scope; **provenance** describes origin and build execution. They complement each other: an SBOM does not prove a trustworthy pipeline, and provenance does not prove dependencies have zero vulnerabilities.

Models like **SLSA** offer concepts for build-chain controls and verifiability. When citing a level or attestation, specify exact scope and requirements rather than claiming blanket security for the whole system.

### Checking integrity at deployment

For container images, a release record can capture:

```yaml
release_id: "result-service-2026.11-demo"
source_commit: "<approved-commit>"
ci_run: "<build-id>"
image:
  reference: "registry.example/learning/result-service@sha256:<digest>"
evidence:
  - "ci://<build-id>/security-test-report"
  - "ci://<build-id>/sca-report"
  - "artifact://<build-id>/sbom"
  - "artifact://<build-id>/provenance"
approvals:
  - "change-owner-approval"
  - "risk-review-if-required"
deployment:
  environment: "production"
  observed_digest: "sha256:<same-digest>"
  security_smoke_test: "PASS"
```

This template uses illustrative data. In production, verify artifact chains and access controls across evidence sources; `observed_digest` must be queried from live deployment state rather than copied from release intent.

## 9. End-to-end example: multi-tenant authorization evidence in Java/Spring Boot

Suppose the learning platform's `result-service` stores exam results across multiple schools or enterprises. Key roles are learners, instructors, and tenant administrators. The stack uses Spring Boot, a relational database, and a report export API.

### 9.1. Setting risks and objectives

**Risk R-01:** a tenant A user modifies `tenantId` or `resultId` parameters to access tenant B results due to missing authorization in an endpoint or export task.

**Objective:** only authorized users may read/modify results belonging to their rightful tenant, class, and object.

**Requirement REQ-AUTHZ-01:** every data access path must verify identity, action permissions, tenant scope, and object relationships prior to returning or mutating data.

**Claim CLM-TENANT-01:** in release R, all result read/edit/export endpoints in the approved inventory deny out-of-tenant requests.

### 9.2. Defining evidence by phase

| Phase | Specific evidence | What it proves |
| --- | --- | --- |
| Requirements | REQ-AUTHZ-01, role/tenant access matrix | Access rules are explicit and verifiable |
| Design | DFDs, threat models, ADRs on service/query permission checks | Access paths and trust boundaries were analyzed |
| Development | PR reviews of controllers, services, repositories, and export jobs | Permission checks implemented on critical paths |
| Testing | Integration tests across roles, tenants, object IDs, exports, and batches | Allow/deny behaviors accurate on target build |
| CI/CD | Commits, jobs, test reports, image digests, and scan reports | Tests and scans bound to release artifact |
| Deployment | Actual image digests, post-deploy policy/config checks | Deployed build matches assessed build |
| Operations | Audit logs, unauthorized-access detections, access reviews, incident feedback | Controls stay active and monitored |

### 9.3. Negative tests are critical evidence

Example integration test for a result-reading API:

```java
@Test
void learnerFromTenantACannotReadResultOfTenantB() throws Exception {
    String tokenOfLearnerA = tokenFactory.forLearner("tenant-A", "learner-A");
    UUID resultBelongingToTenantB = fixtures.resultOf("tenant-B");

    mockMvc.perform(get("/api/results/{resultId}", resultBelongingToTenantB)
            .header("Authorization", "Bearer " + tokenOfLearnerA))
        .andExpect(status().isForbidden());
}
```

This illustrative snippet assumes policy returns HTTP 403 on insufficient permissions. Some systems return 404 to prevent resource-existence disclosure. Either way, tests must confirm **no unauthorized data appears in responses or side effects**, and no alternate endpoint bypasses controls.

Additional test cases needed:

- Learner A reads own result: allow.
- Learner A reads another learner's result in the same tenant without permission: deny.
- Instructor A views assigned class: allow; unassigned class: deny.
- Instructor A swaps both `tenantId` and `resultId` to reach tenant B: deny.
- Export/batch endpoints export only permitted scope.
- Account permissions revoked mid-session: subsequent requests honor defined revocation windows.
- Null/missing IDs, forged IDs, nonexistent resources, and cache hits/misses leak no data.

### 9.4. Example defect and treatment workflow

An export test reports FAIL: a tenant A instructor can export tenant B's results. A FAIL outcome **is valuable evidence**, proving the claim is not currently met.

Workflow:

1. Open finding `F-021` linked to `R-01`, `REQ-AUTHZ-01`, and `CLM-TENANT-01`.
2. Record build, API, request, actual outcome, affected scope, and impact.
3. Assign a remediation owner; assess severity and immediate mitigations.
4. Fix tenant filtering and audit all sibling export paths, not just the reported endpoint.
5. Add regression tests; re-run on the new build.
6. Scan and inspect the new artifact; verify post-deployment digest.
7. Assess residual risk, update evidence, and close the finding only after closure criteria are met.

If the team fixed code without retesting, use **FIX_IMPLEMENTED / VERIFICATION_PENDING**—not VERIFIED. If shipping despite remaining risk, record an authorized exception with expiration, mitigating conditions, and reassessment date.

## 10. Minimum release evidence package

A release evidence package should let assessors trace backward from **release ID** to source, requirements, and risk decisions.

| Information group | Minimum content | Purpose |
| --- | --- | --- |
| Release identity | Service, release ID, commit/tag, artifact digest, environment | Binds evidence to the exact target |
| Requirements/risks | Requirement IDs, risk IDs, security baseline version | States criteria to prove |
| Design/changes | ADRs, threat model deltas, PRs, reviewers | Proves changes were reviewed |
| Build provenance | Pipeline/run ID, builder, workflow version, inputs and outputs | Traces artifact origin |
| Verification | Test suites, SAST/SCA/secret scans, manual reviews, scopes, results | Evaluates claims |
| Findings | Open/closed, severity, owners, statuses, retest evidence | Exposes unresolved gaps |
| Exceptions | Risk acceptance decisions, conditions, expiry, approvers | Explains residual risk |
| Release approval | Sign-off by authorized person/mechanism | Records deployment authorization |
| Deployment verification | Deployed digest, config checks, smoke tests | Reconciles what was tested vs what is running |
| Monitoring | Alerts, owners, review cadence, evidence-refresh triggers | Sustains post-release assurance |

### Illustrative release evidence manifest

```yaml
release:
  id: "result-service-R-demo"
  service: "result-service"
  commit: "<real-commit-sha>"
  artifact_digest: "sha256:<real-artifact-digest>"
  environment: "production"
claims:
  - id: "CLM-TENANT-01"
    requirement: "REQ-AUTHZ-01"
    evidence:
      - "artifact://ci-run-123/access-matrix"
      - "artifact://ci-run-123/authorization-tests"
      - "artifact://ci-run-123/code-review-record"
    status: "VERIFIED_WITH_SCOPE"
    limitations:
      - "External export connector config reconciled separately"
findings:
  open:
    - id: "F-022"
      risk_owner: "result-service-owner"
      decision: "RESTRICT_EXPORT_PENDING_RETEST"
  fixed_and_verified:
    - id: "F-021"
      evidence: "artifact://ci-run-123/retest-F-021"
release_gate:
  required_checks: "PASS"
  risk_decision: "APPROVED_WITH_CONDITIONS"
  approver: "<authorized-approver>"
  approval_record: "approval://change-R-demo"
deployment:
  deployed_digest: "sha256:<real-artifact-digest>"
  smoke_test: "PASS"
monitoring:
  owner: "service-operations"
  next_review: "<approved-review-date>"
```

This is a **fictional template**, not live system evidence. URIs and statuses must resolve to real, access-controlled, verifiable records. `APPROVED_WITH_CONDITIONS` is valid only when authority, release conditions, risk appetite, and mitigations are confirmed per policy.

## 11. Who creates, evaluates, and uses evidence?

| Role | Typical responsibilities |
| --- | --- |
| **Product/service owner** | Defines requirements, service scope, and ensures product risks/findings are treated |
| **Developer/engineering lead** | Creates code, tests, PR reviews, fixes findings, maintains build links |
| **Security/AppSec** | Guides security requirements, review/test methods, triage; evaluates evidence |
| **Platform/DevOps** | Secures CI/CD, artifact registries, deployments, provenance, logs, and retention |
| **QA/test engineer** | Designs, executes, maintains, and reports repeatable tests |
| **Risk owner** | Decides or proposes residual risk treatment within authority |
| **Release/change approver** | Verifies gates and release conditions per policy |
| **Independent audit/assurance** | Samples evidence, evaluates control quality, and reports gaps |

A RACI matrix can delineate Responsible (R), Accountable (A), Consulted (C), and Informed (I). For critical controls, maintain appropriate independent assessment so one individual does not build, verify, and approve every part of a conclusion.

**Findings need owners; exceptions need authorized risk acceptors.** The security team noting “acknowledged” does not mean risk was accepted.

## 12. Handling missing, stale, or contradictory evidence

| Situation | Impact on conclusion | Appropriate action |
| --- | --- | --- |
| Missing test report for released commit | Cannot prove running code was tested | Run supplemental verification or block/escalate per policy |
| Scan passed, yet new advisory published later | Old evidence fails to reflect current threats | Re-scan artifact/SBOM, assess reachability and risk |
| Staging tests pass, production uses different policy | Claim may fail in target environment | Inspect config diffs, smoke tests, and policy enforcement |
| Deployed digest differs from approved digest | Breaks link between review and production | Halt/investigate change, verify provenance before concluding |
| Finding marked “resolved” without retest | Fix effectiveness unverified | Require regression tests and reconcile against artifact |
| Dashboard green while raw report suppresses flaws | Misleading conclusion lacking context | Audit suppression configs, exceptions, and raw reports |
| Evidence links expired, logs purged | Unauditable and uninvestigable | Improve retention, storage repositories, and backup policies |
| Missing owner/approver | No accountability | Assign authority and owners, re-review decisions |

When evidence is lacking, mark the relevant claim **NOT_VERIFIED** or **INSUFFICIENT_EVIDENCE**. “No evidence of flaws” is never evidence of “zero flaws.”

### Avoiding theater evidence

- Taking dashboard screenshots instead of storing commit/build-bound results.
- Manually typing “PASS” without job runs or test outputs.
- Saving multiple reports without tracking which applies to the release.
- Keeping only green scan outputs and deleting failure histories.
- Permitting suppressions without rationale, owner, or expiration.
- Recording “pentested” without scope, version, method, or findings.
- Treating checklist tables as proof of effectiveness without inspecting real controls.

Evidence systems should make the right path effortless: auto-capturing metadata, linking artifacts, standardizing statuses, requiring justification for gate bypasses, and remaining retrievable during audits.

## 13. Protecting and managing the evidence lifecycle

Security evidence can expose architecture details, attack paths, user info, or sensitive logs. Govern it for **traceability** without creating **new leak vectors**.

### 13.1. Integrity and provenance

- Bind evidence to commits, run IDs, artifact digests, and policy versions.
- Restrict editing/deleting approved records; audit any updates.
- Control write permissions to build/release evidence stores and signing/attestation keys.
- Where digital signatures or attestations apply, verify signer identity, scope, and key protection.
- Monitor for unexpected modifications and reconcile deployed artifacts.

Never say “the report is signed, so the app is secure.” Signatures verify integrity or origin under a trust mechanism, not test completeness or conclusion accuracy.

### 13.2. Retention, access, and privacy

- Define mandatory evidence types and retention periods per risk, legal/contractual rules, and audit needs.
- Segregate permissions across creators, reviewers, auditors, and operators.
- Keep passwords, secret keys, active tokens, and unnecessary personal data out of reports.
- Use synthetic or de-identified test data where appropriate.
- Ensure links to CI jobs, artifact registries, and tickets survive the full audit retention window.
- Handle deletion/expiration cleanly when retention and privacy rules shift.

### 13.3. Continuity and versioning

Release records should be versioned or snapshotted to show **what was known at approval time**. When a new advisory alters risk later, never rewrite history to claim the original release “had failed.” Instead, log a new event/assessment linked to the release, capturing discovery timestamp, updated context, and follow-up decisions.

## 14. Metrics for assessing evidence quality and program effectiveness

| Metric | Usage | Interpretation cautions |
| --- | --- | --- |
| **Requirement-to-test coverage** | % critical requirements backed by appropriate tests/reviews | Having a test ID does not guarantee test depth |
| **Claim evidence coverage** | % critical claims with valid, current evidence | Must assess scope and reliability |
| **Release traceability** | % releases linking commit → CI → artifact → deploy | Process metric; does not by itself prove security outcomes |
| **Evidence freshness** | Age of evidence relative to active code/configs | Must check change triggers, not calendar age alone |
| **Critical finding verification** | % critical findings passing retest | Avoid equating closed tickets with verified fixes |
| **Open exception age** | Age and count of expired exceptions | Overdue exceptions demand escalation |
| **Security gate bypass count** | Number, rationale, and authority of bypasses | Hiding bypasses lowers counts without improving controls |
| **Failed/re-run tests** | Rates and causes of test failures and reruns | Watch for flaky tests and masked bugs |
| **Artifact integrity mismatch** | Count of deployed digests differing from approved digests | Even a single mismatch may warrant immediate investigation |
| **Audit sample exception rate** | % sampled evidence missing metadata or unretrievable | Depends on sampling strategy and review rigor |

**Never use report volume as a safety metric.** A program churning out thousands of unlinked artifacts delivers less assurance than one maintaining a concise, complete, fresh, verifiable evidence set.

## 15. Risk-based assurance: how deep must evidence go?

Not every change needs an independent pentest or massive manual inspection. Assurance depth should match assets, impact, attack surface, novelty, and uncertainty.

| Change | Typical evidence needed |
| --- | --- |
| UI copy edit touching no data processing | PR review, baseline build/tests, and release mapping |
| User permission or tenant policy change | Threat model delta, authorization review, negative tests, config verification |
| Adding sensitive-data export endpoint | Access matrix, data flow, permission/data-limit tests, audit logging, risk assessment |
| Changing identity provider or token flows | Design review, token validation tests, MFA/session/revocation tests, deploy checks |
| Replacing a parser dependency taking untrusted inputs | SCA, provenance review, regression/fuzz tests, artifact verification |
| Modifying CI/CD or artifact registries | Build privilege review, provenance, credential scope, integrity checks, deploy traceability |

Small changes still require baseline traceability evidence. High-risk changes warrant independent reviewers, deep testing, and post-deploy production checks. Every conclusion must record remaining unproven risks and assumptions.

## 16. Checklist for designing an SDLC evidence suite

### Scope and requirements

- [ ] Service, data, environment, release, and risk owner are identified?
- [ ] Risk scenarios and concrete, verifiable security requirements exist?
- [ ] Traceability connects requirement → control → claim → test/review?
- [ ] Assumptions, attack surface, and uninspected scope are documented?

### Execution and collection

- [ ] PR/code reviews bind to exact commits and reviewers?
- [ ] Builds, tests, SAST/SCA/secret scans, and config checks record versions, scope, and timestamps?
- [ ] Negative tests cover authorization, inputs, and sensitive business flows?
- [ ] SBOMs/provenance and artifact digests are recorded per release where needed?
- [ ] Failed tests, findings, and exceptions remain preserved rather than hidden by summary dashboards?

### Release and operations

- [ ] Above-threshold findings are resolved or accepted by proper authority?
- [ ] Remediations include retests on new builds, not just fix commits?
- [ ] Deployed digests match inspected/approved artifacts?
- [ ] Production configuration checks have been performed?
- [ ] Evidence enforces retention, access controls, and audit retrievability?
- [ ] Owners and triggers exist to refresh evidence when code, policies, dependencies, or threats change?

Checklists act as memory aids; assurance claims hold value only when evidence is **relevant, high quality, and properly scoped**.

## 17. Scenario exercise

A team releases version R2 of the learning platform. Pre-release, the pipeline reports 120 passing unit tests, zero high SAST findings, and an approved PR. However, R2 introduces a learner data export endpoint; the scan dashboard screenshot comes from a commit predating the new endpoint, approvers did not verify the artifact digest, and zero cross-tenant tests exist for the new API.

**Tasks:**

1. Identify at least three assurance claims at risk of lacking proof.
2. Point out existing evidence that is insufficient to draw conclusions for R2.
3. Design negative tests and supplemental reviews for the export endpoint.
4. Describe how to bind commit R2, build, tests, SBOM, artifact digest, and deployment.
5. Propose handling if the release must ship urgently without sufficient evidence: risk owner, compensating controls, approval authority, expiration, and retest conditions.

**Evaluation guidance:** unit test/SAST results from an earlier commit do not prove the new endpoint is safe. Assess tenant, object, role, export scope, and side-effect rules; reconcile tested artifacts against deployed artifacts. If risk breaches thresholds or remains unaccepted, restrict the feature or halt the release per policy.

## 18. Self-review questions

1. How does a code review activity differ from auditable code review evidence?
2. Why does “SAST PASS” fail to prove multi-tenant authorization is right?
3. If tests ran on commit A yet production deployed commit B, what is required to restore the assurance chain?
4. When is a finding marked “fixed and verified” versus “verification pending”?
5. How do SBOMs, provenance, and artifact digests provide distinct types of information?
6. If CI retains scan outputs for seven days while audits occur quarterly, where is the risk?
7. Draft a clearly scoped claim and design three complementary evidence items for sensitive data access control.
8. Which operational changes can invalidate evidence from a previous release?

## 19. Key takeaways

- **SDLC evidence** is traceable, verifiable information demonstrating that security requirements, controls, tests, and decisions were executed on an identified target.
- Evidence must link **risk → requirement → control → claim → verification → result → decision**, bound to commit, build, artifact, and environment.
- **Activities performed** do not equal **proven objective attainment**; every PASS report carries scope and limits.
- CI/CD automates collection, yet evidence still requires provenance, integrity, coverage, freshness, retention, and appropriate review.
- SAST, SCA, tests, code reviews, designs, provenance, SBOMs, and monitoring are **complementary**—not interchangeable.
- Findings need owners, treatment, and retests; exceptions need authorized risk acceptors, conditions, and review deadlines.
- Assurance is a **continuous** loop: changes to code, configs, dependencies, threats, or environments may demand fresh evidence.

### Further reading and references

- **NIST SP 800-218 — Secure Software Development Framework (SSDF):** secure software development practice framework and associated evidence management.
- **NIST SP 800-53 — Security and Privacy Controls for Information Systems and Organizations:** reference for risk-appropriate controls and assessment activities.
- **OWASP ASVS — Application Security Verification Standard:** suggested application security requirements and verification criteria.
- **OWASP SAMM — Software Assurance Maturity Model:** reference for building and maturing software lifecycle assurance practices.
- **SLSA — Supply-chain Levels for Software Artifacts:** practice model for securing build chains and provenance.
- **CycloneDX / SPDX:** SBOM exchange formats supporting component inventories and tracking.

These frameworks serve as reference guidance. When applying them, verify exact versions and applicable scopes, establish organizational requirements, and gather real evidence from systems under development, release, and operation.
