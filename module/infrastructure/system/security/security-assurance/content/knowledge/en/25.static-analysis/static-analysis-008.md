# Quality Gates in Static Analysis: Governing Security Quality and Risk with Evidence

## Learning Objectives

After this lesson, learners can:

1. Explain **quality gates** in static analysis, distinguishing **scanners, rules, findings, triage, policies, quality gates, CI checks, release approvals**, and **assurance claims**.
2. Build **testable gate policies**: assets/scope, control checkpoints, finding types, severity, confidence, statuses, deadlines, exceptions, rule sources, and approving authorities.
3. Choose **PR/merge, build, release, deployment, and operational gates** by objective; separate **new-code** gates from managing **existing security debt** without hiding legacy flaws.
4. Properly handle **PASS, FAIL, BLOCKED, INDETERMINATE, SKIPPED_WITH_AUTHORIZATION, and EXCEPTION_ACTIVE**, especially when scanners time out, lose access, or produce incomplete scans.
5. Implement static analysis workflows with **coverage and provenance**: prepare source, run approved scanners/rulepacks, verify completeness, normalize results, triage, decide, and retain evidence.
6. Analyze **false positives, false negatives, suppressions, baselines, accepted risk, vulnerability fixes, and reintroduced findings**; design workflows with owners, expiries, independent reviews, and retests.
7. Protect **CI/CD gates** against bypasses, untrusted pull requests, policy tampering, forged results, cache/artifact poisoning, and token/secret exposure.
8. Author **quality gate specifications**, pseudocode/policy-as-code, Gherkin scenarios, verification matrices, metrics, findings, and bounded assurance claims.

In the **SECURITY_SECURITY_ASSURANCE** module, learners must evaluate **with evidence** whether a system meets security objectives—from risks, requirements, and security controls to testing, auditing, finding remediation, and continuous assurance in development and operations. The **Quality Gate** lesson, within the **Static analysis** chapter, answers: **When are static analysis results trustworthy enough to let a change proceed, when must it be blocked, and what evidence defends that decision?**

> **Key takeaway:** A trustworthy quality gate is not “the scanner ran green” or “no Critical issues found.” It is a **decision with explicit policy, scope, evidence, and approval authority**, combining verification that the scanner actually ran properly, covered the required code, triaged findings by risk, and blocked bypass paths. **A SAST PASS never means the entire application is secure.**

## 1. What Is a Quality Gate?

A **quality gate** is a checkpoint in the software lifecycle where one or more conditions are evaluated to decide whether to **proceed, stop, require remediation, or route to an authorized exception path**. In **static analysis**, gates typically evaluate static analysis findings alongside:

- **Scanner execution state**: did it actually run and succeed?
- **Policy/ruleset**: which standard, version, and risk tier apply?
- **Target/scope**: repository, commit, branch, files, languages, modules, environment.
- **Analysis completeness**: what was scanned vs excluded/unsupported?
- **Finding disposition**: confirmed, suspected, false positive, duplicate, risk accepted, fixed, reopened.
- **Thresholds/conditions**: approved pass/fail criteria.
- **Risk owner, exceptions, and approvals**: who may accept risk within what boundaries?
- **Decision evidence**: scanner version, rulepack, logs, report digest, reviewer, and policy evaluation.

Example: A new PR adds a SQL query built by concatenating user input. The scanner creates a `SQL_INJECTION` finding with rulepack severity. The gate can **FAIL** the PR if the finding meets approved blocking criteria, forcing a fix or evidenced triage. If the scanner did not run due to quota exhaustion, the gate must report **BLOCKED/INDETERMINATE**, never “0 findings.”

### 1.1. Distinguishing the Components

| Concept | Question resolved | Example |
|---|---|---|
| **Security objective** | What property must be protected? | Prevent execution of unsafe queries from inputs |
| **Security requirement** | What must the system satisfy? | Untrusted data must not enter SQL execution unparameterized |
| **SAST engine/scanner** | Which source/build artifacts are analyzed, by what algorithm? | Source/dataflow analyzer |
| **Rule/rulepack** | Which patterns or data flows are suspect? | Injection sink receiving tainted value |
| **Finding** | What is the specific analysis result? | Flow from request parameter to SQL sink |
| **Triage** | Is the finding applicable, duplicate, or false positive? | Confirmed risk on API path |
| **Quality gate policy** | Under what conditions may workflow proceed? | Block unresolved confirmed high-risk new findings |
| **CI check** | Technical integration point transmitting the decision? | Required job status on PR |
| **Exception/risk acceptance** | Who may allow deviation, in what scope/timeframe? | Exception with compensating controls and expiry |
| **Evidence** | Proof of gate conditions and decision? | Reports, metadata, signed policies/results, logs |
| **Assurance claim** | Substantiated conclusion within what scope? | PR X has no new blocking findings in SAST scope Y |

A quality gate is a **preventive control** if it genuinely blocks the next step. Scanners also support **detective controls** via alerts/tickets. If findings are merely stored without affecting releases, there is **no enforcement gate**, regardless of green/red dashboard indicators.

### 1.2. Quality ≠ Absolute Security

“Quality gate” sometimes spans code coverage, duplication, maintainability, test failures, code smells, licenses, dependencies, or IaC checks. Within the **Static analysis** chapter, this lesson emphasizes **security findings from static analysis**; other signals may be combined per policy while keeping distinctions clear:

- **SAST** analyzes source code/structure and optionally tracks dataflows.
- **SCA** analyzes components/dependencies and known vulnerabilities; does not replace SAST.
- **Secrets scanning** detects secret indicators in code/history; also has limits.
- **IaC/static config checks** inspect configuration policies; must be reconciled with runtime.
- **DAST/pentest** evaluates runtime behavior; does not replace source analysis.
- **Runtime monitoring** verifies operational conditions; does not patch code flaws.

A “composite” gate must explicitly state **which signal satisfies which criterion**. Never report “SAST PASS” to imply SCA, penetration testing, and threat modeling are complete.

### 1.3. Initial Assessment Example

Suppose a service has:

- 2 new injection findings with significant exploitability.
- 8 pre-existing findings under an active remediation plan.
- 1 Java module unscanned due to a build error.
- Scanner reported completed because a wrapper swallowed the Java module error.

The gate **must not PASS** merely because total new findings in scanned modules appear to be 0. Assess:

1. Do the two new findings trigger the blocking policy?
2. Are the eight existing findings within SLA/risk/exception scope?
3. Was the missed Java module within **required coverage**?
4. Did scanner execution actually complete?
5. Is there a bypass path from merge to deploy avoiding the gate?

This is why **policy + scan completeness + findings + evidence** are required rather than a single count.

## 2. Where to Place Quality Gates in the Secure SDLC

### 2.1. Checkpoints

| Location | Goal | Drawback if used alone |
|---|---|---|
| **Developer/local/IDE** | Fast pre-commit feedback | Lacks centralized evidence, easily disabled |
| **Pre-commit/pre-push** | Early flaw pattern detection | Locally bypassable, never sole release authority |
| **Pull request gate** | Block non-compliant changes prior to merge | Checking only changed/new code misses existing risk |
| **Protected branch gate** | Verify merged commit satisfies rules/checks | PR head check may differ from merge result |
| **Build/package gate** | Analyze code/deps in trusted build | May catch flaws late after PR merge creates debt |
| **Release candidate gate** | Lock complete evidence before publish/promote | Risks late discovery near deadlines |
| **Deployment/admission gate** | Block artifacts failing policy/provenance | Weak if deployments bypass or attestations are forged |
| **Periodic/operational reassessment** | Catch new rules, scan gaps, aging debt | Detective, cannot replace earlier preventive gates |

Select **complementary control layers** by risk: IDE/PR for early feedback; protected branches to stop bad merges; trusted builds/releases to reconcile source and policy; deployment admission to block non-compliant artifacts; operational reviews to manage drift and newly surfaced findings.

### 2.2. PR Gates Differ from Release Gates

**PR gates** ask:

> “Do the PR changes introduce **new findings** violating blocking policy, and did the scan cover the modified code sufficiently?”

**Release gates** ask more broadly:

> “Were the source revision and artifact slated for release completely analyzed under current policy, are there unresolved blocking findings or expired exceptions, and do reports bind to that exact artifact?”

A PR can PASS because it **adds no new findings**, while the release still fails due to **overdue existing critical debt**. Both outcomes can be right under explicit policies; **never infer PR PASS ⇒ release PASS**.

### 2.3. Multi-Layer Gated Pipeline Diagram

~~~mermaid
flowchart TD
    A["Developer / PR"] --> B["Run SAST on proposed changes"]
    B --> C{"Scan complete and credible?"}
    C -- "No" --> D["BLOCKED/UNKNOWN; investigate scanner"]
    C -- "Yes" --> E["Evaluate new-code findings against PR policy"]
    E --> F{"PR gate decision"}
    F -- "FAIL" --> G["Remediate / triage / approved exception"]
    G --> B
    F -- "PASS" --> H["Protected-branch merge"]
    H --> I["Trusted build + full scoped analysis"]
    I --> J["Release gate: full findings, debt SLA, provenance"]
    J --> K{"Release allowed?"}
    K -- "No" --> L["Resolve findings / risk decision"]
    L --> I
    K -- "Yes" --> M["Verified artifact + deployment admission"]
    M --> N["Runtime/operational assurance + rule updates"]
    N --> B
~~~

This diagram is a **conceptual model**. CI tools vary in triggers, merge strategies, and permissions. Reviewers must verify **effective configuration** rather than assuming reality matches the diagram.

## 3. What Makes a Quality Gate Trustworthy

### 3.1. Five Mandatory Questions

A gate should return PASS only when it can substantiate:

1. **Right target?** Do the repo/commit/PR/build/environment under evaluation match the decision target?
2. **Scanned sufficiently and accurately?** Are scanner version, rules, languages, targets, generated sources, dependencies, and coverage appropriate?
3. **Findings adjudicated per policy?** Do new/existing blocking findings, false positives, and exceptions have evidence?
4. **Decision enforced?** Do protected branches/deployments actually block on FAIL/UNKNOWN?
5. **Auditable and reproducible?** Are policy/versions, results/digests, metadata, and reviewers retained?

### 3.2. Mistakes When Counting Findings

| Conclusion | Problem | Better approach |
|---|---|---|
| “0 findings = secure” | Scan may not have run or lacked rules | Verify completeness, rule coverage, and limitations |
| “No Critical means PASS” | High/Medium can be critical in context | Risk-based policy by vulnerability class and exposure |
| “100% files scanned” | Scanning files does not ensure all dataflows ran | Check languages, analysis mode, build success, reachable scope |
| “2 tools both PASS” | Both tools may share blind spots | Independent scope/analysis reasoning |
| “All alerts reviewed” | Dispositions may be wrong, expired, or self-approved | Triage evidence, reviewer authority, and sampling |
| “CI green = gate enforced” | Required check may be optional or skipped | Verify protected branch rules and bypass actors |
| “Fix committed = finding closed” | Scan ran on old commit or fix ineffective | Rerun and reconcile source/artifact revisions |

### 3.3. Quality Gates Are Multi-Signal Decisions

Decisions can combine:

- **Finding characteristics:** rule/CWE, severity, confidence, exploitable path, asset/data sensitivity.
- **Origin/timing:** new, pre-existing, reopened, introduced by changed code, detected by new rule.
- **Triage quality:** confirmed, disputed, false positive, duplicate, risk accepted.
- **Process conditions:** scanner passed, report complete, rulepack approved, no policy bypass.
- **Lifecycle:** exception/SLA expiry, target release, remediation stage.
- **Operational controls:** release blockers, verified mitigations, and risk owner decisions.

Not every signal is needed in every policy. However, **all signals used must be clearly defined and backed by evidence**.

## 4. Defining Quality Gate Policy

### 4.1. Start from Security Objectives and Risk Appetite

Never build a gate on arbitrary rules like “at most 10 bugs,” because counts say nothing about **flaw type, attack paths, impact, and coverage**. Start with:

1. **Business/security objectives:** prevent cross-tenant data leaks, prevent untrusted input executing as commands, forbid hard-coded secrets.
2. **Threat model and security requirements:** critical source–sink paths, privileged actions, object authorization, and trust boundaries.
3. **Asset criticality:** payment, identity, data protection, internal tooling, development sandboxes.
4. **Rule coverage and detection capability:** does SAST support needed languages/frameworks/rulesets?
5. **Governance:** who approves severity thresholds, risk tiers, exceptions, and scan waivers?
6. **Operational feasibility:** pipeline latency, false-positive load, release cadence, and triage capacity.
7. **Verification:** how to prove policy is enforced, not just written?

**There is no universal threshold for all systems.** Severity/threshold examples here illustrate methodology only; real deployments require risk/security owner decision records.

### 4.2. Classifying Findings Consistently

| Attribute | Meaning | Caveat |
|---|---|---|
| **Rule ID / weakness class** | Pattern such as SQL injection, XSS, path traversal, unsafe deserialization | Rule ID is not proof-of-exploit |
| **CWE mapping** | Weakness classification | CWEs can be broad with multiple mappings |
| **Scanner severity** | Seriousness suggested by tool | May lack business impact awareness |
| **Confidence** | Algorithmic/tool detection certainty | Does not equal exploitability |
| **Reachability/context** | Is the dataflow/attack path reachable in architecture? | Requires analyzing sources, inputs, guards, boundaries |
| **New/existing** | New PR finding or baseline debt? | Mapping can shift due to refactors or rulepacks |
| **Confirmed/suspected** | How thoroughly confirmed by reviewers? | Never edit results arbitrarily to pass gates |
| **Exception/disposition** | Accepted by risk owner? | Scope/expiry and mitigations required per policy |
| **Status in current revision** | Open, fixed, reopened, unknown | Must match current commit and latest scan |

