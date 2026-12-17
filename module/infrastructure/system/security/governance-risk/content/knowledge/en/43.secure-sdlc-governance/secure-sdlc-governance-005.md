# Security testing gates in the Secure SDLC

A development team may finish a feature, run functional test suites, and obtain sign-off from the product owner, yet that is not enough to conclude the software is ready for release. Source code may contain vulnerabilities, dependent libraries may carry known weaknesses, deployment configurations may grant overly broad permissions, APIs may allow out-of-scope data access, or secrets may have been committed to the code repository. If these issues are only discovered after release, remediation costs and customer impact are typically much greater.

A **security testing gate** is a formal checkpoint in the software development lifecycle where an authorized group reviews security testing results and related evidence to decide whether a change, build, or product may advance to the next phase or be released. The gate establishes clear criteria specifying which issues must block progression, which can be handled conditionally, and who holds authority to approve exceptions.

Within the **SECURITY_GOVERNANCE_RISK** module, the security testing gate is the governance mechanism that brings information security requirements into development and release decisions. The gate connects security requirements, threat models, testing, vulnerability management, risk acceptance, accountability, and evidence. The goal is to help the organization release software based on understood and approved risk levels while ensuring unresolved issues have owners, deadlines, and appropriate controls.

## 1. What is a security testing gate?

A security testing gate is a criteria-based decision point in the Secure SDLC. Before a change advances, the team assesses whether required security testing activities were executed, whether results meet criteria, whether open findings stay within permitted limits, and whether evidence suffices to support a decision.

Gates can be placed at multiple stages:

- Before accepting requirements or committing a feature to a development plan.
- Before finalizing design or approving architecture.
- Before merging source code into the main branch.
- Before producing a release candidate build.
- Before deploying to the production environment.
- After major changes or before closing a vulnerability remediation cycle.

A gate is not necessarily a single test. It can aggregate results from SAST, DAST, SCA, secret scanning, API testing, infrastructure configuration checks, penetration testing, and manual reviews. Test types are chosen based on architecture, data, attack surface, and system criticality.

### Gates differ from testing activities

Testing produces technical outputs. A gate uses those outputs alongside criteria, evidence, and authority to make a decision. A pipeline may run SAST successfully yet still fail the gate if an unaddressed severe vulnerability is found. Conversely, a finding may be assessed as a false positive after evidence is gathered and confirmed by an authorized role; in that case, the gate can proceed per policy.

| Component | Role |
|---|---|
| Security test | Produces data on weaknesses or security behavior |
| Security testing gate | Evaluates results against criteria and issues a stage-transition decision |
| Release approval | Confirms release per authority and operational conditions |
| Risk acceptance / waiver | Records a bounded decision regarding an unmet risk or criterion |
| Remediation verification | Verifies an issue is resolved and no longer reproduces within tested scope |

## 2. Governance objectives of a security testing gate

A well-designed gate serves these objectives:

- **Prevent releases with unacceptable risk:** block changes with critical vulnerabilities, missing controls, or insufficient evidence.
- **Bring security into decisions at the right time:** uncover issues early, when design and code are still easy to adjust.
- **Apply consistent criteria:** product teams clearly understand pass, fail, conditional pass, and waiver conditions.
- **Focus on real risk:** testing rigor corresponds to data, functions, privileges, exposure, and business impact.
- **Clarify accountability:** define who runs tests, who resolves findings, who decides releases, and who holds risk acceptance authority.
- **Create traceable evidence:** store test results, code versions, configurations, findings, approvals, and remediation statuses.
- **Support continuous improvement:** use defect trends, recurring findings, and remediation times to improve development workflows.

A gate cannot prove software is completely free of vulnerabilities. It only provides a decision grounded in criteria, test scope, and collected evidence. Software still requires monitoring, vulnerability management, and post-release re-evaluation.

## 3. Gate design principles

### Risk-based

Not every change needs the same test suite. Low-sensitivity static UI changes may need different checks than changes to authentication, authorization, payments, or personal data processing. Testing depth must reflect incident impact, exposure, complexity, and exploitability.

### Measurable and explainable criteria

Gate conditions must be concrete. "No dangerous vulnerabilities" is too vague unless assessment sources, severity levels, scope, and exception handling are defined. Criteria should specify test types, scope, thresholds, finding age, and mandatory evidence.

### Appropriate automation

Repeatable checks with clear rules and fast feedback should be integrated into CI/CD. Architecture reviews, threat modeling, penetration testing, or risk acceptance decisions may require specialists and manual approvals. Automation enforces consistency without replacing judgment where context is needed.

### Early and actionable feedback

When a gate fails, the development team needs to know which finding caused the block, its location, severity, reproduction steps, owner, and remediation direction. Generic alerts increase resolution time and incentivize bypassing the gate.

### Preserve the decision trail

Every conditional pass, waiver, or exception must record the approver, rationale, scope, expiration, compensating controls, and closure conditions. Changing a status in a tool without justification does not constitute risk acceptance evidence.

## 4. Building gates across the Secure SDLC lifecycle

Security testing gates should appear at appropriate stages rather than cramming all testing right before release day.

| Phase | Security goal | Typical gate / activity | Evidence |
|---|---|---|---|
| Requirements and planning | Define security requirements and risk level | Requirements review, data classification, preliminary threat modeling | Security requirements, risk assessment, abuse case list |
| Design | Inspect architecture and planned controls | Security design review, threat model review, identity and data architecture | Data flow diagrams, threat model, design decisions |
| Development | Detect flaws in code and dependencies | SAST, secret scanning, SCA, security linting, peer review | Scan results linked to commits, pull requests, and findings |
| Integration / build | Check components and packaging configs | Container, IaC, dependency, artifact, and provenance checks | SBOM, image scans, IaC scans, build metadata |
| Testing | Verify security behavior in running apps | DAST, API testing, fuzzing, auth/authz testing, risk-based pentesting | Test reports, sanitized request/response logs, findings |
| Release | Evaluate release conditions | Consolidate findings, check waivers, confirm owners and approvals | Gate decision, risk acceptance, release record |
| Operations | Track post-release risk changes | Continuous monitoring, vulnerability management, retesting after changes | Alerts, tickets, patch records, monitoring evidence |

Each gate needs a distinct purpose. Development gates can focus on code and dependencies; pre-release gates must consolidate dynamic tests, manual tests, open findings, exceptions, and operational conditions.

## 5. Classifying applications and determining testing levels

Before selecting a test suite, the organization must classify the application or change. A tiered model may consider:

- Data type: public, internal, confidential, personal data, or sensitive data.
- Service criticality: impact on revenue, essential operations, human safety, or customers.
- Exposure: Internet-facing, internal network, partner, or restricted environments only.
- Sensitive functionality: authentication, authorization, payments, administration, data export, encryption, or secret handling.
- Privilege levels: regular users, service accounts, admins, workload identities, and cross-system permissions.
- Complexity: microservices, public APIs, third-party integrations, multi-tenancy, or cross-border data processing.
- Change magnitude: minor edits, sensitive logic changes, architectural or platform shifts.

| Reference tier | Characteristics | Suggested gate level |
|---|---|---|
| Basic | Little sensitive data, small attack surface, low impact | Automated code and dependency checks, appropriate change review |
| Enhanced | User accounts, internal/customer data, or significant integrations | SAST, SCA, secret scan, scoped DAST/API testing, and manual review for sensitive functions |
| Critical | Sensitive data, high privileges, Internet-facing, or mission-critical services | Multi-layered test suite, threat model, deep testing, periodic/change-driven pentesting, and security approval |

This is an illustrative model. Organizations must define tiering criteria and corresponding test suites. Do not let tier labels substitute for change-specific assessment; a small change to a payment function can still carry high risk.