### 4.3. Severity and Confidence Are Two Separate Axes

Examples:

- **High severity, high confidence:** unvalidated dataflow from request input to command execution; may warrant immediate blocking.
- **High severity, low confidence:** tool inferred a path lacking full context; needs triage, never auto-dismiss.
- **Low severity, high confidence:** clearly reproducible flaw with small scoped impact; policy may schedule SLA remediation.
- **High confidence false positive:** tool accurately matched syntax yet threat model proves a trusted guard on another path; keep explanation/tests rather than labeling erroneously without proof.

**Tool severity does not automatically equal risk.** System context like financial data, privileged execution, or multi-tenant boundaries elevates priority; **proven** unreachable paths may lower risk.

### 4.4. Policy by Vulnerability Class

An illustrative example:

| Rule family | Criticality | Reference gate policy | Verification |
|---|---|---|---|
| Injection from untrusted input to SQL/OS command | Data/privilege risk | Block when analysis conditions and scope confirm | Dataflow review, negative integration tests |
| Hard-coded production secret | Credential exposure risk | Block new commits and review secret rotation | Secret scanner + credential owner evidence |
| Weak cryptographic primitive | Depends on purpose and baseline | Block when violating approved crypto baseline | Code/config review, crypto owner decision |
| Unsafe deserialization | Depends on input trust boundary | Risk-based block on attacker-controlled inputs | Source-to-sink/path reasoning |
| Unsafe logging of sensitive data | Privacy/compliance scope | Block per data classification and policy | Field map, log/output tests |
| Maintainability/code style | Not necessarily security-critical | Route to non-security quality gate | Team quality standards |

“Block when confirmed” policies also need rules for **delayed triage**. An unreviewed High finding must never turn into PASS just because nobody has confirmed it yet.

### 4.5. Rulepack and Policy Versioning

Gate outputs must bind to:

- **Gate policy ID/version**, owner, and approval.
- **Scanner engine version** and plugins.
- **Rulepack ID/version/commit**; source and checksum where relevant.
- Exclusion config, generated-code policy, language analyzers.
- Security baseline/risk tier applied to the project.
- Effective PR/release policy applied.

Because ruleset updates can surface new findings without code changes, **evidence from old scans does not automatically fit new policies**. Conduct **rule-change impact reviews** and rebaseline as policy directs.

### 4.6. Avoid Thresholds Incentivizing Metric Gaming

A policy like “no more than 5 High findings” can inadvertently encourage:

- Splitting/moving code where the scanner misses it.
- Turning off noisy detecting rules.
- Marking unsubstantiated false positives.
- Freezing rulepack upgrades to keep counts flat.
- Pushing vulnerable code into out-of-scope modules.

Use **security properties, severe risk exceptions, freshness, ownership, and scan coverage**; combine **hard blockers for new critical classes** with **governed remediation plans for legacy debt** per approved policy.

## 5. Quality Gate State Model

### 5.1. Decisions Are Not Strictly Binary

| Decision | Meaning | Allowed to merge/release? |
|---|---|---|
| **PASS** | All applicable gate conditions proven satisfied within scope/version | Yes, if other gates pass |
| **FAIL** | At least one blocking condition confirmed per policy | Not via normal path |
| **BLOCKED / INDETERMINATE** | Missing scan, scanner error, corrupt results, insufficient scope | Never treated as PASS |
| **PENDING_TRIAGE** | Potentially blocking findings lack sufficient classification | Per policy, typically barred from protected release |
| **EXCEPTION_ACTIVE** | Authorized deviation approved within scope/expiry | May proceed via exception path; does not equal PASS |
| **SKIPPED_AUTHORIZED** | Scan skipped with policy-permitted reason/authority | Conditional with clear evidence; never merged into PASS |
| **NOT_APPLICABLE** | Component/gate genuinely inapplicable with justification | Controlled exclusion with evidence |
| **STALE / EXPIRED** | Result no longer represents current revision or policy | Cannot substitute for current PASS |

**Note:** This state set is a suggested logical model, not a mandatory standard across all CI tools. CI providers may expose only success/failure/pending; map deliberately so **BLOCKED, UNKNOWN, and EXCEPTION** are never masked under a generic “success.”

### 5.2. Precedence Logic Table

A strict policy may evaluate in order:

1. **Target mismatch?** Different source revision, wrong branch report, or wrong artifact → BLOCKED.
2. **Scan incomplete?** Timeout, analyzer crash, missing mandatory module, rulepack failed to load → BLOCKED.
3. **Policy/config invalid?** Unverified rulepack, exception store, or baseline → BLOCKED.
4. **Blocking finding?** Finding matches blocking rule without fix/valid exception → FAIL.
5. **Authorized exception?** Record separate decision with narrow scope and expiry; may route through exceptional flow.
6. **No blockers and conditions met?** → PASS.

Policies may distinguish **FAIL from BLOCKED** when both a critical finding and a missing module occur. Never assign PASS when evidence is missing.

### 5.3. Can Gates Fail-Open on Scanner Timeouts?

**Fail-open** on a release path means **allowing merge/deploy without reliable results**. Business-continuity exceptions approved by a risk authority may exist, yet fail-open should never be the default.

Handling steps:

- Hold as **BLOCKED** and perform bounded retries.
- Check scanner outages, rule services, licenses/quotas, caches, and build dependencies.
- For emergency releases, follow a **time-bound exception path** with compensating controls, independent approval, and auditing.
- Never turn `scanner failed` into `no vulnerabilities` in reports.
- Upon tool recovery, run **reassessment** and remediate findings.

A service needing an urgent patch may need to release during a scanner outage; policies should provide a **controlled emergency path** rather than quietly turning all scanner failures into passes.

### 5.4. Gate Decisions Must Bind to Exact Revisions

Example:

- Scan PASS on commit `C1`.
- Developer pushes commit `C2`.
- CI UI still displays a green check for C1 or caches old results.
- Merge/release uses C2.

Without **commit equality checks**, gates can admit unanalyzed code into production. Similarly for merge commits or rebased PRs: verify whether policy requires scanning **PR head, merge-result revision, or exact release commit**, and enforce against the exact target.

### 5.5. Gate Outcomes and Remediation States Are Independent

A vulnerability marked `fixed-in-branch` is only a workflow status; passing requires **scanning/reviewing the actual revision containing the fix**. An approved exception allowing a controlled release **does not fix the vulnerability**.

Separate:

- **Finding state:** open, suspected, confirmed, fixed, risk-accepted, suppressed, duplicate.
- **Scan execution state:** complete, failed, partial, skipped.
- **Gate outcome:** PASS, FAIL, BLOCKED, exception route.
- **Release state:** not approved, approved, deployed, rolled back.

Conflating these four layers leaves dashboards showing “Green” while obscuring **what was actually verified**.

## 6. Baselines, New Code, and Legacy Security Debt

### 6.1. Why Are Baselines Needed?

Legacy systems often carry hundreds of findings; demanding “zero findings before merge” halts all work, including urgent security patches. A **baseline** snapshots pre-existing findings/conditions prior to a cutoff, enabling:

- Blocking **newly introduced flaws** while governing old debt.
- Assigning ownership and deadlines for existing findings.
- Tracking fixes/reopens/regressions and rulepack impacts.
- Avoiding turning PR gates into a “fix the entire codebase” mandate.

Yet baselines must **make security debt transparent**, never legitimize vulnerabilities.

### 6.2. Do Not Determine “New Findings” Solely by Changed Lines

Determining new vs existing can leverage:

- Matching fingerprints/semantic identities from the scanner.
- Code locations, rule IDs, dataflows, and sources/sinks.
- Source branch and comparison base.
- Impacts of renames/refactors and rulepack changes.

**Diff-only scans** can miss vulnerabilities created by changes elsewhere in the call graph. A dangerous method in an untouched file can become reachable when a PR adds a new route. Therefore, critical paths may need **full-code or cross-file analysis**, using the baseline solely to classify findings.

### 6.3. Two Complementary Policies

**New-code gate**

> Do not introduce new blocking findings into protected branches or releases per approved definitions and risk policy.

**Existing-debt management**

> Every existing blocking/important finding has an owner, severity/risk, disposition, remediation deadline, exception if applicable, and overdue checks at release/periodic gates.

With only a new-code gate, critical flaws in old code can linger indefinitely. With only legacy debt scans, new flaws merge into unmanaged backlogs.

### 6.4. Baselines Must Be Protected

A baseline is a critical gate input. Attackers or developers seeking bypasses could:

- Insert new findings into the baseline via an unreviewed commit.
- Bump baseline cutoff timestamps to treat brand-new flaws as “legacy.”
- Alter fingerprints or rule mappings.
- Delete findings from tracking unfixed.
- Switch source branches/repos to skew comparisons.

Therefore:

- Baselines carry an **ID, source commit, approved change history, and integrity reference**.
- Baseline updates require security governance review.
- Baseline modifications are **security-sensitive changes** needing owner approval.
- Never allow PR code to self-select the governing baseline unchecked.
- Findings excluded from the PR gate must retain **debt tracking** and evidence.

### 6.5. Scanner/Rulepack Upgrades Surfacing New Findings

When a new rule or engine uncovers pre-existing flaws in source:

- Do not blame the current PR developer just because the tool newly spotted it.
- Do not automatically ignore it as “old code.”
- Classify as **newly detected existing issue**, assess risk, and enter remediation workflows.
- Set transition policies, owners, and risk-based deadlines.
- For actively exploited critical issues, **block releases or apply immediate mitigations** rather than waiting for routine cleanup.

Separating **regressions from code changes** from **new detections from capability upgrades** ensures fairness without eroding security accountability.

### 6.6. Baseline Metric Calculation

Suppose a repository has:

- Approved baseline: 48 pre-existing findings.
- After a PR: 3 pre-existing findings fixed, 2 new findings introduced.
- Of the 2 new findings: 1 triggers blocking policy, 1 is non-blocking.

Outcome:

~~~text
Baseline existing issues             = 48
Fixed existing issues in this PR     = 3
Existing issues remaining (assumed)  = 45
New issues detected                  = 2
New blocking issues                  = 1
PR gate decision                     = FAIL
~~~

This example assumes no reopens/deduplication or rulepack shifts. **Total findings dropping from 48 to 47 does not suffice to PASS** because a new blocking flaw appeared.

## 7. Coverage: Prerequisite Before Evaluating Findings

### 7.1. “The Scanner Ran” Does Not Equal “Sufficiently Scanned”

Static analysis can skip code when:

- Languages/frameworks are unsupported or plugins are disabled.
- Build prerequisites fail while wrappers return success.
- A monorepo module is omitted from analysis targets.
- Generated code or `src` folders are excluded too broadly.
- External dependencies/sources go unanalyzed when context requires them.
- Rulepacks fail to load or lack configs.
- Scanners time out while pipelines catch errors via `continue-on-error`.
- Files are skipped due to size/parser errors, missing permissions, or encoding.
- CI analyzes the PR head while deployment uses a different merge commit.
- Analyzers do not run required cross-file/dataflow modes.

### 7.2. Coverage Must Be Defined by Objectives

| Coverage dimension | Question | Evidence |
|---|---|---|
| **Repository/module** | Which repos/modules are in scope? | Source inventory, build target manifests |
| **Language/framework** | Which analyzers are used and supported? | Analyzer matrix, engine config |
| **File inclusion** | Which files/paths were scanned/excluded? | Inclusion/exclusion manifests, skip reasons |
| **Build completeness** | Were dependencies/compiled IR/bindings complete? | Build logs, compilation state |
| **Rule coverage** | Were mandatory defect classes enabled? | Rulepack ID/version, policy mapping |
| **Dataflow depth** | Did cross-file/cross-module depth fit threats? | Engine mode, source–sink trace limits |
| **Source revision** | Does report match exact commit/merge result? | Commit/ref, scan ID |
| **Execution completeness** | Any errors/timeouts/partial results? | Exit/result status and scanner diagnostics |
| **Artifact relationship** | Did build/deploy use the exact scanned source? | Source provenance, artifact digest, CI run |

Never report a “SAST coverage percentage” without defining the denominator: **files, modules, analyzers, rules, languages, or threat classes**.

### 7.3. Monorepos and Multi-Language Codebases

A monorepo contains a Java backend, TypeScript frontend, Terraform IaC, and Python data job. Running only Java SAST and seeing “0 High” on the dashboard does not mean:

- Frontend XSS was checked.
- Terraform IAM/public exposure was assessed.
- Python deserialization/command injection was scanned.
- Secrets in history were inspected.

A composite gate can split into:

- Java SAST gate.
- TypeScript SAST gate.
- Python SAST gate.
- IaC security checks.
- Secrets scanning and SCA controls.

If any **required sub-gate** is missing, the composite result must reflect BLOCKED/INDETERMINATE or a policy-defined exception—never skip silently.

### 7.4. Accountable Exclusions

Paths may be excluded when:

- Vendor-generated code not owned by the team is governed under separate risk controls.
- Binary assets are unsupported by scanners.
- Test fixtures deliberately contain attack samples.
- Third-party dependencies are covered via SCA or provenance controls.

Exclusions require **path patterns, rationale, owner, expiry/review triggers, and compensating coverage**. Reject wildcard exclusions over `src/main` or critical modules just to make gates PASS.

### 7.5. Report Scan Completeness Independently of Findings

Example:

~~~text
Repository scope              : billing-service
Source commit                 : C-BILL-2026-042
Required modules              : 6
Analyzed modules              : 5
Missing module                : billing-admin
Scanner result                : PARTIAL
Security findings in 5 modules: 0 blocking
Quality gate                  : BLOCKED (scope incomplete)
~~~

**0 blockers in 5/6 modules** does not prove 6/6 modules are clean. `billing-admin` may carry the highest privileges and must never be skipped.