## 6. Types of security testing commonly included in gates

### Static Application Security Testing (SAST)

SAST analyzes source code or compiled binaries to find insecure patterns without running the application. It can detect injection, unsafe data handling, authentication flaws, or dangerous API usage. SAST must be configured for the language, framework, and architecture. Results may include false positives and do not prove runtime behavior.

### Software Composition Analysis (SCA)

SCA identifies third-party libraries and components, checking versions against known vulnerabilities, licenses, or component policies. Gates must examine whether the component is actually affected, usage depth, exploitability, patches, or mitigations. Not every dependency with a CVE is exploitable in the application, yet it should not be dismissed automatically simply because exploitation has not been seen.

### Secret scanning

Secret scanning searches for API keys, tokens, passwords, certificates, or secrets accidentally present in code, commit history, configs, and artifacts. If a real secret is found, revoke or rotate it; simply deleting the string in a new commit does not invalidate the exposed secret.

### Dynamic Application Security Testing (DAST)

DAST tests running applications through interfaces or protocols. It can catch certain misconfigurations, injection, authentication issues, and unsafe HTTP behaviors. Quality depends on environment, crawler coverage, test accounts, and functional reachability. DAST does not see full internal logic and can miss flows requiring login or rarely used features.

### API security testing

API checks should focus on authentication, object- and function-level authorization, tenant controls, rate limiting, input validation, error handling, data exposure, and communication settings. Testing must verify both authorized access and privilege-escalation attempts, including altering resource identifiers and roles.

### Infrastructure as Code (IaC) and configuration scanning

Checks infrastructure templates, manifests, policies, and deployment configs for overly broad permissions, unintended public services, missing encryption, insecure storage, or weak network configurations. Compare results with live environments because runtime configs can drift from templates.

### Container, image, and artifact scanning

Checks images, OS packages, libraries, container settings, process users, capabilities, secrets, and provenance. Gates should require artifacts to trace back to commits/builds, use trusted sources, and contain no policy-prohibited components.

### Fuzz testing

Fuzzing feeds diverse or malformed inputs into parsers, protocols, and APIs to uncover crashes, memory errors, or unexpected behavior. Define scope, resource limits, and handling of reproducible failures.

### Penetration testing and manual security review

Penetration testing simulates attacker behavior within an approved scope to verify exploitability and impact. Manual reviews evaluate business logic, authorization flows, threat models, and scenarios hard to automate. Both suit critical systems or high-risk changes rather than running fully on every commit.

### Supplemental security testing

Depending on the system, gates may include TLS configuration checks, encryption verification, cloud permission checks, mobile testing, data protection testing, logging verification, recovery testing, and software supply chain control verification.

## 7. Defining pass, fail, and conditional pass criteria

Gates must turn technical findings into clear decision criteria. Criteria must be approved before testing to avoid shifting thresholds to legitimize a release.

### Reference gate statuses

| Status | Conditions | Action |
|---|---|---|
| Pass | Mandatory tests ran; criteria met; zero blocking findings; complete evidence | Permit stage transition per process |
| Fail / Blocked | Findings exceed threshold, mandatory test failed, or critical evidence missing | Block merge/release; create remediation action |
| Conditional pass | Only issues within permitted limits remain with approved decisions/conditions | Permit with limits, owner, deadline, compensating controls, and tracking |
| Waived | A criterion is temporarily waived by an authorized authority per process | Record rationale, scope, expiration, and invalidation conditions |
| Not run / Unknown | Test did not execute, no data, or unverified scope | Must not count as pass; require testing or policy-based decision |

"Zero findings" and "no test results" are two different states. Gates must distinguish a scanner finding no issues from a scanner failing to run, targeting the wrong artifact, or missing changed code.

### Reference blocking criteria

A gate may block when:

- Critical or High vulnerabilities per approved policy lack accepted treatment.
- Real secrets or potentially active credentials appear in code, artifacts, or logs.
- Sensitive functions have authentication/authorization flaws enabling unauthorized access.
- Components contain known vulnerabilities exploitable in the system's context.
- Configurations create unauthorized exposure, such as public sensitive data stores.
- Mandatory testing is missing for high-risk changes.
- Previously required pre-release findings remain unverified.
- No owner or decision exists for risks exceeding thresholds.

Specific criteria must consider severity, exploitability, exposure, required privileges, impact, mitigations, and organizational rules. Do not rely on a CVSS score alone for automated decisions in every situation.

## 8. Triaging and prioritizing findings

Test outputs must be converted into manageable findings. A finding should include:

- Identifier and short title.
- Affected component, version, commit, or artifact.
- Description of conditions and safe reproduction steps.
- Weakness type and detection source.
- Severity, exploitability, and impact.
- Blast radius and affected data/functions.
- Evidence, logs, or scan result references.
- Owner, deadline, and resolution status.
- Remediation or temporary mitigation measures.
- Retest results and closure decision.

### Beyond technical scores alone

Prioritization should combine:

- Technical severity of the weakness.
- Availability of real-world exploits or active exploitation evidence.
- Whether the application is exposed to the Internet or partners.
- Whether special privileges or user interaction are required.
- Whether affected data and processes are critical.
- Whether mitigations or independent defense layers exist.
- Age, scope, and lateral spread potential.
- Legal, contractual, or internal obligations.

For example, a high-scoring flaw in a library unused in production execution paths warrants different evaluation than a lower-scoring authorization bug letting users read other customers' data. Prioritization rationale must be documented and revisited if context changes.

## 9. Managing false positives and duplicate findings

Scanners may report non-applicable findings, duplicates, or issues mitigated by specific configurations. Dismissing findings requires a workflow; never arbitrarily disable rules to turn a gate green.

A false-positive decision should record:

- Finding ID and generating rule/scanner.
- Verified code version, artifact, and scope.
- Technical rationale proving exploit conditions do not exist or the finding does not apply.
- Verification evidence and confirmer.
- Re-review date if conditions may change.

If a finding is exempted due to risk acceptance, its status must be waiver/risk acceptance—never labeled false positive. Duplicate findings may be linked to a canonical record, provided every affected component remains tracked.

## 10. Finding handling workflow before the gate

When issues are found, teams should:

1. Confirm the finding reproduces and is in scope.
2. Identify affected commits, packages, artifacts, and environments.
3. Assess severity, exploitability, and impact.
4. Assign an owner and deadline per priority.
5. Select permanent fixes or temporary mitigations.
6. Update code/configurations and re-run relevant tests.
7. Run regression checks to ensure fixes introduce no new bugs.
8. Save retest evidence and update finding status.
9. Close the finding when criteria are met or submit a waiver to proper authority.

Do not close a finding simply because a ticket moved to Done. Evidence must confirm the flaw is fixed in the release candidate and retesting succeeded.

## 11. Waivers and risk acceptance at security gates

Sometimes an organization cannot fix a finding before release—for example, due to supplier dependencies, large refactors, or legacy systems. Gates may support controlled exceptions if policy allows and an authorized role accepts the risk.

A waiver neither deletes a finding nor makes software safer. It records a temporary decision to proceed within a bounded scope and conditions.

### Required waiver record contents

- Finding and affected versions.
- Vulnerability description, severity, and potential impact.
- Reason remediation cannot happen before release.
- Accepted scope and affected systems/users.
- Compensating controls and monitoring approach.
- Risk owner and properly authorized approver.
- Expiration date, remediation deadline, and closure criteria.
- Conditions invalidating the waiver, such as scope changes or new exploits.
- Evidence and decision history.

### Waiver boundaries

Never use waivers to bypass legal or contractual obligations the organization cannot waive. Never accept risk beyond authority. Never auto-renew. If active exploitation appears, impact changes, or compensating controls fail, re-evaluate and consider halting release or isolating the feature.

### Example conditional waiver

An internal app has a medium-severity finding in a UI library; the fixed version breaks compatibility with another component and needs more testing time. The organization verifies the component handles no sensitive data, the exploit path is restricted by configuration, and monitoring is active. The risk owner and authorized approver may grant a time-limited, scoped release requiring an upgrade by a fixed date. The gate records conditional pass/waived per internal rules without deleting the finding.

## 12. Required evidence for a gate decision

A gate decision needs sufficient evidence for someone else to reconstruct the results and understand why a change was allowed or blocked.

| Evidence group | Suggested content |
|---|---|
| Change identity | Repository, commit, pull request, build ID, artifact digest, and version |
| Testing scope | Application, modules, APIs, environments, data types, and functions tested |
| Tools and config | Scanner names/versions, rule sets, configuration, timestamp, and execution status |
| Results | Reports, findings, severities, verified false positives, and untested areas |
| Remediation | Tickets, owners, deadlines, patches, retests, and closure status |
| Accepted risk | Waivers, compensating controls, approvers, expirations, and conditions |
| Gate decision | Pass/fail/conditional/waived, decision-maker, and timestamp |
| Release linkage | Approved build, target deployment environment, and deployment history |

Evidence must be protected against unauthorized modification, have appropriate access controls, and be retained per policy. Avoid storing secrets, real personal data, or unnecessary sensitive details in scan reports. When sharing evidence, redact sensitive data and follow classification rules.

## 13. Integrating gates into CI/CD

CI/CD can automatically enforce criteria on commits, pull requests, builds, or release requests. Pipeline design must balance feedback speed with coverage and reliability.

### Integration points

- **Commit / pre-commit:** secret checks and fast code rules.
- **Pull request:** SAST, SCA, IaC checks, policies, and mandatory reviews.
- **Build:** dependency, container image, artifact, and SBOM scans.
- **Deploy to test / staging:** DAST, API tests, and config checks in representative environments.
- **Release approval:** consolidating findings, waivers, manual testing, and authorized decisions.
- **Production monitoring:** tracking new vulnerabilities, config drift, and post-release security events.

### Secure pipeline design

- Run scanners with managed versions and rule sets.
- Protect tokens, credentials, and pipeline access.
- Separate code edit, approval, and deployment privileges according to risk.
- Bind results to immutable commits and artifacts.
- Prevent deploying an artifact different from the tested artifact.
- Handle timeouts, scanner failures, and incomplete data with explicit statuses.
- Support baselines for legacy findings without hiding new findings.
- Govern rule suppressions, exceptions, and scanner configuration changes.
- Retain logs and results for traceability.

### Never equate tool errors with pass

If a scanner fails to start, loses connectivity, fails to parse a module, or scans only part of a target, the pipeline must report "not run," "incomplete," or "unknown." Never treat empty output as a pass. Policy must define when tool errors block the gate and when approved fallback procedures apply.

## 14. Managing baselines and security debt

Legacy systems may carry pre-existing findings when gates are introduced. Blocking all development immediately can incentivize teams to disable tools. Baselines record existing state, provided they are managed so standards for new changes do not erode.

One implementation approach:

- Capture baselines tied to a specific version, scope, and date.
- Block new findings exceeding gate thresholds.
- Prevent existing findings from increasing in severity or scope without review.
- Assign owners and deadlines to resolve security debt by severity.
- Separate legacy findings from new findings in reports.
- Revisit baselines when architecture, exposure, or exploit availability changes.
- Close findings only upon retest or accepted mitigation evidence.

A baseline is not an indefinite license to retain severe vulnerabilities. Outstanding risks must be reported and accepted under proper authority.

## 15. Roles and responsibilities

Gates need a clear process owner and responsibility matrix.