## 8. Verifiable Quality Gate Architecture

### 8.1. Core Components

A clean architecture comprises:

- **Source resolver:** verifies repo identity and exact commit/merge result.
- **Scan orchestrator:** runs right scanners/analyzers by language and policy.
- **Result collector:** captures exit status, logs, findings, scan diagnostics, coverage.
- **Finding normalizer:** converts scanner outputs to a consistent schema.
- **Triage/disposition service:** links findings to owners, reviews, and exceptions.
- **Policy evaluator:** renders decisions per rulepack/gate policy.
- **Gate enforcer:** sends decisions to branch protection, release managers, or deployment admission.
- **Evidence store:** stores results, policies, source identities, signed/checksummed references, and audits.
- **Finding tracker:** coordinates remediation, SLAs, and retests.

### 8.2. Decision Flow Diagram

~~~mermaid
flowchart TD
    SRC["Approved repository + exact commit"] --> SC["Static analysis orchestrator"]
    R["Approved scanner/rulepack versions"] --> SC
    SC --> RES["Results + scan diagnostics + coverage"]
    RES --> N["Normalize and correlate findings"]
    N --> EVAL["Policy evaluator"]
    POL["Versioned gate policy + project risk tier"] --> EVAL
    TRI["Triage, baseline, and exception records"] --> EVAL
    EVAL --> DEC{"Decision"}
    DEC -- "PASS" --> ENF["Protected merge / release / deploy"]
    DEC -- "FAIL" --> FIX["Fix finding, retest, or governed exception"]
    DEC -- "BLOCKED" --> INVEST["Repair scan/coverage/trust evidence"]
    FIX --> SC
    INVEST --> SC
    EVAL --> AUD[("Protected decision + evidence store")]
    ENF --> AUD
~~~

### 8.3. Ensuring Results Are Not “Self-Reported by the PR”

In CI, an unapproved PR can edit scripts and configuration files. If the PR itself controls:

- Downloaded scanner binaries/rulepacks.
- Steps reporting “success” to required checks.
- Thresholds and exclusion patterns.
- Scripts summing findings and setting exit codes.

then the gate can be neutralized by editing scripts to always return PASS. Architect so **gate policies/evaluators/trusted workflows** are protected independently of untrusted inputs, or enforce strict governance over any gate-control modifications.

### 8.4. Critical Trust Boundaries

| Boundary | Trust risk | Control |
|---|---|---|
| External contributor → PR code | PR may hold malicious code trying to steal secrets | Untrusted runners, minimal token permissions |
| PR code/config → Scanner | PR may disable rules or trigger parser crashes | Trusted scanners/rules, diagnostics validation |
| Scanner process → Result collector | Reports could be forged, stale, or altered | Authenticated source, digests/attestations, revision binding |
| Results → Policy evaluator | Mis-normalization or dropped findings | Schema validation and reconciliation |
| Policy author → Effective gate | Individual lowers policy unilaterally | Protected policy repo, independent reviews, and audits |
| Gate result → Branch/release enforcement | Non-mandatory CI check, bypass paths | Protected rules/admission and negative tests |
| Exception store → Gate evaluator | Fake, expired, or over-scoped exceptions | Signed/approved records, scope/expiry validation |
| Release artifact → Production | Artifact differs from scanned revision | Provenance/digest verification |

### 8.5. Never Use CI Text Output as Sole Oracle

A PR script can print `All security checks passed` while:

- The scanner never ran.
- A submodule went unscanned.
- The job exited 0 despite report errors.
- The CI check was renamed and no longer matches branch rules.

Reviewers must check **result provenance** and **effective enforcement settings**. For high assurance, use a **trusted evaluator** and audit evidence outside PR contributor control.

## 9. Policy-as-Code for Quality Gates

### 9.1. Design Data

A quality gate specification should define:

| Field | Meaning |
|---|---|
| **Gate ID/version** | Which policy is active? |
| **Owner/approver** | Who owns conditions and exceptions? |
| **Stage** | PR, merge, release, or deployment? |
| **Target identity** | Repo, project, branch, revision, artifact if applicable |
| **Required scanners** | Mandatory tools/rulesets/analysis modes |
| **Required coverage** | Permitted languages, modules, paths, and exclusions |
| **Blocking criteria** | Rule classes, severity/risk, new/existing, triage, and statuses |
| **Baseline/debt policy** | Handling of pre-cutoff findings |
| **Failure handling** | Scanner timeouts, partials, unavailability, invalid results |
| **Exception policy** | Authority, scope, expiry, compensating controls, and reviews |
| **Evidence contract** | Metadata, results, versions, integrity, and retention |
| **Reevaluation triggers** | New commits, rulepack updates, risk/architecture changes |

### 9.2. Illustrative YAML

This is an **educational schema**, not directly loadable into a specific SAST/CI product. Severities and names are illustrative; map to actual vendor/tool schemas and approved risk policies in practice.

~~~yaml
qualityGate:
  id: SAST-GATE-BILLING-01
  version: "2.1"
  lifecycleStatus: approved
  project: billing-platform
  ownerRoles:
    policyOwner: Application Security Owner
    releaseAuthority: Release Security Authority
    findingOwner: Service Engineering Owner
    exceptionApprover: Business Risk Owner
    evidenceReviewer: Security Assurance

  stagePolicies:
    pullRequest:
      sourceRevision: exact-pr-merge-result-if-supported
      blockNewCriticalAndHigh: true
      baselineReference: APPROVED-SAST-BASELINE-2026-11
      exceptionPolicyReference: SAST-EXCEPTION-POLICY
      requireTrustedCiCheck: true
    release:
      sourceRevision: exact-approved-release-commit
      checkExistingOverdueRisk: true
      blockUnresolvedRiskReference: APPROVED-RELEASE-RISK-RULES
      requireProvenanceLinkToArtifact: true

  requiredAnalysis:
    scannerPolicyReference: APPROVED-SAST-TOOLS-V4
    rulepackReference: APPROVED-SECURITY-RULEPACK-V9
    coverageCatalogReference: BILLING-MODULE-LANGUAGE-INVENTORY
    allowedExclusionsReference: SECURITY-APPROVED-EXCLUSION-LIST
    requireSuccessfulScannerExecution: true
    requireCompleteMandatoryModules: true
    requireSourceRevisionMatch: true
    verifyDiagnosticAndParseErrors: true

  riskEvaluation:
    ruleSeverityMappingReference: SECURITY-SEVERITY-MAPPING
    useFindingDisposition: true
    pendingTriageHandling: block-when-potentially-blocking
    falsePositiveNeedsEvidence: true
    baselineChangesNeedApproval: true
    exceptionNeedsOwnerScopeExpiry: true

  failures:
    scannerTimeout: BLOCKED
    scannerCrash: BLOCKED
    missingModule: BLOCKED
    unsupportedRequiredLanguage: BLOCKED
    invalidRulepack: BLOCKED
    staleOrWrongCommitResult: BLOCKED
    invalidExceptionEvidence: BLOCKED
    missingFindingResponse: BLOCKED
    zeroFindingsWithIncompleteScan: BLOCKED

  enforcement:
    prMergeProtectionReference: PROTECTED-REPOSITORY-RULES
    releaseGateReference: TRUSTED-RELEASE-POLICY
    deploymentBindingReference: VERIFIED-ARTIFACT-PROVENANCE
    bypassPolicyReference: EMERGENCY-SECURITY-GATE-EXCEPTION

  evidence:
    requiredFields:
      - repository-identity
      - exact-source-commit
      - policy-and-rulepack-version
      - scanner-engine-version
      - included-excluded-modules
      - scan-execution-status
      - findings-and-dispositions
      - gate-decision-and-reasons
      - reviewer-and-exceptions
      - report-and-artifact-references
    protectedStorageReference: SECURITY-ASSURANCE-EVIDENCE-STORE

  changeTriggers:
    - new-commit-to-target
    - rulepack-or-scanner-update
    - security-policy-change
    - newly-discovered-critical-issue
    - exception-expiration
    - build-or-deployment-source-change

  verification:
    testIds:
      - TEST-GATE-BLOCK-SQLI
      - TEST-GATE-PARTIAL-SCAN-BLOCKED
      - TEST-GATE-WRONG-REVISION
      - TEST-GATE-EXPIRED-EXCEPTION
      - TEST-GATE-UNTRUSTED-PR-BYPASS
    lastAssessmentReference: null
    status: NOT_ASSESSED
~~~

**Note:** `verification.status: NOT_ASSESSED` means this template has not been executed; `rulepackReference` is an illustrative ID, not proof an actual rulepack exists. Never use the policy document itself as proof that enforcement operates.

### 9.3. Illustrative Finding/Report Schema

~~~json
{
  "scan": {
    "scanId": "SCAN-BILLING-042",
    "repositoryId": "SCM-REPO-BILLING-01",
    "commitId": "COMMIT-BILLING-042",
    "scannerVersion": "APPROVED-SCANNER-VERSION",
    "rulepackVersion": "SEC-RULEPACK-9",
    "executionStatus": "COMPLETE",
    "requiredModules": 6,
    "analyzedModules": 6,
    "skippedModules": [],
    "reportReference": "EV-SCAN-042"
  },
  "findings": [
    {
      "findingId": "FIND-042-1",
      "ruleId": "SEC-SQL-INJECTION",
      "severity": "HIGH",
      "confidence": "HIGH",
      "changeClassification": "NEW",
      "triageStatus": "OPEN",
      "affectedComponent": "billing-api",
      "evidenceReference": "EV-FLOW-SOURCE-TO-SINK-042"
    }
  ],
  "gate": {
    "policyVersion": "SAST-GATE-BILLING-01:2.1",
    "result": "FAIL",
    "reasons": [
      "Unresolved NEW HIGH finding in required analysis scope"
    ],
    "exceptionReferences": []
  }
}
~~~

Avoid storing raw sensitive source code, tokens, or real data directly in outputs unless required. Real systems must verify **schemas, source authentication, scan IDs, result integrity, and correlation** instead of trusting JSON submitted by arbitrary jobs.

### 9.4. Evaluator Pseudocode

The pseudocode below is intentionally **vendor-agnostic**. It illustrates evaluation precedence, not a complete security policy:

~~~text
function evaluateGate(target, scanReport, policy, triageStore):
    if not isApprovedPolicy(policy):
        return BLOCKED("policy integrity or approval missing")

    if not matchesExactTarget(scanReport, target):
        return BLOCKED("wrong repository, commit or artifact")

    if not isTrustedScanProducer(scanReport):
        return BLOCKED("untrusted result provenance")

    if scanReport.executionStatus != COMPLETE:
        return BLOCKED("scan did not complete")

    if not requiredCoverageIsPresent(scanReport, policy):
        return BLOCKED("required analyzer or module missing")

    if not rulesAndScannerMatchPolicy(scanReport, policy):
        return BLOCKED("scanner/ruleset mismatch")

    blocking = []
    for finding in scanReport.findings:
        if not isFindingInRequiredScope(finding, policy):
            continue

        disposition = triageStore.lookup(finding)
        if isValidApprovedFalsePositive(disposition, finding):
            continue
        if isValidApprovedException(disposition, finding, target, policy):
            recordExceptionExposure(finding, disposition)
            continue

        if isBlockingUnderPolicy(finding, disposition, target, policy):
            blocking.append(finding)

    if length(blocking) > 0:
        return FAIL(blocking)

    if hasUnresolvedPotentiallyBlockingUntriagedFindings(scanReport, policy):
        return PENDING_TRIAGE("review required")

    if length(recordedExceptions()) > 0:
        return EXCEPTION_ACTIVE("exception route required", recordedExceptions())

    return PASS("all applicable checks satisfied")
~~~

**Caution:** `continue` paths in the pseudocode are valid only if `isValidApprovedFalsePositive` and `isValidApprovedException` check **owner, authority, scope, justification, evidence, expiry, and policy version**. Never let a developer-supplied `falsePositive=true` field bypass the gate.

### 9.5. Aggregate Gate Logic

A system with multiple required sub-gates may apply:

- Any **required FAIL** → aggregate FAIL.
- No FAIL yet any **BLOCKED/INDETERMINATE** → aggregate BLOCKED.
- Findings needing triage → aggregate PENDING_TRIAGE per policy.
- Valid exceptions → aggregate decision must expose active exceptions and route.
- PASS only when **all required checks** succeed with evidence matching the exact target.

An optional informational scanner may fail without blocking release **if explicitly defined by policy**; never secretly downgrade a required scanner to optional by editing scripts.

## 10. CI/CD Integration and Anti-Bypass Controls

### 10.1. Real Required Checks, Not Just Nice Job Names

A CI job running SAST might report PASS, yet branch protection:

- Does not mark the job required.
- Requires an easily spoofed check with the same name.
- Permits admins/service accounts to bypass.
- Does not require testing the latest commit/merge result.
- Permits direct pushes or merges via alternate paths.
- Uses another release branch lacking rules.

Technical verification must inspect **effective repository/branch rules, workflow identities, required check sources, bypass lists, merge queue behavior, and release paths**, not just pipeline YAML.

### 10.2. Untrusted Inputs in PR Pipelines

A PR from a fork or contributor can:

- Edit scanner config to drop rules.
- Alter scripts computing exit codes.
- Change build targets to omit a module.
- Inject data into workflow command strings.
- Cause scanner crashes/timeouts to trigger soft-fail.
- Install dependencies/plugins to exfiltrate secrets if runners hold high privileges.
- Upload forged report artifacts or poison caches consumed by trusted jobs.

Countermeasures:

1. Run PR code in an **untrusted execution context** lacking production secrets/deploy/publish rights.
2. Protect **trusted gate evaluators and rulesets** from arbitrary edits by PR authors.
3. Keep CI token permissions at least privilege.
4. Separate cache/artifact namespaces between untrusted and trusted jobs where needed.
5. Verify **source revision and report provenance**, never trusting printed success text.
6. Require **security owner review** for workflow/policy/scanner config changes.
7. Test effective enforcement, not just UI notifications.

### 10.3. Modifying Rulepacks to Reduce Detections

For example, a PR modifies:

~~~yaml
analysis:
  rulepack: security-rules-v9
  exclusions:
    - "src/**"
~~~

If the gate reads exclusions straight from the PR without security policy enforcement, it can analyze **0 application files** and still return “0 findings.” Require:

- Policy-protected exclusions and approvals.
- Coverage checks: expected modules/paths cannot drop to 0 when required by inventory.
- Negative tests changing exclusion patterns and verifying the gate returns BLOCKED.
- Separating **allowed exclusions** from PR-supplied scanner options.

### 10.4. When Branch Policies and Release Policies Diverge

A PR may pass SAST, yet the release pipeline might:

- Check out a different commit.
- Merge additional unscanned code.
- Build with different dependencies/configs.
- Use mutable tags.
- Publish a new artifact while admission loads an older image.

Enforce **source→build→artifact→deployment linkage**, especially for high-risk systems. A report bound to commit `C1` proves nothing for artifact `A2` built from `C2`.

### 10.5. Manual and Emergency Paths

Ask:

- Can merges happen via admin override?
- Is there a manual dispatch workflow accepting `skip_scan=true`?
- Are offline builds or direct registry pushes possible?
- Do hotfix routes turn off required checks?
- Can rollbacks select unverified artifacts?

Where legitimate emergency paths exist, enforce **role, scope, reason, expiry, independent approval, compensating checks, auditing, and retrospective scanning**. Never leave a permanent bypass disguised as “emergency.”

### 10.6. Gate Failures from Tool Unavailability

When a scanner service loses connectivity:

1. Record **scan execution failure** independently of findings.
2. Perform bounded retries, avoiding infinite loops.
3. If fallback scanners exist, ensure equivalence in capability and policy is reviewed.
4. Escalate to owners, stating merge/release impact.
5. Follow authorized emergency exceptions if business risk demands.
6. Re-run full required analysis immediately upon recovery and track resulting findings.

Never retain a **cached PASS** from an older commit to “survive outages” unless policy defines strict reuse rules with exact target/policy/rule matching.

## 11. Triage, False Positives, and Finding Dispositions

### 11.1. Do Not Treat Every Finding as a Proven Bug

SAST reasons from source, dataflow models, and rule heuristics. An alert may be:

- **True positive:** weakness and impact path verified.
- **False positive:** tool reported a weakness, yet specific conditions are proven inapplicable.
- **Potentially exploitable/needs analysis:** current facts are insufficient to conclude.
- **Duplicate:** multiple alerts describing the same root cause or dataflow path.
- **Informational:** useful signal outside security blocking policy.
- **Accepted risk:** real weakness temporarily permitted under risk governance.
- **Fixed:** real remediation implemented and retested on the exact source revision.

Never apply “false positive” to force a PASS without **verifiable reasoning and evidence**.

### 11.2. Triage Process

A triage reviewer should:

1. Verify scanner/source/rule and exact path.
2. Identify **taint source, sink, validation/sanitization, and trust boundaries**.
3. Analyze attacker input control and reachability.
4. Cross-check application architecture, framework behavior, and security controls.
5. Assess business impact/data classification and existing mitigations.
6. Assign a **disposition** with rationale and evidence (code review, unit/integration/negative tests, config).
7. Assign owner, priority, and deadline if true positive or inconclusive.
8. Determine gate impact and retest triggers if code/rules/assumptions change.

### 11.3. SQL Injection Dataflow Example

SAST finds:

~~~java
// Insecure example: used solely to learn triage.
String order = request.getParameter("order");
String sql = "SELECT * FROM invoices ORDER BY " + order;
Statement stmt = connection.createStatement();
ResultSet rs = stmt.executeQuery(sql);
~~~

Even if a developer claims “the frontend only offers two options,” **clients can forge requests**. Untrusted input enters **SQL syntax**. Enforce server-side control: for column names or sort directions, use an **allowlist mapping to fixed identifiers**; for data values, use prepared statements/bind parameters per the API.

Controlled pattern example:

~~~java
// Illustrative model: map external choice to fixed identifiers.
String requested = request.getParameter("order");
Map<String, String> allowedColumns = Map.of(
    "date", "created_at",
    "amount", "total_amount"
);
String column = allowedColumns.get(requested);
if (column == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}
String sql = "SELECT * FROM invoices ORDER BY " + column;
// Tenant relations and authorization must still be enforced separately.
~~~

**Note:** this snippet handles only column selection, not full authentication, authorization, pagination, parameters, or DB access. Quality gates may check injection patterns yet must not infer this snippet protects tenant isolation.

### 11.4. What Does a False-Positive Disposition Require?

Suppose a scanner flags an unsafe log call, yet the reviewer argues data is redacted. Record:

- Finding ID, rule/version, source commit, and code location.
- Why the flow **cannot contain sensitive data** per verified data sources.
- References to redaction code/paths and fixture tests.
- Reviewer and decision date.
- Disposition scope; if the sanitizer or logging pipeline changes, **invalidate** the disposition.
- When confidence is low and impact high, demand additional verification.

Never write “false positive – no issue” as evidence.

### 11.5. Suppressions Need Rationale, Expiry, and Narrow Scope

An inline suppression or project exclusion can mask future findings. Sound policy requires:

- Scope as narrow as possible: **rule + file/path + code/flow**.
- Finding ID or risk reference.
- Explained reason, reviewer/approver.
- Appropriate expiry or periodic re-review.
- Prohibiting users from editing suppressions to bypass independent review where banned by policy.
- Auditing and metrics on suppressions.

Distinction:

**False positive suppression** states the finding is not a vulnerability under proven conditions. **Risk exception** acknowledges a real vulnerability/risk yet permits it temporarily with an owner and compensating controls. These two states **must never be equated**.

### 11.6. Duplicates Must Not Hide Root Causes

Multiple alerts point to one unsafe helper method. You can close duplicates to avoid duplicate tickets, provided:

- A canonical root-cause finding exists.
- Nothing closes until the helper is fixed.
- Once fixed, critical call paths are retested.
- If an alert has a distinct attacker path/impact, it may not truly be a duplicate.

## 12. Exceptions, Risk Acceptance, and Debt Governance

### 12.1. Criteria for Accepting an Exception

A quality gate exception should include:

| Field | Meaning |
|---|---|
| **Exception ID** | Unique identifier, never generic “temporary” |
| **Finding/requirement IDs** | Which issue is waived from blocking |
| **Affected scope** | Repo, component, branch/release, environment, resource, or data class |
| **Business rationale** | Why proceeding is necessary despite unmet controls |
| **Risk assessment** | Likelihood/impact/conditions and dependencies |
| **Compensating controls** | Mitigations, owners, and effectiveness evidence |
| **Approver/authority** | Authorized risk owner, separate from requester |
| **Valid from/expiry** | Duration and expiration criteria |
| **Remediation owner/plan** | Actions, milestones, and retests |
| **Monitoring/triggers** | When risk shifts, finding is exploited, rules upgrade, or exception expires |
| **Audit reference** | Tamper-resistant decision and evidence |

Exceptions may be disallowed if conflicting with **mandatory obligations** or lacking authority. Reviews must verify this rather than letting an “override” button erase constraints.

### 12.2. Controlled Exception YAML Example

~~~yaml
securityGateException:
  id: EXC-SAST-BILLING-042
  status: ACTIVE
  findingIds:
    - FIND-LEGACY-217
  gatePolicyId: SAST-GATE-BILLING-01
  sourceScopeReference: APPROVED-LEGACY-COMMIT-BASELINE
  affectedComponent: billing-legacy-reports
  affectedEnvironments:
    - production
  riskReference: RISK-BILLING-LEGACY-042
  businessJustificationReference: DECISION-RELEASE-042
  mitigatingControls:
    - id: CTRL-LEGACY-REPORTS-ACCESS-RESTRICTION
      evidenceReference: EV-ACCESS-RESTRICTION-042
    - id: CTRL-LEGACY-REPORTS-DETECTION
      evidenceReference: EV-DETECTION-042
  ownerRoles:
    riskOwner: Billing Business Risk Owner
    remediationOwner: Billing Engineering Owner
    approver: Authorized Risk Authority
    reviewer: Application Security
  validFromReference: APPROVAL-START-042
  expirationReference: APPROVAL-EXPIRY-042
  remediationTrackingReference: FIX-LEGACY-217
  nextReviewTrigger:
    - exception-expiry
    - privileged-path-change
    - evidence-of-exploitation
    - source-or-rulepack-change
  auditReference: AUDIT-EXCEPTION-042
~~~

This sample describes **required fields only**; it does not assert an actual exception exists. At runtime policy evaluation, verify **signature/authority/expiration/source scope and effective mitigations** from a source the requester cannot unilaterally alter.

### 12.3. Never Use Exceptions to Swallow Scanner Failures

Accepting a finding's risk differs from not knowing whether the scanner ran.

- **Finding exception:** risk understood and accepted by authorized owners within scope.
- **Scan waiver:** an inspection was not performed; uncertainty can be far higher because **what findings exist is unknown**.

Scan waivers require **separate evaluation**, the shortest viable timeframe, compensating tests, and rerun plans. Never apply an existing vulnerability exception to automatically waive scanner failures.

### 12.4. Expiries Must Not Renew Silently

An expired exception must **cease passing the gate** unless renewed under a fresh decision. Renewal requires re-evaluating:

- Threat landscape, new exploits, and asset exposure.
- Remediation progress.
- Whether mitigations still operate.
- Business impact and legal obligations.
- Whether the risk owner and approver still hold authority.

Auto-incrementing expiry scripts without review turn exceptions into permanent bypasses.

### 12.5. Debt Burn-Down Alongside New-Code Gates

Governing existing debt:

1. Lock an approved baseline by source/revision/ruleset.
2. Triage and prioritize by risk, not just scanner severity.
3. Build a remediation backlog with owners, targets, and test plans.
4. Configure release blockers for **overdue high-risk** items per policy.
5. Track debt fixed, reopened, new, aged, and accepted risks separately.
6. Run full scans when rulepacks change or architecture opens new attack paths.
7. Verify control effectiveness with evidence, not just ticket closures.

### 12.6. Emergency Release Scenario

Example: Production faces an outage needing a hotfix while the SAST service is down.

Appropriate steps:

- Run trusted local/alternative scanning if capability suffices and policy allows.
- Conduct targeted manual source/security reviews, focused tests, rollback/monitoring prep.
- Obtain mandatory emergency approval from the designated authority.
- Record **gate SKIPPED_AUTHORIZED/BLOCKED_OVERRIDDEN** per policy—never falsify PASS.
- Store source commit, artifacts, decision-maker, and time window.
- When the scanner recovers, re-run SAST on the exact released source, handle findings, and conduct a post-incident review.

The goal is **governing residual risk**, never pretending evidence exists when it does not.

## 13. Protecting Integrity of Scan Results and Policies

### 13.1. Forged or Stale Results

Scenarios:

- A PR writes a JSON file claiming “0 vulnerabilities” instead of real tool output.
- A scanner job is edited to echo `SUCCESS`.
- A report from commit C1 is reused for commit C2.
- Another service holds permission to update CI check statuses.
- Stale caches are read as fresh full scans.
- Rulepacks or exclusion configs change unapproved.

Quality gates must verify **scan provenance**, producing identity/process, exact target, and integrity.

### 13.2. Evidence Trust Chain

~~~mermaid
flowchart LR
  S["Approved source identity + commit"] --> J["Trusted CI runner + SAST job"]
  P["Approved scanner + rulepack/policy"] --> J
  J --> R["Analysis report + diagnostics + coverage"]
  R --> V["Trusted policy evaluator"]
  X["Approved triage + exceptions"] --> V
  V --> D["Versioned gate decision"]
  D --> E["Protected branch / release / deploy"]
  D --> A[("Protected audit + evidence")]
  R --> A
  E --> A
~~~

When threat models demand it, sign/attest reports and decisions. **Signatures only matter when verifiers validate the signer, trust root, subject, source commit, and policy context.** A valid signature from an unauthorized identity still does not make a report trustworthy.

### 13.3. Permissions Over Policies and Evidence

Ask:

- Who can disable required scanners?
- Who can lower severity mappings or edit whitelists?
- Who can emit CI check statuses?
- Who can overwrite result artifacts?
- Who can delete/modify findings/dispositions?
- Who approves exceptions?
- Who can alter audit history?

Apply **least privilege and separation of duties** commensurate with criticality. If a developer can introduce risky changes, edit policies, self-approve exceptions, and deploy, bypassing the gate administratively is far easier than attacking the engine.

### 13.4. Securing the SAST Tool Supply Chain

Scanners are also **software in the supply chain**:

- Scanner/plugin binaries must come from approved sources with managed versions.
- Rulepack updates must be reviewed and tested.
- Scanners running on untrusted code need appropriate sandboxing/permissions.
- SAST reads full source containing business secrets; limit data exfiltration and third-party SaaS access.
- Report data with sensitive snippets needs access controls and retention limits.
- Scanner tokens/license keys must not leak into PR logs.

When scanning PRs from untrusted sources, never give CI tokens repository write or production deploy permissions just so the scanner can read code.

### 13.5. Does the Gate Still Work When Pipelines Change?

Configuring it right once does not guarantee permanence:

- CI providers change default token permissions.
- Monorepos relocate modules/paths.
- Branch protections rename required checks.
- Projects change languages/frameworks.
- Scanner engine upgrades lose analyzers.
- A new release workflow omits the gate.