| Role | Responsibilities |
|---|---|
| Product owner / business owner | Defines criticality, business impact, and release priorities |
| Engineering / development | Fixes code, resolves findings, supplies change details, and remediation evidence |
| Application security / AppSec | Defines criteria, guides testing, triages findings, and advises on risk |
| QA / test engineering | Organizes testing, manages test evidence, and regression checks |
| DevOps / platform | Maintains pipelines, secures build/deploy, and configures environments |
| Security governance / GRC | Manages gate policy, exceptions, records, and risk reporting |
| Risk owner | Evaluates residual risk and proposes acceptance within authority |
| Release manager / change authority | Coordinates release decisions per process and approved conditions |
| Authorized authority | Approves waivers or risk acceptance per severity and appetite |
| Internal audit | Independently assesses gate design and operation; does not operate gates for management |

Do not let the same individual generate findings, triage them, waive them, and approve release for critical systems without independent review. Separation levels must fit organizational size and risk.

## 16. Reference gate decision matrix

Organizations can use a matrix to determine actions from test outputs. Thresholds must be tailored and approved per policy.

| Test results | Open findings | Evidence | Suggested decision |
|---|---|---|---|
| All mandatory tests completed, criteria met | Zero blocking findings | Complete and linked to the right build | Pass |
| Testing completed | Findings within allowed threshold, clear owners and deadlines | Reviewed and approved if required | Conditional pass |
| Testing completed | Findings exceed threshold or missing critical controls | Confirmed evidence | Fail / Blocked |
| A mandatory test did not run or scope incomplete | Inconclusive | Insufficient evidence | Not run / Unknown; handle per gate rules |
| Finding proven non-applicable | No actual issue within verified scope | False-positive review evidence | Close finding per process; re-evaluate gate |
| Finding unresolved but valid waiver exists | Risk accepted with limits | Owner, approver, expiry, and compensating controls | Waived / Conditional per policy |

The matrix is an aid. Decision-makers must inspect system context, obligations, risk levels, and evidence completeness—not merely dashboard colors.

## 17. Security testing gate operating workflow

A typical workflow follows these steps:

### Step 1: Register change and classify risk

Identify the application, owner, data, exposure, sensitive features, and change type. Select the matching gate tier.

### Step 2: Define requirements and test suite

Select automated and manual tests, scope, environment, pass/fail criteria, and required evidence.

### Step 3: Execute testing

Run tools in pipelines or test environments. Record tool versions, configs, commit, build, and execution status.

### Step 4: Triage results

Verify findings, deduplicate, classify severity, assess impact, and assign owners.

### Step 5: Remediate or propose waiver

Engineering fixes defects and re-runs tests. If remediation is blocked, prepare a waiver record for authorized review.

### Step 6: Verify evidence

Confirm findings are closed, retests passed, scope is sufficient, and waivers are valid. Verify the release artifact matches the tested artifact.

### Step 7: Issue gate decision

Record pass, fail, conditional pass, waived, or not run/unknown. Specify decision-maker, rationale, conditions, and timestamp.

### Step 8: Post-decision tracking

Monitor deadlines, waivers, open findings, environment shifts, and new signals. If conditions change, reopen assessment or halt deployment per process.

```mermaid
flowchart TD
    A[Register change] --> B[Classify risk and select gate]
    B --> C[Select test suite and criteria]
    C --> D[Run tests and collect evidence]
    D --> E[Triage and prioritize findings]
    E --> F{Findings exceed threshold?}
    F -->|Yes| G[Remediate and retest]
    G --> E
    F -->|No| H{Findings needing acceptance?}
    H -->|Yes| I[Submit waiver / risk acceptance]
    H -->|No| J[Verify evidence and artifact]
    I --> J
    J --> K{Gate criteria met?}
    K -->|No| L[Blocked / Not run]
    K -->|Yes| M[Pass / Conditional / Waived per policy]
    M --> N[Post-decision tracking and release]
```

## 18. Practical example: API change handling customer data

A team adds an API allowing staff to look up customer records. The API uses tokens, provides a search endpoint, and returns several personal data fields. The change is placed in the enhanced risk tier because it processes customer data and is reachable from partner networks.

### Testing requirements

- SAST for input handling, authentication, and authorization code.
- SCA for API libraries and dependencies.
- Secret scanning for repository and artifacts.
- API security testing for authentication, object-level authorization, query limits, and data exposure.
- DAST in staging with representative accounts and test data.
- Manual review for data access logic and the threat model.

### Illustrative finding

Testing reveals the endpoint validates tokens but does not verify whether the caller has permission for the requested record. Users can alter the identifier in requests to query other records. The finding receives high priority due to unauthorized customer data access.

### Gate decision

The gate enters Blocked status. Engineering adds server-side object-level permission checks, adds negative tests across roles, and re-runs API tests. After retesting confirms unauthorized accounts are rejected, the finding closes with evidence linked to the commit and release candidate build. The gate is re-evaluated before release.

This example shows a pipeline can have zero critical SAST findings yet still block if behavioral testing uncovers high-impact authorization flaws.

## 19. Practical example: vulnerable library and waiver

An internal service uses a third-party library with a known vulnerability. SCA detects the version falls in the affected range. The team verifies the vulnerable function is not invoked in current configuration, though the library remains in the artifact and could activate if configuration changes.

The team evaluates version, exploitability, exposure, call paths, required privileges, and upgrade options. If upgrading before release is unfeasible, the team proposes mitigations such as disabling the related module, restricting access, and monitoring. The risk owner submits a time-bound waiver to the authorized approver.

The waiver records the build, library version, scope, assessment evidence, compensating controls, owner, approver, remediation deadline, and invalidation conditions. If a patched version releases, configuration changes, or active exploitation emerges, re-evaluation triggers. The gate must not delete the finding simply because a waiver was approved.

## 20. Metrics for tracking gate effectiveness

Metrics should reflect detection, resolution, and risk prevention capabilities rather than merely counting scanner runs.

| Metric | Meaning | Interpretation note |
|---|---|---|
| Percentage of in-scope changes with gates | Coverage | Denominator must come from app/change inventory |
| Mandatory test completion rate | Execution rigor | Distinguish completion from failed runs or missing targets |
| Open findings by severity and age | Security debt volume | Break down by app, owner, and age |
| Median time from detection to remediation | Resolution speed | Analyze separately by severity and finding type |
| Finding recurrence rate | Fix and prevention quality | Identify root causes and repeat components |
| Gate block rate | Pre-release detection capability | Increases may reflect stricter controls or lower code quality; investigate |
| Active vs. overdue waiver rate | Reliance on exceptions | Track owners, deadlines, and invalidation conditions |
| Verified false-positive rate | Triage and rule quality | Discourage inflating dismissal rates to beautify reports |
| Percentage of findings retested before closure | Verification quality | Identify exceptions and reasons for skipping retests |
| Post-release incidents tied to pre-gate signals | Overall gate effectiveness | Analyze causes, test scope, and applied criteria |

Each metric needs a definition, data source, owner, frequency, and action threshold. Never use a single KPI to judge security quality. For example, a high gate pass rate may indicate strong quality or overly lax criteria; pair it with incidents, recurring findings, and independent test results.

## 21. Governing changes to gate criteria and tools

Gate criteria, scanner rules, and test lists must be governed as part of the management system. Criteria changes can affect many products and release decisions.

Organizations should:

- Assign owners for policies, rule sets, and gate configurations.
- Assess impact before changing thresholds or disabling a rule.
- Pilot new rules on representative scopes before wide rollout.
- Version criteria and record effective dates.
- Notify development, QA, operations, and risk owners of changes.
- Review false-positive and false-negative trends.
- Track end-of-support tools, broken scanners, or stale feeds.
- Maintain safe rollback mechanisms if gate changes cause unexpected failures.