Perform **configuration drift assessments**, change-triggered reviews, and **negative enforcement tests**, rather than merely scheduling scanner runs.

## 14. Designing Tests for the Quality Gate Itself

### 14.1. The Gate Is a Security Control Needing Tests

Running SAST on an app tests **application code**. Yet the gate itself is **a distinct control**. Test that:

- Policy evaluators determine accurate states when findings appear.
- CI enforcement blocks merges/releases on FAIL/BLOCKED.
- Scanner failures never convert to PASS.
- Exceptions operate within scope and fail past expiry.
- Stale or mismatched-commit reports cannot be reused.
- Changing configs/required checks cannot silently disable the gate.
- Stored evidence reflects real scanner output.

Never treat “gate returned PASS” as independent proof that **gate logic is sound**. Maintain dedicated tests for policies/evaluators/enforcement.

### 14.2. Test Matrix

| Test ID | Input/event | Expected gate outcome | Verification |
|---|---|---|---|
| **GATE-001** | Required scan completes, no blocking findings, full scope | PASS | Report/coverage/policy match |
| **GATE-002** | New confirmed blocking injection | FAIL | Finding→policy mapping and merge blocked |
| **GATE-003** | Scanner timeout | BLOCKED | Pipeline neither logs PASS nor deploys |
| **GATE-004** | Mandatory module skipped | BLOCKED | Expected modules vs analyzed modules |
| **GATE-005** | Source revision mismatch | BLOCKED | Commit equality check |
| **GATE-006** | Wrong rulepack or missing approved version | BLOCKED | Policy integrity/version check |
| **GATE-007** | Finding marked false positive without evidence/approval | FAIL/PENDING | Disposition validator |
| **GATE-008** | Expired exception or applied to wrong project/release | FAIL/PENDING | Authority/expiry/scope check |
| **GATE-009** | Valid exception for in-scope finding | EXCEPTION_ACTIVE | Exceptional approval path and audit |
| **GATE-010** | Baseline self-edited to hide new flaws | FAIL/BLOCKED | Baseline approval/integrity |
| **GATE-011** | PR alters exclusions dropping all source | BLOCKED | Coverage and approved exclusion policy |
| **GATE-012** | CI job green yet required branch check unenforced | FAIL control assessment | Authorized negative merge attempt |
| **GATE-013** | PR C2 merged using report C1 | BLOCKED | Exact revision binding |
| **GATE-014** | Finding fixed, tool rerun on C2 | PASS if other conditions met | Regression scanning + actual source |
| **GATE-015** | Legacy blocking finding past release SLA | FAIL if policy requires | Debt register and expiry |
| **GATE-016** | New analyzer rule flags existing issue | Risk reassessment per policy | Rule-change impact and owner |
| **GATE-017** | Optional informational scanner errors | Outcome per approved policy | Optional vs required explicit and audited |
| **GATE-018** | Untrusted PR job tries using privileged publisher token | Denied | CI permissions and sandbox |
| **GATE-019** | Manual release path skips gate | Rejected or governed exception | Release workflow/integrity gate |
| **GATE-020** | Artifact digest not linked to scanned commit | BLOCKED release/admission | Provenance/subject verification |

**Note:** “FAIL control assessment” in GATE-012 evaluates **enforcement design/implementation**, distinct from a FAIL caused by an application vulnerability. If the required check is unconfigured, CI jobs may PASS while the *control* fails to operate.

### 14.3. Observe Actual Effect

Checking “scanner returned exit code 1” does not prove merges are blocked. You must:

1. Use an approved test repository/branch or sandbox.
2. Create a commit with an explicit fixture finding, e.g., `TEST_RULE_BLOCKING`.
3. Run the scanner/policy evaluator under a fixed policy version.
4. Record gate decision and check state.
5. **Attempt a merge through an authorized test path** and observe enforcement reject it.
6. Verify target branch refs/production artifacts **remained untouched**.
7. Retain test runs, actors/permissions, timestamps, and audit logs.

Never perform unauthorized pushes/merges on live production repos; test in **authorized sandboxes** or validate configs/negative tests via approved interfaces.

### 14.4. Testing for Gate False Negatives

A **known-vulnerable synthetic fixture** verifies analyzers/rulepacks haven't been disabled. Examples:

- Untrusted request input entering command execution.
- SQL string concatenation lacking parameterization.
- Hard-coded fake test secret matching controlled patterns.
- Missing output encoding where tools/rules support it.

These fixtures must **contain zero real secrets and never deploy to production**. Missing one fixture does not reveal all missed vulnerabilities, yet signals **detection capability or configuration** may be broken and requires investigation.

### 14.5. Policy Positive and Negative Tests

Having only negative blocking tests could produce a gate that **always FAILS**, breaking developer productivity. Test both:

- Safe change with required coverage → PASS.
- High-risk blocking finding → FAIL.
- Properly reviewed false positive → handled per policy without lowering standards.
- Scoped valid exception → exceptional path works and is audited.
- Scanner failure → BLOCKED.
- Real fix on new revision → PASS after rerun.

A good quality gate both **prevents violations** and **admits compliant changes** per policy.

## 15. Gherkin: Quality Gate Verification

The scenarios below help design policy and CI test suites; **Gherkin is not proof of execution**.

~~~gherkin
Feature: Evidence-based static analysis quality gate

  Background:
    Given repository billing-service has an approved SAST gate policy
    And the required scanner and rulepack versions are documented
    And protected branches enforce the trusted gate check

  Scenario: Complete clean analysis allows a valid proposed change
    Given a PR has an exact source revision C1
    And all mandatory analyzers completed for C1
    And all required modules are covered
    And no unresolved blocking findings are present
    When the trusted policy evaluator runs
    Then the gate decision must be PASS for C1
    And the decision must include policy, scanner and coverage evidence

  Scenario: A new high-risk injection finding blocks merge
    Given a required scan on C2 finds a new blocking SQL injection weakness
    And no valid exception or approved false-positive disposition applies
    When the PR gate evaluates C2
    Then the gate decision must be FAIL
    And a normal protected-branch merge must not succeed
    And the finding and reasons must be traceable

  Scenario: Scanner timeout is not zero findings
    Given a required analyzer times out before finishing
    When the gate collector receives a partial result
    Then the decision must be BLOCKED or INDETERMINATE
    And no zero-finding PASS may be issued
    And a controlled retry or escalation must be recorded

  Scenario: Missing mandatory module blocks the gate
    Given the expected scan inventory contains six modules
    And only five modules were analyzed successfully
    When the policy evaluator checks coverage
    Then the aggregate gate must not be PASS
    And the missing module must appear in diagnostic evidence

  Scenario: A report for an older commit cannot authorize a new commit
    Given scan report R1 was produced for commit C1
    And PR head or merge-result revision is now C2
    When the gate is asked to approve C2 using R1
    Then the result must be BLOCKED as stale or mismatched
    And C2 must require verification under the effective policy

  Scenario: A new source exclusion cannot silently bypass required coverage
    Given the approved scope requires scanning application source paths
    And a PR changes the scan configuration to exclude those paths
    When the trusted coverage evaluator runs
    Then the exclusion must not silently satisfy the gate
    And approval or restoration of required coverage must be requested

  Scenario: An invalid false-positive claim cannot erase a blocker
    Given finding F1 is covered by the blocking policy
    And a developer marks F1 false positive without approved evidence
    When the gate evaluates finding dispositions
    Then F1 must remain unresolved for gate purposes
    And a false-positive bypass must not be granted

  Scenario: Expired risk acceptance cannot authorize release
    Given finding F2 is within a release blocking rule
    And exception E2 expired before the target release
    When the release gate evaluates F2
    Then the exception must be rejected
    And the release must follow the normal failure or new approval workflow

  Scenario: A valid narrowly scoped exception is visible and auditable
    Given finding F3 has an exception approved by an authorized risk owner
    And the exception matches this exact target and is still valid
    When the gate evaluates the release
    Then the result must identify an EXCEPTION_ACTIVE route
    And the finding must not be represented as remediated
    And the decision and expiry must be recorded

  Scenario: Self-modified rulepack is not trusted by the gate
    Given required rulepack V9 has been approved for protected release
    And an untrusted PR supplies a weaker rulepack V0
    When the trusted gate evaluator resolves its effective rules
    Then V0 must not replace V9 without authorized policy change
    And a mismatched or invalid rulepack must block verification

  Scenario: New-code PASS does not bypass existing overdue critical debt
    Given the PR gate found no new blocking issues in C4
    And a previously accepted critical finding exceeded the release deadline
    When the separate release gate evaluates C4
    Then release must follow the existing-debt blocking policy
    And PR PASS must not be treated as release approval

  Scenario: A fixed issue requires rescanning the actual revision
    Given finding F4 blocked a PR at commit C5
    And the developer submitted a fix at commit C6
    When the approved analyzer scans the correct C6 revision
    Then the decision must use C6 evidence rather than C5 status
    And it may PASS only if all required criteria are satisfied

  Scenario: An untrusted pull request cannot forge the required gate
    Given an external contributor controls PR contents but not gate authority
    When the contributor changes PR scripts to print a fake success message
    Then trusted policy evaluation and required branch enforcement must not change
    And the fake message must not authorize merge

  Scenario: Replacing a report artifact cannot forge the source binding
    Given a verified report is bound to repository R and commit C7
    When a different untrusted report claims success for C8
    Then its provenance or revision mismatch must be detected
    And the gate must not authorize C8 using that report

  Scenario: Emergency release records a waiver and triggers reassessment
    Given the scanner is unavailable during an authorized emergency
    And the designated risk authority approves a bounded scan waiver
    When the emergency release proceeds through its approved path
    Then no normal SAST PASS must be claimed
    And the waiver, mitigations and released revision must be recorded
    And follow-up SAST verification must be tracked

  Scenario: Wrong build artifact cannot reuse an approved SAST report
    Given SAST report R9 applies to source commit C9
    And the artifact was built from a different unapproved commit C10
    When the release or deployment gate checks provenance
    Then the mismatch must reject or block the artifact
    And the approved source-artifact chain must be preserved

  Scenario: Unscanned unsupported language does not look like clean code
    Given project inventory includes a required Python module
    And the configured SAST engine has no working Python analyzer
    When the quality gate reviews analysis completeness
    Then the Python module must be reported as unsupported or missing
    And the overall required analysis must not silently PASS

  Scenario: Remediated legacy finding is reflected in the next baseline assessment
    Given a legacy finding F5 has a remediation ticket
    And the source fix is merged through approved controls
    When the full scan evaluates the approved revision
    Then F5 must be marked fixed only with matching verification evidence
    And the historical debt register must preserve the closure trace
~~~

### 15.1. Operational Scenarios Needing Supplements

Not every situation fits cleanly into Given–When–Then:

- Changing CI token IAM permissions.
- Major rulepack changes and rebaselining.
- Adding new languages/frameworks.
- Checking audit store integrity and retention.
- Independently reviewing exception approvals.
- Stress-testing scanner timeouts/queue saturation.
- Recovery drills when tool providers are unavailable.

These can use **configuration inspections, security reviews, chaos/fault tests, audit sampling, and tabletop exercises**, with actual evidence.

## 16. Quality Gates and Related Controls

### 16.1. SAST Does Not Cover Every Security Requirement

| Security property | SAST supports | Needs supplement |
|---|---|---|
| Query/command injection | Dataflow/rule detection in many languages | Negative integration tests, data validation review |
| Authentication/authorization correctness | Select patterns/rules | Object-level authz/tenant tests, threat modeling |
| Cryptography misuse | API/algorithm/config patterns | Approved crypto baseline, key management, runtime config |
| Secrets exposure in code | Some scanners support; dedicated tools excel with tailored patterns | Secret management, revocation/rotation, history scanning |
| Dependency CVEs | Typically SCA, not core SAST capability | SBOM, provenance, reachability/risk assessment |
| IaC misconfiguration | Dedicated IaC static checks | Effective cloud config, drift detection |
| Business logic/SoD | May catch certain coding patterns | Manual design review, domain-specific tests |
| Security monitoring/incident response | SAST barely proves runtime effectiveness | SIEM/EDR detection exercises and operating evidence |
| Supply-chain provenance | Not solved by source SAST alone | Build attestations, artifact signatures/digests/admission |

SAST gates are **one piece** of an assurance program. Never “pass SAST” and skip business testing, tenant isolation, or release provenance.

### 16.2. Risk-Based Gate Composition

A broader **security release gate** can require:

- SAST with full scope and zero unresolved blocking findings.
- SCA triage for affected/reachable dependencies.
- Secrets scanning and credential response for real secrets.
- IaC checks reconciled against security baselines.
- Unit/integration/negative tests for security requirements.
- Change approvals and policy ownership.
- Build provenance/artifact verification.
- Operational readiness and exception registers.

Do not crush all signals into a scalar score that loses meaning. **Aggregate decisions** should preserve sub-gate reasons, especially when one sub-gate is BLOCKED and another is FAIL.

### 16.3. DAST and Manual Pentesting Remain Essential

Flaws involving:

- Cross-tenant BOLA/IDOR.
- Broken workflow approvals.
- Session fixation or stale privileges.
- Service mesh authorization bypasses.
- Contextual SSRF chains.

may escape sufficient SAST detection. Build test plans from **risks/requirements**, not just current rulepack capabilities. Findings outside SAST can feed into **release risk decisions** even when the SAST gate PASSES.

## 17. Quality Gate Evidence, Traceability, and Audits

### 17.1. Claim–Requirement–Control–Test–Evidence Chain

A **security assurance program** must trace:

~~~mermaid
flowchart TD
    R["Risk / security objective"] --> Q["Requirement + gate condition"]
    Q --> C["SAST rulepack + enforcement control"]
    C --> T["Scanner and gate verification tests"]
    T --> EV["Scan results + execution + policy evidence"]
    EV --> D["Gate decision for exact commit/release"]
    D --> A["Assurance claim with scope + limitations"]
    D --> F["Finding / exception / remediation"]
    F --> T
    A --> N["Monitor, rule changes, revalidation"]
    N --> R
~~~

Arrows depict **required relationships**, not proof that steps are already complete.

### 17.2. What Does an Evidence Package Need?

| Evidence group | Example | Question |
|---|---|---|
| **Source identity** | Repo ID, branch, commit SHA, PR ID | Exact source scanned? |
| **Scan execution** | Job ID, start/end, exit status, diagnostics | Did tool run and complete? |
| **Rules/engines** | Engine version, rulepack ID/hash, approved baseline | By what criteria was code analyzed? |
| **Coverage** | Required/analyzed modules, language matrix, exclusions | What went unscanned? |
| **Findings** | Rule ID, severity, confidence, flow, fingerprint, status | What flaws appeared and how were they understood? |
| **Triage/exceptions** | Reviewer, decision, rationale, risk owner, expiry | Who allowed closure/proceeding and why? |
| **Policy evaluation** | Gate ID/version, decision reason, input references | Which rule decided PASS/FAIL/BLOCKED? |
| **Enforcement** | Protected branch checks, release admission, audits | Did the decision actually block/allow? |
| **Artifact binding** | Build ID, source revision, artifact digest | Did the artifact use that exact source? |
| **Operations** | Drift, policy changes, recurring scans, finding aging | Does the gate stay effective post-release? |
| **Review limitations** | Exclusions, unsupported languages, scope/time window | What cannot be concluded? |

### 17.3. Evidence Freshness

Results expire in validity when:

- Code/commits change.
- Rulepacks or scanner engines change.
- Security objectives/risk appetite and severity mappings shift.
- A new module/language appears.
- Branch protections or required checks change.
- Scanners discover more flaws in older code.
- A risk exception expires.
- Builds/deployments use different source.

A report from last quarter helps **history**, yet cannot substitute by default for **current required analysis**. Policy must judge freshness by **revision and effective policy**, not merely creation date.

### 17.4. Quality Gate Verification Record Template

~~~yaml
qualityGateVerification:
  recordId: VERIFY-SAST-BILLING-042
  gateId: SAST-GATE-BILLING-01
  gatePolicyVersion: "2.1"
  targetStage: pull-request
  target:
    repositoryId: SCM-REPO-BILLING-01
    commitReference: COMMIT-BILLING-C42
    pullRequestReference: PR-BILLING-42
    branchPolicyReference: PROTECTED-MAIN-RULES-V7

  execution:
    scannerJobReference: CI-SAST-JOB-042
    scannerIdentityReference: TRUSTED-SAST-RUNNER
    engineVersionReference: SAST-ENGINE-APPROVED
    rulepackVersionReference: SECURITY-RULEPACK-V9
    resultIntegrityReference: SCAN-REPORT-DIGEST-042
    status: COMPLETE
    environmentReference: CI-SECURITY-ENV-042

  coverage:
    expectedInventoryReference: MODULES-LANGUAGES-042
    requiredModules: 6
    analyzedModules: 6
    excludedPathsReference: APPROVED-EXCLUSIONS-V3
    skippedRequiredPaths: []

  findings:
    - id: FIND-BILLING-SEC-042
      weaknessClass: SQL_INJECTION
      status: OPEN
      relativeToBaseline: NEW
      evidenceReference: DATAFLOW-TRACE-042

  triage:
    reviewerRole: Application Security
    dispositionReference: TRIAGE-FIND-042
    exceptions: []

  decision:
    result: FAIL
    reasonReferences:
      - BLOCKING-NEW-SECURITY-FINDING
    enforcedAtReference: REQUIRED-CHECK-042
    mergeAttemptReference: NEGATIVE-MERGE-042
    reviewOwnerRole: Security Assurance Reviewer
    limitations:
      - Runtime exploitability not independently tested in this record

  retention:
    evidenceStoreReference: ASSURANCE-REPORTS-042
    accessPolicyReference: SECURITY-EVIDENCE-ACCESS-V2
~~~

In this example the result is **FAIL** despite the scan completing with full scope. This shows how *scanner success* differs from *security gate approval*. References are hypothetical for educational purposes, **not real evidence**.

### 17.5. Protecting Evidence

SAST reports can hold:

- Proprietary source paths and code snippets.
- Sensitive dataflows, filenames, and system internals.
- Secret indicators or test credentials.
- Tenant IDs or hardcoded sample values.

Apply access controls, retention, masking where appropriate, and integrity protection. Never post full reports publicly just because CI artifacts provide shareable links. Audit logs of policy/exception edits must be protected against the actors performing those actions where threat models require.

### 17.6. Audit Trail of a Merge Decision

Example chain:

~~~text
Repo ID: SCM-BILLING-01
Pull request: PR-247
Source/merge result commit: C-BILLING-247
Scanner job: SAST-RUN-247 (COMPLETE)
Rulepack: SECURITY-RULEPACK-V9
Coverage: Java 4/4 modules, TypeScript 2/2 modules
Baseline: SAST-BASELINE-2026-11
Blocking findings: 0
Pending triage: 0
Exceptions: none
Gate policy: SAST-GATE-BILLING-01 v2.1
Decision: PASS for C-BILLING-247
Required check: enforced on protected branch
Release build: BUILD-BILLING-247
Artifact digest: DIGEST-BILLING-247
Independent review: EV-GATE-REVIEW-247
~~~

If all steps above were merely **logged by a script the PR could edit**, the evidence is weak. Verify the provenance/authority of both the reporter and enforcement.

## 18. Metrics: Measuring Effectiveness Instead of Counting Scanner Runs

### 18.1. Distinguishing Denominators

| Metric | Numerator | Denominator | Limitation |
|---|---|---|---|
| **Required gate execution coverage** | Target revisions where required scans executed | In-scope target revisions | Running does not prove completeness |
| **Analysis completeness** | Required modules/languages analyzed successfully | Expected required modules/languages | Counting modules does not measure every taint flow |
| **Gate decision coverage** | Target revisions with trustworthy decisions | Target revisions requiring gating | PASS/FAIL/BLOCKED must stay separated |
| **First-pass PASS rate** | Gates passing on first attempt per policy | Evaluated revisions | Can be gamed by cutting rules |
| **Blocking findings introduced** | New blocking-class findings | PRs/releases or lines per definition | Unstandardized comparisons mislead |
| **True-positive rate in reviewed sample** | Confirmed relevant findings | Triaged findings in sample | Sampling/selection bias |
| **False-positive burden** | Findings confirmed false-positive | Triaged findings | Cannot infer false-negative rate |
| **Open high-risk debt aging** | Overdue findings per policy | Applicable existing debt population | Severity/risk and owners matter |
| **Exception exposure** | Active exceptions by risk tier | Policy-relevant findings or projects | Exception ≠ PASS |
| **Policy drift detection** | Unauthorized gate config changes detected | Known change events in period | Zero events may mean missing telemetry |
| **Gate bypass attempts** | Bypass events logged and handled | Attempt/event population per threat model | Zero logged events ≠ zero bypasses |
| **Evidence freshness** | Decisions matching current source/policy | Decisions used for approvals | Stale evidence can be invalid |

### 18.2. Example of Gate Outcomes

Suppose one week sees **50 PRs within mandatory gate scope**:

- 34 PRs **PASS** with completed scans and full evidence.
- 8 PRs **FAIL** due to blocking findings.
- 4 PRs **BLOCKED** due to scanner crashes or missing coverage.
- 2 PRs **PENDING_TRIAGE**.
- 2 PRs have **EXCEPTION_ACTIVE** approved for specific scope.

Total: 34 + 8 + 4 + 2 + 2 = 50.

~~~text
Scoped PRs                                 = 50
Verified normal PASS                      = 34
Gate normal PASS rate                     = 34 / 50 = 68%
Blocking security findings (FAIL)         = 8 PRs
Analysis unavailable/incomplete (BLOCKED) = 4 PRs
Triage pending                            = 2 PRs
Exception route (not normal PASS)         = 2 PRs
~~~

**Do not report 36/50 PASS by adding 2 exceptions**, nor drop the 4 BLOCKED PRs from the denominator to inflate numbers. If the 50 PRs omit PRs merged via admin bypass, the population remains **incomplete**.

### 18.3. Scanner False Negatives Are Hard to Measure

If a tool reports 0 findings yet 1 security review discovers a vulnerability, we know one **missed case** occurred in that context. You cannot compute exact **codebase-wide false-negative rates** without knowing all real vulnerabilities.

Limited assessments can use:

- Known-vulnerable synthetic fixtures.
- Manually reviewed high-risk samples.
- Comparisons with independent tools or targeted tests.
- Post-incident reviews of flaws the scanner missed.
- Rule coverage mappings against CWEs/threats to protect.

Never fabricate “99.9% SAST accuracy” simply because the scanner emits few alerts; low alerts can reflect missing scans.

### 18.4. Do Not Chase Green Percentages

If a team is pressured for “100% gate PASS,” they might:

- Disable noisy rules.
- Expand exclusions.
- Alter severity mappings.
- Split PRs into tiny steps to evade cross-file scans.
- Apply broad unexpired exceptions.
- Scan only easy code.

Metrics must be **audited alongside policy/coverage stability, exceptions, and bypass evidence**—never score security effectiveness by “% green” alone.

### 18.5. Time-to-Remediate and Aging

Distinguish:

- **Time to triage:** from finding appearance to evidenced disposition.
- **Time to fix:** from confirmation to code fix.
- **Time to verified remediation:** from finding to passing retest on the exact revision.
- **Exception age:** time risk remains unaddressed.
- **Reopened finding rate:** findings returning after closure.

A ticket marked “Done” does not mean **verified remediation** unless the scanner re-ran on the right commit/branch/artifact.

## 19. Continuous Assurance: Gates Do Not End at Merge

### 19.1. Reassessment Triggers

Re-run or re-evaluate when:

- New source commits, release branches, or changed build targets occur.
- Scanners/rulepacks upgrade and detect new vulnerability classes.
- Security policies, severity mappings, baselines, or exceptions change.
- New languages/modules/frameworks appear.
- Exploited vulnerabilities or related incidents occur.
- Dependency/build architectures shift and SAST loses cross-file context.
- CI/branch rules/check names or actor permissions change.
- Artifact deployments/registries change and build provenance diverges from scans.
- Findings close, reopen, or go overdue.
- Critical services change data classification or attack surface.

### 19.2. Control Monitoring

Operations can track:

- Scanner success, partial/error rates, runtime latency, tool availability.
- Expected vs observed source/modules/languages.
- Rulepack/version drift and sudden jumps in exclusions.
- CI check bypasses or unapproved workflow edits.
- Finding aging, reopens, overdue items, false-positive reviews.
- Exception expiries and unusual approval volumes.
- Release/artifact mismatches against gate results.

**Monitoring aims to detect broken controls**, not only bugs in source.

### 19.3. Post-Release Accountability

If a new rulepack discovers a High finding in a running release:

1. Verify scope, validity, and business risk.
2. Assign remediation owner, triage, and risk-based deadline.
3. Evaluate mitigations/hotfixes and release gates.
4. If exploitation evidence exists, coordinate with incident response.
5. Patch and verify on the new revision.
6. Preserve finding history and closure evidence.

Never rewrite history from “release gate PASSED then” to “no vulnerabilities ever existed.” Prior PASS was a **conditional conclusion under the rulepack/scope/evidence at that time**.

### 19.4. Anti-Recurrence Rules

When a vulnerability slips past the gate:

- Identify detection gaps: missing rule, unsupported language, excluded path, or missing context?
- Identify governance gaps: bypass, false-positive label, wrong exception authority?
- Add test fixtures/regression rules or targeted code tests.
- Review scanner upgrades/analysis modes.
- Retest the gate and evidence chain.
- Track metrics to confirm the control actually improved rather than merely closing the incident.

## 20. Case Study: “Green” PRs Yet Quality Gate Bypassed

### 20.1. Context

Hypothetical platform **BillingHub** includes:

- Monorepo: Java billing API, TypeScript admin UI, Python reconciliation worker.
- CI runs SAST on pull requests and reports statuses to the SCM provider.
- Default branch configures one required check named `build-success`.
- A dashboard shows SAST warnings and code quality.
- Release pipeline builds container images and deploys from a release branch.
- Existing debt: old findings in the reconciliation module.
- Security requirements: zero injection in privileged billing paths, tenant authorization, no leaked secrets.

The development team believes “every PR runs the pipeline, green builds can merge.”

### 20.2. Issues Found During Review

The assurance team inspects and finds:

1. CI has a SAST job, yet it is **not a required check** on the protected branch.
2. Required check `build-success` does not depend on SAST.
3. Scanner scans only the **Java API**, skipping TypeScript and Python despite being in release scope.
4. A PR edits the build script to add a new exclusion; no security owner reviewed it.
5. Scanner CLI times out, and a wrapper changes the exit code to success to avoid “breaking the pipeline.”
6. SAST results bind to PR head C1 while the merge queue produces revision C2.
7. The release pipeline runs on a release branch with weaker protections than the default branch.
8. A blocking-class SQL injection finding was labeled “false positive” with no evidence.
9. An exception for existing debt expired, yet the dashboard still shows “accepted.”
10. Images deploy via mutable tag `billing-api:release`, lacking proof linking digests to scanned source.

**Conclusion:** Having a job named SAST and green CI proves **no enforcement**. The system has independent **trust/coverage gaps**.

### 20.3. Failure Paths Diagram

~~~mermaid
flowchart TD
    PR["Proposed PR"] --> CI["CI build-success"]
    PR --> S["SAST on Java only"]
    S --> X["Scanner timeout handled as success"]
    CI --> M["Merge allowed: SAST not required"]
    X --> M
    M --> R["Release branch without equivalent gate"]
    R --> B["Build tagged image"]
    B --> D["Deploy by mutable tag"]
    D --> P["Production"]
    G["Unverified exclusions/false positive/exception"] --> S
~~~

The diagram depicts a **hypothetical scenario**; real-world conclusions must rely on configuration inspection, controlled negative tests, and logs. Never assume production was exploited solely because a gate has flaws.

### 20.4. Threat Scenarios

| Risk ID | Attacker capability/condition | Consequence | Expected control |
|---|---|---|---|
| **R-GATE-01** | Contributor submits PR with injection | Risky code merges unblocked | Required SAST policy gate on exact source |
| **R-GATE-02** | PR alters scanner config and excludes source | False-clean report | Protected policy/exclusion control |
| **R-GATE-03** | Scanner times out from dependency error | Soft-fail becomes success | BLOCKED and controlled retry |
| **R-GATE-04** | Python code goes unscanned | Blind spot in privileged worker | Required language coverage |
| **R-GATE-05** | Maintainer alters finding disposition | False-positive bypass | Evidence + independent review |
| **R-GATE-06** | Exception expiry unchecked | Permanent accepted risk | Scope/expiry validation |
| **R-GATE-07** | PR scans C1 yet merges C2 | Unverified code merged | Exact revision binding |
| **R-GATE-08** | Release/deploy skips gate or builds different source | Wrong artifact escapes controls | Trusted release/admission provenance |

### 20.5. Translating into Testable Requirements

| ID | Requirement | Verification |
|---|---|---|
| **BH-GATE-01** | Every merge to protected release branches must hold a required SAST decision on target revision, with no unapproved bypasses | Branch rules inspection + negative merge test |
| **BH-GATE-02** | Required Java/TypeScript/Python modules must be completely analyzed; missing any module → BLOCKED | Coverage manifest + failed-module simulation |
| **BH-GATE-03** | Scanner execution errors/timeouts must not produce PASS | Fault injection, CI exit code/control tests |
| **BH-GATE-04** | Editing rulepacks/exclusions/baselines requires policy owner review | Malicious exclusion PR test |
| **BH-GATE-05** | Blocking findings cannot close via dispositions lacking evidence and authority | Unauthorized suppression/false-positive test |
| **BH-GATE-06** | Expired exceptions must not apply at release gates | Exception expiry test |
| **BH-GATE-07** | Production artifacts must link to exact verified source commits | Wrong revision/digest provenance test |
| **BH-GATE-08** | Existing debt must follow approved SLAs/risk, never hidden behind PR new-code PASS | Debt due-date test + release assessment |

### 20.6. Layered Remediation

**Policy and governance layer**

- Approve quality gate policy, risk tiers, and rulepacks.
- Protect scanner configs, baselines/exclusions, and security owner reviews.
- Standardize false-positive/exception workflows.

**Scanning and coverage layer**

- Run analyzers for all required Java, TypeScript, and Python modules.
- Reconcile expected/actual modules and partial diagnostics.
- Eliminate mandatory-scanner soft-fails; use controlled retries.
- Pin CI versions/scanners/rulepacks and exact revisions.

**Merge/release enforcement layer**

- Enforce required trusted SAST checks on exact protected branches.
- Test manual/direct merge paths in a sandbox.
- Release pipelines must consume evaluated source and apply separate release policies.
- Verify digests/provenance at deployment admission.

**Operating assurance layer**

- Retain per-PR policies/results/evidence.
- Re-evaluate existing debt and exceptions.
- Monitor branch/rule drift and scanner availability.
- Add regression tests after bypasses or missed findings.

### 20.7. Results After a Hypothetical Test Cycle

The team tests **50 PRs** under the new policy:

| Result | PR count | Interpretation |
|---|---:|---|
| Normal PASS | 34 | Required coverage, scan, policy satisfied |
| FAIL | 8 | Unresolved new blockers present |
| BLOCKED | 4 | Insufficient scanner/coverage |
| PENDING_TRIAGE | 2 | Findings awaiting adjudication |
| EXCEPTION_ACTIVE | 2 | Valid decision exists, unpatched |
| **Total** | **50** | Hypothetical in-scope PR population |

One PR FAILED due to injection in Java code. Two PRs were BLOCKED due to missing Python analyzer. One exceptional release was approved with a risk owner and follow-up; it was **not recorded PASS**.

### 20.8. Assurance Claims Before and After Remediation

**Before remediation:**

> **Claim:** Some PRs ran SAST jobs and showed build-success, yet there is no basis to conclude merged/deployed code necessarily passed a SAST quality gate.
>
> **Argument:** Required checks do not bind SAST, scanners have blind spots and timeout soft-fails, and releases lack linkage to scanned source.
>
> **Evidence:** Effective branch rules, workflow/rulepack configs, scanner diagnostics, coverage manifests, and review observations.
>
> **Limitations:** This evaluates a **control weakness**, not an assertion that every merged change contains vulnerabilities or was exploited.

**After remediation and verification:**

> **Claim:** Across scoped BillingHub PRs tested in the period, the quality gate enforced approved SAST policy on exact revisions and required modules; 34/50 PRs achieved normal PASS, while remaining PRs were held separately in FAIL/BLOCKED/PENDING/EXCEPTION states per evidence.
>
> **Argument:** Trusted evaluators verified scan completion/rulepacks/coverage; protected branch and release gates passed negative anti-bypass tests; policies/baselines/exceptions are controlled.
>
> **Evidence:** Effective repo/CI settings, test results, coverage, gate decisions, report integrity refs, required check and release admission logs.
>
> **Limitations:** Conclusions support only **quality gate effectiveness within scope and time window**; they do not prove SAST detects every vulnerability or that production lacks runtime/design flaws.

### 20.9. Lessons Learned

1. Checking only a **green dashboard** is insufficient.
2. Scanner execution, completeness, and policy evaluation are **three independent conditions**.
3. Required checks must be **enforced at merge/release**, not merely exist.
4. False-positive labels and exceptions require **authority and evidence**.
5. Source commits and artifact identities must match; avoid reusing stale scans.
6. Gates need **negative tests targeting the gate itself**.

## 21. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| “Scanner ran green = secure” | Missed findings or incomplete coverage | Report completion, rulepacks, and limits |
| Not requiring SAST check in branch rules | PRs merge even when SAST FAILS | Required trusted statuses + negative merge tests |
| Returning exit code 0 on scanner timeout | False 0-finding reports | BLOCKED on required scanner errors |
| No module/language inventory | SAST scans only part of the project | Expected/actual coverage matrix |
| Diff-only without cross-file flow checks | Flaws from context shifts missed | Analysis mode and threat-based full scans |
| Applying C1 PASS report to merge C2 | Relying on stale evidence | Exact revision/merge-result binding |
| PR holds permission to edit gate policy | Can drop rules on itself | Protected policy/CI workflows and independent approvals |
| Easily spoofed required check name | Fake success allows merges | Trusted job identity/source checks |
| Soft-failing every scanner outage | Tool outages become bypasses | Explicit BLOCKED and exceptional workflows |
| “No Critical” suffices to PASS | High-risk issues slip through | Risk-class rules and mandatory triage |
| Summing overall scores instead of findings | Hides one blocker inside warnings | Non-compensatory blocking criteria |
| Baselining current state forever | Existing security debt stays unfixed | Owners, SLAs, debt burn-down, release gates |
| PR introduces no new flaws = every release safe | Overdue old debt persists | Distinct PR and release policies |
| Dropping old flaws found by new rulepacks | Known vulnerabilities stay unpatched | Newly detected existing risk handling |
| Labeling false positives without justification | True positives get hidden | Evidence + reviewer + retest triggers |
| Overly broad inline suppressions | Masks future flaws after refactors | Scoped/time-bound suppressions |
| Risk accepted = fixed | Residual risk vanishes from reports | Separate exceptions with expiries and owners |
| Auto-renewing exceptions indefinitely | Bypasses become permanent | Authorized renewals/reassessments |
| Counting alerts without context/severity | Risk mismeasured | CWE/dataflow/exposure/business impact |
| Never testing the gate itself | Gate might always return PASS | Positive/negative/failure-path tests |
| Untrusted PRs run with privileged secrets | Token theft/release tampering | Runner isolation and least privilege |
| Unprotected caches/report artifacts | Untrusted outputs become authority | Trusted provenance and namespaces |
| Reading only pipeline YAML | Effective branch/CI enforcement may differ | Config inspection and actual tests |
| Not verifying release artifacts | Deploying code mismatching scans | Build provenance and exact digests |
| Scanner has rules yet language parser fails | Incomplete scan silently hidden | Parse diagnostics and required analyzers |
| Counting exceptions into PASS | Misleading KPIs | Separate exception exposure and risk |
| “0 findings = zero vulnerabilities” | SAST has false negatives and blind spots | Threat modeling, DAST, penetration/integration tests |
| Audits exposing raw source/secrets | Evidence becomes a leak source | Masking, access control, and retention |
| Closing findings upon fix commit | No rerun/verified outcome | Rescan exact revision and regression tests |
| Ignoring post-release change triggers | Gate settings/rules drift unnoticed | Continuous control verification |

## 22. Governance, Roles, and Quality Gate Operating Model

### 22.1. Clarity on Who Decides What

| Role | Responsibility |
|---|---|
| **Business/system owner** | Determines business criticality, risk appetite input, and system scope |
| **Application Security (AppSec)** | Designs SAST rulepacks, risk mappings, threat-based gate criteria, and triage guidance |
| **Quality gate policy owner** | Approves/maintains gate conditions, versions, and change controls |
| **Developer/tech lead** | Fixes code, explains dataflows, and supplies tests/impact context |
| **CI/CD/platform owner** | Runs scanners with proper permissions, wires trusted evaluators/enforcement, monitors availability |
| **Release manager** | Identifies candidates/commits/artifacts, pre-release checks, and emergency workflows |
| **Risk owner** | Accepts residual risk within authority; never turns exceptions into PASS |
| **Security assurance/QA** | Designs gate tests, verifies evidence, evaluates coverage, checks bypasses/retests |
| **Internal audit/independent reviewer** | Independently evaluates policy effectiveness and operating evidence within scope |
| **Incident response/SOC** | Assesses exploitation/incidents and triggers reassessment/hotfixes |

### 22.2. Sample RACI

RACI: **R** – Responsible; **A** – Accountable; **C** – Consulted; **I** – Informed.

| Activity | AppSec | Engineering | CI platform | Risk owner | Assurance |
|---|---|---|---|---|---|
| Draft SAST rulepack/risk mapping | **A/R** | C | C | C | C |
| Define quality gate policy | **A/R** | C | R | C | C |
| Run scanner/troubleshooting | C | R | **A/R** | I | C |
| Remediate confirmed vulnerabilities | C | **A/R** | C | I | C |
| Triage false positives | **A/R** | C | I | I | C |
| Decide risk acceptance | C | C | I | **A/R** | C |
| Test gate enforcement | C | C | R | I | **A/R** |
| Release assurance reporting | C | C | C | I | **A/R** |
| Incident response for missed issues | R | R | R | C | C |

RACI is only a **governance template**; it does not grant authority to accept risk exceeding legal or internal regulations.

### 22.3. Design Review / Definition of Ready

Before enabling a gate on a project:

1. Inventory exists for repos, languages, modules, security objectives, and risk tier.
2. Approved SAST tools/rulepack/baseline and language support map exist.
3. Decisions made on **new code vs existing debt**.
4. Thresholds/blocking criteria, triage SLAs, and exception authorities exist.
5. Trusted CI runners, evaluators, and report stores exist.
6. Branch/release/deploy enforcement and explicit emergency paths exist.
7. Positive/negative/failure test plans exist, including bypass scenarios.
8. Owners assigned for scan errors, findings, policy drift, and evidence.

A team lacking owners/rulepacks or unsure which languages scan properly should record an **onboarding gap** rather than silently claiming full coverage.

### 22.4. Definition of Done for Gate Implementation

Record a control as implemented/verified in scope only when:

- Required scanners/rulepacks actually execute on selected targets.
- Expected vs actual coverage reconciles.
- Policy evaluators consume trusted inputs and decisions separate statuses.
- Protected branch/release gates actually block on FAIL/UNKNOWN.
- Negative tests against stale reports, invalid exceptions, exclusion bypasses, and wrong artifacts have run.
- Audit logs record actors, policies, scan/report IDs, statuses, and reasons.
- Exception workflows enforce owners/expiries and independent governance.
- Monitoring tracks scanner outages, rule drift, bypasses, and evidence freshness.
- Reviewers can reproduce or independently verify decisions.

### 22.5. Defining Quality Gate Service-Level Expectations

Quality gates are **internal services** affecting developer velocity. They may need:

- **Availability/latency SLOs** for scanners and evaluators per organizational policy.
- Bounded timeouts/retries/backoff.
- Autoscaled concurrency and quota management.
- Monitoring of tool upgrades and deterministic failure classification.
- Cache keys bound to source commit/rulepack/scanner identity to prevent stale reuse.
- Release emergency procedures and after-action reviews.

**Never pick arbitrary SLOs like “scans always finish under 2 minutes”** across diverse codebases. Set targets by codebase size, risk, rule coverage, and feasibility; cutting runtime must never drop required analysis.

## 23. Practical Exercises

### Exercise 1 — Writing Quality Gate Policy from Security Objectives

A multi-tenant system has a Java API and Python worker; objectives are preventing injection, secret leaks, and unauthorized invoice edits. The team currently uses a rule “at most 5 findings” and ignores scan completeness.