Disabling a scanner or lowering severity to pass a gate must be controlled as a risky change requiring approval and evidence. Individual teams must not unilaterally alter production pipeline criteria.

## 22. Emergency testing and out-of-band changes

Sometimes an organization must release an emergency fix for an outage or actively exploited vulnerability. Emergency workflows may shorten steps without removing risk governance accountability.

The workflow must specify:

- Criteria qualifying as an emergency and who may invoke it.
- Minimum non-skippable checks, such as diff review, secrets, and targeted security tests.
- Approvers and after-hours decision logging.
- Deployment scope and rollback plans.
- Enhanced post-release monitoring.
- Deadlines to complete skipped tests and post-deployment reviews.
- Stop or revocation conditions if new risks emerge.

Emergency workflows require separate records and post-event review. Never turn emergency exceptions into the regular release path.

## 23. Common mistakes

- **Running scanners only right before release:** missing opportunities to catch flaws in requirements, design, and coding.
- **Equating a green pipeline with security:** scanners may lack scope, rules, or data; inspect results and run states.
- **Using the same test suite for every app:** ignoring differences in data, privileges, exposure, and impact.
- **Relying solely on CVSS:** overlooking exploitability, deployment context, and business impact.
- **Confusing not run with pass:** creating false assurance.
- **Closing findings without retesting:** failing to prove the release fixed the defect.
- **Deleting findings upon waiver:** erasing risk history and acceptance conditions.
- **Issuing indefinite waivers:** turning exceptions into permanent defaults.
- **Failing to bind results to artifacts:** risking deployment of an untested build.
- **Disabling rules to reduce noise:** weakening controls without impact review.
- **Neglecting legacy findings:** baselines can mask new or severe issues.
- **Skipping post-release tracking:** missing new vulnerabilities, config drift, and runtime risks.

## 24. Applying security testing gates in practice

When establishing gates for a product or system, teams can follow this sequence:

1. **Identify owners and scope:** select apps, services, repositories, artifacts, and accountable people.
2. **Classify risk:** examine data, privileges, attack surface, impact, and change types.
3. **Place gates by phase:** define checkpoints in requirements, design, code, build, test, release, and operations.
4. **Select test suites:** determine needed SAST, SCA, secrets, DAST, API, IaC, container, fuzzing, pentest, and manual reviews.
5. **Define criteria:** specify pass/fail, blocking findings, evidence requirements, false-positive rules, and not-run handling.
6. **Integrate CI/CD:** bind results to commits/builds, protect pipelines, and handle tool errors explicitly.
7. **Establish finding workflows:** triage, owners, deadlines, remediation, retest, and closure.
8. **Establish waivers:** require rationale, approver, expiration, compensating controls, and invalidation triggers.
9. **Record gate decisions:** store status, evidence, artifact, and decision-maker.
10. **Monitor and improve:** inspect KPIs, post-release incidents, recurring findings, and environment shifts to refine gates.

### Self-check list

- [ ] Applications and changes are classified by risk level.
- [ ] Gates have approved, understandable pass/fail criteria.
- [ ] Test suites fit architecture, data, and attack surface.
- [ ] Scanner errors, partial coverage, and not-run states are separated from pass.
- [ ] Findings have severity, owner, deadline, and evidence.
- [ ] Blocking findings are fixed and retested on the release artifact.
- [ ] False positives have documented rationale and verifier.
- [ ] Waivers have authority, expiration, compensating controls, and invalidation conditions.
- [ ] Gate results link to the exact commit, build, and release.
- [ ] Post-release monitoring and change-driven re-reviews are in place.

Security testing gates bring disciplined security testing into development and release decisions. When gate rigor is risk-based, criteria are explicit, tools are integrated properly, findings are resolved, and exception decisions are traceable, organizations reduce the chance of shipping severe flaws to production while sustaining healthy delivery velocity. Gates are one component of the Secure SDLC; lasting effectiveness also depends on post-release monitoring, vulnerability management, and continuous improvement.