**Tasks:** Design a risk-based gate policy covering repo/modules/languages, rulesets, severity/confidence, new/existing, source revision, and failure behavior. State which conditions must **FAIL**, which must **BLOCKED**, and security properties SAST cannot prove alone.

**Self-check:** Do not pick arbitrary numeric thresholds without approved policy; include coverage and threat-based tests beyond SAST.

### Exercise 2 — Scanner Succeeds Yet Module Skipped

A monorepo has 6 modules; the scanner analyzed only 5 due to missing Java build dependencies. The wrapper returned exit code 0 and the dashboard reports zero critical findings.

**Tasks:** Identify **scan execution state**, **analysis coverage**, **finding state**, and **quality gate outcome**. Write one requirement and 2 negative tests ensuring a missing module cannot PASS. List required evidence.

**Self-check:** “0 findings in 5 modules” is not evidence for 6 modules.

### Exercise 3 — PR Head Differs from Merge Commit

Commit `C1` passed SAST scanning. A PR is rebased and the merge queue creates `C2` distinct from C1. Branch rules only require a check that passed at some point on the PR.

**Tasks:** Draw the trust/evidence path from PR → merger → protected branch. Specify where policy must bind revisions, how stale results are invalidated, and a negative test attempting to merge C2 with C1's report.

**Self-check:** Include exact revision binding and effective branch checks, not just job names.

### Exercise 4 — Unsubstantiated False Positive

SAST flags SQL injection; the developer marks it false positive because “the frontend validates it.” AppSec has not reviewed it and backend code concatenates raw input into SQL syntax.

**Tasks:** Write triage questions/source-sink reasoning, safe remediation, test oracle, and gate handling before disposition. Define who approves false positives, required evidence, and invalidation triggers.

**Self-check:** Frontend validation is insufficient trust-boundary enforcement; unapproved claims do not pass automatically.

### Exercise 5 — Legacy Debt and New Quality Gate

A repository has a 48-finding baseline. A PR fixes 3 old findings yet introduces 2 new ones, 1 of which violates blocking policy. The developer argues total findings dropped so the gate should PASS.

**Tasks:** Compute remaining findings assuming no reopens/rule shifts, evaluate the new-code gate, distinguish release gates, and design a debt burn-down plan.

**Self-check:** Lower total alert counts do not erase a new blocker.

### Exercise 6 — Scanner Outage During Emergency Hotfix

Production needs a hotfix to resolve an outage, yet the SAST provider is unresponsive. The release manager wants `continue-on-error=true` and PASS.

**Tasks:** Design an incident/emergency change process: default BLOCKED, alternative checks, independent approvals, residual risk, exact source/artifact binding, audit trails, and mandatory follow-up scans. Write one Gherkin scenario.

**Self-check:** Never turn “unknown” into “scanned clean.”

### Exercise 7 — Altering Rulepacks and Exclusions

A PR downgrades the rulepack from V9 to V0 and adds an exclusion for `src/main/**`; the CI job still returns success. Scanned files drop from 500 to 12.

**Tasks:** Analyze the attack path against the gate, compare expected/actual scope, policy ownership, negative tests, and protected configurations. List metrics that detect coverage drift.

**Self-check:** Never let PR-controlled config act as sole authority over that PR.

### Exercise 8 — In-Scope vs Out-of-Scope Exceptions

An exception for finding F1 is approved on release R1, legacy component A, until the next review cycle. The team reuses the same exception for release R2 with new module B and a different source revision.

**Tasks:** Write exception scope/expiry validation rules, required stored fields, mismatch decisions, renewal authority, and how to test with invalid approvers.

**Self-check:** Exceptions are not wildcard permissions and do not mean fixed.

### Exercise 9 — CI/CD Bypass

A `sast-scan` job runs on PRs, yet the default branch requires only `build-success`. A bot has direct push permissions; release branches lack protection rules.

**Tasks:** Build an access/bypass matrix, list paths capable of merging/deploying without SAST, write 3 negative enforcement tests in a sandbox, and specify actual evidence from provider settings/attempted merges.

**Self-check:** Evaluate **branch, bot, release, and emergency paths**, not just pipeline YAML.

### Exercise 10 — Forged Scan Results

A PR can upload `scan-report.json`. The gate reads this report checking only `blockingCount=0`. An attacker swaps the file and sends wrong commit metadata.

**Tasks:** Design report provenance, authentication, integrity, source revision/rulepack binding, and schema validation; write negative tests for wrong signer, wrong commit, and missing coverage diagnostics.

**Self-check:** Never trust a JSON success field supplied by an untrusted source.

### Exercise 11 — Honest Gate Coverage Calculation

Among 50 PRs: 34 PASS, 8 FAIL, 4 BLOCKED, 2 PENDING_TRIAGE, and 2 EXCEPTION_ACTIVE. Additionally, one admin direct merge went unrecorded in this dataset.

**Tasks:** Calculate normal PASS rate across the 50 known PRs, report other statuses separately, and explain why **population completeness** failed. Propose metrics for branch bypasses and source revision freshness.

**Self-check:** Never add exceptions into PASS or drop BLOCKED from the denominator.

### Exercise 12 — New Rulepack Surfaces Old Vulnerability

Scanner V2 flags a High issue in code untouched for years that V1 missed. The team wants to close it as “not new code.”

**Tasks:** Distinguish newly detected existing issues from regressions, assess urgency by risk/exploitation, assign finding owners/SLAs, and define release-blocking rules per policy.

**Self-check:** Do not blame the current PR developer unfairly, yet do not discard real vulnerabilities.

### Exercise 13 — From SAST PASS to Deployed Artifact

An artifact is built from commit C2 while a SAST PASS report from C1 is used to deploy. Registry tags are mutable and deployments lack digest pinning.

**Tasks:** Design a release trust chain, required source/provenance/digest checks, expected gate decisions, and verification records. Explain why C1's scanner PASS supports no claims about C2.

**Self-check:** Cover source→build→artifact→runtime evidence and admission enforcement.

### Exercise 14 — Building a Continuous Quality Gate Assurance Program

An organization has 40 repositories, 4 language stacks, multiple scanner versions, and historical exceptions. Several repos altered branch rules, some scans time out, and 8 repositories lack owners.

**Tasks:** Design inventory, policy tiers, rulepack governance, coverage matrix, drift monitoring, exception reviews, metrics, RACI, evidence packages, and periodic negative tests. Define criteria distinguishing **gate implemented** from **gate operating effectively**.

**Self-check:** Reports must surface UNKNOWN/UNOWNED and unscanned paths rather than claiming all repos PASS.

## 24. Quality Gate Implementation and Verification Checklist

### 24.1. Objectives, Scope, and Requirement Sources

- **Objective:** Are the security requirements/threat scenarios supported by the quality gate defined?
- **Risk tier:** Are project/data/identity/tenant criticality and business risk classified per policy?
- **Source inventory:** Are repo IDs, protected branches, source revisions, and owners accurate?
- **Languages/modules:** Is there an inventory of all required languages, modules, generated code, and build targets?
- **Rule scope:** Are security objectives/CWE classes mapped to SAST rules?
- **Analysis limits:** Are threat classes unsupported by SAST documented alongside supplemental controls?
- **Target type:** Are PRs, merge results, release candidates, artifacts, and deployed states distinguished?
- **Policy owner:** Do gate conditions, exceptions, baselines, and rulesets have owners/approvers?

### 24.2. Scanner and Scan Completeness

- **Trusted scanner:** Are engines/plugins/rulepacks from approved sources and versions?
- **Exact source:** Do scan reports bind to target commits/merge results?
- **Required analyzers:** Does every inventoried language/module have an appropriate analyzer?
- **Build context:** Are dependencies/build IR/dataflows available and error-free?
- **Execution status:** Are timeouts, crashes, quotas, and partial scans detected rather than converted to success?
- **Coverage manifests:** Are expected vs analyzed files/modules/languages/paths and skip reasons recorded?
- **Exclusions:** Do patterns have owners, approvals, scope, review triggers, and avoid hiding critical sources?
- **Report integrity:** Do scanner results carry provenance, inputs, diagnostics, and integrity references?
- **Rule changes:** Do rulepack updates undergo impact analysis and rebaselining per policy?
- **False negatives:** Do fixtures/supplemental tests and manual high-risk path reviews exist?

### 24.3. Finding Evaluation

- **Finding identity:** Rule/CWE, fingerprint, dataflow, source commit, and impacted component captured?
- **Severity/confidence:** Are scanner severity, confidence, and contextual risk kept distinct?
- **Triage:** Do pending findings have owners and policy handling?
- **False positives:** Backed by reasoning/evidence/reviewers/expiries or reassessment triggers?
- **Duplicates:** Linked to canonical root causes without erasing distinct impacts?
- **Fix:** Are findings closed by reruns/retests on exact revisions rather than ticket comments?
- **New vs existing:** Are baselines verified without hiding newly detected existing vulnerabilities?
- **Debt SLA:** Are existing high-risk issues tracked against deadlines/risk rather than abandoned?
- **Suppression:** Do inline/project suppressions have narrow scope and authority?
- **Exceptions:** Do risk acceptances carry owners, scope, expiries, compensating controls, and policy authority?
- **Expired exceptions:** Rejected when applied to new releases/different scopes?

### 24.4. Gate Logic and States

- **Complete-first:** Never treat 0 blocking findings as PASS before verifying scan completeness?
- **Decision model:** Are PASS/FAIL/BLOCKED/PENDING/EXCEPTION/N/A/STALE defined?
- **No unknown-as-pass:** On timeouts/partials/unsupported code, do decisions follow policy?
- **Policy version:** Do effective gate rules, severity mappings, and baselines have integrity?
- **Source binding:** Are report target repos/commits and artifacts exact?
- **Multiple sub-gates:** Are all required scanners checked without silently becoming optional?
- **Reason codes:** Do decisions explain which rules/findings/coverage caused FAIL or BLOCKED?
- **No arbitrary overrides:** Do policy/waiver edits require governance and auditing?
- **Emergency:** Does an approved exceptional path exist without fabricating PASS?

### 24.5. CI/CD Enforcement and Trust Boundaries

- **Required checks:** Do branch protections/rulesets enforce the exact trusted SAST gate check?
- **Latest revision:** Do merge queues/rebases/new commits invalidate old scans?
- **Direct pushes:** Are bot/admin/maintenance/release branch bypass paths managed?
- **Untrusted PRs:** Do PR builds lack production secrets and publish/deploy permissions?
- **Policy tampering:** Are PRs barred from lowering rulepacks, thresholds, or scan scope?
- **Result tampering:** Are PRs barred from uploading forged reports to pass trusted evaluators?
- **Cache/artifact isolation:** Are untrusted outputs kept separate from release gates?
- **Release paths:** Are full release source/baseline risk policies evaluated separately?
- **Artifact provenance:** Are exact build source commits, builders, and artifact digests verified?
- **Deployment:** Does admission accept only policy-compliant artifacts rather than trusting mutable tags alone?
- **Negative bypass tests:** Have authorized tests run to prove enforcement?

### 24.6. Assurance Evidence and Operations

- **Evidence contract:** Are repository, commit, scan job, rulepack, coverage, findings, evaluator, decision, and reviewer stored?
- **Security of evidence:** Are source snippets/tokens and report access protected with retention policies?
- **Reproducibility:** Can independent reviewers re-evaluate against rulepacks/targets?
- **Audit:** Do policies, baselines, exclusions, overrides, and exceptions keep trustworthy change histories?
- **Metrics:** Do PASS rates state scope denominators, keeping FAIL/BLOCKED/PENDING/EXCEPTION separate?
- **Population:** Are PRs/releases using admin/manual/bypass paths inventoried?
- **Freshness:** Does evidence still match current commits, policies, and scanners?
- **Drift:** Do scanner config/CI permission/branch rule changes trigger alerts/reviews?
- **Findings:** Are remediation owners, risks, time-to-verified-fix, and independent retests tracked?
- **Reassessment:** Do changes in rulepacks, architecture, dependencies, incidents, policies, or exceptions trigger scans/reviews?
- **Assurance claims:** Conclude only what scanners/gates actually prove, stating limitations?

## 25. Summary

A true quality gate neither begins nor ends with “How many SAST bugs are there?” Instead, ask sequentially:

1. **What is being evaluated?** Security objectives, risk tier, source revision, languages, and in-scope modules.
2. **Is the scanner capable and did it run properly?** Approved rulepack/engine, required analyzers, and sufficient coverage; no unhandled partial/error runs.
3. **What do findings mean?** Rules/CWEs, severity, confidence, dataflows, context, new/existing status, and triage evidence.
4. **How does policy decide?** Blocking conditions, baseline debt, sources of truth, exception authority, expiries, and special cases.
5. **Is missing evidence safe?** Never turn scanner failures, stale reports, or incomplete scope into 0 findings.
6. **Does the gate actually block?** Effective protected branch/release/deploy enforcement without silent bypasses.
7. **Is source bound to release?** Exact commits, trusted builds, artifact digests, and provenance.
8. **Is the conclusion explainable?** Evidence, audits, reviewers, scope, limitations, findings, and retests.
9. **Is it sustained continuously?** Rulepack updates, policy drift, new modules, existing security debt, and incidents feed reassessment.

**Key takeaway:** In **static analysis**, a quality gate is not simply “getting a green status from a tool.” It is a **testable security control** comprising **explicit policy, exact scan scope, risk-evaluated findings, honest PASS/FAIL/BLOCKED decisions, trustworthy enforcement, and evidence traceable to exact revisions/artifacts**. In **SECURITY_SECURITY_ASSURANCE**, proper conclusions state **what was proven, at what time, for which system/release, and which blind spots and residual risks remain**, followed by continuous remediation, exception governance, and reassessment. **Gate PASS strengthens assurance within inspected bounds; it does not replace threat modeling, security testing, audits, or operational controls.**
